"""Shared kernel: configuration, local time and A-share session rules.

These modules carry knowledge that every bounded context needs.  They do not
contain trading decisions, persistence or market-data access.
"""

from __future__ import annotations

from .config import (
    DEFAULT_ANALYSIS_SETTINGS,
    DEFAULT_BACKTEST_SETTINGS,
    DEFAULT_DECISION_SETTINGS,
    DEFAULT_MIN_BARS,
    AnalysisSettings,
    AppConfig,
    BacktestSettings,
    ConfigError,
    DataSettings,
    DecisionSettings,
    FeeConfig,
    Instrument,
    load_config,
    normalize_symbol,
    to_baostock_symbol,
)
from .sessions import SESSION_WINDOWS, is_session_label, session_labels_until
from .timeutils import (
    LOCAL_TIMEZONE,
    as_naive_timestamp,
    end_of_day,
    now_local,
)

__all__ = [
    "DEFAULT_ANALYSIS_SETTINGS",
    "DEFAULT_BACKTEST_SETTINGS",
    "DEFAULT_DECISION_SETTINGS",
    "DEFAULT_MIN_BARS",
    "LOCAL_TIMEZONE",
    "SESSION_WINDOWS",
    "AnalysisSettings",
    "AppConfig",
    "BacktestSettings",
    "ConfigError",
    "DataSettings",
    "DecisionSettings",
    "FeeConfig",
    "Instrument",
    "as_naive_timestamp",
    "end_of_day",
    "is_session_label",
    "load_config",
    "normalize_symbol",
    "now_local",
    "session_labels_until",
    "to_baostock_symbol",
]
