# BaoStock 任务配方

以下 18 个配方都假定先执行本节的登录与 `fetch()`。所有返回列都是**字符串**；数值计算前先 `pd.to_numeric(..., errors="coerce")`，空字符串会变成 `NaN`。

```python
import baostock as bs
import pandas as pd


def fetch(rs):
    """把 ResultData 读完并转成 DataFrame；自动翻页。"""
    if rs.error_code != "0":
        raise RuntimeError(f"{rs.error_code}: {rs.error_msg}")
    rows = []
    while rs.next():
        rows.append(dict(zip(rs.fields, rs.get_row_data())))
    return pd.DataFrame(rows, columns=rs.fields)


lg = bs.login()  # 默认匿名账号
if lg.error_code != "0":
    raise RuntimeError(lg.error_msg)
try:
    pass  # 把下面任一配方放在这里
finally:
    bs.logout()
```

## 1. 查询某股票在某个日期的收盘价、涨跌幅

```python
df = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,close,preclose,pctChg,turn,volume,amount",
        start_date="2026-11-20",
        end_date="2026-11-20",
        frequency="d",
        adjustflag="3",
    )
)
print(df.to_dict("records"))
```

## 2. 查询某指数在某个日期的收盘点位

```python
df = fetch(
    bs.query_history_k_data_plus(
        "sh.000300",
        "date,code,open,high,low,close,preclose,pctChg,volume,amount",
        start_date="2026-11-20",
        end_date="2026-11-20",
        frequency="d",
        adjustflag="3",
    )
)
# close 是指数点位；volume/amount 是成分股汇总，不是点位
print(df[["date", "close", "pctChg"]].to_dict("records"))
```

## 3. 查询区间日线（股票/ETF/指数通用）

```python
df = fetch(
    bs.query_history_k_data_plus(
        "sh.512480",
        "date,code,open,high,low,close,preclose,volume,amount,turn,pctChg",
        start_date="2026-01-05",
        end_date="2026-11-20",
        frequency="d",
        adjustflag="3",
    )
)
print(df.tail(5).to_dict("records"))
```

- 股票日线可加 `peTTM,pbMRQ,psTTM,pcfNcfTTM,isST,tradestatus`；ETF/指数不要加估值字段。
- 指数日线不要传 `turn/tradestatus/isST` 依赖其含义，官方不承诺。

股票日线估值查询（仅日线、仅股票）：

```python
valuation = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,close,peTTM,pbMRQ,psTTM,pcfNcfTTM",
        start_date="2026-11-01",
        end_date="2026-11-20",
        frequency="d",
        adjustflag="3",
    )
)
valuation["peTTM"] = pd.to_numeric(valuation["peTTM"], errors="coerce")
print(valuation.to_dict("records"))
```

亏损或数据缺失时估值返回空字符串；ETF/指数/周/月/分钟线没有估值。

## 4. 查询最近 N 个交易日（先查日历再查行情）

```python
cal = fetch(bs.query_trade_dates(start_date="2026-10-01", end_date="2026-11-20"))
days = cal.loc[cal["is_trading_day"] == "1", "calendar_date"].tolist()
start = days[-20]
df = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,close,pctChg",
        start_date=start,
        end_date=days[-1],
        frequency="d",
        adjustflag="3",
    )
)
print(df.to_dict("records"))
```

## 5. 查询上一交易日 / 下一交易日

```python
target = "2026-11-23"
cal = fetch(bs.query_trade_dates(start_date="2026-11-01", end_date="2026-12-15"))
trading = cal.loc[cal["is_trading_day"] == "1", "calendar_date"].tolist()
prev_day = (
    max(d for d in trading if d < target) if any(d < target for d in trading) else None
)
next_day = (
    min(d for d in trading if d > target) if any(d > target for d in trading) else None
)
print(prev_day, next_day)
```

## 6. 查询 5/15/30/60 分钟 K 线

```python
df = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,time,code,open,high,low,close,volume,amount,adjustflag",
        start_date="2026-11-20",
        end_date="2026-11-20",
        frequency="5",
        adjustflag="3",
    )
)
df["dt"] = pd.to_datetime(df["time"].str[:14], format="%Y%m%d%H%M%S")
print(df.head().to_dict("records"))
```

