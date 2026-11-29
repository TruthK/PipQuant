# A股全周期量化研究与交易决策辅助系统
## 详细设计与架构说明 V1.1（批判性简化版）

- 版本：V1.1
- 设计日期：2026-11-08
- 需求基线：`需求.md` V1.2
- 工程基线：`框架.md`
- 前版评审对象：`ashare-quant-detailed-design.md`
- 用途：供 Codex、Claude Code 或开发人员按阶段实现
- 系统定位：Linux 单机上的轻量级 A 股量化研究、状态识别、交易决策辅助和历史回测
- 交易边界：只研究和模拟，不连接实盘账户，不自动下单

---

# 1. 设计结论

这次不是在 V1.0 上继续加模块，而是先删掉没有必要的抽象，再保留真正影响正确性的设计。

## 1.1 技术栈不变

| 任务 | 选型 | 说明 |
|---|---|---|
| 日线行情 | BaoStock | 指数、ETF、个股 |
| 5 分钟行情 | BaoStock | 只采集 ETF 和自选股，按实际可用范围 |
| 分钟数据补充 | CNEquity TDX | 仅在 BaoStock 分钟历史不足时启用 |
| 数据存储 | DuckDB | 本地行情和历史分析结果 |
| 数据处理 | Python、Pandas、NumPy | 第一版不引入 Polars、Numba |
| 回测 | AKQuant | 工程基线锁定 `akquant==0.3.75` |
| 配置 | YAML | 证券池和少量运行参数 |
| 调度 | cron + shell | 收盘后增量更新 |
| 输出 | CLI + HTML/CSV | 本地报告 |

不引入 Redis、Kafka、Airflow、Kubernetes、Web 前端、全市场行情库或第二套回测引擎。

AKQuant 当前已有比 0.3.75 更新的版本，但工程基线明确锁定 0.3.75。V1 先按锁定版本实现和测试，不因上游发布新版本就自动升级。升级应作为单独变更评估。

## 1.2 V1 只做一条清晰链路

```text
BaoStock / CNEquity
        │
        ▼
取数、标准化、质量检查
        │
        ▼
DuckDB：bars
        │
        ▼
Pandas：多周期和指标计算
        │
        ▼
状态识别：趋势 / 顶部 / 底部 / 反弹 / 反转
        │
        ▼
交易决策：09:45 / 14:45
        │
        ▼
AKQuant：订单 / 成交 / 费用 / 持仓
        │
        ▼
HTML / CSV 报告
```

这条链路足以覆盖需求文档中的核心能力。不要先建设通用量化平台。

## 1.3 本版的关键取舍

1. 数据采集、分析、决策和回测分开，但不为每个概念建立一个类。
2. 多维状态保留，但五个状态维度在一个分析模块内实现，不拆成五个子系统。
3. 特征先在内存中计算，不提前建设特征缓存和复杂快照系统。
4. DuckDB 只保留必要的行情表和状态历史表，不建立十几张业务表。
5. 订单、成交、T+1 和账户核算优先使用 AKQuant，不重复实现一套 Broker。
6. T+0/T+1 的混合限制通过 V1 回测粒度解决，不提前开发自定义库存引擎。
7. 先把时间、价格口径、费用和成交语义做正确，再讨论性能优化。

---

# 2. 需求基线与边界

本节只整理两份源文件明确提出的内容。外部研究和工程推导会在后文单独标注。

## 2.1 研究对象

| 对象 | 默认范围 | 数据周期 |
|---|---|---|
| 上证指数 `000001.SH` | 固定 | 日线 |
| 沪深300 `000300.SH` | 固定 | 日线 |
| 半导体 ETF `512480.SH` | 框架默认代码，可配置 | 日线、5 分钟 |
| 通信 ETF `515880.SH` | 框架默认代码，可配置 | 日线、5 分钟 |
| 机器人 ETF `562500.SH` | 框架默认代码，可配置 | 日线、5 分钟 |
| 自选个股 | 用户配置 | 日线、5 分钟 |

`需求.md` 的多数位置和 `框架.md` 都写最多 20 只自选股，但 `需求.md` 的数据范围一处写最多 30 只。V1 默认按 20 只配置；上限放在 YAML 中，不散落在代码里。若之后确认要 30 只，只改配置和校验，不改架构。

ETF 代码是框架默认值，不应硬编码在策略里。用户可以在 `universe.yaml` 中修改。

## 2.2 核心分析能力

每个标的、每个周期分别识别：

- 趋势方向：上涨、下跌、震荡、未知。
- 顶部：T1～T4。
- 底部：B1～B5。
- 反弹：R1～R6。
- 反转：方向和确认程度。

这五个维度不是互斥状态。例如：

```text
趋势：下跌
底部：B3 底部构筑
反弹：R2 反弹启动
反转：向上反转候选，尚未确认
```

月线、周线、日线和 5 分钟线分别计算。不能用短周期状态替代长周期状态。

## 2.3 核心交易研究

- 只研究正 T 和反 T，不涉及融券做空。
- 主要决策时点为 09:45 和 14:45。
- 需要区分底仓、机动仓、可卖持仓和现金。
- 需要按证券实际交易规则处理 T+0/T+1。
- 需要考虑费用、滑点和成交限制。
- 不自动执行实盘交易。

## 2.4 工程约束

- Linux 单机。
- 免费行情数据。
- BaoStock 为主。
- CNEquity TDX 只作必要的分钟数据补充。
- DuckDB 本地存储。
- AKQuant 回测。
- CLI 和 cron。
- 不做全市场完整行情采集。
- 不做复杂分布式架构。

---

# 3. 相关项目和研究文章：调研与取舍

调研日期：2026-11-08。选择标准不是“功能越多越好”，而是：

1. 项目有实际用户和可见社区。
2. 最近仍有版本发布、提交或维护活动。
3. 能找到官方文档、源码或可复现示例。
4. 其设计思想能解决本项目的具体问题。

GitHub Stars 只用于判断社区覆盖度，不等于代码质量或策略有效性。

## 3.1 项目调研

