# AKShare / AKTools 限制与口径

> 本文把“本次实测/接口元数据”与“官方文档说明”分开写。未标“实测”的内容来自
> AKShare 文档、AKTools README 或 MCP `describe_interface` 的 `limit_desc`，使用前仍应复核。

## 1. 版本与安装

- 本次实测：**AKShare 1.20.65**，公开名称 992 个，其中可调用 971 个。
- 本次实测：**AKTools 0.1.13**（MCP `serverInfo.version`）。
- 启动 stdio MCP：`uvx --from aktools aktools-mcp`；首次运行会下载 AKShare 等依赖（官方文档称约 150 MB），可能需要几分钟。
- Python 直接使用：`uvx --from akshare python`；项目虚拟环境已安装时用 `.venv/bin/python`。
- AKTools 文档要求 Python 3.11.5+（64 位）；AKShare 文档建议使用较新的 Python 3.13。不要假设旧环境一定兼容。

## 2. MCP 工具差异

| 工具 | stdio | HTTP | 说明 |
| --- | --- | --- | --- |
| `search_interfaces` | 有 | 有 | 最多返回 50 个；关键词用数据类型，不用证券名 |
| `describe_interface` | 有 | 有 | 参数、来源、限流、替代接口、返回列/单位、示例 |
| `get_data` | 有 | 有 | 默认 100 行，最大 1000 行；`offset` 分页 |
| `save_data` | 有 | **无** | 把完整数据写本机 CSV；HTTP 模式用 CSV 下载地址 |

- stdio 的 `get_data` 返回 `csv_url: null`；需要完整表时用 `save_data`。
- `save_data` 不是只读工具，客户端可能要求确认；不要为了“看一眼数据”写盘。
- `search_interfaces` 搜的是**接口**，不是证券；写“贵州茅台”不会得到股票代码，只会得到不相关接口。
- 接口名写错时，`describe_interface/get_data` 的报错会列出名称相近的接口；优先用报错建议，不要连续猜。

## 3. 行数、分页与排序（实测）

- `max_rows`：默认 100，最小 1，最大 1000；传 1001 会被 pydantic 校验拒绝。
- 返回字段：`name`、`total_rows`、`offset`、`returned_rows`、`truncated`、`columns`、`rows`。
- 当 `total_rows < max_rows` 时返回全部，`truncated=false`。
- `offset` 从 0 开始；`offset >= total_rows` 返回 0 行，`offset` 会被夹到 `total_rows`。
- 负数 `offset` 从末尾倒数；负数绝对值超过总行数时，`offset` 夹到 0，返回开头若干行。
- **负数 offset 不等于“最新”**，只有按日期升序的数据才是。实测顺序并不统一：
  - 升序（最新在末尾）：`stock_zh_a_hist_sina`、`stock_zh_a_hist_tx`、`stock_hsgt_hist_em`、`futures_zh_daily_sina`、`bond_zh_us_yield_em`、`interest_rate_lpr_em`、`macro_usa_cpi_yoy`、`macro_china_social_financing`。
  - 降序（最新在开头）：`macro_china_cpi`、`macro_china_gdp`、`macro_china_money_supply_em`、`macro_china_reserve_requirement_ratio`。
  - 实测 `macro_china_cpi` 用 `offset=-3` 返回的是 2008-01 至 2008-03，不是最近三个月；取最近应 `offset=0`。
  - `bond_zh_close_yield_cm` 同一天有多个期限，按期限排列，不是简单日期序列；需要按日期/期限筛选。
- 正确做法：先取 `max_rows=5, offset=0` 和 `offset=-5` 各看一次，确认首尾日期，再决定翻页方向。

## 4. 东方财富行情限流（实测 + 官方说明）

- `source="东方财富·行情（频繁访问易限流）"` 的接口共用 push2 行情服务器；实时行情、历史 K 线、板块、资金流等约 100 个接口受影响。
- 本次实测：连续调用 `stock_board_industry_name_em`、`index_zh_hist_em` 等行情接口后，后续请求返回：
  > 东方财富行情服务器限制了当前 IP 的访问频率，通常需要等待 5 分钟以上才能恢复；期间请不要再调用东方财富的行情接口，否则会延长限流时间。
