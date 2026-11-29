"""Backtest runner.

The runner loads data, builds an explicit ``BacktestDeps`` value, selects a
trade policy and hands it to AKQuant through a thin adapter.  It owns no
trading rules and no report rendering.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

import akquant
import pandas as pd
from akquant import NextClose, NextOpen

from ..shared import (
    SESSION_WINDOWS,
    AppConfig,
    BacktestSettings,
    FeeConfig,
    Instrument,
    end_of_day,
    normalize_symbol,
)
from ..storage import load_bars
from .artifacts import build_metadata, default_output_dir, write_outputs
from .metrics import group_trades_by_state, payoff_ratio
from .policies import POLICY_FACTORIES
from .policy import TradePolicy
from .results import adapt_result
from .strategy import AkQuantStrategy
from .types import BacktestDeps, BacktestError, BacktestSummary

STAMP_TAX_CHANGE_DATE = date(2023, 8, 28)


def run_backtest(
    config: AppConfig,
    symbol: str,
    timeframe: str = "5m",
    start: date | str | None = None,
    end: date | str | None = None,
    settings: BacktestSettings | None = None,
    db_path: Path | None = None,
    output_dir: Path | None = None,
    market_symbol: str | None = None,
    policy_factory: Callable[[BacktestDeps], TradePolicy] | None = None,
) -> BacktestSummary:
    """Run one instrument through AKQuant.

    ``timeframe="5m"`` selects the T policy; ``"1d"`` selects the state
    baseline.  Pass ``policy_factory`` to run a custom policy that receives the
    same explicit dependencies.
    """

    if timeframe not in POLICY_FACTORIES:
        raise BacktestError(f"不支持的回测周期: {timeframe}")
    instrument = config.instrument(symbol)
    settings = settings or config.backtest
    resolved_symbol = instrument.symbol
    path = db_path or config.db_path
    _guard_settlement(instrument)

    daily = load_bars(path, resolved_symbol, "1d", end=end)
    if daily.empty:
        raise BacktestError(f"{resolved_symbol} 没有日线数据，无法回测")
    daily = daily.sort_values("bar_time").reset_index(drop=True)
    start_date = _coerce_date(start) or pd.to_datetime(daily["trade_date"]).min().date()
    end_date = _coerce_date(end) or pd.to_datetime(daily["trade_date"]).max().date()
    if end_date < start_date:
        raise BacktestError("回测结束日期早于开始日期")

    fees = config.fees[instrument.asset_type]
    warnings: list[str] = []
    _guard_stamp_tax(instrument, fees, start_date, end_date, settings, warnings)

    minute = pd.DataFrame()
    if timeframe == "5m":
        minute = load_bars(path, resolved_symbol, "5m", end=end)
        if minute.empty:
            raise BacktestError(f"{resolved_symbol} 没有 5 分钟数据，无法运行 T 回测")
        minute = minute.sort_values("bar_time").reset_index(drop=True)
        minute = _filter_dates(minute, start_date, end_date, column="bar_time")
        if minute.empty:
            raise BacktestError("所选区间没有 5 分钟数据")

    backtest_daily = _filter_dates(daily, start_date, end_date, column="trade_date")
    if backtest_daily.empty:
        raise BacktestError("所选区间没有日线数据")
    trading_calendar = sorted(
        pd.to_datetime(backtest_daily["trade_date"]).dt.date.unique()
    )

    if timeframe == "5m":
        minute_dates = set(pd.to_datetime(minute["trade_date"]).dt.date.unique())
        missing = sorted(minute_dates - set(trading_calendar))
        if missing:
            warnings.append(
                f"5 分钟数据包含日线日历之外的日期，已剔除: {[str(d) for d in missing]}"
            )
        minute = minute[
            pd.to_datetime(minute["trade_date"]).dt.date.isin(trading_calendar)
        ].reset_index(drop=True)

    market_name, market_daily = _load_market_bars(
        path, config, market_symbol, end=end_date, warnings=warnings
    )
    industry_daily = pd.DataFrame()
    if instrument.industry_etf:
        industry_daily = load_bars(path, instrument.industry_etf, "1d", end=end_date)
        if industry_daily.empty:
            warnings.append(
                f"行业基准 {instrument.industry_etf} 没有日线数据，行业相对强弱不可用"
            )

    deps = BacktestDeps(
        symbol=resolved_symbol,
        instrument=instrument,
        daily_bars=daily,
        minute_bars=minute,
        market_daily_bars=market_daily,
        market_symbol=market_name,
        industry_daily_bars=industry_daily,
        industry_symbol=instrument.industry_etf or "",
        analysis_settings=config.analysis,
        decision_settings=config.decision,
        initial_base_lots=settings.initial_base_lots,
        max_position_pct=settings.max_position_pct,
    )
    policy = (
        policy_factory(deps)
        if policy_factory is not None
        else POLICY_FACTORIES[timeframe](deps)
    )
    strategy = AkQuantStrategy()
    strategy.bind(policy)

    frame = _akquant_frame(
        minute if timeframe == "5m" else backtest_daily, resolved_symbol
    )
    if frame.empty:
        raise BacktestError("回测数据为空")

    fill = NextClose() if settings.fill_policy == "next_close" else NextOpen()
    result = akquant.run_backtest(
        data=frame,
        freq="5min" if timeframe == "5m" else "1d",
        strategy=strategy,
        symbols=resolved_symbol,
        initial_cash=settings.initial_cash,
        fill_policy=fill,
        trading_calendar=trading_calendar,
        t_plus_one=instrument.settlement_mode == "T1",
        commission_rate=fees.commission_rate,
        min_commission=fees.min_commission,
        stamp_tax_rate=fees.stamp_tax_rate,
        transfer_fee_rate=fees.transfer_fee_rate,
        slippage={"type": "percent", "value": fees.slippage},
        lot_size=instrument.lot_size,
        volume_limit_pct=settings.volume_limit_pct,
        timezone="Asia/Shanghai",
        sessions=_sessions_for(timeframe, resolved_symbol),
        show_progress=False,
    )

    warnings.extend(policy.warnings)
    decisions = pd.DataFrame(policy.decisions)
    output = adapt_result(result)
    trades = output.trades
    metrics = output.metrics
    metrics["payoff_ratio"] = payoff_ratio(trades)
    metrics["decision_count"] = len(policy.decisions)
    metrics["rejected_order_count"] = len(strategy.rejections)
    if metrics.get("total_commission") is not None and settings.initial_cash > 0:
        metrics["commission_to_initial_cash_pct"] = (
            float(metrics["total_commission"]) / settings.initial_cash * 100.0
        )
    state_performance = group_trades_by_state(trades, decisions)

    directory = output_dir or default_output_dir(config, resolved_symbol, timeframe)
    directory.mkdir(parents=True, exist_ok=True)
    metadata = build_metadata(
        resolved_symbol,
        timeframe,
        start_date,
        end_date,
        instrument,
        fees,
        settings,
        trading_calendar,
        config,
        warnings,
    )
    summary = BacktestSummary(
        symbol=resolved_symbol,
        timeframe=timeframe,
        start=start_date,
        end=end_date,
        output_dir=directory,
        metrics=metrics,
        orders=output.orders,
        trades=output.trades,
        executions=output.executions,
        decisions=decisions,
        equity_curve=output.equity_curve,
        state_performance=state_performance,
        warnings=warnings,
        metadata=metadata,
    )
    write_outputs(summary)
    return summary


def _coerce_date(value: Any) -> date | None:
    if value is None:
        return None
    return pd.Timestamp(value).date()


def _guard_settlement(instrument: Instrument) -> None:
    if instrument.settlement_mode == "UNKNOWN":
        raise BacktestError(
            f"{instrument.symbol}: 结算规则未知，确认 T+0/T+1 之前不运行回测"
        )


def _guard_stamp_tax(
    instrument: Instrument,
    fees: FeeConfig,
    start: date,
    end: date,
    settings: BacktestSettings,
    warnings: list[str],
) -> None:
    if instrument.asset_type != "stock" or fees.stamp_tax_rate <= 0:
        return
    if end < STAMP_TAX_CHANGE_DATE:
        message = (
            "回测区间早于 2023-08-28。配置的印花税率是之后的 0.05%，"
            "不能用于计算历史卖出成本。请把区间放到 2023-08-28 之后，"
            "或显式设置 backtest.allow_single_stamp_rate=true 并接受近似结果。"
        )
        if not settings.allow_single_stamp_rate:
            raise BacktestError(message)
        warnings.append(message)
        return
    if start < STAMP_TAX_CHANGE_DATE <= end:
        message = (
            "股票印花税在 2023-08-28 由 0.1% 调整为 0.05%。"
            "AKQuant 0.3.75 的印花税率是运行级参数，不能按成交日期自动切换。"
            "请把回测区间限制在 2023-08-28 之后，或显式设置 "
            "backtest.allow_single_stamp_rate=true 并接受近似结果。"
        )
        if not settings.allow_single_stamp_rate:
            raise BacktestError(message)
        warnings.append(message)


def _filter_dates(
    frame: pd.DataFrame, start: date, end: date, column: str
) -> pd.DataFrame:
    values = pd.to_datetime(frame[column])
    mask = (values >= pd.Timestamp(start)) & (values <= end_of_day(end))
    return frame[mask].reset_index(drop=True)


def _load_market_bars(
    db_path: Path,
    config: AppConfig,
    market_symbol: str | None,
    end: date,
    warnings: list[str],
) -> tuple[str, pd.DataFrame]:
    candidates = (
        [normalize_symbol(market_symbol)]
        if market_symbol
        else ["000001.SH", "000300.SH"]
    )
    for candidate in candidates:
        frame = load_bars(db_path, candidate, "1d", end=end)
        if not frame.empty:
            return candidate, frame.sort_values("bar_time").reset_index(drop=True)
    warnings.append("没有可用的宽基指数日线数据，市场环境状态按不可用处理")
    return "", pd.DataFrame()


def _akquant_frame(bars: pd.DataFrame, symbol: str) -> pd.DataFrame:
    if bars.empty:
        return pd.DataFrame()
    frame = bars[["bar_time", "open", "high", "low", "close", "volume"]].copy()
    frame["bar_time"] = pd.to_datetime(frame["bar_time"])
    frame = frame.set_index("bar_time").sort_index()
    frame["symbol"] = symbol
    return frame


def _sessions_for(timeframe: str, symbol: str) -> Mapping[str, Any] | None:
    if timeframe != "5m":
        return None
    prefix = symbol.split(".")[0]
    return {prefix: [(start, end, "continuous") for start, end in SESSION_WINDOWS]}
