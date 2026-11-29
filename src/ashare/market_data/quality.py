"""Bar quality checks and minute/daily volume reconciliation."""

from __future__ import annotations

import pandas as pd

from ..shared import is_session_label
from .types import DataIssue


def validate_bars(
    bars: pd.DataFrame,
    timeframe: str | None = None,
    daily_bars: pd.DataFrame | None = None,
) -> list[DataIssue]:
    """Check duplicate keys, OHLC legality, units and trading sessions.

    This is intentionally not a general-purpose validator.  It only reports
    conditions that would corrupt analysis or reconciliation.
    """

    if bars is None or bars.empty:
        return []
    if timeframe is None:
        if "timeframe" in bars.columns and not bars["timeframe"].empty:
            timeframe = str(bars["timeframe"].iloc[0])
        else:
            timeframe = "1d"
    issues: list[DataIssue] = []
    symbol_default = str(bars["symbol"].iloc[0]) if "symbol" in bars.columns else ""

    # Duplicate primary keys: the store will upsert, but the event is recorded.
    if {"symbol", "timeframe", "bar_time"} <= set(bars.columns):
        duplicated = bars.duplicated(
            subset=["symbol", "timeframe", "bar_time"], keep=False
        )
        if duplicated.any():
            for _, group in bars.loc[duplicated].groupby(
                ["symbol", "timeframe", "bar_time"]
            ):
                first = group.iloc[0]
                issues.append(
                    DataIssue(
                        symbol=str(first["symbol"]),
                        timeframe=str(first["timeframe"]),
                        code="DUPLICATE_KEY",
                        severity="warning",
                        message=f"重复主键: {first['bar_time']}",
                        bar_time=pd.Timestamp(first["bar_time"]),
                    )
                )

    for index, row in bars.iterrows():
        symbol = str(row.get("symbol", symbol_default))
        bar_time = pd.to_datetime(row.get("bar_time"), errors="coerce")
        prices = {
            key: pd.to_numeric(row.get(key), errors="coerce")
            for key in ("open", "high", "low", "close")
        }
        ohlc_invalid = any(pd.isna(value) or value <= 0 for value in prices.values())
        if not ohlc_invalid:
            ohlc_invalid = not (
                prices["high"] >= max(prices["open"], prices["close"], prices["low"])
                and prices["low"]
                <= min(prices["open"], prices["close"], prices["high"])
            )
        if ohlc_invalid:
            issues.append(
                DataIssue(
                    symbol=symbol,
                    timeframe=timeframe,
                    code="OHLC_INVALID",
                    severity="error",
                    message=f"OHLC 关系不合法: {prices}",
                    bar_time=bar_time if pd.notna(bar_time) else None,
                    row_index=int(index),
                )
            )

        for column in ("volume", "amount"):
            value = pd.to_numeric(row.get(column), errors="coerce")
            if pd.notna(value) and value < 0:
                issues.append(
                    DataIssue(
                        symbol=symbol,
                        timeframe=timeframe,
                        code="NEGATIVE_VOLUME",
                        severity="error",
                        message=f"{column} 为负数: {value}",
                        bar_time=bar_time if pd.notna(bar_time) else None,
                        row_index=int(index),
                    )
                )

        if pd.isna(bar_time):
            issues.append(
                DataIssue(
                    symbol=symbol,
                    timeframe=timeframe,
                    code="INVALID_TIMESTAMP",
                    severity="error",
                    message="bar_time 无法解析",
                    row_index=int(index),
                )
            )
            continue

        if timeframe == "1d" and bar_time.time().strftime("%H:%M") != "15:00":
            issues.append(
                DataIssue(
                    symbol=symbol,
                    timeframe=timeframe,
                    code="DAILY_BAR_TIME",
                    severity="warning",
                    message=f"日线 bar_time 不是 15:00: {bar_time}",
                    bar_time=bar_time,
                    row_index=int(index),
                )
            )
        elif timeframe == "5m":
            label = bar_time.strftime("%H:%M")
            if not is_session_label(label) or bar_time.minute % 5 != 0:
                issues.append(
                    DataIssue(
                        symbol=symbol,
                        timeframe=timeframe,
                        code="OUTSIDE_SESSION",
                        severity="warning",
                        message=f"5分钟 K 线不在交易时段或不是 5 分钟边界: {bar_time}",
                        bar_time=bar_time,
                        row_index=int(index),
                    )
                )

    if timeframe == "5m" and daily_bars is not None and not daily_bars.empty:
        issues.extend(_reconcile_minute_volume(bars, daily_bars))
    return issues


def _reconcile_minute_volume(
    minute_bars: pd.DataFrame, daily_bars: pd.DataFrame
) -> list[DataIssue]:
    if not {"trade_date", "volume", "volume_unit"} <= set(minute_bars.columns):
        return []
    if not {"trade_date", "volume", "volume_unit"} <= set(daily_bars.columns):
        return []
    minute_units = set(minute_bars["volume_unit"].dropna().astype(str).unique())
    daily_units = set(daily_bars["volume_unit"].dropna().astype(str).unique())
    if minute_units != daily_units or not minute_units:
        return []
    if {"source"} <= set(minute_bars.columns) and {"source"} <= set(daily_bars.columns):
        minute_sources = set(minute_bars["source"].dropna().astype(str).unique())
        daily_sources = set(daily_bars["source"].dropna().astype(str).unique())
        if minute_sources != daily_sources:
            return []
    errors: list[DataIssue] = []
    minute_sum = (
        minute_bars.assign(_date=pd.to_datetime(minute_bars["trade_date"]).dt.date)
        .groupby("_date")["volume"]
        .sum()
    )
    daily = daily_bars.assign(_date=pd.to_datetime(daily_bars["trade_date"]).dt.date)
    daily_map = {
        row["_date"]: float(row["volume"])
        for _, row in daily.drop_duplicates("_date", keep="last").iterrows()
    }
    for trade_date, minute_volume in minute_sum.items():
        daily_volume = daily_map.get(trade_date)
        if daily_volume is None or daily_volume <= 0 or minute_volume <= 0:
            continue
        diff = abs(float(minute_volume) - daily_volume) / daily_volume
        if diff > 0.01:
            errors.append(
                DataIssue(
                    symbol=str(minute_bars["symbol"].iloc[0]),
                    timeframe="5m",
                    code="VOLUME_MISMATCH",
                    severity="warning",
                    message=(
                        f"{trade_date} 5分钟成交量合计 {minute_volume:.0f} "
                        f"与日线 {daily_volume:.0f} 相差 {diff:.1%}"
                    ),
                )
            )
    return errors


def filter_valid_bars(
    bars: pd.DataFrame, timeframe: str
) -> tuple[pd.DataFrame, list[DataIssue]]:
    issues = validate_bars(bars, timeframe=timeframe)
    drop_indexes = {
        issue.row_index
        for issue in issues
        if issue.severity == "error" and issue.row_index is not None
    }
    clean = bars.drop(index=list(drop_indexes), errors="ignore").reset_index(drop=True)
    return clean, issues