- 官方 FAQ：首次限流一般约 5 分钟恢复；恢复后马上大量请求会更快再次限流，恢复时间更长（实测超过 15 分钟）；反复触发可能更久。等待期间不要重复调用。
- 东方财富的**数据中心/财务/宏观/龙虎榜/沪深港通**接口（`source` 只写“东方财富”）使用其他服务器，实测不受行情限流影响；但 `stock_hsgt_fund_min_em`、`bond_repo_sh_em`、`bond_repo_sz_em` 等部分接口仍标为 EM行情，按行情限流处理。
- 需要连续取多只证券时：
  - A股日线：`stock_zh_a_hist_sina`（`sh600519`）或 `stock_zh_a_hist_tx`（`sz000001`）。
  - 指数：`index_zh_daily_sina`（`sh000300`）或 `index_zh_daily_tx`。
  - ETF：`fund_etf_hist_sina`（`sh510300`）。
  - 港股：`stock_hk_hist_sina`（`00700`）。
  - 美股：`stock_us_hist_sina`（`AAPL`）。
  - 板块：`stock_board_industry_index_ths`。
  - 资金流：`stock_fund_flow_individual_ths`、`stock_fund_flow_industry_ths`。
- 替代源参数/列名不同，换源前必须重新 `describe_interface`；不要直接复用东财的 symbol 格式或成交量单位。

## 5. 大商所反爬（官方 FAQ）

- 大商所网站启用瑞数反爬，部分接口返回 HTTP 412，可能报错或返回空表；这不是 AKShare 本地故障。
- 受影响接口包括（官方 FAQ 列表）：`futures_contract_info_dce`、`futures_position_rank_dce`、`futures_position_rank_other_dce`、`futures_delivery_dce`、`futures_delivery_match_dce`、`futures_to_spot_dce`、`futures_warehouse_receipt_dce`、`futures_daily_dce`、`futures_rank_table_dce`、`futures_receipt`、`futures_roll_yield`、`futures_roll_yield_bar`，以及 `option_hist_dce`；`futures_daily`、`futures_rank_sum`、`futures_rank_sum_daily` 中涉及 DCE 的部分也受影响。
- 替代：大商所合约的成交/持仓排名可用新浪按单合约查：
  ```python
  import akshare as ak

  ak.futures_hold_pos_sina(symbol="多单持仓", contract="M2701", date="20261104")
```
本次已通过 MCP 实测该接口返回会员排名；Python 调用签名相同。其他 DCE 数据没有通用替代时，明确告诉用户“该源暂不可用”，不要用空表当 0。

## 6. 北向/沪深港通断供（实测 + 元数据）

- `stock_hsgt_hist_em(symbol="北向资金")`：实测 2014-11-17 至 2026-11-20 共 2794 行，但**最后一个非空“当日成交净买额”是 2024-08-16**，之后 530 行为空。
- `stock_hsgt_individual_em`：`limit_desc` 明确“截至 20240816”；实测最后一行 `2024-08-16`。
- `stock_hsgt_stock_statistics_em`：元数据明确“北向资金自 2024-08-19 起不再披露每日持股，北向、沪股通、深股通的报表已停止服务；目前只有南向持股可用”。实测南向近期数据可用。
- `stock_hsgt_fund_min_em`：元数据明确“20240513 起数据源不再提供数据”。
- `stock_hsgt_fund_flow_summary_em`：实测返回最近交易日（2026-11-20）4 行；北向行的 `成交净买额/资金净流入` 为 0.0，**0 不代表当天没有资金流**，而是断供后的占位。南向行有数值。
- 结论：做“当前北向资金/北向持股”结论前，先看最新可用日；不能把空值/0 当真实流量。南向数据仍可用，但只能取近期。

## 7. 接口改名、下线与版本漂移

- AKTools 0.1.9+ 要求 AKShare >= 1.20.58；旧接口名会给出“现在的名称/已移除”的提示，`search_interfaces` 也可能把新名称排在前面并给 `hint`。
- 本次实测的改名/不存在例子：
  - `stock_income_statement_by_report_em` **不存在**；正确接口是 `stock_profit_sheet_by_report_em`。
  - `stock_zh_a_hist` **不在 1.20.65** 的公开函数中；应使用 `stock_zh_a_hist_em`、`stock_zh_a_hist_sina` 或 `stock_zh_a_hist_tx`。
  - `stock_sse_summary` / `stock_szse_summary` 不存在；对应 `stock_summary_sse` / `stock_summary_szse`。
  - `stock_individual_fund_flow` 不存在；个股资金流用 `stock_fund_flow_individual_hist_em`（`symbol` + `market`）或 `stock_fund_flow_individual_rank_em`。
  - 官方文档提到旧名 `get_futures_daily` 现为 `futures_daily`。
