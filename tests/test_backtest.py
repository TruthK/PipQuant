import numpy as np
import pandas as pd
import pytest
from conftest import (
    make_daily_bars,
    make_minute_day,
    write_config,
)

from ashare.backtest import (
    BacktestError,
    BacktestSettings,
    TradePolicy,
    group_trades_by_state,
    run_backtest,
)
from ashare.report import generate_backtest_report
from ashare.storage import init_db, upsert_bars

ETF = {
    "symbol": "512480.SH",
    "name": "半导体ETF",
    "asset_type": "etf",
    "settlement_mode": "T1",
    "settlement_confirmed": True,
    "lot_size": 100,
    "minute_enabled": True,
}


def _dip_minute_day(day, base: float, symbol="512480.SH", volume=100_000.0):
    morning = pd.date_range(f"{day} 09:35", f"{day} 11:30", freq="5min")
    afternoon = pd.date_range(f"{day} 13:05", f"{day} 15:00", freq="5min")
    stamps = morning.append(afternoon)
    n = len(stamps)
    close = np.linspace(base * 0.99, base * 1.03, n)
    close[0] = base
    close[1] = base * 0.995
    close[2] = base * 0.99
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * 1.002
    low = np.minimum(open_, close) * 0.998
    return pd.DataFrame(
        {
            "symbol": symbol,
            "timeframe": "5m",
            "bar_time": stamps,
            "trade_date": [day] * n,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "amount": volume * close,
            "volume_unit": "shares",
            "price_basis": "raw",
            "adjustment_factor": 1.0,
            "source": "test",
            "fetched_at": pd.Timestamp("2024-06-01"),
        }
    )


def _prepare_t_data(tmp_path, volume=100_000.0):
    config = write_config(
        tmp_path,
        instruments=[ETF],
        settings_overrides={
            "fees": {"etf": {"slippage": 0.0}},
            "backtest": {"initial_cash": 100000, "initial_base_lots": 10},
        },
    )
    daily = make_daily_bars(
        "512480.SH", start="2023-06-01", periods=150, daily_drift=0.002
    )
    market = make_daily_bars(
        "000001.SH", start="2023-06-01", periods=150, start_price=3000
    )
    minute_days = list(pd.to_datetime(daily["trade_date"]).dt.date.iloc[-5:])
    minute_frames = []
    for index, day in enumerate(minute_days):
        base = float(
            daily.loc[pd.to_datetime(daily["trade_date"]).dt.date == day, "close"].iloc[
                0
            ]
        )
        if index == 1:
            frame = _dip_minute_day(day, base, volume=volume)
        else:
            frame = make_minute_day(day, start_price=base, drift=0.0001)
            frame["volume"] = volume
            frame["amount"] = frame["volume"] * frame["close"]
        minute_frames.append(frame)
    minute = pd.concat(minute_frames, ignore_index=True)
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    upsert_bars(config.db_path, market)
    upsert_bars(config.db_path, minute)
    return config, daily, minute, minute_days


def test_five_minute_t_backtest_end_to_end(tmp_path):
    config, _, minute, days = _prepare_t_data(tmp_path)
    summary = run_backtest(
        config,
        "512480.SH",
        timeframe="5m",
        start=days[0],
        end=days[-1],
        settings=BacktestSettings(
            initial_cash=100000,
            initial_base_lots=10,
            fill_policy="next_open",
        ),
        output_dir=tmp_path / "out",
    )

    assert not summary.orders.empty
    tags = set(summary.orders["tag"].astype(str))
    assert "BASE_SEED" in tags
    assert "POSITIVE_T_OPEN" in tags
    assert "POSITIVE_T_CLOSE" in tags
    statuses = summary.orders["status"].astype(str).str.lower()
    assert not statuses.str.contains("rejected").any()

    decisions = summary.decisions
    assert not decisions.empty
    assert (
        (decisions["action"] == "BUY") & (decisions["t_mode"] == "POSITIVE_T")
    ).any()

    # The T open signal is formed on the 09:45 bar and fills at 09:50 open.
    merged = summary.orders.merge(
        summary.executions,
        left_on="id",
        right_on="order_id",
        suffixes=("", "_exec"),
    )
    t_open = merged[merged["tag"] == "POSITIVE_T_OPEN"].iloc[0]
    execution_time = pd.Timestamp(t_open["timestamp_iso"]).tz_convert("Asia/Shanghai")
    assert execution_time.strftime("%H:%M") == "09:50"
    expected_open = float(
        minute.loc[
            (minute["trade_date"] == days[1])
            & (minute["bar_time"] == pd.Timestamp(f"{days[1]} 09:50")),
            "open",
        ].iloc[0]
    )
    assert t_open["price"] == pytest.approx(expected_open, rel=1e-9)

    generate_backtest_report(summary, summary.output_dir)
    assert {"executed", "order_id", "data_cutoff", "state_as_of"} <= set(
        decisions.columns
    )
    executed = decisions[decisions["executed"].astype(bool)]
    assert not executed.empty
    assert executed["order_id"].astype(str).str.len().max() > 0
    late = decisions[decisions["time"].str.endswith("14:45:00+08:00")]
    assert not late.empty
    late_intent = late[late["action"] != "CLOSE"]
    assert not late_intent.empty
    assert not late_intent["executed"].astype(bool).any()
    assert late_intent["reason"].str.contains("仅记录交易意图").any()
    assert summary.metrics["total_commission"] > 0
    assert summary.metrics["commission_to_initial_cash_pct"] > 0
    assert not summary.equity_curve.empty
    for name in [
        "metadata.json",
        "metrics.json",
        "orders.csv",
        "trades.csv",
        "executions.csv",
        "decisions.csv",
        "equity_curve.csv",
        "state_performance.csv",
        "report.html",
    ]:
        assert (summary.output_dir / name).exists(), name


