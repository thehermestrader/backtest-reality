from __future__ import annotations

from math import isinf

from .models import AnalysisResult, Finding


def render_markdown(result: AnalysisResult) -> str:
    lines = [
        "# Backtest Reality Check",
        "",
        "by The Hermes Trader",
        "",
        "Stress-test your backtest before the market does.",
        "",
        "## Summary",
        "",
        f"- Reality Score: {result.reality_score}/100",
        f"- Risk level: {result.risk_level}",
        f"- Confidence: {result.confidence}",
        f"- Critical warnings: {result.critical_warning_count}",
        f"- Sample size: {result.sample_size_label}",
        f"- Source: `{result.source}`",
        "",
    ]

    lines.extend(_section("What Looks Reasonable", result.positives))
    lines.extend(_section("Suspicious Signals", result.warnings))
    lines.extend(_section("Metrics Needing Context", result.context_notes))

    lines.extend(["## Missing Assumptions", ""])
    if result.missing_assumptions:
        lines.extend(f"- {assumption}" for assumption in result.missing_assumptions)
    else:
        lines.append("- No major missing assumptions detected by the MVP rules.")
    lines.append("")

    lines.extend(["## Outlier Dependency", ""])
    if result.best_trade_profit_share is None:
        lines.append("- Best trade profit share: not applicable because total PnL is not positive.")
    else:
        lines.append(f"- Best trade profit share: {result.best_trade_profit_share:.1%}")
    for outlier in result.outlier_results:
        lines.append(
            f"- Remove top {outlier.removed}: remaining total PnL = "
            f"{outlier.remaining_total_pnl:.2f}"
        )
    lines.append("")

    metrics = result.metrics
    profit_factor = "n/a"
    if metrics.profit_factor is not None:
        profit_factor = "infinite" if isinf(metrics.profit_factor) else f"{metrics.profit_factor:.2f}"

    lines.extend(
        [
            "## Basic Metrics",
            "",
            f"- Trades: {metrics.trade_count}",
            f"- Total PnL: {metrics.total_pnl:.2f}",
            f"- Gross profit: {metrics.gross_profit:.2f}",
            f"- Gross loss: {metrics.gross_loss:.2f}",
            f"- Win rate: {metrics.win_rate:.1%}",
            f"- Average win: {metrics.average_win:.2f}",
            f"- Average loss: {metrics.average_loss:.2f}",
            f"- Profit factor: {profit_factor}",
            f"- Max cumulative drawdown: {metrics.max_drawdown:.2f}",
            f"- Longest losing streak: {metrics.longest_losing_streak}",
            f"- Best trade: {metrics.best_trade:.2f}",
            f"- Worst trade: {metrics.worst_trade:.2f}",
            "",
            "## Recommended Next Questions",
            "",
        ]
    )

    if result.next_steps:
        lines.extend(f"- {step}" for step in result.next_steps)
    else:
        lines.append("- Validate the same strategy on unseen data and document all execution assumptions.")

    lines.extend(
        [
            "",
            "## Disclaimer",
            "",
            (
                "This report audits backtest quality signals. It does not provide trading "
                "signals, investment advice, or a guarantee that a strategy is profitable."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _section(title: str, findings: list[Finding]) -> list[str]:
    lines = [f"## {title}", ""]
    if not findings:
        lines.append("- None detected by the MVP rules.")
    else:
        for finding in findings:
            lines.append(f"- {finding.title}: {finding.detail}")
    lines.append("")
    return lines
