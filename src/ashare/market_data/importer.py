"""Optional CNEquity/TDX minute file import.

The importer does not call CNEquity itself; the user exports a file and keeps
the optional supplement outside the main data path.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pandas as pd

from ..shared import normalize_symbol, now_local
from ..storage import record_data_updates, upsert_bars
from .quality import filter_valid_bars
from .types import MarketDataError


def import_minutes_file(
    path: str | Path,
    symbol: str,
    db_path: str | Path,
    timeframe: str = "5m",
    volume_unit: str = "shares",
    column_map: Mapping[str, str] | None = None,
) -> int:
    """Import a CNEquity/TDX minute export.

    The importer accepts CSV or Parquet files with a date/datetime column and
    OHLCV columns.  It does not install or call CNEquity itself; this keeps the
    optional supplement outside the main data path and avoids guessing an
    external package's on-disk format.
    """

    allowed_units = {"shares", "lots", "source_unit"}
    if volume_unit not in allowed_units:
        raise ValueError(
            f"未知成交量单位 {volume_unit!r}，必须是 {sorted(allowed_units)}"
        )
    source_path = Path(path)
    if not source_path.exists():
        raise FileNotFoundError(source_path)
    if source_path.suffix.lower() in {".parquet", ".pq"}:
        frame = pd.read_parquet(source_path)
    else:
        frame = pd.read_csv(source_path)
    mapping = dict(column_map or {})
    frame = frame.rename(columns=mapping)
    if "datetime" in frame.columns:
        stamps = pd.to_datetime(frame["datetime"])
    elif "time" in frame.columns:
        stamps = pd.to_datetime(frame["time"])
    elif "date" in frame.columns:
        stamps = pd.to_datetime(frame["date"])
    else:
        raise ValueError("分钟数据文件缺少 date/datetime/time 列")
    normalized_symbol = normalize_symbol(symbol)
    result = pd.DataFrame(
        {
            "symbol": normalized_symbol,
            "timeframe": timeframe,
            "bar_time": stamps,
            "trade_date": stamps.dt.date,
            "open": pd.to_numeric(frame["open"], errors="coerce"),
            "high": pd.to_numeric(frame["high"], errors="coerce"),
            "low": pd.to_numeric(frame["low"], errors="coerce"),
            "close": pd.to_numeric(frame["close"], errors="coerce"),
            "volume": pd.to_numeric(frame.get("volume", 0), errors="coerce"),
            "amount": pd.to_numeric(frame.get("amount", 0), errors="coerce"),
            "volume_unit": volume_unit,
            "price_basis": "raw",
            "adjustment_factor": 1.0,
            "source": "cnequity_import",
            "fetched_at": now_local(),
        }
    )
    clean, _ = filter_valid_bars(result, timeframe)
    if clean.empty:
        raise MarketDataError("导入文件没有任何通过质量检查的分钟 K 线")
    written = upsert_bars(db_path, clean)
    bar_times = pd.to_datetime(clean["bar_time"])
    fetched_at = now_local()
    record_data_updates(
        db_path,
        [
            {
                "run_id": (
                    f"import-{fetched_at:%Y%m%d%H%M%S}-{normalized_symbol}-{timeframe}"
                ),
                "symbol": normalized_symbol,
                "timeframe": timeframe,
                "source": "cnequity_import",
                "requested_start": bar_times.min().date(),
                "requested_end": bar_times.max().date(),
                "actual_start": bar_times.min().date(),
                "actual_end": bar_times.max().date(),
                "row_count": written,
                "status": "success",
                "issue_summary": "",
                "fetched_at": fetched_at,
            }
        ],
    )
    return written
