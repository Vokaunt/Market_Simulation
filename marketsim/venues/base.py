from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict
from ..core.events import Event, EventType
from ..utils.logging import get_logger
@dataclass
class VenueBase:
    name: str  # variable/type annotation
    params: Dict[str, Any]  # variable/type annotation
    def bind(self, engine: object, state: object) -> None:
        self.engine = engine
        self.state = state
        self.log = get_logger(self.name)
        self.fee_bps = float(self.params.get("fee_bps", 0.0))
        self._price = float(self.params.get("start_price", 100.0))
    @property
    def price(self) -> float:
        return self._price
    def trade_event(self, time: datetime, trade: Dict[str, Any]) -> Event:
        return Event(time=time, type=EventType.TRADE, payload=trade, source=self.name)
