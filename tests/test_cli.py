import json

import pandas as pd
from conftest import make_daily_bars, make_minute_day, write_config

from ashare.cli import main
from ashare.storage import init_db, load_bars, load_data_updates, upsert_bars

ETF = {
    "symbol": "512480.SH",
    "name": "半导体ETF",
    "asset_type": "etf",
    "settlement_mode": "T1",
    "settlement_confirmed": True,
    "lot_size": 100,
    "minute_enabled": True,
}


def _prepare(tmp_path):
    config = write_config(tmp_path, instruments=[ETF])
    daily = make_daily_bars("512480.SH", periods=150)
    last_days = list(pd.to_datetime(daily["trade_date"]).dt.date.iloc[-3:])
    frames = []
    for day in last_days:
        base = float(
            daily.loc[pd.to_datetime(daily["trade_date"]).dt.date == day, "close"].iloc[
                0
            ]
        )
        frames.append(make_minute_day(day, start_price=base))
    minute = pd.concat(frames, ignore_index=True)
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    upsert_bars(config.db_path, minute)
    return config, daily, minute


def test_cli_analyze_generates_report(tmp_path):
    config, _, _ = _prepare(tmp_path)
    exit_code = main(["analyze", "--config-dir", str(config.config_dir), "--no-save"])
    assert exit_code == 0
    reports = list((config.reports_dir / "analysis").glob("analysis_*.html"))
    assert reports


def test_cli_backtest_daily_and_report(tmp_path):
    config, daily, _ = _prepare(tmp_path)
    output = tmp_path / "bt"
    exit_code = main(
        [
            "backtest",
            "--config-dir",
            str(config.config_dir),
            "--symbol",
            "512480.SH",
            "--timeframe",
            "1d",
            "--start",
            str(daily["trade_date"].iloc[0]),
            "--end",
            str(daily["trade_date"].iloc[-1]),
            "--output-dir",
            str(output),
        ]
    )
    assert exit_code == 0
    assert (output / "report.html").exists()
    assert (output / "metrics.json").exists()


def test_cli_validate_detects_bad_ohlc(tmp_path):
    config = write_config(tmp_path, instruments=[ETF])
    daily = make_daily_bars("512480.SH", periods=3)
    daily.loc[0, "high"] = daily.loc[0, "low"] - 1
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    exit_code = main(
        [
            "validate",
            "--config-dir",
            str(config.config_dir),
            "--symbol",
            "512480.SH",
            "--timeframe",
            "1d",
        ]
    )
    assert exit_code == 1
    report = config.reports_dir / "data_quality" / "latest.json"
    assert report.exists()
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["status"] == "FAIL"
    assert payload["items"][0]["symbol"] == "512480.SH"


def test_cli_import_minutes_file(tmp_path):
    config = write_config(tmp_path, instruments=[ETF])
    csv_path = tmp_path / "minutes.csv"
    pd.DataFrame(
        [
            {
                "datetime": f"2024-01-02 09:{minute:02d}",
                "open": 10.0,
                "high": 10.1,
                "low": 9.9,
                "close": 10.05,
                "volume": 1000,
                "amount": 10050,
            }
            for minute in (35, 40, 45)
        ]
    ).to_csv(csv_path, index=False)
    exit_code = main(
        [
            "import-minutes",
            "--config-dir",
            str(config.config_dir),
            "--file",
            str(csv_path),
            "--symbol",
            "512480.SH",
            "--volume-unit",
            "shares",
        ]
    )
    assert exit_code == 0
    assert len(load_bars(config.db_path, "512480.SH", "5m")) == 3
    updates = load_data_updates(config.db_path)
    assert len(updates) == 1
    assert updates.iloc[0]["source"] == "cnequity_import"
    assert updates.iloc[0]["row_count"] == 3
