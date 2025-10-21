from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional
from .base import ActorBase
from ..utils.random import RNG
@dataclass
class RetailInvestor(ActorBase):
    """Simple threshold-based actor reacting to macro z-score.

    Params:
      - buy_z: float (default 0.8)
      - sell_z: float (default -0.8)
      - qty: float (default 1.0)
    """
    def bind(self, engine: object, venues: Dict[str, object]) -> None:
        super().bind(engine, venues)
        self.buy_z = float(self.params.get("buy_z", 0.8))
        self.sell_z = float(self.params.get("sell_z", -0.8))
        self.qty = float(self.params.get("qty", 1.0))
        self.skip_prob = float(self.params.get("skip_prob", 0.3))
        seed = int(self.params.get("seed", 12345))
        self.rng = RNG(seed)
    def step(self, now: datetime) -> Optional[List[dict]]:
        macro = self._inbox.get("macro")
        if not macro:
            return None
        z = float(macro.get("z", 0.0))
        orders: List[dict] = []
        if self.rng.uniform(0.0, 1.0) < self.skip_prob:
            self._inbox.clear()
            return None
        size_mult = 0.5 + self.rng.uniform(0.0, 1.0)
        base_qty = max(0.0, self.qty * size_mult)
        try:
            pos = float(self.engine.state.ensure(self.name).position)
        except Exception:
            pos = 0.0
        if z >= self.buy_z:
            if base_qty > 0:
                orders.append({"actor": self.name, "venue": self.venue_name, "side": "buy", "qty": base_qty})
        elif z <= self.sell_z:
            sell_qty = min(base_qty, max(0.0, pos))
            if sell_qty > 0:
                orders.append({"actor": self.name, "venue": self.venue_name, "side": "sell", "qty": sell_qty})
        self._inbox.clear()
        return orders or None
