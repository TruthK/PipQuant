# 交接说明

最后更新：2026-11-29。

## 当前状态

P0～P5 已完成，P6 部分完成。核心可在本机完成行情更新、校验、状态分析、状态评价和回测；知乎市场情报插件作为一级目录实现。160 项测试通过，其中插件 52 项；ruff 检查和格式检查通过。

尚未完成：连续 10 个交易日 cron 运行、精确的提前量/滞后量评价、指数/ETF/个股分类别阈值校准、市场宽度和隔夜纳指接入、个股名单配置、Pi 输出稳定性观察、因果上下文附加。

## 最近一次重构

系统已按限界上下文拆分：

```text
shared/     config timeutils sessions
storage/    store state_record
analysis/   constants selection timeframes features classifiers state intraday
            relative evaluation pipeline
market_data/ types normalize baostock quality update importer
backtest/   types broker policy policies strategy results metrics artifacts runner
plugins/zhihu_intel/  cli settings calendar_utils domain content crawler crawler_bootstrap
                      agent report delivery
skills/               zhihu-intel mediacrawler baostock akshare
workspace/            本地 config data logs reports research tmp（不提交）
third_party/MediaCrawler/  固定版本 + 额度/身份最小补丁
```

插件机制：`ashare.plugins` 入口点 → `register(subparsers)` → 子命令设置 `plugin_run`。核心测试用 Fake 入口点验证，不依赖插件安装。

包根保留原接口。三个扩展缝见 `docs/design/extensions.md`。删除了动态 `_pql_*` 属性、闭包策略注册表和无类型事件。

同时修复：相对强弱未来函数、市场环境缺失放行、市场状态数据不足放行、状态评价只取第一维度、趋势冲突不输出“状态不明”、周五已完成周线被丢弃、相对强弱未写回状态记录、导入来源未写 `data_updates`、坏 schema 中止整批更新。

第二次评审新增：AKQuant 结果适配器 `backtest/results.py`、反弹 R5/R6 评价方向、主状态和辅助状态输出、`summary_by_symbol.csv`、数据来源和单位必填、`_PendingT` 替代无类型 dict。

## 已吸收的仓库维护项

参考普通 Agent 维护量化研究仓库的建议，只保留了高性价比内容：

- `AGENTS.md`：Agent 工作规范、量化规则、验证和文档同步要求。
- `CLAUDE.md`：一行导入 `AGENTS.md`，避免两份规则漂移。
- `docs/rules/backtest-rules.md`：成交、费用、限制和回测偏差检查。
- 本地 `workspace/research/experiment_log.csv` 和 `workspace/research/notes/`：保留假设、参数、结果和失败实验，不提交。
- `validate` 自动写 `workspace/reports/data_quality/latest.json`。
- `tests/test_golden.py`：固定 6 根 K 线，手算成交价、费用和权益。

没有引入 DVC、依赖锁文件、数据指纹、OpenTelemetry、多 Agent 评审平台、自动 Repository Map、完整 CI/CD。理由是当前规模不需要这些组件，维护成本高于收益。

## 先读什么

1. `AGENTS.md`：工作规则和完成标准。
2. `README.md`：安装、命令和正确性约定。
3. `docs/design/architecture.md`：模块职责和依赖方向。
4. `docs/design/domain.md`：领域语言和不变量。
5. `docs/rules/backtest-rules.md`：回测假设和偏差检查。
6. `docs/rules/state-rules.md`：状态规则和决策过滤。
7. `docs/data/market-data.md`：复权、成交量单位和实际覆盖。
8. `docs/testing/test-results.md`：当前真实结果。
9. 本地 `workspace/research/`：实验记录怎么填（不提交）。

## 代码入口

