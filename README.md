# PipQuant / ashare-lite

A 股全周期量化研究与交易决策辅助工具。系统识别指数、ETF 和自选股在月线、周线、日线、5 分钟线上的趋势、顶部、底部、反弹和反转状态，并用 AKQuant 做模拟回测。

系统只做研究和模拟，不连接实盘账户，不自动下单。

## 能做什么

- 采集上证指数、沪深 300、三只行业 ETF 和最多 20 只自选股的日线。
- 采集 ETF 和自选股的 5 分钟线，并记录数据源实际覆盖区间。
- 按统一框架输出五个状态维度：趋势、顶部 T1～T4、底部 B1～B5、反弹 R1～R6、反转方向与确认程度。
- 月线、周线、日线、5 分钟线分别判断，不合并成单一标签。
- 在 09:45 和 14:45 评估正 T、反 T 或不交易。
- 用 AKQuant 模拟成交、费用、滑点、T+1 和部分成交。
- 对历史状态做事后评价，顶部、底部、反弹和反转分别输出命中率、前瞻收益和有利/不利波动。
- 行情源和交易策略有可注入接口，便于后续扩展。
- 知乎市场情报插件：抓取指定创作者回答，由 Pi 结合 BaoStock、AKShare 和联网检索生成只汇总、不推演的四节盘前简报。
- 数据校验自动生成质量报告。
- 生成本地 HTML、CSV、JSON 报告。

## 快速开始

建议 Ubuntu 22.04 或 24.04，Python 3.10 以上。

```bash
cd /path/to/PipQuant

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

首次采集：

```bash
python -m ashare.cli update --daily-only
python -m ashare.cli update --minute-only
python -m ashare.cli validate
python -m ashare.cli analyze
```

运行回测：

```bash
python -m ashare.cli backtest \
    --symbol 512480.SH \
    --timeframe 5m \
    --start 2026-01-05 \
    --end 2026-11-13
```

## 知乎市场情报插件

插件是独立限界上下文：Python 负责抓取、时间窗、交接、Pi 调用和落盘；Pi 加载仓库根 `skills/`，完成筛选、观点提取、三轮查证、四节简报和自检。插件不写行情库，也没有 DuckDB。

```bash
# 一次性安装（抓取环境需要系统 Google Chrome）
.venv/bin/pip install -e plugins/zhihu_intel
scripts/setup_zhihu_crawler.sh
scripts/setup_zhihu_agent.sh
# 在 workspace/config/zhihu_intel.yaml 填写 pi.api_key

# 首次扫码登录，二维码保存到 workspace/logs/zhihu_qr.png
third_party/MediaCrawler/.venv/bin/python scripts/zhihu_login.py

# 只抓取，检查时间窗和作者覆盖
.venv/bin/python -m ashare.cli zhihu-intel --mode inspect

# 盘前全流程
.venv/bin/python -m ashare.cli zhihu-intel --mode full
```

简报只有四节：总体统计、逐人汇总、主题与观点统计、必要事实与信息缺口。具体点位/价格只允许出现在第四节，且必须有来源和数据日期；不写证券代码、目标价、预测或买卖点。配置和密钥都在 `workspace/config/zhihu_intel.yaml`，插件不读环境变量。安装、密钥、定时任务和排错见 `plugins/zhihu_intel/README.md` 和 `plugins/zhihu_intel/docs/operations.md`。

第三方补丁规则见 `patches/README.md`。

## 配置

运行配置只在本地保留，不随仓库分发。两份文件：

- `workspace/config/universe.yaml`：证券池、资产类型、结算规则、结算确认、最小交易单位、是否采集分钟线。
- `workspace/config/settings.yaml`：数据起点、增量重叠天数、状态参数、费用、回测参数。

ETF 必须显式配置 `settlement_mode` 和 `settlement_confirmed: true`。本项目三只境内股票 ETF 按 T+1 配置，配置中写明“用户已确认”。不同基金或券商规则可能不同，修改 `workspace/config/universe.yaml` 即可，不要把 T+1 写死在代码里。

自选股上限默认 20 只。需求文档有一处写 30 只，本版按 20 只配置；修改 `data.max_watchlist` 即可调整。

## 常用命令

```bash
# 行情更新
python -m ashare.cli update
python -m ashare.cli update --daily-only
python -m ashare.cli update --minute-only
python -m ashare.cli update --symbols 512480.SH,515880.SH

# 数据检查
python -m ashare.cli validate
python -m ashare.cli validate --symbol 512480.SH --timeframe 5m

# 状态分析
python -m ashare.cli analyze
python -m ashare.cli analyze --as-of 2026-11-13
python -m ashare.cli analyze --no-save --no-report

# 生成历史状态快照并做事后评价
python -m ashare.cli analyze --history-step 5 --no-report
python -m ashare.cli state-eval --horizons 5,20

