from datetime import date

import pandas as pd
import pytest
from conftest import (
    make_daily_bars,
    make_minute_series,
    to_baostock_fields_daily,
    to_baostock_fields_minute,
    write_config,
)

from ashare.market_data import (
    MarketDataSource,
    normalize_baostock_daily,
    normalize_baostock_minutes,
    update_market_data,
    validate_bars,
)
from ashare.shared import Instrument
from ashare.storage import load_bars, load_data_updates


def test_normalize_daily_rows_and_adjustment_factor():
    raw = make_daily_bars(periods=3)
    rows, fields = to_baostock_fields_daily(raw)
    dates = list(raw["trade_date"])
    factors = pd.Series({dates[0]: 1.5, dates[1]: 2.0, dates[2]: 2.5}, dtype=float)
    normalized = normalize_baostock_daily(rows, fields, "512480.SH", factors)

    assert len(normalized) == 3
    assert normalized["bar_time"].iloc[0].strftime("%H:%M") == "15:00"
    assert normalized["trade_date"].iloc[0] == date(2024, 1, 2)
    assert normalized["volume_unit"].unique().tolist() == ["shares"]
    assert normalized["price_basis"].unique().tolist() == ["raw"]
    # 每个交易日使用自己的后复权/原始价格比例，不做事件式填充
    assert normalized["adjustment_factor"].tolist() == [1.5, 2.0, 2.5]


def test_normalize_minutes_uses_bar_end_time():
    raw = make_minute_series(days=1)
    rows, fields = to_baostock_fields_minute(raw)
    normalized = normalize_baostock_minutes(rows, fields, "512480.SH")

    assert len(normalized) == 48
    assert normalized["bar_time"].iloc[0].strftime("%H:%M") == "09:35"
    assert normalized["bar_time"].iloc[-1].strftime("%H:%M") == "15:00"
    assert normalized["timeframe"].unique().tolist() == ["5m"]
    assert normalized["volume_unit"].unique().tolist() == ["shares"]


def test_validate_bars_detects_ohlc_duplicate_negative_and_session():
    good = make_daily_bars(periods=2)
    bad = good.copy()
    bad.loc[0, "high"] = bad.loc[0, "low"] - 1
    bad.loc[1, "volume"] = -1
    duplicate = pd.concat([good.iloc[[0]], good.iloc[[0]]], ignore_index=True)
    issues = validate_bars(
        pd.concat([bad, duplicate], ignore_index=True), timeframe="1d"
    )
    codes = {issue.code for issue in issues}
    assert {"OHLC_INVALID", "NEGATIVE_VOLUME", "DUPLICATE_KEY"} <= codes

    minute = make_minute_series(days=1)
    outside = minute.copy()
    outside.loc[0, "bar_time"] = outside.loc[0, "bar_time"].replace(hour=12, minute=0)
    issues = validate_bars(outside, timeframe="5m")
    assert any(issue.code == "OUTSIDE_SESSION" for issue in issues)


def test_validate_bars_skips_reconciliation_when_units_differ():
    minute = make_minute_series(days=1)
    daily = make_daily_bars(periods=1)
    daily["volume_unit"] = "lots"
    issues = validate_bars(minute, timeframe="5m", daily_bars=daily)
    assert not any(issue.code == "VOLUME_MISMATCH" for issue in issues)


def test_import_minutes_rejects_unknown_unit(tmp_path):
    from ashare.market_data import import_minutes_file

    csv_path = tmp_path / "minutes.csv"
    pd.DataFrame(
        [
            {
                "datetime": "2024-01-02 09:35",
                "open": 10.0,
                "high": 10.1,
                "low": 9.9,
                "close": 10.0,
                "volume": 100,
                "amount": 1000,
            }
        ]
    ).to_csv(csv_path, index=False)
    with pytest.raises(ValueError, match="成交量单位"):
        import_minutes_file(
            csv_path, "512480.SH", tmp_path / "x.duckdb", volume_unit="foo"
        )


def test_validate_bars_daily_time_must_be_close():
    bars = make_daily_bars(periods=1)
    bars.loc[0, "bar_time"] = bars.loc[0, "bar_time"].replace(hour=10)
    issues = validate_bars(bars, timeframe="1d")
    assert any(issue.code == "DAILY_BAR_TIME" for issue in issues)


