"""Backtest Reality Check.

Stress-test your backtest before the market does.
"""

from .checks import analyze
from .csv_loader import load_trades_csv

__all__ = ["analyze", "load_trades_csv"]

__version__ = "0.1.0"
