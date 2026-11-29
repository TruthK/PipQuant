# 1. 最终方案

我把工程范围固定下来，不再增加新的框架。



方案收口

&#x20;BaoStock + DuckDB + AKQuant



| 模块    | 选型           | 职责                 |
| ----- | ------------ | ------------------ |
| 行情采集  | BaoStock     | 日线、5分钟线            |
| 数据存储  | DuckDB       | 本地行情数据库            |
| 策略回测  | AKQuant      | A股交易规则、回测、报告       |
| 分钟线备选 | CNEquity TDX | BaoStock 分钟历史不足时使用 |

不引入 Redis、Kafka、Airflow、Kubernetes，也不做全市场数据采集。

## 2. 证券池配置

我先给三个 ETF 选定默认代码：

| 类型  | 代码        | 名称     | 采集周期   |
| --- | --------- | ------ | ------ |
| 指数  | 000001.SH | 上证指数   | 日线     |
| 指数  | 000300.SH | 沪深300  | 日线     |
| ETF | 512480.SH | 半导体ETF | 日线、5分钟 |
| ETF | 515880.SH | 通信ETF  | 日线、5分钟 |
| ETF | 562500.SH | 机器人ETF | 日线、5分钟 |
| 个股  | 自定义       | 最多20只  | 日线、5分钟 |

这三个 ETF 代码均有对应的交易所基金资料。

