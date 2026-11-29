# 扩展与插件

系统只保留三个真实扩展点。每个扩展点都有明确的接口和注入方式，不建设通用插件注册表。

## 行情源

接口：`ashare.market_data.MarketDataSource`。

```python
class MySource(MarketDataSource):
    def fetch_daily(self, instrument, start, end): ...
    def fetch_minutes(self, instrument, start, end): ...

update_market_data(config, source=MySource())
```

实现要求：

- 返回标准化 bar，字段与 `store.bars` 一致。
- 声明 `source_name`，该值写入 `data_updates.source`，来源不能冒充 BaoStock。
- 负责自己的登录和会话。
- 不删除已有数据，增量窗口由 `update_market_data` 控制。
- 成交量单位必须写入 `volume_unit`。

现有适配器：`BaoStockSource`。测试使用 `FakeSource`，两者都实现同一个 ABC。

## 交易策略

接口：`ashare.backtest.TradePolicy`，配合 `BrokerPort`。

```python
from ashare.backtest import BrokerPort, TradePolicy


class MyPolicy(TradePolicy):
    def on_bar(self, bar, broker: BrokerPort) -> None:
        order_id = broker.place_order("BUY", 100, "MY_PLUGIN")
        self.decisions.append({"action": "BUY", "order_id": order_id})


run_backtest(config, "512480.SH", policy_factory=MyPolicy)
```

契约：

- 策略只通过 `BacktestDeps` 读取行情和配置，不访问 DuckDB。
- `on_bar` 收到 `BarEvent`，`on_trade` 收到 `TradeEvent`，`on_order` 收到 `OrderEvent`。策略不读取 AKQuant 对象。
- 这些类型和 `TradePolicy`、`BrokerPort`、`BacktestDeps` 都从 `ashare.backtest` 包根导入。
- 下单只调用 `BrokerPort.place_order`，不直接改持仓。
- 成交和订单状态通过 `on_trade` 和 `on_order` 更新本地状态。
- 决策写入 `self.decisions`，警告写入 `self.warnings`。
- 信号只读 `bar_time <= broker.now` 的数据。
- 费用、滑点、T+1 由 runner 和 AKQuant 处理，策略不重复扣费。

现有策略：`TTradePolicy`（5 分钟做 T）和 `StateBaselinePolicy`（日线基线）。`tests/test_backtest.py` 有一个 `BuyOncePolicy`，通过 `policy_factory` 走完整回测，证明该接口可用。

## Agent 能力（插件）

类似知乎市场情报的 Agent 能力是独立限界上下文，以插件形式放在一级目录 `plugins/<name>/`，不是核心子包。

第一个实现：`plugins/zhihu_intel/`。插件自己的文档见 `plugins/zhihu_intel/README.md` 和 `plugins/zhihu_intel/docs/`。

### 插件接口

插件是可安装的 Python 包，在 `pyproject.toml` 声明入口点：

```toml
[project.entry-points."ashare.plugins"]
zhihu_intel = "zhihu_intel.cli:register"
```

`register(subparsers)` 添加自己的子命令，并在子 parser 上设置 `plugin_run`：

```python
def register(subparsers) -> None:
    parser = subparsers.add_parser("zhihu-intel", help="...")
    parser.set_defaults(plugin_run=run)
```

核心 `cli.py` 用 `importlib.metadata.entry_points(group="ashare.plugins")` 延迟发现；插件命令直接分发，不加载行情配置。安装方式：

```bash
.venv/bin/pip install -e plugins/zhihu_intel
```

没有通用插件注册中心、版本协商或事件总线。第二个插件只需新增一个一级目录和一个入口点，核心零改动。

后续 Pi 相关能力沿用同一机制：`plugins/<name>/` + `ashare.plugins` 入口点。需要 Agent 时，用 Pi CLI 加载仓库根 `skills/<name>/`；核心不感知 Pi 的存在。插件不依赖 `pi-ai-python`，也不在自己的包内复制 Agent Loop。

### 目录约定

```text
plugins/<name>/
├── pyproject.toml      # 入口点与依赖
├── README.md
├── config/             # 可提交的示例配置；真实配置在 workspace/config
├── docs/               # 架构、契约、运维
├── src/<package>/      # 代码
└── tests/

skills/<name>/
├── SKILL.md            # Pi 按需加载
├── references/         # 详细资料
└── scripts/            # Agent 可调用的脚本
```

第三方抓取器放在 `third_party/<name>/`，固定版本并记录补丁清单（`VENDORED.md`）。

### 边界规则

- 不写 `bars`、`analysis_states` 和 `market.duckdb`；插件产物放自己的目录。
- 不导入 `decision`、`backtest`、`report` 的内部实现；只复用共享内核的约定。
- 不把抓取、Pi 调用和邮件逻辑塞进 `market_data` 或 `analysis`。
- 失败写进插件日志和 stderr，不冒充核心数据；不建第二套运行档案。
- 敏感信息只来自插件自己的 YAML；插件不读取环境变量，含密钥的文件不得提交。
- 核心测试通过 Fake 入口点验证注册与分发，不依赖插件是否安装。

### 在核心测试中模拟插件

`tests/test_plugins.py` 用 `monkeypatch` 替换 `_plugin_entry_points`，验证：

- 插件子命令被注册；
- `plugin_run` 返回码直接透传；
- 插件注册失败在启动阶段显式报错。

以后新增插件时，为插件自己的测试保留同样的边界：抓取、Pi、数据和邮件都用 Fake 或本地脚本，主链路不访问真实服务。Pi 的外部命令用一个本地可执行脚本模拟，测试只断言命令参数、最小环境和输出契约。

## 外部情报注入（未实现）

未来 Agent 能力需要把情报注入核心分析时，使用一个可选值对象，不修改分析规则：

```python
@dataclass(frozen=True)
class ExternalBrief:
    source: str
    as_of: datetime
    facts: tuple[str, ...]
    confidence: str
```

核心只做三件事：校验 `as_of` 不晚于分析时点、写入状态证据、在报告中单独标注来源。当前没有第二个消费者，因此只记录契约，不写代码。

## 为什么没有通用插件注册表

- 通用注册表需要配置格式、加载顺序、版本兼容、失败隔离和权限边界。
- 现在只有两个真实数据源适配器（BaoStock、测试 Fake）、两个真实策略适配器（T、日线基线）和一个插件（知乎情报）。
- 入口点发现已经覆盖“安装即注册”的需求；再建注册中心只是重复 `importlib.metadata`。
- 插件内部仍保持窄接口（模型、搜索、爬虫、存储、邮件五个端口），不建设插件之间的依赖机制。

## 新增扩展的完成标准

1. 实现对应 ABC 或 Protocol，不修改核心调用方。
2. 增加契约测试，至少覆盖正常路径和一个失败路径。
3. 不引入未来数据，不复制费用和 T+1 逻辑。
4. 更新本文档和 `docs/design/architecture.md`。
5. 在本地 `workspace/research/` 记录实验或运行结果（如果影响策略结论），不提交。
