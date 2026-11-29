# 工程取舍

三份文档存在少量冲突，或没有给出可以直接编码的数值。以下记录本版的取舍。需求本身没有被改写。

## 自选股上限 20 还是 30

`需求.md` 多数位置写最多 20 只，数据范围一处写最多 30 只。`框架.md` 写 20 只。

本版默认 20 只，放在 `settings.yaml` 的 `data.max_watchlist`。修改配置即可调整，不改代码。

## 指数 5 分钟线

`需求.md` 要求支持指数 5 分钟分析。`框架.md` 明确 BaoStock 不支持指数分钟线。

本版不虚构指数 5 分钟状态。指数只做日线、周线、月线。报告中 5 分钟显示“无”。

## ETF 代码和结算规则

`框架.md` 给出默认代码：

- 512480.SH 半导体 ETF
- 515880.SH 通信 ETF
- 562500.SH 机器人 ETF

三只都是境内股票 ETF。本版在 `universe.yaml` 中按 T+1 显式配置，并写明“如基金规则不同请修改”。代码不统一假设所有 ETF 都是 T+1。

## AKQuant 的 T+1 是运行级开关

AKQuant 0.3.75 的 `t_plus_one` 不是逐证券配置。

本版一次回测只跑一个证券。多个结算规则相同的标的可以分别回测。不在 AKQuant 外再造库存引擎。

## 印花税跨日期

股票印花税在 2023-08-28 由 0.1% 调整为 0.05%。AKQuant 0.3.75 的印花税率是运行级参数。

本版默认拒绝跨越该日期的股票回测。需要近似结果时，显式传入 `--allow-single-stamp-rate`，并在 metadata 中记录警告。

ETF 不收股票印花税和过户费，不受此限制。

## 5 分钟请求起点与实际覆盖

文档要求首次请求从 2015 年开始，同时明确请求起点不等于实际覆盖起点。

本版继续请求 2015 年。`data_updates` 记录实际返回区间。本机 BaoStock 实际只返回 2026-01-05 以后的数据。

## 14:45 的 T 决策

需求规定 09:45 和 14:45 形成决策。

纯决策函数 `evaluate_t_decision` 在两个时点都支持正 T 和反 T。回测策略的执行规则是：

- 09:45 评估并执行开仓。
- 14:45 先平掉当日已有 T 仓。
- 平仓后继续评估一次交易意图，写入 `decisions.csv`，`executed=false`，原因列写明“14:45 无当日平仓窗口，仅记录交易意图，不执行”。
- 14:45 不新开隔夜 T。

这样保留了需求要求的 14:45 决策，也不伪造一个当日无法完成的交易。

## ETF 结算规则确认

设计文档要求 ETF 的 T+0/T+1 未确认前不做 T。

本版在 `universe.yaml` 增加 `settlement_confirmed`。ETF 必须同时配置 `settlement_mode` 和 `settlement_confirmed: true`，否则配置加载失败；即使加载成功，未确认的 ETF 也不会产生 T 决策或运行 T 回测。

三只默认 ETF 都是境内股票型 ETF，二级市场按 T+1。配置文件中的注释写明“用户已确认”。如果实际基金或券商规则不同，修改配置即可。

## 市场宽度和隔夜纳指

需求要求参考市场宽度和隔夜纳指，但没有锁定免费可靠来源。

本版不建设市场宽度服务。`AnalysisResult.market_width` 和 `overnight_environment` 固定为 `UNAVAILABLE`。报告明确提示，不默认风险过滤通过。

## ETF 复权因子

BaoStock 不返回三只 ETF 的复权因子。

本版对 ETF 使用原始价格做技术分析，并在状态风险中提示。指数不需要复权。

股票复权因子取“后复权收盘价 / 原始收盘价”的逐日比例，不使用 `backAdjustFactor` 事件表。原因是事件表无法可靠给出首次除权日之前的因子。实测 600519 在首次除权日前后比例从 5.432624 变为 6.081667，逐日比例能直接反映变化。个股复权数据请求失败时，更新任务记为失败，不用 1.0 静默混用。