class FakeSource(MarketDataSource):
    source_name = "fake"

    def __init__(self, daily, minutes, fail_minutes_for: set[str] | None = None):
        self._daily = daily
        self._minutes = minutes
        self.fail_minutes_for = fail_minutes_for or set()
        self.calls: list[tuple[str, str, date, date]] = []

    def fetch_daily(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame:
        self.calls.append(("1d", instrument.symbol, start, end))
        frame = self._daily[self._daily["symbol"] == instrument.symbol].copy()
        mask = (frame["trade_date"] >= start) & (frame["trade_date"] <= end)
        return frame.loc[mask].reset_index(drop=True)

    def fetch_minutes(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame:
        self.calls.append(("5m", instrument.symbol, start, end))
        if instrument.symbol in self.fail_minutes_for:
            raise RuntimeError("minute source unavailable")
        frame = self._minutes[self._minutes["symbol"] == instrument.symbol].copy()
        mask = (frame["trade_date"] >= start) & (frame["trade_date"] <= end)
        return frame.loc[mask].reset_index(drop=True)


def test_update_market_data_writes_bars_and_is_incremental(tmp_path):
    config = write_config(
        tmp_path, settings_overrides={"data": {"start_date": "2023-12-01"}}
    )
    daily = pd.concat(
        [
            make_daily_bars("000001.SH", periods=5, start_price=3000),
            make_daily_bars("512480.SH", periods=5),
        ],
        ignore_index=True,
    )
    minutes = make_minute_series(start="2024-01-02", days=3, symbol="512480.SH")
    source = FakeSource(daily, minutes)

    summary = update_market_data(
        config, start=date(2024, 1, 1), end=date(2024, 1, 31), source=source
    )
    assert summary.status == "success"
    assert summary.rows_written > 0
    assert load_bars(config.db_path, "512480.SH", "1d").shape[0] == 5
    assert load_bars(config.db_path, "512480.SH", "5m").shape[0] == 144
    updates = load_data_updates(config.db_path)
    assert len(updates) == 3  # 2 daily + 1 minute
    assert set(updates["status"]) == {"success"}
    assert set(updates["source"]) == {"fake"}

    source2 = FakeSource(daily, minutes)
    summary2 = update_market_data(
        config, start=None, end=date(2024, 1, 31), source=source2
    )
    assert summary2.status == "success"
    # 第二次运行从最后一根 bar 往前重叠 10 个自然日
    daily_calls = [c for c in source2.calls if c[0] == "1d" and c[1] == "512480.SH"]
    assert daily_calls[0][2] == date(2023, 12, 29)
    assert load_bars(config.db_path, "512480.SH", "1d").shape[0] == 5


def test_minute_failure_does_not_fail_daily_update(tmp_path):
    config = write_config(tmp_path)
    daily = pd.concat(
        [
            make_daily_bars("000001.SH", periods=5, start_price=3000),
            make_daily_bars("512480.SH", periods=5),
        ],
        ignore_index=True,
    )
    minutes = make_minute_series(start="2024-01-02", days=1, symbol="512480.SH")
    source = FakeSource(daily, minutes, fail_minutes_for={"512480.SH"})

    summary = update_market_data(
        config, start=date(2024, 1, 1), end=date(2024, 1, 31), source=source
    )
    assert summary.status == "partial"
    assert load_bars(config.db_path, "512480.SH", "1d").shape[0] == 5
    assert load_bars(config.db_path, "512480.SH", "5m").empty
    updates = load_data_updates(config.db_path)
    minute_update = updates[updates["timeframe"] == "5m"].iloc[0]
    assert minute_update["status"] == "failed"


class MissingSchemaSource(FakeSource):
    def fetch_daily(
        self, instrument: Instrument, start: date, end: date
    ) -> pd.DataFrame:
        frame = super().fetch_daily(instrument, start, end)
        if instrument.symbol == "512480.SH":
            return frame.drop(columns=["source"])
        return frame


def test_bad_provider_schema_fails_one_item_without_aborting_run(tmp_path):
    config = write_config(tmp_path)
    daily = pd.concat(
        [
            make_daily_bars("000001.SH", periods=5, start_price=3000),
            make_daily_bars("512480.SH", periods=5),
        ],
        ignore_index=True,
    )
    minutes = make_minute_series(start="2024-01-02", days=1, symbol="512480.SH")
    source = MissingSchemaSource(daily, minutes)

    summary = update_market_data(
        config, start=date(2024, 1, 1), end=date(2024, 1, 31), source=source
    )

    assert summary.status == "partial"
    assert load_bars(config.db_path, "000001.SH", "1d").shape[0] == 5
    assert load_bars(config.db_path, "512480.SH", "1d").empty
    updates = load_data_updates(config.db_path)
    failed = updates[
        (updates["symbol"] == "512480.SH") & (updates["timeframe"] == "1d")
    ].iloc[0]
    assert failed["status"] == "failed"
    assert "WRITE_ERROR" in failed["issue_summary"]


def test_daily_only_skips_minutes(tmp_path):
    from conftest import DEFAULT_INSTRUMENTS

    config = write_config(tmp_path, instruments=[DEFAULT_INSTRUMENTS[1]])
    daily = make_daily_bars("512480.SH", periods=3)
    source = FakeSource(daily, make_minute_series(days=1))
    summary = update_market_data(
        config,
        start=date(2024, 1, 1),
        end=date(2024, 1, 31),
        daily_only=True,
        source=source,
    )
    assert summary.status == "success"
    assert all(call[0] == "1d" for call in source.calls)


def test_invalid_rows_are_not_written(tmp_path):
    config = write_config(tmp_path)
    daily = make_daily_bars("512480.SH", periods=3)
    daily.loc[0, "high"] = daily.loc[0, "low"] - 1
    source = FakeSource(daily, make_minute_series(days=1))
    summary = update_market_data(
        config,
        start=date(2024, 1, 1),
        end=date(2024, 1, 31),
        daily_only=True,
        source=source,
    )
    assert summary.status == "partial"
    assert any(issue.code == "OHLC_INVALID" for issue in summary.issues)
    assert load_bars(config.db_path, "512480.SH", "1d").shape[0] == 2
