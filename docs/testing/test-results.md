# 测试结果

## 环境

| 项目 | 版本或值 |
|---|---|
| Python | 3.12.3 |
| baostock | 0.9.40 |
| duckdb | 1.5.6 |
| pandas | 2.3.3 |
| numpy | 2.5.4 |
| PyYAML | 6.0.3 |
| akquant | 0.3.75 |
| Pi | 1.6.0 |
| AKShare / AKTools | 1.20.65 / 0.1.13 |
| chinese-calendar | 1.12.1 |
| pytest | 8.4.2 |
| 测试日期 | 2026-11-29 |

## 自动化测试

```bash
.venv/bin/python -m pytest
```

结果：

```text
160 passed
```

静态检查：

```bash
.venv/bin/ruff check src tests plugins skills
.venv/bin/ruff format --check src tests plugins skills
```

结果：`All checks passed!`，97 个文件格式检查通过。

2026-11-29 目录与包边界重构后回归：

- `validate`：8 个标的/周期，0 错误，0 警告。
- 小范围 5 分钟回测：16 次决策、1 次成交、0 拒单，费用 5.0。
- `zhihu-intel --mode inspect`：抓取 108 行，时间窗内 17 条，12 位作者覆盖正常。
- 所有本地路径已迁移到 `workspace/`；测试仍使用 `tests/fixtures` 和临时配置。

覆盖范围：

- 配置：代码标准化、ETF 结算确认、自选股上限、指数分钟线禁止、数值和比例校验、费用非负、T 仓上下限、成交策略校验。
- 存储：建表、upsert 幂等、区间查询、状态历史、更新记录、状态记录往返、未知来源拒绝。
- 行情：日线/5 分钟标准化、逐日复权因子、时间标签、成交量单位、未知单位拒绝、数据源来源标识、坏 schema 单标的隔离。
- 数据质量：重复主键、OHLC、负成交量、交易时段、日线时间、单位和来源不一致时跳过对账。
- 增量：10 个自然日重叠、分钟失败不影响日线、无效行不写入、导入写入 `data_updates`。
- 周期和指标：周月聚合、已完成周期判定、Prefix Invariance、特征列契约。
- 状态：上涨、下跌、顶部、底部、反弹、反转、冲突证据转状态不明、多周期摘要、状态变化、相对强弱、行业基准、量能指标、主状态和辅助状态。
- 决策：09:45/14:45、未知或未确认结算、市场环境缺失或数据不足、正 T、反 T、可卖不足、现金不足、未来数据、数据不完整、周线冲突、量能不足、相对弱势、`state_as_of`。
- 日内：09:45 和 14:45 截断、缺失/多余 bar 判定、短样本动量不伪造、同时段量比只用完整的前 5 个交易日样本。
- AKQuant：`NextOpen` 成交、T+1、费用、部分成交、拒单记录、14:45 意图不执行、决策追溯列、累计净值、成本占比、盈亏比、状态分组表现、结果适配器、报告文件。
- 插件契约：自定义 `TradePolicy` 通过 `policy_factory` 跑完整回测；Fake 数据源实现 `MarketDataSource`。
- 状态评价：底部命中、顶部未命中、并发维度独立评价、反弹 R5/R6 按下跌评价、反转失败方向、多证券汇总和分证券汇总、缺少后续行情时跳过。
- CLI：analyze、history-step、state-eval、backtest、validate、import-minutes。
- 插件缝：Fake 入口点注册子命令、`plugin_run` 直接分发且不加载行情配置、插件注册失败启动期报错。

## 知乎市场情报插件测试

```bash
.venv/bin/python -m pytest plugins/zhihu_intel/tests
```

结果：52 项通过。覆盖：

