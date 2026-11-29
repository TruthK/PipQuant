# 架构

## 定位

知乎市场情报是 PipQuant 的独立限界上下文，不是核心分析模块。

```text
┌─ PipQuant 核心 ─────────────────┐      ┌─ 知乎市场情报（插件）──────────────┐
│ analysis / decision / backtest  │      │ 时间窗·抓取·交接·Pi·简报·邮件     │
│ market_data / store             │      │ 自己的配置、Skill、日志和简报      │
└───────────────┬─────────────────┘      └───────────────┬───────────────────┘
                │  插件入口点，不导入核心内部实现          │
                └────────── plugins/zhihu_intel ──────────┘
```

核心与插件的接缝：

- 插件 `pyproject.toml` 声明 `[project.entry-points."ashare.plugins"]`。
- 核心 `cli.py` 用 `importlib.metadata.entry_points` 延迟发现，调用插件的 `register(subparsers)`。
- 插件子命令设置 `plugin_run`，核心直接分发，不加载行情配置。
- 没有通用插件注册表、事件总线或服务容器。

## 两段式流程

```text
Python 外壳
  ├── cli.py            参数、模式、退出码
  ├── calendar_utils.py 交易日与时间窗
  ├── crawler.py        MediaCrawler 子进程与额度
  ├── content.py        标准化、去重、JSONL、manifest
  ├── agent.py          Pi 命令、环境、stdout、超时
  ├── report.py         四节标题检查与落盘
  └── delivery.py       邮件、HTML、临时目录清理

Pi Skill
  └── skills/zhihu-intel
      ├── SKILL.md      流程和原则
      ├── references/   简报模板、三轮查证规则
      └── scripts/      DeepSeek Search/Fetch
```

Python 负责确定性 I/O：时间窗、抓取额度、作者清单、交接格式、Pi 启动、标题检查、落盘、邮件和清理。

Pi 负责语义工作：相关性、观点、倾向、事实查证、写作和自检。

## 模块职责

| 模块 | 一句话职责 | 隐藏的决策 |
| --- | --- | --- |
| `cli.py` | 解析参数、组织运行、映射退出码 | 三种模式、临时目录保留、邮件失败即失败 |
| `settings.py` | 加载并校验 YAML | 未知键拒绝、路径口径、单文件密钥 |
| `calendar_utils.py` | A 股交易日与时间窗 | 节假日、调休、上海时区 |
| `domain.py` | 创作者、时间窗、回答值对象 | 交接字段和不变量 |
| `content.py` | 标准化抓取结果、写交接文件 | 作者映射、URL 必填、零回答作者清单 |
| `crawler.py` | MediaCrawler 装配与额度 | 分页层限流、独立 Python、失败即返回 |
| `crawler_bootstrap.py` | 在抓取 venv 内执行引导 | 评论关闭、额度、倒序校验、CDP 预检 |
| `agent.py` | 启动 Pi、捕获最终 Markdown | 单次调用、最小环境、无重试 |
| `report.py` | 四节标题契约 | 只检查标题，不检查语义 |
| `delivery.py` | 邮件与临时目录清理 | 邮件失败浮出，清理失败只警告 |

依赖方向：

```text
cli → {calendar_utils, content, crawler, agent, report, delivery}
                         ↓
                  domain / settings
```

业务模块不 import Pi、MediaCrawler、BaoStock、AKShare 或 smtplib 的实现细节。

## Skills 与 MCP

Pi 用 `--skill <repo>/skills` 显式加载整个目录，`--no-skills` 关闭用户级 Skill，避免无关指令进入上下文。

| Skill | 边界 |
| --- | --- |
| `zhihu-intel` | 总控流程和四节简报；不启动 MediaCrawler，不写文件 |
| `baostock` | 历史数据查询；脚本统一登录/登出和 JSON 输出 |
| `akshare` | AKTools MCP 的接口发现和调用；不默认写 CSV |
| `mediacrawler` | 人工排查或用户明确要求时使用；主流程不自动补采 |

`.pi/mcp.json` 只提供 AKTools MCP，不含密钥。DeepSeek Search/Fetch 用 Skill 内的 `scripts/deepseek.py`，读同一个 YAML。

## 关键不变量

1. 时间窗 = 最近一个 A 股交易日 14:30 至运行时刻，闭区间；运行日不早于 14:30 时取当日。只按发布时间过滤。
2. 抓取额度 = `min(时间窗日历日数 × 每日额度, 每位创作者硬上限)`，在分页请求层停止。
3. 交接必须包含 12 位作者，零回答作者也出现。
4. 交接记录必须有 URL；没有 URL 的回答不进入简报。
5. Pi 只启动一次，不重试；超时、非零退出或标题不合格直接失败。
6. 简报必须且只能有四个二级标题，顺序固定。
7. 具体点位/价格只允许在第四节，且必须有来源和数据日期。
8. 唯一持久化产物是 `workspace/reports/zhihu/brief_<run_id>.md`。
9. 不写 DuckDB、内容表、检索表或运行表。
10. 插件不写核心 `bars`、`analysis_states` 或 `market.duckdb`。

## 设计取舍

### 为什么删掉 Ports、Contracts、Prompts 和 Storage

旧版为每个外部依赖建了 ABC，模型输出用 Pydantic 契约，Prompt 独立版本化，内容状态和运行记录写 DuckDB。当前只有一个模型 Agent、一个抓取器、一个搜索接口，抽象没有第二个实现，反而把流程拆成多层。

新版只保留真实变化点：

- 抓取器是具体类，失败返回结果。
- Pi 是外部 CLI，Python 只拼命令和检查输出。
- 数据源差异交给 Skill，不在 Python 里建 Provider 注册表。
- 不保存跨运行状态，重复运行重新筛选。

### 为什么只检查四个标题

作者覆盖、来源、点位口径和“不推演”是语义约束。程序只能检查结构；再写正则校验证券代码、作者名或价格，会把大量误报当成失败。

结构检查只回答一个问题：Pi 是否按契约交付。其余由 Skill 的自检清单和人工抽查保证。

### 为什么失败就退出

旧版在抓取失败时回退旧内容、检索失败时继续、邮件失败只警告。现在 demo 阶段优先口径干净：

- 抓取失败直接退出，不拿旧内容冒充本次结果。
- Pi 失败或标题不合格直接退出，不二次调用。
- 邮件失败退出 1，但保留简报。
- 清理失败只警告，因为产物已经生成。

### 为什么用 Pi 而不是 pi_ai

`pi_ai` 只提供模型调用层；筛选、查证、自检需要一个能读文件、调用数据工具、维护会话上下文的 Agent。Pi 原生支持 Skill、MCP、`--print`、`--no-session` 和 `--api-key`，不需要在插件里重写 Agent Loop。

插件因此不再依赖 `pi-ai-python`、`pydantic` 和 `duckdb`。

## 明确没有引入

- 多 Agent、子 Agent、向量库/RAG、微服务。
- 通用 Provider 注册表、事件总线、依赖注入容器。
- 运行档案、检索表、内容状态机。
- 自动重试、旧内容回退、二次 Pi 调用。
- 价格/证券代码正则校验。