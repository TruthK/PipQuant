"""DuckDB persistence.

Only three tables are kept: ``bars``, ``data_updates`` and ``analysis_states``.
There is intentionally no repository interface: DuckDB is the only storage
implementation in this version.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd

from ..shared import end_of_day as end_of_day_timestamp
from ..shared import now_local
from .state_record import STATE_COLUMNS

BAR_COLUMNS = [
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


UPDATE_COLUMNS = [
    "run_id",
    "symbol",
    "timeframe",
    "source",
    "requested_start",
    "requested_end",
    "actual_start",
    "actual_end",
    "row_count",
    "status",
    "issue_summary",
    "fetched_at",
]


_SCHEMA = """
CREATE TABLE IF NOT EXISTS bars (
    symbol VARCHAR NOT NULL,
    timeframe VARCHAR NOT NULL,
    bar_time TIMESTAMP NOT NULL,
    trade_date DATE NOT NULL,
    open DOUBLE NOT NULL,
    high DOUBLE NOT NULL,
    low DOUBLE NOT NULL,
    close DOUBLE NOT NULL,
    volume DOUBLE,
    amount DOUBLE,
    volume_unit VARCHAR,
    price_basis VARCHAR,
    adjustment_factor DOUBLE,
    source VARCHAR,
    fetched_at TIMESTAMP,
    PRIMARY KEY (symbol, timeframe, bar_time)
);

CREATE TABLE IF NOT EXISTS data_updates (
    run_id VARCHAR NOT NULL,
    symbol VARCHAR NOT NULL,
    timeframe VARCHAR NOT NULL,
    source VARCHAR,
    requested_start DATE,
    requested_end DATE,
    actual_start DATE,
    actual_end DATE,
    row_count BIGINT,
    status VARCHAR,
    issue_summary VARCHAR,
    fetched_at TIMESTAMP,
    PRIMARY KEY (run_id, symbol, timeframe)
);

