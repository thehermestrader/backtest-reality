from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backtest_reality_check.csv_loader import load_trades_csv


class CsvLoaderTest(unittest.TestCase):
    def test_loads_common_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trades.csv"
            path.write_text(
                "Order ID,Open Time,Close Time,Net Profit,Fees\n"
                "A1,2025-01-01,2025-01-02,12.5,1.2\n",
                encoding="utf-8",
            )

            loaded = load_trades_csv(path)

            self.assertEqual(len(loaded.trades), 1)
            self.assertEqual(loaded.trades[0].trade_id, "A1")
            self.assertEqual(loaded.trades[0].pnl, 12.5)
            self.assertIn("fee", loaded.cost_columns_present)

    def test_reports_missing_pnl(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trades.csv"
            path.write_text("date,value\n2025-01-01,10\n", encoding="utf-8")

            loaded = load_trades_csv(path)

            self.assertEqual(loaded.trades, [])
            self.assertEqual(loaded.issues[0].message, "Missing required PnL column.")

    def test_detects_duplicate_trade_ids(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trades.csv"
            path.write_text(
                "trade_id,pnl\nT1,10\nT1,-5\n",
                encoding="utf-8",
            )

            loaded = load_trades_csv(path)

            self.assertEqual(len(loaded.trades), 2)
            self.assertIn("Duplicate trade id", loaded.issues[0].message)


if __name__ == "__main__":
    unittest.main()
