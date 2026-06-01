from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backtest_reality_check.cli import main


class CliTest(unittest.TestCase):
    def test_cli_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.md"
            exit_code = main(
                [
                    "analyze",
                    "examples/trades_basic.csv",
                    "--output",
                    str(output),
                ]
            )

            self.assertEqual(exit_code, 0)
            self.assertTrue(output.exists())
            self.assertIn("Backtest Reality Check", output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