- 配置：未知键拒绝、`pi`/`search` 必填、重复创作者、URL 与 id 一致、模式与登录方式校验、路径解析、检索上限。
- 日历：周末与节假日、最近交易日、当日 14:30 时间窗、盘前回退、日历日数。
- 内容：作者 token 映射、非回答/缺时间/缺 URL/未知作者跳过、交接 JSONL 与 manifest 往返、零回答作者计数、去重、发布时间过滤。
- 抓取：额度公式、MediaCrawler 缺失明确失败、抓取结果标准化、vendored 补丁存在性（额度、评论开关、`order_by=created` 与倒序校验、可重放 patch 文件）。
- Pi：命令参数、最小环境（不含 `DEEPSEEK_API_KEY`）、stdout 捕获、非零退出、超时、额外章节拒绝。
- 报告：标题前的说明剥离、四节顺序、缺节/多节/乱序拒绝、文件落盘。
- 邮件：HTML 表格渲染、SMTP 配置完整性、发送失败抛错、临时目录清理。
- CLI：`inspect` 读交接目录、`no-crawl` 必须给 `--input`、完整流程写简报、抓取失败退出 1、配置错误退出 2。
- Skills：四个 Skill 的 frontmatter、引用文件存在、脚本语法、Skill 脚本不读环境变量。

CI 不访问真实知乎、Pi、AKShare 或 DeepSeek。真实抓取需要扫码，真实 Pi 需要安装后运行。

### 真实抓取检查

2026-11-23 运行：

```bash
.venv/bin/python -m ashare.cli zhihu-intel --mode inspect --no-cleanup
```

- 运行 `20261123T235518-d8e652`，退出码 0。
- 时间窗 2026-11-23 14:30 至 23:55，一天。
- 抓取 36 行，标准化 36 条，时间窗内 9 条。
- 6 位作者有回答，单人有 1～3 条。
- 6 位作者 0 条回答。
- 临时目录只有 `crawler_config.json` 和原始 JSONL；没有 DuckDB。

### 知乎真实 E2E

2026-11-23 用单一 YAML、Pi 1.6.0、`deepseek-flash`、`skills/`、AKTools MCP 跑通完整流程：

```bash
.venv/bin/python -m ashare.cli zhihu-intel --mode full --no-email --no-cleanup --print-brief
```

- 运行 `20261123T235634-36e1c4`，状态 `success`。
- 时间窗 2026-11-23 14:30 至 23:56，一天。
- 抓取 36 行，时间窗内 9 条；相关 8 条、不相关 1 条；19 个观点。
- 12 位作者全部出现：6 位有回答，6 位 0 条。
- 观点倾向：看多 11、看空 3、中性 3、无法判断 2。
- 简报四个二级标题，10,479 字节，保存在 `workspace/reports/zhihu/brief_20261123T235634-36e1c4.md`。
- 第四节使用 BaoStock 指数/个股日线、AKShare 美股/港股/涨停池、DeepSeek Search 的政策与公告来源；具体点位均带来源和数据日期。
- 第四节列出信息缺口：美股 11-23 尚未收盘、电池/红利估值口径、恒生 ETF 规模、作者目标价和建仓价位等未证实项。
- 没有创建 DuckDB；`workspace/tmp/zhihu_intel/20261123T235634-36e1c4/` 因 `--no-cleanup` 保留，含 `contents.jsonl`、`manifest.json` 和原始 crawl。
- 程序只检查四个标题，没有做作者/证券代码/价格正则校验；作者覆盖和点位口径由 Pi 自检清单保证。

### 真实扫码登录

2026-11-22 用系统 Google Chrome 146 完成一次真实知乎扫码登录：

```bash
third_party/MediaCrawler/.venv/bin/python scripts/zhihu_login.py
```

- 二维码保存到 `workspace/logs/zhihu_qr.png`，流程完成标记为 `workspace/logs/zhihu_login.done`（内容 `ok`）。
- 日志显示 `Login successful`，随后成功请求一次创作者信息；未抓取回答。
- 登录态写入 `third_party/MediaCrawler/browser_data/zhihu_user_data_dir`，后续抓取复用。
- Playwright 使用 `channel="chrome"` 驱动系统 Chrome，没有下载自带 Chromium。
- 日志中的 CDP 9222 超时来自修改前的登录脚本；登录脚本现已显式关闭 CDP 模式。
- 修改后再次运行同一命令，复用已保存会话，退出码 `0`，未再显示二维码，也未出现 CDP 超时。

## 真实数据更新

```bash
python -m ashare.cli update
```

结果：

