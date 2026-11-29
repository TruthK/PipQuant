"""Market data acquisition, normalization, validation and update.

Callers import from ``ashare.market_data``; the package root is the public
interface.  New providers implement :class:`MarketDataSource` and plug into
``update_market_data`` without touching analysis or backtest code.
"""

from __future__ import annotations

from .baostock import BaoStockSource
from .importer import import_minutes_file
from .normalize import (
    DAILY_FIELDS,
    MINUTE_FIELDS,
    normalize_baostock_daily,
    normalize_baostock_minutes,
)
from .quality import filter_valid_bars, validate_bars
from .types import (
    Coverage,
    DataIssue,
    MarketDataError,
    MarketDataSource,
    UpdateSummary,
)
from .update import update_market_data

__all__ = [
    "DAILY_FIELDS",
    "MINUTE_FIELDS",
    "BaoStockSource",
    "Coverage",
    "DataIssue",
    "MarketDataError",
    "MarketDataSource",
    "UpdateSummary",
    "filter_valid_bars",
    "import_minutes_file",
    "normalize_baostock_daily",
    "normalize_baostock_minutes",
    "update_market_data",
    "validate_bars",
]
