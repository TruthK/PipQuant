---
name: akshare
description: 用官方 AKTools MCP 发现并调用 AKShare 数据接口。适用于 BaoStock 无法覆盖的 A 股板块/资金/两融、ETF 与基金、期货、期权、债券、外汇、宏观、港美股和另类数据；含数据目录、查询配方、限流与单位约束。
---

# AKShare：用 AKTools MCP 查数据

AKShare 是公开数据源聚合器，不是实时行情终端。接口名、参数、列名和单位会随上游改版；**一律以当前 MCP 的 `search_interfaces` / `describe_interface` 返回为准**，不要凭旧文档猜接口。

读取顺序：本文件 → `references/data-catalog.md` 找类别和代表接口 → `references/query-guide.md` 取调用方式 → `references/limits.md` 查分页、限流、单位与断供。参考文件较大，按小节读，不要一次读完。

## 何时用哪个数据源

| 场景 | 首选 | 说明 |
| --- | --- | --- |
| A股日线/分钟 OHLCV、复权、代码表 | BaoStock | 稳定、字段统一；先查 BaoStock |
| A股板块/概念、资金流、龙虎榜、大宗、两融、股东、研报 | AKShare | BaoStock 没有或口径不同 |
| ETF/基金净值、持仓、PCF、REITs | AKShare | 天天基金、交易所、腾讯篮子 |
| 期货、期权、债券/可转债、外汇、宏观、港美股、另类数据 | AKShare | 本 Skill 的主场 |
| 新闻、公告解读、观点、找不到的结构化数据 | DeepSeek 搜索 | 搜索不能替代行情/财务表；引用时说明来源 |

两源都有同一指标时，**不要混算**：先在回答里注明“来源 + 口径 + 复权/单位”，再比较。冲突时以任务要求的时点与口径为准。

## MCP 工作流（四步）

1. `search_interfaces(keyword="A股 日线")`：按**数据类型**搜，不按证券名称搜。
2. `describe_interface(name="stock_zh_a_hist_em")`：读参数、默认值、来源、限流、替代接口、返回列与单位。
3. `get_data(name=..., params={...}, max_rows=100, offset=0)`：取数；先看 `total_rows/returned_rows/truncated/columns`。
4. `save_data(name=..., params={...})`：只在需要完整 CSV（>1000 行或交给 AKQuant）时用；不要为了“看看数据”写盘。

工具调用参数示意：

```text
search_interfaces(keyword="ETF 持仓")
describe_interface(name="fund_etf_holdings_tx")
get_data(name="fund_etf_holdings_tx", params={"symbol": "510300"}, max_rows=100, offset=0)
save_data(name="stock_zh_a_hist_sina", params={"symbol": "sh600000", "start_date": "20240101", "end_date": "20240131"})
```

## 搜索关键词规则

- 格式：**市场/资产 + 数据类型 + 频率或口径**。例：`A股 日线`、`港股 日线`、`ETF 持仓`、`期货 仓单`、`国债 收益率`、`宏观 CPI`、`北向 持股`、`可转债 实时行情`。
- 不要写 `贵州茅台`、`600519`、`AAPL` 之类的证券名/代码；搜到的是接口，不是证券。
- 支持常用同义词：`日线` 可匹配“日频率/历史行情”；`实时` 可匹配“行情/报价”。
- 结果最多 50 个，带 `total/category/source` 和必要时 `hint`；先看 `source` 再决定，别默认选东方财富行情接口。

## describe_interface 必读

- `source`、`rate_limit`、`alternatives`：决定能不能连续调用、限流后换谁。
- `params`：参数名、默认值、类型、可选值；参数值按文本传给 AKShare。
- `outputs`：列名、类型、单位（`注意单位：手/股/元/亿元/%`）。不要凭列名猜单位。
- `limit_desc`：数据范围、频率、已知断供或“只能取近期”等限制。
- `example`：官方调用示例；仍以当前返回为准。

代码格式因接口而异，必须逐接口核对：

