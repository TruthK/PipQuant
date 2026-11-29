import pandas as pd
import pytest

from ashare.storage import (
    init_db,
    latest_bar_time,
    load_analysis_states,
    load_bars,
    record_data_updates,
    save_analysis_states,
    state_from_record,
    state_to_document,
    state_to_record,
    upsert_bars,
)


def _bars(symbol="512480.SH", timeframe="1d", start="2024-01-02", periods=3):
    idx = pd.date_range(start, periods=periods, freq="B")
    rows = []
    for i, ts in enumerate(idx):
        rows.append(
            {
                "symbol": symbol,
                "timeframe": timeframe,
                "bar_time": ts + pd.offsets.Hour(15) if timeframe == "1d" else ts,
                "trade_date": ts.date(),
                "open": 10.0 + i,
                "high": 10.5 + i,
                "low": 9.5 + i,
                "close": 10.2 + i,
                "volume": 10000.0,
                "amount": 100000.0,
                "volume_unit": "shares",
                "price_basis": "raw",
                "adjustment_factor": 1.0,
                "source": "baostock",
                "fetched_at": pd.Timestamp("2024-01-05 17:00:00"),
            }
        )
    return pd.DataFrame(rows)


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "market.duckdb"
    init_db(path)
    return path


def test_upsert_bars_is_idempotent(db):
    bars = _bars()
    upsert_bars(db, bars)
    upsert_bars(db, bars)
    loaded = load_bars(db, "512480.SH", "1d")
    assert len(loaded) == 3
    assert loaded["close"].tolist() == [10.2, 11.2, 12.2]


def test_upsert_bars_rejects_missing_source(db):
    bars = _bars().drop(columns=["source"])
    with pytest.raises(ValueError, match="source"):
        upsert_bars(db, bars)


def test_upsert_updates_existing_row(db):
    bars = _bars(periods=1)
    upsert_bars(db, bars)
    changed = bars.copy()
    changed.loc[0, "close"] = 99.0
    upsert_bars(db, changed)
    loaded = load_bars(db, "512480.SH", "1d")
    assert len(loaded) == 1
    assert loaded.iloc[0]["close"] == 99.0


def test_load_bars_filters_range_and_orders(db):
    upsert_bars(db, _bars(periods=5))
    loaded = load_bars(db, "512480.SH", "1d", start="2024-01-03", end="2024-01-04")
    assert len(loaded) == 2
    assert loaded["bar_time"].is_monotonic_increasing


def test_latest_bar_time(db):
    assert latest_bar_time(db, "512480.SH", "1d") is None
    upsert_bars(db, _bars(periods=3))
    latest = latest_bar_time(db, "512480.SH", "1d")
    assert latest is not None
    assert latest.date().isoformat() == "2024-01-04"


def test_analysis_state_roundtrip_and_upsert(db):
    state = pd.DataFrame(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "daily",
                "as_of": pd.Timestamp("2024-01-04 15:00:00"),
                "trend": "下跌",
                "top_stage": None,
                "bottom_stage": "B3",
                "rebound_stage": "R2",
                "reversal_direction": "UP",
                "reversal_level": "CANDIDATE",
                "confidence": "MEDIUM",
                "evidence_json": '["e1"]',
                "risk_json": '["r1"]',
                "state_change_json": "{}",
                "relative_strength_json": "{}",
                "rule_version": "v1",
            }
        ]
    )
    save_analysis_states(db, state)
    loaded = load_analysis_states(db, "512480.SH", "daily")
    assert len(loaded) == 1
    assert loaded.iloc[0]["bottom_stage"] == "B3"

    state.loc[0, "bottom_stage"] = "B4"
    save_analysis_states(db, state)
    loaded = load_analysis_states(db, "512480.SH", "daily")
    assert len(loaded) == 1
    assert loaded.iloc[0]["bottom_stage"] == "B4"


def test_state_record_roundtrip():
    from datetime import datetime

    from ashare.analysis import StateResult

    state = StateResult(
        symbol="512480.SH",
        timeframe="1d",
        as_of=datetime(2024, 1, 2, 15, 0),
        trend="下跌",
        top_stage=None,
        bottom_stage="B3",
        rebound_stage="R2",
        reversal_direction="UP",
        reversal_level="CANDIDATE",
        confidence="MEDIUM",
        evidence=["e1"],
        risks=["r1"],
    )
    record = state_to_record(state, "v1", {"vs_000001.SH_20d": 0.01})
    restored = state_from_record(record)
    assert restored.symbol == state.symbol
    assert restored.bottom_stage == "B3"
    assert restored.reversal_level == "CANDIDATE"
    assert restored.evidence == ["e1"]
    assert restored.risks == ["r1"]

    document = state_to_document(state)
    assert document["primary_state"] == "下跌"
    assert "底部B3" in document["auxiliary_states"]
    assert "反弹R2" in document["auxiliary_states"]


def test_data_update_records(db):
    updates = [
        {
            "run_id": "run-1",
            "symbol": "512480.SH",
            "timeframe": "1d",
            "source": "baostock",
            "requested_start": pd.Timestamp("2024-01-01").date(),
            "requested_end": pd.Timestamp("2024-01-05").date(),
            "actual_start": pd.Timestamp("2024-01-02").date(),
            "actual_end": pd.Timestamp("2024-01-04").date(),
            "row_count": 3,
            "status": "success",
            "issue_summary": "",
            "fetched_at": pd.Timestamp("2024-01-05 17:00:00"),
        }
    ]
    record_data_updates(db, updates)
    from ashare.storage import load_data_updates

    loaded = load_data_updates(db)
    assert len(loaded) == 1
    assert loaded.iloc[0]["run_id"] == "run-1"
    assert loaded.iloc[0]["status"] == "success"
