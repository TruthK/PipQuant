# AKShare/AKTools 查询配方

> 用法：先 `search_interfaces(keyword=...)`，再 `describe_interface(name=...)`，
> 最后 `get_data(name=..., params=..., max_rows=..., offset=...)`。
> 下文的工具调用是参数示意；真实调用使用 MCP 工具。接口名、参数、列名和单位以
> `describe_interface` 当前返回为准。示例日期用 2024 年初的已收盘区间，便于复现。
> 读取方式：按任务只读对应小节；不要一次读完整文件。

通用规则：

- `max_rows` 默认 100，最大 1000；`offset` 从 0 开始，负数从末尾倒数。
- 负数 offset 只有在数据**按日期升序**时才是“最近 N 行”；先看 `rows` 的首尾。
- `truncated=true` 表示还有更多行，不代表数据错误。
- 遇到 `东方财富·行情（频繁访问易限流）`，连续取多只证券时换新浪/腾讯/同花顺替代源。
- 回答时写清“接口 / 来源 / 时间范围 / 单位 / 复权方式 / 最新可用日”。

---

## 1. 查询某只 A 股的历史价格/点位

- 搜索：`A股 日线`
- 首选：`stock_zh_a_hist_em`
- 备选：`stock_zh_a_hist_sina`（`sh600519`）、`stock_zh_a_hist_tx`（`sz000001`）
- 参数：`symbol` 不带市场前缀；`period` 取 `daily/weekly/monthly`；`adjust` 取 `""/qfq/hfq`。

```text
search_interfaces(keyword="A股 日线")
describe_interface(name="stock_zh_a_hist_em")
get_data(name="stock_zh_a_hist_em",
         params={"symbol": "600519", "period": "daily",
                 "start_date": "20240101", "end_date": "20240131",
                 "adjust": "qfq"},
         max_rows=100, offset=0)
```

核对：东财成交量单位“手”、成交额“元”；新浪/腾讯成交量多为“股”、`turnover` 为小数。需要“最近 N 行”时先确认升序，再用 `offset=-N`。

## 2. 查询某只 A 股的分钟/盘前行情

- 搜索：`A股 分钟`
- 首选：`stock_zh_a_hist_min_em`
- 备选：`stock_zh_a_hist_min_sina`、`stock_zh_a_hist_pre_min_em`

```text
search_interfaces(keyword="A股 分钟")
describe_interface(name="stock_zh_a_hist_min_em")
get_data(name="stock_zh_a_hist_min_em",
         params={"symbol": "600519",
                 "start_date": "2024-01-02 09:30:00",
                 "end_date": "2024-01-02 15:00:00",
                 "period": "5", "adjust": ""},
         max_rows=100, offset=0)
```

核对：`period` 可选 1/5/15/30/60；东财 1 分钟数据只返回近 5 个交易日且不复权；新浪分钟只返回最近交易日，且没有日期参数。盘前数据用 `stock_zh_a_hist_pre_min_em`，参数是 `start_time/end_time`。

## 3. 查询某只 A 股的实时快照/盘口

- 搜索：`A股 实时 行情`
- 全市场快照：`stock_zh_a_spot_em`（无参数）
- 单只盘口：`stock_bid_ask_em`（`symbol="600519"`）
- 单只信息：`stock_individual_info_em`

```text
search_interfaces(keyword="A股 实时 行情")
describe_interface(name="stock_bid_ask_em")
get_data(name="stock_bid_ask_em", params={"symbol": "600519"},
         max_rows=100, offset=0)
```

核对：`stock_zh_a_spot_em` 返回全市场，`get_data` 不能按股票代码过滤，只会返回前 N 行；查单只股票优先用 `stock_bid_ask_em`，或在 Python 中取全表后筛选。所谓“实时”是请求时快照；东财行情接口可能限流，新浪重复调用也可能封 IP。

## 4. 查询财务指标与三大报表