| 任务 | 文件 | 入口 |
|---|---|---|
| 改数据源 | `src/ashare/market_data/` | `update_market_data`、`MarketDataSource`、`BaoStockSource` |
| 改存储 | `src/ashare/storage/` | `upsert_bars`、`load_bars`、状态读写 |
| 改状态记录 | `src/ashare/storage/state_record.py` | `state_to_record`、`state_from_record` |
| 改指标或状态 | `src/ashare/analysis/` | `calculate_features`、`classify_*`、`analyze_symbol` |
| 改交易规则 | `src/ashare/decision.py` | `evaluate_t_decision`、`position_budget` |
| 改回测 | `src/ashare/backtest/` | `run_backtest`、`TradePolicy`、`BrokerPort` |
| 加策略插件 | `src/ashare/backtest/policies.py` | 实现 `TradePolicy`，传 `policy_factory` |
| 改报告 | `src/ashare/report.py` | 两个 `generate_*_report` |
| 改状态评价 | `src/ashare/analysis/evaluation.py` | `evaluate_state_signals`、`summarize_state_signals` |
| 改命令 | `src/ashare/cli.py` | `main` 和各 `_run_*` |
| 改知乎情报 | `plugins/zhihu_intel/src/zhihu_intel/` | `cli.run`、`agent.run_pi`、`docs/architecture.md` |
| 改知乎研究流程 | `skills/zhihu-intel/` | `SKILL.md`、`references/`、`scripts/deepseek.py` |
| 加新插件 | `plugins/<name>/` + `plugins/<name>/pyproject.toml` | `ashare.plugins` 入口点，`register(subparsers)` |
| 升级 MediaCrawler | `third_party/MediaCrawler/` | 重放 `VENDORED.md` 的补丁并跑 `test_crawler.py` |

## 已验证的事实

- AKQuant 0.3.75 的 `NextOpen` 在下一根 bar 开盘成交。09:45 信号成交于 09:50，14:45 信号成交于 14:50。
- AKQuant 0.3.75 的 `t_plus_one` 是运行级参数。一次回测只跑一个证券。
- AKQuant 的 `Trade` 回调对象没有 `qty` 和 `time` 属性，数量用 `quantity`。
- AKQuant 的 `OrderStatus` 是类属性集合，不能迭代。
- `broker_profile` 是 `run_backtest` 的参数，不是可导入类。
- 裸数字滑点会触发弃用警告，使用 `{"type": "percent", "value": 0.0005}`。
- BaoStock 在本环境不返回指数 5 分钟线。
- BaoStock 在本环境的 5 分钟历史从 2026-01-05 开始。
- BaoStock 的 ETF 复权因子为空。股票用后复权/原始收盘价比例，不用 `backAdjustFactor` 事件表。
- 2026-11-13 的收盘数据在 2026-11-14 已可获取。
- `state-eval` 只能评价有后续行情的状态，最新一天会被跳过。
- Golden Test 的期望值：买入价 11、卖出价 13、买卖佣金各 5、净收益 190、期末权益 100190。

## 不能踩的坑

1. 不要把复权价格用于成交。复权只用于指标。
2. 不要用同一根 bar 的收盘价成交。回测保持 `NextOpen`，或显式改假设并记录。
3. 不要在 09:45 读取 09:50 之后的数据。
4. 不要用未完成周线或月线。
5. 不要给 ETF 默认填 T+1。必须配置 `settlement_mode` 和 `settlement_confirmed`。
6. 不要把市场宽度缺失当成通过。指数状态会自动降置信。
7. 不要跨越 2023-08-28 直接用 0.05% 印花税。
8. 不要在 DuckDB 写入时并发运行多个 update。
9. 不要把 `rsi_period`、`sma_short` 等做成配置项。列名和规则绑定。
10. 不要把 14:45 意图当成成交。`executed=false` 只是研究记录。
11. 不要只保留成功实验。负结果和失败参数也要写入本地 `workspace/research/`，不提交。

## 当前真实结果

