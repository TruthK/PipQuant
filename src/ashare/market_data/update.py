"""Incremental update orchestration.

A failure in one instrument or timeframe never aborts the rest of the run.
The source is polymorphic: BaoStock today, another provider later.
"""

from __future__ import annotations

import time as time_module
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from ..shared import AppConfig, ConfigError, Instrument, normalize_symbol, now_local
from ..storage import init_db, latest_bar_time, record_data_updates, upsert_bars
from .baostock import BaoStockSource
from .quality import filter_valid_bars
from .types import Coverage, DataIssue, MarketDataSource, UpdateSummary


def update_market_data(
    config: AppConfig,
    start: date | None = None,
    end: date | None = None,
    daily_only: bool = False,
    minute_only: bool = False,
    symbols: Sequence[str] | None = None,
    source: MarketDataSource | None = None,
    db_path: str | Path | None = None,
) -> UpdateSummary:
    """Update daily and/or 5-minute bars for the configured universe.

    Incremental runs start ``data.overlap_days`` calendar days before the latest
    stored bar; explicit ``start`` is honoured as-is.  A failure in one
    instrument or timeframe never aborts the remaining work.
    """

    if daily_only and minute_only:
        raise ValueError("daily_only 和 minute_only 不能同时为真")
    path = Path(db_path) if db_path is not None else config.db_path
    init_db(path)
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    requested_end = end or date.today()

    selected = list(config.instruments)
    if symbols:
        requested = {normalize_symbol(s) for s in symbols}
        unknown = requested - {i.symbol for i in selected}
        if unknown:
            raise ConfigError(f"证券不在证券池中: {sorted(unknown)}")
        selected = [i for i in selected if i.symbol in requested]

    issues: list[DataIssue] = []
    coverage: list[Coverage] = []
    update_rows: list[dict[str, Any]] = []
    rows_written = 0

    context: MarketDataSource = source if source is not None else BaoStockSource()
    with context as client:
        for instrument in selected:
            if not minute_only:
                cov, written, new_issues, update_row = _update_one(
                    path,
                    config,
                    client,
                    instrument,
                    "1d",
                    start,
                    requested_end,
                    run_id,
                )
                coverage.append(cov)
                issues.extend(new_issues)
                rows_written += written
                update_rows.append(update_row)
            if instrument.minute_enabled and not daily_only:
                cov, written, new_issues, update_row = _update_one(
                    path,
                    config,
                    client,
                    instrument,
                    "5m",
                    start,
                    requested_end,
                    run_id,
                )
                coverage.append(cov)
                issues.extend(new_issues)
                rows_written += written
                update_rows.append(update_row)

    if update_rows:
        record_data_updates(path, update_rows)
    statuses = {c.status for c in coverage}
    if not statuses or statuses == {"success"}:
        status = "success"
    elif statuses == {"failed"}:
        status = "failed"
    else:
        status = "partial"
    return UpdateSummary(
        run_id=run_id,
        status=status,
        rows_written=rows_written,
        coverage=coverage,
        issues=issues,
    )


