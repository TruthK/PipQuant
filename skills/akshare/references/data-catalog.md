# AKShare 数据目录（代表性）

> 基线：AKShare 1.20.65（992 个公开名称，971 个可调用）、AKTools 0.1.13。
> 本目录用于判断“有没有这类数据、大致用哪个接口”，**不是全量 API 清单**。
> 接口会随上游网站改版而改名、参数变化或断供；调用前必须用
> `search_interfaces` + `describe_interface` 确认当前名称、参数、列名、单位和限制。
> 表中参数写的是常见取值，不是完整可选值；以 `describe_interface` 返回为准。
> 读取方式：先用 `grep -n '^## '` 找类别，再只读对应小节；不要一次读完整文件。

来源缩写：

- **EM行情**：东方财富·行情（频繁访问易限流），实时/K线/板块/资金流等 push2 接口。
- **EM**：东方财富数据中心、财务、宏观、龙虎榜等，通常不受行情限流影响。
- **Sina**：新浪财经；**TX**：腾讯；**THS**：同花顺；**CNINFO**：巨潮资讯；**CFETS**：中国货币网。
- **Exchange**：上交所/深交所/中金所/上期所/郑商所/大商所/广期所等官网。
- **Baidu**：百度股市通；**XQ**：雪球；**Legulegu**：乐咕乐股；**JSL**：集思录；**Jin10**：金十数据。

---

## 1. A 股实时行情

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_zh_a_spot_em` | 无 | EM行情 | 全 A 股快照；23 列，含市盈率-动态、市净率、总/流通市值；成交量单位“手” |
| `stock_zh_a_spot_sina` | 无 | Sina | 全 A 股快照；成交量单位“股”；重复运行可能被新浪临时封 IP |
| `stock_zh_a_spot_tx` | 无 | TX | 全 A 股快照；字段为英文缩写，需先看列名 |
| `stock_sh_a_spot_em` / `stock_sz_a_spot_em` | 无 | EM行情 | 沪 A / 深 A 实时行情（分市场） |
| `stock_bid_ask_em` | `symbol="000001"` | EM行情 | 单只股票盘口报价，返回 `item/value` 长表 |
| `stock_individual_info_em` | `symbol="603777"` | EM行情 | 单只股票基本信息，`item/value` 长表 |
| `stock_kc_a_spot_em` | 无 | EM行情 | 科创板实时行情 |
| `stock_cy_a_spot_em` | 无 | EM行情 | 创业板实时行情 |
| `stock_bj_a_spot_em` | 无 | EM行情 | 北交所实时行情 |
| `stock_zh_b_spot_em` | 无 | EM行情 | B 股实时行情 |
| `stock_zh_a_st_em` | 无 | EM行情 | 风险警示板（ST） |
| `stock_zh_a_stop_em` | 无 | EM行情 | 两网及退市板 |
| `stock_zh_a_new_em` | 无 | EM行情 | 新股板块 |
| `stock_zh_ah_spot_em` | 无 | EM行情 | A+H 比价、溢价 |
| `stock_zh_ab_comparison_em` | 无 | EM行情 | A/B 股比价 |
| `stock_zh_ah_spot_tx` | 无 | TX | A+H 比价（腾讯） |
| `stock_zh_a_tick_tx` | `symbol="sz000001"` | TX | 最近一个交易日的全部分笔成交 |

**更新/注意**：所谓“实时”是请求时的快照，不保证逐笔；EM行情接口短时间批量调用会触发 IP 限流；Sina/TX 也可能限流。盘口字段的买卖方向、量纲要先看 `outputs`。

## 2. A 股历史与分钟行情

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_zh_a_hist_em` | `symbol="600519"`, `period="daily"`, `start_date="20240101"`, `end_date="20240131"`, `adjust="qfq"` | EM行情 | 日/周/月 K；`adjust` 取 `""/qfq/hfq`；成交量“手”、成交额“元” |
| `stock_zh_a_hist_sina` | `symbol="sh600519"`, `period="daily"`, `start_date`, `end_date`, `adjust` | Sina | 日/周/月；周/月由日线合成；成交量“股”、成交额“元”、`turnover` 为小数 |
| `stock_zh_a_hist_tx` | `symbol="sz000001"`, `start_date`, `end_date`, `adjust` | TX | 日 K；日期可写 `YYYYMMDD` 或 `YYYY-MM-DD`；成交量“股”、`turnover` 为小数 |
| `stock_zh_a_hist_min_em` | `symbol`, `start_date/end_date="2024-01-02 09:30:00"`, `period="5"`, `adjust` | EM行情 | 1/5/15/30/60 分钟；1 分钟仅近 5 个交易日且不复权 |
| `stock_zh_a_hist_min_sina` | `symbol="sh600519"`, `period="5"`, `adjust` | Sina | 只返回最近交易日的分钟数据；无日期参数；指数也可用 `sh000300` 等代码 |
| `stock_zh_a_hist_pre_min_em` | `symbol`, `start_time="09:00:00"`, `end_time="15:50:00"` | EM行情 | 含盘前分时 |
| `stock_zh_a_cdr_hist_sina` | `symbol`, `period`, `start_date`, `end_date`, `adjust` | Sina | CDR 历史行情 |

**更新/注意**：复权价与前复权/后复权因子各源算法可能不同；周/月线由日线合成，不是交易所原始周期；EM 后复权在极少数股票上可能出现负价（官方 FAQ 已登记）；跨源比较前先统一复权与成交量单位。

