from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Optional
class EventType(Enum):
    FEED = auto()
    ORDER = auto()
    TRADE = auto()
    CONTROL = auto()
    METRIC = auto()
@dataclass(order=True)
class Event:
    """Priority-queue compatible event sorted by time then sequence."""
    time: datetime  # variable/type annotation
    type: EventType  # variable/type annotation
    payload: Any = field(compare=False, default=None)
    source: Optional[str] = field(compare=False, default=None)
    seq: int = field(compare=False, default=0)
    def __repr__(self) -> str:
        return f"Event(time={self.time.isoformat()}, type={self.type.name}, src={self.source}, payload={self.payload})"
