from pathlib import Path

import pytest
import yaml

from ashare.shared import (
    ConfigError,
    load_config,
    normalize_symbol,
    to_baostock_symbol,
)


def _write_config(
    tmp_path: Path, instruments: list[dict], **settings_overrides
) -> Path:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "universe.yaml").write_text(
        yaml.safe_dump({"instruments": instruments}, allow_unicode=True),
        encoding="utf-8",
    )
    settings = {
        "data": {"start_date": "2015-01-01", "overlap_days": 10, "max_watchlist": 20},
        "analysis": {"rule_version": "test-rules", "min_bars": {"daily": 60}},
        "decision": {"decision_times": ["09:45", "14:45"]},
        "fees": {
            "stock": {
                "commission_rate": 0.0002,
                "min_commission": 5,
                "stamp_tax_rate": 0.0005,
                "transfer_fee_rate": 0.00001,
                "slippage": 0.0005,
            },
            "etf": {
                "commission_rate": 0.0002,
                "min_commission": 5,
                "stamp_tax_rate": 0.0,
                "transfer_fee_rate": 0.0,
                "slippage": 0.0005,
            },
        },
        "backtest": {"initial_cash": 100000},
        "report": {"output_dir": "reports"},
    }
    settings.update(settings_overrides)
    (config_dir / "settings.yaml").write_text(
        yaml.safe_dump(settings, allow_unicode=True), encoding="utf-8"
    )
    return config_dir


def _index(symbol: str = "000001.SH", **overrides) -> dict:
    data = {
        "symbol": symbol,
        "name": "上证指数",
        "asset_type": "index",
        "settlement_mode": "T1",
        "lot_size": 100,
        "minute_enabled": False,
    }
    data.update(overrides)
    return data


def _etf(symbol: str = "512480.SH", **overrides) -> dict:
    data = {
        "symbol": symbol,
        "name": "半导体ETF",
        "asset_type": "etf",
        "settlement_mode": "T1",
        "settlement_confirmed": True,
        "lot_size": 100,
        "minute_enabled": True,
    }
    data.update(overrides)
    return data


def test_normalize_symbol_accepts_common_forms():
    assert normalize_symbol("sh.600519") == "600519.SH"
    assert normalize_symbol("600519.SH") == "600519.SH"
    assert normalize_symbol("600519.sh") == "600519.SH"
    assert normalize_symbol("000300.SH") == "000300.SH"
    assert normalize_symbol("300750") == "300750.SZ"


def test_normalize_symbol_rejects_invalid():
    with pytest.raises(ConfigError):
        normalize_symbol("ABC")
    with pytest.raises(ConfigError):
        normalize_symbol("600519.XX")


def test_to_baostock_symbol():
    assert to_baostock_symbol("000001.SH") == "sh.000001"
    assert to_baostock_symbol("300750.SZ") == "sz.300750"


def test_load_config_builds_instruments_and_resolves_paths(tmp_path):
    config_dir = _write_config(tmp_path, [_index(), _etf()])
    config = load_config(config_dir)

    assert config.instruments[0].symbol == "000001.SH"
    assert config.instruments[1].asset_type == "etf"
    assert config.db_path == tmp_path / "data" / "market.duckdb"
    assert config.reports_dir == tmp_path / "reports"
    assert config.data.start_date.isoformat() == "2015-01-01"
    assert config.analysis.rule_version == "test-rules"
    assert config.fees["etf"].stamp_tax_rate == 0.0


def test_etf_requires_explicit_settlement_mode(tmp_path):
    bad_etf = _etf()
    bad_etf.pop("settlement_mode")
    config_dir = _write_config(tmp_path, [bad_etf])
    with pytest.raises(ConfigError, match="settlement_mode"):
        load_config(config_dir)


def test_index_cannot_enable_minute_data(tmp_path):
    config_dir = _write_config(tmp_path, [_index(minute_enabled=True)])
    with pytest.raises(ConfigError, match="指数"):
        load_config(config_dir)


def test_watchlist_cap_is_enforced(tmp_path):
    stocks = [
        {
            "symbol": f"60000{i}.SH",
            "name": f"股票{i}",
            "asset_type": "stock",
            "settlement_mode": "T1",
            "lot_size": 100,
            "minute_enabled": True,
        }
        for i in range(3)
    ]
    config_dir = _write_config(
        tmp_path,
        [_index(), *stocks],
        data={"start_date": "2015-01-01", "overlap_days": 10, "max_watchlist": 2},
    )
    with pytest.raises(ConfigError, match="自选股"):
        load_config(config_dir)


def test_etf_requires_confirmed_settlement(tmp_path):
    unconfirmed = _etf()
    unconfirmed.pop("settlement_confirmed")
    config_dir = _write_config(tmp_path, [unconfirmed])
    with pytest.raises(ConfigError, match="settlement_confirmed"):
        load_config(config_dir)


def test_invalid_numeric_setting_raises_config_error(tmp_path):
    config_dir = _write_config(
        tmp_path,
        [_index(), _etf()],
        data={"start_date": "2015-01-01", "overlap_days": 10, "max_watchlist": "abc"},
    )
    with pytest.raises(ConfigError, match="max_watchlist"):
        load_config(config_dir)


def test_negative_fee_is_rejected(tmp_path):
    config_dir = _write_config(
        tmp_path,
        [_index(), _etf()],
        fees={
            "stock": {
                "commission_rate": -0.1,
                "min_commission": 5,
                "stamp_tax_rate": 0.0005,
                "transfer_fee_rate": 0.00001,
                "slippage": 0.0005,
            },
            "etf": {
                "commission_rate": 0.0002,
                "min_commission": 5,
                "stamp_tax_rate": 0.0,
                "transfer_fee_rate": 0.0,
                "slippage": 0.0005,
            },
        },
    )
    with pytest.raises(ConfigError, match="commission_rate"):
        load_config(config_dir)


def test_decision_lot_bounds_are_checked(tmp_path):
    config_dir = _write_config(
        tmp_path,
        [_index(), _etf()],
        decision={
            "decision_times": ["09:45", "14:45"],
            "max_t_trade_lots": 1,
            "min_t_trade_lots": 5,
        },
    )
    with pytest.raises(ConfigError, match="max_t_trade_lots"):
        load_config(config_dir)


def test_invalid_fill_policy_is_rejected(tmp_path):
    config_dir = _write_config(
        tmp_path,
        [_index(), _etf()],
        backtest={"initial_cash": 100000, "fill_policy": "same_bar"},
    )
    with pytest.raises(ConfigError, match="fill_policy"):
        load_config(config_dir)


def test_unknown_settlement_mode_rejected(tmp_path):
    config_dir = _write_config(tmp_path, [_etf(settlement_mode="T2")])
    with pytest.raises(ConfigError, match="settlement_mode"):
        load_config(config_dir)
