from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from .base import Strategy
from ..utils.random import RNG

class Threshold(Strategy):
    """Threshold-based macro z-score strategy.

    Buys when z >= buy_z, sells when z <= sell_z, with stochastic skip and size multiplier.
    """

    PARAM_SPEC: Dict[str, Dict[str, Any]] = {
        "buy_z": {"type": "number", "default": 0.8, "desc": "Z threshold to buy"},
        "sell_z": {"type": "number", "default": -0.8, "desc": "Z threshold to sell"},
        "qty": {"type": "number", "default": 1.0, "desc": "Base order size"},
        "skip_prob": {"type": "number", "default": 0.3, "min": 0.0, "max": 1.0, "desc": "Probability to skip a tick"},
        "seed": {"type": "integer", "default": 1001, "desc": "Strategy RNG seed"},
    }

    def bind(self, actor: Any, engine: Any) -> None:
        super().bind(actor, engine)
        p = self.params
        self.buy_z = float(p.get("buy_z", self.PARAM_SPEC["buy_z"]["default"]))
        self.sell_z = float(p.get("sell_z", self.PARAM_SPEC["sell_z"]["default"]))
        self.qty = float(p.get("qty", self.PARAM_SPEC["qty"]["default"]))
        self.skip_prob = float(p.get("skip_prob", self.PARAM_SPEC["skip_prob"]["default"]))
        seed = int(p.get("seed", self.PARAM_SPEC["seed"]["default"]))
        self.rng = RNG(seed)
        self._inbox: Dict[str, Any] = {}

    def on_observe(self, channel: str, payload: Dict[str, Any], now: datetime) -> None:
        if channel in getattr(self.actor, "channels", []):
            self._inbox[channel] = payload

    def step(self, now: datetime) -> Optional[List[dict]]:
        macro = self._inbox.get("macro")
        if not macro:
            return None
        z = float(macro.get("z", 0.0))
        orders: List[dict] = []
        # stochastic skip
        if self.rng.uniform(0.0, 1.0) < self.skip_prob:
            self._inbox.clear()
            return None
        # stochastic size multiplier (0.5x to 1.5x)
        size_mult = 0.5 + self.rng.uniform(0.0, 1.0)
        base_qty = max(0.0, self.qty * size_mult)
        # current position for no-shorting constraint
        try:
            pos = float(self.engine.state.ensure(self.actor.name).position)
        except Exception:
            pos = 0.0
        venue = getattr(self.actor, "venue_name", None)
        if z >= self.buy_z:
            if base_qty > 0:
                orders.append({"actor": self.actor.name, "venue": venue, "side": "buy", "qty": base_qty})
        elif z <= self.sell_z:
            sell_qty = min(base_qty, max(0.0, pos))
            if sell_qty > 0:
                orders.append({"actor": self.actor.name, "venue": venue, "side": "sell", "qty": sell_qty})
        self._inbox.clear()
        return orders or None

    def on_trade(self, trade: Dict[str, Any], now: datetime) -> None:
        # For now, no internal state update needed after trades
        pass
