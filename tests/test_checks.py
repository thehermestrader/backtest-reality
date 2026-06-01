from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backtest_reality_check.checks import analyze
from backtest_reality_check.csv_loader import load_trades_csv


class ChecksTest(unittest.TestCase):
    def test_sample_size_buckets(self) -> None:
        self.assertEqual(_analyze_count(29).sample_size_label, "Very weak")
        self.assertEqual(_analyze_count(30).sample_size_label, "Preliminary")
        self.assertEqual(_analyze_count(100).sample_size_label, "Acceptable")
        self.assertEqual(_analyze_count(300).sample_size_label, "Better base")

    def test_missing_costs_are_critical(self) -> None:
        result = _analyze_csv("pnl\n10\n-5\n")

        titles = [finding.title for finding in result.findings]
        self.assertIn("Trading costs are missing", titles)
        self.assertIn("commissions", result.missing_assumptions)

    def test_zero_costs_are_warning(self) -> None:
        result = _analyze_csv("pnl,commission\n10,0\n-5,0\n")

        titles = [finding.title for finding in result.findings]
        self.assertIn("Cost columns are present but zero", titles)

    def test_outlier_dependency_is_critical(self) -> None:
        result = _analyze_csv(
            "pnl,commission\n"
            "1000,1\n"
            "-200,1\n"
            "-200,1\n"
            "-200,1\n"
            "-200,1\n"
        )

        titles = [finding.title for finding in result.findings]
        self.assertIn("Strategy depends on top 1 trade(s)", titles)
        self.assertEqual(result.risk_level, "High")


def _analyze_count(count: int):
    rows = ["pnl,commission"]
    rows.extend("1,1" for _ in range(count))
    return _analyze_csv("\n".join(rows) + "\n")


def _analyze_csv(content: str):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "trades.csv"
        path.write_text(content, encoding="utf-8")
        return analyze(load_trades_csv(path))


if __name__ == "__main__":
    unittest.main()