- 搜索：`财务 指标`、`资产负债表`、`利润表`、`现金流量表`
- 指标：`stock_financial_analysis_indicator_em`
- 三大报表：`stock_balance_sheet_by_report_em`、`stock_profit_sheet_by_report_em`、`stock_cash_flow_sheet_by_report_em`

```text
search_interfaces(keyword="财务 指标")
describe_interface(name="stock_financial_analysis_indicator_em")
get_data(name="stock_financial_analysis_indicator_em",
         params={"symbol": "600519.SH", "indicator": "按报告期"},
         max_rows=4, offset=0)

describe_interface(name="stock_balance_sheet_by_report_em")
get_data(name="stock_balance_sheet_by_report_em",
         params={"symbol": "SH600519"}, max_rows=1, offset=0)
```

核对：财务接口的 `symbol` 常带市场后缀（`600519.SH`、`SH600519`），和行情接口不同；报表是宽表（约 200–320 列），一次取 1 行也可能很长，先 `describe_interface` 看列。报告期不等于公告日，历史研究优先用 `NOTICE_DATE/UPDATE_DATE` 过滤。

## 5. 查询估值（PE/PB/市值）与同行比较

- 搜索：`估值 PE PB`
- 单指标历史：`stock_zh_valuation_baidu`
- 个股估值全表：`stock_value_em`
- 同行比较：`stock_zh_valuation_comparison_em`
- 市场估值：`stock_market_pe_lg`、`stock_a_ttm_lyr`、`stock_a_all_pb`

```text
search_interfaces(keyword="估值 PE PB")
describe_interface(name="stock_zh_valuation_baidu")
get_data(name="stock_zh_valuation_baidu",
         params={"symbol": "600519", "indicator": "市盈率(TTM)",
                 "period": "近一年"},
         max_rows=10, offset=-10)

get_data(name="stock_zh_valuation_comparison_em",
         params={"symbol": "SZ000895"}, max_rows=10, offset=0)
```

核对：PE 有 TTM/静态/动态三种口径；负利润时 PE 可能为负或无意义；`stock_value_em` 的市值单位“元”、PE/PB 为倍数。跨源比较前先统一口径。

## 6. 查询分红、送配与股本

- 搜索：`分红 送配`
- 全市场/按报告期：`stock_fhps_em`
- 单股详情：`stock_history_dividend_detail`、`stock_fhps_detail_em`

```text
search_interfaces(keyword="分红 送配")
describe_interface(name="stock_fhps_detail_em")
get_data(name="stock_fhps_detail_em",
         params={"symbol": "600519"}, max_rows=20, offset=0)

get_data(name="stock_history_dividend_detail",
         params={"symbol": "600519", "indicator": "分红", "date": ""},
         max_rows=20, offset=0)
```

核对：送股/转增按“股”，派息按“元”，常见口径是“每 10 股”；派息可能税前；分红有预案、股权登记、除权除息多个日期，研究时点用公告日/除权日。

## 7. 查询融资融券

- 搜索：`融资融券`
- 汇总：`stock_margin_sse`、`stock_margin_szse`
- 明细：`stock_margin_detail_sse`、`stock_margin_detail_szse`
- 账户/保证金：`stock_margin_account_info`、`stock_margin_ratio_pa`

```text
search_interfaces(keyword="融资融券")
describe_interface(name="stock_margin_sse")
get_data(name="stock_margin_sse",
         params={"start_date": "20240102", "end_date": "20240131"},
         max_rows=10, offset=0)

get_data(name="stock_margin_detail_szse",
         params={"date": "20240131"}, max_rows=10, offset=0)
```

核对：交易所数据通常 T+1 稳定；汇总金额单位“元”，两融账户统计常用“亿”；沪深标的范围不同；两融余额不是“净流入”。

## 8. 查询北向/南向资金与持股

