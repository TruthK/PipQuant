#!/usr/bin/env python3
"""BaoStock query helper for the baostock skill.

Every subcommand logs in, runs one query, prints JSON and logs out.  Errors
are returned as ``{"ok": false, ...}`` and exit 1.  No environment variables
are read.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from typing import Any

import baostock as bs

DAILY_FIELDS = (
    "date,code,open,high,low,close,preclose,volume,amount,adjustflag,"
    "turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"
)
WEEKLY_FIELDS = "date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg"
MINUTE_FIELDS = "date,time,code,open,high,low,close,volume,amount,adjustflag"


def _rows(result: Any) -> list[dict[str, str]]:
    if result.error_code != "0":
        raise RuntimeError(f"{result.error_code}: {result.error_msg}")
    rows: list[dict[str, str]] = []
    while result.next():
        rows.append(dict(zip(result.fields, result.get_row_data(), strict=True)))
    return rows


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _run(api: str, params: dict[str, Any], query, limit: int = 0) -> int:
    with contextlib.redirect_stdout(sys.stderr):
        login = bs.login()
    if login.error_code != "0":
        _emit({"ok": False, "api": api, "error": f"登录失败: {login.error_msg}"})
        return 1
    try:
        rows = _rows(query())
    except Exception as exc:  # noqa: BLE001 - one CLI process, report and exit
        _emit({"ok": False, "api": api, "error": f"{type(exc).__name__}: {exc}"})
        return 1
    finally:
        with contextlib.redirect_stdout(sys.stderr):
            bs.logout()
    if limit > 0:
        rows = rows[-limit:]
    _emit(
        {
            "ok": True,
            "api": api,
            "params": params,
            "fields": list(rows[0].keys()) if rows else [],
            "rows": rows,
            "row_count": len(rows),
        }
    )
    return 0


def _add_kline(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--code", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument(
        "--frequency", default="d", choices=("d", "w", "m", "5", "15", "30", "60")
    )
    parser.add_argument("--adjust", default="3", choices=("1", "2", "3"))
    parser.add_argument("--fields", default=None)
    parser.add_argument(
        "--limit", type=int, default=0, help="只返回最后 N 行；0 表示全部"
    )


def _add_financial(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "kind",
        choices=("profit", "operation", "growth", "balance", "cashflow", "dupont"),
    )
    parser.add_argument("--code", required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--quarter", type=int, required=True, choices=(1, 2, 3, 4))


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="BaoStock query helper")
    sub = parser.add_subparsers(dest="command", required=True)

    kline = sub.add_parser("kline", help="历史 K 线")
    _add_kline(kline)

    daily_all = sub.add_parser("daily-all", help="某日全市场日线")
    daily_all.add_argument("--date", required=True)
    daily_all.add_argument("--kind", choices=("stock", "etf"), default="stock")
    daily_all.add_argument("--limit", type=int, default=100)

    adjust = sub.add_parser("adjust-factor", help="复权因子区间")
    adjust.add_argument("--code", required=True)
    adjust.add_argument("--start", default=None)
    adjust.add_argument("--end", default=None)

    daily_adjust = sub.add_parser("daily-adjust-factor", help="某日除权除息因子")
    daily_adjust.add_argument("--date", required=True)

    dividend = sub.add_parser("dividend", help="分红送转")
    dividend.add_argument("--code", required=True)
    dividend.add_argument("--year", type=int, required=True)
    dividend.add_argument(
        "--year-type", choices=("report", "operate"), default="report"
    )

    financial = sub.add_parser("financial", help="季频财务")
    _add_financial(financial)

    express = sub.add_parser("express", help="业绩快报")
    express.add_argument("--code", required=True)
    express.add_argument("--start", required=True)
    express.add_argument("--end", required=True)

    forecast = sub.add_parser("forecast", help="业绩预告")
    forecast.add_argument("--code", required=True)
    forecast.add_argument("--start", required=True)
    forecast.add_argument("--end", required=True)

    basic = sub.add_parser("stock-basic", help="证券资料")
    basic.add_argument("--code", default="")
    basic.add_argument("--name", default="")

    trade_dates = sub.add_parser("trade-dates", help="交易日历")
    trade_dates.add_argument("--start", required=True)
    trade_dates.add_argument("--end", required=True)

    all_stock = sub.add_parser("all-stock", help="某日证券列表")
    all_stock.add_argument("--date", required=True)

    industry = sub.add_parser("industry", help="行业分类")
    industry.add_argument("--code", default="")
    industry.add_argument("--date", default="")

    constituents = sub.add_parser("index-constituents", help="指数成分")
    constituents.add_argument(
        "--index", required=True, choices=("hs300", "sz50", "zz500")
    )
    constituents.add_argument("--date", default="")

    rates = sub.add_parser("rates", help="利率/准备金率")
    rates.add_argument("--kind", required=True, choices=("deposit", "loan", "reserve"))
    rates.add_argument("--start", default="")
    rates.add_argument("--end", default="")
    rates.add_argument("--year-type", default="0", choices=("0", "1"))

    money = sub.add_parser("money-supply", help="货币供应量")
    money.add_argument("--frequency", required=True, choices=("month", "year"))
    money.add_argument("--start", required=True)
    money.add_argument("--end", required=True)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    if args.command == "kline":
        fields = args.fields
        if not fields:
            if args.frequency in ("5", "15", "30", "60"):
                fields = MINUTE_FIELDS
            elif args.frequency in ("w", "m"):
                fields = WEEKLY_FIELDS
            else:
                fields = DAILY_FIELDS
        params = {
            "code": args.code,
            "start": args.start,
            "end": args.end,
            "frequency": args.frequency,
            "adjust": args.adjust,
            "fields": fields,
        }
        return _run(
            "query_history_k_data_plus",
            params,
            lambda: bs.query_history_k_data_plus(
                args.code,
                fields,
                start_date=args.start,
                end_date=args.end,
                frequency=args.frequency,
                adjustflag=args.adjust,
            ),
            limit=args.limit,
        )

    if args.command == "daily-all":
        api = (
            "query_daily_history_k_AStock"
            if args.kind == "stock"
            else "query_daily_history_k_ETF"
        )
        return _run(
            api,
            {"date": args.date, "limit": args.limit},
            lambda: getattr(bs, api)(date=args.date),
            limit=args.limit,
        )

    if args.command == "adjust-factor":
        return _run(
            "query_adjust_factor",
            {"code": args.code, "start": args.start, "end": args.end},
            lambda: bs.query_adjust_factor(args.code, args.start, args.end),
        )

    if args.command == "daily-adjust-factor":
        return _run(
            "query_daily_adjust_factor",
            {"date": args.date},
            lambda: bs.query_daily_adjust_factor(date=args.date),
        )

    if args.command == "dividend":
        return _run(
            "query_dividend_data",
            {"code": args.code, "year": args.year, "year_type": args.year_type},
            lambda: bs.query_dividend_data(args.code, args.year, args.year_type),
        )

    if args.command == "financial":
        api = {
            "profit": "query_profit_data",
            "operation": "query_operation_data",
            "growth": "query_growth_data",
            "balance": "query_balance_data",
            "cashflow": "query_cash_flow_data",
            "dupont": "query_dupont_data",
        }[args.kind]
        return _run(
            api,
            {"code": args.code, "year": args.year, "quarter": args.quarter},
            lambda: getattr(bs, api)(
                code=args.code, year=args.year, quarter=args.quarter
            ),
        )

    if args.command == "express":
        return _run(
            "query_performance_express_report",
            {"code": args.code, "start": args.start, "end": args.end},
            lambda: bs.query_performance_express_report(
                args.code, args.start, args.end
            ),
        )

    if args.command == "forecast":
        return _run(
            "query_forecast_report",
            {"code": args.code, "start": args.start, "end": args.end},
            lambda: bs.query_forecast_report(args.code, args.start, args.end),
        )

    if args.command == "stock-basic":
        return _run(
            "query_stock_basic",
            {"code": args.code, "name": args.name},
            lambda: bs.query_stock_basic(code=args.code, code_name=args.name),
        )

    if args.command == "trade-dates":
        return _run(
            "query_trade_dates",
            {"start": args.start, "end": args.end},
            lambda: bs.query_trade_dates(start_date=args.start, end_date=args.end),
        )

    if args.command == "all-stock":
        return _run(
            "query_all_stock",
            {"date": args.date},
            lambda: bs.query_all_stock(day=args.date),
        )

    if args.command == "industry":
        return _run(
            "query_stock_industry",
            {"code": args.code, "date": args.date},
            lambda: bs.query_stock_industry(code=args.code, date=args.date),
        )

    if args.command == "index-constituents":
        api = {
            "hs300": "query_hs300_stocks",
            "sz50": "query_sz50_stocks",
            "zz500": "query_zz500_stocks",
        }[args.index]
        return _run(
            api,
            {"index": args.index, "date": args.date},
            lambda: getattr(bs, api)(date=args.date),
        )

    if args.command == "rates":
        if args.kind == "deposit":
            return _run(
                "query_deposit_rate_data",
                {"start": args.start, "end": args.end},
                lambda: bs.query_deposit_rate_data(
                    start_date=args.start, end_date=args.end
                ),
            )
        if args.kind == "loan":
            return _run(
                "query_loan_rate_data",
                {"start": args.start, "end": args.end},
                lambda: bs.query_loan_rate_data(
                    start_date=args.start, end_date=args.end
                ),
            )
        return _run(
            "query_required_reserve_ratio_data",
            {"start": args.start, "end": args.end, "year_type": args.year_type},
            lambda: bs.query_required_reserve_ratio_data(
                start_date=args.start, end_date=args.end, yearType=args.year_type
            ),
        )

    if args.command == "money-supply":
        if args.frequency == "month":
            return _run(
                "query_money_supply_data_month",
                {"start": args.start, "end": args.end},
                lambda: bs.query_money_supply_data_month(
                    start_date=args.start, end_date=args.end
                ),
            )
        return _run(
            "query_money_supply_data_year",
            {"start": args.start, "end": args.end},
            lambda: bs.query_money_supply_data_year(
                start_date=args.start, end_date=args.end
            ),
        )

    return 2


if __name__ == "__main__":
    sys.exit(main())
