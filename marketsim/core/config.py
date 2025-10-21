from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib
@dataclass
class SimSection:
    start_time: datetime  # variable/type annotation
    end_time: datetime  # variable/type annotation
    step: timedelta  # variable/type annotation
    seed: int  # variable/type annotation
    total_supply: float  # variable/type annotation
    holders_count: int  # variable/type annotation
    holders_cash: float  # variable/type annotation
    holders_seed: int  # variable/type annotation
@dataclass
class FeedConfig:
    name: str  # variable/type annotation
    class_path: str  # variable/type annotation
    params: Dict[str, Any]  # variable/type annotation
@dataclass
class VenueConfig:
    name: str  # variable/type annotation
    class_path: str  # variable/type annotation
    params: Dict[str, Any]  # variable/type annotation
@dataclass
class ActorConfig:
    name: str  # variable/type annotation
    class_path: str  # variable/type annotation
    venue: str  # variable/type annotation
    channels: List[str]  # variable/type annotation
    params: Dict[str, Any]  # variable/type annotation
    strategy: Optional[Dict[str, Any]] = None
@dataclass
class SimulationConfig:
    simulation: SimSection  # variable/type annotation
    feeds: List[FeedConfig]  # variable/type annotation
    venues: List[VenueConfig]  # variable/type annotation
    actors: List[ActorConfig]  # variable/type annotation
def _parse_datetime(s: str) -> datetime:
    return datetime.fromisoformat(s)
def load_config(path: str) -> SimulationConfig:
    with open(path, "rb") as f:
        data = tomllib.load(f)
    sim = data.get("simulation", {})
    start = _parse_datetime(sim.get("start_time"))
    hours = int(sim.get("hours", 6))
    step_minutes = int(sim.get("step_minutes", 1))
    end = start + timedelta(hours=hours)
    step = timedelta(minutes=step_minutes)
    seed = int(sim.get("seed", 42))
    total_supply = float(sim.get("total_supply", 0.0))
    holders_count = int(sim.get("holders_count", 0))
    holders_cash = float(sim.get("holders_cash", 1_000_000.0))
    holders_seed = int(sim.get("holders_seed", seed))
    sim_section = SimSection(
        start_time=start,
        end_time=end,
        step=step,
        seed=seed,
        total_supply=total_supply,
        holders_count=holders_count,
        holders_cash=holders_cash,
        holders_seed=holders_seed,
    )
    feeds: List[FeedConfig] = []
    for item in data.get("feeds", []):
        feeds.append(FeedConfig(name=item.get("name", item.get("class", "feed")), class_path=item.get("class"), params=item.get("params", {})))
    venues: List[VenueConfig] = []
    for item in data.get("venues", []):
        venues.append(VenueConfig(name=item.get("name", item.get("class", "venue")), class_path=item.get("class"), params=item.get("params", {})))
    actors: List[ActorConfig] = []
    for item in data.get("actors", []):
        # Backward compatibility: historically, actor parameters lived under `strategy` and were flattened into params.
        strategy_dict = item.get("strategy") if isinstance(item.get("strategy"), dict) else None
        params_extra = {k: v for k, v in item.items() if k not in {"name", "class", "venue", "channels", "strategy"}}
        merged_params = (strategy_dict or {}) | params_extra
        actors.append(
            ActorConfig(
                name=item.get("name", "actor"),
                class_path=item.get("class"),
                venue=item.get("venue"),
                channels=item.get("channels", []),
                params=merged_params,
                strategy=strategy_dict,
            )
        )
    return SimulationConfig(simulation=sim_section, feeds=feeds, venues=venues, actors=actors)