class BuyOncePolicy(TradePolicy):
    def on_bar(self, bar, broker) -> None:
        if broker.position_of(self.deps.symbol) <= 0:
            order_id = broker.place_order("BUY", 100, "PLUGIN_ENTRY")
            self.decisions.append(
                {"time": str(broker.now), "action": "BUY", "order_id": order_id}
            )


def test_custom_policy_runs_through_public_backtest(tmp_path):
    config = write_config(
        tmp_path,
        instruments=[ETF],
        settings_overrides={"fees": {"etf": {"slippage": 0.0}}},
    )
    daily = make_daily_bars(
        "512480.SH", start="2023-06-01", periods=130, daily_drift=0.002
    )
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    summary = run_backtest(
        config,
        "512480.SH",
        timeframe="1d",
        start=daily["trade_date"].iloc[0],
        end=daily["trade_date"].iloc[-1],
        output_dir=tmp_path / "plugin",
        policy_factory=BuyOncePolicy,
    )
    assert not summary.decisions.empty
    assert "PLUGIN_ENTRY" in set(summary.orders["tag"].astype(str))
    assert summary.metrics["execution_count"] >= 1


def test_state_performance_groups_closed_trades():
    trades = pd.DataFrame(
        [
            {
                "entry_time": pd.Timestamp("2024-01-02 09:50", tz="Asia/Shanghai"),
                "net_pnl": 10.0,
                "return_pct": 0.01,
            }
        ]
    )
    decisions = pd.DataFrame(
        [
            {
                "time": pd.Timestamp("2024-01-02 09:45", tz="Asia/Shanghai"),
                "instrument_trend": "上涨",
                "instrument_top": None,
                "instrument_bottom": None,
                "instrument_rebound": None,
            }
        ]
    )
    grouped = group_trades_by_state(trades, decisions)
    assert grouped.iloc[0]["trade_count"] == 1
    assert grouped.iloc[0]["win_rate"] == pytest.approx(100.0)


def test_daily_state_baseline_backtest_runs(tmp_path):
    config = write_config(
        tmp_path,
        instruments=[ETF],
        settings_overrides={
            "fees": {"etf": {"slippage": 0.0}},
            "backtest": {"initial_cash": 100000},
        },
    )
    daily = make_daily_bars(
        "512480.SH", start="2023-06-01", periods=200, daily_drift=0.002
    )
    market = make_daily_bars(
        "000001.SH", start="2023-06-01", periods=200, start_price=3000
    )
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    upsert_bars(config.db_path, market)
    summary = run_backtest(
        config,
        "512480.SH",
        timeframe="1d",
        start=daily["trade_date"].iloc[0],
        end=daily["trade_date"].iloc[-1],
        output_dir=tmp_path / "out_daily",
    )
    assert not summary.decisions.empty
    assert not summary.orders.empty
    generate_backtest_report(summary, summary.output_dir)
    assert (summary.output_dir / "report.html").exists()


def test_stock_backtest_before_stamp_tax_change_is_refused(tmp_path):
    stock = {
        "symbol": "600519.SH",
        "name": "贵州茅台",
        "asset_type": "stock",
        "settlement_mode": "T1",
        "settlement_confirmed": True,
        "lot_size": 100,
        "minute_enabled": True,
    }
    config = write_config(tmp_path, instruments=[stock])
    daily = make_daily_bars(
        "600519.SH", start="2022-01-04", periods=30, start_price=100
    )
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    with pytest.raises(BacktestError, match="印花税"):
        run_backtest(
            config,
            "600519.SH",
            timeframe="1d",
            start="2022-01-01",
            end="2022-12-31",
        )


def test_stock_backtest_crossing_stamp_tax_change_is_refused(tmp_path):
    stock = {
        "symbol": "600519.SH",
        "name": "贵州茅台",
        "asset_type": "stock",
        "settlement_mode": "T1",
        "settlement_confirmed": True,
        "lot_size": 100,
        "minute_enabled": True,
    }
    config = write_config(tmp_path, instruments=[stock])
    daily = make_daily_bars(
        "600519.SH", start="2023-06-01", periods=30, start_price=100
    )
    init_db(config.db_path)
    upsert_bars(config.db_path, daily)
    with pytest.raises(BacktestError, match="印花税"):
        run_backtest(
            config,
            "600519.SH",
            timeframe="1d",
            start="2023-01-01",
            end="2024-01-01",
        )


def test_unknown_settlement_is_refused_before_loading_data(tmp_path):
    unknown = dict(ETF)
    unknown["settlement_mode"] = "UNKNOWN"
    config = write_config(tmp_path, instruments=[unknown])
    with pytest.raises(BacktestError, match="结算规则未知"):
        run_backtest(config, "512480.SH", timeframe="1d")


def test_partial_fills_are_handled(tmp_path):
    config, _, _, days = _prepare_t_data(tmp_path, volume=1000.0)
    summary = run_backtest(
        config,
        "512480.SH",
        timeframe="5m",
        start=days[0],
        end=days[-1],
        settings=BacktestSettings(
            initial_cash=100000,
            initial_base_lots=10,
            volume_limit_pct=0.1,
        ),
        output_dir=tmp_path / "out_partial",
    )
    assert len(summary.executions) > 3
    assert summary.decisions["action"].astype(str).eq("CLOSE").any()
    assert not summary.orders.empty