- 指数没有分钟线，返回 0 行；ETF 分钟线自 2026-01-05 起。
- `time` 是 bar 结束时间；5 分钟首根 09:35，日线 48 根。

## 7. 查询周线/月线（只用已完成周期）

```python
weekly = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg",
        start_date="2026-01-01",
        end_date="2026-11-20",
        frequency="w",
        adjustflag="3",
    )
)
monthly = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg",
        start_date="2026-01-01",
        end_date="2026-11-20",
        frequency="m",
        adjustflag="3",
    )
)
print(weekly.tail(2).to_dict("records"), monthly.tail(2).to_dict("records"))
```

周/月线没有 `preclose/tradestatus/估值/isST`；传了会报 `10004012`。

## 8. 查询前复权/后复权行情

```python
forward = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,open,high,low,close,adjustflag",
        start_date="2025-01-01",
        end_date="2026-11-20",
        frequency="d",
        adjustflag="2",  # 2=前复权
    )
)
backward = fetch(
    bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,open,high,low,close,adjustflag",
        start_date="2025-01-01",
        end_date="2026-11-20",
        frequency="d",
        adjustflag="1",  # 1=后复权
    )
)
print(forward.iloc[-1].to_dict(), backward.iloc[-1].to_dict())
```

- `adjustflag="3"` 不复权，是默认值。
- 指数忽略复权参数并返回 3；ETF 有分红因子时才支持复权（如 `sh.510300`），无因子的 ETF 返回 3（如 `sh.512480`）。

## 9. 查询分红送转并去重

```python
div = fetch(bs.query_dividend_data("sh.600519", 2025, "report"))
# 实测同一方案可能重复多行，按除权日 + 每股股利去重
div = div.drop_duplicates(
    subset=["dividOperateDate", "dividCashPsBeforeTax", "dividStocksPs"]
)
print(
    div[
        [
            "dividPlanAnnounceDate",
            "dividOperateDate",
            "dividCashPsBeforeTax",
            "dividCashStock",
        ]
    ]
)
```

`yearType` 只认小写 `report`（预案公告年）和 `operate`（除权年）。

## 10. 查询复权因子（事件式）

```python
factor = fetch(
    bs.query_adjust_factor(
        "sh.600519",
        start_date="2020-01-01",
        end_date="2026-11-20",
    )
)
print(factor.to_dict("records"))
```

- 只在除权除息日有记录，不是逐日因子。
- 默认 `start_date` 是 2015-01-01；算更早复权价要显式传更早日期。
- 无分红送配的证券返回 0 行；ETF 也可能为空。

## 11. 查询财务指标（盈利/成长/偿债/现金流/杜邦）

```python
profit = fetch(bs.query_profit_data(code="sh.600519", year=2025, quarter=4))
growth = fetch(bs.query_growth_data(code="sh.600519", year=2025, quarter=4))
balance = fetch(bs.query_balance_data(code="sh.600519", year=2025, quarter=4))

# 官方标 %，实测是小数比例：0.3446 -> 34.46%
profit["roe_pct"] = pd.to_numeric(profit["roeAvg"], errors="coerce") * 100
growth["net_profit_yoy_pct"] = pd.to_numeric(growth["YOYNI"], errors="coerce") * 100
print(profit[["pubDate", "statDate", "roe_pct"]].to_dict("records"))
print(growth[["pubDate", "statDate", "net_profit_yoy_pct"]].to_dict("records"))
print(balance[["liabilityToAsset", "currentRatio"]].to_dict("records"))
```

`quarter=4` 是年报；`statDate` 是报告期末，`pubDate` 是披露日。未披露返回 0 行。

## 12. 查询业绩预告 / 业绩快报

```python
forecast = fetch(
    bs.query_forecast_report(
        "sh.600519",
        start_date="2025-01-01",
        end_date="2026-11-20",
    )
)
express = fetch(
    bs.query_performance_express_report(
        "sh.600000",
        start_date="2025-01-01",
        end_date="2026-11-20",
    )
)
print(forecast.to_dict("records"))
print(
    express[
        [
            "performanceExpPubDate",
            "performanceExpStatDate",
            "performanceExpressROEWa",
            "performanceExpressGRYOY",
        ]
    ].to_dict("records")
)
```

