# 架构说明

## 一条链路

```text
BaoStock / CNEquity 文件
        │
        ▼
market_data 包：取数、标准化、质量检查、增量更新
        │
        ▼
storage/：DuckDB 的 bars / data_updates / analysis_states
        │
        ▼
analysis 包：周月聚合、指标、五维状态、日内特征
        │
        ▼
decision.py：09:45 / 14:45 的正 T、反 T 或不交易
        │
        ▼
backtest 包：策略、AKQuant 适配、费用、T+1、结果
        │
        ▼
report.py：HTML / CSV / JSON
        │
        ▼
cli.py：命令入口和调用顺序
```

整个系统在一个 Python 进程里运行。cron 只负责触发 CLI。DuckDB 是本地文件，不是数据库服务。

本地运行物统一放在 `workspace/`，整个目录不进入 Git：

```text
workspace/
├── config/     # universe.yaml、settings.yaml、zhihu_intel.yaml
├── data/       # market.duckdb
├── logs/
├── reports/
├── research/
└── tmp/        # 插件交接和临时文件
```

源码、测试、文档、Skill、补丁和 vendored 源码留在仓库内；运行数据、配置和研究资料只在本地。`tests/fixtures` 是测试数据，属于源码。

## 限界上下文

| 上下文 | 包或模块 | 负责 | 不负责 |
|---|---|---|---|
| 配置 | `shared/config.py` | YAML、证券池、费用、回测默认值 | 行情和状态 |
| 行情 | `market_data/` | 取数、标准化、质量、增量、来源记录 | 指标和状态 |
| 存储 | `storage/` | 三张表的读写和状态映射 | 业务规则 |
| 分析 | `analysis/` | 周期聚合、指标、五维状态、日内特征 | 数据库和订单 |
| 决策 | `decision.py` | 交易意图、风险过滤、仓位预算 | 成交和记账 |
| 回测 | `backtest/` | 策略、订单、费用、T+1、结果 | 重新计算状态规则 |
| 评价 | `analysis/evaluation.py` | 用事后数据评价历史状态 | 回写状态 |
| 报告 | `report.py` | 展示结果 | 重新计算策略 |
| 能力插件 | `plugins/<name>/` | 独立 Agent 能力（知乎情报已实现） | 修改核心行情和状态 |

`shared/` 是共享内核：配置、时间和交易时段知识。`storage/` 是持久化适配层：DuckDB 和状态记录映射。两者都不包含交易判断。

## 模块职责

| 模块 | 一句话职责 | 对外主要接口 |
|---|---|---|
| `shared/` | 配置、时间和交易时段的共享内核 | `load_config`、`normalize_symbol`、`now_local`、`SESSION_WINDOWS` |
| `storage/` | DuckDB 和状态记录映射 | `upsert_bars`、`load_bars`、`state_to_record` |
| `analysis/` | 从日线计算多周期五维状态并做事后评价 | `analyze_symbol`、`analyze_daily_state`、`analyze_weekly_state`、`analyze_daily_history`、`compute_intraday_features`、`evaluate_state_signals` |
| `market_data/` | 从数据源取数并保证 bar 口径 | `update_market_data`、`validate_bars`、`import_minutes_file`、`MarketDataSource` |
| `backtest/` | 用一个策略跑 AKQuant 并保存结果 | `run_backtest`、`TradePolicy`、`BrokerPort`、`BarEvent`、`TradeEvent`、`OrderEvent`、`BacktestDeps` |
| `decision.py` | 只回答“正 T、反 T 还是不做” | `evaluate_t_decision`、`position_budget` |
| `storage/store.py` | DuckDB 三张表的读写 | `upsert_bars`、`load_bars`、状态读写 |
| `storage/state_record.py` | 状态对象与表/报告字段的唯一映射 | `state_to_record`、`state_from_record`、`state_to_document` |
| `analysis/evaluation.py` | 评价每个状态维度的后续表现 | `evaluate_state_signals` |
| `report.py` | 只展示结果，不重算策略 | `generate_analysis_report`、`generate_backtest_report` |
| `cli.py` | 组织调用顺序和命令行参数 | `main` |

包内部文件：

```text
shared/
├── config.py         # YAML、证券池、费用、回测默认值
├── timeutils.py      # 上海时间和日期边界
└── sessions.py       # 5 分钟交易时段标签

storage/
├── store.py          # DuckDB 三张表
└── state_record.py   # 状态对象与表/报告字段映射

analysis/
├── constants.py      # 趋势、阶段、置信词表
├── selection.py      # as_of 截断规则
├── timeframes.py     # 日线到周/月
├── features.py       # 指标
├── classifiers.py    # 五个维度
├── state.py          # 状态结果、冲突、周期摘要
├── intraday.py       # 5 分钟日内特征
├── relative.py       # 相对强弱
├── evaluation.py     # 历史状态的事后评价
└── pipeline.py       # 对外分析入口

market_data/
├── types.py          # 数据契约和 MarketDataSource ABC
├── normalize.py      # BaoStock 响应标准化
├── baostock.py       # BaoStock 适配器
├── quality.py        # 质量检查和对账
├── update.py         # 增量更新编排
└── importer.py       # CNEquity 文件导入

backtest/
├── types.py          # BacktestSettings / Summary / Deps
├── broker.py         # BrokerPort 和 Bar/Trade/Order 事件
├── policy.py         # TradePolicy ABC
├── policies.py       # T 策略、日线基线
├── strategy.py       # AKQuant 回调适配器
├── results.py        # AKQuant 结果适配器
├── metrics.py        # 盈亏比、状态分组
├── artifacts.py      # metadata 和结果文件
└── runner.py         # 数据装配和回测入口
```

