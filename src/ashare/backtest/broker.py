"""Broker port used by trade policies.

Policies depend on this structural interface, not on AKQuant.  The adapter in
``strategy.py`` implements it, and a test or future broker can implement it
without changing policy code.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Literal, Protocol

import pandas as pd

OrderSide = Literal["BUY", "SELL"]


class OrderStatus(str, Enum):
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True, slots=True)
class BarEvent:
    symbol: str
    timestamp: pd.Timestamp
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True, slots=True)
class TradeEvent:
    order_id: str
    side: str
    quantity: float
    price: float


@dataclass(frozen=True, slots=True)
class OrderEvent:
    order_id: str
    status: OrderStatus
    reason: str = ""


class BrokerPort(Protocol):
    @property
    def now(self) -> pd.Timestamp: ...

    @property
    def trading_day(self) -> date: ...

    @property
    def cash(self) -> float: ...

    def position_of(self, symbol: str) -> float: ...

    def available_of(self, symbol: str) -> float: ...

    def place_order(self, side: OrderSide, quantity: int, tag: str) -> str: ...
