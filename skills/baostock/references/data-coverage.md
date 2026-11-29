# BaoStock 数据能力与覆盖矩阵

实测环境：仓库根 `.venv`，BaoStock `0.9.40`，查询日期 2026-11-23。
“实测”指用真实查询验证过；“官方”指官方文档声明但本次未逐项抽查；“未验证”以官方返回为准。

## 一句话结论

BaoStock 适合查**沪深 A 股、ETF、指数的历史日/周/月 K 线，A 股与 ETF 的分钟 K 线，季频财务、业绩预告/快报、分红、复权因子、证券资料、交易日历、三大指数成分、行业分类和少量宏观利率/货币数据**。
它**没有实时行情、新闻政策、资金流/北向、期货期权、可转债 K 线、港美股、北交所/B 股、指数分钟线、分析师预测和公告全文**。

## 能提供什么

| 数据类别 | 标的 | API | 频率 / 历史范围 | 关键限制 |
| --- | --- | --- | --- | --- |
| 历史行情 | 沪深 A 股 | `query_history_k_data_plus` | 日/周/月；日线 1990-12-19 起 | 日线含停牌日；周/月线字段更少 |
| 历史行情 | 沪深 A 股 | 同上 | 5/15/30/60 分钟；约 2020-01-03 起（滚动近 5 年） | 实测 2020-01-02 已有数据；更早为空 |
| 历史行情 | ETF | 同上 | 日/周/月；官方称 2005-02-23 起 | 实测 `sh.512480` 日线 2019-06-12 起有数据；估值字段为空 |
| 历史行情 | ETF | 同上 | 5/15/30/60 分钟；2026-01-05 起 | 2026-01-05 之前无分钟数据 |
| 历史行情 | 指数 | 同上 | 日/周/月；官方称 2006-01-01 起 | 实测 `sh.000300` 2005-04-01 有数据；**无分钟线** |
| 估值 | A 股 | 同上，日线字段 | 日频；随日线更新 | 仅 `peTTM/pbMRQ/psTTM/pcfNcfTTM`；ETF/指数/周/月/分钟无 |
| 交易状态/ST | A 股 | 同上，日线字段 | 日频 | `tradestatus` 1 正常/0 停牌；`isST` 1 是/0 否；仅日线，无公告原因 |
| 全市场日线 | A 股 | `query_daily_history_k_AStock` | 单日；实测 2001 年起 | 仅不复权；不含指数/ETF；非交易日空 |
| 全市场日线 | ETF | `query_daily_history_k_ETF` | 单日；实测 2020 年起 | 仅不复权；不含股票/指数；非交易日空 |
| 除权除息 | A 股、ETF | `query_dividend_data` | 按年；预案公告年或除权年 | 实测有重复行，需去重 |
| 复权因子 | A 股、ETF | `query_adjust_factor` | 事件式；默认 2015 起 | 只在除权日有记录；无分红返回空 |
| 当日复权因子 | 全市场 | `query_daily_adjust_factor` | 单日 | 只返回当日除权除息证券 |
| 季频财务 | A 股 | `query_profit_data`、`query_operation_data`、`query_growth_data`、`query_balance_data`、`query_cash_flow_data`、`query_dupont_data` | 季频；2007 年至今 | 比率字段实测为小数比例；缺失为空串 |
| 业绩快报 | A 股 | `query_performance_express_report` | 2006 年至今 | 自愿披露，缺失正常；按公告/更新日筛选 |
| 业绩预告 | A 股 | `query_forecast_report` | 2003 年至今 | 自愿披露，缺失正常；增长上下限为百分点 |
| 证券资料 | 股票/指数/ETF/可转债 | `query_stock_basic` | 当前快照 + 上市/退市日 | 无北交所、B 股、港美股；可转债无 K 线 |
| 交易日历 | 上交所口径 | `query_trade_dates` | 1990-12-19 起，含未来日期 | `is_trading_day` 0/1；周末也返回行 |
| 当日证券列表 | A 股、指数、ETF | `query_all_stock` | 与日 K 同步 | 仅交易日；不含可转债、北交所、B 股 |
| 指数成分 | 沪深300/上证50/中证500 | `query_hs300_stocks`、`query_sz50_stocks`、`query_zz500_stocks` | 每周一更新；历史快照 | 返回 `updateDate` 快照，不等于请求日 |
| 行业分类 | A 股 | `query_stock_industry` | 每周一更新；历史快照 | 实测为证监会行业分类；行业可为空 |
| 宏观 | 全国 | `query_deposit_rate_data`、`query_loan_rate_data`、`query_required_reserve_ratio_data`、`query_money_supply_data_month`、`query_money_supply_data_year` | 利率到 2015/2018；货币月度到 2026-10、年度到 2024 | 利率数据已停止更新，不能当当前值 |

