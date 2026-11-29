"""BaoStock data source adapter.

One login is shared by every request in an update run.  Retry and failure
isolation live in the update module, not here.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import date
from typing import Any, Self

import baostock as bs
import pandas as pd

from ..shared import Instrument, to_baostock_symbol
from .normalize import (
    DAILY_FIELDS,
    MINUTE_FIELDS,
    empty_bars,
    normalize_baostock_daily,
    normalize_baostock_minutes,
)
from .types import MarketDataError, MarketDataSource

logger = logging.getLogger(__name__)


class BaoStockSource(MarketDataSource):
    """BaoStock adapter.

    A single login is shared by all requests in one update run.  The adapter
    converts BaoStock's strings to the project's bar schema and keeps raw prices;
    stock adjustment factors are stored per bar for later analysis.
    """

    source_name = "baostock"

    def __enter__(self) -> Self:
        result = bs.login()
        if result.error_code != "0":
            raise MarketDataError(f"BaoStock 登录失败: {result.error_msg}")
        return self

    def __exit__(self, *exc: object) -> bool:
        try:
            bs.logout()
        except Exception:  # logout failure must not mask the update result
            logger.debug("BaoStock logout failed", exc_info=True)
        return False

    def fetch_daily(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame:
        code = to_baostock_symbol(instrument.symbol)
        result = bs.query_history_k_data_plus(
            code,
            ",".join(DAILY_FIELDS),
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            frequency="d",
            adjustflag="3",  # raw prices; adjustment factors are fetched separately
        )
        if result.error_code != "0":
            raise MarketDataError(
                f"{instrument.symbol} 日线请求失败: {result.error_msg}"
            )
        rows = _result_rows(result)
        factors = self._hfq_factors(instrument, start, end, rows)
        return normalize_baostock_daily(rows, DAILY_FIELDS, instrument.symbol, factors)

    def fetch_minutes(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame:
        if instrument.asset_type == "index":
            return empty_bars("5m", instrument.symbol)
        code = to_baostock_symbol(instrument.symbol)
        result = bs.query_history_k_data_plus(
            code,
            ",".join(MINUTE_FIELDS),
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            frequency="5",
            adjustflag="3",
        )
        if result.error_code != "0":
            raise MarketDataError(
                f"{instrument.symbol} 5分钟请求失败: {result.error_msg}"
            )
        rows = _result_rows(result)
        return normalize_baostock_minutes(rows, MINUTE_FIELDS, instrument.symbol)

    def _hfq_factors(
        self,
        instrument: Instrument,
        start: date,
        end: date,
        raw_rows: Sequence[Sequence[str]],
    ) -> pd.Series:
        """Per-trade-date factor from BaoStock back-adjusted close / raw close.

        Using the price ratio avoids the ambiguous "factor before the first
        event" fill.  A cumulative factor event table cannot tell us the factor
        for dates before its first row, but the hfq series can.
        """

        if instrument.asset_type != "stock" or not raw_rows:
            return pd.Series(dtype=float)
        code = to_baostock_symbol(instrument.symbol)
        result = bs.query_history_k_data_plus(
            code,
            "date,close",
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            frequency="d",
            adjustflag="1",
        )
        if result.error_code != "0":
            raise MarketDataError(
                f"{instrument.symbol} 后复权数据请求失败: {result.error_msg}"
            )
        hfq_rows = _result_rows(result)
        if not hfq_rows:
            raise MarketDataError(f"{instrument.symbol} 后复权数据为空")
        hfq = {row[0]: float(row[1]) for row in hfq_rows if row[1]}
        date_index = DAILY_FIELDS.index("date")
        close_index = DAILY_FIELDS.index("close")
        factors = {}
        for row in raw_rows:
            trade_date = row[date_index]
            raw_close = float(row[close_index]) if row[close_index] else 0.0
            adjusted_close = hfq.get(trade_date, 0.0)
            if raw_close > 0 and adjusted_close > 0:
                factors[date.fromisoformat(trade_date)] = adjusted_close / raw_close
        return pd.Series(factors, dtype=float)


def _result_rows(result: Any) -> list[list[str]]:
    rows: list[list[str]] = []
    while result.next():
        rows.append(result.get_row_data())
    return rows