| 项目 | 维护证据（截至调研日） | 重点研究 | 本项目吸收什么 | 不照搬什么 |
|---|---|---|---|---|
| QuantConnect LEAN | GitHub 约 22k Stars，近期仍有提交 | 数据事件、算法执行、订单和 Reality Models | 让数据事件、策略决策、成交模型分开；显式建模费用和滑点 | 不引入完整多资产交易平台 |
| Microsoft Qlib | GitHub 约 50k Stars；v0.9.8 于 2026-10-08 发布 | DataHandler、Dataset、Workflow、Recorder | 数据准备、特征、研究和回测分离；实验要可追溯 | 不引入 ML 工作流、模型仓库和大规模数据层 |
| vn.py / VeighNa | GitHub 约 46k Stars；4.5.0 版本和近期提交可见；Linux Foundation LFX 标记为 Active | CTA 回测、Bar 回放、订单/成交回调 | 订单提交不等于成交；使用回调更新策略状态；中国市场交易语义 | 不引入完整交易终端、网关、事件总线和 GUI |
| NautilusTrader | 2026-10-15 发布 2.0.0rc7；官方文档和开发活动持续更新 | 确定性事件驱动回测、订单撮合顺序、Portfolio/Risk | 明确市场数据、撮合和策略回调的先后顺序；测试成交模型 | Rust 多资产生产级架构对本项目过重 |
| vectorbt | v1.2.0 于 2026-10-19 发布 | Pandas/NumPy/Numba/Rust 向量化研究、参数批量实验 | 指标和候选信号可批量计算；快速比较少量参数 | 不用简单信号数组代替有状态的 T+1 和订单撮合 |
| Freqtrade | 官方文档已有 2026.8 版本；develop 文档持续更新 | 回测假设、Lookahead Analysis、递归指标分析 | 建立未来函数检查；把 OHLC 回测假设写清楚 | 它主要面向加密货币，不把其交易规则照搬到 A 股 |
| AKQuant | 工程锁定 0.3.75；PyPI 后续版本仍持续发布 | Rust 撮合、Python 策略、A 股费用和交易规则 | 复用现有回测引擎，明确设置费用、滑点、交易日历和 T+1 | 不在 AKQuant 外再造完整 Broker |

### 3.1.1 LEAN：吸收“交易现实模型”思想

LEAN 把手续费、滑点、成交、购买力和证券规则放在策略之外处理。

本项目只吸收这个原则：

- 状态识别不计算交易费用。
- 决策逻辑不伪造成交。
- AKQuant 负责模拟订单和成交。
- 费用和滑点由回测配置明确传入。

LEAN 的完整事件引擎和生产交易设施不适合直接复制到本项目。

参考：
- https://github.com/QuantConnect/Lean
- https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/algorithm-engine
- https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/key-concepts

### 3.1.2 Qlib：吸收“研究流程分离”，不引入整套平台

Qlib 将数据、特征、模型、回测和实验记录组织成研究流程。

本项目的对应关系更简单：

```text
DuckDB 行情
    ↓
Pandas 特征
    ↓
状态识别
    ↓
交易决策
    ↓
AKQuant 回测
    ↓
报告
```

本项目只有几十只标的，不需要 Qlib 的大规模 Dataset、模型管理和自动化机器学习设施。

参考：
- https://github.com/microsoft/qlib
- https://github.com/microsoft/qlib/blob/main/docs/component/data.rst
- https://github.com/microsoft/qlib/blob/main/docs/component/workflow.rst

### 3.1.3 vn.py：吸收订单生命周期，不引入交易终端

vn.py 的 CTA 回测实现明确区分：

- 策略提交委托。
- 引擎更新委托状态。
- 引擎产生成交。
- 策略收到成交回调。

本项目需要同样的状态意识。不能在调用买入函数后直接把持仓增加到最终数量。

但 AKQuant 已经提供订单和成交管理，因此不需要自己再写订单引擎。

参考：
- https://github.com/vnpy/vnpy
- https://github.com/vnpy/vnpy_ctastrategy/blob/main/vnpy_ctastrategy/backtesting.py
- https://insights.linuxfoundation.org/project/vnpy

### 3.1.4 NautilusTrader：吸收事件顺序，不复制其复杂度

NautilusTrader 的回测顺序是：

1. 模拟交易所先处理新市场数据。
2. 撮合已有订单。
3. 策略收到数据回调。
4. 策略提交的新命令再进入撮合处理。

这个顺序说明：同一根 K 线的信号和成交不能随意放在同一时刻。

本项目使用 AKQuant，不需要自行实现类似的 Matching Engine、MessageBus 和 Portfolio 子系统。

参考：
- https://nautilustrader.io/docs/latest/concepts/backtesting/
- https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/
- https://nautilustrader.io/open-source/

### 3.1.5 vectorbt：吸收向量化特征计算，不把它当最终撮合器

vectorbt 适合：

- 批量计算指标。
- 比较少量参数。
- 快速检查候选信号。
- 研究多个标的的相对表现。

但本项目的做 T 逻辑有底仓、可卖数量、T+1、现金和委托状态。简单的 `from_signals` 数组不应作为最终执行结果。

参考：
- https://vectorbt.dev/
- https://vectorbt.dev/getting-started/features/
- https://github.com/polakowo/vectorbt/releases

### 3.1.6 Freqtrade：吸收未来函数检查和回测假设披露

Freqtrade 的 `lookahead-analysis` 通过比较完整回测和切片回测的指标、信号差异，检查策略是否读取未来数据。

本项目可以用更简单的 Prefix Invariance 测试实现同一目标：

- 用完整数据计算 T 时刻结果。
- 只保留 T 之前的数据再计算。
- 两次结果必须一致。

Freqtrade 的回测假设也提醒我们：OHLC bar 不能还原 bar 内部的真实成交顺序。它面向加密货币，不能照搬其交易制度。

参考：
- https://www.freqtrade.io/en/2026.8/backtesting/
- https://www.freqtrade.io/en/stable/lookahead-analysis/
- https://github.com/freqtrade/freqtrade

### 3.1.7 AKQuant：直接复用，不重复开发

AKQuant 0.3.75 已有：

- Python 策略接口。
- Rust 回测执行核心。
- 订单和成交回调。
- `NextOpen`、`NextClose` 等成交模式。
- 手续费、印花税、过户费和最低佣金配置。
- 滑点和成交量限制。
- T+1 可用持仓检查。
- `InstrumentConfig` 和 `lot_size` 配置。

因此，项目不再开发 `Broker`、`OrderManager`、`PortfolioManager` 或完整的 `InventoryLedger`。

**需要注意：AKQuant 0.3.75 的 `t_plus_one` 是运行级开关，不是逐证券开关。** `lot_size` 和部分费用可以按标的配置，但不能据此推断 T+1 也能逐标的配置。

V1 默认按单个证券或相同结算规则的标的组运行回测。若将来要求在同一个共享现金账户里同时模拟 T+0 和 T+1 标的，再单独评估引擎扩展。不要现在就开发第二套库存系统。

参考：
- https://github.com/akfamily/akquant/tree/v0.3.75
- https://github.com/akfamily/akquant/blob/v0.3.75/docs/zh/reference/api.md
- https://github.com/akfamily/akquant/blob/v0.3.75/docs/zh/guide/strategy.md
- https://github.com/akfamily/akquant/blob/v0.3.75/README.md

## 3.2 仍在更新的研究博客和方法文章

### A. Robot Wealth：不要把漂亮回测当成研究结论

2026 年的文章强调：AI 和自动化会降低生成回测的成本，但也会增加错误发现和过拟合。回测是对规则的历史模拟，不是策略 Edge 的来源。

吸收：

- 先写清楚策略假设。
- 先说明为什么市场可能存在这种机会。
- 再设计指标和交易规则。
- 回测用来检验假设，不要用大量参数搜索反向制造假设。

参考：
- https://robotwealth.com/brave-new-backtest/
- https://robotwealth.com/for-the-love-of-the-game/