## 不能提供什么

| 缺口 | 说明 | 替代 |
| --- | --- | --- |
| 实时/盘中行情 | 无 tick、盘口、Level-2；当日数据收盘后入库 | AKShare / 行情网页 |
| 新闻、政策、研报、公告全文 | 只有结构化财务和分红字段，无文本公告 | AKShare、交易所/公司公告、网页检索 |
| 北向资金、主力/散户资金流 | 无相关 API | AKShare |
| 期货、期权 | 无 | AKShare / 交易所 |
| 可转债 K 线 | `query_stock_basic` 有可转债资料（type=4），但 `query_history_k_data_plus` 实测 0 行 | AKShare |
| 港股、美股、外汇 | 无；代码只支持 `sh.`/`sz.` | AKShare / 其他数据源 |
| 北交所、B 股 | 实测 `bj.430047`、`sh.900901`、`sz.200002` 均不在 `query_stock_basic` | AKShare |
| 指数分钟线 | 官方明确不支持；实测返回 0 行、`error_code="0"` | AKShare / 其他 |
| 基金净值、持仓、份额 | 只有 ETF 二级市场 K 线，无基金净值/持仓 | AKShare |
| 完整三大报表科目 | 只有派生比率和 `netProfit/MBRevenue/totalShare/liqaShare` 等少量字段，没有完整资产负债表/利润表/现金流量表科目 | 巨潮/交易所公告、AKShare |
| 分析师预测、一致预期 | 无 | 网页检索 |
| 融资融券、龙虎榜、股权质押、大宗交易 | 无 | AKShare |
| 指数估值 | 实测请求估值返回 `0.000000`，不可用 | 其他数据源 |
| GDP、CPI、PMI、Shibor、汇率 | 无；旧更新日志提到的 Shibor 接口在 0.9.40 也不存在 | AKShare、官方统计 |
| 任意指数/板块成分 | 只有沪深300、上证50、中证500 三个接口 | 中证指数官网、AKShare |
| IPO 日历、停复牌公告、公司治理事件 | 无；只有 `stock_basic` 的 `ipoDate/outDate` 和日线 `tradestatus` | 交易所、AKShare |
| 板块/概念资金流 | 无 | AKShare |

## 频率与字段覆盖

| frequency | 股票 | ETF | 指数 | 主要字段 |
| --- | --- | --- | --- | --- |
| `d` | 支持 | 支持 | 支持 | 17 列；估值仅股票有值 |
| `w` | 支持 | 支持 | 支持 | 11 列：`date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg` |
| `m` | 支持 | 支持 | 支持 | 同周线 |
| `5/15/30/60` | 支持 | 支持（2026-01-05 起） | **不支持** | 9 列：`date,time,code,open,high,low,close,volume,amount,adjustflag` |

字段不匹配频率会返回 `10004012`。例如周线传 `preclose` 或 `peTTM` 都报错；指数周线不返回 `preclose`。

## 单位与口径