- 搜索：`北向 持股`
- 历史资金：`stock_hsgt_hist_em`（`symbol="北向资金"`）
- 个股持股：`stock_hsgt_individual_em`（`symbol="002008"`）
- 每日个股统计：`stock_hsgt_stock_statistics_em`（目前主要可用南向）
- 当日汇总：`stock_hsgt_fund_flow_summary_em`（无参数）

```text
search_interfaces(keyword="北向 持股")
describe_interface(name="stock_hsgt_hist_em")
get_data(name="stock_hsgt_hist_em",
         params={"symbol": "北向资金"}, max_rows=5, offset=-5)
```

核对（关键）：`stock_hsgt_hist_em` 的北向每日净买额**最后一个非空日是 2024-08-16**，之后的行是空值；`stock_hsgt_individual_em` 也止于 2024-08-16；北向每日持股自 2024-08-19 起停止披露。`stock_hsgt_fund_flow_summary_em` 的北向行在断供后可能显示 0.0，**0 不代表当天没有资金流**。南向持股仍可用，但只能取近期。

## 9. 查询资金流、涨停板与市场情绪

- 搜索：`资金流向`
- 个股排名：`stock_fund_flow_individual_rank_em`（`indicator="5日"`）
- 个股历史：`stock_fund_flow_individual_hist_em`（`symbol="600094"`, `market="sh"`）
- 行业/概念：`stock_fund_flow_industry_ths`、`stock_fund_flow_concept_ths`
- 大盘：`stock_fund_flow_market_em`
- 涨停池：`stock_zt_pool_em`（`date="20241008"`）

```text
search_interfaces(keyword="资金流向")
describe_interface(name="stock_fund_flow_individual_hist_em")
get_data(name="stock_fund_flow_individual_hist_em",
         params={"symbol": "600094", "market": "sh"},
         max_rows=5, offset=-5)

describe_interface(name="stock_zt_pool_em")
get_data(name="stock_zt_pool_em", params={"date": "20241008"},
         max_rows=10, offset=0)
```

核对：主力/超大单/大单/中单/小单是数据商按成交金额划分，EM 与 THS 定义不同，不能混算；金额常见“元”，行业汇总常见“亿元”；涨停池是收盘后统计，只能取近期。

## 10. 查询龙虎榜、大宗交易与限售解禁

- 搜索：`龙虎榜`、`大宗交易`、`限售解禁`
- 龙虎榜：`stock_lhb_detail_em`（`start_date/end_date`）
- 大宗交易：`stock_dzjy_mrmx`（`symbol="A股"`）
- 解禁：`stock_restricted_release_detail_em`、`stock_restricted_release_summary_em`

```text
search_interfaces(keyword="龙虎榜")
describe_interface(name="stock_lhb_detail_em")
get_data(name="stock_lhb_detail_em",
         params={"start_date": "20240102", "end_date": "20240105"},
         max_rows=5, offset=0)

describe_interface(name="stock_dzjy_mrmx")
get_data(name="stock_dzjy_mrmx",
         params={"symbol": "A股", "start_date": "20240102",
                 "end_date": "20240105"},
         max_rows=5, offset=0)

get_data(name="stock_restricted_release_detail_em",
         params={"start_date": "20240101", "end_date": "20240131"},
         max_rows=5, offset=0)
```

核对：龙虎榜是收盘后数据；大宗交易成交价可折价/溢价，另有“折溢率”；解禁数量/市值/占比是不同字段；金额单位先看列名。

## 11. 查询新股/IPO

- 搜索：`新股 IPO`
- 首日表现：`stock_xgsr_ths`（无参数）
- 单股上市信息：`stock_ipo_summary_cninfo`（`symbol="600030"`）
- 申报企业：`stock_ipo_declare_em`（无参数）
- 当前新股行情：`stock_zh_a_new_em`（无参数）