依赖方向保持单向：

```text
cli.py
 ├── market_data ── storage ── shared
 ├── analysis ───── shared
 ├── decision ───── shared
 ├── backtest ───── storage ── shared
 ├── report ─────── storage ── shared
 └── shared
```

`shared/` 不反向依赖任何业务上下文。`storage/` 依赖 `shared/`，不依赖 `analysis/` 的运行时对象；状态映射只在函数内部延迟导入 `StateResult`。`market_data/` 通过 `storage/` 持久化，`backtest/` 只从 `storage/` 读行情。

`analysis` 接收 DataFrame，不访问数据库。`decision` 不访问数据库，也不调用 AKQuant。`backtest/strategy.py` 是唯一把 AKQuant 回调翻译成内部事件的地方，`backtest/results.py` 是唯一读取 AKQuant 回测结果对象的地方。报告由 CLI 在回测结束后生成，`backtest` 不依赖 `report`。

## 扩展缝

系统只有三个扩展点，详细契约见 `docs/design/extensions.md`。

| 扩展点 | 接口 | 注入方式 |
|---|---|---|
| 行情源 | `MarketDataSource` ABC | `update_market_data(source=...)` |
| 交易策略 | `TradePolicy` ABC + `BrokerPort` | `run_backtest(policy_factory=...)` |
| Agent 能力 | `plugins/<name>/` + `ashare.plugins` 入口点 | `register(subparsers)` 注册自己的子命令 |

没有通用插件注册表。当前只有两个真实数据源适配器（BaoStock、测试 Fake）和两个真实策略（T、日线基线）。插件用 `importlib.metadata` 入口点发现，核心 `cli.py` 延迟加载：插件命令不读取行情配置，也不初始化行情库。

第一个插件是 `plugins/zhihu_intel/`（知乎市场情报）。它有自己的 YAML、Pi Skill、日志和简报目录，不写 `bars` 和 `analysis_states`；语义研究由 Pi 加载仓库根 `skills/` 完成。第三方抓取器固定在 `third_party/MediaCrawler`。详见 `plugins/zhihu_intel/docs/architecture.md`。

## 回测状态机

`TTradePolicy` 只维护少量状态：

```text
底仓：每个交易日开始时的持仓
待平 T 仓：`_PendingT`，模式、订单号、状态时间、已成交数量
开工时点：decision_times[0]
平仓时点：decision_times[-1]
```

时序：

1. 第一个 5 分钟 bar 建立底仓，标签 `BASE_SEED`。
2. 底仓建立当天不做 T。
3. 开工时点评估并开 T，成交发生在下一根 bar 开盘。
4. 平仓时点先平当日 T，再评估一次交易意图，只记录不执行。
5. 未平 T 仓按净持仓过夜，并写警告。
6. 持仓数量以 AKQuant 成交回调为准。

`AkQuantStrategy` 把 AKQuant 的 Bar/Trade/Order 翻译成 `BarEvent`、`TradeEvent`、`OrderEvent` 和 `OrderStatus`。策略代码不读取 AKQuant 对象，也不使用动态 `_pql_*` 属性。`adapt_result` 再把 AKQuant 的 `orders_df`、`trades_df`、`executions_df`、`equity_curve`、`metrics_df` 翻译成项目自己的 DataFrame 和指标字典，runner 之后不再接触引擎字段名。

决策上下文：

- 周线趋势：已完成周线。
- 相对基准 20 日强弱：优先行业 ETF，其次市场指数，并按 `as_of` 截断。
- 同时段量比：前 5 个交易日同时段均量。

这些只做过滤，不单独生成信号。过滤规则见 `docs/rules/state-rules.md`。

## 状态评价

`analysis/evaluation.py` 对每个状态维度分别评价，不再只取第一个非空维度。反弹 R1～R4 按上涨评价，R5 衰竭和 R6 失败按下跌评价。反转失败单独计分：向上反转失败按原下跌趋势评价，向下反转失败按原上涨趋势评价。

评价使用信号之后的数据，计算前瞻收益、命中率、有利/不利波动和到极值的 bar 数。不把结果写回状态，也不参与未来判断。CLI 输出 `summary.csv` 为全证券汇总，`summary_by_symbol.csv` 保留分证券结果。

## 设计自评

按 `software-design-philosophy` 的八项快速诊断，自评 9/10。

- 每个包能用一句话说明职责。
- 包根接口远小于实现，内部模块可以替换。
- 实现变化不需要修改调用方。
- 包和模块都有接口注释，说明承诺和边界。
- 设计讨论已进入代码评审。
- 每个模块隐藏一个具体决策：as_of 截断、列名映射、成交翻译、费用、结果文件。
- 新读者可以从包根和本文档理解边界。
- 本轮重构投入了约 20% 的设计时间。

未完全满足的一项：`BacktestDeps` 携带可变 DataFrame，`AppConfig` 内部仍有可变 dict。它们不是接口泄漏，但还不是完全不可变的值对象。要达到 10/10，应在确认无性能代价后冻结这两处。

按 `domain-driven-design` 的要求，领域语言保持一致。`Instrument`、`StateResult`、`TradeDecision`、`PositionSnapshot`、`DecisionContext` 是值对象。系统没有 Aggregate 和 Repository，因为核心复杂度在计算和市场规则，不在对象生命周期。行情和状态历史由 `storage/store.py` 直接持久化。