def _update_one(
    db_path: Path,
    config: AppConfig,
    source: MarketDataSource,
    instrument: Instrument,
    timeframe: str,
    explicit_start: date | None,
    requested_end: date,
    run_id: str,
) -> tuple[Coverage, int, list[DataIssue], dict[str, Any]]:
    requested_start = _requested_start(
        db_path, config, instrument, timeframe, explicit_start
    )
    issues: list[DataIssue] = []
    try:
        if timeframe == "1d":
            raw = _call_with_retry(
                lambda: source.fetch_daily(instrument, requested_start, requested_end),
                config.data.request_retries,
                config.data.request_pause_seconds,
            )
        else:
            raw = _call_with_retry(
                lambda: source.fetch_minutes(
                    instrument, requested_start, requested_end
                ),
                config.data.request_retries,
                config.data.request_pause_seconds,
            )
    except Exception as exc:  # noqa: BLE001 - isolate one symbol/timeframe failure
        issue = DataIssue(
            symbol=instrument.symbol,
            timeframe=timeframe,
            code="FETCH_ERROR",
            severity="error",
            message=f"取数失败: {exc}",
        )
        issues.append(issue)
        coverage = Coverage(
            instrument.symbol,
            timeframe,
            requested_start,
            requested_end,
            None,
            None,
            0,
            "failed",
            source.source_name,
            [issue.code],
        )
        return coverage, 0, issues, _update_row(run_id, coverage)

    if raw is None or raw.empty:
        severity = "error" if timeframe == "1d" else "warning"
        code = "EMPTY_DAILY" if timeframe == "1d" else "EMPTY_MINUTE"
        issue = DataIssue(
            symbol=instrument.symbol,
            timeframe=timeframe,
            code=code,
            severity=severity,
            message=f"{timeframe} 数据源返回空数据（请求 {requested_start} ~ {requested_end}）",
        )
        issues.append(issue)
        status = "failed" if timeframe == "1d" else "partial"
        coverage = Coverage(
            instrument.symbol,
            timeframe,
            requested_start,
            requested_end,
            None,
            None,
            0,
            status,
            source.source_name,
            [issue.code],
        )
        return coverage, 0, issues, _update_row(run_id, coverage)

    clean, validation_issues = filter_valid_bars(raw, timeframe)
    issues.extend(validation_issues)
    if clean.empty:
        issue = DataIssue(
            symbol=instrument.symbol,
            timeframe=timeframe,
            code="NO_VALID_BARS",
            severity="error",
            message="所有返回数据均未通过质量检查",
        )
        issues.append(issue)
        coverage = Coverage(
            instrument.symbol,
            timeframe,
            requested_start,
            requested_end,
            None,
            None,
            0,
            "failed",
            source.source_name,
            [issue.code],
        )
        return coverage, 0, issues, _update_row(run_id, coverage)

    try:
        written = upsert_bars(db_path, clean)
    except Exception as exc:  # noqa: BLE001 - isolate one provider's bad schema/write
        issue = DataIssue(
            symbol=instrument.symbol,
            timeframe=timeframe,
            code="WRITE_ERROR",
            severity="error",
            message=f"写入失败，数据源返回的 bar 可能不符合契约: {exc}",
        )
        issues.append(issue)
        coverage = Coverage(
            instrument.symbol,
            timeframe,
            requested_start,
            requested_end,
            None,
            None,
            0,
            "failed",
            source.source_name,
            [issue.code],
        )
        return coverage, 0, issues, _update_row(run_id, coverage)
    actual_start = pd.to_datetime(clean["trade_date"]).min().date()
    actual_end = pd.to_datetime(clean["trade_date"]).max().date()
    codes = sorted({issue.code for issue in validation_issues})
    status = (
        "success"
        if all(issue.severity != "error" for issue in validation_issues)
        else "partial"
    )
    coverage = Coverage(
        instrument.symbol,
        timeframe,
        requested_start,
        requested_end,
        actual_start,
        actual_end,
        written,
        status,
        source.source_name,
        codes,
    )
    return coverage, written, issues, _update_row(run_id, coverage)


def _requested_start(
    db_path: Path,
    config: AppConfig,
    instrument: Instrument,
    timeframe: str,
    explicit_start: date | None,
) -> date:
    if explicit_start is not None:
        return explicit_start
    latest = latest_bar_time(db_path, instrument.symbol, timeframe)
    if latest is not None:
        return max(
            config.data.start_date,
            latest.date() - timedelta(days=config.data.overlap_days),
        )
    return config.data.start_date


def _call_with_retry(func: Any, retries: int, pause: float) -> pd.DataFrame:
    last_error: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            return func()
        except Exception as exc:  # noqa: BLE001 - retry any provider/network failure
            last_error = exc
            if attempt + 1 < retries and pause > 0:
                time_module.sleep(pause)
    assert last_error is not None
    raise last_error


def _update_row(run_id: str, coverage: Coverage) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "symbol": coverage.symbol,
        "timeframe": coverage.timeframe,
        "source": coverage.source,
        "requested_start": coverage.requested_start,
        "requested_end": coverage.requested_end,
        "actual_start": coverage.actual_start,
        "actual_end": coverage.actual_end,
        "row_count": coverage.row_count,
        "status": coverage.status,
        "issue_summary": ";".join(coverage.issue_codes),
        "fetched_at": now_local(),
    }
