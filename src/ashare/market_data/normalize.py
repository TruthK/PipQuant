"""BaoStock response normalization.

The source adapter owns BaoStock's string format; this module owns the
project's bar schema.  Raw prices are kept; stock adjustment factors are
stored per bar.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date

import pandas as pd

from ..shared import now_local

DAILY_FIELDS = [
    "date",
    "code",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "adjustflag",
]


MINUTE_FIELDS = [
    "date",
    "time",
    "code",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "adjustflag",
]


def empty_bars(timeframe: str, symbol: str) -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "symbol",
            "timeframe",
            "bar_time",
            "trade_date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "amount",
            "volume_unit",
            "price_basis",
            "adjustment_factor",
            "source",
            "fetched_at",
        ]
    )


def normalize_baostock_daily(
    rows: Sequence[Sequence[str]],
    fields: Sequence[str],
    symbol: str,
    factors: pd.Series | None = None,
) -> pd.DataFrame:
    if not rows:
        return empty_bars("1d", symbol)
    frame = pd.DataFrame(rows, columns=list(fields))
    frame = frame.rename(columns={"date": "trade_date", "code": "source_code"})
    frame["symbol"] = symbol
    frame["timeframe"] = "1d"
    frame["trade_date"] = pd.to_datetime(frame["trade_date"]).dt.date
    frame["bar_time"] = pd.to_datetime(frame["trade_date"]) + pd.offsets.Hour(15)
    for column in ("open", "high", "low", "close", "volume", "amount"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["volume_unit"] = "shares"
    frame["price_basis"] = "raw"
    frame["source"] = "baostock"
    frame["fetched_at"] = now_local()
    frame["adjustment_factor"] = _map_adjustment_factors(frame["trade_date"], factors)
    return _select_bar_columns(frame)


def normalize_baostock_minutes(
    rows: Sequence[Sequence[str]],
    fields: Sequence[str],
    symbol: str,
) -> pd.DataFrame:
    if not rows:
        return empty_bars("5m", symbol)
    frame = pd.DataFrame(rows, columns=list(fields))
    frame = frame.rename(columns={"date": "trade_date", "code": "source_code"})
    frame["symbol"] = symbol
    frame["timeframe"] = "5m"
    frame["trade_date"] = pd.to_datetime(frame["trade_date"]).dt.date
    # BaoStock time format: YYYYMMDDHHMMSSsss; keep the second-level end time.
    frame["bar_time"] = pd.to_datetime(
        frame["time"].astype(str).str.slice(0, 14),
        format="%Y%m%d%H%M%S",
        errors="coerce",
    )
    for column in ("open", "high", "low", "close", "volume", "amount"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["volume_unit"] = "shares"
    frame["price_basis"] = "raw"
    frame["adjustment_factor"] = 1.0
    frame["source"] = "baostock"
    frame["fetched_at"] = now_local()
    return _select_bar_columns(frame)


def _map_adjustment_factors(
    trade_dates: Iterable[date], factors: pd.Series | None
) -> list[float]:
    values = list(trade_dates)
    if factors is None or factors.empty:
        return [1.0] * len(values)
    mapping = factors.to_dict()
    return [float(mapping.get(value, 1.0)) for value in values]


def _select_bar_columns(frame: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "symbol",
        "timeframe",
        "bar_time",
        "trade_date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "volume_unit",
        "price_basis",
        "adjustment_factor",
        "source",
        "fetched_at",
    ]
    return frame[columns].reset_index(drop=True)