### B. QuantInsti：Walk-Forward 不等于一次简单的训练/测试切分

QuantInsti 2025 年的 Walk-Forward Optimization 文章强调，固定的一次样本外切分不能完整反映策略随市场变化的表现。

吸收：

- 先做时间顺序切分。
- 有参数优化时，再使用滚动训练和后续区间测试。
- 不要随机打乱时间序列。
- 不要反复用最终测试区间调参。

参考：
- https://blog.quantinsti.com/walk-forward-optimization-introduction/

### C. QuantConnect Research Guide：先提出假设，再做实验

官方研究指南强调 Hypothesis-Driven Research，并指出过多回测、参数调优和重复使用同一测试区间会增加过拟合风险。

吸收：

- 每次实验先写一个明确假设。
- 一次只改变少量因素。
- 记录尝试过的参数和实验结果。
- 保留独立的样本外区间。

参考：
- https://www.quantconnect.com/docs/v2/cloud-platform/backtesting/research-guide
- https://www.quantconnect.com/docs/v2/writing-algorithms/optimization/walk-forward-optimization

## 3.3 调研后的共同结论

1. **先有研究假设，再有回测。** 不要靠不断加指标和调参数来制造历史收益。
2. **特征计算可以向量化，订单执行必须考虑状态。** 两种工作不应混成一个模块。
3. **订单提交不等于成交。** 持仓必须由成交事件更新。
4. **多周期必须按时间对齐。** 不能用未来完整周线或月线回填过去。
5. **成交假设必须透明。** 5 分钟 OHLC 不包含完整盘口和逐笔成交信息。
6. **费用、滑点、交易日历和 T+1 必须显式设置。**
7. **不要复制成熟项目的全部架构。** 只吸收解决本项目实际问题的设计。

---

# 4. 对上一版设计的批判性检查

上一版设计方向基本正确，但工程拆分过细。它更像一个准备长期演化的量化平台，而不是当前规模的单机研究工具。

| 上一版设计 | 问题 | V1.1 调整 |
|---|---|---|
| 20 多个 Python 文件和多层目录 | 一个小型单机系统难以获得对应收益；跳转成本高 | 收敛为 8 个主要模块 |
| `FeatureEngine`、`StateEngine`、多个 Detector 类、`ContextBuilder` | 概念被过度类化，许多模块只有薄薄一层转发 | 使用分析模块中的纯函数，保留五个状态维度 |
| `DecisionEngine`、`RiskGate`、`PositionSizing`、`SettlementPolicy`、`InventoryLedger` | 很多职责可以由一个决策函数和 AKQuant 处理 | 决策函数返回交易意图；AKQuant 处理订单、成交和可用持仓 |
| 15 张以上 DuckDB 表 | 许多数据可以从行情或运行文件直接得到 | V1 只保留行情、数据更新记录和状态历史 |
| `feature_snapshots` | 当前标的规模小，缓存未证明有必要 | 先在内存中计算；性能不足时再缓存 |
| `state_transitions` 与 `state_snapshots` 分开 | 初期会增加写入和查询复杂度 | 一张 `analysis_states` 表保留每次分析结果和状态变化字段 |
| 泛化的 Provider/Repository/Adapter 框架 | 只有两个行情来源和一个数据库实现，部分抽象是预设的 | 只在行情来源变化处保留简单适配函数；DuckDB 直接封装 |
| 通用 YAML 规则引擎 | 需求只给出定性阶段描述，尚无经过验证的数值规则 | 初期在 `analysis.py` 中实现清晰规则；参数稳定后再配置化 |
| 复杂置信度打分 | 没有校准数据时，分数容易被误解为概率 | 输出证据、数据完整度和定性置信等级，不输出伪概率 |
| `NEXT_BAR_CLOSE` 作为唯一保守成交方式 | 不是所有策略都应等到下一根 bar 收盘；决策后下一根开盘可能更符合交易时序 | 以 `NextOpen()` 为基线，`NextClose()` 做敏感性对照 |
| 自建完整 `InventoryLedger` | AKQuant 已有持仓、可用持仓和 T+1 风控 | V1 不重复造账本；策略只维护做 T 所需的底仓/机动仓状态 |
| 把市场宽度设计成独立数据子系统 | 免费来源尚未锁定，过早建模没有实际输入 | 先作为可选字段；没有数据就标记不可用 |
| 复杂回测元数据仓库 | 当前只需要复现研究结果 | 每次回测保存一个 metadata JSON 和结果文件夹 |

## 4.1 不删除的关键复杂度

以下复杂度不是过度设计，而是避免结果错误所必需：

- 价格复权口径。
- 成交量单位。
- 交易日历。
- 多周期时间对齐。
- 未来函数检查。
- 费用和滑点。
- T+0/T+1 规则。
- 订单与成交状态。
- 状态历史。

**减法的原则：删除重复的基础设施，不删除影响金融计算正确性的规则。**

---

# 5. 简化后的总体架构

## 5.1 逻辑架构图

```text
                         CLI / cron
                             │
            ┌────────────────┼────────────────┐
            │                │                │
            ▼                ▼                ▼
         update           analyze          backtest
            │                │                │
            ▼                ▼                ▼
     ┌────────────┐   ┌────────────┐   ┌────────────┐
     │ market_data│   │ analysis   │   │ backtest   │
     │            │   │            │   │            │
     │ BaoStock   │   │ indicators │   │ AKQuant    │
     │ CNEquity   │   │ timeframes │   │ Strategy   │
     │ normalize  │   │ 5 states   │   │ callbacks  │
     │ validate   │   │ evidence   │   │ fills      │
     └─────┬──────┘   └─────┬──────┘   └─────┬──────┘
           │                │                │
           ▼                ▼                ▼
     ┌────────────────────────────────────────────┐
     │                  store.py                  │
     │                  DuckDB                    │
     │                                            │
     │  bars / data_updates / analysis_states     │
     └────────────────────────────────────────────┘
                            │
                            ▼
                       report.py
                            │
                            ▼
                     HTML / CSV / JSON
```

说明：

- 这是逻辑模块图，不代表多个进程或微服务。
- 整个系统在一个 Python 进程中运行。
- cron 只负责触发 CLI，不负责业务计算。
- DuckDB 是本地数据文件，不是单独运行的数据库服务。

## 5.2 依赖方向

```text
cli.py
 ├── market_data.py ──┐
 ├── analysis.py ─────┼── store.py
 ├── decision.py      │
 ├── backtest.py ─────┘
 └── report.py
```

更严格的依赖规则：

- `analysis.py` 接收 DataFrame，尽量不直接访问数据库。
- `decision.py` 接收状态、特征和持仓信息，不访问数据库或 AKQuant。
- `market_data.py` 负责取数、标准化和质量检查。
- `store.py` 负责 DuckDB 读写。
- `backtest.py` 是 AKQuant 的唯一集成位置。
- `report.py` 只展示结果，不重新计算策略。
- `cli.py` 负责组织调用顺序。

不需要依赖注入容器，不需要通用 Repository 接口，也不需要消息总线。