- A股：东财多为 `600519`；新浪/腾讯多为 `sh600519`/`sz000001`；东财财务多为 `600519.SH`；部分接口要 `SH600519`、`SZ000895`。
- 港股：多为 5 位 `00700`；美股东财历史要 `105.MSFT`（从 `stock_us_spot_em` 的“代码”列取），新浪用 `AAPL`。
- 日期：东财 `YYYYMMDD`；分钟接口 `YYYY-MM-DD HH:MM:SS`；新浪/腾讯多为 `YYYYMMDD`；输出里常是 ISO 时间或中文月份。

## get_data 与分页

- 默认 100 行，`max_rows` 上限 1000；返回 `total_rows/offset/returned_rows/truncated`。
- `offset` 从 0 开始；负数从末尾倒数。**只有按日期升序的数据，`offset=-N` 才是“最近 N 行”**。
- 实测顺序不统一：`stock_zh_a_hist_sina`、`stock_hsgt_hist_em`、`futures_zh_daily_sina`、`bond_zh_us_yield_em` 为升序；`macro_china_cpi`、`macro_china_gdp`、`macro_china_money_supply_em`、`macro_china_reserve_requirement_ratio` 为降序（最新在前）。取“最近”前先看首尾行，不能盲用负数 offset。
- 越界：`offset` 超过总行数返回 0 行；负数越界会夹到 0。`truncated=true` 只表示还有更多行。
- stdio 模式 `csv_url` 为 `null`；需要完整表用 `save_data`。

## 来源、限流与稳定性

- `source` 为 **“东方财富·行情（频繁访问易限流）”** 的接口（实时、K线、板块、资金流等）共用 push2 行情服务器：短时间多请求会临时封 IP。官方说明首次约 5 分钟恢复，反复触发更久；报错会提示等待，**不要立即重试同一接口**。
- 连续取多只证券/大量行情时，优先选同类其他来源：`stock_zh_a_hist_sina`、`stock_zh_a_hist_tx`、`index_zh_daily_sina/tx`、`fund_etf_hist_sina`、`stock_hk_hist_sina`、`stock_us_hist_sina`、`stock_board_industry_index_ths`、`stock_fund_flow_individual_ths`、`stock_fund_flow_industry_ths`。
- 东方财富的**数据中心/财务/宏观/龙虎榜**接口（`source` 只写“东方财富”）不走 push2，通常不受行情限流影响。
- 大商所接口受反爬（HTTP 412）影响：`futures_position_rank_dce`、`futures_warehouse_receipt_dce`、`futures_daily_dce` 等可能报错或空表；持仓排名可改用新浪 `futures_hold_pos_sina`。
- 接口会改名/下线：描述失败时看报错给出的“名称相近的接口”，或用 `search_interfaces` 重搜；不要沿用旧接口名。
- 不保证实时：`stock_us_spot_em` 明确延迟约 15 分钟；“实时”只是请求时快照；部分数据收盘后更新；北向数据存在断供（见 `references/limits.md`）。

## 输出给总控

按“**指标 / 时间范围 / 单位 / 来源 / 结果摘录 / 口径与限制**”返回。至少说明：

- 接口名与 `source`；是否复权、成交量单位（手/股）、金额单位（元/亿元）。
- 数据截止日；是否 `truncated`；是否因限流换了来源。
- 北向、基金持仓、期货仓单等有发布滞后或断供的，写明“最新可用日期”。
- 没有验证过的字段不要补；没有数据就说没有，不用另一口径硬凑。

## 参考文件

- `references/data-catalog.md`：23 类数据的可用范围、代表接口、参数、来源与更新限制。
- `references/query-guide.md`：20 个任务→搜索词→describe→get_data 配方，含 MCP 与已核验的 Python 兜底。
- `references/limits.md`：版本、安装、分页、限流、改名、单位、许可与已知断供。

官方文档：
- https://akshare.akfamily.xyz/data/index.html
- https://github.com/akfamily/akshare/blob/main/docs/mcp.md
- https://github.com/akfamily/aktools