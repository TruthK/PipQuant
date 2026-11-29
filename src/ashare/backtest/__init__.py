"""Backtest execution context.

The package root is the public interface.  Strategy plugins implement
``TradePolicy`` and are passed through ``run_backtest(policy_factory=...)``;
they receive ``BacktestDeps`` and a ``BrokerPort``.
"""

from __future__ import annotations

from ..shared import BacktestSettings
from .broker import BarEvent, BrokerPort, OrderEvent, OrderStatus, TradeEvent
from .metrics import group_trades_by_state
from .policies import POLICY_FACTORIES, StateBaselinePolicy, TTradePolicy
from .policy import TradePolicy
from .runner import run_backtest
from .types import BacktestDeps, BacktestError, BacktestSummary

__all__ = [
    "POLICY_FACTORIES",
    "BacktestDeps",
    "BacktestError",
    "BacktestSettings",
    "BacktestSummary",
    "BarEvent",
    "BrokerPort",
    "OrderEvent",
    "OrderStatus",
    "StateBaselinePolicy",
    "TTradePolicy",
    "TradeEvent",
    "TradePolicy",
    "group_trades_by_state",
    "run_backtest",
]
