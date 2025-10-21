from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional
from .base import VenueBase
@dataclass
class ExchangeX(VenueBase):
    """A minimal venue that executes market orders at current mid price.

    Price drifts based on macro z-score observed via actor-induced orders (simplified).
    """
    def submit(self, order: Dict[str, Any], now: datetime):
        side = order.get("side")  # 'buy' or 'sell'
        qty_req = float(order.get("qty", 0))
        actor = order.get("actor")
        holder_name: Optional[str] = None
        if hasattr(self, "state") and hasattr(self.state, "accounts"):
            holders = [name for name in self.state.accounts.keys() if name.startswith("holder_")]
            if holders:
                if side == "buy":
                    holder_name = max(holders, key=lambda n: self.state.accounts[n].position)
                    avail = max(0.0, float(self.state.accounts[holder_name].position))
                    if avail <= 0:
                        return None
                    qty = min(qty_req, avail)
                else:
                    holder_name = holders[0]
                    qty = qty_req
            else:
                qty = qty_req
        else:
            qty = qty_req
        if qty <= 0:
            return None
        price = round(self._price, 4)
        if side == "buy":
            buyer = actor
            seller = holder_name or self.name
        else:
            buyer = holder_name or self.name
            seller = actor
        trade = {
            "buyer": buyer,
            "seller": seller,
            "price": price,
            "qty": qty,
            "fee_bps": float(self.fee_bps),
        }
        impact = float(self.params.get("impact_per_unit", 0.001))
        self._price += impact * (qty if side == "buy" else -qty)
        return self.trade_event(now, trade)