- 接口名、参数、可选值、返回列都可能随上游改版；**不要背旧接口名**。先搜、再看描述、再调用。
- 官方 FAQ 也建议遇到问题时把 `akshare` 和 `aktools` 都升级到最新版；镜象可能滞后，升级后仍失败要确认实际版本。

## 8. `save_data` 的写盘行为（实测 + 官方文档）

- 本次实测路径：`~/.aktools/data/stock_zh_a_hist_sina-4c91fd6998.csv`；文件名由“接口名 + 参数哈希”构成。
- 官方文档：文件保存在用户目录下 `.aktools/data`，可用 `AKTOOLS_DATA_DIR` 修改；助手不能指定路径；**相同接口与参数会覆盖同一个文件**；超过 7 天的文件在保存时自动清理。
- 实测返回：`path`、`written`、`total_rows`、`source`、`columns`（含单位说明）、`head`（前 5 行）、`usage`。
- CSV 为不带 BOM 的 UTF-8；`save_data` 不受 `get_data` 的 1000 行限制。
- `save_data` 只存在于 stdio 模式；HTTP 模式用 `get_data` 的 CSV 下载地址或 HTTP API 的 `_format=csv`。
- 适用：数据 >1000 行、需要交给 AKQuant 回测、需要保留完整 CSV。不适用：只想看几行、临时核对一个字段。
- 写盘前告诉用户文件会落在本机固定目录、同名请求会覆盖；不要把路径当成可自定义的输出位置。

## 9. 单位与日期格式

单位必须逐接口读 `outputs[].desc` 和返回的 `columns`，常见差异：

| 场景 | 常见单位/格式 | 注意 |
| --- | --- | --- |
| 东财 A股成交量 | 手 | 不是股；与新浪/腾讯不同 |
| 新浪/腾讯 A股成交量 | 股 | `turnover` 常为小数（0.0125 = 1.25%） |
| 东财成交额 | 元 | 部分接口用“万元/亿元” |
| 港股 | 港元 | 成交量“股” |
| 美股 | 美元 | 成交量“股”；`stock_us_spot_em` 延迟约 15 分钟 |
| 指数成交量 | 手或股 | 东财指数 K 线常用“手”；新浪指数可能无量/不同 |
| 期货成交量 | 手 | 不同品种报价单位不同；结算价/收盘价不同 |
| 债券收益率 | % | 曲线与个券 YTM 不同 |
| 宏观 | %、亿元、万吨等 | 列名里通常写明；不要跨指标直接相加 |
| ETF PCF/篮子 | 人民币元、份 | 申赎单位、现金差额、证券数量分开 |
| 基金净值 | 元/份 | 货币基金用每万份收益/7 日年化 |

日期：

- 东财行情/财务：`YYYYMMDD`（如 `20240101`）。
- 东财分钟：`YYYY-MM-DD HH:MM:SS`（如 `2024-01-02 09:30:00`）。
- 新浪/腾讯：多为 `YYYYMMDD`；腾讯也接受 `YYYY-MM-DD`。
- 返回：常见 ISO 时间 `2024-01-02T00:00:00.000`；宏观月份可能是 `2026年10月份`；股东户数季度末是 `20240930` 这类字符串。
- 不要假设所有接口都有 `start_date/end_date`；有些接口一次返回全历史，需要取回后按日期筛选（官方 FAQ 明确说明）。

## 10. 实时性与发布滞后

- 不保证实时：`stock_us_spot_em` 明确延迟约 15 分钟；“实时行情”是请求时快照，不是逐笔、不是交易所 Level-2。
- 行情接口有 AKTools 60 秒结果缓存（同一接口+参数）；重复请求可能拿到缓存，不能据此判断“没有变化”。
- 财务数据按报告期，公告/修订有滞后；用 `NOTICE_DATE/UPDATE_DATE` 做时点过滤。
- 基金净值 T 日晚间更新；QDII/FOF 更慢；基金持仓是季度末快照。
- 期货持仓排名、仓单、龙虎榜、两融通常是收盘后/次日发布。
- 宏观是统计期数据，发布日可能晚于统计期；最新一期可能未公布（`现值=null`）。
- 北向数据存在明确断供（见第 6 节）。

## 11. 数据源许可与使用边界

