"""Shared trend, stage and confidence vocabulary.

These names are the ubiquitous language of the analysis context.  Other
modules import them from the package root, not from this file.
"""

from __future__ import annotations

from ..shared import DEFAULT_ANALYSIS_SETTINGS

SMA_SHORT = 20


SMA_LONG = 60


RSI_PERIOD = 14


ATR_PERIOD = 14


TIMEFRAME_LABELS = {
    "1M": "月线",
    "1w": "周线",
    "1d": "日线",
    "5m": "5分钟",
}


TREND_UP = "上涨"


TREND_DOWN = "下跌"


TREND_RANGE = "震荡"


TREND_UNKNOWN = "状态不明"


BOTTOM_STAGES = ("B1", "B2", "B3", "B4", "B5")


TOP_WARNING_STAGES = frozenset({"T1", "T2"})
TOP_RISK_STAGES = frozenset({"T3", "T4"})


TOP_ACTIONABLE_STAGES = frozenset({"T1", "T2", "T3"})


BOTTOM_ACTIONABLE_STAGES = frozenset({"B3", "B4", "B5"})


BOTTOM_LATE_STAGES = frozenset({"B4", "B5"})
BOTTOM_EARLY_STAGES = frozenset({"B1", "B2", "B3"})
BOTTOM_REVERSAL_CONFLICT_STAGES = frozenset({"B3", "B4", "B5"})


REBOUND_ACTIONABLE_STAGES = frozenset({"R1", "R2", "R3", "R4"})

# R5 is the exhaustion point where selling strength is still timely.  R6
# confirms failure, but entering a new negative T after the breakdown is late;
# it is a bearish evaluation signal only.
REBOUND_NEGATIVE_TRADE_STAGES = frozenset({"R5"})

# Direction used by ex-post evaluation: an actionable rebound should rise,
# while an exhausted or failed rebound should fall.
REBOUND_DIRECTIONS = {
    "R1": 1,
    "R2": 1,
    "R3": 1,
    "R4": 1,
    "R5": -1,
    "R6": -1,
}


REVERSAL_ACTIONABLE = frozenset({"WATCH", "CANDIDATE", "EARLY_CONFIRMED"})


REVERSAL_CONFIRMED = frozenset({"EARLY_CONFIRMED", "CONFIRMED"})


CONF_HIGH = "HIGH"


CONF_MEDIUM = "MEDIUM"


CONF_LOW = "LOW"


CONF_INSUFFICIENT = "DATA_INSUFFICIENT"


DEFAULT_SETTINGS = DEFAULT_ANALYSIS_SETTINGS