---

# 6. 模块设计：少量模块，清晰职责

V1 建议只保留以下模块。

## 6.1 `config.py`

职责：

- 读取 YAML。
- 校验证券代码、资产类型、结算规则和数据周期。
- 生成统一配置对象。

配置只保留两份文件：

```text
config/
├── universe.yaml
└── settings.yaml
```

证券的 `symbol`、`asset_type`、`settlement_mode`、`lot_size` 和是否采集分钟线，使用一个简单的 `Instrument` 数据结构表达。该结构就近定义在 `config.py`，不为它单独建设领域模型层。

示意：

```python
@dataclass(frozen=True)
class Instrument:
    symbol: str
    asset_type: str          # index / etf / stock
    settlement_mode: str     # T0 / T1 / UNKNOWN
    lot_size: int
    minute_enabled: bool
```

`AnalysisResult`、`TradeDecision` 和 `BacktestSummary` 也只作为模块间的数据契约；类型定义就近放在使用模块，不新建 `models/` 包。

不为每个策略和指标单独建立配置文件。

## 6.2 `market_data.py`

职责：

- 登录和调用 BaoStock。
- 必要时调用 CNEquity。
- 统一证券代码和时间戳。
- 统一 OHLCV 字段和单位。
- 处理增量窗口。
- 执行数据质量检查。
- 把有效行情交给 `store.py`。

对外只需要两个主要入口：

```python
def update_market_data(
    universe: list[Instrument],
    start: date,
    end: date,
) -> UpdateSummary:
    """更新证券池行情，返回每个标的的覆盖范围和异常摘要。"""


def validate_bars(bars: pd.DataFrame) -> list[DataIssue]:
    """检查 OHLC、重复数据、成交量单位和交易时段。"""
```

内部可以有 `fetch_baostock()`、`fetch_cnequity()`、`normalize_bars()` 等私有函数。

不要为 Provider 建一个可动态注册的插件系统。当前只有两个已确定来源，普通函数和清晰分支就够。

## 6.3 `store.py`

职责：

- 初始化 DuckDB 表。
- 批量写入行情。
- 按标的和周期读取行情。
- 保存分析状态历史。
- 保存数据更新记录。

对外入口：

```python
def upsert_bars(bars: pd.DataFrame) -> None: ...

def load_bars(
    symbols: list[str],
    timeframe: str,
    start: date | None = None,
    end: date | None = None,
) -> pd.DataFrame: ...

def save_analysis_states(states: pd.DataFrame) -> None: ...

def load_analysis_states(
    symbol: str,
    timeframe: str,
    start: date,
    end: date,
) -> pd.DataFrame: ...
```

V1 只有 DuckDB 一个存储实现，不创建 `MarketDataRepository` 抽象接口。

## 6.4 `analysis.py`

这是研究逻辑的核心模块。

职责：

1. 从日线生成周线和月线。
2. 计算技术指标。
3. 识别趋势、顶部、底部、反弹和反转。
4. 形成多周期状态摘要。
5. 输出证据和数据完整度。

建议对外入口：

```python
def analyze_symbol(
    daily_bars: pd.DataFrame,
    minute_bars: pd.DataFrame | None,
    as_of: datetime,
) -> AnalysisResult:
    """分析单个标的，返回多周期特征和状态。"""


def analyze_universe(
    symbols: list[str],
    as_of: datetime,
) -> pd.DataFrame:
    """批量分析配置证券池。"""
```

内部可以有：

- `build_weekly_bars()`
- `build_monthly_bars()`
- `calculate_features()`
- `classify_trend()`
- `classify_top()`
- `classify_bottom()`
- `classify_rebound()`
- `classify_reversal()`

这些函数先放在同一个模块。只有某一部分确实变得复杂，再拆文件。

不要为每个状态建立一个独立类和目录。

## 6.5 `decision.py`

职责：

- 结合大盘环境、标的状态和日内特征。
- 识别正 T、反 T 或不交易。
- 检查交易时间、结算规则和可卖数量。
- 返回交易意图和原因。

对外入口：

```python
def evaluate_t_decision(
    market_state: dict,
    instrument_state: dict,
    intraday_features: dict,
    position: dict,
    instrument: Instrument,
    decision_time: datetime,
) -> TradeDecision:
    ...
```

`decision.py` 不下单、不修改 AKQuant 账户、不写 DuckDB。

它只回答：

- 当前是否有交易候选？
- 是正 T 还是反 T？
- 计划数量是多少？
- 哪些风险条件阻止交易？
- 为什么不交易？

## 6.6 `backtest.py`

职责：

- 读取回测数据。
- 构造 AKQuant Strategy。
- 在 `on_bar` 中调用 `decision.py`。
- 提交 AKQuant 订单。
- 通过订单和成交回调更新策略状态。
- 调用 AKQuant 回测。
- 保存结果和运行配置。

对外只需要：

```python
def run_backtest(
    symbol: str,
    start: date,
    end: date,
    settings: BacktestSettings,
) -> BacktestSummary:
    ...
```

不要再建立一套订单管理器、成交引擎和账户系统。

## 6.7 `report.py`

职责：

- 生成市场状态总览。
- 生成 ETF 和个股状态表。
- 展示交易决策及其证据。
- 展示 AKQuant 回测结果。
- 保存 HTML、CSV 和 JSON。

第一版用 Pandas 表格和简单 HTML 模板即可。不引入前端框架。

## 6.8 `cli.py`

只提供四个主要命令：

```bash
# 更新行情
python -m ashare.cli update

# 数据检查
python -m ashare.cli validate

# 生成状态分析
python -m ashare.cli analyze

# 运行回测
python -m ashare.cli backtest --symbol 512480.SH
```

报告可以在 `analyze` 和 `backtest` 完成后自动生成，不需要再建立复杂的任务调度系统。

---

# 7. 工程目录

```text
ashare-lite/
├── config/
│   ├── universe.yaml
│   └── settings.yaml
│
├── data/
│   └── market.duckdb
│
├── src/
│   └── ashare/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── market_data.py
│       ├── store.py
│       ├── analysis.py
│       ├── decision.py
│       ├── backtest.py
│       └── report.py
│
├── scripts/
│   └── update.sh
│
├── tests/
│   ├── test_market_data.py
│   ├── test_analysis.py
│   ├── test_decision.py
│   └── test_backtest.py
│
├── reports/
├── logs/
├── requirements.txt
└── README.md
```

不要在第一版提前创建：

- `domain/`
- `application/`
- `infrastructure/`
- `adapters/`
- `services/`
- `managers/`
- `engines/`
- `plugins/`

这些目录本身没有问题，但在当前项目规模下没有必要。若代码量和变更频率增加，再按真实职责拆分。

---

# 8. 数据设计：只保留必要的数据

## 8.1 核心表

V1 先保留三张表。

### `bars`

保存标准化行情。