```text
search_interfaces(keyword="新股 IPO")
describe_interface(name="stock_xgsr_ths")
get_data(name="stock_xgsr_ths", params={}, max_rows=10, offset=0)

describe_interface(name="stock_ipo_summary_cninfo")
get_data(name="stock_ipo_summary_cninfo", params={"symbol": "600030"},
         max_rows=1, offset=0)
```

核对：发行价、上市首日、破发是不同字段；首日涨跌幅受板块规则影响；`stock_ipo_declare_em` 返回的是申报审核状态，不是已上市公司；历史 IPO 与当前打新不是同一张表。

## 12. 查询行业板块与概念板块

- 搜索：`行业板块`、`概念板块`
- 行业列表：`stock_board_industry_name_em`（无参数）
- 行业成分：`stock_board_industry_cons_em`（`symbol="小金属"`）
- 行业历史：`stock_board_industry_hist_em`（`period="日k"`）
- 概念列表/成分/历史：`stock_board_concept_name_em`、`stock_board_concept_cons_em`、`stock_board_concept_hist_em`
- 限流替代：`stock_board_industry_index_ths`（`symbol="元件"`）

```text
search_interfaces(keyword="行业板块")
describe_interface(name="stock_board_industry_name_em")
get_data(name="stock_board_industry_name_em", params={},
         max_rows=10, offset=0)

describe_interface(name="stock_board_industry_hist_em")
get_data(name="stock_board_industry_hist_em",
         params={"symbol": "小金属", "start_date": "20240101",
                 "end_date": "20240131", "period": "日k", "adjust": ""},
         max_rows=5, offset=-5)
```

核对：板块名称/代码会调整，先取 name 列表；EM 与 THS 板块分类不是一一对应；EM 行情接口限流时用 THS 指数；板块成交量/成交额单位可能和个股不同。

## 13. 查询股东、高管、研报与盈利预测

- 搜索：`股东户数`、`十大股东`、`研报 盈利预测`
- 股东户数：`stock_zh_a_gdhs`（`symbol="最新"` 或季度末 `YYYYMMDD`）
- 十大股东：`stock_gdfx_top_10_em`（`symbol="sh600519"`, `date="20240930"`）
- 高管变动：`stock_hold_management_detail_em`（无参数）
- 研报：`stock_research_report_em`（`symbol="600519"`）
- 盈利预测：`stock_profit_forecast_em`（`symbol=""` 或行业名）

```text
search_interfaces(keyword="股东户数")
describe_interface(name="stock_zh_a_gdhs")
get_data(name="stock_zh_a_gdhs", params={"symbol": "最新"},
         max_rows=5, offset=0)

get_data(name="stock_gdfx_top_10_em",
         params={"symbol": "sh600519", "date": "20240930"},
         max_rows=10, offset=0)

describe_interface(name="stock_research_report_em")
get_data(name="stock_research_report_em", params={"symbol": "600519"},
         max_rows=5, offset=0)
```

核对：股东户数是季度末/公告日口径，不是每日；十大股东是报告期末快照；`stock_hold_management_detail_em` 数据量大，可能超时，必要时降低 `max_rows` 或改用其他源；研报评级/目标价是机构观点，盈利预测是一致预期，不是事实。

## 14. 查询 ETF 净值、持仓与 PCF

- 搜索：`ETF 净值`、`ETF 持仓`
- 历史行情：`fund_etf_hist_em`（`symbol="510300"`）
- 申赎篮子：`fund_etf_holdings_tx`（`symbol="510300"`）
- 最新 PCF：`fund_etf_pcf`（`symbol="510300"`）
- 实时快照：`fund_etf_spot_em`（无参数）
- 份额：`fund_etf_scale_sse`、`fund_etf_scale_szse`

```text
search_interfaces(keyword="ETF 净值")
describe_interface(name="fund_etf_hist_em")
get_data(name="fund_etf_hist_em",
         params={"symbol": "510300", "period": "daily",
                 "start_date": "20240101", "end_date": "20240131",
                 "adjust": ""},
         max_rows=5, offset=-5)

describe_interface(name="fund_etf_holdings_tx")
get_data(name="fund_etf_holdings_tx", params={"symbol": "510300"},
         max_rows=10, offset=0)
```

