---
name: baostock
description: 指导 Pi 使用已安装的 BaoStock 0.9.40 查询 A 股、ETF、指数的历史行情、复权、财务、业绩、分红、证券资料、交易日历、指数成分、行业分类和宏观利率货币数据；说明字段、单位、覆盖范围与空结果处理，缺失数据再转 AKShare 或网页检索。
---

# BaoStock：先判断能力，再查数据

本 Skill 是查询指导，不是安装说明。环境已安装 `baostock` 0.9.40，暴露 26 个 `query_*` API（23 个传统 API + 3 个每日批量 API）。

阅读顺序：本文件的路由 → `references/api-catalog.md` 选 API 和字段 → `references/recipes.md` 取代码 → `references/data-coverage.md` 查覆盖、单位和空结果。不要一次读完所有参考文件。

## 30 秒上手

```python
import baostock as bs

lg = bs.login()  # 默认匿名账号 anonymous
if lg.error_code != "0":
    raise RuntimeError(lg.error_msg)
try:
    rs = bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,close,pctChg,volume,amount",
        start_date="2026-01-05",
        end_date="2026-01-09",
        frequency="d",
        adjustflag="3",
    )
    if rs.error_code != "0":
        raise RuntimeError(rs.error_msg)
    rows = []
    while rs.next():  # 自动翻页
        rows.append(dict(zip(rs.fields, rs.get_row_data())))
    print(rows)
finally:
    bs.logout()
```

- 所有 `query_*` 返回 `ResultData`（旧文档常称 ResultSet），不是 DataFrame。用 `rs.fields`、`rs.next()`、`rs.get_row_data()` 读取。
- `rs.error_code == "0"` 只表示请求成功；**空结果也是 "0" + 0 行**，不等于接口异常。
- 不要依赖 `rs.get_data()`。它内部使用已被 pandas 2.x 移除的 `DataFrame.append`，超过 2000 行会报错；请手动构造 DataFrame。
- 参数错误、非法字段、起始日期大于终止日期会返回非 0 错误码（如 `10004006`、`10004009`、`10004012`）。

## 代码、频率与复权

| 项目 | 规则 |
| --- | --- |
| 证券代码 | `sh.600519`、`sz.000001`、`sh.000300`、`sh.512480`；仅沪/深，无 `bj.`、港股、美股、B 股 |
| 频率 | `d` 日、`w` 周、`m` 月、`5/15/30/60` 分钟；不区分大小写；指数无分钟线 |
| 复权 | `adjustflag="3"` 不复权（默认）、`"2"` 前复权、`"1"` 后复权 |
| 字段集 | 日线 17 列；周/月线 11 列；分钟线 9 列。传错字段直接报 `10004012` |
| 时点 | 只有历史数据；当日数据要等收盘后入库，没有盘中实时行情 |

## 查询脚本

常用查询优先用 `scripts/query.py`，它统一登录/登出、字段默认值和 JSON 输出；失败返回 `{"ok": false}` 并退出 1。

```bash
# 在仓库根执行；路径相对本 Skill 目录
.venv/bin/python skills/baostock/scripts/query.py kline \
  --code sh.600519 --start 2026-11-01 --end 2026-11-20 --frequency d
.venv/bin/python skills/baostock/scripts/query.py financial profit \
  --code sh.600519 --year 2025 --quarter 4
.venv/bin/python skills/baostock/scripts/query.py trade-dates \
  --start 2026-11-01 --end 2026-11-30
```

子命令：`kline`、`daily-all`、`adjust-factor`、`daily-adjust-factor`、`dividend`、`financial`、`express`、`forecast`、`stock-basic`、`trade-dates`、`all-stock`、`industry`、`index-constituents`、`rates`、`money-supply`。脚本未覆盖的 API 再按本文件的路由直接写 Python。

## 需求路由

