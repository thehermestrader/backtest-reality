from __future__ import annotations

from .metrics import calculate_basic_metrics
from .models import AnalysisResult, Finding, LoadedTrades, OutlierResult


def analyze(loaded: LoadedTrades) -> AnalysisResult:
    metrics = calculate_basic_metrics(loaded.trades)
    findings: list[Finding] = []
    missing_assumptions: list[str] = []
    next_steps: list[str] = []

    _add_data_findings(loaded, findings, next_steps)
    _add_sample_size_findings(metrics.trade_count, findings, next_steps)
    _add_cost_findings(loaded, findings, missing_assumptions, next_steps)
    _add_drawdown_findings(metrics, findings, next_steps)
    _add_overfit_findings(metrics, findings, next_steps)

    outlier_results, best_trade_share = _outlier_results(loaded.trades)
    _add_outlier_findings(metrics.total_pnl, outlier_results, best_trade_share, findings, next_steps)

    if not findings:
        findings.append(
            Finding(
                severity="positive",
                title="No obvious structural issues detected",
                detail="The available trade data did not trigger the MVP warning rules.",
            )
        )

    score = _score(findings, metrics.trade_count)
    confidence = _confidence(metrics.trade_count, loaded)
    risk_level = _risk_level(score, findings)

    return AnalysisResult(
        reality_score=score,
        confidence=confidence,
        risk_level=risk_level,
        sample_size_label=_sample_size_label(metrics.trade_count),
        metrics=metrics,
        findings=findings,
        missing_assumptions=_dedupe(missing_assumptions),
        next_steps=_dedupe(next_steps),
        outlier_results=outlier_results,
        best_trade_profit_share=best_trade_share,
        source=loaded.source,
    )


def _add_data_findings(
    loaded: LoadedTrades,
    findings: list[Finding],
    next_steps: list[str],
) -> None:
    if not loaded.trades:
        findings.append(
            Finding(
                severity="critical",
                title="No usable trades found",
                detail="The CSV did not contain valid trade rows with numeric PnL.",
            )
        )
        next_steps.append("Export trades with one row per completed trade and a numeric PnL column.")
        return

    if loaded.issues:
        severity = "critical" if any(issue.row is None for issue in loaded.issues) else "warning"
        issue_text = "; ".join(issue.message for issue in loaded.issues[:5])
        if len(loaded.issues) > 5:
            issue_text += f"; plus {len(loaded.issues) - 5} more issue(s)"
        findings.append(
            Finding(
                severity=severity,
                title="Data quality issues detected",
                detail=issue_text,
            )
        )
        next_steps.append("Review the CSV export for invalid PnL values, duplicated trades, and date inconsistencies.")

    has_any_date = any(trade.entry_date or trade.exit_date for trade in loaded.trades)
    if not has_any_date:
        findings.append(
            Finding(
                severity="context",
                title="No trade dates detected",
                detail="Period length, recovery time, and market regime coverage cannot be checked.",
            )
        )
        next_steps.append("Include entry and exit dates so period length and recovery behavior can be audited.")


def _add_sample_size_findings(
    trade_count: int,
    findings: list[Finding],
    next_steps: list[str],
) -> None:
    label = _sample_size_label(trade_count)
    if trade_count < 30:
        findings.append(
            Finding(
                severity="critical",
                title="Sample size is very weak",
                detail=f"{trade_count} trades is too small for reliable confidence.",
            )
        )
        next_steps.append("Test on a longer period or more instruments before trusting the result.")
    elif trade_count < 100:
        findings.append(
            Finding(
                severity="warning",
                title="Sample size is preliminary",
                detail=f"{trade_count} trades can reveal early signals, but confidence is limited.",
            )
        )
        next_steps.append("Treat the result as preliminary until the trade count exceeds 100.")
    elif trade_count < 300:
        findings.append(
            Finding(
                severity="positive",
                title="Sample size is acceptable",
                detail=f"{trade_count} trades gives a more useful base, though context still matters.",
            )
        )
    else:
        findings.append(
            Finding(
                severity="positive",
                title="Sample size has a stronger base",
                detail=f"{trade_count} trades gives the analysis more room to detect fragile behavior.",
            )
        )

    findings.append(
        Finding(
            severity="context",
            title="Sample size bucket",
            detail=label,
        )
    )


def _add_cost_findings(
    loaded: LoadedTrades,
    findings: list[Finding],
    missing_assumptions: list[str],
    next_steps: list[str],
) -> None:
    if not loaded.cost_columns_present:
        missing_assumptions.extend(["commissions", "slippage", "spread", "funding or exchange fees"])
        findings.append(
            Finding(
                severity="critical",
                title="Trading costs are missing",
                detail="No commission, fee, spread, slippage, or funding columns were detected.",
            )
        )
        next_steps.append("Rerun the backtest with realistic commissions, spread, slippage, and funding assumptions.")
        return

    all_costs = [
        value
        for trade in loaded.trades
        for field, value in trade.costs.items()
        if field in loaded.cost_columns_present
    ]
    if all_costs and all(abs(value) == 0 for value in all_costs):
        missing_assumptions.extend(["non-zero execution costs", "slippage", "spread realism"])
        findings.append(
            Finding(
                severity="warning",
                title="Cost columns are present but zero",
                detail="The CSV includes cost columns, but every parsed cost value is zero.",
            )
        )
        next_steps.append("Confirm that zero costs are intentional and realistic for the traded venue.")
    else:
        findings.append(
            Finding(
                severity="positive",
                title="Cost assumptions are represented",
                detail="At least one execution cost column was detected with non-zero values.",
            )
        )


