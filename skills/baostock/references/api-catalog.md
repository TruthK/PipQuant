# BaoStock 0.9.40 API 完整目录

本目录以**已安装包**为准：仓库根 `.venv/bin/python` 中 `baostock.__version__ == "00.9.40"`，共 **26 个 `query_*` 函数**。官方当前文档也列出 26 个：23 个传统 API + 3 个 V0.9.3 每日批量 API（`query_daily_history_k_AStock`、`query_daily_history_k_ETF`、`query_daily_adjust_factor`）。

> 事实来源：已安装包签名与 docstring、2026-11-23 的真实小查询、官方文档
> https://www.baostock.com/mainContent?file=pythonAPI.md 。
> 标“未验证”的细节以官方返回为准。

## 通用约定

| 项目 | 说明 |
| --- | --- |
| 登录 | `bs.login()` 默认匿名账号；返回 `ResultData`，先查 `error_code == "0"` |
| 返回对象 | 所有 `query_*` 返回 `ResultData`（旧文档/示例常称 ResultSet；官方文档写“DataFrame”是旧说法）；用 `fields/next()/get_row_data()` |
| 分页 | `next()` 自动翻页；单页 2000 行。`get_data()` 只适合单页，多页在 pandas 2.x 会因 `.append` 移除而报错 |
| 空结果 | `error_code == "0"` 且 0 行：非交易日、区间无记录、未披露、无成分/分红等均属正常 |
| 参数错误 | 非法字段/频率/日期返回非 0（常见 `10004006` 参数错误、`10004009` 起止倒置、`10004012` 指标无效） |
| 代码格式 | `sh.600519` / `sz.000001`；仅沪、深；不认 `bj.`、`hk.`、`us.`、B 股 |
| 日期格式 | `YYYY-MM-DD`；货币月度 `YYYY-MM`，年度 `YYYY` |
| 时点 | 全部为历史数据，无实时行情 |

## 1. 行情与复权（6 个）

| 类别 | 函数与关键参数 | 主要返回字段 | 频率/范围 | 注意 |
| --- | --- | --- | --- | --- |
| 历史 K 线 | `query_history_k_data_plus(code, fields, start_date=None, end_date=None, frequency="d", adjustflag="3")` | 日线 17 列；周/月 11 列；分钟 9 列；指数为子集 | `d/w/m/5/15/30/60`；股票日线 1990-12-19 起；股票分钟约 2020-01-03 起；ETF 分钟 2026-01-05 起；指数无分钟 | 字段必须匹配频率，否则 `10004012`；start 默认 2015-01-01，end 默认当天 |
| 某日全 A 股日线 | `query_daily_history_k_AStock(date="")` | `date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST` | 单日；A 股；最多 20000 行；实测 2001 年也可查 | 仅不复权（返回 `adjustflag=3`）；非交易日 0 行；不含指数/ETF |
| 某日全 ETF 日线 | `query_daily_history_k_ETF(date="")` | 实际 18 列，同日线；估值列为空；`isST` 实测为 1 | 单日；ETF；最多 20000 行 | 仅不复权；非交易日 0 行；不含股票/指数；官方字段表少列估值与 isST |
| 某日复权因子 | `query_daily_adjust_factor(date=None)` | `code,dividOperateDate,foreAdjustFactor,backAdjustFactor,adjustFactor` | 单日；只返回当日除权除息的证券 | 非交易日/无事件返回 0 行；不是逐日因子；连续区间用 `query_adjust_factor` |
| 分红送转 | `query_dividend_data(code, year=None, yearType="report")` | `code,dividPreNoticeDate,dividAgmPumDate,dividPlanAnnounceDate,dividPlanDate,dividRegistDate,dividOperateDate,dividPayDate,dividStockMarketDate,dividCashPsBeforeTax,dividCashPsAfterTax,dividStocksPs,dividCashStock,dividReserveToStockPs` | 按年查询；预案公告年或除权年 | `yearType` 只认小写 `report`/`operate`；实测存在完全重复行，需去重 |
| 复权因子区间 | `query_adjust_factor(code, start_date=None, end_date=None)` | 同上 5 列 | 事件式；默认 start 2015-01-01 | 只在除权除息日有记录；查更早历史必须显式传 start；无分红送配返回 0 行 |