核对：`fund_etf_holdings_tx` 是交易所申赎篮子按腾讯最新价和汇率估算的市值占比，**不是基金全部持仓**；`fund_etf_pcf` 是最新一份清单，休市日沿用最近清单；两者本机实测都可能因 `query.sse.com.cn` 读超时失败，重试或改用 `fund_etf_spot_em` / `fund_portfolio_hold_em`。`fund_etf_spot_em` 的成交量/份额单位先看列名。

## 15. 查询基金净值、持仓与排名

- 搜索：`基金 净值`、`基金 持仓`
- 净值/累计收益：`fund_open_fund_info_em`（`symbol="710001"`, `indicator="单位净值走势"`, `period="成立来"`）
- 股票持仓：`fund_portfolio_hold_em`（`symbol="000001"`, `date="2024"`）
- 行业配置：`fund_portfolio_industry_allocation_em`
- 排行：`fund_open_fund_rank_em`（`symbol="股票型"`）

```text
search_interfaces(keyword="基金 持仓")
describe_interface(name="fund_portfolio_hold_em")
get_data(name="fund_portfolio_hold_em",
         params={"symbol": "000001", "date": "2024"},
         max_rows=10, offset=0)

describe_interface(name="fund_open_fund_info_em")
get_data(name="fund_open_fund_info_em",
         params={"symbol": "710001", "indicator": "单位净值走势",
                 "period": "成立来"},
         max_rows=5, offset=-5)
```

核对：基金净值 T 日晚间更新，QDII/FOF 更慢；持仓是季度末快照；`fund_open_nav_em` 全市场净值的列名含日期，不能硬编码列名；货币基金看“每万份收益/7 日年化”，不要和单位净值混用。

## 16. 查询期货主力/连续合约、持仓排名与仓单

- 搜索：`期货 主力`、`期货 持仓`、`仓单`
- 主力合约：`futures_main_contract_sina`（`symbol="cffex"`）
- 主力连续历史：`futures_main_sina`（`symbol="V0"`）
- 连续/合约日线：`futures_zh_daily_sina`（`symbol="RB0"`）
- 会员持仓：`futures_hold_pos_sina`（`symbol="多单持仓"`, `contract="M2701"`, `date`）
- 仓单：`futures_warehouse_receipt_czce`（`date`）

```text
search_interfaces(keyword="期货 主力")
describe_interface(name="futures_main_contract_sina")
get_data(name="futures_main_contract_sina", params={"symbol": "cffex"},
         max_rows=10, offset=0)

describe_interface(name="futures_zh_daily_sina")
get_data(name="futures_zh_daily_sina", params={"symbol": "RB0"},
         max_rows=5, offset=-5)

get_data(name="futures_hold_pos_sina",
         params={"symbol": "多单持仓", "contract": "M2701",
                 "date": "20261104"},
         max_rows=5, offset=0)
```

核对：连续合约不是可交易合约，换月规则由数据源定义；`RB0` 是“品种代码+0”的连续合约，主力连续 `V0` 要从 `futures_display_main_sina` 取；期货成交量常为“手”；大商所接口有 HTTP 412 反爬，持仓排名优先用新浪 `futures_hold_pos_sina`；仓单是日报。

## 17. 查询期权行情、希腊字母与风险指标

- 搜索：`期权 行情`、`期权 风险指标`
- 当日合约：`option_current_day_sse`（无参数）、`option_current_day_szse`（无参数）
- 金融期权行情：`option_finance_board`（`symbol`, `end_month`）
- 风险指标：`option_risk_indicator_sse`（`date`）
- 希腊字母：`option_sse_greeks_sina`（`symbol`）
- 商品期权：`option_hist_shfe`（`symbol="铝期权"`, `date`）