| 字段 | 含义 |
|---|---|
| symbol | 证券代码 |
| timeframe | 1d / 5m |
| bar_time | K 线结束时刻 |
| trade_date | 交易日 |
| open | 开盘价 |
| high | 最高价 |
| low | 最低价 |
| close | 收盘价 |
| volume | 成交量 |
| amount | 成交额 |
| volume_unit | shares / lots / source_unit |
| price_basis | raw / adjusted |
| adjustment_factor | 可选复权因子 |
| source | baostock / cnequity_tdx |
| fetched_at | 拉取时间 |

主键：

```text
(symbol, timeframe, bar_time)
```

### `data_updates`

保存每次数据更新的结果。

| 字段 | 含义 |
|---|---|
| run_id | 更新批次 |
| symbol | 证券代码 |
| timeframe | 数据周期 |
| source | 数据来源 |
| requested_start | 请求起点 |
| requested_end | 请求终点 |
| actual_start | 实际返回起点 |
| actual_end | 实际返回终点 |
| row_count | 返回行数 |
| status | success / partial / failed |
| issue_summary | 数据异常摘要 |
| fetched_at | 更新时间 |

这张表用于回答：数据实际覆盖到哪里、是否发生缺口、来自哪个来源。

### `analysis_states`

保存每次分析结果，避免只保留当前状态。

| 字段 | 含义 |
|---|---|
| symbol | 证券代码 |
| timeframe | 月线 / 周线 / 日线 / 5m |
| as_of | 本次判断截止时间 |
| trend | 趋势方向 |
| top_stage | T1～T4 或空 |
| bottom_stage | B1～B5 或空 |
| rebound_stage | R1～R6 或空 |
| reversal | 方向和确认程度 |
| confidence | 定性置信等级 |
| evidence_json | 证据 |
| risk_json | 风险和失效条件 |
| rule_version | 状态规则版本 |

主键建议：

```text
(symbol, timeframe, as_of, rule_version)
```

回测订单、成交和绩效先保存到每次运行自己的结果目录，不急着全部拆成 DuckDB 业务表。

## 8.2 不提前保存特征快照

当前只有几十只标的，Pandas 可以一次计算所需的滚动指标。

第一版：

1. 从 DuckDB 读取行情。
2. 计算特征。
3. 计算状态。
4. 保存状态结果。
5. 释放 DataFrame。

如果后续重复分析导致耗时明显增加，再加入特征缓存。不要先为一个尚未出现的性能问题增加表、版本管理和失效机制。

## 8.3 价格口径

必须区分：

- 原始交易价格。
- 用于技术分析的复权价格。
- AKQuant 模拟成交价格。

建议：

- 行情表保留原始 OHLCV。
- 有复权因子时，分析模块生成复权序列。
- 技术分析使用连续价格序列。
- 成交模拟使用原始交易价格。
- 缺少复权因子时标记该段分析数据不完整，不静默混用。

不要把复权价格直接当成真实成交价。

## 8.4 成交量单位

- BaoStock 和 TDX 的成交量单位必须在适配层确认。
- CNEquity TDX 的 5 分钟成交量为股。
- TDX 日线成交量为手。
- 指数成交量不能直接按股票成交量规则换算。
- 开启 AKQuant `volume_limit_pct` 时，bar 成交量单位必须和订单数量单位一致。

CNEquity 5 分钟数据当前来源窗口约 491 个交易日。它不是从 2015 年开始的完整历史。系统必须保存实际覆盖范围。

参考：
- https://rootsunc.github.io/CNEquity/datasets/schema/
- https://rootsunc.github.io/CNEquity/en/datasets/schema/

## 8.5 增量更新

按 `框架.md` 执行：

```text
update_start = last_successful_bar_date - 10 calendar days
update_end   = latest_available_date
```

10 天是自然日重叠窗口，不是 10 个交易日。

处理规则：

- 重复数据通过主键 upsert，不重复追加。
- Provider 返回空数据时，不删除已有数据。
- 单个标的分钟数据失败，不应使全部日线更新失败。
- 每个标的和周期记录实际覆盖日期。
- CNEquity 只补分钟数据缺口，不默认安装和运行全量回填。

## 8.6 数据质量检查

V1 只做有明确价值的检查：

1. 重复主键。
2. OHLC 关系是否合法。
3. 成交量和成交额是否为负。
4. 时间戳是否落在交易时段。
5. 分钟线和日线成交量是否大体一致。

不要要求每个交易日必须有 48 根 5 分钟线。停牌、部分交易日和数据缺失会导致数量不同。

日线与分钟线成交量对账也不能一律要求完全相等。只有来源、单位和交易时段一致时，才进行严格比较。

---

# 9. 多周期和指标设计

## 9.1 周期生成

```text
日线
 ├── 月线
 ├── 周线
 └── 日线状态

5 分钟线
 └── 日内特征和做 T 判断
```

周线和月线由日线聚合，不单独向数据源请求。

聚合规则：

| 字段 | 规则 |
|---|---|
| open | 周期内第一根日线 |
| high | 周期内最高值 |
| low | 周期内最低值 |
| close | 周期内最后一根已完成日线 |
| volume | 周期内求和 |
| amount | 周期内求和 |

当前周、当前月未结束时，必须标记为未完成周期。历史某个时点的分析只能使用当时已完成或已出现的数据。

使用交易日历确定周/月边界，不要简单按自然日数量推算。

## 9.2 第一版指标

不堆叠指标。先保留每个维度中最有解释力的少量指标。

| 维度 | 第一版候选 | 主要用途 |
|---|---|---|
| 趋势 | MA、均线斜率、高低点结构 | 趋势方向 |
| 动量 | RSI、MACD Histogram | 动量增强或衰减 |
| 波动 | ATR、历史波动率 | 波动异常和风险 |
| 量能 | 成交量比、成交额变化 | 量能配合和卖压变化 |
| 价格结构 | 区间高低点、回撤、支撑压力 | 顶部和底部结构 |
| 相对强弱 | 相对上证、沪深300或行业 ETF 的收益 | 标的强弱 |
| 日内 | VWAP、区间高低点、同时间段量能 | 09:45 / 14:45 做 T 判断 |

不要求每个指标参与每个状态。每个指标必须回答一个明确的问题。

## 9.3 多周期状态

每个标的分别保存：

```text
月线状态
周线状态
日线状态
5 分钟状态（仅有分钟数据的标的）
```

多周期冲突只作为分析结果，不强行合并为一个状态。

示例：

```text
月线：上涨
周线：下跌
日线：底部构筑 B3
5 分钟：反弹启动 R2

多周期关系：短周期反弹与周线下跌趋势相反
```

## 9.4 指数分钟线限制

`框架.md` 已明确：BaoStock 不支持两个宽基指数的分钟线。

因此：

- 上证指数和沪深300：月线、周线、日线。
- ETF 和个股：按实际数据覆盖支持日线和 5 分钟线。
- 不为了填满报表而虚构指数 5 分钟状态。

## 9.5 市场宽度和外部环境

需求希望参考免费市场宽度数据和隔夜纳指环境，但没有锁定具体免费数据源。

V1 不建设独立的市场宽度服务。