| 字段/数据 | 单位/口径 |
| --- | --- |
| 股票 `open/high/low/close/preclose` | 人民币元 |
| 指数 `open/high/low/close/preclose` | 点 |
| `volume` | 股；指数为成分股成交量汇总 |
| `amount` | 人民币元；指数为成分股成交额汇总 |
| `turn` | 百分数（`0.5666` = 0.5666%） |
| `pctChg` | 百分数（`1.896487` = 1.896487%） |
| `peTTM/pbMRQ/psTTM/pcfNcfTTM` | 倍数；空串表示缺失，不是 0 |
| 财务 `roeAvg/npMargin/gpMargin` | **小数比例**，`0.344620` = 34.4620%；官方标 `%`，实测未乘 100 |
| 成长 `YOY*` | 小数比例，`-0.045049` = -4.5049% |
| 杜邦/偿债/现金流比率 | 小数比例或倍数（如 `liabilityToAsset=0.164154` 即 16.4154%） |
| 业绩预告 `profitForcastChgPctUp/Dwn` | 百分点（`14.67` = 14.67%） |
| 快报 `performanceExpressROEWa` | 百分点（`6.28` = 6.28%） |
| 快报 `EPSChgPct/GRYOY/OPYOY` | 实测小数比例（`0.271028` = 27.1028%） |
| 货币供应量 | 亿元；同比/环比为 % |
| 存贷款利率、准备金率 | % |
| 分红 `dividCashPsBeforeTax` | 每股税前股利（元/股），如 `27.673` |
| `totalShare/liqaShare` | 股 |

## 更新时点与延迟

官方更新节奏（`home.md`）：

| 数据 | 完成时间 |
| --- | --- |
| 日 K 线 | 当前交易日 17:30 |
| 复权因子 | 当前交易日 18:00 |
| 分钟 K 线 | 当前交易日 20:00 |
| 其它财务报告 | 第二自然日 01:30 |
| 周 K 线 | 周六 17:30 |
| 月 K 线 | 每月 1 号 17:30 |
| 三大指数成分 | 每周一下午 |

实测 2026-11-23（周一）查询：日线和 5 分钟线最新只到 2026-11-20，11-23 返回 0 行。不要在收盘前把“今天没有数据”解释为停牌或接口故障。

## 空结果与字符串行为

| 场景 | 返回 |
| --- | --- |
| 非交易日查日线/分钟/全市场 | `error_code="0"`，0 行 |
| 指数查分钟线 | `error_code="0"`，0 行 |
| 未披露财报/预告/快报 | `error_code="0"`，0 行 |
| 无分红、无复权因子 | `error_code="0"`，0 行 |
| 停牌日线 | 有行；OHLC 等于前收；`volume=amount=0`；`turn=""` |
| 停牌分钟线 | 无行 |
| 退市后 | 无 K 线；退市前有 |
| 财务比率分母为 0/缺失 | 空字符串 |
| ETF 估值 | 空字符串 |
| 指数估值 | 实测 `0.000000`（不是空串） |
| `outDate` 未退市 | 空字符串 |
| `industry` 无分类 | 空字符串 |
| 分红未披露日期 | 空字符串 |

所有字段以字符串返回；空字符串不能直接 `float()` 或当 0。

## 数据质量与使用注意

1. **分红重复**：实测 `query_dividend_data("sh.600519", 2025, "report")` 返回 6 行，按除权日+每股股利去重后只有 2 个方案；2026 年 5 行去重后 1 个方案。使用前必须去重。
2. **指数成交量为成分股汇总**：`sh.000300` 的 `volume/amount` 不是指数点位或指数成交量口径。
3. **指数估值不可用**：请求 `peTTM` 等返回 `0.000000`，不能当真实估值。
4. **ETF `isST` 恒为 1**（实测 512480/510010 等），对 ETF 无意义。
5. **成分股是快照**：`updateDate` 是最近周一，不是请求日；历史研究要用 `updateDate <= as_of` 的快照。
6. **行业分类口径**：实测全部为“证监会行业分类”，不要与申万行业名称混用；`industry` 可能为空。
7. **代码/名称变化**：实测 `sz.302132` 在 2020 年已有历史数据，而 `query_stock_basic` 的 `ipoDate=2010-08-27`；按当前代码回溯时注意重组/更名沿革。
8. **复权因子事件式**：只在除权日有一条，计算某日复权价要取“小于等于该日”的最近因子；`query_adjust_factor` 默认从 2015 开始，查更早必须显式传 `start_date`。
9. **前复权会随未来分红变化**：同一历史日期在不同查询日的前复权价格可能不同；研究时固定 `as_of` 或使用后复权/不复权。
10. **财报时点**：`statDate` 是报告期末，`pubDate` 是披露日。回测/事实查证只能用 `pubDate <= as_of` 的记录。
11. **业绩预告/快报自愿披露**：缺失不代表公司没有业绩，也不代表没有事件。
12. **存款/贷款利率过期**：最后一条是 2015-10-24；准备金率最后生效 2018-07-05；年度货币只到 2024。回答“当前利率/货币”时必须换数据源。

