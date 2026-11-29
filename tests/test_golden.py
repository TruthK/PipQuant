"""Golden test for AKQuant execution, fees and equity.

The expected numbers are worked out by hand:

* signal at 09:35 -> buy 100 at next open 11.0
* commission = max(5, 11 * 100 * 0.0002 = 0.22) = 5
* cash = 100000 - 1100 - 5 = 98895
* signal at 09:45 -> sell 100 at next open 13.0
* commission = max(5, 13 * 100 * 0.0002 = 0.26) = 5
* cash = 98895 + 1300 - 5 = 100190
* net pnl = 200 - 10 = 190
"""

from pathlib import Path

import akquant
import pandas as pd
from akquant import NextOpen, Strategy

FIXTURE = Path(__file__).parent / "fixtures" / "golden_5min.csv"


def test_golden_execution_fees_and_equity():
    frame = pd.read_csv(FIXTURE, parse_dates=["ts"])
    frame["ts"] = frame["ts"].dt.tz_localize("Asia/Shanghai")
    frame = frame.set_index("ts")
    frame["symbol"] = "512480.SH"

    class GoldenStrategy(Strategy):
        def on_bar(self, bar):
            label = self.now.strftime("%H:%M")
            if label == "09:35":
                self.buy("512480.SH", 100)
            if label == "09:45":
                self.sell("512480.SH", 100)

    result = akquant.run_backtest(
        data=frame,
        strategy=GoldenStrategy,
        symbols="512480.SH",
        freq="5min",
        initial_cash=100000,
        fill_policy=NextOpen(),
        trading_calendar=[pd.Timestamp("2024-01-02").date()],
        commission_rate=0.0002,
        min_commission=5,
        stamp_tax_rate=0,
        transfer_fee_rate=0,
        slippage={"type": "percent", "value": 0},
        lot_size=100,
        t_plus_one=False,
        show_progress=False,
    )

    executions = result.executions_df.sort_values("timestamp")
    assert executions["price"].tolist() == [11.0, 13.0]
    assert executions["commission"].tolist() == [5.0, 5.0]
    assert executions["side"].astype(str).str.lower().tolist() == ["buy", "sell"]
    assert executions["timestamp_iso"].iloc[0].startswith("2024-01-02T01:40")
    assert executions["timestamp_iso"].iloc[1].startswith("2024-01-02T01:50")

    trades = result.trades_df
    assert trades.iloc[0]["pnl"] == 200.0
    assert trades.iloc[0]["net_pnl"] == 190.0
    assert result.metrics.total_commission == 10.0
    assert result.equity_curve.iloc[-1] == 100190.0