### K 线字段矩阵

| frequency / 标的 | 可用字段 |
| --- | --- |
| `d` 股票 | `date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST` |
| `w` / `m` 股票 | `date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg`；无 `preclose/tradestatus/估值/isST` |
| `5/15/30/60` 股票、ETF | `date,time,code,open,high,low,close,volume,amount,adjustflag`；无估值/换手/状态 |
| `d` 指数 | `date,code,open,high,low,close,preclose,volume,amount,pctChg`；`volume/amount` 为成分股汇总；估值不可用 |
| `w` / `m` 指数 | `date,code,open,high,low,close,volume,amount,pctChg`；无 `preclose` |
| 指数分钟 | 不支持；返回 0 行、`error_code="0"` |
| `d` ETF | 同日线 18 列；`peTTM/pbMRQ/psTTM/pcfNcfTTM` 为空字符串；`isST` 实测为 1 |

**字段实测说明**

- 日线 `open/high/low/close/preclose` 为元；指数为点。
- `volume` 为股；`amount` 为元；`turn`、`pctChg` 为百分数（`0.5666` = 0.5666%）。
- 分钟 `time` 格式为 `YYYYMMDDHHMMSSsss`（如 `20260105093500000`），是 bar 结束时间；5 分钟首根为 09:35。
- 5 分钟成交量/额按日求和与日线一致（实测 600519 2026-01-05：7,094,942 股、10,018,086,372 元）。
- 指数请求 `turn/tradestatus/isST` 实测有值、估值返回 `0.000000`，与官方“指数不支持这些字段”不一致；不要依赖指数这些字段。
- ETF 请求估值返回空字符串；`isST` 对 ETF 无实际意义。

## 2. 季频财务（6 个）

| 函数 | 关键参数 | 主要返回字段 | 范围 | 注意 |
| --- | --- | --- | --- | --- |
| `query_profit_data` | `code, year=None, quarter=None` | `code,pubDate,statDate,roeAvg,npMargin,gpMargin,netProfit,epsTTM,MBRevenue,totalShare,liqaShare` | 2007 至今 | 比率字段实测为小数比例；`MBRevenue` 可能为空 |
| `query_operation_data` | 同上 | `code,pubDate,statDate,NRTurnRatio,NRTurnDays,INVTurnRatio,INVTurnDays,CATurnRatio,AssetTurnRatio` | 2007 至今 | 周转率/周转天数；空串可能 |
| `query_growth_data` | 同上 | `code,pubDate,statDate,YOYEquity,YOYAsset,YOYNI,YOYEPSBasic,YOYPNI` | 2007 至今 | 同比与上年同季比；实测小数比例 |
| `query_balance_data` | 同上 | `code,pubDate,statDate,currentRatio,quickRatio,cashRatio,YOYLiability,liabilityToAsset,assetToEquity` | 2007 至今 | 比率；`liabilityToAsset=0.164` 即 16.4% |
| `query_cash_flow_data` | 同上 | `code,pubDate,statDate,CAToAsset,NCAToAsset,tangibleAssetToAsset,ebitToInterest,CFOToOR,CFOToNP,CFOToGr` | 2007 至今 | `ebitToInterest` 等可能为空 |
| `query_dupont_data` | 同上 | `code,pubDate,statDate,dupontROE,dupontAssetStoEquity,dupontAssetTurn,dupontPnitoni,dupontNitogr,dupontTaxBurden,dupontIntburden,dupontEbittogr` | 2007 至今 | 全部为比率；`dupontROE=0.3446` 即 34.46% |

共同规则：

- `quarter=1/2/3/4` 分别对应一季报、半年报、三季报、年报；`quarter=4` 是年报。
- 同一 `code + year + quarter` 只保留一条，修正后返回最新披露口径。
- **`statDate` 是报告期末，`pubDate` 是披露日**。判断“某日是否已知”用 `pubDate <= as_of`。
- 未披露/无数据返回 0 行，`error_code="0"`；默认 `year/quarter` 是当前年/季，常为空。
- 比率字段官方标 `%`，但实测 `600000` 2017Q2 `roeAvg=0.074617`（7.46%）、`npMargin=0.342179`（34.22%）；报告时乘 100。
- 这些接口提供**派生指标**，不是完整三大报表；没有完整资产、负债、成本、现金流科目。