```text
search_interfaces(keyword="期权 风险指标")
describe_interface(name="option_risk_indicator_sse")
get_data(name="option_risk_indicator_sse", params={"date": "20240626"},
         max_rows=5, offset=0)

describe_interface(name="option_current_day_sse")
get_data(name="option_current_day_sse", params={}, max_rows=10, offset=0)
```

核对：期权合约代码包含标的、到期月、看涨/看跌、行权价，不能只写行权价；`option_finance_board` 的 `end_month` 是到期月 `YYMM`，先查当日合约确认可交易月份；希腊字母/IV 的计算模型各源可能不同；DCE 商品期权受反爬影响。

## 18. 查询国债收益率、可转债与回购

- 搜索：`国债 收益率`、`可转债`、`回购`
- 中美国债：`bond_zh_us_yield_em`（`start_date`）
- 中国收益率曲线：`bond_china_yield`（`start_date`, `end_date`；区间<1年）
- LPR：`interest_rate_lpr_em`（无参数）
- 可转债：`bond_cb_jsl`（无参数，cookie 可选）
- 回购：`bond_repo_hist_em`（`symbol="204001"`）

```text
search_interfaces(keyword="国债 收益率")
describe_interface(name="bond_zh_us_yield_em")
get_data(name="bond_zh_us_yield_em", params={"start_date": "20240101"},
         max_rows=5, offset=-5)

describe_interface(name="bond_cb_jsl")
get_data(name="bond_cb_jsl", params={}, max_rows=5, offset=0)

get_data(name="bond_repo_hist_em", params={"symbol": "204001"},
         max_rows=5, offset=-5)
```

核对：收益率单位“%”；国债收益率曲线与单只债券 YTM 不是一回事；`bond_china_yield` 区间需小于一年；可转债有强赎/回售/转股价条款，转股溢价率要用同一正股价；回购利率与资金面相关；JSL 可能需要 cookie。

## 19. 查询宏观 CPI/PMI/GDP/LPR

- 搜索：`宏观 CPI PMI`
- 中国 CPI/PPI/PMI/GDP：`macro_china_cpi`、`macro_china_ppi`、`macro_china_pmi`、`macro_china_gdp`
- 货币/社融/存准：`macro_china_money_supply_em`、`macro_china_social_financing`、`macro_china_reserve_requirement_ratio`
- LPR：`interest_rate_lpr_em`
- 美国 CPI：`macro_usa_cpi_yoy`
- 日历：`macro_calendar_baidu`（`date`）

```text
search_interfaces(keyword="宏观 CPI PMI")
describe_interface(name="macro_china_cpi")
get_data(name="macro_china_cpi", params={}, max_rows=5, offset=0)

describe_interface(name="macro_usa_cpi_yoy")
get_data(name="macro_usa_cpi_yoy", params={}, max_rows=5, offset=-5)
```

核对（关键）：`macro_china_cpi`、`macro_china_gdp`、`macro_china_money_supply_em`、`macro_china_reserve_requirement_ratio` 为**降序（最新在前）**，取最近用 `offset=0`；`macro_usa_cpi_yoy`、`macro_china_social_financing` 为**升序（最新在后）**，取最近用负数 offset。先看首尾再翻页。宏观值是统计期，不是发布日；最新一期可能 `现值=null`。

## 20. 查询港股/美股

- 搜索：`港股 日线`、`美股 日线`
- 港股：`stock_hk_hist_em`（`symbol="00700"`）、`stock_hk_hist_sina`
- 美股：`stock_us_spot_em`（先取“代码”）、`stock_us_hist_em`（`symbol="105.MSFT"`）、`stock_us_hist_sina`（`symbol="AAPL"`）
- 港股/美股财务：`stock_financial_hk_report_em`、`stock_financial_us_report_em`

