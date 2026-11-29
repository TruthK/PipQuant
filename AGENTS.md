# AGENTS.md

本项目是 A 股量化研究工具，用于行情采集、状态识别、做 T 决策辅助和历史回测。

## 工作方式：小步、可复现

- 一次只解决一个自洽问题。先说明改动范围、验证方式和预期影响。
- 版本库：主分支 `main`；提交按功能拆分，信息用 `type(scope): 说明`；真实密钥、运行数据、日志和报告不提交。
- 先读现有代码和测试，优先复用已有实现和口径。
- 新增依赖前说明理由；修改公开接口前检查调用方。
- 用普通函数和数据类表达业务概念。只有出现真实变化或第二处调用时才抽象。

## 开始前按任务读

| 任务 | 先读 |
|---|---|
| 数据或采集 | `docs/data/market-data.md`、`tests/test_market_data.py` |
| 指标或状态 | `docs/rules/state-rules.md`、`docs/design/domain.md`、`tests/test_analysis.py` |
| 决策或回测 | `docs/rules/backtest-rules.md`、`docs/rules/state-rules.md`、`tests/test_backtest.py` |
| 命令或运维 | `docs/ops/operations.md` |
| 扩展或插件 | `docs/design/extensions.md`、`docs/design/architecture.md` |
| 知乎情报插件 | `plugins/zhihu_intel/README.md`、`plugins/zhihu_intel/docs/architecture.md`、`plugins/zhihu_intel/docs/contracts.md`、`skills/`、`plugins/zhihu_intel/tests/` |
| 接手项目 | `docs/handoff.md` |

任务命令见 `README.md`。正式策略逻辑只放在 `src/`；插件放在 `plugins/<name>/`；Notebook 和临时脚本用于探索。生产代码跨包调用只用包根接口；测试可以针对包内纯函数。

插件是独立限界上下文：有自己的配置、Prompt、存储和测试，不导入核心内部模块，不写核心表。核心只保留 `ashare.plugins` 入口点发现缝。

## 研究规则

这些规则不可协商。

- **时点**：信号只读 `bar_time <= as_of` 的数据。09:45 读 09:45 前，14:45 读 14:45 前。
- **成交**：信号之后的下一根 bar 开盘成交。信号 bar 不用于成交。
- **周期**：周线、月线只用已完成周期。
- **口径**：指标使用复权价格，成交使用原始价格。成交量单位必须一致。
- **结算**：ETF 同时配置 `settlement_mode` 和 `settlement_confirmed`。结算未知时不做 T。
- **成本**：回测显式配置佣金、最低佣金、印花税、过户费、滑点和最小交易单位。
- **评价**：胜率、盈亏比、Profit Factor、最大回撤和费用一起看。负结果和失败参数写入本地 `workspace/research/`，不提交。

## 验证

完成标准：

```bash
.venv/bin/ruff check src tests plugins skills
.venv/bin/ruff format --check src tests plugins skills
.venv/bin/python -m pytest
```

三条全部通过才算完成。失败就修到通过，不跳过，不把未运行的测试写成通过。

涉及数据或回测时，再运行 `python -m ashare.cli validate` 和一次小范围 `backtest`，确认三件事：没有未来数据、成交发生在信号之后、费用进入收益。

涉及知乎情报插件时，再运行 `python -m ashare.cli zhihu-intel --mode inspect`（不调用 Pi），并确认 `plugins/zhihu_intel/tests/test_crawler.py` 通过（守住第三方的额度与评论补丁）。首次安装或升级 Pi 后运行 `scripts/setup_zhihu_agent.sh`。

交付前列出：修改的文件、执行的命令、实际测试结果、没有验证的部分、更新的文档。

## 文档同步

每次改动代码、配置或测试，按 `docs/README.md` 的“维护规则”更新对应文档和 `README.md`。改动工作方式、研究规则、验证命令或边界时，同步修改本文件 `AGENTS.md`。`CLAUDE.md` 保持只导入，不复制规则。涉及状态规则时，升级 `workspace/config/settings.yaml` 的 `analysis.rule_version`。

## 边界

- 只做研究和模拟。实盘账户和自动下单不在范围内。
- 采集范围限定在配置的证券池。全市场行情和 Tick 不在范围内。
- 技术栈保持 Python、DuckDB、BaoStock、AKQuant。Redis、Kafka、Airflow、Kubernetes、Web 前端、DVC、OpenTelemetry 和多 Agent 评审平台不在范围内。
- 知乎情报插件使用 Pi Agent（Skill + AKTools MCP）、`chinese-calendar` 交易日历、BaoStock、AKShare 和 DeepSeek 官方 Search/Fetch API；不引入向量库、RAG 或微服务。插件不读环境变量，密钥只在插件 YAML。
- `third_party/MediaCrawler` 是固定版本的 vendored 代码，只做最小补丁；补丁清单见该目录 `VENDORED.md`。抓取依赖装在独立 venv，不写进核心环境。
- 策略评价以多维指标为准，胜率只是其中一项。