## AKQuant 锁定 0.3.75

上游有更新版本。`框架.md` 明确锁定 0.3.75。

本版不自动升级。升级需要单独评估 API、成交语义和费用模型。

## AKQuant 参数写法

- `broker_profile` 是 `run_backtest` 的参数，不是可导入的类。本版不依赖它，直接传入佣金、印花税、过户费、最低佣金和滑点。
- 全局滑点传入 `{"type": "percent", "value": 0.0005}`，避免 AKQuant 对裸数字的弃用警告。
- `sessions` 用 `{"512480": [("09:30","11:30","continuous"),("13:00","15:00","continuous")]}` 明确 5 分钟交易时段。
- `trading_calendar` 从日线实际交易日生成，不用工作日推算。

## CNEquity 只做可选补充

`框架.md` 建议先不安装 CNEquity，只在 BaoStock 分钟不足时使用。

本版实现 CSV/Parquet 文件导入，不自动安装、不调用 CNEquity 回填流程。这样避免猜测外部包的磁盘格式，也不让第二套数据平台进入主链路。

## 日线回测策略

设计文档要求验证日线到 AKQuant 的链路，但没有指定日线策略。

本版提供一个日线状态跟随基线：上涨、B4/B5 或向上反转确认时做多；下跌、T3/T4 或向下反转确认时平仓。它用于验证链路，不是最终策略。5 分钟 T 回测才是交易研究的重点。

## 指标周期不做配置项

`settings.yaml` 中删除了 `sma_short`、`sma_long`、`rsi_period`、`atr_period` 和 `rsi_overbought`。这些值如果可配置，但分类器仍然读取固定列名 `sma20`、`sma60`、`rsi14`，就会出现改配置后 KeyError 或 RSI 静默失效。

本版把 MA20、MA60、RSI14、ATR14 固定为规则常量。要改变指标周期，需要同时修改特征列名和分类规则版本，属于一次正式规则变更。

`min_bars` 仍然可配置。配置层接受 `monthly`、`weekly`、`daily` 别名，内部统一成 `1M`、`1w`、`1d`。

## 状态评价的实现范围

需求要求评价顶部、底部、反弹和反转的有效性，包括提前量和滞后量。

本版实现前瞻收益、命中率、有利/不利波动和到极值的 bar 数。没有实现精确的提前量和滞后量，因为没有可靠的反事实标注。用事后最低点回填会违反“不用未来信息改善历史识别”的边界。

## 状态到仓位的映射

日线基线回测把状态映射为仓位上限：

- 顶部风险或下跌趋势：20%。
- B3：40%。
- B4/B5 或向上反转确认：70%。
- 上涨趋势：90%。
- 其他：50%。

这是风险上限，不是收益预测。需求要求支持“不同市场状态对应不同仓位风险约束”，本版用这一条最小规则满足，不建设完整仓位管理子系统。

## 仓库维护只做高性价比项

参考普通 Agent 维护量化仓库的建议，本版只吸收可检查、成本低的项：

- `AGENTS.md`：Agent 工作规范、量化规则、验证和文档同步要求。
- `CLAUDE.md`：用一行导入 `AGENTS.md`，避免两份规则漂移。
- `docs/rules/backtest-rules.md`：把成交、费用、限制和偏差检查集中到一页。
- 本地 `workspace/research/experiment_log.csv` 和 `workspace/research/notes/`：保留假设、参数、结果和失败实验，不提交。
- `validate` 自动写 `workspace/reports/data_quality/latest.json`。
- `tests/test_golden.py`：固定 6 根 K 线，手算成交价、费用和权益。
- `pyproject.toml`、`requirements.txt`、ruff、pytest 保持现状。

没有引入：