## 3. 财务报表与基本面

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_financial_abstract` | `symbol="600004"` | Sina | 关键指标，报告期为列；适合快速看历史趋势 |
| `stock_financial_analysis_indicator_em` | `symbol="600519.SH"`, `indicator="按报告期"` | EM | 主要财务指标；实测 141 列，含 EPS/BPS/ROE/营收/利润/周转/偿债等 |
| `stock_financial_analysis_indicator` | `symbol="600004"`, `start_year="1900"` | Sina | 财务分析指标历史 |
| `stock_financial_report_sina` | `symbol="sh600600"`, `indicator="资产负债表"` | Sina | 三大报表：资产负债表/利润表/现金流量表 |
| `stock_financial_key_indicator_ths` | `symbol="000063"`, `indicator="按报告期"` | THS | 长表：`metric_name/value/single/yoy`，适合筛选指标 |
| `stock_balance_sheet_by_report_em` | `symbol="SH600519"` | EM | 资产负债表按报告期；约 319 列 |
| `stock_profit_sheet_by_report_em` | `symbol="SH600519"` | EM | 利润表按报告期；约 203 列 |
| `stock_cash_flow_sheet_by_report_em` | `symbol="SH600519"` | EM | 现金流量表按报告期；约 252 列 |
| `stock_yjkb_em` | `date="20260930"` | EM | 业绩快报（按报告期） |
| `stock_yjbb_em` | `date="20260930"` | EM | 业绩报表（按报告期） |
| `stock_zcfz_em` / `stock_lrb_em` / `stock_xjll_em` | `date="20240331"` | EM | 业绩快报三大报表，按报告期取全市场 |
| `stock_zh_dupont_comparison_em` | `symbol="SZ000895"` | EM | 同行杜邦分析比较 |
| `stock_zh_growth_comparison_em` | `symbol="SZ000895"` | EM | 同行成长性比较 |
| `stock_zh_scale_comparison_em` | `symbol="SZ000895"` | EM | 同行公司规模比较 |
| `stock_financial_hk_report_em` | `symbol="00700"`, `indicator`, `period="年度"` | EM | 港股三大报表 |
| `stock_financial_hk_analysis_indicator_em` | `symbol="00853"`, `indicator="年度"` | EM | 港股财务指标 |
| `stock_financial_us_report_em` | `symbol="TSLA"`, `indicator="资产负债表"`, `period="年报"` | EM | 美股三大报表；`period` 可取年报/单季报/累计季报 |
| `stock_financial_us_analysis_indicator_em` | `symbol="TSLA"`, `indicator="年报"` | EM | 美股主要财务指标 |
| `stock_zh_kcb_report_em` | `start_page=1`, `end_page=100` | EM | 科创板公告/报告 |
| `stock_sy_profile_em` | 无 | EM | A 股商誉市场概况 |

**更新/注意**：财务表按“报告期”组织，不等于“当时已公布”。研究历史时优先用 `NOTICE_DATE`、`UPDATE_DATE` 等公告/更新字段做时点过滤；同一报告期可能被后续修订。宽表列名和单位在列名中，先读 `outputs`；不要假设“元/万元/亿元”一致。

## 4. 估值

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_zh_valuation_baidu` | `symbol="002044"`, `indicator="市盈率(TTM)"`, `period="近一年"` | Baidu | 单指标历史序列；`indicator` 可选总市值/PE TTM/PE 静/PB/PCF |
| `stock_zh_valuation_comparison_em` | `symbol="SZ000895"` | EM | 同行估值比较：PEG、PE、PS 等 |
| `stock_value_em` | `symbol="300766"` | EM | 个股每日估值历史：收盘价、总/流通市值、PE(TTM)/PE(静)、PB、PEG、PCF、PS |
| `stock_zh_a_spot_em` | 无 | EM行情 | 全市场快照中的动态 PE、PB、总/流通市值 |
| `stock_a_ttm_lyr` | 无 | Legulegu | 全 A 股 TTM/LYR 市盈率中位数与等权平均、历史分位 |
| `stock_a_all_pb` | 无 | Legulegu | 全 A 股市净率中位数/等权平均、历史分位 |
| `stock_market_pe_lg` | `symbol="上证"` | Legulegu | 主板市盈率；可选上证/深证/创业板/科创版 |
| `stock_market_pb_lg` | `symbol="上证"` | Legulegu | 主板市净率 |
| `stock_a_gxl_lg` | `symbol="上证A股"` | Legulegu | A 股股息率 |
| `stock_a_high_low_statistics` | `symbol="all"` | Legulegu | 创新高/新低股票数量 |
| `stock_a_below_net_asset_statistics` | `symbol="全部A股"` | Legulegu | 破净股统计 |
| `stock_a_congestion_lg` | 无 | Legulegu | 大盘拥挤度 |
| `stock_buffett_index_lg` | 无 | Legulegu | 巴菲特指标（市值/GDP） |
| `stock_hk_valuation_baidu` | `symbol="06969"`, `indicator`, `period` | Baidu | 港股估值历史 |
| `stock_us_valuation_baidu` | `symbol="NVDA"`, `indicator`, `period` | Baidu | 美股估值历史 |
| `stock_hk_valuation_comparison_em` | `symbol` | EM | 港股同行估值比较 |

**更新/注意**：PE 有 TTM/静态/动态三种口径，负利润时 PE 可能为负或无意义；PB、PS 的分母口径各源可能不同；历史分位依赖样本区间。回答时必须写明“哪个 PE、哪个来源、哪个区间”。

## 5. 分红、送配与股本

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_history_dividend` | 无 | Sina | 全市场历史分红汇总 |
| `stock_history_dividend_detail` | `symbol="000002"`, `indicator="分红"`, `date=""` | Sina | 单股分红/配股详情；送股/转增按股，派息按元（税前） |
| `stock_fhps_em` | `date="20231231"` | EM | 按报告期的全市场分红送配 |
| `stock_fhps_detail_em` | `symbol="300073"` | EM | 单股分红送配详情 |
| `stock_calendar_dividend_baidu` | `date` | Baidu | 分红日历 |
| `stock_zh_a_gbjg_em` | `symbol="603392.SH"` | EM | 股本结构历史（总股本、流通受限、已流通等） |

**更新/注意**：分红方案有“预案/实施/除权除息”多个节点；每股派息与每 10 股派息要区分；税前/税后、送转比例、股息率口径不同源可能不同。用公告日期/除权日做时点筛选。

## 6. 融资融券

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_margin_sse` | `start_date`, `end_date` | Exchange | 上交所融资融券汇总；金额单位“元” |
| `stock_margin_szse` | `date="20240411"` | Exchange | 深交所融资融券汇总 |
| `stock_margin_detail_sse` | `date="20230922"` | Exchange | 上交所单日个股明细 |
| `stock_margin_detail_szse` | `date="20230925"` | Exchange | 深交所单日个股明细 |
| `stock_margin_ratio_pa` | `symbol="深市"`, `date` | PingAn | 标的证券名单及保证金比例；市场可取深市/沪市/北交所 |
| `stock_margin_account_info` | 无 | EM | 两融账户统计；金额单位“亿” |
| `stock_margin_sse_js` | 无 | Jin10 | 上交所两融历史汇总（替代源） |
| `stock_margin_underlying_info_szse` | `date="20261113"` | Exchange | 深市两融标的名单 |

**更新/注意**：交易所通常收盘后发布，T 日数据 T+1 才稳定；沪深口径、金额单位（元/亿元）、标的范围不同；两融余额不等于“资金流入”。

## 7. 北向/南向（沪深港通）

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_hsgt_hist_em` | `symbol="北向资金"` | EM | 沪深港通历史；`symbol` 可取北向/沪股通/深股通/南向/港股通沪/港股通深；金额“亿元” |
| `stock_hsgt_fund_flow_summary_em` | 无 | EM | 最近交易日沪深港通资金流向汇总（按类型/板块/方向）；北向断供后可能显示 0.0，不能当真实流量 |
| `stock_hsgt_individual_em` | `symbol="002008"` | EM | 单只 A 股的北向持股历史；**数据止于 2024-08-16** |
| `stock_hsgt_stock_statistics_em` | `symbol="南向持股"`, `start_date`, `end_date` | EM | 每日个股持股统计；北向自 2024-08-19 起停止披露，目前主要可用南向 |
| `stock_hsgt_institution_statistics_em` | `market="北向持股"`, `start_date`, `end_date` | EM | 每日机构持股统计；只能取近期数据 |
| `stock_hsgt_fund_min_em` | `symbol="北向资金"` | EM行情 | 分时资金；**数据源自 2024-05-13 起不再提供** |
| `stock_hsgt_sh_hk_spot_em` | 无 | EM行情 | 沪港通下的港股行情 |
| `stock_hk_ggt_components_em` | 无 | EM | 港股通成分股 |

**更新/注意（关键）**：北向资金每日成交净买额在 `stock_hsgt_hist_em` 中**最后一个非空日为 2024-08-16**，之后到 2026-11-20 的 530 行为空；北向每日持股自 2024-08-19 起停止披露。做“当前北向资金”结论前，必须先看最新可用日期；不能把空值当 0。南向持股仍可用，但只能取近期。

## 8. 资金流、涨停板与市场情绪

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_fund_flow_individual_rank_em` | `indicator="5日"` | EM行情 | 个股资金流排名；`今日/3日/5日/10日` |
| `stock_fund_flow_individual_hist_em` | `symbol="600094"`, `market="sh"` | EM行情 | 单股近约 100 个交易日资金流；`market` 取 sh/sz/bj |
| `stock_fund_flow_individual_ths` | `symbol="即时"` | THS | 同花顺个股资金流；可取即时/3日/5日/10日/20日 |
| `stock_fund_flow_industry_ths` | `symbol="即时"` | THS | 行业资金流 |
| `stock_fund_flow_concept_ths` | `symbol="即时"` | THS | 概念资金流 |
| `stock_fund_flow_concept_hist_em` | `symbol="数据要素"` | EM行情 | 单一概念的历史资金流 |
| `stock_fund_flow_sector_rank_em` | `indicator="今日"`, `sector_type="行业资金流"` | EM行情 | 板块资金流排名；行业/概念/地域 |
| `stock_fund_flow_sector_hist_em` | `symbol="汽车服务"` | EM行情 | 单一板块历史资金流 |
| `stock_fund_flow_sector_summary_em` | `symbol="电源设备"`, `indicator="今日"` | EM行情 | 某行业下的个股资金流 |
| `stock_fund_flow_main_em` | `symbol="全部股票"` | EM行情 | 主力净流入排名 |
| `stock_fund_flow_market_em` | 无 | EM行情 | 大盘资金流历史 |
| `stock_fund_flow_big_deal_ths` | 无 | THS | 大单追踪 |
| `stock_zt_pool_em` | `date="20241008"` | EM行情 | 涨停股池；只能取近期 |
| `stock_zt_pool_previous_em` | `date` | EM行情 | 昨日涨停股池 |
| `stock_zt_pool_strong_em` | `date` | EM行情 | 强势股池 |
| `stock_zt_pool_sub_new_em` | `date` | EM行情 | 次新股池 |
| `stock_zt_pool_zbgc_em` | `date` | EM行情 | 炸板股池 |
| `stock_zt_pool_dtgc_em` | `date` | EM行情 | 跌停股池 |