## 官方文档与安装包实测的差异

| 项目 | 官方文档 | 实测 0.9.40 | 建议 |
| --- | --- | --- | --- |
| API 数量 | 当前文档 26 个；GitHub 旧文档 23 个 | 26 个 `query_*` | 以 26 个为准 |
| 返回类型 | 多处写“pandas DataFrame” | 全部返回 `ResultData`；需 `next()` 读取 | 用 `ResultData` 写法 |
| `get_data()` | 官方称返回 DataFrame | 单页可用；多页在 pandas 2.3.3 因 `DataFrame.append` 移除而报错 | 不依赖，手动构造 |
| 指数不支持字段 | 称 adjustflag/turn/tradestatus/isST/估值不支持或空串 | 请求后 `turn/tradestatus/isST` 有值、`adjustflag=3`、估值 `0.000000` | 不依赖指数这些字段 |
| 指数起点 | 2006-01-01 | `sh.000300` 2005-04-01 有数据 | 以实际返回为准 |
| 股票分钟起点 | 2020-01-03 | 2020-01-02 有 48 根 5 分钟线 | 以实际返回为准 |
| 财务比率单位 | 标 `%`，算法写 `*100%` | 返回小数比例（`0.074617` = 7.46%） | 报告时乘 100 |
| `query_all_stock` 范围 | A 股、指数 | 还包含 ETF | 需要时按代码前缀过滤 |
| ETF 批量接口字段 | 字段表未列估值和 isST | 实际返回 18 列，估值空、isST=1 | 以 `rs.fields` 为准 |
| 分红重复 | 未提示当前重复 | 2025/2026 年有重复行 | 去重 |
| 任务提示“5 分钟从 2026-01-05” | — | 这是 **ETF** 分钟起点；股票分钟约 2020 起 | 区分标的 |

## 实测样例（便于复核）

