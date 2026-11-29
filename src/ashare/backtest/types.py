"""Backtest value objects and run-level dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from ..shared import AnalysisSettings, DecisionSettings, Instrument


class BacktestError(RuntimeError):
    """Raised when a backtest cannot be run safely."""


@dataclass
class BacktestSummary:
    symbol: str
    timeframe: str
    start: date
    end: date
    output_dir: Path
    metrics: dict[str, Any] = field(default_factory=dict)
    orders: pd.DataFrame = field(default_factory=pd.DataFrame)
    trades: pd.DataFrame = field(default_factory=pd.DataFrame)
    executions: pd.DataFrame = field(default_factory=pd.DataFrame)
    decisions: pd.DataFrame = field(default_factory=pd.DataFrame)
    equity_curve: pd.DataFrame = field(default_factory=pd.DataFrame)
    state_performance: pd.DataFrame = field(default_factory=pd.DataFrame)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class BacktestDeps:
    """Everything a trade policy needs, passed explicitly.

    Policies never read global state or DuckDB.  The runner builds this once
    and a future policy plugin receives the same contract.
    """

    symbol: str
    instrument: Instrument
    daily_bars: pd.DataFrame
    minute_bars: pd.DataFrame
    market_daily_bars: pd.DataFrame
    market_symbol: str
    industry_daily_bars: pd.DataFrame
    industry_symbol: str
    analysis_settings: AnalysisSettings
    decision_settings: DecisionSettings
    initial_base_lots: int
    max_position_pct: float
