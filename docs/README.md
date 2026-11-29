# 文档目录

```text
docs/
├── README.md
├── requirements/
│   ├── product-requirements.md
│   ├── engineering-baseline.md
│   ├── detailed-design.md
│   └── zhihu-intel.md
├── design/
│   ├── architecture.md
│   ├── domain.md
│   └── extensions.md
├── data/
│   └── market-data.md
├── rules/
│   ├── state-rules.md
│   └── backtest-rules.md
├── ops/
│   ├── operations.md
│   └── status.md
├── testing/
│   └── test-results.md
├── decisions.md
└── handoff.md

plugins/zhihu_intel/        # 独立插件，文档随插件
├── README.md
└── docs/
    ├── architecture.md
    ├── contracts.md
    └── operations.md

skills/                     # Pi 项目级 Skill
└── README.md
```

## 按文件夹查找

### requirements：需求和设计基线

| 文档 | 读者要解决的问题 |
|---|---|
| [product-requirements.md](requirements/product-requirements.md) | 产品目标、范围和不做什么 |
| [engineering-baseline.md](requirements/engineering-baseline.md) | 工程约束和验收基线 |
| [detailed-design.md](requirements/detailed-design.md) | 详细设计取舍 |
| [zhihu-intel.md](requirements/zhihu-intel.md) | 知乎情报插件 v2.1 需求 |

### design：系统设计

| 文档 | 读者要解决的问题 |
|---|---|
| [architecture.md](design/architecture.md) | 模块怎么划分，依赖方向是什么，为什么没有引入复杂架构 |
| [domain.md](design/domain.md) | 代码里的名词和业务语言怎么对应，哪些状态不允许出现 |
| [extensions.md](design/extensions.md) | 行情源、交易策略和 Agent 能力怎么扩展 |

### data：行情数据

| 文档 | 读者要解决的问题 |
|---|---|
| [market-data.md](data/market-data.md) | 行情从哪里来，复权、成交量单位和覆盖范围怎么处理 |

### rules：状态和回测规则

| 文档 | 读者要解决的问题 |
|---|---|
| [state-rules.md](rules/state-rules.md) | T1～T4、B1～B5、R1～R6 和反转等级按什么规则判断 |
| [backtest-rules.md](rules/backtest-rules.md) | 信号、成交、费用、限制和回测偏差检查 |

### ops：运维和状态

| 文档 | 读者要解决的问题 |
|---|---|
| [operations.md](ops/operations.md) | 怎么部署、定时更新、看日志和排错 |
| [status.md](ops/status.md) | P0～P6 哪些完成，哪些仍是已知限制 |

### testing：测试结果

| 文档 | 读者要解决的问题 |
|---|---|
| [test-results.md](testing/test-results.md) | 实际跑了哪些测试，真实数据结果是多少 |

### 根目录

| 文档 | 读者要解决的问题 |
|---|---|
| [decisions.md](decisions.md) | 三份需求文档冲突时，工程上怎么取舍 |
| [handoff.md](handoff.md) | 接手项目：现在做到哪，怎么继续，哪些坑不能踩 |
| [../AGENTS.md](../AGENTS.md) | Agent 开始工作和提交前必须遵守的规则 |
| 本地 `workspace/research/`（不提交） | 实验日志和失败记录；不随仓库分发 |

### 插件：知乎市场情报

插件是独立限界上下文，文档随插件放在一级目录：

| 文档 | 读者要解决的问题 |
|---|---|
| [../plugins/zhihu_intel/README.md](../plugins/zhihu_intel/README.md) | 插件做什么，怎么安装和运行 |
| [../plugins/zhihu_intel/docs/architecture.md](../plugins/zhihu_intel/docs/architecture.md) | Python 外壳、Pi Skill、模块边界和设计取舍 |
| [../plugins/zhihu_intel/docs/contracts.md](../plugins/zhihu_intel/docs/contracts.md) | 配置、交接 JSONL/manifest、Pi 调用和报告契约 |
| [../plugins/zhihu_intel/docs/operations.md](../plugins/zhihu_intel/docs/operations.md) | 安装、登录、定时运行、排错、安全 |
| [../skills/README.md](../skills/README.md) | Pi Skill 索引和数据源路由 |

需求基线是 `docs/requirements/product-requirements.md` V1.2，工程基线是 `docs/requirements/engineering-baseline.md`，详细设计基线是 `docs/requirements/detailed-design.md`。

## 维护规则

规则来源是 `AGENTS.md`。本节只负责“改动类型 → 文档”的分支映射。

每次修改代码、配置或测试，必须同步更新 `docs/` 下相关文件和 `README.md`。至少检查：

- 行为和接口变化：`design/architecture.md`、`design/domain.md`。
- 扩展点变化：`design/extensions.md`。
- 数据口径变化：`data/market-data.md`。
- 状态规则变化：`rules/state-rules.md`，并升级 `analysis.rule_version`。
- 回测成交或费用变化：`rules/backtest-rules.md`。
- Agent 工作规则变化：`AGENTS.md`。
- 命令和运维变化：`ops/operations.md`。
- 测试和真实结果变化：`testing/test-results.md`，同时更新 `workspace/research/experiment_log.csv`（如果涉及策略实验）。
- 取舍变化：`decisions.md`。
- 阶段和限制变化：`ops/status.md`。
- 交接状态变化：`handoff.md`。
- 版本库、忽略规则或密钥文件变化：`ops/operations.md` 的“版本库”。
- 插件变化：插件自己的 `README.md` 和 `docs/`，同时更新 `design/extensions.md` 的插件接口说明。
- Pi Skill 变化：对应 `skills/<name>/SKILL.md`、`references/`、`scripts/`，并更新 `skills/README.md` 的路由。
- 第三方 vendored 代码变化：对应目录的 `VENDORED.md` 和插件测试。
