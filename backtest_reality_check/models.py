from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Trade:
    index: int
    pnl: float
    raw: dict[str, str]
    trade_id: str | None = None
    entry_date: datetime | None = None
    exit_date: datetime | None = None
    costs: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class CsvIssue:
    row: int | None
    message: str


@dataclass(frozen=True)
class LoadedTrades:
    source: Path
    trades: list[Trade]
    headers: list[str]
    normalized_columns: dict[str, str]
    cost_columns_present: set[str]
    issues: list[CsvIssue] = field(default_factory=list)


@dataclass(frozen=True)
class BasicMetrics:
    trade_count: int
    total_pnl: float
    gross_profit: float
    gross_loss: float
    win_count: int
    loss_count: int
    win_rate: float
    average_win: float
    average_loss: float
    profit_factor: float | None
    max_drawdown: float
    longest_losing_streak: int
    best_trade: float
    worst_trade: float


@dataclass(frozen=True)
class Finding:
    severity: str
    title: str
    detail: str


@dataclass(frozen=True)
class OutlierResult:
    removed: int
    remaining_total_pnl: float


@dataclass(frozen=True)
class AnalysisResult:
    reality_score: int
    confidence: str
    risk_level: str
    sample_size_label: str
    metrics: BasicMetrics
    findings: list[Finding]
    missing_assumptions: list[str]
    next_steps: list[str]
    outlier_results: list[OutlierResult]
    best_trade_profit_share: float | None
    source: Path

    @property
    def critical_warning_count(self) -> int:
        return sum(1 for finding in self.findings if finding.severity == "critical")

    @property
    def warnings(self) -> list[Finding]:
        return [
            finding
            for finding in self.findings
            if finding.severity in {"critical", "warning"}
        ]

    @property
    def positives(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity == "positive"]

    @property
    def context_notes(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity == "context"]


Serializable = dict[str, Any]
