from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List
from ...core.events import Event, EventType
@dataclass
class FeedBase:
    name: str  # variable/type annotation
    params: Dict[str, Any]  # variable/type annotation
    def bind(self, engine: object) -> None:
        self.engine = engine
    def emit(self, time: datetime, channel: str, data: Dict[str, Any]) -> Event:
        return Event(time=time, type=EventType.FEED, payload={"channel": channel, "data": data}, source=self.name)
