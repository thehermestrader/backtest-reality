# backtest-reality-check

by The Hermes Trader

Stress-test your backtest before the market does.

`backtest-reality-check` is an open source visual tool, CLI, and Python library for one specific question:

> Is this backtest reasonable, or am I fooling myself?

It does not say whether a strategy is good, profitable, or worth trading. It audits backtest quality and flags warning signs: missing costs, weak samples, outlier dependency, suspiciously clean metrics, drawdown pressure, and data quality issues.

## MVP Features

- Reads a CSV of trades.
- Accepts flexible aliases for common export columns.
- Calculates basic backtest metrics.
- Detects absent or zero trading costs.
- Buckets sample size into reality-check confidence levels.
- Tests what happens after removing the top 1, 3, and 5 trades.
- Generates a Markdown report.
- Produces a Reality Score from 0 to 100.

## Install

From this repository:

```bash
python -m pip install -e .
```

## Visual Interface

The easiest way to use the tool is the local web interface:

```bash
backtest-reality-check web
```

It opens a private page in your browser where you can:

1. Select or drag a CSV file.
2. See the Reality Score and prioritized warnings.
3. Review assumptions, metrics, and outlier dependency.
4. Download the full Markdown report.

The CSV is processed locally and is not sent to an external service.

Without installing the command:

```bash
python -m backtest_reality_check.cli web
```

## CLI Usage

```bash
backtest-reality-check analyze examples/trades_basic.csv
```

Or without installing:

```bash
python -m backtest_reality_check.cli analyze examples/trades_basic.csv
```

Example CLI output:

```text
Reality Score: 58/100
Risk level: High
Confidence: Low
Critical warnings: 2
Report: reports/trades_basic.reality-check.md
```

## CSV Columns

The only required logical field is PnL.

Accepted PnL aliases include:

- `pnl`
- `profit`
- `net_profit`
- `profit_loss`
- `realized_pnl`
- `pl`

Optional fields improve the audit:

- Dates: `entry_date`, `exit_date`, `date`, `open_time`, `close_time`
- Costs: `commission`, `fee`, `fees`, `spread`, `slippage`, `funding`
- Identity: `trade_id`, `id`, `ticket`, `order_id`

If only PnL exists, the tool still runs the MVP checks. Date-based and execution-context checks are reported as missing context.

## Reality Score

The score starts at 100 and loses points for warning signs:

- invalid or incomplete trade data
- absent execution costs
- very small sample size
- dependence on a few winning trades
- extreme metrics with limited data
- large drawdown relative to total PnL

The score is an audit heuristic, not a truth machine.

## What This Tool Does Not Do

- It does not provide buy or sell signals.
- It does not promise profitability.
- It does not run as a trading bot.
- It does not decide whether a strategy is good or bad.
- It does not replace forward testing, risk management, or independent review.

## Development

Run tests:

```bash
python -m unittest discover
```

Run the example:

```bash
python -m backtest_reality_check.cli analyze examples/trades_basic.csv
```

## License

MIT
