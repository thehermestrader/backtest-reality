from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

from .models import CsvIssue, LoadedTrades, Trade


COLUMN_ALIASES: dict[str, set[str]] = {
    "pnl": {
        "pnl",
        "p_l",
        "pl",
        "profit",
        "profits",
        "net_profit",
        "net_pnl",
        "profit_loss",
        "realized_pnl",
        "realised_pnl",
        "trade_pnl",
        "result",
    },
    "entry_date": {
        "entry_date",
        "entry_time",
        "open_date",
        "open_time",
        "start_date",
        "date_opened",
    },
    "exit_date": {
        "exit_date",
        "exit_time",
        "close_date",
        "close_time",
        "closed_at",
        "date_closed",
    },
    "date": {"date", "time", "datetime", "timestamp"},
    "trade_id": {"trade_id", "id", "ticket", "order_id", "position_id"},
    "commission": {"commission", "commissions", "broker_commission"},
    "fee": {"fee", "fees", "exchange_fee", "exchange_fees"},
    "spread": {"spread", "spread_cost"},
    "slippage": {"slippage", "slippage_cost"},
    "funding": {"funding", "swap", "overnight_fee", "financing"},
}

COST_FIELDS = {"commission", "fee", "spread", "slippage", "funding"}

DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y",
    "%d/%m/%Y %H:%M:%S",
    "%m/%d/%Y",
    "%m/%d/%Y %H:%M:%S",
)


def load_trades_csv(path: str | Path) -> LoadedTrades:
    source = Path(path)
    issues: list[CsvIssue] = []

    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = list(reader.fieldnames or [])
        normalized_columns = _map_columns(headers)
        cost_columns_present = {
            logical for logical in COST_FIELDS if logical in normalized_columns
        }

        if "pnl" not in normalized_columns:
            return LoadedTrades(
                source=source,
                trades=[],
                headers=headers,
                normalized_columns=normalized_columns,
                cost_columns_present=cost_columns_present,
                issues=[CsvIssue(row=None, message="Missing required PnL column.")],
            )

        trades: list[Trade] = []
        seen_ids: set[str] = set()

        for row_number, row in enumerate(reader, start=2):
            pnl_text = row.get(normalized_columns["pnl"], "")
            pnl = _parse_float(pnl_text)
            if pnl is None:
                issues.append(
                    CsvIssue(
                        row=row_number,
                        message=f"Invalid PnL value: {pnl_text!r}.",
                    )
                )
                continue

            trade_id = _get_value(row, normalized_columns, "trade_id")
            if trade_id:
                if trade_id in seen_ids:
                    issues.append(
                        CsvIssue(row=row_number, message=f"Duplicate trade id: {trade_id}.")
                    )
                seen_ids.add(trade_id)

            entry_date = _parse_date(_get_value(row, normalized_columns, "entry_date"))
            exit_date = _parse_date(_get_value(row, normalized_columns, "exit_date"))
            single_date = _parse_date(_get_value(row, normalized_columns, "date"))
            if single_date and not entry_date:
                entry_date = single_date
            if single_date and not exit_date:
                exit_date = single_date

            if entry_date and exit_date and exit_date < entry_date:
                issues.append(
                    CsvIssue(
                        row=row_number,
                        message="Exit date is earlier than entry date.",
                    )
                )

            costs: dict[str, float] = {}
            for cost_field in COST_FIELDS:
                value = _parse_float(_get_value(row, normalized_columns, cost_field))
                if value is not None:
                    costs[cost_field] = value

            trades.append(
                Trade(
                    index=len(trades) + 1,
                    pnl=pnl,
                    raw={key: value or "" for key, value in row.items()},
                    trade_id=trade_id,
                    entry_date=entry_date,
                    exit_date=exit_date,
                    costs=costs,
                )
            )

    return LoadedTrades(
        source=source,
        trades=trades,
        headers=headers,
        normalized_columns=normalized_columns,
        cost_columns_present=cost_columns_present,
        issues=issues,
    )


def _map_columns(headers: list[str]) -> dict[str, str]:
    normalized_to_original = {_normalize(header): header for header in headers}
    mapped: dict[str, str] = {}
    for logical_name, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in normalized_to_original:
                mapped[logical_name] = normalized_to_original[alias]
                break
    return mapped


def _normalize(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", value.strip().lower())
    return normalized.strip("_")


def _get_value(
    row: dict[str, str | None],
    normalized_columns: dict[str, str],
    logical_name: str,
) -> str | None:
    column = normalized_columns.get(logical_name)
    if not column:
        return None
    value = row.get(column)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _parse_float(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    cleaned = cleaned.replace("$", "").replace("EUR", "").replace("USD", "")
    cleaned = cleaned.replace("%", "").replace(" ", "")
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_date(value: str | None) -> datetime | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(cleaned)
    except ValueError:
        pass
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, date_format)
        except ValueError:
            continue
    return None
