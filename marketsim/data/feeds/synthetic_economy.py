from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from .base import FeedBase
from ...core.events import Event
from ...utils.random import RNG
@dataclass
class SyntheticEconomy(FeedBase):
    """Produces a simple macro z-score as a mean-reverting process at fixed intervals."""
    def bind(self, engine: object) -> None:
        super().bind(engine)
        seed = int(self.params.get("seed", 42))
        self.rng = RNG(seed)
        self.interval_min = int(self.params.get("interval_min", 5))
        self.mean_rev = float(self.params.get("mean_rev", 0.1))
        self.vol = float(self.params.get("vol", 0.5))
        self._z = 0.0
    def bootstrap(self, now: datetime) -> List[Event]:
        return [self._make_event(now)]
    def next_event_after(self, now: datetime) -> Optional[Event]:
        nxt = now + timedelta(minutes=self.interval_min)
        eps = self.rng.normal(0.0, self.vol)
        self._z += -self.mean_rev * self._z + eps
        return self._make_event(nxt)
    def _make_event(self, t: datetime) -> Event:
        return self.emit(time=t, channel="macro", data={"z": self._z})