[image](https://www.google.com/s2/favicons?domain=https://www.sse.com.cn\&sz=32)

上海证券交易所+2



个股不预先替你选择，直接在配置文件中添加即可。

## 3. 数据采集策略

这里需要特别说明一个实际限制。

BaoStock 不支持指数分钟线。 因此两个宽基只采集日线，分钟线只针对 ETF 和自选股。

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



数据历史范围这样处理：

| 数据      | 首次请求起点     | 实际策略         |
| ------- | ---------- | ------------ |
| 指数日线    | 2015-01-01 | 尽可能回溯        |
| ETF日线   | 2015-01-01 | 尽可能回溯        |
| 个股日线    | 2015-01-01 | 尽可能回溯        |
| ETF 5分钟 | 2015-01-01 | 先尝试 BaoStock |
| 个股5分钟   | 2015-01-01 | 先尝试 BaoStock |

这里的 2015 年是请求起点，不代表 BaoStock 一定能返回从 2015 年开始的全部分钟数据。

如果 BaoStock 的 5 分钟历史不够，再启用 CNEquity。

CNEquity 的 TDX 5 分钟数据源当前历史窗口约为 491 个交易日，约两年，而不是无限历史。

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



我的处理原则是：

1. 不重复采集相同数据。
2. 不因为一个 ETF 分钟数据为空，就让整个任务失败。
3. 记录每个标的实际覆盖起止日期。
4. 通过日线与分钟线成交量对账，发现缺失和单位问题。
5. 每次增量更新向前重叠 10 个自然日，避免遗漏修订数据。

## 4. 工程目录

我已经整理了一份 Linux 工程模板。

ashare-lite-linux.zip

10个文件 · Python源码、YAML配置、安装说明、回测示例

已生成

下载完整 Linux 工程

工程结构：

```
ashare-lite/
├── config/
│   └── universe.yaml
├── data/
│   └── market.duckdb
├── src/
│   ├── common.py
│   ├── fetch_baostock.py
│   ├── validate.py
│   ├── backtest.py
│   └── import_cne_minutes.py
├── scripts/
│   └── update.sh
├── reports/
├── logs/
└── requirements.txt
```

其中：

- `fetch_baostock.py`：行情采集和增量更新。
- `common.py`：DuckDB 数据库读写。
- `validate.py`：数据质量检查。
- `backtest.py`：AKQuant 回测示例。
- `import_cne_minutes.py`：可选的 TDX 分钟数据导入。

Python 文件已经通过静态语法检查，但尚未在你的服务器上完成真实数据源的端到端测试。

## 5. Linux 安装与首次运行

建议 Ubuntu 22.04/24.04，Python 3.10+，优先使用 Python 3.11 或 3.12。

```
sudo apt update
sudo apt install -y \
    python3 python3-venv python3-pip \
    build-essential unzip

unzip ashare-lite-linux.zip
cd ashare-lite

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

依赖版本已经锁定主要框架：

```
baostock==0.9.4
duckdb>=1.4,<2
pandas>=2.2,<3
PyYAML>=6,<7
akquant==0.3.75
```

AKQuant 已提供 PyPI 安装包，正常情况下不需要单独编译 Rust 引擎。

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



### 修改个股配置

编辑：

```
vim workspace/config/universe.yaml
```

添加：

```
  - code: "600519.SH"
    name: "贵州茅台"
    kind: "stock"
    minute: true

  - code: "300750.SZ"
    name: "宁德时代"
    kind: "stock"
    minute: true
```

最多添加 20 只。

### 首次采集

```
# 全部采集
python -m src.fetch_baostock

# 仅日线
python -m src.fetch_baostock --daily-only

# 仅分钟线
python -m src.fetch_baostock --minute-only
```

正常情况下会看到：

```
[OK] 1d 000001.SH rows=...
[OK] 1d 000300.SH rows=...
[OK] 1d 512480.SH rows=...
[OK] 5m 512480.SH rows=...
[OK] 1d 515880.SH rows=...
[OK] 5m 515880.SH rows=...
```

这里的行数和覆盖日期由数据源实际返回决定。

## 6. 数据校验

首次下载完成后：

```
python -m src.validate
```

目前实现了五项检查：

| 检查       | 目的            |
| -------- | ------------- |
| 重复主键     | 避免同一根 K 线重复   |
| OHLC 合法性 | 检查最高价、最低价和收盘价 |
| 成交量、成交额  | 排除负数和异常值      |
| 分钟时段     | 排除非交易时段 K 线   |
| 日线与分钟线对账 | 检查成交量汇总是否接近   |

例如，5 分钟线完整交易日通常有 48 根：

- 上午 24 根。
- 下午 24 根。

但停牌、部分交易日和数据缺失会导致数量减少，不能简单地将不足 48 根全部判为错误。

尤其要注意：如果从 BaoStock 切换到 TDX，成交量单位必须统一。CNEquity 的 TDX 分钟线成交量单位为股，不能把日线的手数换算逻辑直接套到分钟线上。

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



## 7. CNEquity 分钟线备用方案

先不要安装它。

只有出现以下情况才启用：

- 某只 ETF 的 BaoStock 5 分钟线为空。
- 某只个股分钟历史明显不足。
- 希望补充 TDX 的分钟数据。

安装：

```
pip install cnequity

cne config create --data-root /srv/ashare/cne-data
```

修改生成的配置文件：

```
[minute_bars]
enabled = true
scope = "watchlist"
symbols = [
    "512480.SH",
    "515880.SH",
    "562500.SH",
    "600519.SH"
]
frequencies = ["5m"]
fetch_workers = 2
```

只初始化数据目录，不做全市场回填：

```
cne init --layout-only
```

先检查回填计划：

```
cne backfill minute_bars_5m \
    --start 2025-01-01 \
    --symbols 512480.SH,515880.SH,562500.SH \
    --plan
```

确认后执行：

```
cne backfill minute_bars_5m \
    --start 2025-01-01 \
    --symbols 512480.SH,515880.SH,562500.SH
```

导入 DuckDB：

```
python -m src.import_cne_minutes \
    --data-root /srv/ashare/cne-data \
    --symbols 512480.SH,515880.SH,562500.SH \
    --start 2025-01-01
```

这样 CNEquity 只负责补充少量标的的分钟数据，不会把它变成第二套主数据平台。

## 8. AKQuant 回测示例

工程里已经放了一个双均线策略，用于验证整个回测链路。

运行：

```
# 个股日线
python -m src.backtest \
    --symbol 600519.SH \
    --timeframe 1d \
    --start 2024-01-01

# ETF 5分钟线
python -m src.backtest \
    --symbol 512480.SH \
    --timeframe 5m \
    --start 2025-01-01
```

策略逻辑：

```
class MovingAverageSmokeTest(Strategy):    def on_bar(self, bar):        symbol = bar.symbol        position = self.get_position(symbol)        # 维护最近20根K线        self.closes[symbol].append(bar.close)        if len(self.closes[symbol]) < 20:            return        prices = list(self.closes[symbol])        ma5 = sum(prices[-5:]) / 5        ma20 = sum(prices) / 20        if position == 0 and ma5 > ma20:            self.buy(symbol, 100)        elif position > 0 and ma5 < ma20:            self.sell(symbol, position)
```

完整工程中的版本还增加了每日动作限制和 T+1 日期检查。

AKQuant 的 `run_backtest` 支持 DataFrame 输入、`freq="5min"`、交易日历和 A 股 T+1 配置。

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



回测费用不能省略。

工程默认使用：

| 项目      | 示例参数  |
| ------- | ----- |
| 股票佣金    | 万2    |
| 最低佣金    | 5元    |
| 股票卖出印花税 | 0.05% |
| 股票过户费   | 万0.1  |
| 滑点      | 5bp   |
| T+1     | 开启    |
| 最小交易单位  | 100股  |

ETF 不收股票印花税和股票过户费。

这里使用的是 2023 年 8 月 28 日之后的股票印花税率。如果回测跨越该日期，需要分段处理历史税率变化，不能直接用一个固定费率计算整个历史区间。

另外，双均线只是验证系统是否正确运行，不是最终的底部识别和做 T 算法。

## 9. 每日自动更新

先手动执行：

```
chmod +x scripts/update.sh
./scripts/update.sh
```

确认成功后再加入定时任务：

```
crontab -e
```

```
CRON_TZ=Asia/Shanghai
30 17 * * 1-5 /srv/ashare/ashare-lite/scripts/update.sh >> /srv/ashare/ashare-lite/workspace/logs/update.log 2>&1
```

每日收盘后：

1. 获取增量行情。
2. 向前回看 10 天并修订数据。
3. 写入 DuckDB。
4. 检查数据质量。
5. 生成更新日志。

## 10. 第一版的验收标准

不要一开始就追求策略收益。先确保基础设施可靠。

| 验收项目  | 标准               |
| ----- | ---------------- |
| 指数日线  | 两个指数正常更新         |
| ETF日线 | 三只 ETF 正常更新      |
| 个股日线  | 配置股票正常更新         |
| 5分钟线  | 能获得多少历史就记录多少     |
| 增量更新  | 重复运行不产生重复 K 线    |
| 数据校验  | 没有未解释的 OHLC 异常   |
| 回测    | 能正常运行并生成 HTML 报告 |
| 自动任务  | 连续10个交易日更新正常     |

第一版完成标准

能稳定采集、能正确存储、能回测、能生成报告。

先不要开发复杂的 Web 页面，也不要急着加入机器学习。

## 11. 后续策略只保留三个研究方向

基础工程通过验收后，我建议按这个顺序推进：

| 优先级 | 研究模块   | 核心问题                  |
| --- | ------ | --------------------- |
| P0  | 市场底部识别 | 如何识别恐慌释放、缩量企稳和趋势反转？   |
| P1  | 仓位管理   | 不同市场状态下，如何控制总仓位和现金储备？ |
| P2  | 做 T    | 如何利用早盘、尾盘量价变化，提升底仓收益？ |

其中，底部识别主要使用两个宽基指数的日线和周线；做 T 主要使用 ETF 和自选股的 5 分钟线。

这三部分最终可以共享同一套 DuckDB 数据，不需要再改动基础架构。

我的建议：先按这个 ZIP 部署，不再扩充组件。 等第一次采集完成，把 `validate.py` 的覆盖范围、缺失情况和成交量对账结果拿出来，再决定是否需要启用 TDX。这样可以避免为了理论上的完整性，提前增加不必要的工程复杂度。