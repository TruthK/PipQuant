"""Command line entry point.

Four primary commands mirror the design document: ``update``, ``validate``,
``analyze`` and ``backtest``.  ``import-minutes`` is the optional CNEquity/TDX
supplement.  The CLI only coordinates modules; it contains no market,
analysis or execution rules.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from pathlib import Path

import pandas as pd

from .analysis import (
    AnalysisResult,
    StateResult,
    analyze_daily_history,
    analyze_universe,
    evaluate_state_signals,
    summarize_state_signals,
)
from .backtest import BacktestError, run_backtest
from .market_data import (
    MarketDataError,
    import_minutes_file,
    update_market_data,
    validate_bars,
)
from .report import generate_analysis_report, generate_backtest_report
from .shared import (
    AppConfig,
    ConfigError,
    end_of_day,
    load_config,
    normalize_symbol,
    now_local,
)
from .storage import (
    init_db,
    latest_bar_time,
    load_analysis_states,
    load_bars,
    load_data_updates,
    load_latest_analysis_state,
    save_analysis_states,
    state_from_record,
    state_to_record,
)

logger = logging.getLogger("ashare")


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config-dir",
        default="workspace/config",
        help="配置目录，默认 workspace/config",
    )

    parser = argparse.ArgumentParser(prog="ashare", description="A股全周期量化研究工具")
    sub = parser.add_subparsers(dest="command", required=True)

    update = sub.add_parser("update", parents=[common], help="增量更新行情")
    update.add_argument("--daily-only", action="store_true", help="只更新日线")
    update.add_argument("--minute-only", action="store_true", help="只更新5分钟线")
    update.add_argument("--start", help="请求起点 YYYY-MM-DD（默认按增量窗口）")
    update.add_argument("--end", help="请求终点 YYYY-MM-DD（默认今天）")
    update.add_argument("--symbols", help="逗号分隔的证券代码，默认整个证券池")

    validate = sub.add_parser("validate", parents=[common], help="检查行情质量")
    validate.add_argument("--symbol", help="只检查一个证券")
    validate.add_argument("--timeframe", choices=["1d", "5m"], help="只检查一个周期")

    analyze = sub.add_parser("analyze", parents=[common], help="生成多周期状态")
    analyze.add_argument("--as-of", help="判断截止时间 YYYY-MM-DD[ HH:MM]")
    analyze.add_argument("--symbols", help="逗号分隔的证券代码，默认整个证券池")
    analyze.add_argument("--no-save", action="store_true", help="不写入状态历史")
    analyze.add_argument("--no-report", action="store_true", help="不生成 HTML 报告")
    analyze.add_argument(
        "--history-step",
        type=int,
        default=0,
        help="按日线每隔 N 根保存一次历史状态，用于 state-eval；0 表示关闭",
    )

    backtest = sub.add_parser("backtest", parents=[common], help="运行 AKQuant 回测")
    backtest.add_argument("--symbol", required=True, help="单个证券代码")
    backtest.add_argument(
        "--timeframe", choices=["5m", "1d"], default="5m", help="回测周期"
    )
    backtest.add_argument("--start", help="回测起点 YYYY-MM-DD")
    backtest.add_argument("--end", help="回测终点 YYYY-MM-DD")
    backtest.add_argument("--cash", type=float, help="初始资金")
    backtest.add_argument("--base-lots", type=int, help="初始底仓手数（5m T 策略）")
    backtest.add_argument("--volume-limit", type=float, help="成交量参与率，如 0.05")
    backtest.add_argument(
        "--fill-policy", choices=["next_open", "next_close"], help="成交假设"
    )
    backtest.add_argument(
        "--allow-single-stamp-rate",
        action="store_true",
        help="允许跨 2023-08-28 使用单一股票印花税率（近似结果）",
    )
    backtest.add_argument("--market-symbol", help="市场环境参考指数，默认上证/沪深300")
    backtest.add_argument("--output-dir", help="结果目录")

    state_eval = sub.add_parser(
        "state-eval", parents=[common], help="评价历史状态信号的事后表现"
    )
    state_eval.add_argument("--symbols", help="逗号分隔的证券代码，默认整个证券池")
    state_eval.add_argument(
        "--timeframe", default="1d", help="被评价的状态周期，默认 1d"
    )
    state_eval.add_argument(
        "--horizons", default="5,20", help="前瞻 bar 数，逗号分隔，默认 5,20"
    )
    state_eval.add_argument(
        "--output-dir", help="结果目录，默认 workspace/reports/state_eval"
    )

    importer = sub.add_parser(
        "import-minutes", parents=[common], help="导入 CNEquity/TDX 分钟文件"
    )
    importer.add_argument("--file", required=True, help="CSV 或 Parquet 文件")
    importer.add_argument("--symbol", required=True, help="证券代码")
    importer.add_argument("--timeframe", default="5m", help="周期，默认 5m")
    importer.add_argument(
        "--volume-unit",
        required=True,
        help="成交量单位，必须显式指定：shares / lots / source_unit",
    )

    register_plugins(sub)
    return parser


def _plugin_entry_points():
    """Entry points in the ``ashare.plugins`` group, discovered lazily."""

    from importlib.metadata import entry_points

    return list(entry_points(group="ashare.plugins"))


def register_plugins(subparsers) -> None:
    """Let installed plugins add their own subcommands.

    A plugin exposes ``register(subparsers)`` and sets ``plugin_run`` on its
    subparser.  Nothing is imported until the entry point is loaded, and an
    uninstalled plugin costs nothing.
    """

    for entry_point in _plugin_entry_points():
        try:
            register = entry_point.load()
            register(subparsers)
        except Exception as exc:  # one broken plugin must be visible at startup
            raise ConfigError(
                f"插件 {entry_point.name} 注册失败: {type(exc).__name__}: {exc}"
            ) from exc


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    plugin_run = getattr(args, "plugin_run", None)
    if plugin_run is not None:
        try:
            return int(plugin_run(args))
        except (
            ConfigError,
            FileNotFoundError,
            ValueError,
            KeyError,
            RuntimeError,
        ) as exc:
            print(f"错误: {exc}", file=sys.stderr)
            return 2
    try:
        config = load_config(args.config_dir)
        _setup_logging(config)
        init_db(config.db_path)
        if args.command == "update":
            return _run_update(args, config)
        if args.command == "validate":
            return _run_validate(args, config)
        if args.command == "analyze":
            return _run_analyze(args, config)
        if args.command == "backtest":
            return _run_backtest(args, config)
        if args.command == "state-eval":
            return _run_state_eval(args, config)
        if args.command == "import-minutes":
            return _run_import(args, config)
        parser.error(f"未知命令: {args.command}")
        return 2
    except (
        ConfigError,
        BacktestError,
        MarketDataError,
        FileNotFoundError,
        ValueError,
        KeyError,
    ) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2


def _setup_logging(config: AppConfig) -> None:
    if logger.handlers:
        return
    config.logs_dir.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.FileHandler(config.logs_dir / "ashare.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def _run_update(args, config: AppConfig) -> int:
    symbols = _split_symbols(args.symbols)
    summary = update_market_data(
        config,
        start=_parse_date(args.start),
        end=_parse_date(args.end),
        daily_only=args.daily_only,
        minute_only=args.minute_only,
        symbols=symbols,
    )
    print(f"更新批次: {summary.run_id}")
    print(f"状态: {summary.status}，写入行数: {summary.rows_written}")
    for coverage in summary.coverage:
        print(
            f"  {coverage.symbol} {coverage.timeframe}: "
            f"{coverage.requested_start}~{coverage.requested_end} -> "
            f"{coverage.actual_start}~{coverage.actual_end}, "
            f"rows={coverage.row_count}, status={coverage.status}, "
            f"issues={','.join(coverage.issue_codes) or '-'}"
        )
    if summary.issues:
        print("数据问题:")
        for issue in summary.issues:
            print(
                f"  [{issue.severity}] {issue.symbol} {issue.timeframe} {issue.code}: {issue.message}"
            )
    logger.info(
        "update run=%s status=%s rows=%s",
        summary.run_id,
        summary.status,
        summary.rows_written,
    )
    return 0 if summary.status != "failed" else 1


def _run_validate(args, config: AppConfig) -> int:
    instruments = list(config.instruments)
    if args.symbol:
        requested = normalize_symbol(args.symbol)
        instruments = [i for i in instruments if i.symbol == requested]
        if not instruments:
            raise ConfigError(f"证券不在证券池中: {args.symbol}")

    errors = 0
    warnings = 0
    checked = 0
    report_items: list[dict] = []
    for instrument in instruments:
        timeframes = [args.timeframe] if args.timeframe else ["1d", "5m"]
        for timeframe in timeframes:
            if timeframe == "5m" and not instrument.minute_enabled:
                continue
            bars = load_bars(config.db_path, instrument.symbol, timeframe)
            if bars.empty:
                print(f"{instrument.symbol} {timeframe}: 无数据")
                continue
            daily = (
                load_bars(config.db_path, instrument.symbol, "1d")
                if timeframe == "5m"
                else None
            )
            issues = validate_bars(bars, timeframe=timeframe, daily_bars=daily)
            checked += 1
            report_items.append(
                {
                    "symbol": instrument.symbol,
                    "timeframe": timeframe,
                    "rows": len(bars),
                    "actual_start": str(bars["trade_date"].min()),
                    "actual_end": str(bars["trade_date"].max()),
                    "errors": sum(1 for i in issues if i.severity == "error"),
                    "warnings": sum(1 for i in issues if i.severity == "warning"),
                    "issue_codes": sorted({i.code for i in issues}),
                }
            )
            print(
                f"{instrument.symbol} {timeframe}: rows={len(bars)}, "
                f"issues={len(issues)}"
            )
            for issue in issues:
                level = "ERROR" if issue.severity == "error" else "WARN"
                print(
                    f"  [{level}] {issue.code} {issue.bar_time or ''} {issue.message}"
                )
                if issue.severity == "error":
                    errors += 1
                else:
                    warnings += 1

    updates = load_data_updates(config.db_path)
    if not updates.empty:
        print("\n最近数据更新记录:")
        columns = [
            "symbol",
            "timeframe",
            "status",
            "actual_start",
            "actual_end",
            "row_count",
        ]
        print(updates[columns].tail(10).to_string(index=False))
    print(f"\n检查完成: {checked} 个标的/周期，错误 {errors}，警告 {warnings}")

    report_dir = config.reports_dir / "data_quality"
    report_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "checked_at": str(now_local()),
        "status": "FAIL" if errors else ("WARNING" if warnings else "PASS"),
        "checked": checked,
        "errors": errors,
        "warnings": warnings,
        "items": report_items,
    }
    (report_dir / "latest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"质量报告: {report_dir / 'latest.json'}")
    logger.info("validate checked=%s errors=%s warnings=%s", checked, errors, warnings)
    return 1 if errors else 0


def _run_analyze(args, config: AppConfig) -> int:
    instruments = list(config.instruments)
    if args.symbols:
        requested = {normalize_symbol(s) for s in _split_symbols(args.symbols)}
        known = {i.symbol for i in instruments}
        unknown = requested - known
        if unknown:
            raise ConfigError(f"证券不在证券池中: {sorted(unknown)}")
        instruments = [i for i in instruments if i.symbol in requested]

    as_of = _analysis_as_of(config, instruments, args.as_of)
    daily_by_symbol: dict[str, pd.DataFrame] = {}
    minute_by_symbol: dict[str, pd.DataFrame] = {}
    asset_types: dict[str, str] = {}
    for instrument in instruments:
        daily = load_bars(config.db_path, instrument.symbol, "1d", end=as_of)
        if daily.empty:
            print(f"[跳过] {instrument.symbol} 没有日线数据")
            continue
        daily_by_symbol[instrument.symbol] = daily
        asset_types[instrument.symbol] = instrument.asset_type
        if instrument.minute_enabled:
            minute = load_bars(config.db_path, instrument.symbol, "5m", end=as_of)
            if not minute.empty:
                minute_by_symbol[instrument.symbol] = minute

    if not daily_by_symbol:
        raise ValueError("没有可分析的日线数据，请先运行 update")

    benchmarks = _load_benchmarks(config, as_of)
    benchmarks_by_symbol = _load_industry_benchmarks(
        config, instruments, daily_by_symbol, as_of
    )
    previous = _load_previous_states(config, daily_by_symbol, as_of)
    results = analyze_universe(
        daily_by_symbol,
        minute_by_symbol,
        as_of=as_of,
        settings=config.analysis,
        asset_types=asset_types,
        previous_states=previous,
        benchmarks=benchmarks,
        benchmarks_by_symbol=benchmarks_by_symbol,
    )

    if not args.no_save:
        rows = []
        for result in results:
            rows.extend(
                state_to_record(
                    state,
                    config.analysis.rule_version,
                    result.relative_strength,
                )
                for state in result.states.values()
            )
        if args.history_step and args.history_step > 0:
            for instrument in instruments:
                daily = daily_by_symbol.get(instrument.symbol)
                if daily is None:
                    continue
                history = analyze_daily_history(
                    daily,
                    settings=config.analysis,
                    step=args.history_step,
                    symbol=instrument.symbol,
                    asset_type=instrument.asset_type,
                )
                for state in history:
                    rows.append(
                        state_to_record(
                            state,
                            config.analysis.rule_version,
                        )
                    )
            print(f"历史状态快照: {len(rows) - sum(len(r.states) for r in results)} 行")
        saved = save_analysis_states(config.db_path, pd.DataFrame(rows))
        print(f"已保存状态: {saved} 行")

    _print_analysis(results)
    if not args.no_report:
        report_path = generate_analysis_report(results, config.reports_dir / "analysis")
        print(f"报告: {report_path}")
    logger.info("analyze symbols=%s as_of=%s", len(results), as_of)
    return 0


def _run_backtest(args, config: AppConfig) -> int:
    base = config.backtest
    volume_limit = (
        args.volume_limit if args.volume_limit is not None else base.volume_limit_pct
    )
    if volume_limit is not None:
        volume_limit = float(volume_limit)
    settings = replace(
        base,
        initial_cash=args.cash if args.cash is not None else base.initial_cash,
        fill_policy=args.fill_policy or base.fill_policy,
        volume_limit_pct=volume_limit,
        initial_base_lots=(
            args.base_lots if args.base_lots is not None else base.initial_base_lots
        ),
        allow_single_stamp_rate=(
            args.allow_single_stamp_rate or base.allow_single_stamp_rate
        ),
    )
    output_dir = Path(args.output_dir) if args.output_dir else None
    summary = run_backtest(
        config,
        args.symbol,
        timeframe=args.timeframe,
        start=args.start,
        end=args.end,
        settings=settings,
        output_dir=output_dir,
        market_symbol=args.market_symbol,
    )
    print(f"回测: {summary.symbol} {summary.timeframe} {summary.start}~{summary.end}")
    for key in (
        "total_return_pct",
        "max_drawdown_pct",
        "win_rate",
        "profit_factor",
        "total_commission",
        "closed_trade_count",
        "execution_count",
        "decision_count",
        "rejected_order_count",
    ):
        if key in summary.metrics:
            print(f"  {key}: {summary.metrics[key]}")
    if summary.warnings:
        print("风险与限制:")
        for warning in summary.warnings:
            print(f"  - {warning}")
    report_path = generate_backtest_report(summary, summary.output_dir)
    print(f"结果目录: {summary.output_dir}")
    print(f"报告: {report_path}")
    logger.info("backtest symbol=%s dir=%s", summary.symbol, summary.output_dir)
    return 0


def _run_state_eval(args, config: AppConfig) -> int:
    symbols = _split_symbols(args.symbols)
    if symbols:
        requested = {normalize_symbol(s) for s in symbols}
    else:
        requested = {instrument.symbol for instrument in config.instruments}
    horizons = tuple(int(value) for value in args.horizons.split(",") if value.strip())
    states = load_analysis_states(config.db_path, timeframe=args.timeframe)
    if states.empty:
        raise ValueError("没有历史状态，请先运行 analyze")
    states = states[states["symbol"].isin(requested)]
    if states.empty:
        raise ValueError("所选证券没有历史状态")

    detail_parts = []
    for symbol, group in states.groupby("symbol"):
        daily = load_bars(config.db_path, symbol, "1d")
        detail, _ = evaluate_state_signals(group, daily, horizons=horizons)
        if not detail.empty:
            detail_parts.append(detail)
    if not detail_parts:
        raise ValueError("没有可评价的状态信号（可能缺少后续行情）")

    detail = pd.concat(detail_parts, ignore_index=True)
    summary = summarize_state_signals(detail)
    summary_by_symbol = summarize_state_signals(detail, by_symbol=True)
    output_dir = (
        Path(args.output_dir) if args.output_dir else config.reports_dir / "state_eval"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    detail.to_csv(output_dir / "detail.csv", index=False)
    summary.to_csv(output_dir / "summary.csv", index=False)
    summary_by_symbol.to_csv(output_dir / "summary_by_symbol.csv", index=False)
    (output_dir / "summary.json").write_text(
        summary.to_json(orient="records", force_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output_dir / "summary_by_symbol.json").write_text(
        summary_by_symbol.to_json(orient="records", force_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(summary.to_string(index=False))
    print(f"结果目录: {output_dir}")
    logger.info("state-eval signals=%s dir=%s", len(detail), output_dir)
    return 0


def _run_import(args, config: AppConfig) -> int:
    rows = import_minutes_file(
        args.file,
        args.symbol,
        config.db_path,
        timeframe=args.timeframe,
        volume_unit=args.volume_unit,
    )
    print(f"已导入 {rows} 行分钟数据: {args.symbol} {args.timeframe}")
    return 0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _split_symbols(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _analysis_as_of(
    config: AppConfig, instruments, explicit: str | None
) -> pd.Timestamp:
    if explicit:
        stamp = pd.Timestamp(explicit)
    else:
        latest = None
        for instrument in instruments:
            for timeframe in ("1d", "5m"):
                value = latest_bar_time(config.db_path, instrument.symbol, timeframe)
                if value is not None and (latest is None or value > latest):
                    latest = value
        if latest is None:
            raise ValueError("没有行情数据，请先运行 update")
        stamp = pd.Timestamp(latest)
    return end_of_day(stamp)


def _load_benchmarks(config: AppConfig, as_of: pd.Timestamp) -> dict[str, pd.DataFrame]:
    result: dict[str, pd.DataFrame] = {}
    for symbol in ("000001.SH", "000300.SH"):
        frame = load_bars(config.db_path, symbol, "1d", end=as_of)
        if not frame.empty:
            result[symbol] = frame
    return result


def _load_industry_benchmarks(
    config: AppConfig,
    instruments,
    daily_by_symbol: dict[str, pd.DataFrame],
    as_of: pd.Timestamp,
) -> dict[str, dict[str, pd.DataFrame]]:
    etfs: dict[str, pd.DataFrame] = {}
    for instrument in instruments:
        if instrument.asset_type != "etf":
            continue
        frame = daily_by_symbol.get(instrument.symbol)
        if frame is None or frame.empty:
            frame = load_bars(config.db_path, instrument.symbol, "1d", end=as_of)
        etfs[instrument.symbol] = frame
    result: dict[str, dict[str, pd.DataFrame]] = {}
    for instrument in instruments:
        frames: dict[str, pd.DataFrame] = {}
        if instrument.asset_type == "etf":
            for symbol, frame in etfs.items():
                if symbol != instrument.symbol and not frame.empty:
                    frames[symbol] = frame
        elif instrument.asset_type == "stock" and instrument.industry_etf:
            frame = etfs.get(instrument.industry_etf)
            if frame is not None and not frame.empty:
                frames[instrument.industry_etf] = frame
        if frames:
            result[instrument.symbol] = frames
    return result


def _load_previous_states(
    config: AppConfig,
    daily_by_symbol: dict[str, pd.DataFrame],
    as_of: pd.Timestamp,
) -> dict[str, dict[str, StateResult]]:
    previous: dict[str, dict[str, StateResult]] = {}
    for symbol in daily_by_symbol:
        per_timeframe: dict[str, StateResult] = {}
        for timeframe in ("1M", "1w", "1d", "5m"):
            row = load_latest_analysis_state(
                config.db_path, symbol, timeframe, before=as_of
            )
            if row is not None:
                per_timeframe[timeframe] = state_from_record(row)
        if per_timeframe:
            previous[symbol] = per_timeframe
    return previous


def _print_analysis(results: list[AnalysisResult]) -> None:
    rows = []
    for result in results:
        for state in result.states.values():
            rows.append(
                {
                    "标的": result.symbol,
                    "周期": state.timeframe_label,
                    "趋势": state.trend,
                    "顶部": state.top_stage or "",
                    "底部": state.bottom_stage or "",
                    "反弹": state.rebound_stage or "",
                    "反转": (
                        f"{state.reversal_direction}/{state.reversal_level}"
                        if state.reversal_direction
                        else ""
                    ),
                    "置信": state.confidence,
                    "状态变化": bool(state.state_change),
                }
            )
    if rows:
        print(pd.DataFrame(rows).to_string(index=False))
    for result in results:
        if result.notes:
            print(f"{result.symbol} 多周期: " + "；".join(result.notes))


if __name__ == "__main__":
    raise SystemExit(main())