**更新/注意**：主力/超大单/大单/中单/小单是数据商按成交金额划分的，不同商定义不同；EM 与 THS 不能混算。金额常见“元”，行业汇总常见“亿元”。涨停池是收盘后统计，盘中“涨停”应用行情快照另算。

## 9. 龙虎榜、大宗交易、限售解禁

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_lhb_detail_em` | `start_date`, `end_date` | EM | 龙虎榜详情；含净买额、买卖额、上榜原因、上榜后 1/2/5/10 日涨幅 |
| `stock_lhb_stock_statistic_em` | `symbol="近一月"` | EM | 个股上榜统计；近一月/三月/六月/一年 |
| `stock_lhb_jgmmtj_em` | `start_date`, `end_date` | EM | 机构买卖每日统计 |
| `stock_lhb_hyyyb_em` | `start_date`, `end_date` | EM | 每日活跃营业部 |
| `stock_lhb_yybph_em` | `symbol="近一月"` | EM | 营业部排行；近一月/三月/六月/一年 |
| `stock_lhb_traderstatistic_em` | `symbol="近一月"` | EM | 游资/交易者统计 |
| `stock_lhb_stock_detail_em` | `symbol`, `date`, `flag="卖出"` | EM | 单股龙虎榜明细；flag 取买入/卖出 |
| `stock_lhb_detail_daily_sina` | `date` | Sina | 新浪龙虎榜日榜 |
| `stock_dzjy_mrmx` | `symbol="A股"`, `start_date`, `end_date` | EM | 大宗交易每日明细；含成交价、折溢率、买卖营业部 |
| `stock_dzjy_mrtj` | `start_date`, `end_date` | EM | 大宗交易每日统计 |
| `stock_dzjy_sctj` | 无 | EM | 大宗交易市场统计 |
| `stock_dzjy_hygtj` | `symbol="近三月"` | EM | 大宗交易活跃 A 股统计；近一月/三月/六月/一年 |
| `stock_dzjy_hyyybtj` | `symbol="近3日"` | EM | 大宗交易活跃营业部统计；当前交易日/近3/5/10/30日 |
| `stock_dzjy_yybph` | `symbol="近三月"` | EM | 大宗交易营业部排行 |
| `stock_restricted_release_detail_em` | `start_date`, `end_date` | EM | 限售股解禁详情 |
| `stock_restricted_release_queue_em` | `symbol="600000"` | EM | 单股解禁批次 |
| `stock_restricted_release_summary_em` | `symbol="全部股票"`, `start_date`, `end_date` | EM | 解禁市场统计 |
| `stock_restricted_release_stockholder_em` | `symbol`, `date` | EM | 解禁股东明细 |

**更新/注意**：龙虎榜是收盘后数据；大宗交易有折价/溢价，成交价与收盘价不同；解禁“数量/市值/占比”要区分实际解禁与计划；金额单位先看列名。

## 10. 新股与 IPO

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_ipo_summary_cninfo` | `symbol="600030"` | CNINFO | 单股上市相关：发行价、发行数量、摊薄 PE、募资净额、上市日期等 |
| `stock_ipo_declare_em` | 无 | EM | 首发申报企业信息、审核状态、保荐机构 |
| `stock_ipo_review_em` | 无/参数见 describe | EM | IPO 审核信息 |
| `stock_ipo_benefit_ths` | 无/参数见 describe | THS | IPO 受益股 |
| `stock_ipo_ths` | `symbol="全部A股"` | THS | 新股数据 |
| `stock_xgsr_ths` | 无 | THS | 新股上市首日表现（开盘/收盘/最高/最低/涨跌幅/是否破发）；实测返回历史全量 3885 行 |
| `stock_zh_a_new_em` | 无 | EM行情 | 当前新股板块行情 |
| `stock_zh_a_new` | 无 | Sina | 次新股行情（新浪） |
| `stock_ipo_info` | `symbol="600004"` | Sina | 单股新股发行详情 |
| `stock_ipo_hk_ths` | 无/参数见 describe | THS | 港股 IPO |
| `stock_xgsglb_em` | `symbol="全部股票"` | EM | 新股申购与中签查询 |

**更新/注意**：发行价、上市首日、破发是不同字段；IPO 审核状态会变；首日涨跌幅受上市板块规则影响；历史 IPO 与当前打新不是同一张表。

## 11. 行业板块与概念板块

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_board_industry_name_em` | 无 | EM行情 | 全部行业板块快照（板块名称/代码/涨跌幅/总市值/领涨股） |
| `stock_board_industry_cons_em` | `symbol="小金属"` 或板块代码 | EM行情 | 行业板块成分股 |
| `stock_board_industry_hist_em` | `symbol="小金属"`, `start_date`, `end_date`, `period="日k"`, `adjust` | EM行情 | 行业板块历史 K；`period` 日k/周k/月k |
| `stock_board_industry_hist_min_em` | `symbol`, `period` | EM行情 | 行业板块分钟行情 |
| `stock_board_industry_index_ths` | `symbol="元件"`, `start_date`, `end_date` | THS | 同花顺行业指数历史（EM 限流时的替代） |
| `stock_board_industry_name_ths` | 无 | THS | 同花顺行业板块列表 |
| `stock_board_industry_info_ths` | `symbol` | THS | 行业板块简介 |
| `stock_board_industry_summary_ths` | 无 | THS | 行业板块汇总 |
| `stock_board_concept_name_em` | 无 | EM行情 | 全部概念板块快照 |
| `stock_board_concept_cons_em` | `symbol="融资融券"` 或代码 | EM行情 | 概念板块成分股 |
| `stock_board_concept_hist_em` | `symbol="绿色电力"`, `period="daily"`, `start_date`, `end_date`, `adjust` | EM行情 | 概念板块历史 K |
| `stock_board_concept_hist_min_em` | `symbol`, `period` | EM行情 | 概念板块分钟行情 |
| `stock_board_concept_index_ths` | `symbol`, `start_date`, `end_date` | THS | 同花顺概念指数 |
| `stock_board_concept_name_ths` | 无 | THS | 同花顺概念列表 |
| `stock_board_concept_info_ths` | `symbol` | THS | 概念简介 |
| `stock_board_concept_summary_ths` | 无 | THS | 概念汇总 |
| `stock_board_change_em` | 无 | EM行情 | 最近交易日板块异动详情 |
| `stock_sector_spot` / `stock_sector_detail` | `indicator="新浪行业"` / `sector="gn_gfgn"` | Sina | 新浪行业板块行情/成分 |

**更新/注意**：板块名称会调整，先用“name”接口取当前名称/代码；EM 与 THS 的板块分类不是一一对应；板块历史 K 的成交量/成交额单位与个股可能不同；EM行情限流时优先用 THS 指数。

## 12. 股东、机构与分析师

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_zh_a_gdhs` | `symbol="最新"` 或 `"20230930"` | EM | 全市场股东户数；季度末写 `YYYYMMDD` |
| `stock_zh_a_gdhs_detail_em` | `symbol="000001"` | EM | 单股股东户数历史 |
| `stock_gdfx_top_10_em` | `symbol="sh600519"`, `date="20240930"` | EM | 十大股东 |
| `stock_gdfx_free_top_10_em` | `symbol="sh600519"`, `date` | EM | 十大流通股东 |
| `stock_gdfx_holding_detail_em` | `date`, `indicator="基金"`, `symbol="新进"` | EM | 股东持股明细；股东类型个人/基金/QFII/社保/券商/信托 |
| `stock_gdfx_free_holding_detail_em` | `date="20260930"` | EM | 流通股东持股明细 |
| `stock_hold_management_detail_em` | 无 | EM | 董监高及相关人员持股变动明细 |
| `stock_hold_management_person_em` | 人名/参数见 describe | EM | 按人员查持股变动 |
| `stock_hold_num_cninfo` | `date` | CNINFO | 股东人数 |
| `stock_shareholder_change_ths` | `symbol` | THS | 股东变动 |
| `stock_research_report_em` | `symbol="600519"` | EM | 个股研报、评级、机构、盈利预测、PDF 链接 |
| `stock_profit_forecast_em` | `symbol=""` 或行业名 | EM | 全市场/行业盈利预测与评级分布 |
| `stock_profit_forecast_ths` | `symbol="600519"`, `indicator="预测年报每股收益"` | THS | 同花顺盈利预测 |
| `stock_analyst_rank_em` | `year="2024"` | EM | 东方财富分析师指数排行 |
| `stock_analyst_detail_em` | `analyst_id`, `indicator="最新跟踪成分股"` | EM | 分析师跟踪股票/历史指数 |
| `stock_comment_em` | 无 | EM | 千股千评：主力成本、机构参与度、综合得分、关注指数、排名 |
| `stock_irm_cninfo` | `symbol="002594"` | CNINFO | 互动易提问，近期约 1 万条 |
| `stock_irm_ans_cninfo` | `symbol` | CNINFO | 互动易回答 |

