"""AKQuant adapter.

The adapter is thin on purpose: it translates AKQuant callbacks into the
``BrokerPort`` interface and delegates every decision to a ``TradePolicy``.
No dynamic ``_pql_*`` attributes and no class registry closure.
"""

from __future__ import annotations

from typing import Any

from akquant import Strategy

from .broker import BarEvent, OrderEvent, OrderSide, OrderStatus, TradeEvent
from .policy import TradePolicy


class AkQuantStrategy(Strategy):
    """AKQuant callback adapter.

    ``policy`` is bound explicitly before the run.  AKQuant 0.3.75 treats extra
    constructor parameters as strategy parameters, so binding is separate.
    """

    policy: TradePolicy

    def __init__(self):
        super().__init__()
        self.rejections: list[dict[str, Any]] = []
        self._order_tags: dict[str, str] = {}

    def bind(self, policy: TradePolicy) -> None:
        self.policy = policy

    def on_bar(self, bar) -> None:
        event = BarEvent(
            symbol=bar.symbol,
            timestamp=self.now,
            open=float(bar.open),
            high=float(bar.high),
            low=float(bar.low),
            close=float(bar.close),
            volume=float(bar.volume),
        )
        self.policy.on_bar(event, self)

    def on_trade(self, trade) -> None:
        order_id = str(trade.order_id)
        event = TradeEvent(
            order_id=order_id,
            side=str(trade.side),
            quantity=float(trade.quantity),
            price=float(trade.price),
        )
        self.policy.on_trade(event, self)

    def on_order(self, order) -> None:
        order_id = str(order.id)
        raw_status = str(order.status)
        status = _order_status(raw_status)
        if status in {OrderStatus.REJECTED, OrderStatus.CANCELLED}:
            self.rejections.append(
                {
                    "time": str(self.now),
                    "order_id": order_id,
                    "status": raw_status,
                    "tag": self._order_tags.get(order_id, ""),
                    "reason": order.reject_reason,
                }
            )
        self.policy.on_order(
            OrderEvent(
                order_id=order_id,
                status=status,
                reason=order.reject_reason,
            ),
            self,
        )

    # BrokerPort -----------------------------------------------------------
    def position_of(self, symbol: str) -> float:
        return float(self.get_position(symbol))

    def available_of(self, symbol: str) -> float:
        return float(self.get_available_position(symbol))

    def place_order(self, side: OrderSide, quantity: int, tag: str) -> str:
        symbol = self.policy.deps.symbol
        receipt = (
            self.buy(symbol, quantity, tag=tag)
            if side == "BUY"
            else self.sell(symbol, quantity, tag=tag)
        )
        order_id = str(receipt.primary)
        self._order_tags[order_id] = tag
        return order_id


def _order_status(raw: str) -> OrderStatus:
    if "PartiallyFilled" in raw:
        return OrderStatus.PARTIALLY_FILLED
    if "Filled" in raw:
        return OrderStatus.FILLED
    if "Rejected" in raw:
        return OrderStatus.REJECTED
    if "Cancelled" in raw:
        return OrderStatus.CANCELLED
    if "Expired" in raw:
        return OrderStatus.EXPIRED
    return OrderStatus.SUBMITTED
