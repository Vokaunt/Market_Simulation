from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional
@dataclass
class ActorBase:
    name: str  # variable/type annotation
    params: Dict[str, Any]  # variable/type annotation
    venue_name: str  # variable/type annotation
    channels: List[str]  # variable/type annotation
    def bind(self, engine: object, venues: Dict[str, object]) -> None:
        self.engine = engine
        self.venues = venues
        self._inbox: Dict[str, Any] = {}
    def observe(self, channel: str, payload: Dict[str, Any], now: datetime) -> None:
        if channel in self.channels:
            self._inbox[channel] = payload
    def step(self, now: datetime) -> Optional[List[dict]]:
        return None
