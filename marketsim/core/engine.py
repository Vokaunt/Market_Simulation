from __future__ import annotations
import heapq
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from ..utils.recorder import Recorder
from .clock import Clock
from .events import Event, EventType
from .config import SimulationConfig
from .state import PortfolioState
from ..utils.logging import get_logger
@dataclass
class ComponentRefs:
    feeds: List[object]  # variable/type annotation
    venues: Dict[str, object]  # variable/type annotation
    actors: Dict[str, object]  # variable/type annotation
class Engine:
    """Minimal event-driven engine with a priority queue and deterministic order.

    This is intentionally simple to keep the prototype lean.
    """
    def __init__(self, clock: Clock, state: PortfolioState, components: ComponentRefs, seed: int = 42) -> None:
        self.clock = clock
        self.state = state
        self.components = components
        self._pq: List[Tuple[datetime, int, Event]] = []
        self._seq = 0
        self.log = get_logger("Engine")
        self.seed = seed
        self.recorder: Optional[Recorder] = None
        self._last_channels: Dict[str, Dict[str, float]] = {}
    def schedule(self, event: Event) -> None:
        self._seq += 1
        event.seq = self._seq
        heapq.heappush(self._pq, (event.time, event.seq, event))
        self.log.debug(f"Scheduled: {event}")
    def run(self, until: Optional[datetime] = None, pace_realtime: bool = False, speed: float = 1.0) -> None:
        for feed in self.components.feeds:
            if hasattr(feed, "bootstrap"):
                initial_events = feed.bootstrap(self.clock.now.dt)
                for ev in initial_events:
                    self.schedule(ev)
        sim_start_dt = self.clock.start.dt
        wall_start = time.time()
        speed = max(1e-6, float(speed)) if pace_realtime else 1.0
        while self._pq and not self.clock.done():
            t, _, event = heapq.heappop(self._pq)
            if pace_realtime:
                sim_elapsed = (t - sim_start_dt).total_seconds()
                target_wall = wall_start + (sim_elapsed / speed)
                sleep_s = target_wall - time.time()
                if sleep_s > 0:
                    time.sleep(min(sleep_s, 1.0))
            if t > self.clock.now.dt:
                self.clock.step(until=t)
            self._dispatch(event)
            if until and self.clock.now.dt >= until:
                break  # break statement
    def _dispatch(self, event: Event) -> None:
        self.log.debug(f"Dispatch: {event}")
        if event.type == EventType.FEED:
            self._on_feed(event)
        elif event.type == EventType.ORDER:
            self._on_order(event)
        elif event.type == EventType.TRADE:
            self._on_trade(event)
        elif event.type == EventType.CONTROL:
            self._on_control(event)
        else:
            self.log.warning(f"Unhandled event: {event}")
    def _on_feed(self, event: Event) -> None:
        channel = event.payload.get("channel")
        data = event.payload.get("data")
        try:
            flat = {f"{channel}:{k}": float(v) for k, v in (data or {}).items() if isinstance(v, (int, float))}
            self._last_channels.update({channel: {k: float(v) for k, v in (data or {}).items() if isinstance(v, (int, float))}})  # variable/type annotation
        except Exception:
            flat = {}
        for actor in self.components.actors.values():
            if hasattr(actor, "observe"):
                try:
                    actor.observe(channel, data, event.time)
                except Exception as e:
                    self.log.exception(f"Actor observe failed: {e}")
            if hasattr(actor, "step"):
                new_orders = actor.step(event.time)
                for order in new_orders or []:
                    venue = self.components.venues.get(order.get("venue"))
                    if venue is None:
                        self.log.error(f"Unknown venue: {order.get('venue')}")
                        continue  # continue statement
                    try:
                        ev = venue.submit(order, event.time)
                        if ev:
                            self.schedule(ev)
                    except Exception as e:
                        self.log.exception(f"Venue submit failed: {e}")
        if self.recorder is not None and self.components.venues:
            venue = next(iter(self.components.venues.values()))
            price = getattr(venue, "price", 0.0)
            summary = self.state.summary(price)
            self.recorder.record(event.time, price, summary, extras=flat)
        src = event.source
        for feed in self.components.feeds:
            if getattr(feed, "name", None) == src and hasattr(feed, "next_event_after"):
                nxt = feed.next_event_after(event.time)
                if nxt:
                    self.schedule(nxt)
    def _on_order(self, event: Event) -> None:
        pass  # pass statement
    def _on_trade(self, event: Event) -> None:
        trade = event.payload
        self.state.apply_trade(trade)
        if self.recorder is not None and self.components.venues:
            venue = next(iter(self.components.venues.values()))
            price = getattr(venue, "price", 0.0)
            summary = self.state.summary(price)
            extras = {}
            for ch, vals in (self._last_channels or {}).items():
                for k, v in vals.items():
                    extras[f"{ch}:{k}"] = v
            self.recorder.record(event.time, price, summary, extras=extras)
        for actor in self.components.actors.values():
            if hasattr(actor, "on_trade"):
                try:
                    actor.on_trade(trade, event.time)
                except Exception as e:
                    self.log.exception(f"Actor on_trade failed: {e}")
    def _on_control(self, event: Event) -> None:
        self.log.info(f"CONTROL: {event.payload}")
