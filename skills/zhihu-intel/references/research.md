# 三轮查证

目标是用最少的高价值查询补足作者观点所需的事实，不是把 3×7 个问题用满。

## 轮次

- 每轮先列 0～7 个需求：关联作者/回答、实体、指标、时间范围、要查证什么。
- 下一轮只查上一轮没有解决的关键缺口。相同实体 + 指标 + 时期视为重复，不再查。
- 资料够用就提前结束；三轮到了无论还有多少缺口都进入简报，缺口写进第四节。

## 优先级

按数据类型选择，不按习惯选择。

| 需求 | 第一选择 | 第二选择 | 最后 |
| --- | --- | --- | --- |
| A 股/指数/ETF 历史点位、K 线、复权、财务、交易日历、行业、指数成分 | BaoStock | AKShare | 网页原文 |
| 实时行情、资金流、北向、两融、龙虎榜、板块、基金/ETF、期货、期权、债券、外汇、港美股、宏观 | AKShare | 网页原文 | — |
| 新闻、政策、公告、监管表态、事件原文 | DeepSeek Search | DeepSeek Fetch 读关键原文 | BaoStock/AKShare 不能替代新闻 |
| 作者提到的历史事实需要核对 | BaoStock 或 AKShare | DeepSeek Search | 官方公告 |

不要为了走流程先发一个无效的 BaoStock 请求。新闻、政策、公告直接进入 DeepSeek。

## 查询写法

- 问题必须有金融实体、指标/事件和时间范围。
- 不写“未来会怎样”“是否应该买”这类预测或建议型问题。
- DeepSeek Search 支持官方算子：`site:`、`-site:`、`-`、`-"短语"`、`"短语"`、`lang:`、`after:`、`before:`。查政策和公告时优先用 `site:` 限定交易所、监管或公司官网。
- 优先 `authority >= 3`、`rerank_score >= 1.5` 的结果。`date` 是 UTC，写进简报时转成上海时区。
- 默认 `need_content=false`，用 `summary` 判断；关键政策、公告或数据口径有疑问时再用 `fetch` 读原文。

## 工具

### BaoStock

先读 `../baostock/SKILL.md`。常用查询直接用脚本：

```bash
.venv/bin/python ../baostock/scripts/query.py kline \
  --code sh.600519 --start 2026-11-01 --end 2026-11-20 --frequency d
```

脚本返回 JSON。财务、交易日历、行业、指数成分等用对应子命令；脚本未覆盖的 API 再按 `api-catalog.md` 直接写 Python。

### AKShare

先读 `../akshare/SKILL.md`。用 AKTools MCP：

```text
search_interfaces(keyword="A股 资金流")
describe_interface(name="...")
get_data(name="...", params={...}, max_rows=100, offset=0)
```

接口名、参数、单位以 `describe_interface` 当前返回为准。不要调用 `save_data`，它会写 CSV，违反本次运行只保留最终简报的约束。

### DeepSeek

```bash
.venv/bin/python scripts/deepseek.py --config <config_path> search "沪深300 2026-11-21 收盘" --count 5
.venv/bin/python scripts/deepseek.py --config <config_path> fetch "https://..."
```

脚本输出原始 JSON。失败时退出 1，不在脚本里重试；换一个来源或把缺口写进第四节。

## 记录

在会话里保留每条事实的：

- 问题。
- 来源（BaoStock API / AKShare 接口 / DeepSeek URL）。
- 数据日期或截止日。
- 结果摘要。
- 关联的作者或回答。

不需要写中间 JSON、CSV 或数据库。最终简报是唯一落盘产物。