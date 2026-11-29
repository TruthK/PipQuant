"""A-share multi-timeframe state analysis.

The package root is the public interface.  Callers import from
``ashare.analysis`` and do not depend on the internal module layout.
"""

from __future__ import annotations

from ..shared import DEFAULT_MIN_BARS, AnalysisSettings
from .constants import (
    BOTTOM_ACTIONABLE_STAGES,
    BOTTOM_EARLY_STAGES,
    BOTTOM_LATE_STAGES,
    BOTTOM_REVERSAL_CONFLICT_STAGES,
    BOTTOM_STAGES,
    CONF_HIGH,
    CONF_INSUFFICIENT,
    CONF_LOW,
    CONF_MEDIUM,
    DEFAULT_SETTINGS,
    REBOUND_ACTIONABLE_STAGES,
    REBOUND_DIRECTIONS,
    REBOUND_NEGATIVE_TRADE_STAGES,
    REVERSAL_ACTIONABLE,
    REVERSAL_CONFIRMED,
    TIMEFRAME_LABELS,
    TOP_ACTIONABLE_STAGES,
    TOP_RISK_STAGES,
    TOP_WARNING_STAGES,
    TREND_DOWN,
    TREND_RANGE,
    TREND_UNKNOWN,
    TREND_UP,
)
from .evaluation import evaluate_state_signals, summarize_state_signals
from .features import calculate_features
from .intraday import IntradayFeatures, compute_intraday_features
from .pipeline import (
    analyze_daily_history,
    analyze_daily_state,
    analyze_symbol,
    analyze_universe,
    analyze_weekly_state,
)
from .relative import compute_relative_strength
from .state import AnalysisResult, StateResult, summarize_timeframes
from .timeframes import aggregate_bars, prepare_daily_bars

__all__ = [
    "BOTTOM_ACTIONABLE_STAGES",
    "BOTTOM_EARLY_STAGES",
    "BOTTOM_LATE_STAGES",
    "BOTTOM_REVERSAL_CONFLICT_STAGES",
    "BOTTOM_STAGES",
    "CONF_HIGH",
    "CONF_INSUFFICIENT",
    "CONF_LOW",
    "CONF_MEDIUM",
    "DEFAULT_MIN_BARS",
    "DEFAULT_SETTINGS",
    "REBOUND_ACTIONABLE_STAGES",
    "REBOUND_DIRECTIONS",
    "REBOUND_NEGATIVE_TRADE_STAGES",
    "REVERSAL_ACTIONABLE",
    "REVERSAL_CONFIRMED",
    "TIMEFRAME_LABELS",
    "TOP_ACTIONABLE_STAGES",
    "TOP_RISK_STAGES",
    "TOP_WARNING_STAGES",
    "TREND_DOWN",
    "TREND_RANGE",
    "TREND_UNKNOWN",
    "TREND_UP",
    "AnalysisResult",
    "AnalysisSettings",
    "IntradayFeatures",
    "StateResult",
    "aggregate_bars",
    "analyze_daily_history",
    "analyze_daily_state",
    "analyze_symbol",
    "analyze_universe",
    "analyze_weekly_state",
    "calculate_features",
    "compute_intraday_features",
    "compute_relative_strength",
    "evaluate_state_signals",
    "prepare_daily_bars",
    "summarize_state_signals",
    "summarize_timeframes",
]