- 数据：日线 2,882 / 2,882 / 1,802 / 1,740 / 1,180 行；5 分钟每只 9,984 行。
- 校验：8 个标的/周期，0 错误，0 警告，质量报告 PASS。
- 当前状态：18 行多周期状态；数据库状态 2,010 行；评价 5,165 条信号。
- 知乎插件：52 项测试通过；`inspect` 真实抓取 36 行、时间窗内 9 条；单一 YAML、Pi 1.6.0、`deepseek-flash`、BaoStock/AKShare/DeepSeek 均通过真实调用。
- 知乎真实 E2E `20261123T235634-36e1c4` 成功：时间窗 2026-11-23 14:30 至 23:56；9 条窗口内、8 条相关、19 个观点、四节 10,479 字节、12 位作者全部出现、没有 DuckDB。具体点位只在第四节，且带来源和数据日期。
- 知乎登录：2026-11-22 用系统 Chrome 146 扫码成功，会话保存在 `third_party/MediaCrawler/browser_data/zhihu_user_data_dir`；修改后的登录脚本复用会话通过（无二维码、无 CDP 等待）。
- 5 分钟 T 回测：440 次决策，49 笔平仓，0 拒单，收益 -0.96%，最大回撤 2.49%，PF 0.709，盈亏比 0.474。
- 日线基线回测：935 次决策，18 笔平仓，0 拒单，收益 -10.63%。
- 状态评价：T3、B1、B2、B4 有方向性；T4、B3、反转方向偏弱。R5/R6 按下跌评价后 20 日命中率约 48%。详见本地 `workspace/research/notes/EXP-003-refactor-and-rs-fix.md` 和 `EXP-004-r6-negative-trial.md`（不提交）。

结果不理想不是立即调参的理由。先用 `state-eval` 找出哪些阶段方向判断弱，再固定样本外区间做规则调整。

## 下一步建议

1. 在真实服务器上运行 10 个交易日 cron，确认增量、锁和日志。
2. 按标的、年份拆分 `state-eval`，检查 T4、B3 和向上反转。
3. 固定样本外区间后，再做规则调整，并新增实验记录。
4. 为指数、ETF、个股设计分类别阈值，固定样本外区间后用状态评价验证，而不是凭直觉调参。
5. 找到可靠免费市场宽度来源后，再接入。
6. 需要更长 5 分钟历史时，用 CNEquity 导出文件，再执行 `import-minutes --volume-unit shares`。
7. 配置自选股名单，检查个股相对行业 ETF 强弱。
8. 设计信号提前量和滞后量的可复现标注方式。
9. 观察知乎 Pi 输出的稳定性：同一批内容是否稳定给出四节、12 位作者和来源标注；必要时只调整 Skill 自检清单，不增加程序语义校验。
10. 需要把情报注入核心分析时，按 `docs/design/extensions.md` 的 ExternalBrief 契约单独设计。

## 修改后的固定动作

```bash
.venv/bin/ruff check src tests plugins skills
.venv/bin/ruff format --check src tests plugins skills
.venv/bin/python -m pytest
```

涉及数据或回测时，再运行：

```bash
.venv/bin/python -m ashare.cli validate
.venv/bin/python -m ashare.cli backtest --symbol 512480.SH --timeframe 5m
```

每次改动必须同步更新 `docs/` 和 `README.md`。规则见 `docs/README.md` 的“维护规则”。改动工作方式或研究规则时，同步更新 `AGENTS.md`。

涉及状态规则时，升级 `workspace/config/settings.yaml` 的 `analysis.rule_version`。

## 建议调用的技能

下一个 Agent 按任务选择：

- 设计模块或接口：`mattpocock-skills:codebase-design`、`software-design-philosophy`。
- 改功能或修 Bug：`mattpocock-skills:tdd`。
- 难复现的 Bug 或性能问题：`mattpocock-skills:diagnosing-bugs`。
- 查第三方 API 或版本行为：`mattpocock-skills:research`。
- 合并前审查：`mattpocock-skills:code-review`，同时检查 `docs/` 是否符合需求。
- 写中文文档：`zh-tech-writing`。
- 下一次交接：`mattpocock-skills:handoff`，但正式交接内容放在 `docs/handoff.md`。

## 交接检查

接手时先运行：

```bash
.venv/bin/python -m pytest
.venv/bin/python -m ashare.cli validate
.venv/bin/python -m ashare.cli analyze --no-report
```

如果三条命令都正常，代码和数据处于可继续状态。