- 两者都是自愿披露，空结果不等于没有业绩。
- 预告 `profitForcastChgPctUp/Dwn` 是百分点；快报 `ROEWa` 是百分点，`EPSChgPct/GRYOY/OPYOY` 实测是小数比例。

## 13. 查询股票名称、上市日、证券类型

```python
basic = fetch(bs.query_stock_basic(code="sh.600519"))
# 名称模糊查询；可能返回多条，必须核对
matches = fetch(bs.query_stock_basic(code_name="茅台"))
print(basic.to_dict("records"))
print(matches[["code", "code_name", "type", "status"]].to_dict("records"))
```

`type`：1 股票、2 指数、4 可转债、5 ETF；`status`：1 上市、0 退市。可转债只有资料，没有 K 线。

## 14. 查询指数成分股

```python
hs300 = fetch(bs.query_hs300_stocks(date="2026-11-20"))
sz50 = fetch(bs.query_sz50_stocks(date="2026-11-20"))
zz500 = fetch(bs.query_zz500_stocks(date="2026-11-20"))
print(len(hs300), len(sz50), len(zz500))
print(hs300.head(3).to_dict("records"))
```

- 返回的是 `date` 当日或之前最近一个周一快照，`updateDate` 可能早于请求日。
- 请求日过早可能 0 行；先用 `len()` 检查。

## 15. 查询行业分类

```python
industry = fetch(bs.query_stock_industry(code="sh.600519"))
all_industry = fetch(bs.query_stock_industry(date="2026-11-20"))
print(industry.to_dict("records"))
print(all_industry["industryClassification"].value_counts())
```

实测 `industryClassification` 为“证监会行业分类”；`industry` 可能为空字符串。不同分类标准不能混用。

## 16. 查询某日全市场 A 股 / ETF 日线

```python
a_stock = fetch(bs.query_daily_history_k_AStock(date="2026-11-20"))
etf = fetch(bs.query_daily_history_k_ETF(date="2026-11-20"))
print(a_stock.shape, etf.shape)
print(a_stock[["code", "close", "pctChg"]].head().to_dict("records"))
```

- 仅不复权（`adjustflag=3`），没有复权参数。
- A 股接口不含指数/ETF；ETF 接口不含股票/指数；非交易日 0 行。
- 一次最多 20000 行，`next()` 可翻页。

## 17. 查询某日发生除权除息的复权因子

```python
events = fetch(bs.query_daily_adjust_factor(date="2026-06-26"))
print(events.to_dict("records"))
```

只返回当日有除权除息的证券；非交易日/无事件时 0 行。要某只证券的连续因子，用 `query_adjust_factor`。

## 18. 查询货币供应量 / 利率

```python
money_month = fetch(bs.query_money_supply_data_month("2026-01", "2026-10"))
money_year = fetch(bs.query_money_supply_data_year("2020", "2024"))
deposit = fetch(bs.query_deposit_rate_data("2015-01-01", "2015-12-31"))
print(money_month.tail(2).to_dict("records"))
print(money_year.tail(2).to_dict("records"))
print(deposit.tail(2).to_dict("records"))
```

- 货币量单位为亿元；同比/环比为 %。
- 存贷款基准利率止于 2015-10-24；准备金率最后生效 2018-07-05；不要当当前利率。

## 排错清单

| 现象 | 处理 |
| --- | --- |
| `error_code != "0"` | 看 `error_msg`；常见字段/频率不匹配、日期倒置、未登录 |
| 0 行但 `error_code == "0"` | 非交易日、未披露、无分红、无成分、指数分钟、日期超范围；换日期或换 API |
| 数值全是字符串 | 用 `pd.to_numeric(..., errors="coerce")`，不要直接 `sum()` |
| 财务百分比差 100 倍 | 先确认该字段实测是小数比例还是百分点；本 Skill 已标注 |
| 最新一天没数据 | 日线约 17:30、分钟约 20:00 入库；盘中/当日无数据 |
| 复权价对不上 | 检查 `adjustflag`、起始日期是否早于 2015、是否混用前/后复权 |