from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ashare.shared import AppConfig, load_config

DEFAULT_INSTRUMENTS = [
    {
        "symbol": "000001.SH",
        "name": "上证指数",
        "asset_type": "index",
        "settlement_mode": "T1",
        "lot_size": 100,
        "minute_enabled": False,
    },
    {
        "symbol": "512480.SH",
        "name": "半导体ETF",
        "asset_type": "etf",
        "settlement_mode": "T1",
        "settlement_confirmed": True,
        "lot_size": 100,
        "minute_enabled": True,
    },
]


def write_config(
    tmp_path: Path,
    instruments: list[dict] | None = None,
    settings_overrides: dict | None = None,
) -> AppConfig:
    config_dir = tmp_path / "config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "universe.yaml").write_text(
        yaml.safe_dump(
            {"instruments": instruments or DEFAULT_INSTRUMENTS}, allow_unicode=True
        ),
        encoding="utf-8",
    )
    settings = {
        "data": {
            "start_date": "2024-01-01",
            "overlap_days": 10,
            "max_watchlist": 20,
            "request_retries": 1,
            "request_pause_seconds": 0,
        },
        "analysis": {
            "rule_version": "test-rules",
            "min_bars": {"monthly": 12, "weekly": 12, "daily": 30, "5m": 30},
        },
        "decision": {
            "decision_times": ["09:45", "14:45"],
            "max_t_trade_lots": 5,
            "min_t_trade_lots": 1,
            "max_t_trade_ratio": 0.3,
        },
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
        "backtest": {"initial_cash": 100000, "initial_base_lots": 5},
        "report": {"output_dir": "reports"},
    }
    if settings_overrides:
        for section, values in settings_overrides.items():
            settings.setdefault(section, {}).update(values)
    (config_dir / "settings.yaml").write_text(
        yaml.safe_dump(settings, allow_unicode=True), encoding="utf-8"
    )
    return load_config(config_dir)


def _ohlc_from_close(
    close: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * 1.004
    low = np.minimum(open_, close) * 0.996
    return open_, high, low, close


def make_daily_bars(
    symbol: str = "512480.SH",
    start: str = "2024-01-02",
    periods: int = 80,
    start_price: float = 10.0,
    daily_drift: float = 0.002,
    noise: float = 0.0,
    timezone: str = "Asia/Shanghai",
) -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=periods, tz=timezone)
    i = np.arange(periods, dtype=float)
    close = start_price * np.cumprod(1.0 + daily_drift + noise * np.sin(i / 3.0))
    open_, high, low, _ = _ohlc_from_close(close)
    volume = 1_000_000.0 + 10_000.0 * (i % 7)
    return pd.DataFrame(
        {
            "symbol": symbol,
            "timeframe": "1d",
            "bar_time": idx + pd.offsets.Hour(15),
            "trade_date": [ts.date() for ts in idx],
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
            "fetched_at": pd.Timestamp("2024-06-01 17:00:00"),
        }
    )


def bars_from_close(
    closes,
    start: str = "2023-01-02",
    symbol: str = "512480.SH",
    volume=None,
    adjustment_factor: float = 1.0,
    timeframe: str = "1d",
) -> pd.DataFrame:
    """Build a deterministic OHLCV frame from a close path."""

    close = np.asarray(closes, dtype=float)
    n = len(close)
    idx = pd.bdate_range(start, periods=n)
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * 1.003
    low = np.minimum(open_, close) * 0.997
    if volume is None:
        volume = np.full(n, 1_000_000.0)
    volume = np.asarray(volume, dtype=float)
    return pd.DataFrame(
        {
            "symbol": symbol,
            "timeframe": timeframe,
            "bar_time": idx + pd.offsets.Hour(15),
            "trade_date": [ts.date() for ts in idx],
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "amount": volume * close,
            "volume_unit": "shares",
            "price_basis": "raw",
            "adjustment_factor": adjustment_factor,
            "source": "test",
            "fetched_at": pd.Timestamp("2024-06-01 17:00:00"),
        }
    )


def make_minute_day(
    day: date,
    symbol: str = "512480.SH",
    start_price: float = 10.0,
    drift: float = 0.0,
    noise: float = 0.0,
) -> pd.DataFrame:
    morning = pd.date_range(f"{day} 09:35", f"{day} 11:30", freq="5min")
    afternoon = pd.date_range(f"{day} 13:05", f"{day} 15:00", freq="5min")
    stamps = morning.append(afternoon)
    i = np.arange(len(stamps), dtype=float)
    close = start_price * (1.0 + drift * i / len(stamps) + noise * np.sin(i / 4.0))
    open_, high, low, _ = _ohlc_from_close(close)
    volume = 100_000.0 + 1_000.0 * (i % 9)
    return pd.DataFrame(
        {
            "symbol": symbol,
            "timeframe": "5m",
            "bar_time": stamps,
            "trade_date": [day] * len(stamps),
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
            "fetched_at": pd.Timestamp("2024-06-01 17:00:00"),
        }
    )


def make_minute_series(
    start: str = "2024-01-02",
    days: int = 3,
    symbol: str = "512480.SH",
    start_price: float = 10.0,
    daily_drift: float = 0.0,
    noise: float = 0.0,
) -> pd.DataFrame:
    frames = []
    price = start_price
    dates = pd.bdate_range(start, periods=days)
    for i, ts in enumerate(dates):
        frame = make_minute_day(
            ts.date(),
            symbol=symbol,
            start_price=price,
            drift=daily_drift,
            noise=noise,
        )
        frames.append(frame)
        price = float(frame["close"].iloc[-1])
    return pd.concat(frames, ignore_index=True)


def to_baostock_fields_daily(frame: pd.DataFrame) -> tuple[list[list[str]], list[str]]:
    fields = [
        "date",
        "code",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "adjustflag",
    ]
    rows = []
    exchange, code = frame["symbol"].iloc[0].split(".")
    for _, row in frame.iterrows():
        rows.append(
            [
                str(row["trade_date"]),
                f"{exchange.lower()}.{code}",
                f"{row['open']:.4f}",
                f"{row['high']:.4f}",
                f"{row['low']:.4f}",
                f"{row['close']:.4f}",
                f"{row['volume']:.0f}",
                f"{row['amount']:.4f}",
                "3",
            ]
        )
    return rows, fields


def to_baostock_fields_minute(frame: pd.DataFrame) -> tuple[list[list[str]], list[str]]:
    fields = [
        "date",
        "time",
        "code",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "adjustflag",
    ]
    rows = []
    exchange, code = frame["symbol"].iloc[0].split(".")
    for _, row in frame.iterrows():
        ts = pd.Timestamp(row["bar_time"])
        rows.append(
            [
                ts.strftime("%Y-%m-%d"),
                ts.strftime("%Y%m%d%H%M%S") + "000",
                f"{exchange.lower()}.{code}",
                f"{row['open']:.4f}",
                f"{row['high']:.4f}",
                f"{row['low']:.4f}",
                f"{row['close']:.4f}",
                f"{row['volume']:.0f}",
                f"{row['amount']:.4f}",
                "3",
            ]
        )
    return rows, fields
