"""Daily-to-weekly/monthly aggregation and adjusted price preparation."""

from __future__ import annotations

import pandas as pd


def prepare_daily_bars(daily: pd.DataFrame) -> pd.DataFrame:
    """Add adjusted OHLC columns without discarding raw prices."""

    frame = daily.copy()
    if frame.empty:
        return frame
    frame = frame.sort_values("bar_time").reset_index(drop=True)
    factor = pd.to_numeric(
        frame.get("adjustment_factor", pd.Series(1.0, index=frame.index)),
        errors="coerce",
    ).fillna(1.0)
    factor = factor.where(factor > 0, 1.0)
    for column in ("open", "high", "low", "close"):
        frame[f"{column}_adj"] = pd.to_numeric(frame[column], errors="coerce") * factor
    frame["raw_close"] = pd.to_numeric(frame["close"], errors="coerce")
    return frame


def aggregate_bars(
    daily: pd.DataFrame,
    freq: str,
    drop_incomplete: bool = False,
    use_adjusted: bool = True,
) -> pd.DataFrame:
    """Aggregate daily bars to weekly (``1w``) or monthly (``1M``) bars.

    All periods except the last are complete because a later period exists.
    The last period is complete when the next business day starts a new week or
    month; otherwise it is the current, still-forming period.  The last period
    is never marked complete merely because it is last, so a Friday series
    keeps its finished week while a mid-week as-of cutoff drops it.
    """

    if freq not in {"1w", "1M"}:
        raise ValueError(f"不支持的聚合周期: {freq}")
    if daily is None or daily.empty:
        return _empty_aggregated(freq)

    frame = daily.copy()
    frame["_dt"] = pd.to_datetime(frame["trade_date"])
    frame = frame.sort_values("_dt").reset_index(drop=True)
    if freq == "1w":
        iso = frame["_dt"].dt.isocalendar()
        frame["_period"] = (
            iso["year"].astype(str) + "-" + iso["week"].astype(str).str.zfill(2)
        )
    else:
        frame["_period"] = frame["_dt"].dt.to_period("M").astype(str)

    adjusted = use_adjusted and {"open_adj", "high_adj", "low_adj", "close_adj"} <= set(
        frame.columns
    )
    price_columns = (
        ("open_adj", "high_adj", "low_adj", "close_adj")
        if adjusted
        else ("open", "high", "low", "close")
    )

    rows: list[dict] = []
    for _, group in frame.groupby("_period", sort=True):
        first = group.iloc[0]
        last = group.iloc[-1]
        rows.append(
            {
                "symbol": first["symbol"],
                "timeframe": freq,
                "bar_time": pd.Timestamp(last["trade_date"]) + pd.offsets.Hour(15),
                "trade_date": pd.Timestamp(last["trade_date"]).date(),
                "period_start": pd.Timestamp(first["trade_date"]).date(),
                "period_end": pd.Timestamp(last["trade_date"]).date(),
                "open": float(first[price_columns[0]]),
                "high": float(group[price_columns[1]].max()),
                "low": float(group[price_columns[2]].min()),
                "close": float(last[price_columns[3]]),
                "raw_close": float(last.get("raw_close", last[price_columns[3]])),
                "volume": float(pd.to_numeric(group["volume"], errors="coerce").sum()),
                "amount": float(pd.to_numeric(group["amount"], errors="coerce").sum()),
                "volume_unit": first.get("volume_unit", "shares"),
                "price_basis": "adjusted"
                if adjusted
                else first.get("price_basis", "raw"),
                "adjustment_factor": 1.0,
                "source": "aggregated",
                "fetched_at": pd.Timestamp.now(),
                "period_bars": len(group),
            }
        )

    result = pd.DataFrame(rows)
    if result.empty:
        return _empty_aggregated(freq)
    result["is_complete"] = True
    last_index = result.index[-1]
    last_date = pd.Timestamp(result.loc[last_index, "trade_date"])
    result.loc[last_index, "is_complete"] = _period_complete(last_date, freq)
    if drop_incomplete:
        result = result[result["is_complete"]].reset_index(drop=True)
    return result


def _period_complete(last_date: pd.Timestamp, freq: str) -> bool:
    next_business_day = last_date + pd.offsets.BDay(1)
    if freq == "1w":
        return _iso_week(last_date) != _iso_week(next_business_day)
    return last_date.to_period("M") != next_business_day.to_period("M")


def _iso_week(value: pd.Timestamp) -> tuple[int, int]:
    iso = value.isocalendar()
    return int(iso.year), int(iso.week)


def _empty_aggregated(freq: str) -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "symbol",
            "timeframe",
            "bar_time",
            "trade_date",
            "period_start",
            "period_end",
            "open",
            "high",
            "low",
            "close",
            "raw_close",
            "volume",
            "amount",
            "volume_unit",
            "price_basis",
            "adjustment_factor",
            "source",
            "fetched_at",
            "period_bars",
            "is_complete",
        ]
    )