CREATE TABLE IF NOT EXISTS analysis_states (
    symbol VARCHAR NOT NULL,
    timeframe VARCHAR NOT NULL,
    as_of TIMESTAMP NOT NULL,
    trend VARCHAR,
    top_stage VARCHAR,
    bottom_stage VARCHAR,
    rebound_stage VARCHAR,
    reversal_direction VARCHAR,
    reversal_level VARCHAR,
    confidence VARCHAR,
    evidence_json VARCHAR,
    risk_json VARCHAR,
    state_change_json VARCHAR,
    relative_strength_json VARCHAR,
    rule_version VARCHAR NOT NULL,
    PRIMARY KEY (symbol, timeframe, as_of, rule_version)
);
"""


@contextmanager
def connect(db_path: str | Path) -> Iterator[duckdb.DuckDBPyConnection]:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    try:
        yield con
    finally:
        con.close()


def init_db(db_path: str | Path) -> None:
    with connect(db_path) as con:
        con.execute(_SCHEMA)


def upsert_bars(db_path: str | Path, bars: pd.DataFrame) -> int:
    if bars is None or bars.empty:
        return 0
    frame = _normalize_bars_frame(bars)
    init_db(db_path)
    with connect(db_path) as con:
        con.register("bars_input", frame)
        con.execute(
            f"""
            INSERT OR REPLACE INTO bars ({", ".join(BAR_COLUMNS)})
            SELECT {", ".join(BAR_COLUMNS)} FROM bars_input
            """
        )
        con.unregister("bars_input")
    return len(frame)


def load_bars(
    db_path: str | Path,
    symbol: str,
    timeframe: str,
    start: date | datetime | str | None = None,
    end: date | datetime | str | None = None,
) -> pd.DataFrame:
    init_db(db_path)
    clauses = ["symbol = ?", "timeframe = ?"]
    params: list[object] = [symbol, timeframe]
    if start is not None:
        clauses.append("bar_time >= ?")
        params.append(_as_timestamp(start))
    if end is not None:
        clauses.append("bar_time <= ?")
        params.append(_as_timestamp(end, end_of_day=True))
    query = "SELECT * FROM bars WHERE " + " AND ".join(clauses) + " ORDER BY bar_time"
    with connect(db_path) as con:
        frame = con.execute(query, params).fetchdf()
    if not frame.empty:
        frame["bar_time"] = pd.to_datetime(frame["bar_time"])
        frame["trade_date"] = pd.to_datetime(frame["trade_date"]).dt.date
    return frame


def latest_bar_time(
    db_path: str | Path, symbol: str, timeframe: str
) -> pd.Timestamp | None:
    init_db(db_path)
    with connect(db_path) as con:
        row = con.execute(
            "SELECT max(bar_time) FROM bars WHERE symbol = ? AND timeframe = ?",
            [symbol, timeframe],
        ).fetchone()
    if row is None or row[0] is None:
        return None
    return pd.Timestamp(row[0])


def save_analysis_states(db_path: str | Path, states: pd.DataFrame) -> int:
    if states is None or states.empty:
        return 0
    frame = _normalize_states_frame(states)
    init_db(db_path)
    with connect(db_path) as con:
        con.register("states_input", frame)
        con.execute(
            f"""
            INSERT OR REPLACE INTO analysis_states ({", ".join(STATE_COLUMNS)})
            SELECT {", ".join(STATE_COLUMNS)} FROM states_input
            """
        )
        con.unregister("states_input")
    return len(frame)


def load_analysis_states(
    db_path: str | Path,
    symbol: str | None = None,
    timeframe: str | None = None,
    start: date | datetime | str | None = None,
    end: date | datetime | str | None = None,
) -> pd.DataFrame:
    init_db(db_path)
    clauses: list[str] = []
    params: list[object] = []
    if symbol is not None:
        clauses.append("symbol = ?")
        params.append(symbol)
    if timeframe is not None:
        clauses.append("timeframe = ?")
        params.append(timeframe)
    if start is not None:
        clauses.append("as_of >= ?")
        params.append(_as_timestamp(start))
    if end is not None:
        clauses.append("as_of <= ?")
        params.append(_as_timestamp(end, end_of_day=True))
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect(db_path) as con:
        frame = con.execute(
            f"SELECT * FROM analysis_states {where} ORDER BY symbol, timeframe, as_of",
            params,
        ).fetchdf()
    if not frame.empty:
        frame["as_of"] = pd.to_datetime(frame["as_of"])
    return frame


def load_latest_analysis_state(
    db_path: str | Path,
    symbol: str,
    timeframe: str,
    before: date | datetime | str | None = None,
) -> dict | None:
    """Return the most recent state strictly before ``before``.

    The strict inequality lets the CLI compare a new as-of state with the last
    persisted state instead of accidentally comparing it with itself.
    """

    init_db(db_path)
    clauses = ["symbol = ?", "timeframe = ?"]
    params: list[object] = [symbol, timeframe]
    if before is not None:
        clauses.append("as_of < ?")
        params.append(_as_timestamp(before))
    with connect(db_path) as con:
        frame = con.execute(
            "SELECT * FROM analysis_states WHERE "
            + " AND ".join(clauses)
            + " ORDER BY as_of DESC LIMIT 1",
            params,
        ).fetchdf()
    if frame.empty:
        return None
    row = frame.iloc[0].to_dict()
    row["as_of"] = pd.Timestamp(row["as_of"])
    return row


def record_data_updates(db_path: str | Path, updates: Iterable[dict]) -> int:
    rows = list(updates)
    if not rows:
        return 0
    frame = pd.DataFrame(rows)
    for column in UPDATE_COLUMNS:
        if column not in frame.columns:
            frame[column] = None
    frame = frame[UPDATE_COLUMNS]
    for column in ("requested_start", "requested_end", "actual_start", "actual_end"):
        frame[column] = pd.to_datetime(frame[column]).dt.date
    frame["fetched_at"] = pd.to_datetime(frame["fetched_at"])
    init_db(db_path)
    with connect(db_path) as con:
        con.register("updates_input", frame)
        con.execute(
            f"""
            INSERT OR REPLACE INTO data_updates ({", ".join(UPDATE_COLUMNS)})
            SELECT {", ".join(UPDATE_COLUMNS)} FROM updates_input
            """
        )
        con.unregister("updates_input")
    return len(frame)


def load_data_updates(db_path: str | Path, run_id: str | None = None) -> pd.DataFrame:
    init_db(db_path)
    query = "SELECT * FROM data_updates"
    params: list[object] = []
    if run_id is not None:
        query += " WHERE run_id = ?"
        params.append(run_id)
    query += " ORDER BY fetched_at, symbol, timeframe"
    with connect(db_path) as con:
        frame = con.execute(query, params).fetchdf()
    if not frame.empty:
        frame["fetched_at"] = pd.to_datetime(frame["fetched_at"])
    return frame


def _normalize_bars_frame(bars: pd.DataFrame) -> pd.DataFrame:
    frame = bars.copy()
    defaults = {
        "fetched_at": now_local(),
    }
    for column, value in defaults.items():
        if column not in frame.columns:
            frame[column] = value
    missing = [c for c in BAR_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"bars 缺少必要字段: {missing}")
    frame = frame[BAR_COLUMNS].copy()
    frame["bar_time"] = pd.to_datetime(frame["bar_time"])
    frame["trade_date"] = pd.to_datetime(frame["trade_date"]).dt.date
    frame["fetched_at"] = pd.to_datetime(frame["fetched_at"])
    for column in (
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "adjustment_factor",
    ):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def _normalize_states_frame(states: pd.DataFrame) -> pd.DataFrame:
    frame = states.copy()
    defaults = {
        "reversal_direction": None,
        "reversal_level": None,
        "state_change_json": "{}",
        "relative_strength_json": "{}",
    }
    for column, value in defaults.items():
        if column not in frame.columns:
            frame[column] = value
    missing = [c for c in STATE_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"analysis_states 缺少必要字段: {missing}")
    frame = frame[STATE_COLUMNS].copy()
    frame["as_of"] = pd.to_datetime(frame["as_of"])
    return frame


def _as_timestamp(
    value: date | datetime | str, end_of_day: bool = False
) -> pd.Timestamp:
    return end_of_day_timestamp(value) if end_of_day else pd.Timestamp(value)