- AKShare 的代码是开源项目，但**底层数据来自东方财富、新浪、腾讯、交易所、中国货币网等公开网站**；AKShare 官方声明：
  > 数据皆来自公开数据源，不涉及个人隐私/非公开数据；接口及相关数据仅用于学术研究，使用请注意商业风险。
- AKTools README 也要求：数据仅供学术研究，不构成投资建议；使用前自行核实，并遵守相关数据源的使用条款。
- 不要因为 AKShare 是 MIT 就假定底层数据可商用、可无限抓取、可再分发。需要商用/对外发布时，先确认原始数据源条款。
- 本项目只做研究和模拟；不要把 AKShare 数据用于实盘自动下单。

## 12. 已知数据问题与质量检查

- 官方 FAQ 登记：`stock_zh_a_hist_em` 的后复权价格在极少数股票（如 600734）上可能为负；使用后复权做收益/回测时要检查 `high/low/close <= 0`。
- 实测 `energy_oil_hist` 的返回列是 `汽油涨跌/柴油涨跌`，而元数据描述写“汽油涨幅/柴油涨幅”；列名以实际返回为准。
- 实测 `fund_value_estimation_em(symbol="股票型")` 可能返回 0 行（非交易时段/无数据）；空表不等于接口坏，换时间或换 `symbol` 再试。
- 实测 `stock_hold_management_detail_em` 一次取数可能超过 120 秒超时；降低 `max_rows` 不一定能避免（接口可能先拉全量），必要时换源或直接 Python 调用并设置超时。
- 实测 `fund_etf_holdings_tx(510300)` 与 `fund_etf_pcf(510300)` 都可能因 `query.sse.com.cn` 读超时失败；这不是参数错误，重试/换源，不要反复紧密调用。
- 元数据与实际返回可能不一致：`stock_xgsr_ths` 的 `limit_desc` 写“当前交易日所有数据”，实测 `total_rows=3885`（历史新股首日表）；回答时以实际返回和时间范围为准，不要声称“只有今天”。
- 财务宽表（200–320 列）返回很大；先 `describe_interface` 看列，必要时 `max_rows=1`，不要把整表塞进上下文。
- 同名指标跨源可能不同：PE/PB 口径、复权算法、成交量单位、主力资金定义、板块分类、北向统计口径。回答时写“来源 + 口径”。

## 13. 研究时点与“未来数据”风险

- AKShare 返回的是当前可获取的历史表，不保证“当时可知”。财务重述、股本变动、成分股调整、基金持仓修订、指数成分回溯都可能让历史表包含后来信息。
- 做历史研究/回测时：
  - 用公告日/更新日/报告期区分“统计期”和“可知日”。
  - 指数成分、板块成分、基金持仓、股东数据都是报告期快照，不是每日可用。
  - 北向、两融、龙虎榜、期货持仓有发布滞后。
  - 不要用当前板块成分回溯历史板块收益，除非数据源明确提供历史成分。
- 无法确认时点口径时，在结论中标注“按当前表回溯，未验证当时可得性”。

## 14. 排查顺序

1. `search_interfaces` 重搜数据类型；看 `hint` 和近似接口。
2. `describe_interface` 核对名称、参数、可选值、`source`、`rate_limit`、`alternatives`。
3. 看 `limit_desc` 是否“只能取近期”“数据源停止”“仅支持某交易所”。
4. 看返回的 `columns` 与首尾行，确认单位、排序、空值。
5. 429/限流：停止请求东方财富行情接口，等待或换 `alternatives`；不要紧密重试。
6. 空表：确认日期是否为交易日、代码格式、参数是否被静默忽略；不要立刻判定“没有数据”。
7. 仍失败：用 Python 直接调用同名接口确认是 AKShare 还是 AKTools 的问题；AKTools 只做转发。
8. 最后才转 DeepSeek 搜索；搜索到的是新闻/观点，不能替代结构化表。

## 15. 官方参考

- AKShare 数据字典：https://akshare.akfamily.xyz/data/index.html
- AKShare 项目概览/免责声明：https://akshare.akfamily.xyz/introduction.html
- AKShare FAQ（限流、DCE、已知数据问题）：https://akshare.akfamily.xyz/faq.html
- AKShare MCP 文档：https://github.com/akfamily/akshare/blob/main/docs/mcp.md
- AKTools：https://github.com/akfamily/aktools
- AKTools MCP 文档：https://aktools.akfamily.xyz/guide/mcp/
- MCP 协议：https://modelcontextprotocol.io/