```text
status=success，rows=1639
```

各标的本轮请求 2026-10-30 至 2026-11-14，实际返回至 2026-11-13。日线每个标的 11 行，5 分钟每个标的 528 行。

数据库当前覆盖：

```text
000001.SH 1d  2015-01-05 ~ 2026-11-13  2882
000300.SH 1d  2015-01-05 ~ 2026-11-13  2882
512480.SH 1d  2019-06-12 ~ 2026-11-13  1802
515880.SH 1d  2019-09-06 ~ 2026-11-13  1740
562500.SH 1d  2021-12-29 ~ 2026-11-13  1180
512480.SH 5m  2026-01-05 ~ 2026-11-13  9984
515880.SH 5m  2026-01-05 ~ 2026-11-13  9984
562500.SH 5m  2026-01-05 ~ 2026-11-13  9984
```

## 数据检查

```bash
python -m ashare.cli validate
```

结果：

```text
检查完成: 8 个标的/周期，错误 0，警告 0
质量报告: workspace/reports/data_quality/latest.json
```

质量报告状态为 `PASS`，包含每个标的的周期、行数、实际起止日期、错误数、警告数和问题代码。

## 状态分析

```bash
python -m ashare.cli analyze
```

结果：

```text
已保存状态: 18 行
报告: workspace/reports/analysis/analysis_2026-11-14_193929.html
```

状态摘要：

| 标的 | 日线 | 周线 | 月线 | 5 分钟 |
|---|---|---|---|---|
| 000001.SH | 下跌 MEDIUM | 下跌 T3 R6 DOWN/EARLY_CONFIRMED MEDIUM | 上涨 DOWN/WATCH MEDIUM | 无 |
| 000300.SH | 下跌 MEDIUM | 下跌 T4 B1 DOWN/EARLY_CONFIRMED MEDIUM | 状态不明 DOWN/CANDIDATE MEDIUM | 无 |
| 512480.SH | 下跌 R4 UP/CANDIDATE HIGH | 下跌 R6 DOWN/EARLY_CONFIRMED HIGH | 上涨 UP/WATCH HIGH | 下跌 DOWN/EARLY_CONFIRMED HIGH |
| 515880.SH | 下跌 UP/WATCH HIGH | 下跌 B1 R6 UP/FAILED HIGH | 震荡 UP/FAILED HIGH | 下跌 T2 UP/WATCH LOW |
| 562500.SH | 下跌 UP/WATCH HIGH | 下跌 T4 DOWN/CONFIRMED HIGH | 震荡 UP/WATCH MEDIUM | 下跌 HIGH |

指数状态为 `MEDIUM`，原因是市场宽度数据不可用。代码会自动下调 `HIGH`。

2026-11-13 是周五。修复后，已完成的 11-09～11-13 周线进入状态判断；修复前这一周会被无条件丢弃，周线停留在 11-06。

## 历史状态与事后评价

```bash
python -m ashare.cli analyze --history-step 5 --no-report
python -m ashare.cli state-eval --horizons 5,20
```

数据库保存状态 2,010 行，其中包含按 5 根日线间隔生成的历史快照。评价使用 5,165 条信号。五维状态分别评价，反转失败单独计分。`summary.csv` 是全证券汇总，`summary_by_symbol.csv` 保留分证券结果。

部分结果：

| 信号 | 5 日命中率 | 5 日均值 | 20 日命中率 | 20 日均值 |
|---|---|---|---|---|
| T1 | 43.0% | +0.90% | 47.3% | +2.24% |
| T2 | 48.5% | +0.13% | 51.5% | +0.72% |
| T3 | 55.9% | -0.53% | 58.9% | -1.89% |
| T4 | 44.1% | +0.72% | 32.3% | +4.25% |
| B1 | 54.4% | +0.25% | 62.3% | +0.72% |
| B2 | 53.8% | +1.08% | 58.3% | +2.98% |
| B3 | 43.9% | -0.02% | 42.4% | -0.49% |
| B4 | 63.4% | +1.28% | 56.1% | +3.42% |
| B5 | 50.3% | -0.03% | 53.6% | +1.15% |
| R2 | 61.1% | +0.25% | 38.5% | +0.03% |
| R4 | 51.7% | -0.02% | 60.7% | +2.30% |
| R5 | 51.6% | +0.36% | 48.4% | +1.24% |
| R6 | 52.0% | +0.30% | 48.3% | +0.54% |
| UP 反转 | 53.0% | +0.22% | 51.3% | +1.08% |
| DOWN 反转 | 50.5% | +0.01% | 50.8% | +0.09% |
| UP 反转失败 | 53.9% | +0.22% | 46.3% | +0.67% |
| DOWN 反转失败 | 60.9% | +1.41% | 52.2% | +2.31% |