def build_engine_from_config(cfg: SimulationConfig) -> Engine:
    """Compose Engine and components from config (minimal DI)."""
    clock = Clock(start=cfg.simulation.start_time, end=cfg.simulation.end_time, step=cfg.simulation.step)
    state = PortfolioState()
    if cfg.simulation.total_supply > 0 and cfg.simulation.holders_count > 0:
        import random
        rng = random.Random(cfg.simulation.holders_seed)
        weights = [rng.random() for _ in range(cfg.simulation.holders_count)]
        s = sum(weights) or 1.0
        shares = [w / s * cfg.simulation.total_supply for w in weights]
        for i, qty in enumerate(shares, start=1):
            name = f"holder_{i:03d}"
            acc = state.ensure(name)
            acc.position = qty
            acc.cash = cfg.simulation.holders_cash
    from .registry import load_class
    feeds = []
    for feed_cfg in cfg.feeds:
        cls = load_class(feed_cfg.class_path)
        feed = cls(name=feed_cfg.name, params=feed_cfg.params)
        feeds.append(feed)
    venues: Dict[str, object] = {}
    for venue_cfg in cfg.venues:
        cls = load_class(venue_cfg.class_path)
        venue = cls(name=venue_cfg.name, params=venue_cfg.params)
        venues[venue_cfg.name] = venue
    actors: Dict[str, object] = {}
    for actor_cfg in cfg.actors:
        cls = load_class(actor_cfg.class_path)
        actor = cls(name=actor_cfg.name, params=actor_cfg.params, venue_name=actor_cfg.venue, channels=actor_cfg.channels)
        actors[actor_cfg.name] = actor
    engine = Engine(clock=clock, state=state, components=ComponentRefs(feeds=feeds, venues=venues, actors=actors), seed=cfg.simulation.seed)
    # Bind actors and inject strategies if defined
    for a_name, actor in actors.items():
        if hasattr(actor, "bind"):
            actor.bind(engine, venues)
        # Strategy injection: if config carries a strategy.class and actor supports set_strategy
        try:
            cfg_actor = next(ac for ac in cfg.actors if ac.name == a_name)
        except StopIteration:
            cfg_actor = None
        if cfg_actor and getattr(cfg_actor, "strategy", None):
            strat_spec = cfg_actor.strategy or {}
            strat_class_path = strat_spec.get("class") if isinstance(strat_spec, dict) else None
            strat_params = {k: v for k, v in (strat_spec or {}).items() if k != "class"}
            if strat_class_path and hasattr(actor, "set_strategy"):
                try:
                    StratCls = load_class(strat_class_path)
                    strategy = StratCls(params=strat_params)
                    actor.set_strategy(strategy)
                except Exception as e:
                    # Fallback: ignore strategy injection errors but continue
                    pass
    for venue in venues.values():
        if hasattr(venue, "bind"):
            venue.bind(engine, state)
    for feed in feeds:
        if hasattr(feed, "bind"):
            feed.bind(engine)
    return engine