```text
search_interfaces(keyword="港股 日线")
describe_interface(name="stock_hk_hist_em")
get_data(name="stock_hk_hist_em",
         params={"symbol": "00700", "period": "daily",
                 "start_date": "20240101", "end_date": "20240131",
                 "adjust": ""},
         max_rows=5, offset=-5)

search_interfaces(keyword="美股 日线")
describe_interface(name="stock_us_hist_em")
get_data(name="stock_us_hist_em",
         params={"symbol": "105.MSFT", "period": "daily",
                 "start_date": "20240101", "end_date": "20240131",
                 "adjust": ""},
         max_rows=5, offset=-5)
```

核对：港股 5 位代码、港元计价；美股 `stock_us_hist_em` 的代码必须用 `stock_us_spot_em` 返回的 `105.MSFT` 这类带市场号的代码，不能直接写 `MSFT`；`stock_us_hist_sina` 才用 `AAPL`；美股现货明确延迟约 15 分钟；交易时区/夏令时不同。

---

## 附加：指数、外汇、商品、另类（快速配方）

| 需求 | 搜索词 | 调用示意 |
| --- | --- | --- |
| A股指数历史 | `指数 历史` | `index_zh_hist_em(symbol="000300", period="daily", start_date="20240101", end_date="20240131")`；限流改用 `index_zh_daily_sina(symbol="sh000300")` |
| 全球指数 | `全球 指数` | `index_global_spot_em()` 取名称，再 `index_global_hist_em(symbol="美元指数")` |
| 外汇历史 | `外汇 历史` | `fx_realtime_em()` 取代码，再 `fx_hist_em(symbol="USDCNH")` |
| 人民币中间价 | `人民币 中间价` | `fx_central_parity_safe()`（无参数） |
| 黄金基准价 | `黄金 基准价` | `spot_golden_benchmark_sge()`（无参数） |
| 国内油价 | `油价` | `energy_oil_hist()`（无参数），`energy_oil_detail(date=...)` |
| 期货库存 | `期货 库存` | `futures_inventory_em(symbol="A")` |
| 人气榜 | `人气榜` | `stock_hot_rank_em()`（无参数） |
| 个股新闻 | `个股 新闻` | `stock_news_em(symbol="600519")` |
| 公告检索 | `公告` | `stock_zh_a_disclosure_report_cninfo(symbol="600519", start_date="20240101", end_date="20240630")` |
| 千股千评 | `千股千评` | `stock_comment_em()`（无参数） |

这些接口的参数/列名同样要先 `describe_interface`；尤其是指数代码前缀、外汇代码、商品品种名，不要凭记忆写。

## Python 兜底（仅在 MCP 不可用时）

以下调用已在本机用 AKShare 1.20.65 实际跑通；其他接口如需 Python 兜底，先用
`uvx --from akshare python` 或项目 `.venv/bin/python` 按 `describe_interface` 的参数试一次，不要把未验证代码写进结论。

```python
import akshare as ak

# A股日线（新浪；成交量单位：股）
df = ak.stock_zh_a_hist_sina(
    symbol="sh600000",
    period="daily",
    start_date="20240101",
    end_date="20240131",
)

# A股日线（腾讯；成交量单位：股）
df = ak.stock_zh_a_hist_tx(
    symbol="sz000001",
    start_date="20240101",
    end_date="20240131",
)

# 指数日线（新浪；全历史）
df = ak.index_zh_daily_sina(symbol="sh000300")

# ETF 日线（新浪；全历史）
df = ak.fund_etf_hist_sina(symbol="sh510300")

# 北向历史（注意最后非空日为 2024-08-16）
df = ak.stock_hsgt_hist_em(symbol="北向资金")

# 中国 CPI（降序，最新在前）
df = ak.macro_china_cpi()

# 交易日历
df = ak.calendar_trade_date_hist_sina()
```

安装/运行：`uvx --from akshare python` 可直接使用临时环境；若项目虚拟环境已安装 AKShare，用 `.venv/bin/python`。首次 `uvx` 需要下载依赖，网络慢时不要误判为接口失败。