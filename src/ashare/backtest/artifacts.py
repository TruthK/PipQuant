"""Run metadata and result file writing."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from ..shared import AppConfig, BacktestSettings, FeeConfig, Instrument, now_local
from .types import BacktestSummary


def build_metadata(
    symbol: str,
    timeframe: str,
    start: date,
    end: date,
    instrument: Instrument,
    fees: FeeConfig,
    settings: BacktestSettings,
    trading_calendar: list[date],
    config: AppConfig,
    warnings: list[str],
) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "start": str(start),
        "end": str(end),
        "initial_cash": settings.initial_cash,
        "lot_size": instrument.lot_size,
        "settlement_mode": instrument.settlement_mode,
        "t_plus_one": instrument.settlement_mode == "T1",
        "fees": {
            "commission_rate": fees.commission_rate,
            "min_commission": fees.min_commission,
            "stamp_tax_rate": fees.stamp_tax_rate,
            "transfer_fee_rate": fees.transfer_fee_rate,
            "slippage": fees.slippage,
        },
        "fill_policy": settings.fill_policy,
        "volume_limit_pct": settings.volume_limit_pct,
        "initial_base_lots": settings.initial_base_lots,
        "max_position_pct": settings.max_position_pct,
        "trading_days": len(trading_calendar),
        "rule_version": config.analysis.rule_version,
        "warnings": warnings,
    }


def default_output_dir(config: AppConfig, symbol: str, timeframe: str) -> Path:
    timestamp = now_local().strftime("%Y-%m-%d_%H%M%S")
    return config.reports_dir / "backtests" / f"{timestamp}_{symbol}_{timeframe}"


def write_outputs(summary: BacktestSummary) -> None:
    directory = summary.output_dir
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "metadata.json").write_text(
        json.dumps(summary.metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (directory / "metrics.json").write_text(
        json.dumps(summary.metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary.orders.to_csv(directory / "orders.csv", index=False)
    summary.trades.to_csv(directory / "trades.csv", index=False)
    summary.executions.to_csv(directory / "executions.csv", index=False)
    summary.decisions.to_csv(directory / "decisions.csv", index=False)
    summary.equity_curve.to_csv(directory / "equity_curve.csv", index=False)
    summary.state_performance.to_csv(directory / "state_performance.csv", index=False)
