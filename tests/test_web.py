from __future__ import annotations

import unittest

from backtest_reality_check.web import analyze_csv_content


class WebTest(unittest.TestCase):
    def test_analyzes_csv_content_for_web_interface(self) -> None:
        payload = analyze_csv_content(
            "trades.csv",
            "pnl,commission\n100,1\n-20,1\n",
        )

        self.assertEqual(payload["filename"], "trades.csv")
        self.assertEqual(payload["analysis"]["metrics"]["trade_count"], 2)
        self.assertIn(
            "La muestra es muy debil",
            [
                finding["title"]
                for finding in payload["analysis"]["findings"]
            ],
        )
        self.assertIn("Reality Score:", payload["report"])

    def test_rejects_non_csv_file(self) -> None:
        with self.assertRaisesRegex(ValueError, "extension .csv"):
            analyze_csv_content("trades.txt", "pnl\n10\n")

    def test_rejects_empty_content(self) -> None:
        with self.assertRaisesRegex(ValueError, "vacio"):
            analyze_csv_content("trades.csv", "  ")


if __name__ == "__main__":
    unittest.main()