- 找到可靠免费汇总数据时，作为可选输入。
- 找不到时，标记 `UNAVAILABLE`。
- 不能用最多 20 只自选股的涨跌家数冒充全市场宽度。
- 纳指隔夜表现可作为可选环境信息，不阻塞核心分析。

---

# 10. 状态识别：保留多维结果，简化实现

## 10.1 状态结果

`analysis.py` 对一个标的和周期输出一个结果：

```python
@dataclass
class StateResult:
    symbol: str
    timeframe: str
    as_of: datetime

    trend: str
    top_stage: str | None
    bottom_stage: str | None
    rebound_stage: str | None

    reversal_direction: str | None
    reversal_level: str | None

    confidence: str
    evidence: list[str]
    risks: list[str]
```

这只是结果数据结构，不代表需要为每个状态建立一个类。

## 10.2 五个维度独立判断

内部使用普通函数：

```python
trend = classify_trend(features)
top = classify_top(features, trend)
bottom = classify_bottom(features, trend)
rebound = classify_rebound(features, trend)
reversal = classify_reversal(features, trend)
```

五个维度可以同时存在。

例如：

- 下跌趋势 + B3 + R2 + 向上反转候选。
- 上涨趋势 + T1 + 无反弹 + 无向下反转确认。
- 震荡趋势 + B3 + R5。

## 10.3 不提前编造阈值

需求文档给出 T1～T4、B1～B5、R1～R6 的定性定义，但没有给出已经验证的数值阈值。

上一版示例中的：

- `min_support_count`
- `confirm_bars`
- `cooldown_bars`
- 证据组数量
- 固定置信度分数

都只是工程示例，不是需求或研究结论。

V1 不把这些示例直接变成正式规则。

正确步骤：

1. 把需求中的阶段含义写成规则说明。
2. 选少量特征作为初始证据。
3. 用历史行情逐段检查。
4. 记录误判和滞后。
5. 再决定是否需要连续确认、进入/退出阈值或防抖参数。

如果参数尚未验证，就标记为研究参数，不把它包装成已经可靠的交易规则。

## 10.4 置信等级

置信等级不是上涨概率，也不是策略胜率。

V1 只输出：

- HIGH
- MEDIUM
- LOW
- DATA_INSUFFICIENT

依据：

- 数据覆盖是否完整。
- 支持当前判断的证据是否充分。
- 不同证据是否明显冲突。

不输出未经校准的 `0.87` 之类伪概率。

## 10.5 状态历史

每次分析把 `StateResult` 保存到 `analysis_states`。

不再单独建设：

- state_snapshots
- state_transitions
- evidence_events
- state_confidence_history

需要复盘时，按 `symbol + timeframe + as_of` 查询即可。

---

# 11. 做 T 决策设计

## 11.1 状态与信号分离

```text
市场状态
   │
   ▼
标的状态
   │
   ▼
日内特征
   │
   ▼
交易条件
   │
   ▼
持仓和可卖数量检查
   │
   ▼
风险检查
   │
   ▼
正 T / 反 T / 不交易
```

底部 B3、反弹 R2 或向上反转候选都不是自动买入信号。

它们只是交易决策的环境信息。

## 11.2 正 T 和反 T

正 T：

1. 买入机动仓。
2. 卖出原有可卖底仓。
3. 如果卖出没有成交，必须接受实际净增持仓。
4. 新买入份额能否当天卖出，由该证券结算规则决定。

反 T：

1. 卖出已有可卖底仓。
2. 买回机动仓。
3. 如果买回没有成交，实际持仓会减少。
4. 买回份额的可卖时间由结算规则决定。

不要把两种交易简化成一个 buy/sell 布尔值。

## 11.3 决策时点

只在：

- 09:45
- 14:45

评估是否产生交易意图。

5 分钟 bar 的时间戳必须统一为 K 线结束时刻。

例如：

- 09:35 bar 表示 09:30–09:35。
- 09:45 bar 表示 09:40–09:45。
- 14:45 bar 表示 14:40–14:45。

09:45 决策只读取 `bar_time <= 09:45` 的已完成数据。14:45 同理。

当日收盘日线只能在收盘后用于下一次决策，不能提前用于当天 09:45 或 14:45。

## 11.4 决策结果

```python
@dataclass
class TradeDecision:
    symbol: str
    decision_time: datetime
    action: str             # BUY / SELL / NO_TRADE
    t_mode: str             # POSITIVE_T / NEGATIVE_T / NONE
    quantity: int
    reason: list[str]
    risk_checks: list[str]
```

V1 不需要复杂的决策对象层级。

如果不交易，也要给出原因，例如：

- 5 分钟数据不完整。
- 日线状态和日内方向冲突。
- 可卖数量不足。
- 证券结算规则未知。
- 风险条件不满足。
- 当前没有明确的交易优势。

## 11.5 底仓和机动仓

在 AKQuant Strategy 中维护最少的状态：

```text
base_position
tactical_position
pending_order_id
order_purpose_by_id
```

提交订单时记录订单用途（BASE / TACTICAL）；通过 `on_order` 和 `on_trade` 回调更新。若回调中没有直接返回用途，就用 `order_id` 查本地的小型映射表。

不要在下单时立即修改最终持仓。只有成交回调才能反映实际成交数量。

可卖数量优先读取 AKQuant 的可用持仓接口，并由 T+1 风控检查兜底。

---

# 12. AKQuant 集成：V1.1 的重要修正

这部分依据锁定版本 `akquant==0.3.75` 的 API 文档和源码说明，而不是直接照搬当前 main 分支的最新接口。

## 12.1 使用 AKQuant 已有能力

使用：

- `run_backtest`
- `Strategy`
- `on_bar`
- `on_order`
- `on_trade`
- `InstrumentConfig`
- `NextOpen`
- `NextClose`
- `broker_profile`
- `trading_calendar`
- `t_plus_one`
- `lot_size`
- `volume_limit_pct`

V1 不实现自己的 Broker、Matcher 或 Portfolio。

## 12.2 T+1 的实际限制

AKQuant 0.3.75 中：

- `t_plus_one` 是 `run_backtest` 级别的设置。
- 它不是逐证券的 T+1 配置。
- `lot_size` 可以按标的设置。
- 部分费用可以通过 `InstrumentConfig` 按标的设置。
- 不能由此推断 T+1 也可以按标的设置。

因此：

**V1 默认一个证券单独运行一次回测。**

```text
512480.SH  → 单独回测，根据该 ETF 的实际规则设置 T+1
515880.SH  → 单独回测，根据该 ETF 的实际规则设置 T+1
562500.SH  → 单独回测，根据该 ETF 的实际规则设置 T+1
股票        → 单独回测，设置 T+1
```

如果多个标的的结算规则相同，也可以组成一组回测。

如果未来要求在同一个共享现金账户中同时持有 T+0 和 T+1 标的，需要重新评估 AKQuant 版本或定制执行模型。V1 不提前开发外部库存引擎。

## 12.3 必须传入交易日历