- DVC 和实验平台。当前数据规模和实验数量用 CSV、Markdown、回测目录足够。
- 依赖锁文件。用户明确不需要；`requirements.txt` 已锁定主要框架。
- 数据指纹。用户明确不需要；回测目录和 metadata 保留配置与结果。
- OpenTelemetry、多 Agent 评审平台、自动 Repository Map、技术债自动治理。
- 完整 CI/CD。本地 ruff 和 pytest 已覆盖当前需求。

这样处理的原则是：先把研究过程记录下来，把关键规则写成可检查的测试和文档，不为了维护仓库而建设比研究本身更复杂的系统。

## 按限界上下文拆包

原设计建议先保持少数模块，等复杂后再拆。`analysis.py`、`market_data.py`、`backtest.py` 已分别接近或超过 900 行，继续单文件会放大认知负担。

本版按限界上下文拆为包：

- `analysis/`：常量、as_of 截断、周期、指标、分类器、状态、日内、相对强弱、编排。
- `market_data/`：契约、标准化、BaoStock 适配、质量、更新、导入。
- `backtest/`：值对象、Broker 端口、策略接口、具体策略、AKQuant 适配、指标、产物、运行器。

包根保留原导入接口，调用方不需要知道内部文件。拆分后测试仍全部通过。

## 三个扩展缝，没有通用插件注册表

用户要求为后续策略和数据源插件留接口。本版只保留三个真实扩展点：

- `MarketDataSource` ABC：BaoStock 和测试 Fake 两个实现。
- `TradePolicy` ABC + `BrokerPort`：T 策略和日线基线两个实现。
- Agent 能力：独立 `capabilities/<name>/` 包，自己的 CLI 子命令。

不实现通用注册表、动态加载和生命周期管理。现在只有两个真实适配器和一个潜在 Agent 能力，通用注册表会增加配置、版本和失败隔离成本。等第二个 Agent 能力出现，再加 `importlib.metadata` 入口点发现。

新增的 `BacktestDeps`、`BarEvent`、`TradeEvent`、`OrderEvent`、`PositionSnapshot`、`DecisionContext` 都是显式值对象。删除了动态 `_pql_*` 属性、闭包注册表和 AKQuant 回调上的 `getattr`。

## 回测配置只解析一次

`BacktestSettings` 现在定义在 `shared/config.py`，由 `load_config` 校验并构造。`AppConfig.backtest` 是类型化对象，不再保存 `dict[str, Any]` 后由回测层二次解析。这样默认值和校验只有一个来源。

## 状态记录适配器

`StateResult.to_row`、存储列名、CLI 反序列化和报告 JSON 字段原本分散在四个模块。现在由 `storage/state_record.py` 统一：

- `state_to_record`
- `state_from_record`
- `state_to_document`

`analysis` 不再知道数据库列名和 JSON 编码。

## 回测事件类型化

`backtest/strategy.py` 把 AKQuant 的 Bar/Trade/Order 翻译成内部 `BarEvent`、`TradeEvent`、`OrderEvent` 和 `OrderStatus`。策略只依赖 `BrokerPort` 和这些事件，不读取 AKQuant 对象。以后更换执行引擎只需要改适配器。

## 修复相对强弱未来函数

旧实现把完整回测区间的日线传给相对强弱计算，导致所有决策使用最后一个 20 日值。现在 `compute_relative_strength` 接受 `as_of`，先截断再计算。真实回测中 `relative_strength_20d` 从单一值变为 207 个不同取值。

## 市场环境缺失不再放行

旧实现中 `market_state=None` 时风险过滤默认为通过。现在直接返回 `NO_TRADE`，原因写明“市场环境数据不可用，不默认风险过滤通过”。

## 状态评价按维度独立

旧实现只评价第一个非空维度。现在顶部、底部、反弹和反转分别评价。反转失败按原趋势评价：向上反转失败预期下跌，向下反转失败预期上涨。

## 市场环境状态不足不再放行

