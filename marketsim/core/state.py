from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict
@dataclass
class Account:
    cash: float = 0.0
    position: float = 0.0
@dataclass
class PortfolioState:
    accounts: Dict[str, Account] = field(default_factory=dict)
    def ensure(self, actor: str) -> Account:
        if actor not in self.accounts:
            self.accounts[actor] = Account()
        return self.accounts[actor]
    def apply_trade(self, trade: dict) -> None:
        """Apply trade to buyer and seller accounts.

        Trade format (prototype):
        {
          'buyer': actor_name,
          'seller': actor_name or 'venue',
          'price': float,
          'qty': float,
          'fee_bps': float,
        }
        """
        price = float(trade["price"])
        qty = float(trade["qty"])
        fee_bps = float(trade.get("fee_bps", 0.0))
        fee_mult = fee_bps / 10000.0
        b = self.ensure(trade["buyer"]) if trade.get("buyer") else None
        if b:
            cost = price * qty
            fee = cost * fee_mult
            b.cash -= cost + fee
            b.position += qty
        s = self.ensure(trade["seller"]) if trade.get("seller") else None
        if s:
            proceeds = price * qty
            fee = proceeds * fee_mult
            s.cash += proceeds - fee
            s.position -= qty
    def summary(self, mark_price: float) -> Dict[str, dict]:
        out: Dict[str, dict] = {}
        for name, acc in self.accounts.items():
            equity = acc.cash + acc.position * mark_price
            out[name] = {
                "cash": round(acc.cash, 2),
                "position": round(acc.position, 4),
                "equity": round(equity, 2),
            }
        return out