# 回测
python -m ashare.cli backtest --symbol 512480.SH --timeframe 5m --start 2026-06-01
python -m ashare.cli backtest --symbol 512480.SH --timeframe 1d --start 2023-01-01

# CNEquity/TDX 分钟文件补充导入
python -m ashare.cli import-minutes \
    --file /path/to/minutes.csv \
    --symbol 512480.SH \
    --volume-unit shares
```

`import-minutes` 的 `--volume-unit` 必须显式给出，可选 `shares`、`lots`、`source_unit`。

报告位置：

- 状态报告：`workspace/reports/analysis/analysis_YYYY-MM-DD_HHMMSS.html`
- 回测结果：`workspace/reports/backtests/<时间>_<代码>_<周期>/`
- 状态评价：`workspace/reports/state_eval/detail.csv`、`summary.csv`（全证券汇总）、`summary_by_symbol.csv`、`summary.json`、`summary_by_symbol.json`
- 数据质量：`workspace/reports/data_quality/latest.json`
- 研究记录（本地，不提交）：`workspace/research/experiment_log.csv`、`workspace/research/notes/`
- 日志：`workspace/logs/ashare.log`

## 正确性约定

- 全部时间使用 `Asia/Shanghai` 本地时间，数据库保存不带时区的 `TIMESTAMP`。所有“现在”由 `timeutils.now_local()` 生成，不依赖主机时区。
- 日线 `bar_time` 固定为交易日 15:00。5 分钟线的 `bar_time` 是 K 线结束时刻，首根 09:35，末根 15:00。
- 日线保存原始价格。股票复权因子取 BaoStock 后复权收盘价与原始收盘价的逐日比例，技术分析使用连续复权序列；回测成交使用原始价格。
- BaoStock 不提供指数 5 分钟线，指数只做日线、周线、月线判断。
- BaoStock 和 CNEquity 的成交量单位不同。BaoStock 适配层统一记为 `shares`；导入 CNEquity 文件时必须显式指定 `volume_unit`。单位或来源不一致时不做分钟/日线成交量对账。
- 增量更新向前重叠 10 个自然日，主键 upsert，不会产生重复 K 线。
- 数据更新表保存请求区间和实际返回区间。请求 2015 年不代表数据源真的从 2015 年返回。
- 回测默认 `NextOpen`：09:45 形成的信号在 09:50 开盘成交，14:45 的信号在 14:50 开盘成交。信号 bar 不用于同一根 bar 的成交。
- 14:45 会评估交易意图并写入 `decisions.csv`，但不开新 T。原因是 14:45 之后没有当日平仓窗口。已有 T 仓在 14:45 平掉。
- AKQuant 0.3.75 的 `t_plus_one` 是运行级开关。V1 一次回测只跑一个证券。
- 股票印花税在 2023-08-28 前后不同。完全早于该日期或跨越该日期的股票回测默认拒绝，除非显式允许单一费率近似。
- 市场宽度和隔夜纳指没有免费可靠来源，报告中标记为 `UNAVAILABLE`。指数状态因此把 `HIGH` 置信下调为 `MEDIUM`，不会假装拥有全市场宽度。
- 决策还会参考周线趋势、相对基准 20 日强弱和同时段量比。这些是过滤条件，不是新的买卖信号。

## 目录

```text
PipQuant/
├── AGENTS.md               # Agent 工作规范
├── CLAUDE.md               # 指向 AGENTS.md
├── src/ashare/             # 核心包
│   ├── shared/             # 配置、时间、交易时段
│   ├── storage/            # DuckDB 与状态映射
│   ├── market_data/        # 行情采集与质量
│   ├── analysis/           # 状态分析 + 事后评价
│   ├── decision.py         # T 决策
│   ├── backtest/           # AKQuant 回测
│   ├── report.py           # HTML / CSV / JSON
│   └── cli.py              # 应用入口
├── plugins/zhihu_intel/    # 知乎市场情报插件（独立配置、测试和简报）
├── skills/                 # Pi 项目级 Skill：知乎总控、MediaCrawler、BaoStock、AKShare
├── .pi/mcp.json            # Pi 的 AKTools MCP 配置（无密钥）
├── patches/                # 第三方源码的可重放补丁和规则
├── third_party/            # 固定版本的 MediaCrawler 及补丁说明
├── tests/                  # 单元测试、集成测试和 fixtures
├── scripts/                # cron、抓取环境和 Pi 依赖脚本
├── docs/                   # 架构、需求基线、规则、运维、测试、交接
├── workspace/              # 本地目录，整目录不提交
│   ├── config/             # universe / settings / zhihu_intel
│   ├── data/               # market.duckdb
│   ├── logs/
│   ├── reports/
│   ├── research/
│   └── tmp/
├── requirements.txt
├── pyproject.toml
└── README.md
```

## 测试

```bash
.venv/bin/python -m pytest
```

当前结果：160 项测试通过，其中插件 52 项。核心覆盖配置校验、DuckDB upsert、BaoStock 标准化、增量更新、数据质量、复权因子、成交量单位、周月聚合、已完成周期判定、Prefix Invariance、五维状态、状态变化、主状态和辅助状态、相对强弱、T 决策上下文、市场环境数据不足拦截、AKQuant 成交时序、T+1、费用、部分成交、状态评价、反弹方向、CLI、报告、结果适配器、策略插件契约和特征列契约。插件覆盖 YAML 校验、交易日历与时间窗、交接 JSONL/manifest、MediaCrawler 额度/评论/顺序补丁、Pi 命令与最小环境、四节标题检查、邮件与清理、CLI 模式、Skill frontmatter 和脚本语法，以及核心的插件发现与分发。

`tests/test_golden.py` 用固定 6 根 5 分钟 K 线验证成交价、最低佣金、净收益和期末权益。期望值是手算得到的，不随实现变化。

## 真实数据验证

本机在 2026-11-14 完成了一次真实数据回归：

- 增量更新写入 1,639 行。日线实际覆盖到 2026-11-13；5 分钟仍从 2026-01-05 开始。
- 数据检查 8 个标的/周期，0 错误，0 警告。
- 状态分析保存 18 行当前多周期状态，并生成 HTML 报告。
- 历史状态评价：5,165 条信号，覆盖 T1～T4、B1～B5、R1～R6 和向上/向下反转。
- 512480.SH 5 分钟 T 回测：440 次决策，49 笔已平仓交易，0 拒单，收益 -0.96%，PF 0.709。
- 512480.SH 日线基线回测：935 次决策，18 笔已平仓交易，0 拒单，收益 -10.63%。
- 知乎插件完整 E2E `20261123T235634-36e1c4`：时间窗 2026-11-23 14:30 至 23:56；抓取 36 行，窗口内 9 条，相关 8 条、不相关 1 条，19 个观点；四节简报 10,479 字节；12 位作者全部出现；使用 BaoStock、AKShare MCP 和 DeepSeek Search；没有创建 DuckDB。
- 实验记录保存在本地 `workspace/research/`，不随仓库分发。

详细结果见 `docs/testing/test-results.md` 和 `docs/handoff.md`。

## 已知限制

- 状态规则是初始研究规则，阈值尚未用大样本校准。它们能解释，也不等于已验证的胜率。
- 知乎简报的程序只校验四个标题；作者覆盖、来源、点位口径和“不推演”由 Pi 自检清单与人工抽查保证。具体点位/价格只允许在第四节出现，且必须有来源和数据日期。
- 通用插件注册表未实现。当前只保留三个真实扩展缝，等第二个 Agent 能力出现再增加入口点发现。
- 状态评价只做前瞻收益和命中率，不做精确的提前量/滞后量标注。提前量需要可靠的反事实标注，当前没有。
- 免费市场宽度和隔夜纳指数据未接入，相关判断标记为不可用。
- BaoStock 不提供 ETF 复权因子。ETF 技术分析使用原始价格，并在风险中明确提示。
- 5 分钟历史受数据源限制。本机只有约 10 个月，系统按实际覆盖保存。
- 早于或跨越 2023-08-28 的股票回测不能自动切换印花税率。
- 5 分钟回测在 09:45 开 T，14:45 只评估意图并平掉已有 T，不新开隔夜 T。
- CNEquity 只提供文件导入接口，不自动安装或调用其回填流程。
- 没有连续 10 个交易日的 cron 运行记录。脚本已提供，需要在实际服务器上观察。
- 不做全市场采集、Tick、高频、机器学习、Web 前端和实盘下单。

## 文档

- `docs/design/architecture.md`：模块边界、依赖方向和设计自评。
- `docs/design/domain.md`：领域语言和状态不变量。
- `docs/design/extensions.md`：行情源、交易策略和 Agent 能力的扩展契约。
- `docs/data/market-data.md`：数据源、复权、单位、覆盖范围和校验。
- `docs/rules/state-rules.md`：五维状态规则和置信等级。
- `docs/ops/operations.md`：部署、cron、日志和排错。
- `docs/testing/test-results.md`：测试与真实数据结果。
- `docs/decisions.md`：需求冲突和工程取舍。
- `docs/rules/backtest-rules.md`：成交、费用、限制和回测偏差检查。
- `docs/ops/status.md`：P0～P6 完成情况。
- `docs/handoff.md`：交接说明、当前状态和下一步。
- `AGENTS.md`：Agent 开始工作和提交前必须遵守的规则。

## 免责声明

本项目用于研究和教学。历史回测不代表未来收益。任何交易决策和风险由使用者承担。