| 需求 | 入口 |
| --- | --- |
| 某股/指数/ETF 区间日线 | `query_history_k_data_plus` |
| 某股票/指数在某日收盘点位 | 同上，`start_date=end_date=该日`；指数取 `close`（点） |
| 5/15/30/60 分钟 K 线 | 同上，`frequency="5"` 等；指数不可用 |
| 周线/月线 | 同上，`frequency="w"/"m"`，字段用 11 列版本 |
| 前/后复权行情、复权因子 | 同上 `adjustflag`；因子用 `query_adjust_factor` |
| 盈利/营运/成长/偿债/现金流/杜邦 | `query_profit_data`、`query_operation_data`、`query_growth_data`、`query_balance_data`、`query_cash_flow_data`、`query_dupont_data` |
| 业绩快报/预告 | `query_performance_express_report`、`query_forecast_report` |
| 分红送转 | `query_dividend_data` |
| 股票名称/上市日/类型 | `query_stock_basic` |
| 交易日历、上一/下一交易日 | `query_trade_dates` |
| 某日全部证券代码 | `query_all_stock` |
| 沪深300/上证50/中证500 成分 | `query_hs300_stocks`、`query_sz50_stocks`、`query_zz500_stocks` |
| 行业分类 | `query_stock_industry` |
| 某日全市场 A 股/ETF 日线 | `query_daily_history_k_AStock`、`query_daily_history_k_ETF` |
| 某日发生除权除息的复权因子 | `query_daily_adjust_factor` |
| 存贷款利率、准备金率、货币供应量 | `query_deposit_rate_data`、`query_loan_rate_data`、`query_required_reserve_ratio_data`、`query_money_supply_data_month`、`query_money_supply_data_year` |

## 覆盖与限制（摘要）

- 有：沪深 A 股、ETF、指数的日/周/月 K 线；A 股与 ETF 的分钟线；季频财务、业绩快报/预告、分红、复权、证券资料、交易日历、三大指数成分、行业分类和少量宏观利率/货币。
- 无：实时行情、新闻/政策原文、北向资金/资金流、期货、期权、可转债 K 线、港股、美股、北交所、B 股、指数分钟线。
- 股票价格单位为元，指数为点；成交量单位为股，成交额为元；`turn`、`pctChg` 为百分数；财务比率是小数比例（`0.3446` = 34.46%）。
- 财报的 `statDate` 是报告期末，`pubDate` 是披露日；研究“当时可知”用 `pubDate <= as_of`。
- 估值字段只有股票日线提供；ETF、指数、周/月/分钟线没有。
- 具体覆盖日期、空结果、停牌和单位差异见 `references/data-coverage.md`。

## 查询速度

- 日线、财务、日历查询通常很快。较早年份的分钟线可能超过 60 秒；设置超时，不要紧密重试。
- 指数分钟线返回 0 行、`error_code="0"`，不是接口故障。
- 空结果先按“非交易日、未披露、无分红、超出覆盖”排查，不要直接判为接口异常。

## BaoStock / AKShare / 网页检索如何选

| 场景 | 首选 |
| --- | --- |
| 历史日/周/月/分钟 K 线、复权、财务、分红、成分股、行业、交易日历 | BaoStock |
| 当日实时/盘中行情、新闻、政策、公告全文、北向资金、资金流、期货、期权、可转债、港美股 | AKShare 或网页检索 |
| BaoStock 返回空、数据明显过期、或需要官方公告原文 | 先用 AKShare 补，再用交易所/公司公告核对 |

回答时记录：查询日期 `as_of`、数据最新日期、复权口径、单位、`statDate`/`pubDate`。不把历史表当实时新闻，不把未公布财报当已知信息。

## 参考
- 本 Skill 目录：`references/api-catalog.md`、`references/recipes.md`、`references/data-coverage.md`
- 官方 Python API：https://www.baostock.com/mainContent?file=pythonAPI.md
- 数据范围：https://www.baostock.com/mainContent?file=home.md
实测环境：BaoStock `0.9.40`，数据查询日期 2026-11-23。文档与实测不一致处已在 `references/data-coverage.md` 标注。