"""Market data contracts shared by sources, validation and update."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Self

import pandas as pd

from ..shared import Instrument


class MarketDataError(RuntimeError):
    """Raised when a market data source cannot satisfy a request."""


@dataclass
class DataIssue:
    symbol: str
    timeframe: str
    code: str
    severity: str  # error / warning
    message: str
    bar_time: pd.Timestamp | None = None
    row_index: int | None = None


@dataclass
class Coverage:
    symbol: str
    timeframe: str
    requested_start: date | None
    requested_end: date | None
    actual_start: date | None
    actual_end: date | None
    row_count: int
    status: str  # success / partial / failed
    source: str
    issue_codes: list[str] = field(default_factory=list)


@dataclass
class UpdateSummary:
    run_id: str
    status: str
    rows_written: int
    coverage: list[Coverage]
    issues: list[DataIssue]


class MarketDataSource(ABC):
    """Contract for a market data provider.

    ``source_name`` is written to ``data_updates`` so provenance stays truthful
    for every provider.  Implementations own login/session handling.
    ``fetch_*`` returns normalized bars in the project's schema.  A new
    provider (for example CNEquity) only needs to implement these two methods
    to plug into ``update_market_data``.
    """

    source_name: str = "unknown"

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    @abstractmethod
    def fetch_daily(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame: ...

    @abstractmethod
    def fetch_minutes(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame: ...