def _add_drawdown_findings(metrics, findings: list[Finding], next_steps: list[str]) -> None:
    if metrics.total_pnl <= 0:
        return
    drawdown_ratio = metrics.max_drawdown / metrics.total_pnl if metrics.total_pnl else 0.0
    if drawdown_ratio >= 0.5:
        findings.append(
            Finding(
                severity="warning",
                title="Drawdown is large relative to profit",
                detail=(
                    f"Max cumulative drawdown is {metrics.max_drawdown:.2f}, "
                    f"about {drawdown_ratio:.0%} of total PnL."
                ),
            )
        )
        next_steps.append("Check whether the account could survive a worse losing streak than the backtest observed.")

    if metrics.longest_losing_streak >= 8:
        findings.append(
            Finding(
                severity="warning",
                title="Long losing streak detected",
                detail=f"The longest losing streak is {metrics.longest_losing_streak} trades.",
            )
        )
        next_steps.append("Stress-test position sizing against longer losing streaks.")


def _add_overfit_findings(metrics, findings: list[Finding], next_steps: list[str]) -> None:
    if metrics.trade_count == 0:
        return
    if metrics.win_rate >= 0.85 and metrics.trade_count < 100:
        findings.append(
            Finding(
                severity="warning",
                title="High win rate with limited sample",
                detail=(
                    f"Win rate is {metrics.win_rate:.0%} across only "
                    f"{metrics.trade_count} trades."
                ),
            )
        )
        next_steps.append("Check whether parameters were optimized until the win rate looked unusually clean.")

    if metrics.profit_factor is None:
        return
    if metrics.profit_factor == float("inf") and metrics.trade_count < 100:
        findings.append(
            Finding(
                severity="warning",
                title="No losing trades in a limited sample",
                detail="A perfect loss-free backtest usually needs strong methodological scrutiny.",
            )
        )
        next_steps.append("Verify that losing trades were not filtered out by export or strategy logic.")
    elif metrics.profit_factor >= 4 and metrics.trade_count < 100:
        findings.append(
            Finding(
                severity="warning",
                title="Profit factor may be exaggerated",
                detail=f"Profit factor is {metrics.profit_factor:.2f} with fewer than 100 trades.",
            )
        )
        next_steps.append("Validate the strategy on unseen data and document how many parameter searches were tried.")


def _outlier_results(trades) -> tuple[list[OutlierResult], float | None]:
    pnls = [trade.pnl for trade in trades]
    total = sum(pnls)
    sorted_pnls = sorted(pnls, reverse=True)
    results: list[OutlierResult] = []
    for removed in (1, 3, 5):
        if len(sorted_pnls) >= removed:
            results.append(
                OutlierResult(
                    removed=removed,
                    remaining_total_pnl=sum(sorted_pnls[removed:]),
                )
            )

    best_share = None
    if total > 0 and sorted_pnls and sorted_pnls[0] > 0:
        best_share = sorted_pnls[0] / total
    return results, best_share


def _add_outlier_findings(
    total_pnl: float,
    outlier_results: list[OutlierResult],
    best_trade_share: float | None,
    findings: list[Finding],
    next_steps: list[str],
) -> None:
    if best_trade_share is not None and best_trade_share >= 0.4:
        findings.append(
            Finding(
                severity="warning",
                title="Best trade dominates the result",
                detail=f"The best trade contributes about {best_trade_share:.0%} of total PnL.",
            )
        )
        next_steps.append("Inspect the largest winning trades and verify they are realistic and repeatable.")

    if total_pnl > 0:
        for result in outlier_results:
            if result.remaining_total_pnl <= 0:
                findings.append(
                    Finding(
                        severity="critical",
                        title=f"Strategy depends on top {result.removed} trade(s)",
                        detail=(
                            f"Removing the top {result.removed} trade(s) changes total PnL "
                            f"to {result.remaining_total_pnl:.2f}."
                        ),
                    )
                )
                next_steps.append("Retest after excluding top outliers and compare whether the edge survives.")
                break


def _score(findings: list[Finding], trade_count: int) -> int:
    score = 100
    for finding in findings:
        if finding.severity == "critical":
            score -= 18
        elif finding.severity == "warning":
            score -= 9
        elif finding.severity == "context":
            score -= 3

    if trade_count < 30:
        score -= 10
    elif trade_count < 100:
        score -= 4

    return max(0, min(100, score))


def _confidence(trade_count: int, loaded: LoadedTrades) -> str:
    has_dates = any(trade.entry_date or trade.exit_date for trade in loaded.trades)
    has_costs = bool(loaded.cost_columns_present)
    if trade_count >= 300 and has_dates and has_costs:
        return "Higher"
    if trade_count >= 100 and has_costs:
        return "Medium"
    return "Low"


def _risk_level(score: int, findings: list[Finding]) -> str:
    if any(finding.severity == "critical" for finding in findings) or score < 50:
        return "High"
    if score < 75:
        return "Medium"
    return "Low"


def _sample_size_label(trade_count: int) -> str:
    if trade_count < 30:
        return "Very weak"
    if trade_count < 100:
        return "Preliminary"
    if trade_count < 300:
        return "Acceptable"
    return "Better base"


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for value in values:
        if value not in seen:
            deduped.append(value)
            seen.add(value)
    return deduped
