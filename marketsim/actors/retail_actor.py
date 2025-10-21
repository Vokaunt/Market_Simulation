from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from .base import ActorBase

@dataclass
class RetailActor(ActorBase):
    """Generic retail actor that delegates behavior to a pluggable Strategy.

    Expects a `strategy` dict in params or supplied via set_strategy().
    """
    def bind(self, engine: object, venues: Dict[str, object]) -> None:
        super().bind(engine, venues)
        # Strategy may be injected later by engine; if present in params, keep as spec
        self._strategy = None
        self._strategy_spec: Dict[str, Any] = self.params.get("strategy", {}) if isinstance(self.params, dict) else {}

    def set_strategy(self, strategy: Any) -> None:
        """Called by the engine to inject a strategy instance."""
        self._strategy = strategy
        if hasattr(self._strategy, "bind"):
            self._strategy.bind(self, self.engine)

    def observe(self, channel: str, payload: Dict[str, Any], now: datetime) -> None:
        # Let base cache the message for possible legacy use
        super().observe(channel, payload, now)
        if self._strategy and hasattr(self._strategy, "on_observe"):
            self._strategy.on_observe(channel, payload, now)

    def step(self, now: datetime) -> Optional[List[dict]]:
        if self._strategy and hasattr(self._strategy, "step"):
            return self._strategy.step(now)
        return None

    def on_trade(self, trade: dict, now: datetime) -> None:
        if self._strategy and hasattr(self._strategy, "on_trade"):
            self._strategy.on_trade(trade, now)
