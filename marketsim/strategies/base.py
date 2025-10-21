from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

class Strategy:
    """Base strategy interface for pluggable actor logic."""
    # Simple metadata map for UI schema generation; keys are param names
    PARAM_SPEC: Dict[str, Dict[str, Any]] = {}

    def __init__(self, params: Dict[str, Any] | None = None) -> None:
        self.params: Dict[str, Any] = params or {}
        self.actor = None
        self.engine = None

    def bind(self, actor: Any, engine: Any) -> None:
        """Attach owning actor and engine. Called once after construction."""
        self.actor = actor
        self.engine = engine

    def on_observe(self, channel: str, payload: Dict[str, Any], now: datetime) -> None:
        """Called when the actor observes a channel update."""
        pass

    def step(self, now: datetime) -> Optional[List[dict]]:
        """Decide on orders at the given time. Return list of order dicts or None."""
        return None

    def on_trade(self, trade: Dict[str, Any], now: datetime) -> None:
        """Called after a trade involving the actor (optional)."""
        pass
