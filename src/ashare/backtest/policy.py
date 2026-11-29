"""Trade policy contract.

A policy owns decisions and warnings, and receives a broker port.  It does not
know about AKQuant, DuckDB or the CLI.  This is the extension seam for future
strategy plugins.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from .broker import BarEvent, BrokerPort, OrderEvent, TradeEvent
from .types import BacktestDeps


class TradePolicy(ABC):
    def __init__(self, deps: BacktestDeps):
        self.deps = deps
        self.decisions: list[dict[str, Any]] = []
        self.warnings: list[str] = []

    @abstractmethod
    def on_bar(self, bar: BarEvent, broker: BrokerPort) -> None: ...

    def on_trade(self, trade: TradeEvent, broker: BrokerPort) -> None:
        """Update policy state after a fill.  Default: nothing to track."""

    def on_order(self, order: OrderEvent, broker: BrokerPort) -> None:
        """Update policy state after an order status change."""