## 3. 公司报告（2 个）

| 函数 | 关键参数 | 主要返回字段 | 范围 | 注意 |
| --- | --- | --- | --- | --- |
| `query_performance_express_report` | `code, start_date=None, end_date=None` | `code,performanceExpPubDate,performanceExpStatDate,performanceExpUpdateDate,performanceExpressTotalAsset,performanceExpressNetAsset,performanceExpressEPSChgPct,performanceExpressROEWa,performanceExpressEPSDiluted,performanceExpressGRYOY,performanceExpressOPYOY` | 2006 至今 | 自愿披露；按公告日/更新日筛选；`ROEWa` 为百分点，`EPSChgPct/GRYOY/OPYOY` 实测为小数比例 |
| `query_forecast_report` | `code, start_date=None, end_date=None` | `code,profitForcastExpPubDate,profitForcastExpStatDate,profitForcastType,profitForcastAbstract,profitForcastChgPctUp,profitForcastChgPctDwn` | 2003 至今 | 自愿披露；类型为公告原文；`ChgPctUp/Dwn` 为百分点（14.67 = 14.67%） |

- 两者空结果都表示“区间内无披露”，不是“公司没有业绩”。
- 快报同一报告期可能有多条更正记录，取 `performanceExpUpdateDate` 最新者。
- 预告类型不要按固定枚举强校验，常见“预增/略增/续盈/扭亏/首亏/续亏/预减/略减/不确定”等。

## 4. 证券资料与元信息（3 个）

| 函数 | 关键参数 | 主要返回字段 | 范围 | 注意 |
| --- | --- | --- | --- | --- |
| `query_stock_basic` | `code="", code_name=""` | `code,code_name,ipoDate,outDate,type,status` | 全部证券 | `type`：1 股票、2 指数、3 其它、4 可转债、5 ETF；`status`：1 上市、0 退市；名称模糊查询可返回多条 |
| `query_trade_dates` | `start_date=None, end_date=None` | `calendar_date,is_trading_day` | 1990-12-19 起 | 周末/节假日也返回行，`is_trading_day=0`；未来日期也可查 |
| `query_all_stock` | `day=None` | `code,tradeStatus,code_name` | 与日 K 同步 | 仅交易日有数据；实测含 A 股、指数、ETF；不含可转债、北交所、B 股 |

实测 `query_stock_basic()`：9041 条（股票 5566、指数 596、可转债 1151、ETF 1728；无 type=3）。可转债仅基本资料，**没有 K 线**（实测 `sh.110081` 日线/分钟均为 0 行）。`query_all_stock("2026-11-20")`：7452 条；非交易日 0 行。

## 5. 板块数据（4 个）

| 函数 | 关键参数 | 主要返回字段 | 范围/更新 | 注意 |
| --- | --- | --- | --- | --- |
| `query_stock_industry` | `code="", date=""` | `updateDate,code,code_name,industry,industryClassification` | 每周一更新；可按历史日期取快照 | 实测分类为“证监会行业分类”；`industry` 可为空；不要混用申万/证监会口径 |
| `query_sz50_stocks` | `date=""` | `updateDate,code,code_name` | 每周一更新；50 只 | 返回 `date` 当日或之前最近快照；过早日期 0 行 |
| `query_hs300_stocks` | `date=""` | 同上 | 每周一更新；300 只 | 历史快照可用；实测 2006-01-04 有数据，2005-01-04 为空 |
| `query_zz500_stocks` | `date=""` | 同上 | 每周一更新；500 只 | 历史快照可用；实测 2006-01-04 为空，使用前检查行数 |

`updateDate` 是快照日，不保证等于请求日；例如请求 2026-11-23 仍返回 2026-11-16 的周一快照。不要把它当“当日实时成分”。

## 6. 宏观经济（5 个）