`market_state=None` 和 `market_state.confidence=DATA_INSUFFICIENT` 都直接返回 `NO_TRADE`。`analyze_daily_state` 总会返回一个 `StateResult`，只判断 `None` 会让 20 根日线的市场环境通过过滤器。

## 已完成周期按下一工作日判断

旧实现无条件把最后一组周线/月线标为未完成。结果是周五收盘后当周仍被丢弃，周线状态停留在上一周。现在如果最后一根日线的下一个工作日进入新周或新月，该周期视为完成；否则视为未完成。判断只使用截断后的数据，不读取未来。

## 反弹方向在评价和交易中分开

事后评价中 R1～R4 预期上涨，R5 衰竭和 R6 失败预期下跌。交易决策只把 R5 作为反 T 的负向背景；R6 已经是失败确认，再新开反 T 太晚。把 R6 加入反 T 条件的试验见 EXP-004：交易从 49 笔增加到 75 笔，胜率和 PF 下降，结论是不采用。

## 回测结果由一个适配器翻译

`backtest/results.py` 的 `adapt_result` 是唯一读取 AKQuant `orders_df`、`trades_df`、`executions_df`、`equity_curve`、`metrics_df` 的地方。runner、指标和报告使用项目自己的 DataFrame 和指标字典。AKQuant 只有回调适配器和结果适配器两个接触点。

## 数据来源和单位必填

`upsert_bars` 不再把缺失的 `source` 默认成 `baostock`，也不默认 `volume_unit=shares`、`adjustment_factor=1.0`。缺失字段直接拒绝写入。`import-minutes` 成功后写一条 `data_updates`，来源为 `cnequity_import`。

## 单个坏数据源不中止更新

数据源返回的字段不符合 bar 契约时，`upsert_bars` 的异常在 `_update_one` 内被捕获，该标的/周期记为 `WRITE_ERROR`，其他标的继续更新。

## 主状态和辅助状态显式输出

`StateResult.primary_state` 是趋势，`auxiliary_states` 列出顶部、底部、反弹和反转。报告和 JSON 同时展示，避免五维状态混成一个标签。

## 尚未完成的分类别阈值

需求 9.2 要求指数、ETF、个股使用不完全相同的权重和阈值。V1 只有一套全局 `AnalysisSettings`，没有足够样本校准分类别参数。当前把这一项列为已知限制，不用未经验证的阈值差异冒充已完成。实现时应先固定样本外区间，再用 `state-eval` 比较分类别参数。

## 知乎情报作为一级插件

知乎市场情报是独立能力，以 `plugins/zhihu_intel/` 实现，不是核心子包：

- 插件有自己的 YAML、Skill、日志和简报目录。
- 核心 `cli.py` 通过 `ashare.plugins` 入口点延迟发现，插件命令不加载行情配置。
- 插件不导入核心内部模块，不写 `bars` 和 `analysis_states`。
- 未来的 Pi 相关能力按同一机制新增一级目录和入口点，核心零改动。

## Python 外壳 + Pi Skills

Python 只负责确定性 I/O：时间窗、抓取额度、作者清单、交接格式、启动 Pi、四节标题检查、落盘、邮件和清理。

语义工作交给 Pi：相关性、观点、倾向、事实查证、写作和自检。Pi 用 `--skill skills/` 显式加载项目 Skill，用 `--no-skills` 关闭用户级 Skill。

不再依赖 `pi-ai-python`、Pydantic 契约、独立 Prompt 版本、Ports/ABC 或 Agent Loop 复制品。当前只有一个 Pi Agent、一个抓取器和一个搜索接口，抽象没有第二个实现。

## 单一 YAML，不读环境变量

`workspace/config/zhihu_intel.yaml` 同时保存创作者、抓取参数、Pi 模型/密钥、DeepSeek 搜索密钥、路径、SMTP 和运行模式。