**更新/注意**：股东户数按季度披露，report period 与公告日不同；十大股东/流通股东是报告期末快照；研报评级/目标价是机构观点，不是事实；盈利预测是一致预期，会修订；千股千评分数为数据商模型，不可当基本面。

## 13. 港股

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_hk_spot_em` | 无 | EM行情 | 港股快照；价格/成交额单位港元，成交量单位股 |
| `stock_hk_hist_em` | `symbol="00700"`, `period="daily"`, `start_date`, `end_date`, `adjust` | EM行情 | 港股日/周/月 K；代码 5 位 |
| `stock_hk_hist_sina` | `symbol="00700"`, `period`, `adjust` | Sina | 港股历史；含复权因子/现金分红字段 |
| `stock_hk_hist_min_em` | `symbol`, `period`, `start_date`, `end_date`, `adjust` | EM行情 | 港股分钟 |
| `stock_hk_spot_sina` | 无 | Sina | 港股快照 |
| `stock_hk_financial_indicator_em` | `symbol="03900"` | EM | 港股最新核心指标（EPS/BPS/股息率/市值等） |
| `stock_financial_hk_report_em` | `symbol`, `indicator`, `period="年度"` | EM | 港股三大报表 |
| `stock_financial_hk_analysis_indicator_em` | `symbol`, `indicator="年度"` | EM | 港股财务指标 |
| `stock_hk_valuation_baidu` | `symbol="06969"`, `indicator`, `period` | Baidu | 港股估值历史 |
| `stock_hk_dividend_payout_em` | `symbol="03900"` | EM | 港股分红派息 |
| `stock_hk_company_profile_em` | `symbol` | EM | 公司资料 |
| `stock_hk_security_profile_em` | `symbol` | EM | 证券资料 |
| `stock_hk_ggt_components_em` | 无 | EM | 港股通成分 |
| `stock_hk_hot_rank_em` / `stock_hk_hot_rank_detail_em` | 无 / `symbol` | EM | 港股热度榜/历史 |

**更新/注意**：港股代码 5 位，部分接口要带市场前缀；港元计价；交易时段、半日市、台风停市与 A 股不同；港股通成分会调整。

## 14. 美股

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `stock_us_spot_em` | 无 | EM行情 | 美股快照；**延迟约 15 分钟**；`代码` 列用于历史接口 |
| `stock_us_hist_em` | `symbol="105.MSFT"`, `period`, `start_date`, `end_date`, `adjust` | EM行情 | 美股日/周/月 K；代码来自 spot 的 `代码` 列（带市场号） |
| `stock_us_hist_sina` | `symbol="AAPL"`, `period`, `adjust` | Sina | 美股历史；代码为常见 ticker |
| `stock_us_hist_min_em` | `symbol`, `start_date`, `end_date` | EM行情 | 美股分钟；无 period 参数 |
| `stock_us_spot_sina` | 无 | Sina | 美股快照；延迟约 15 分钟 |
| `stock_us_name_sina` | 无 | Sina | 美股代码/名称表 |
| `stock_financial_us_report_em` | `symbol="TSLA"`, `indicator`, `period` | EM | 美股三大报表 |
| `stock_financial_us_analysis_indicator_em` | `symbol="TSLA"`, `indicator` | EM | 美股财务指标 |
| `stock_us_valuation_baidu` | `symbol="NVDA"`, `indicator`, `period` | Baidu | 美股估值历史 |

**更新/注意**：美东时间/夏令时；美元计价；盘前盘后是否包含要看接口；ticker 可能变更；EM 历史接口必须用 spot 返回的 `105.MSFT` 这类代码，不能直接传 `MSFT`。

## 15. 指数

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `index_zh_spot_em` | `symbol="沪深重要指数"` | EM行情 | A 股指数快照；可选沪深重要/上证系列/深证系列/指数成份/中证系列 |
| `index_zh_hist_em` | `symbol="000300"`, `period`, `start_date`, `end_date` | EM行情 | A 股指数日/周/月 K；成交量“手” |
| `index_zh_hist_min_em` | `symbol="399006"`, `period="1"`, `start_date`, `end_date` | EM行情 | A 股指数分钟 |
| `index_zh_daily_sina` | `symbol="sh000300"` | Sina | A 股指数全历史日线；无日期参数 |
| `index_zh_daily_tx` | `symbol="sz980017"`, `start_date`, `end_date` | TX | 指数/股票日线，日期可自定义 |
| `index_stock_info` | 无 | 中证/交易所 | 指数列表 |
| `index_stock_cons_csindex` | `symbol="000300"` | 中证指数 | 指数成分股 |
| `index_stock_cons_weight_csindex` | `symbol` | 中证指数 | 成分权重 |
| `index_hist_csindex` | `symbol`, `start_date`, `end_date` | 中证指数 | 中证指数历史 |
| `index_hist_cni` | `symbol`, `start_date`, `end_date` | 国证指数 | 国证指数历史 |
| `index_hist_sw` | `symbol`, `period` | 申万 | 申万指数历史 |
| `index_analysis_daily_sw` | `symbol`, `start_date`, `end_date` | 申万 | 申万指数分析 |
| `index_global_spot_em` | 无 | EM行情 | 全球指数快照 |
| `index_global_hist_em` | `symbol="美元指数"` | EM行情 | 全球指数历史；名称从 spot 取 |
| `index_us_daily_sina` | `symbol=".INX"` | Sina | 美股指数；可选 .IXIC/.DJI/.INX/.NDX |
| `index_hk_spot_em` | 无 | EM行情 | 港股指数快照 |
| `index_hk_daily_em` | `symbol="HSTECF2L"` | EM行情 | 港股指数历史；代码从 spot 取 |
| `index_hk_daily_sina` | `symbol` | Sina | 港股指数历史 |
| `index_option_300index_qvix` 等 | 无 | 交易所/期权 | QVIX 波动率指数；另有 50/500/1000/ETF/创业板/科创板及分钟版本 |

**更新/注意**：指数代码 6 位、新浪 `sh/sz` 前缀、腾讯 `sz` 前缀、全球指数用名称；指数成交量单位可能是“手”或“股”，金额可能缺失；全收益/价格指数要区分。

## 16. 基金、ETF 与 REITs

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `fund_etf_spot_em` | 无 | EM行情 | ETF 快照；36 列，含 IOPV、折价率、资金流、份额、市值 |
| `fund_etf_hist_em` | `symbol="159707"`, `period`, `start_date`, `end_date`, `adjust` | EM行情 | ETF 日/周/月 K |
| `fund_etf_hist_min_em` | `symbol`, `period="5"`, `start_date`, `end_date`, `adjust` | EM行情 | ETF 分钟 |
| `fund_etf_hist_sina` | `symbol="sh510300"` | Sina | ETF 全历史日线；成交量单位需按 `describe` 核对 |
| `fund_etf_category_sina` | `symbol="ETF基金"` | Sina | ETF/LOF/封闭式基金列表 |
| `fund_etf_category_ths` | `symbol="ETF"`, `date=""` | THS | 同花顺基金分类列表 |
| `fund_etf_spot_ths` | `date=""` | THS | ETF 净值/行情快照 |
| `fund_etf_holdings_tx` | `symbol="510300"` | TX | ETF 申赎篮子：证券代码、数量、币种、汇率、市值（人民币）、占比（%）；本机实测可能因上交所查询读超时失败 |
| `fund_etf_pcf` | `symbol="510300"` | Exchange | 最新 PCF：申赎单位、现金差额、证券明细、现金替代；休市日沿用最近清单；本机实测可能读超时 |
| `fund_etf_dividend_sina` | `symbol="sh510050"` | Sina | ETF 累计分红 |
| `fund_etf_scale_sse` | `date="20250115"` | Exchange | 上交所 ETF 份额 |
| `fund_etf_scale_szse` | 无 | Exchange | 深交所 ETF 份额 |
| `fund_open_fund_info_em` | `symbol="710001"`, `indicator="单位净值走势"`, `period="成立来"` | EM | 开放式基金净值/累计收益/排名/分红 |
| `fund_open_nav_em` | 无 | EM | 全开放式基金最新净值；列名含日期，逐日变化 |
| `fund_open_fund_rank_em` | `symbol="全部"` | EM | 开放基金排行；全部/股票型/混合型/债券型/指数型/QDII/FOF |
| `fund_portfolio_hold_em` | `symbol="000001"`, `date="2024"` | EM | 基金股票持仓：占净值比例、持股数、持仓市值、季度 |
| `fund_portfolio_industry_allocation_em` | `symbol`, `date` | EM | 基金行业配置 |
| `fund_portfolio_bond_hold_em` | `symbol`, `date` | EM | 基金债券持仓 |
| `fund_overview_em` | `symbol="015641"` | EM | 基金基本概况 |
| `fund_value_estimation_em` | `symbol="全部"` | EM | 净值估算 |
| `fund_money_yield_em` | 无 | EM | 货币基金列表 |
| `fund_money_yield_hist_em` | `symbol="000009"` | EM | 货币基金历史：每万份收益、7 日年化 |
| `fund_rating_all` / `_sh` / `_ja` / `_zs` | 无/参数见 describe | 评级机构 | 基金评级 |
| `fund_manager_em` | 无 | EM | 基金经理 |
| `fund_fee_em` | `symbol="015641"`, `indicator="认购费率"` | EM | 基金费率 |
| `fund_announcement_dividend_em` | `symbol` | EM | 基金分红公告 |
| `fund_reits_spot_em` | 无 | EM行情 | 沪深 REITs 快照 |
| `fund_reits_hist_em` | `symbol="508097"` | EM行情 | REITs 历史 |
| `fund_reits_hist_min_em` | `symbol="508097"` | EM行情 | REITs 分钟 |

**更新/注意**：基金净值通常 T 日晚间更新，QDII/FOF 更慢；持仓是季度末快照，不是实时；ETF 篮子/PCF 是申赎清单，不等于基金全部持仓；PCF 只保证最新一份；`fund_open_nav_em` 列名随日期变化，不能硬编码列名；货币基金用“每万份收益/7 日年化”，不要与单位净值混用。

## 17. 期货

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `futures_zh_realtime_sina` | `symbol="PTA"` | Sina | 某品种全部可交易合约快照；品种名从 `futures_symbol_mark` 取 |
| `futures_zh_daily_sina` | `symbol="RB0"` 或逗号分隔合约 | Sina | 国内期货日线；连续合约 = 品种代码 + `0`（如 RB0） |
| `futures_zh_min_sina` | `symbol="IF2008"`, `period="1"` | Sina | 国内期货分钟 |
| `futures_main_sina` | `symbol="V0"`, `start_date`, `end_date` | Sina | 主力连续日线；symbol 从 `futures_display_main_sina` 取 |
| `futures_display_main_sina` | 无 | Sina | 主力连续品种一览 |
| `futures_main_contract_sina` | `symbol="cffex"` | Sina | 各交易所当前主力合约代码；czce/dce/shfe/cffex/gfex |
| `futures_hist_em` | `symbol="热卷主连"`, `period`, `start_date`, `end_date` | EM行情 | 期货历史；只能取当期合约 |
| `futures_hist_table_em` | 无 | EM | 交易所品种对照表 |
| `futures_daily` | `start_date`, `end_date`, `market` | Exchange | 交易所日行情；另有 `_cffex/_czce/_dce/_shfe/_ine/_gfex`（这些单日接口用 `date`） |
| `futures_contract_info_cffex` 等 | `date` 等 | Exchange | 合约信息；DCE 受反爬影响 |
| `futures_settle` | `date`, `market="CFFEX"` | Exchange | 结算价、保证金率、手续费率；官方说明暂不支持 DCE |
| `futures_fee_9qihuo` | `symbol="所有"` | 99qh | 期货手续费 |
| `futures_spot_price` | `date`, `symbols="CU,NI"` | 生意社 | 现货价格与基差；只能取近期 |
| `futures_spot_price_previous` | `date` | 生意社 | 更早的现货/基差 |
| `futures_roll_yield_bar` | `type_method="var"`, `symbol`, `date` | 99qh | 展期收益率；DCE 部分受影响 |
| `futures_global_realtime_em` | 无 | EM | 国际期货快照 |
| `futures_global_hist_em` | `symbol="HG00Y"` | EM行情 | 国际期货历史；代码从 realtime 取 |
| `futures_foreign_realtime_sina` | `symbol`（list/str） | Sina | 外盘期货快照；代码用 `futures_hq_subscribe_exchange_symbol` |
| `futures_foreign_hist_sina` | `symbol="ZSD"` | Sina | 外盘期货日线 |
| `futures_foreign_detail_sina` | `symbol` | Sina | 外盘合约详情 |
| `futures_hold_pos_sina` | `symbol="多单持仓"`, `contract="M2701"`, `date` | Sina | 单合约成交/多单/空单会员排名；DCE 合约可用此替代 |
| `futures_rank_table_cffex` / `_czce` / `_shfe` | `date`；SHFE 另有 `symbols=""` | Exchange | 会员成交/持仓排名；每行是一个合约的一个名次 |
| `futures_rank_table_dce` | `date`, `symbols=""` | DCE | 大商所排名；受 412 影响 |
| `futures_position_rank_dce` / `_gfex` / `_other_dce` | `date`（`_other_dce` 无 `symbols`） | Exchange | 持仓排名；DCE 受反爬影响 |
| `futures_rank_sum` / `futures_rank_sum_daily` | `date` 等 | Exchange | 排名汇总；DCE 部分受影响 |
| `futures_warehouse_receipt_czce` | `date` | CZCE | 郑商所仓单日报；各品种栏目并集 |
| `futures_warehouse_receipt_shfe` / `_gfex` / `_dce` | `date` | Exchange | 仓单日报；DCE 受反爬影响 |
| `futures_inventory_em` | `symbol="A"` 或中文名 | EM | 期货库存历史 |
| `futures_inventory_99` | `symbol="豆一"` | 99qh | 大宗商品库存 |
| `futures_receipt` | 参数见 describe | SHFE | 仓单/库存汇总；含 DCE 部分 |
| `futures_comex_inventory` | `symbol="黄金"` | EM | COMEX 库存 |
| `futures_spot_stock` | `symbol="能源"` | EM | 现货与股票上下游对应 |
| `futures_cftc_commodity_commercial_holding_js` / `_noncommercial_` | 无/参数见 describe | Jin10 | CFTC 商业/非商业持仓 |
| `futures_hog_core` / `_cost` / `_supply` | `symbol` | 玄田数据 | 生猪核心/成本/供给 |
| `futures_hog_spot_price` | 无 | 行情宝 | 生猪市场价格指数 |

**更新/注意**：主力连续不是可交易合约，换月规则由数据源定义；不同源的主力/连续可能不同；期货成交量单位通常“手”，但金属/农产品报价单位不同；结算价、收盘价、动态结算价不要混用；大商所接口有 HTTP 412 反爬，优先用新浪单合约持仓；仓单/库存是日报，有发布时点。

## 18. 期权

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `option_finance_board` | `symbol="嘉实沪深300ETF期权"`, `end_month="2306"` | Exchange | 当前交易日金融期权行情；系列名与到期月 YYMM |
| `option_finance_min_sina` | `symbol="10002530"` | Sina | 单合约分钟行情 |
| `option_current_day_sse` | 无 | SSE | 上交所当日合约列表 |
| `option_current_day_szse` | 无 | SZSE | 深交所当日合约列表 |
| `option_hist_shfe` | `symbol="铝期权"`, `date` | SHFE | 商品期权日频行情 |
| `option_hist_czce` / `_dce` / `_gfex` | `symbol`, `date` | Exchange | 商品期权日频；DCE 受反爬影响 |
| `option_hist_yearly_czce` | `symbol`, `year` | CZCE | 郑商所年度期权数据 |
| `option_cffex_hs300_daily_sina` | `symbol="io2202P4350"` | Sina | 中金所沪深300期权单合约日线；另有 50/1000 对应接口 |
| `option_cffex_hs300_list_sina` / `_realtime_sina` | 无 / `symbol="io2204"` | Sina | 合约列表/实时行情 |
| `option_sse_list_sina` / `_codes_sina` / `_daily_sina` / `_min_sina` / `_realtime_sina` / `_expire_day_sina` | `symbol` 等 | Sina | 上交所期权列表、代码、日线、分钟、实时、到期日 |
| `option_sse_greeks_sina` | `symbol="10003045"` | Sina | 单合约希腊字母/基本信息 |
| `option_risk_indicator_sse` | `date="20240626"` | SSE | 全市场期权风险指标：Delta/Theta/Gamma/Vega/Rho/隐含波动率 |
| `option_value_analysis_em` | 无 | EM行情 | 期权价值分析：时间价值/内在价值/IV/理论价 |
| `option_vol_shfe` | `symbol="铝期权"`, `date` | SHFE | 商品期权成交量/持仓/IV |
| `option_margin` | `symbol="原油期权"` | Exchange | 商品期权保证金 |
| `option_margin_symbol` | 无 | Exchange | 商品期权品种/代码映射 |
| `option_fee_9qihuo` | `symbol` | 99qh | 期权手续费 |
| `option_lhb_em` | `date` 等 | EM | 期权龙虎榜 |
| `option_risk_analysis_em` | 参数见 describe | EM | 期权风险分析 |
| `option_premium_analysis_em` | 参数见 describe | EM | 期权折溢价分析 |
| `index_option_50etf_qvix` / `_300etf_` / `_500etf_` / `_100etf_` / `_300index_` / `_1000index_` / `_cyb_` / `_kcb_` | 无 | 期权 | QVIX 波动率指数；另有 `_min_` 分钟版 |

**更新/注意**：期权合约代码包含标的、到期月、看涨/看跌、行权价，不能只写行权价；到期月 `YYMM`；希腊字母与 IV 的计算模型/参数各源可能不同；深度实值/虚值的 IV 可能不可靠；DCE 商品期权受反爬影响。

## 19. 债券、可转债与回购

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `bond_zh_us_yield_em` | `start_date="19901219"` | EM | 中美国债收益率：中/美 2/5/10/30 年、10Y-2Y 利差、GDP；单位 % |
| `bond_china_yield` | `start_date`, `end_date` | CFETS | 中国债券收益率曲线；区间需小于一年；3M/6M/1Y/3Y/5Y/7Y/10Y/30Y |
| `bond_zh_close_yield_cm` | `symbol="国债"`, `period="1"`, `start_date`, `end_date` | CFETS | 收盘收益率曲线；区间不超 1 个月、仅近 3 个月；期限/即期/远期收益率 |
| `bond_zh_close_yield_map_cm` | 无/参数见 describe | CFETS | 收益率曲线名称映射 |
| `bond_gb_us_sina` | `symbol="美国10年期国债"` | Sina | 美国国债收益率行情；最近约 1000 个交易日 |
| `bond_gb_zh_sina` | `symbol="中国10年期国债"` | Sina | 中国国债收益率行情；最近约 1000 个交易日 |
| `bond_treasury_index_cbond` | `indicator="财富"`, `period="5Y"` | 中债 | 中债-国债指数；全价/净价/财富 |
| `bond_composite_index_cbond` | `indicator="财富"`, `period="总值"` | 中债 | 中债-综合指数及久期/凸性等 |
| `interest_rate_lpr_em` | 无 | EM | 1 年期/5 年期以上 LPR、短期/中长期贷款利率；单位 % |
| `interest_rate_shibor_js` | 无 | Jin10 | Shibor 各期限定价与涨跌 |
| `interest_rate_interbank_em` | `market`, `symbol`, `indicator` | EM | 拆借利率：Shibor/Chibor/Libor/Sibor 等 |
| `interest_rate_hibor_js` | 无 | Jin10 | HIBOR 各期限 |
| `interest_rate_repo_hist_cm` | `start_date`, `end_date` | CFETS | 回购定盘利率 FR/FDR；区间需在一个月内 |
| `interest_rate_repo_query_cm` | `symbol="回购定盘利率"` | CFETS | 回购利率查询 |
| `interest_rate_swap_cm` | 参数见 describe | CFETS | 利率互换曲线 |
| `bond_cb_jsl` | `cookie=None` | JSL | 可转债快照：现价、转股价值、溢价率、评级、回售/强赎触发价、YTM、双低 |
| `bond_cb_list_em` | 无 | EM | 可转债发行列表 |
| `bond_cb_realtime_sina` | 无 | Sina | 沪深可转债实时行情；大量抓取易封 IP |
| `bond_cb_daily_sina` | `symbol="sh010107"` | Sina | 单只可转债日 K |
| `bond_cb_value_analysis_em` | `symbol="113527"` | EM | 可转债溢价率分析 |
| `bond_cb_issue_cninfo` / `bond_cb_conversion_cninfo` | 参数见 describe | CNINFO | 可转债发行/转股 |
| `bond_cb_profile_sina` / `bond_cb_summary_sina` | `symbol` | Sina | 可转债资料/概要 |
| `bond_cb_redeem_jsl` / `bond_cb_adj_logs_jsl` / `bond_cb_index_jsl` | 参数见 describe | JSL | 强赎、转股价调整、等权指数 |
| `bond_repo_hist_em` | `symbol="204001"` | EM行情 | 质押式回购历史 |
| `bond_repo_sh_em` / `bond_repo_sz_em` | 无 | EM行情 | 上证/深证质押式回购快照 |
| `bond_spot_quote` | 无 | CFETS | 银行间现券做市报价 |
| `bond_spot_deal` | 无/参数见 describe | CFETS | 现券成交 |
| `bond_cash_summary_sse` / `bond_deal_summary_sse` | `date` | SSE | 上交所债券现券/回购成交汇总 |
| `bond_zh_hs_daily_sina` | `symbol="sh010107"` | Sina | 沪深债券日 K |

**更新/注意**：收益率单位是 %，价格分全价/净价；国债收益率曲线与个券 YTM 不是一回事；可转债 T+0、有强赎/回售条款，转股溢价率要用同一正股价；回购利率与资金面相关；JSL 可能需要 cookie；银行间与交易所口径不同。

## 20. 外汇

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `fx_realtime_em` | 无 | EM行情 | 所有汇率快照；`代码` 用于历史 |
| `fx_hist_em` | `symbol="USDCNH"` | EM行情 | 汇率历史；代码从 realtime 取 |
| `fx_spot_quote` | 无 | CFETS | 人民币外汇即期报价（买/卖） |
| `fx_pair_quote` | 无 | CFETS | 外币对即期报价 |
| `fx_central_parity_safe` | 无 | SAFE | 人民币汇率中间价；美元/欧元/日元/港元等 |
| `fx_boc_rate_sina` | `symbol="美元"`, `start_date`, `end_date` | Sina | 中国银行人民币牌价历史 |
| `fx_c_swap_cm` | 无 | CFETS | 外汇掉期 C-Swap 定盘曲线 |
| `fx_swap_quote` | 无 | CFETS | 人民币外汇远掉报价 |
| `fx_pair_map_investing` | `symbol="美元"` | Investing | 指定货币的所有可获取货币对 |
| `fx_sentiment_js` | 无/参数见 describe | Jin10 | 货币对投机情绪 |

**更新/注意**：在岸人民币 `CNY` 与离岸 `CNH` 不同；中间价、即期、远期、掉期点、牌价是不同概念；报价可能是“1 外币兑人民币”或“1 人民币兑外币”，看列名；交易时间与 A 股不同。

## 21. 宏观：中国、美国、全球

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `macro_china_cpi` | 无 | EM | 中国 CPI：当月/同比/环比/累计，分全国/城市/农村 |
| `macro_china_ppi` | 无 | EM | 中国 PPI |
| `macro_china_pmi` | 无 | EM | 官方制造业/非制造业 PMI 及同比 |
| `macro_china_pmi_manufacturing_cx` / `_services_cx` / `_composite_cx` | 无 | 财新 | 财新制造业/服务业/综合 PMI |
| `macro_china_gdp` | 无 | EM | GDP 绝对值/同比，分三次产业 |
| `macro_china_money_supply_em` | 无 | EM | M0/M1/M2 数量、同比、环比 |
| `macro_china_social_financing` | 无 | 人民银行/EM | 社会融资规模增量及分项 |
| `macro_china_reserve_requirement_ratio` | 无 | EM | 存款准备金率调整历史 |
| `macro_china_consumer_goods_retail` | 无 | EM | 社会消费品零售总额 |
| `macro_china_fixed_asset_investment` | 无 | EM | 城镇固定资产投资 |
| `macro_china_industrial_value_added` | 无 | EM | 工业增加值 |
| `macro_china_urban_unemployment` | 无 | NBS | 城镇调查失业率 |
| `macro_china_customs_trade` | 无 | 海关 | 进出口贸易 |
| `macro_china_fiscal_revenue` | 无 | 财政部 | 财政收入 |
| `macro_china_new_house_price` | 无 | NBS/EM | 新房价格 |
| `macro_china_real_estate` | 无 | EM | 房地产数据 |
| `macro_china_stock_market_cap` | 无 | EM | 股票市场市值 |
| `macro_china_commodity_price_index` | 无 | EM | 大宗商品价格指数 |
| `macro_china_hk_cpi` / `_cpi_yoy` / `_gdp` / `_gdp_yoy` / `_ppi_yoy` / `_unemployment_rate` / `_trade_balance_yoy` | 无 | EM | 香港宏观 |
| `macro_usa_cpi_yoy` | 无 | EM | 美国 CPI 年率；2008 至今；含发布日期/现值/前值 |
| `macro_usa_crude_production` | 无 | Jin10 | 美国原油产量；1983 至今 |
| `macro_usa_pending_home_sales_em` | 无 | EM | 美国未决房屋销售月率 |
| `macro_calendar_baidu` | `date="20251126"`, `cookie=None` | Baidu | 经济数据日历；公布/预期/前值/重要性 |
| `macro_calendar_ws` | `date="20240514"` | WallStreetCN | 宏观日历 |
| `macro_shipping_bdi` / `_bci` / `_bpi` / `_bcti` | 无 | EM | 波罗的海干散货/海岬型/巴拿马型/成品油指数 |
| `macro_uk_cpi_yoy` / `_core_cpi_yoy` / `_gdp_yoy` / `_unemployment_rate` / `_bank_rate` | 无 | EM | 英国宏观 |
| `macro_japan_cpi_yoy` / `_core_cpi_yoy` / `_unemployment_rate` / `_bank_rate` | 无 | EM | 日本宏观 |
| `macro_germany_cpi_yoy` / `_gdp` / `_ifo` / `_zew` | 无 | EM | 德国宏观 |
| `macro_australia_cpi_yoy` / `_bank_rate` / `_unemployment_rate` / `_trade` | 无 | EM | 澳大利亚宏观 |
| `macro_canada_cpi_yoy` / `_gdp_mom` / `_unemployment_rate` / `_bank_rate` / `_trade` | 无 | EM | 加拿大宏观 |
| `macro_swiss_cpi_yoy` / `_gdp_yoy` / `_bank_rate` / `_trade` | 无 | EM | 瑞士宏观 |

**更新/注意（关键）**：排序不一致。实测 `macro_china_cpi`、`macro_china_gdp`、`macro_china_money_supply_em`、`macro_china_reserve_requirement_ratio` 为**降序（最新在前）**；`macro_china_social_financing`、`macro_usa_cpi_yoy` 为**升序（最新在后）**。`offset=-N` 前先看首尾。宏观值是“统计期”，不是“发布日”；用 `发布日期` 或公告日做时点；数据可能修订，最新一期可能 `现值=null`（未公布）。

## 22. 商品与另类数据

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `spot_golden_benchmark_sge` | 无 | SGE | 上海金基准价：早盘/晚盘 |
| `fund_gold_etf_holding_js` | 无 | Jin10 | SPDR Gold Trust 持仓：总库存（吨）、增减、总价值（美元） |
| `energy_oil_hist` | 无 | EM | 国内汽柴油调价历史；价格单位“元/吨”，涨跌列实际为“汽油涨跌/柴油涨跌” |
| `energy_oil_detail` | `date` | EM | 指定调价日的各地区油价 |
| `energy_carbon_bj` / `energy_carbon_hb` | 参数见 describe | 交易所 | 北京/湖北碳配额 |
| `index_commodity_price_sina` | `symbol="波罗的海干散货指数"` | Sina | 商品现货价格指数；可选钢坯/澳矿 |
| `futures_inventory_em` | `symbol="A"` 或中文名 | EM | 期货库存 |
| `futures_inventory_99` | `symbol="豆一"` | 99qh | 大宗商品库存 |
| `futures_spot_price` | `date`, `symbols` | 生意社 | 现货价/基差 |
| `futures_comex_inventory` | 无/参数见 describe | COMEX | COMEX 库存 |
| `futures_cftc_commodity_commercial_holding_js` / `_noncommercial_` | 无/参数见 describe | Jin10 | CFTC 持仓 |
| `futures_hog_core` / `_cost` / `_spot_price` / `_supply` | 参数见 describe | 生猪 | 生猪核心/成本/现货/供给 |
| `stock_hot_rank_em` | 无 | EM行情 | 东财人气榜前 100 |
| `stock_hot_rank_detail_em` | `symbol="SZ000665"` | EM | 单股人气历史/粉丝特征 |
| `stock_hot_rank_detail_realtime_em` | `symbol` | EM | 单股人气实时 |
| `stock_hot_rank_latest_em` / `stock_hot_rank_relate_em` | 参数见 describe | EM | 最新人气/关联股票 |
| `stock_hot_keyword_em` | `symbol="SZ000665"` | EM | 热门关键词 |
| `stock_hot_follow_xq` / `stock_hot_tweet_xq` / `stock_hot_deal_xq` | `symbol="最热门"` | XQ | 雪球关注/讨论/交易热度；可选本周新增 |
| `stock_hot_search_baidu` | `symbol="A股"`, `date`, `time="今日"` | Baidu | 百度热搜股票；全部/A股/港股/美股；今日/1小时 |
| `stock_hot_up_em` | 参数见 describe | EM | 人气上升榜 |
| `stock_zh_vote_baidu` | `symbol="000001"`, `indicator="指数"` | Baidu | 股评投票；`indicator` 取指数/股票 |
| `stock_news_em` | `symbol="603777"` | EM | 个股最近 100 条新闻 |
| `stock_news_global_em` / `_cls` / `_sina` / `_ths` / `_futu` | 无/参数见 describe | 多源 | 全球财经快讯 |
| `stock_comment_em` | 无 | EM | 千股千评（情绪/资金/机构参与） |
| `stock_irm_cninfo` / `stock_irm_ans_cninfo` | `symbol` | CNINFO | 互动易问答 |
| `stock_zh_a_disclosure_report_cninfo` | `symbol`, `market="沪深京"`, `keyword`, `category`, `start_date`, `end_date` | CNINFO | 公告检索 |
| `stock_individual_notice_report` | `symbol`, `indicator="全部"`, `start_date`, `end_date` | EM | 个股公告 |
| `stock_notice_report` | `symbol="全部"`, `date="20261113"` | EM | 沪深京 A 股公告大全（按日/类型） |
| `stock_zh_a_disclosure_relation_cninfo` | `symbol`, `market="沪深京"`, `start_date`, `end_date` | CNINFO | 预约披露/调研关系 |
| `alternative_car_market_total_cpca` 等 | 参数见 describe | CPCA | 汽车销量/品牌/车型 |
| `alternative_news_cctv` | `date` | CCTV | 新闻联播文字稿 |
| `alternative_air_quality_hebei` / `_rank_zhenqi` 等 | 参数见 describe | 真气网 | 空气质量 |
| `alternative_rank_forbes` / `_fortune` / `_hurun` | 参数见 describe | 榜单 | 福布斯/财富/胡润 |
| `alternative_movie_boxoffice_daily_yien` 等 | `date` 等 | 艺恩 | 电影票房 |
| `alternative_weibo_stock_report_js` / `_time_js` | 参数见 describe | 金十 | 微博舆情 |
| `alternative_migration_scale_baidu` / `_area_baidu` | 参数见 describe | Baidu | 人口迁徙 |
| `alternative_bank_penalty_nfra` | 参数见 describe | 金融监管 | 行政处罚 |
| `alternative_nlp_answer` | 参数见 describe | — | 智能问答 |

**更新/注意**：商品现货/期货/库存是不同口径；金价有人民币/美元、早盘/晚盘；油价是调价窗口不是每日零售价；热度/情绪/千股千评是数据商模型，不能当基本面；新闻/公告可能重复、延迟或需要原文核对；另类数据覆盖范围和字段变化较大，先 `describe`。

## 23. 代码表、日历与映射（查数前先用）

| 接口 | 关键参数 | 来源 | 说明 |
| --- | --- | --- | --- |
| `calendar_trade_date_hist_sina` | 无 | Sina | A 股交易日历；实测 1990-12-19 至 2026-12-31 |
| `stock_info_a_code_name` | 无 | — | 沪深京 A 股代码/名称 |
| `stock_info_sh_name_code` / `stock_info_sz_name_code` / `stock_info_bj_name_code` | `symbol="主板A股"` / `"A股列表"` / 无 | Exchange | 分市场代码/名称 |
| `stock_info_change_name` | `symbol="000503"` | — | 股票曾用名 |
| `stock_info_sh_delist` / `stock_info_sz_delist` / `stock_info_sz_change_name` | `symbol`（默认“全部/终止上市公司/全称变更”） | Exchange | 退市/更名 |
| `index_stock_info` | 无 | 中证/交易所 | 指数列表 |
| `index_code_id_map_em` | 无 | EM行情 | 股票/市场代码对照 |
| `fund_name_em` | 无 | EM | 基金代码/名称 |
| `fund_etf_category_sina` | `symbol` | Sina | ETF/LOF/封闭式基金列表 |
| `fund_etf_category_ths` | `symbol="ETF"`, `date=""` | THS | 同花顺基金分类 |
| `futures_symbol_mark` | 无 | Sina | 期货品种/代码映射 |
| `futures_display_main_sina` | 无 | Sina | 主力连续品种 |
| `futures_main_contract_sina` | `symbol` | Sina | 各交易所主力合约 |
| `option_margin_symbol` | 无 | Exchange | 商品期权品种/代码 |
| `bond_zh_close_yield_map_cm` | 无 | CFETS | 收益率曲线名称 |

**用法**：先用这些表把名称/代码/市场对上，再调用行情接口；不要靠记忆猜 `sh/sz`、`105.MSFT`、板块代码或合约代码。

---

## 附：快速选择

| 需求 | 先搜 | 首选接口 |
| --- | --- | --- |
| A股日线 | `A股 日线` | `stock_zh_a_hist_em`（限流时 `stock_zh_a_hist_sina/tx`） |
| A股分钟 | `A股 分钟` | `stock_zh_a_hist_min_em`、`stock_zh_a_hist_min_sina` |
| 财务指标 | `财务 指标` | `stock_financial_analysis_indicator_em` |
| 三大报表 | `资产负债表` / `利润表` / `现金流量表` | `stock_balance_sheet_by_report_em` 等 |
| 估值 | `估值 PE PB` | `stock_zh_valuation_baidu`、`stock_value_em` |
| 分红 | `分红 送配` | `stock_fhps_em`、`stock_history_dividend_detail` |
| 两融 | `融资融券` | `stock_margin_sse`、`stock_margin_szse`、`stock_margin_detail_sse`、`stock_margin_detail_szse` |
| 北向 | `北向 持股` | `stock_hsgt_hist_em`（注意断供） |
| 资金流 | `资金流向` | `stock_fund_flow_individual_hist_em` 等 |
| 龙虎榜/大宗/解禁 | `龙虎榜` / `大宗交易` / `限售解禁` | `stock_lhb_detail_em`、`stock_dzjy_mrmx`、`stock_restricted_release_detail_em` |
| 新股 | `新股 IPO` | `stock_ipo_summary_cninfo`、`stock_xgsr_ths` |
| 板块 | `行业板块` / `概念板块` | `stock_board_industry_name_em`、`stock_board_concept_name_em` |
| 股东/研报 | `股东户数` / `研报` | `stock_zh_a_gdhs`、`stock_research_report_em` |
| ETF | `ETF 净值` / `ETF 持仓` | `fund_etf_hist_em`、`fund_etf_holdings_tx`、`fund_etf_pcf` |
| 基金 | `基金 净值` / `基金 持仓` | `fund_open_fund_info_em`、`fund_portfolio_hold_em` |
| 期货 | `期货 主力` / `期货 持仓` / `仓单` | `futures_main_contract_sina`、`futures_hold_pos_sina`、`futures_warehouse_receipt_czce` |
| 期权 | `期权 行情` / `期权 希腊字母` | `option_finance_board`、`option_risk_indicator_sse` |
| 债券/可转债/回购 | `国债 收益率` / `可转债` / `回购` | `bond_zh_us_yield_em`、`bond_cb_jsl`、`bond_repo_hist_em` |
| 外汇 | `外汇 历史` / `人民币 中间价` | `fx_hist_em`、`fx_central_parity_safe` |
| 宏观 | `宏观 CPI PMI` | `macro_china_cpi`、`macro_china_pmi`、`interest_rate_lpr_em` |
| 港美股 | `港股 日线` / `美股 日线` | `stock_hk_hist_em`、`stock_us_hist_em` |
| 指数 | `指数 历史` / `全球 指数` | `index_zh_hist_em`、`index_global_hist_em` |
| 商品/黄金/油价 | `黄金 基准价` / `油价` / `库存` | `spot_golden_benchmark_sge`、`energy_oil_hist`、`futures_inventory_em` |
| 另类/公告 | `人气榜` / `新闻` / `公告` | `stock_hot_rank_em`、`stock_news_em`、`stock_zh_a_disclosure_report_cninfo` |