| 查询 | 结果 |
| --- | --- |
| `query_history_k_data_plus("sh.600519", ..., 2026-11-20, d)` | `close=1485.7500`，`pctChg=1.749100`，`volume=6722940`，`amount=9796311852.3800` |
| `query_history_k_data_plus("sh.000300", ..., 2026-01-05, d)` | `close=4717.7457`，`pctChg=1.896487`，`volume=23414483900`，`amount=630577351311.4000` |
| `query_history_k_data_plus("sh.512480", ..., 2026-01-05, d)` | `close=1.5300`，`pctChg=4.508200`，`volume=1186255556`，`amount=1793104036.0000` |
| `query_history_k_data_plus("sh.600519", ..., 2026-01-05, 5)` | 48 根；09:35 `close=1397.3400`；成交量求和 `7094942`，与日线一致 |
| `query_history_k_data_plus("sh.000300", ..., 2026-01-05, 5)` | 0 行，`error_code="0"` |
| `query_profit_data("sh.600519", 2025, 4)` | `pubDate=2026-04-17`，`statDate=2025-12-31`，`roeAvg=0.344620`，`npMargin=0.505279` |
| `query_growth_data("sh.600519", 2025, 4)` | `YOYNI=-0.045049`，`YOYPNI=-0.045323` |
| `query_performance_express_report("sh.600000", 2025-01-01, 2026-11-23)` | 4 条；2026-08-13 报告期 2026-06-30 |
| `query_forecast_report("sh.600519", 2025-01-01, 2026-11-23)` | 1 条；2025-01-03，类型“略增”，上限/下限 14.67 |
| `query_stock_industry(code="sh.600519")` | `updateDate=2026-11-16`，`industry=C15酒、饮料和精制茶制造业`，`industryClassification=证监会行业分类` |
| `query_hs300_stocks(date="2026-01-05")` | 300 行，`updateDate=2026-01-05` |
| `query_stock_basic(code="sh.600519")` | type=1，status=1，ipoDate=2001-08-27 |
| `query_stock_basic(code="sh.512480")` | type=5（ETF），ipoDate=2019-06-12 |
| `query_stock_basic(code="sh.000300")` | type=2（指数），ipoDate=2005-04-08 |
| `query_adjust_factor("sh.600519", 2026)` | 2026-06-26，`foreAdjustFactor=1.000000`，`backAdjustFactor=7.669257` |
| `query_trade_dates("2026-11-20", "2026-12-31")` | 11-20 为 1，11-21/22 为 0，11-23 为 1 |
| `query_all_stock("2026-11-20")` | 7452 行；含 `sh.512480`、`sh.000300`；非交易日 0 行 |
| `query_stock_basic()` | 9041 行：股票 5566、指数 596、可转债 1151、ETF 1728 |
| `query_stock_industry()` | 5563 行，`updateDate=2026-11-16` |
| `query_money_supply_data_month("2026-01", "2026-10")` | 10 行；2026-10 M2=`3590550.610000` 亿元 |
| `query_money_supply_data_year("2020", "2026")` | 5 行，最后 2024；2025 空 |
| `query_deposit_rate_data()` | 43 行，最后 2015-10-24 |
| `query_required_reserve_ratio_data()` | 47 行，最后公告 2018-06-24、生效 2018-07-05 |
| `query_daily_history_k_AStock("2026-11-20")` | 5224 行；不含 ETF/指数 |
| `query_daily_history_k_ETF("2026-11-20")` | 1721 行；不含股票/指数 |
| `query_daily_adjust_factor("2026-01-05")` | 3 行当日除权除息因子 |
| `query_history_k_data_plus("sh.110081", ..., 2026-11, d)` | 0 行（可转债无 K 线） |

## 未验证

- ETF 周/月线最早日期：官方 2005-02-23；本次只验证 `sh.512480` 2025-10 起有周/月线。
- 指数整体最早日期：官方 2006-01-01；本次只验证 `sh.000300` 2005-04 起。
- 股票分钟最早日期：官方 2020-01-03；实测 2020-01-02 有数据，未逐日扫描边界。
- 分红、复权因子的最早历史年份：官方称 1990 年起，未抽查。
- 宏观月度/年度货币的 1978/1952 起早期数据：官方声明，未抽查。
- 各接口的并发/QPS 上限：官方未给出固定值，只说明异常访问会触发 IP 黑名单（`10001011`）。
- 除权除息重复行的产生原因：只记录现象，未定位服务端原因。

## 复核命令

```bash
# 在仓库根执行
.venv/bin/python - <<'PY'
import baostock as bs
lg = bs.login()
rs = bs.query_history_k_data_plus(
    "sh.600519", "date,code,close,pctChg,volume,amount",
    start_date="2026-11-20", end_date="2026-11-20",
    frequency="d", adjustflag="3",
)
print(rs.error_code, rs.error_msg, rs.fields)
while rs.next():
    print(rs.get_row_data())
bs.logout()
PY
```

官方文档：

- https://www.baostock.com/mainContent?file=home.md
- https://www.baostock.com/mainContent?file=pythonAPI.md
- https://www.baostock.com/mainContent?file=DailyUpdates.md
- https://www.baostock.com/mainContent?file=indexData.md
- https://www.baostock.com/mainContent?file=valuationDaily.md