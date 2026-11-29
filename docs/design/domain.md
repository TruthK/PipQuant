# 领域语言

## 核心名词

| 代码中的名字 | 业务含义 | 约束 |
|---|---|---|
| `Instrument` | 一个指数、ETF 或股票 | `symbol` 统一为 `代码.交易所` |
| `asset_type` | `index` / `etf` / `stock` | 指数不支持分钟线 |
| `settlement_mode` | `T0` / `T1` / `UNKNOWN` | ETF 必须显式配置；`UNKNOWN` 不做 T |
| `settlement_confirmed` | 用户是否确认了该证券的结算规则 | ETF 必须为 `true` 才允许做 T |
| `lot_size` | 最小交易单位 | 默认 100 |
| `bar` | 一根标准化 K 线 | 日线 15:00 结束；5 分钟线为结束时刻 |
| `timeframe` | `1M` / `1w` / `1d` / `5m` | 周线和月线由日线聚合 |
| `trend` | 上涨、下跌、震荡、状态不明 | 每个标的、每个周期独立判断 |
| `top_stage` | T1～T4 | 顶部是过程，不是历史最高点 |
| `bottom_stage` | B1～B5 | 底部是过程，不是历史最低点 |
| `rebound_stage` | R1～R6 | 只描述下跌趋势中的反弹；R5 衰竭、R6 失败，只有 R5 可作为反 T 新开仓背景 |
| `reversal_direction` | UP / DOWN | 反转独立于顶部和底部阶段 |
| `reversal_level` | WATCH / CANDIDATE / EARLY_CONFIRMED / CONFIRMED / FAILED | 观察、候选、初步确认、确认、失败 |
| `confidence` | HIGH / MEDIUM / LOW / DATA_INSUFFICIENT | 不是上涨概率 |
| `base_position` | 长期底仓 | T 交易的卖出来源 |
| `tactical_position` | 日内机动仓 | 当日新买入或卖出的差额 |
| `sellable` | 可卖数量 | 由结算规则和 AKQuant 风控决定 |
| `POSITIVE_T` | 正 T：先买，再卖原有可卖底仓 | 买入和卖出可以分时完成 |
| `NEGATIVE_T` | 反 T：先卖可卖底仓，再买回 | 不涉及融券做空 |
| `data_cutoff` | 本次判断实际使用的最后数据时刻 | 不得晚于 `decision_time` |
| `state_as_of` | 本次交易意图依据的状态时间 | 写入决策记录，便于追溯 |
| `executed` | 该决策是否真的提交订单 | 14:45 的意图为 `false` |

## 状态组合

五个维度不是互斥状态。一个合法结果可以是：

```text
主状态：下跌趋势
辅助状态：底部构筑 B3、反弹 R2
反转：向上候选，尚未确认
置信：MEDIUM
```

`StateResult.primary_state` 取趋势，`auxiliary_states` 列出顶部、底部、反弹和反转阶段。报告和 JSON 同时输出两者。

另一个合法结果是：

```text
主状态：震荡
辅助状态：顶部 T2
置信：HIGH
```

顶部完成 T4 和下跌趋势可以同时出现。底部完成 B5 和上涨趋势可以同时出现。以下组合视为冲突，系统降低置信等级并写入风险说明：

- T1 或 T2 与 B1～B5 同时出现。
- T3 与 B3～B5 同时出现。
- 趋势上涨与 B1～B3 同时出现。
- 趋势下跌与 T1 或 T2 同时出现。

## 周期

| 周期 | 代码 | 用途 |
|---|---|---|
| 月线 | `1M` | 长期趋势、大级别顶部和底部 |
| 周线 | `1w` | 中期趋势、波段顶部和底部 |
| 日线 | `1d` | 短中期波段、反弹和反转 |
| 5 分钟 | `5m` | 日内波动、做 T 和执行判断 |

周线和月线只用已经完成的周期。当前周、当前月标记为未完成，不进入状态判断。这样避免用不完整周期回填历史。

## 有界上下文

| 上下文 | 代码位置 | 负责 | 不负责 |
|---|---|---|---|
| 配置 | `shared/config.py` | 证券池、结算、费用、回测默认值 | 行情和状态 |
| 行情 | `market_data/` | 取数、标准化、单位、覆盖范围 | 指标和状态 |
| 存储 | `storage/` | DuckDB 和状态映射 | 业务判断 |
| 分析 | `analysis/` | 指标、周期聚合、五维状态、事后评价 | 订单和账户 |
| 决策 | `decision.py` | 交易意图、风险条件、仓位预算 | 成交和持仓记账 |
| 执行 | `backtest/` | 订单、成交、费用、T+1 | 重新判断市场状态 |
| 评价 | `analysis/evaluation.py` | 用事后数据评价历史信号 | 回写状态或修改策略 |
| 报告 | `report.py` | 展示结果 | 重新计算策略 |
| 能力插件 | `plugins/<name>/` | 独立 Agent 能力 | 修改核心行情和状态 |

上下文之间用 `StateResult`、`IntradayFeatures`、`PositionSnapshot`、`DecisionContext`、`TradeDecision` 和数据库记录传递结果。跨上下文不使用无类型 dict 作为业务契约。

`shared/` 是共享内核；`storage/` 是持久化适配层。能力插件只通过包根接口使用核心能力，不能写 `bars` 和 `analysis_states`。

## 不变量

1. `data_cutoff <= decision_time`。决策层发现最后一根 bar 晚于决策时间，直接拒绝。
2. 09:45 决策只能读 `bar_time <= 09:45` 的数据。14:45 同理。
3. 周线、月线只使用已完成周期。
4. 生成信号的 bar 不用于同一根 bar 成交。回测使用 `NextOpen`。
5. 结算规则为 `UNKNOWN` 时不产生 T 决策，也不运行回测。
6. ETF 没有 `settlement_confirmed: true` 时不产生 T 决策。
7. 正 T 和反 T 都必须有可卖底仓。可卖数量不足时返回 `NO_TRADE`，不修改账本。
8. 原始价格和复权价格分开。技术分析使用复权序列，成交使用原始价格。
9. 成交量单位和订单数量单位必须一致。单位或来源不一致时不做成交量对账。
10. 数据源返回空数据时，不删除已有数据。
11. 单个标的或单个周期失败，不影响其他标的和日线更新。数据源返回的字段不符合 bar 契约时，只把该标的/周期记为 `WRITE_ERROR`，不中止整批更新。
12. 14:45 可以形成交易意图，但不新开当日无法平仓的 T。
13. 写入 `bars` 时 `source`、`volume_unit`、`price_basis`、`adjustment_factor` 必填，不能用 BaoStock 或 1.0 默认值冒充未知来源和未知单位。

## 为什么没有复杂领域模型

这个系统的核心是“按历史数据计算状态”和“按市场规则模拟成交”。它没有多用户、长生命周期聚合、跨对象一致性或复杂工作流。

因此：

- `StateResult` 是值对象，不是实体。
- `TradeDecision` 是值对象，不是订单。
- `Instrument` 是值对象，配置加载时完成校验。
- DuckDB 是持久化适配器，不包装成 Repository。
- AKQuant 是执行适配器，不复制成第二套订单系统。

这些取舍减少了认知负担，同时保留了影响金融计算正确性的规则。