AKQuant 0.3.75 文档说明：如果没有传入 `trading_calendar`，中国市场可能按工作日推算交易日，节假日也会被当作交易日。

这会影响：

- T+1 解冻日期。
- 日终结算。
- 节假日前后的交易。
- 周期和回测日期。

因此，每次 A 股回测都要传入真实交易日列表。优先从可用的免费交易日数据生成，不要依赖工作日推算。

## 12.4 成交时点

09:45 或 14:45 的决策使用刚结束的 5 分钟 bar。

建议基线：

```python
from akquant import NextOpen

result = akquant.run_backtest(
    data=data,
    strategy=MyStrategy,
    symbols=symbol,
    freq="5min",
    fill_policy=NextOpen(),
    trading_calendar=trade_dates,
    t_plus_one=instrument_t_plus_one,
    # 费用按当前标的配置显式传入。
    # 股票可使用适用的股票 broker_profile；
    # ETF 不要直接套用股票印花税模板。
    commission_rate=fee_config.commission_rate,
    min_commission=fee_config.min_commission,
    stamp_tax_rate=fee_config.stamp_tax_rate,
    transfer_fee_rate=fee_config.transfer_fee_rate,
    slippage=fee_config.slippage,
    lot_size=instrument.lot_size,
)
```

上面是调用结构示例，不是完整可直接运行代码。实际 AKQuant 0.3.75 参数组合必须以锁定版本的 API 为准。

理由：

- 策略在 09:45 bar 完成后才知道该 bar 的收盘数据。
- `NextOpen()` 使用下一根 bar 的开盘价。
- 不能用生成信号的同一根 bar 的收盘价假装成交。

`NextClose()` 可以作为另一种成交假设做敏感性对照。

必须通过一个最小集成测试，确认 AKQuant 0.3.75 的 `freq`、bar 时间戳和 `NextOpen()` 行为与当前数据源的 bar 标签一致。

## 12.5 成交量限制

AKQuant 的 `volume_limit_pct` 默认不限制成交量。

如果要模拟成交容量，应显式设置参与率：

```python
volume_limit_pct = configured_participation_rate
```

参与率由研究配置决定，不在设计文档中随意指定一个看似精确的数字。

特别注意：bar 成交量单位必须与订单数量单位相同。

## 12.6 费用

每次回测必须显式配置：

- 佣金率。
- 最低佣金。
- 印花税。
- 过户费。
- 滑点。
- 最小交易单位。

不要依赖 AKQuant 默认值。0.3.75 文档明确说明，默认可能不计交易成本且不开 T+1。

股票印花税在 2023-08-28 前后发生变化。0.3.75 的单次 `stamp_tax_rate` 是运行级费率，不能直接假设它会按历史日期自动变化。

V1 处理原则：

1. 先验证锁定版本是否支持按成交日期变化的费用模型。
2. 如果不支持，跨越税率调整日期的回测必须明确拆分费率区间或限制回测区间。
3. 不得把一个当前费率应用到所有历史年份后，仍称结果为完整真实费用回测。
4. 如果拆分回测无法保持资金和持仓连续，就分别报告区间结果，不伪造连续净值。

ETF 的交易费用按具体产品和券商规则配置，不能直接套用股票费率。

---

# 13. 回测研究方法

## 13.1 状态识别和交易策略分开评价

状态识别回答：

- T1 之后是否出现趋势转弱？
- B3 是否区分了底部构筑和下跌中继？
- R3 之后反弹是否延续？
- 向上反转确认后，趋势是否真正改变？

交易策略回答：

- 交易收益如何？
- 成本后是否仍有收益？
- 回撤如何？
- 交易次数是否足够？
- 不同市场状态下是否稳定？

不要把“状态识别正确率”直接当成“交易胜率”。

## 13.2 回测指标

至少输出：

- 净收益。
- 最大回撤。
- 胜率。
- 平均盈利。
- 平均亏损。
- 盈亏比。
- Profit Factor。
- 交易次数。
- 交易成本。
- 不同市场状态下的表现。

胜率不是唯一评价标准。

## 13.3 防止未来函数

每次决策记录：

```text
decision_time
data_cutoff
state_as_of
execution_time
execution_price
```

必须满足：

- 09:45 不读取 09:50 之后的数据。
- 14:45 不读取 15:00 收盘价。
- 周线和月线只使用当时已经完成的数据。
- 不用未来最高价和最低价回填历史状态。
- 生成信号的 bar 不得同时作为成交 bar。

## 13.4 Prefix Invariance 测试

这是必须保留的测试。

对任意历史时间点 T：

1. 使用完整历史数据计算 T 时刻状态。
2. 截断数据，只保留 `<= T` 的记录。
3. 再次计算 T 时刻状态。
4. 两次状态和特征应一致。

如果不一致，检查：

- 是否读取了未来数据。
- 是否使用了全样本统计量。
- 周/月线是否错误使用完整周期。
- rolling 窗口是否对齐错误。

## 13.5 避免过拟合

- 先提出一个具体假设。
- 一次只调整少量参数。
- 不用随机切分时间序列。
- 保留独立测试区间。
- 需要调参时再使用 Walk-Forward。
- 不要反复使用最终测试区间调参。
- 最近一个月和三个月用于观察，不作为唯一验证区间。

第一版不需要复杂网格搜索或机器学习。

---

# 14. 报告设计

第一版只需要两个主要报告。

## 14.1 市场与标的状态报告

内容：

- 上证指数和沪深300状态。
- 半导体、通信、机器人 ETF 状态。
- 自选股状态。
- 月线、周线、日线和可用的 5 分钟状态。
- 顶部、底部、反弹和反转阶段。
- 相对强弱。
- 主要证据和风险因素。
- 与上一次分析相比的变化。
- 市场宽度数据是否可用。

## 14.2 回测报告

优先使用 AKQuant 已有报告能力，再补充必要摘要。

内容：

- 回测区间。
- 证券和周期。
- 初始资金。
- 费用和滑点。
- 成交模式。
- T+1 配置。
- 净收益、最大回撤、胜率、盈亏比。
- 交易记录。
- 状态分组结果。

每次运行保存：

```text
reports/
└── backtests/
    └── 2026-11-08_512480_5m_run001/
        ├── metadata.json
        ├── trades.csv
        ├── metrics.json
        └── report.html
```

不需要先建立一套报告数据库。

---

# 15. CLI 和每日运行

## 15.1 命令

```bash
# 全量首次采集
python -m ashare.cli update

# 只更新日线
python -m ashare.cli update --daily-only

# 只更新分钟线
python -m ashare.cli update --minute-only

# 数据检查
python -m ashare.cli validate

# 生成状态分析
python -m ashare.cli analyze --as-of 2026-11-06

# 单标的回测
python -m ashare.cli backtest \
  --symbol 512480.SH \
  --timeframe 5m \
  --start 2025-01-01
```

## 15.2 cron

继续沿用 `框架.md` 的收盘后更新方式：

```cron
CRON_TZ=Asia/Shanghai
30 17 * * 1-5 /srv/ashare/ashare-lite/scripts/update.sh
```