- 插件不读取环境变量。
- Pi 的模型通过 `--provider/--model/--api-key` 显式传入。
- Python 传给 Pi 的环境只有 `PATH/HOME/LANG/LC_ALL`。
- 文件权限保持 600，含密钥的文件不得提交。

## 四节简报，程序只查标题

v2.1 用四节取代 v1.1 的 11 节：总体统计、逐人汇总、主题与观点统计、必要事实与信息缺口。

程序只检查四个二级标题和顺序。作者覆盖、来源、点位口径和“不推演”由 Pi 的自检清单和人工抽查保证。再写证券代码、作者名或价格正则，会把知乎 URL 里的数字和正常事实当成失败。

具体点位或价格只允许出现在第四节，且必须有来源和数据日期。不写证券代码、目标价、预测或买卖点。

## 失败就退出，不建运行档案

- 抓取失败、无可用内容、Pi 超时/非零退出、简报不是四个标题：退出 1。
- 不自动重试，不二次调用 Pi，不使用旧内容回退。
- 邮件失败退出 1，并保留简报。
- 清理失败只警告。
- 唯一持久化产物是 `workspace/reports/zhihu/brief_<run_id>.md`；不建 DuckDB、内容表、检索表或运行表。

## MediaCrawler vendored + 最小补丁 + 独立 venv

- 固定提交并记录在 `third_party/MediaCrawler/VENDORED.md`。
- 补丁一：创作者回答分页按 `max_count` 在请求层停止；同时校验 `order_by=created` 倒序，保证“最近 N 条”。
- 补丁二：创作者评论抓取受 `ENABLE_GET_COMMENTS` 控制。
- 补丁三：新增 `ZHIHU_CREATOR_MAX_ANSWERS`。
- 补丁四：补上知乎命令行的 `creator_id` 分支；上游漏掉该分支，配置的创作者列表不会生效。
- 补丁五：内容行写入 `creator_url_token`；插件按该字段归属作者，不依赖知乎内部数字 ID 哈希。
- 可重放 diff 在 `patches/third-party/MediaCrawler/`。
- 抓取依赖装在 `third_party/MediaCrawler/.venv`；`scripts/setup_zhihu_crawler.sh` 负责安装。
- 子进程日志以 `errors="replace"` 解码。
- `plugins/zhihu_intel/tests/test_crawler.py` 断言补丁存在。

## 知乎抓取使用系统 Google Chrome

MediaCrawler 的知乎启动器固定传 `channel="chrome"`，Playwright 自带的 Chromium 不会被使用。安装脚本只检查系统 `google-chrome` / `google-chrome-stable`；缺 Chrome 时在创建 venv 前明确失败。

扫码登录脚本使用独立持久化用户目录，显式关闭 `ENABLE_CDP_MODE` 和 `CDP_CONNECT_EXISTING`。抓取路径保留 1 秒 CDP 预检和标准浏览器回退。

## DeepSeek 使用官方 Search/Fetch API

Pi 的 provider 层不会自动声明 `deepseek_web_search` / `deepseek_read_url` 服务端工具。官方文档明确：对话用 Web Tools，Agent 和自有代码用 Search/Fetch API。

因此使用 `skills/zhihu-intel/scripts/deepseek.py`：

- 读取同一个 YAML 的 `search` 段。
- 调 `POST /v1/tools/search` 和 `POST /v1/tools/fetch`。
- 输出原始 JSON，保留 `summary/authority/rerank_score/date/site_name/content`。
- 失败退出 1，不在脚本内重试。

没有官方 DeepSeek MCP server；不引入社区包装器。

## 没有引入的架构

以下结构在当前规模没有收益，未实现：

- 依赖注入容器。
- 通用 Repository。
- 事件总线。
- Provider 插件系统。
- 特征缓存。
- 订单管理器、成交引擎、账户系统。
- Web 前端和分布式组件。
- 通用插件注册中心和插件间依赖机制。
- 知乎情报插件内的向量库、RAG 和多 Agent 编排。
