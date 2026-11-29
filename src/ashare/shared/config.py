"""Configuration loading and validation.

The project deliberately keeps configuration in two YAML files:

* ``workspace/config/universe.yaml``  -- the instruments that are collected
* ``workspace/config/settings.yaml``  -- data, analysis, decision, fee and backtest options

Only the small set of concepts that are shared across modules lives here.  The
module does not build a generic configuration framework.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

DEFAULT_MIN_BARS = {"1M": 36, "1w": 60, "1d": 120, "5m": 60}

VALID_ASSET_TYPES = {"index", "etf", "stock"}
VALID_SETTLEMENT_MODES = {"T0", "T1", "UNKNOWN"}
VALID_DECISION_TIMES = {"09:45", "14:45"}


class ConfigError(ValueError):
    """Raised when a configuration file is invalid."""


@dataclass(frozen=True)
class Instrument:
    symbol: str
    name: str
    asset_type: str
    settlement_mode: str
    lot_size: int
    minute_enabled: bool
    settlement_confirmed: bool = False
    industry_etf: str | None = None


@dataclass(frozen=True)
class FeeConfig:
    commission_rate: float
    min_commission: float
    stamp_tax_rate: float
    transfer_fee_rate: float
    slippage: float


@dataclass(frozen=True)
class DataSettings:
    start_date: date
    overlap_days: int
    max_watchlist: int
    request_retries: int
    request_pause_seconds: float


@dataclass(frozen=True)
class AnalysisSettings:
    rule_version: str
    min_bars: dict[str, int]
    rsi_oversold: float = 30.0
    volume_spike: float = 1.8
    top_watch_drawdown: float = 0.03
    top_confirm_drawdown: float = 0.10
    top_done_drawdown: float = 0.15
    bottom_gate_drawdown: float = 0.10
    rebound_min_rally: float = 0.015


@dataclass(frozen=True)
class DecisionSettings:
    decision_times: tuple[str, ...]
    max_t_trade_lots: int
    min_t_trade_lots: int
    max_t_trade_ratio: float
    market_risk_top_stages: tuple[str, ...]


DEFAULT_DECISION_SETTINGS = DecisionSettings(
    decision_times=("09:45", "14:45"),
    max_t_trade_lots=5,
    min_t_trade_lots=1,
    max_t_trade_ratio=0.3,
    market_risk_top_stages=("T3", "T4"),
)


@dataclass(frozen=True)
class BacktestSettings:
    initial_cash: float = 100000.0
    fill_policy: str = "next_open"
    volume_limit_pct: float | None = None
    initial_base_lots: int = 10
    allow_single_stamp_rate: bool = False
    max_position_pct: float = 0.9


DEFAULT_ANALYSIS_SETTINGS = AnalysisSettings(
    rule_version="state-rules-v1", min_bars=DEFAULT_MIN_BARS
)
DEFAULT_BACKTEST_SETTINGS = BacktestSettings()


@dataclass(frozen=True)
class AppConfig:
    base_dir: Path
    config_dir: Path
    db_path: Path
    reports_dir: Path
    logs_dir: Path
    instruments: tuple[Instrument, ...]
    data: DataSettings
    analysis: AnalysisSettings
    decision: DecisionSettings
    fees: dict[str, FeeConfig]
    backtest: BacktestSettings

    def instrument(self, symbol: str) -> Instrument:
        normalized = normalize_symbol(symbol)
        for item in self.instruments:
            if item.symbol == normalized:
                return item
        raise KeyError(f"证券不在证券池中: {symbol}")


def normalize_symbol(raw: str) -> str:
    """Return the canonical ``CODE.EXCHANGE`` form.

    Accepted examples: ``sh.600519``, ``600519.SH``, ``600519``.
    A bare six-digit code is accepted only when its exchange is unambiguous;
    indices such as ``000001`` should be written with an explicit suffix.
    """

    if not isinstance(raw, str) or not raw.strip():
        raise ConfigError("证券代码不能为空")
    value = raw.strip().upper()

    if value.startswith(("SH.", "SZ.", "BJ.")):
        exchange, code = value.split(".", 1)
        value = f"{code}.{exchange}"

    if "." in value:
        code, exchange = value.rsplit(".", 1)
        if exchange not in {"SH", "SZ", "BJ"}:
            raise ConfigError(f"无法识别的交易所后缀: {raw}")
        if len(code) != 6 or not code.isdigit():
            raise ConfigError(f"无法识别的证券代码: {raw}")
        return f"{code}.{exchange}"

    if len(value) == 6 and value.isdigit():
        if value.startswith("6"):
            return f"{value}.SH"
        if value.startswith(("0", "3")):
            return f"{value}.SZ"
        if value.startswith(("4", "8")):
            return f"{value}.BJ"
    raise ConfigError(f"无法识别的证券代码: {raw}")


def to_baostock_symbol(symbol: str) -> str:
    normalized = normalize_symbol(symbol)
    code, exchange = normalized.split(".")
    return f"{exchange.lower()}.{code}"


def load_config(config_dir: str | Path = "workspace/config") -> AppConfig:
    config_dir = Path(config_dir)
    if not config_dir.is_absolute():
        config_dir = Path.cwd() / config_dir
    config_dir = config_dir.resolve()

    universe_path = config_dir / "universe.yaml"
    settings_path = config_dir / "settings.yaml"
    if not universe_path.exists():
        raise ConfigError(f"缺少配置文件: {universe_path}")
    if not settings_path.exists():
        raise ConfigError(f"缺少配置文件: {settings_path}")

    universe_raw = _read_yaml(universe_path)
    settings_raw = _read_yaml(settings_path)

    data_raw = dict(settings_raw.get("data") or {})
    analysis_raw = dict(settings_raw.get("analysis") or {})
    decision_raw = dict(settings_raw.get("decision") or {})
    fees_raw = dict(settings_raw.get("fees") or {})
    backtest_raw = dict(settings_raw.get("backtest") or {})
    report_raw = dict(settings_raw.get("report") or {})

    max_watchlist = _int_value(
        data_raw.get("max_watchlist", 20), "data.max_watchlist", 0
    )
    instruments = _parse_instruments(universe_raw.get("instruments") or [])
    _validate_universe(instruments, max_watchlist)

    base_dir = config_dir.parent
    db_path = Path(data_raw.get("db_path", base_dir / "data" / "market.duckdb"))
    if not db_path.is_absolute():
        db_path = base_dir / db_path
    reports_dir = Path(report_raw.get("output_dir", base_dir / "reports"))
    if not reports_dir.is_absolute():
        reports_dir = base_dir / reports_dir
    logs_dir = Path(data_raw.get("logs_dir", base_dir / "logs"))
    if not logs_dir.is_absolute():
        logs_dir = base_dir / logs_dir

    start_raw = data_raw.get("start_date", "2015-01-01")
    try:
        start_date = date.fromisoformat(str(start_raw))
    except ValueError as exc:
        raise ConfigError(f"data.start_date 不是合法日期: {start_raw}") from exc

    data_settings = DataSettings(
        start_date=start_date,
        overlap_days=_int_value(
            data_raw.get("overlap_days", 10), "data.overlap_days", 0
        ),
        max_watchlist=max_watchlist,
        request_retries=_int_value(
            data_raw.get("request_retries", 3), "data.request_retries", 1
        ),
        request_pause_seconds=_float_value(
            data_raw.get("request_pause_seconds", 0.3),
            "data.request_pause_seconds",
            0,
        ),
    )

    min_bars_default = dict(DEFAULT_ANALYSIS_SETTINGS.min_bars)
    min_bars = dict(min_bars_default)
    min_bars_aliases = {"monthly": "1M", "weekly": "1w", "daily": "1d", "5m": "5m"}
    for key, value in (analysis_raw.get("min_bars") or {}).items():
        canonical = min_bars_aliases.get(str(key), str(key))
        if canonical not in min_bars_default:
            raise ConfigError(f"analysis.min_bars 含未知周期: {key}")
        min_bars[canonical] = int(value)
    analysis_settings = AnalysisSettings(
        rule_version=str(
            analysis_raw.get("rule_version", DEFAULT_ANALYSIS_SETTINGS.rule_version)
        ),
        min_bars={
            str(k): _int_value(v, f"analysis.min_bars.{k}", 1)
            for k, v in min_bars.items()
        },
        rsi_oversold=_float_value(
            analysis_raw.get("rsi_oversold", DEFAULT_ANALYSIS_SETTINGS.rsi_oversold),
            "analysis.rsi_oversold",
            0,
            100,
        ),
        volume_spike=_float_value(
            analysis_raw.get("volume_spike", DEFAULT_ANALYSIS_SETTINGS.volume_spike),
            "analysis.volume_spike",
            0,
        ),
        top_watch_drawdown=_ratio(
            analysis_raw.get(
                "top_watch_drawdown", DEFAULT_ANALYSIS_SETTINGS.top_watch_drawdown
            ),
            "analysis.top_watch_drawdown",
        ),
        top_confirm_drawdown=_ratio(
            analysis_raw.get(
                "top_confirm_drawdown", DEFAULT_ANALYSIS_SETTINGS.top_confirm_drawdown
            ),
            "analysis.top_confirm_drawdown",
        ),
        top_done_drawdown=_ratio(
            analysis_raw.get(
                "top_done_drawdown", DEFAULT_ANALYSIS_SETTINGS.top_done_drawdown
            ),
            "analysis.top_done_drawdown",
        ),
        bottom_gate_drawdown=_ratio(
            analysis_raw.get(
                "bottom_gate_drawdown", DEFAULT_ANALYSIS_SETTINGS.bottom_gate_drawdown
            ),
            "analysis.bottom_gate_drawdown",
        ),
        rebound_min_rally=_ratio(
            analysis_raw.get(
                "rebound_min_rally", DEFAULT_ANALYSIS_SETTINGS.rebound_min_rally
            ),
            "analysis.rebound_min_rally",
        ),
    )

    decision_times = tuple(
        str(x)
        for x in decision_raw.get(
            "decision_times", DEFAULT_DECISION_SETTINGS.decision_times
        )
    )
    unknown_times = set(decision_times) - VALID_DECISION_TIMES
    if unknown_times:
        raise ConfigError(
            f"decision.decision_times 只允许 {sorted(VALID_DECISION_TIMES)}，收到 {sorted(unknown_times)}"
        )
    max_t_trade_lots = _int_value(
        decision_raw.get(
            "max_t_trade_lots", DEFAULT_DECISION_SETTINGS.max_t_trade_lots
        ),
        "decision.max_t_trade_lots",
        1,
    )
    min_t_trade_lots = _int_value(
        decision_raw.get(
            "min_t_trade_lots", DEFAULT_DECISION_SETTINGS.min_t_trade_lots
        ),
        "decision.min_t_trade_lots",
        1,
    )
    if max_t_trade_lots < min_t_trade_lots:
        raise ConfigError("decision.max_t_trade_lots 不能小于 min_t_trade_lots")
    market_risk_top_stages = tuple(
        decision_raw.get(
            "market_risk_top_stages", DEFAULT_DECISION_SETTINGS.market_risk_top_stages
        )
    )
    if set(market_risk_top_stages) - {"T1", "T2", "T3", "T4"}:
        raise ConfigError("decision.market_risk_top_stages 只能是 T1～T4")
    decision_settings = DecisionSettings(
        decision_times=decision_times,
        max_t_trade_lots=max_t_trade_lots,
        min_t_trade_lots=min_t_trade_lots,
        max_t_trade_ratio=_ratio(
            decision_raw.get(
                "max_t_trade_ratio", DEFAULT_DECISION_SETTINGS.max_t_trade_ratio
            ),
            "decision.max_t_trade_ratio",
        ),
        market_risk_top_stages=market_risk_top_stages,
    )

    fees = _parse_fees(fees_raw)
    fill_policy = str(
        backtest_raw.get("fill_policy", DEFAULT_BACKTEST_SETTINGS.fill_policy)
    )
    if fill_policy not in {"next_open", "next_close"}:
        raise ConfigError("backtest.fill_policy 只能是 next_open 或 next_close")
    backtest_settings = BacktestSettings(
        initial_cash=_float_value(
            backtest_raw.get("initial_cash", DEFAULT_BACKTEST_SETTINGS.initial_cash),
            "backtest.initial_cash",
            0,
        ),
        fill_policy=fill_policy,
        volume_limit_pct=(
            None
            if backtest_raw.get("volume_limit_pct") is None
            else _ratio(
                backtest_raw.get("volume_limit_pct"), "backtest.volume_limit_pct"
            )
        ),
        initial_base_lots=_int_value(
            backtest_raw.get(
                "initial_base_lots", DEFAULT_BACKTEST_SETTINGS.initial_base_lots
            ),
            "backtest.initial_base_lots",
            0,
        ),
        allow_single_stamp_rate=bool(
            backtest_raw.get(
                "allow_single_stamp_rate",
                DEFAULT_BACKTEST_SETTINGS.allow_single_stamp_rate,
            )
        ),
        max_position_pct=_ratio(
            backtest_raw.get(
                "max_position_pct", DEFAULT_BACKTEST_SETTINGS.max_position_pct
            ),
            "backtest.max_position_pct",
        ),
    )

    return AppConfig(
        base_dir=base_dir,
        config_dir=config_dir,
        db_path=db_path,
        reports_dir=reports_dir,
        logs_dir=logs_dir,
        instruments=tuple(instruments),
        data=data_settings,
        analysis=analysis_settings,
        decision=decision_settings,
        fees=fees,
        backtest=backtest_settings,
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"YAML 解析失败: {path}: {exc}") from exc
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ConfigError(f"配置文件顶层必须是映射: {path}")
    return raw


def _parse_instruments(items: Any) -> list[Instrument]:
    if not isinstance(items, list) or not items:
        raise ConfigError("universe.yaml 必须包含非空 instruments 列表")
    result: list[Instrument] = []
    for index, raw in enumerate(items):
        if not isinstance(raw, Mapping):
            raise ConfigError(f"instruments[{index}] 必须是映射")
        symbol = normalize_symbol(str(raw.get("symbol", "")))
        asset_type = str(raw.get("asset_type", "")).lower()
        if asset_type not in VALID_ASSET_TYPES:
            raise ConfigError(
                f"{symbol}: asset_type 必须是 {sorted(VALID_ASSET_TYPES)}，收到 {asset_type!r}"
            )

        settlement = raw.get("settlement_mode")
        if settlement is None:
            if asset_type == "etf":
                raise ConfigError(
                    f"{symbol}: ETF 必须显式配置 settlement_mode（T0/T1），"
                    "不能统一假设为 T+1"
                )
            settlement = "T1"
        settlement = str(settlement).upper()
        if settlement not in VALID_SETTLEMENT_MODES:
            raise ConfigError(
                f"{symbol}: settlement_mode 必须是 {sorted(VALID_SETTLEMENT_MODES)}，"
                f"收到 {settlement!r}"
            )

        lot_size = int(raw.get("lot_size", 100))
        if lot_size <= 0:
            raise ConfigError(f"{symbol}: lot_size 必须为正整数")

        minute_enabled = bool(raw.get("minute_enabled", asset_type != "index"))
        if asset_type == "index" and minute_enabled:
            raise ConfigError(
                f"{symbol}: 指数不支持分钟线（BaoStock 限制），请关闭 minute_enabled"
            )

        settlement_confirmed = bool(raw.get("settlement_confirmed", False))
        if asset_type == "etf" and settlement != "UNKNOWN" and not settlement_confirmed:
            raise ConfigError(
                f"{symbol}: ETF 的 settlement_mode 需要在 universe.yaml 中"
                "设置 settlement_confirmed: true 后才用于做 T"
            )

        industry_etf = raw.get("industry_etf")
        if industry_etf is not None:
            industry_etf = normalize_symbol(str(industry_etf))

        result.append(
            Instrument(
                symbol=symbol,
                name=str(raw.get("name", symbol)),
                asset_type=asset_type,
                settlement_mode=settlement,
                lot_size=lot_size,
                minute_enabled=minute_enabled,
                settlement_confirmed=settlement_confirmed,
                industry_etf=industry_etf,
            )
        )
    return result


def _validate_universe(instruments: list[Instrument], max_watchlist: int) -> None:
    symbols = [i.symbol for i in instruments]
    if len(symbols) != len(set(symbols)):
        raise ConfigError("universe.yaml 中存在重复证券代码")
    stocks = [i for i in instruments if i.asset_type == "stock"]
    if len(stocks) > max_watchlist:
        raise ConfigError(
            f"自选股数量 {len(stocks)} 超过上限 {max_watchlist}，"
            "请修改 universe.yaml 或 data.max_watchlist"
        )
    by_symbol = {i.symbol: i for i in instruments}
    for instrument in instruments:
        if instrument.industry_etf is None:
            continue
        referenced = by_symbol.get(instrument.industry_etf)
        if referenced is None or referenced.asset_type != "etf":
            raise ConfigError(
                f"{instrument.symbol}: industry_etf={instrument.industry_etf} 不在证券池中或不是 ETF"
            )


def _parse_fees(raw: Mapping[str, Any]) -> dict[str, FeeConfig]:
    defaults = {
        "stock": FeeConfig(0.0002, 5.0, 0.0005, 0.00001, 0.0005),
        "etf": FeeConfig(0.0002, 5.0, 0.0, 0.0, 0.0005),
        "index": FeeConfig(0.0002, 5.0, 0.0, 0.0, 0.0005),
    }
    result: dict[str, FeeConfig] = {}
    for asset_type, default in defaults.items():
        item = raw.get(asset_type) or {}
        if not isinstance(item, Mapping):
            raise ConfigError(f"fees.{asset_type} 必须是映射")
        result[asset_type] = FeeConfig(
            commission_rate=_float_value(
                item.get("commission_rate", default.commission_rate),
                f"fees.{asset_type}.commission_rate",
                0,
            ),
            min_commission=_float_value(
                item.get("min_commission", default.min_commission),
                f"fees.{asset_type}.min_commission",
                0,
            ),
            stamp_tax_rate=_float_value(
                item.get("stamp_tax_rate", default.stamp_tax_rate),
                f"fees.{asset_type}.stamp_tax_rate",
                0,
            ),
            transfer_fee_rate=_float_value(
                item.get("transfer_fee_rate", default.transfer_fee_rate),
                f"fees.{asset_type}.transfer_fee_rate",
                0,
            ),
            slippage=_float_value(
                item.get("slippage", default.slippage), f"fees.{asset_type}.slippage", 0
            ),
        )
    return result


def _int_value(value, field_name: str, minimum: int | None = None) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{field_name} 必须是整数") from exc
    if minimum is not None and result < minimum:
        raise ConfigError(f"{field_name} 不能小于 {minimum}")
    return result


def _float_value(
    value, field_name: str, minimum: float | None = None, maximum: float | None = None
) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{field_name} 必须是数字") from exc
    if minimum is not None and result < minimum:
        raise ConfigError(f"{field_name} 不能小于 {minimum}")
    if maximum is not None and result > maximum:
        raise ConfigError(f"{field_name} 不能大于 {maximum}")
    return result


def _ratio(value, field_name: str) -> float:
    return _float_value(value, field_name, 0.0, 1.0)