| 函数 | 关键参数 | 主要返回字段 | 实测范围 | 注意 |
| --- | --- | --- | --- | --- |
| `query_deposit_rate_data` | `start_date="", end_date=""` | `pubDate,demandDepositRate,fixedDepositRate3Month,fixedDepositRate6Month,fixedDepositRate1Year,fixedDepositRate2Year,fixedDepositRate3Year,fixedDepositRate5Year,installmentFixedDepositRate1Year,installmentFixedDepositRate3Year,installmentFixedDepositRate5Year` | 1990-04-15 至 2015-10-24 | 单位为 %；已停止更新，不能当当前利率 |
| `query_loan_rate_data` | 同上 | `pubDate,loanRate6Month,loanRate6MonthTo1Year,loanRate1YearTo3Year,loanRate3YearTo5Year,loanRateAbove5Year,mortgateRateBelow5Year,mortgateRateAbove5Year` | 1990-04-15 至 2015-10-24 | 单位为 %；已停止更新 |
| `query_required_reserve_ratio_data` | `start_date="", end_date="", yearType="0"` | `pubDate,effectiveDate,bigInstitutionsRatioPre,bigInstitutionsRatioAfter,mediumInstitutionsRatioPre,mediumInstitutionsRatioAfter` | 1999-11-18 公告，最后生效 2018-07-05 | `yearType=0` 公告日、`1` 生效日；单位为 % |
| `query_money_supply_data_month` | `start_date="", end_date=""`，格式 `YYYY-MM` | `statYear,statMonth,m0Month,m0YOY,m0ChainRelative,m1Month,m1YOY,m1ChainRelative,m2Month,m2YOY,m2ChainRelative` | 实测到 2026-10 | 货币量单位亿元，同比/环比为 %；官方称 1978 起（早期未验证） |
| `query_money_supply_data_year` | 格式 `YYYY` | `statYear,m0Year,m0YearYOY,m1Year,m1YearYOY,m2Year,m2YearYOY` | 实测到 2024；2025 返回空 | 单位亿元（官方明确）；同比 %；官方称 1952 起（早期未验证） |

## 空结果与错误码

| 现象 | 含义 |
| --- | --- |
| `error_code="0"`，0 行 | 正常无数据：非交易日、未披露、无分红、无成分、指数分钟、已退市、日期超出覆盖 |
| `10004009` | 起始日期大于终止日期 |
| `10004012` | 字段名或 frequency 不受支持（如周线传 `preclose`、传 `peTTM`） |
| `10004006` | 参数不合法（如 `yearType="REPORT"` 大写） |
| `10001001` | 未登录 |
| `10001005` | 登录数达到上限 |
| `10001011` | IP/账号黑名单；降低频率并等待解封 |
| `10004013` | 超出日期支持范围 |

## 未验证或需以官方返回为准

- ETF 周/月线的最早日期：官方称日/周/月 2005-02-23 起；实测 `sh.512480` 日线 2019-06-12 起、周线 2025-12 起有数据，未逐只验证。
- 指数官方称 2006-01-01 起，但 `sh.000300` 实测 2005-04-01 有数据；其他指数起点未逐只验证。
- 股票分钟官方称 2020-01-03 起，实测 2020-01-02 有 48 根 5 分钟线；边界以实际返回为准。
- 可转债、B 股、北交所是否在个别接口出现：实测 `query_stock_basic` 只含沪深 A 股/指数/ETF/可转债；可转债无 K 线。
- 宏观月度/年度货币的极早年份、存款利率 1990 年前数据：官方有声明，本次未抽查。
- 旧版更新日志提到过 Shibor 查询，但 0.9.40 的公开函数列表中没有该接口，不要调用。
- 官方未公布固定 QPS 限额；只有黑名单/登录数错误码。

## 官方文档

- Python API：https://www.baostock.com/mainContent?file=pythonAPI.md
- 平台介绍与数据范围：https://www.baostock.com/mainContent?file=home.md
- 每日更新 API：https://www.baostock.com/mainContent?file=DailyUpdates.md
- 指数数据：https://www.baostock.com/mainContent?file=indexData.md
- 估值指标：https://www.baostock.com/mainContent?file=valuationDaily.md
- 错误码：https://www.baostock.com/mainContent?file=baostock_error_codes.md
- GitHub 旧版（仅 23 个 API）：https://github.com/zxygithub/baostock/blob/master/docs/pythonAPI.md