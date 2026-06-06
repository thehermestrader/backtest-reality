from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .checks import analyze
from .csv_loader import load_trades_csv
from .report import render_markdown
from .web import run_web_app


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "analyze":
        return _analyze_command(args)
    if args.command == "web":
        return _web_command(args)

    parser.print_help()
    return 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backtest-reality-check",
        description="Stress-test your backtest before the market does.",
    )
    subparsers = parser.add_subparsers(dest="command")

    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Analyze a CSV of backtest trades and write a Markdown report.",
    )
    analyze_parser.add_argument("csv", help="Path to a CSV file containing trades.")
    analyze_parser.add_argument(
        "-o",
        "--output",
        help="Markdown report path. Defaults to reports/<csv-name>.reality-check.md.",
    )

    web_parser = subparsers.add_parser(
        "web",
        help="Open the visual interface for analyzing CSV files.",
    )
    web_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind. Defaults to 127.0.0.1.",
    )
    web_parser.add_argument(
        "--port",
        default=8765,
        type=int,
        help="Port to bind. Defaults to 8765.",
    )
    web_parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not open the interface in the default browser.",
    )
    return parser


def _analyze_command(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"CSV not found: {csv_path}", file=sys.stderr)
        return 2

    loaded = load_trades_csv(csv_path)
    result = analyze(loaded)
    report = render_markdown(result)

    output_path = Path(args.output) if args.output else _default_report_path(csv_path)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")
    except OSError as error:
        print(f"Could not write report to {output_path}: {error}", file=sys.stderr)
        return 3

    print(f"Reality Score: {result.reality_score}/100")
    print(f"Risk level: {result.risk_level}")
    print(f"Confidence: {result.confidence}")
    print(f"Critical warnings: {result.critical_warning_count}")
    print(f"Report: {output_path}")
    return 0


def _default_report_path(csv_path: Path) -> Path:
    return Path("reports") / f"{csv_path.stem}.reality-check.md"


def _web_command(args: argparse.Namespace) -> int:
    try:
        run_web_app(
            host=args.host,
            port=args.port,
            open_browser=not args.no_open,
        )
    except OSError as error:
        print(f"Could not start web interface: {error}", file=sys.stderr)
        return 4
    except KeyboardInterrupt:
        print("\nWeb interface stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
