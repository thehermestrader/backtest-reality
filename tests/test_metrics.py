from __future__ import annotations

import unittest

from backtest_reality_check.metrics import calculate_basic_metrics
from backtest_reality_check.models import Trade


class MetricsTest(unittest.TestCase):
    def test_calculates_basic_metrics(self) -> None:
        trades = [
            Trade(index=1, pnl=100, raw={}),
            Trade(index=2, pnl=-40, raw={}),
            Trade(index=3, pnl=-20, raw={}),
            Trade(index=4, pnl=80, raw={}),
        ]

        metrics = calculate_basic_metrics(trades)

        self.assertEqual(metrics.trade_count, 4)
        self.assertEqual(metrics.total_pnl, 120)
        self.assertEqual(metrics.win_count, 2)
        self.assertEqual(metrics.loss_count, 2)
        self.assertAlmostEqual(metrics.win_rate, 0.5)
        self.assertAlmostEqual(metrics.profit_factor or 0, 3.0)
        self.assertEqual(metrics.max_drawdown, 60)
        self.assertEqual(metrics.longest_losing_streak, 2)


if __name__ == "__main__":
    unittest.main()