`update.sh` 只需要：

1. 激活虚拟环境。
2. 加载配置。
3. 获取一个文件锁，防止任务重叠。
4. 执行增量更新。
5. 执行数据校验。
6. 写日志。
7. 退出。

不需要 Airflow 或任务调度平台。

---

# 16. 测试设计

测试要覆盖真正会让结果出错的地方，不为每个函数建立大量测试文件。

## 16.1 数据测试

- 证券代码标准化。
- 时间戳和时区。
- 成交量单位。
- OHLC 合法性。
- 重复数据 upsert。
- 10 天重叠更新。
- CNEquity 分钟数据补缺。
- 周线/月线聚合边界。

## 16.2 分析测试

- 上涨趋势样本。
- 下跌趋势样本。
- 顶部形成样本。
- 底部构筑样本。
- 反弹启动和失败样本。
- 反转候选和失败样本。
- 多周期状态冲突。
- 当前未完成周线/月线不泄漏未来数据。

## 16.3 决策测试

- 09:45 只读到 09:45。
- 14:45 只读到 14:45。
- 正 T。
- 反 T。
- 无交易。
- 可卖数量不足。
- 结算规则未知。
- 订单部分成交。
- 撤单后状态正确。

## 16.4 AKQuant 集成测试

必须有最小端到端用例：

1. 一只 T+1 股票。
2. 一只已确认交易规则的 T+0 ETF。
3. 一只已确认交易规则的 T+1 ETF（如果证券池中存在）。
4. 一笔买入。
5. 一笔卖出。
6. 一笔未成交或部分成交委托。
7. 交易费用和滑点生效。
8. 真实交易日历生效。
9. 订单、成交和持仓数量一致。

---

# 17. 开发顺序

不要一次性让 Agent 生成所有模块。

| 阶段 | 实现范围 | 验收 |
|---|---|---|
| P0 | 工程骨架、配置、DuckDB、BaoStock 日线 | 两个指数、三个 ETF 和自选股日线入库 |
| P1 | 5 分钟数据、CNEquity 补缺、数据校验 | 实际覆盖范围和成交量单位正确 |
| P2 | 周/月聚合、基础指标、多周期对齐 | 时间边界和 Prefix Invariance 通过 |
| P3 | 五维状态识别和历史状态保存 | 能解释每个阶段的证据和变化 |
| P4 | 09:45/14:45 决策、正T/反T | 决策时间和可卖数量正确 |
| P5 | AKQuant 回测、费用、滑点、T+1 | 订单、成交和持仓一致 |
| P6 | 报告、cron、连续运行 | 连续 10 个交易日更新成功 |

每个阶段要求 Agent：

1. 先读 `需求.md`、`框架.md` 和本设计。
2. 只实现当前阶段。
3. 不擅自更换技术栈。
4. 不增加没有明确收益的依赖。
5. 先写测试，再实现关键逻辑。
6. 运行测试并报告真实结果。
7. 说明修改文件和未解决问题。
8. 不把未运行的测试写成通过。

---

# 18. 编码前必须记录的未决事项

这些问题不需要阻塞基础工程，但不能被代码悄悄假设。

| 事项 | 当前情况 | V1 处理 |
|---|---|---|
| 自选股上限 | 需求多数位置和框架写 20，一处写 30 | 默认 20，配置化 |
| ETF 代码 | 框架给出默认值，需求允许用户配置 | 放 YAML |
| ETF T+0/T+1 | 需要按实际基金规则确认 | 未确认前不做 T |
| 市场宽度来源 | 尚未锁定免费来源 | 可选，不伪造 |
| 隔夜纳指数据 | 尚未锁定来源 | 可选，不阻塞 |
| 实际佣金 | 框架给出示例值，不一定等于账户费率 | 由用户配置 |
| 历史印花税 | 2023-08-28 前后不同 | 先验证 AKQuant 的日期费率能力 |
| 复权因子 | 需要检查数据源覆盖 | 缺失时标记数据不完整 |
| 分钟数据历史 | BaoStock 和 TDX 覆盖不同 | 保存真实起止日期 |
| AKQuant 版本 | 框架锁定 0.3.75，上游已有新版本 | V1 不自动升级 |

---

# 19. 最终验收标准

## 数据

- [ ] 两个指数日线正常更新。
- [ ] 三只 ETF 日线正常更新。
- [ ] 配置的个股日线正常更新。
- [ ] ETF 和个股 5 分钟线按实际覆盖范围保存。
- [ ] CNEquity 只在需要时补分钟数据。
- [ ] 重复更新不产生重复 K 线。
- [ ] 成交量单位明确。
- [ ] 复权口径明确。
- [ ] 没有未解释的 OHLC 异常。

## 分析

- [ ] 月线、周线、日线正确聚合。
- [ ] 五个状态维度独立输出。
- [ ] 每个状态有证据和风险说明。
- [ ] 不同周期分别保存。
- [ ] 当前未完成周线/月线不泄漏未来数据。
- [ ] 市场宽度缺失时明确标记。

## 交易和回测

- [ ] 09:45 和 14:45 只读取已完成数据。
- [ ] 正 T 和反 T 分别处理。
- [ ] 底仓和机动仓能够追踪。
- [ ] T+0/T+1 按证券规则运行。
- [ ] AKQuant 使用真实交易日历。
- [ ] 费用和滑点显式设置。
- [ ] 信号不在同一根 bar 的收盘价成交。
- [ ] 订单和成交回调正确。
- [ ] Prefix Invariance 通过。
- [ ] 回测结果可复现。

## 运行

- [ ] CLI 可以完成更新、校验、分析和回测。
- [ ] cron 可以每日更新。
- [ ] 更新任务不会重叠写入。
- [ ] 连续 10 个交易日更新成功。
- [ ] 可以生成 HTML 回测报告。

---

# 20. 最终架构判断

V1.1 的核心不是模块数量，而是每个模块都有明确、稳定的职责：

| 模块 | 只负责什么 |
|---|---|
| `market_data.py` | 获取和标准化行情 |
| `store.py` | DuckDB 读写 |
| `analysis.py` | 指标、多周期和五维状态识别 |
| `decision.py` | 正T、反T和不交易的决策 |
| `backtest.py` | AKQuant 回测集成 |
| `report.py` | 报告生成 |
| `config.py` | 配置读取和校验 |
| `cli.py` | 命令入口和流程组织 |

这套结构遵循高内聚、低耦合和深模块原则：

- 业务逻辑集中在少数模块。
- 纯计算函数尽量无副作用。
- 外部数据源和 AKQuant 调用集中在边缘。
- 不为只有一个实现的模块建立抽象接口。
- 不把每个名词都变成类。
- 不把未来可能需要的功能提前做出来。

**建议先实现 P0～P2。** 在行情、时间周期和特征计算可靠之前，不要急着优化状态识别，更不要急着开发做 T 策略。

系统应先做到：数据正确、时间正确、状态可解释、成交假设透明。之后再通过历史样本决定哪些规则值得保留。
