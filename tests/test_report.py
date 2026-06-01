from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backtest_reality_check.checks import analyze
from backtest_reality_check.csv_loader import load_trades_csv
from backtest_reality_check.report import render_markdown


class ReportTest(unittest.TestCase):
    def test_report_contains_core_sections(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trades.csv"
            path.write_text("pnl\n100\n-10\n", encoding="utf-8")

            report = render_markdown(analyze(load_trades_csv(path)))

            self.assertIn("Reality Score:", report)
            self.assertIn("Suspicious Signals", report)
            self.assertIn("Missing Assumptions", report)
            self.assertIn("Recommended Next Questions", report)
            self.assertIn("Trading costs are missing", report)


if __name__ == "__main__":
    unittest.main()