观察：

- T3 在 20 日的方向命中率为 58.9%，平均收益 -1.89%，方向逻辑有效。
- T4 在 20 日命中率只有 32.3%，平均收益 +4.25%。本样本中 T4 之后市场常常反弹。
- B1、B2、B4 的 20 日命中率约 56%～62%。B3 只有 42.4%，底部构筑规则仍需校准。
- 反转方向在 20 日接近 50%，没有明显优势；反转失败样本的方向也不稳定。
- R5 和 R6 按下跌评价后，20 日命中率分别为 48.4% 和 48.3%，没有明显下行优势。把 R6 作为反 T 新开仓条件的试验同样失败，见 EXP-004。
- 样本约 10 年，足以发现明显方向问题，不足以证明策略有效。

## 5 分钟 T 回测

```bash
python -m ashare.cli backtest \
    --symbol 512480.SH \
    --timeframe 5m \
    --start 2026-01-05 \
    --end 2026-11-13 \
    --output-dir workspace/reports/backtests/refactor_512480_5m
```

结果：

| 指标 | 值 |
|---|---|
| 总收益 | -0.9601% |
| 最大回撤 | 2.4950% |
| 胜率 | 59.18% |
| Profit Factor | 0.7088 |
| 盈亏比 | 0.474 |
| 总手续费 | 265.00 |
| 已平仓交易 | 49 |
| 成交笔数 | 53 |
| 决策次数 | 440 |
| 拒单次数 | 0 |

执行与意图分布：

```text
BUY    执行 21，未执行（14:45 意图）15
SELL   执行 5，未执行（14:45 意图）12
CLOSE  执行 26
NO_TRADE 361
```

回测中 `relative_strength_20d` 有 207 个不同取值，说明相对强弱按每个决策时点截断，不再固定为最后一个值。

## 日线基线回测

```bash
python -m ashare.cli backtest \
    --symbol 512480.SH \
    --timeframe 1d \
    --start 2023-01-01 \
    --end 2026-11-13 \
    --output-dir workspace/reports/backtests/refactor_512480_1d
```

结果：

| 指标 | 值 |
|---|---|
| 总收益 | -10.6304% |
| 最大回撤 | 55.2609% |
| 胜率 | 22.22% |
| Profit Factor | 0.8161 |
| 总手续费 | 521.38 |
| 已平仓交易 | 18 |
| 成交笔数 | 36 |
| 决策次数 | 935 |
| 拒单次数 | 0 |

状态分组表现按 `market_trend` 和标的状态输出，写入 `state_performance.csv`。

## 结果文件

每个回测目录包含：

```text
metadata.json
metrics.json
orders.csv
trades.csv
executions.csv
decisions.csv
equity_curve.csv
state_performance.csv
report.html
```

`decisions.csv` 包含 `data_cutoff`、`state_as_of`、`executed`、`order_id`、`weekly_trend`、`relative_strength_20d`、`volume_ratio_same_time` 和 `risk_checks`。

`metadata.json` 保存代码、周期、区间、费用、成交假设、T+1、交易日数量、规则版本和警告。相同代码、配置和 DuckDB 数据可以复现。

## 未运行的验证

- 连续 10 个交易日 cron 更新。
- 跨月、跨季度的长期状态稳定性观察。
- 更多股票样本的状态规则校准。
- 指数、ETF、个股分类别阈值校准。
- 信号提前量和滞后量标注。
- 市场宽度和隔夜纳指接入后的联合判断。
- 参数敏感性和 PBO/DSR。
