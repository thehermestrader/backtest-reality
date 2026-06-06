from __future__ import annotations

import json
import tempfile
import threading
import webbrowser
from dataclasses import asdict, replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from math import isinf
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .checks import analyze
from .csv_loader import load_trades_csv
from .models import Finding
from .report import render_markdown


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ASSET_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


def run_web_app(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    server = ThreadingHTTPServer((host, port), RealityCheckHandler)
    url = f"http://{host}:{server.server_port}"
    print(f"Backtest Reality Check: {url}")
    print("Press Ctrl+C to stop.")

    if open_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()

    try:
        server.serve_forever()
    finally:
        server.server_close()


def analyze_csv_content(filename: str, content: str) -> dict[str, Any]:
    safe_name = Path(filename).name or "trades.csv"
    if not safe_name.lower().endswith(".csv"):
        raise ValueError("El archivo debe tener extension .csv.")
    if not content.strip():
        raise ValueError("El archivo CSV esta vacio.")

    with tempfile.TemporaryDirectory() as directory:
        csv_path = Path(directory) / safe_name
        csv_path.write_text(content, encoding="utf-8")
        loaded = replace(load_trades_csv(csv_path), source=Path(safe_name))
        result = analyze(loaded)
        report = render_markdown(result)

    return {
        "analysis": _serialize_analysis(result),
        "report": report,
        "filename": safe_name,
    }


def _serialize_analysis(result) -> dict[str, Any]:
    metrics = asdict(result.metrics)
    if metrics["profit_factor"] is not None and isinf(metrics["profit_factor"]):
        metrics["profit_factor"] = "infinite"

    return {
        "reality_score": result.reality_score,
        "confidence": result.confidence,
        "risk_level": result.risk_level,
        "sample_size_label": result.sample_size_label,
        "critical_warning_count": result.critical_warning_count,
        "metrics": metrics,
        "findings": [
            _translate_finding(finding, result)
            for finding in result.findings
        ],
        "missing_assumptions": [
            ASSUMPTION_TRANSLATIONS.get(value, value)
            for value in result.missing_assumptions
        ],
        "next_steps": [
            NEXT_STEP_TRANSLATIONS.get(value, value)
            for value in result.next_steps
        ],
        "outlier_results": [asdict(item) for item in result.outlier_results],
        "best_trade_profit_share": result.best_trade_profit_share,
    }


ASSUMPTION_TRANSLATIONS = {
    "commissions": "comisiones",
    "slippage": "slippage",
    "spread": "spread",
    "funding or exchange fees": "funding o comisiones del exchange",
    "non-zero execution costs": "costes de ejecucion distintos de cero",
    "spread realism": "realismo del spread",
}

NEXT_STEP_TRANSLATIONS = {
    "Export trades with one row per completed trade and a numeric PnL column.": (
        "Exporta una fila por operacion cerrada e incluye una columna PnL numerica."
    ),
    "Review the CSV export for invalid PnL values, duplicated trades, and date inconsistencies.": (
        "Revisa valores PnL invalidos, operaciones duplicadas y fechas incoherentes."
    ),
    "Include entry and exit dates so period length and recovery behavior can be audited.": (
        "Incluye fechas de entrada y salida para revisar el periodo y la recuperacion."
    ),
    "Test on a longer period or more instruments before trusting the result.": (
        "Prueba un periodo mas largo o mas instrumentos antes de confiar en el resultado."
    ),
    "Treat the result as preliminary until the trade count exceeds 100.": (
        "Considera el resultado preliminar hasta superar las 100 operaciones."
    ),
    "Rerun the backtest with realistic commissions, spread, slippage, and funding assumptions.": (
        "Repite el backtest con comisiones, spread, slippage y funding realistas."
    ),
    "Confirm that zero costs are intentional and realistic for the traded venue.": (
        "Confirma que los costes cero son intencionados y realistas para ese mercado."
    ),
    "Check whether the account could survive a worse losing streak than the backtest observed.": (
        "Comprueba si la cuenta soportaria una racha peor que la observada."
    ),
    "Stress-test position sizing against longer losing streaks.": (
        "Prueba el tamaño de posicion frente a rachas de perdidas mas largas."
    ),
    "Check whether parameters were optimized until the win rate looked unusually clean.": (
        "Comprueba si los parametros se optimizaron hasta lograr un win rate poco realista."
    ),
    "Verify that losing trades were not filtered out by export or strategy logic.": (
        "Verifica que el export o la estrategia no hayan excluido operaciones perdedoras."
    ),
    "Validate the strategy on unseen data and document how many parameter searches were tried.": (
        "Valida con datos no vistos y documenta cuantas combinaciones de parametros probaste."
    ),
    "Inspect the largest winning trades and verify they are realistic and repeatable.": (
        "Revisa las mayores ganancias y confirma que son realistas y repetibles."
    ),
    "Retest after excluding top outliers and compare whether the edge survives.": (
        "Repite la prueba sin los mayores outliers y comprueba si la ventaja sobrevive."
    ),
}


def _translate_finding(finding: Finding, result) -> dict[str, str]:
    metrics = result.metrics
    title = finding.title
    translations: dict[str, tuple[str, str]] = {
        "No usable trades found": (
            "No hay operaciones utilizables",
            "El CSV no contiene filas validas con un PnL numerico.",
        ),
        "No trade dates detected": (
            "No se detectaron fechas",
            "No es posible revisar la duracion, recuperacion ni contextos de mercado.",
        ),
        "Sample size is very weak": (
            "La muestra es muy debil",
            f"{metrics.trade_count} operaciones son insuficientes para tener confianza.",
        ),
        "Sample size is preliminary": (
            "La muestra es preliminar",
            f"{metrics.trade_count} operaciones permiten una primera lectura, pero con confianza limitada.",
        ),
        "Sample size is acceptable": (
            "La muestra es aceptable",
            f"{metrics.trade_count} operaciones ofrecen una base mas util, aunque el contexto sigue importando.",
        ),
        "Sample size has a stronger base": (
            "La muestra tiene una base mas solida",
            f"{metrics.trade_count} operaciones permiten detectar mejor comportamientos fragiles.",
        ),
        "Sample size bucket": (
            "Nivel de muestra",
            {
                "Very weak": "Muy debil",
                "Preliminary": "Preliminar",
                "Acceptable": "Aceptable",
                "Better base": "Mejor base",
            }.get(finding.detail, finding.detail),
        ),
        "Trading costs are missing": (
            "Faltan los costes de trading",
            "No se detectaron comisiones, fees, spread, slippage ni funding.",
        ),
        "Cost columns are present but zero": (
            "Los costes aparecen, pero valen cero",
            "El CSV incluye columnas de costes, pero todos los valores son cero.",
        ),
        "Cost assumptions are represented": (
            "Los costes estan representados",
            "Se detecto al menos un coste de ejecucion con valores distintos de cero.",
        ),
        "Drawdown is large relative to profit": (
            "El drawdown es alto frente al beneficio",
            (
                f"El drawdown maximo es {metrics.max_drawdown:.2f}, frente a un "
                f"PnL total de {metrics.total_pnl:.2f}."
            ),
        ),
        "Long losing streak detected": (
            "Se detecto una racha larga de perdidas",
            f"La peor racha alcanza {metrics.longest_losing_streak} operaciones.",
        ),
        "High win rate with limited sample": (
            "Win rate alto con una muestra limitada",
            f"El win rate es {metrics.win_rate:.0%} en solo {metrics.trade_count} operaciones.",
        ),
        "No losing trades in a limited sample": (
            "No hay perdidas en una muestra limitada",
            "Un backtest perfecto necesita una revision metodologica especialmente cuidadosa.",
        ),
        "Profit factor may be exaggerated": (
            "El profit factor puede estar inflado",
            f"El profit factor es {metrics.profit_factor:.2f} con menos de 100 operaciones.",
        ),
        "Best trade dominates the result": (
            "La mejor operacion domina el resultado",
            (
                f"La mejor operacion aporta aproximadamente "
                f"{result.best_trade_profit_share:.0%} del PnL total."
            ),
        ),
        "No obvious structural issues detected": (
            "No se detectaron problemas estructurales evidentes",
            "Los datos disponibles no activaron las alertas actuales.",
        ),
    }

    if title == "Data quality issues detected":
        translated_title = "Se detectaron problemas de calidad de datos"
        translated_detail = (
            finding.detail
            .replace("Missing required PnL column.", "Falta una columna PnL.")
            .replace("Invalid PnL value", "Valor PnL invalido")
            .replace("Duplicate trade id", "ID de operacion duplicado")
            .replace(
                "Exit date is earlier than entry date.",
                "La fecha de salida es anterior a la entrada.",
            )
            .replace("more issue(s)", "problemas adicionales")
        )
        return {
            "severity": finding.severity,
            "title": translated_title,
            "detail": translated_detail,
        }

    if title.startswith("Strategy depends on top "):
        removed = next(
            (
                item.removed
                for item in result.outlier_results
                if f"top {item.removed} trade(s)" in title
            ),
            1,
        )
        remaining = next(
            (
                item.remaining_total_pnl
                for item in result.outlier_results
                if item.removed == removed
            ),
            0.0,
        )
        return {
            "severity": finding.severity,
            "title": f"El resultado depende del top {removed}",
            "detail": (
                f"Al quitar las {removed} mejores operaciones, el PnL queda en "
                f"{remaining:.2f}."
            ),
        }

    translated = translations.get(title)
    if translated:
        return {
            "severity": finding.severity,
            "title": translated[0],
            "detail": translated[1],
        }
    return asdict(finding)


class RealityCheckHandler(BaseHTTPRequestHandler):
    server_version = "BacktestRealityCheck/0.2"

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._serve_asset("index.html")
            return
        if path == "/example.csv":
            self._serve_example()
            return
        if path.startswith("/assets/"):
            self._serve_asset(path.removeprefix("/assets/"))
            return
        if path == "/api/health":
            self._send_json({"status": "ok"})
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/analyze":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_length = self._content_length()
        if content_length is None:
            return
        if content_length > MAX_UPLOAD_BYTES:
            self._send_json(
                {"error": "El archivo supera el limite de 10 MB."},
                status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
            return

        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
            filename = str(payload.get("filename", "trades.csv"))
            content = payload.get("content")
            if not isinstance(content, str):
                raise ValueError("No se recibio contenido CSV valido.")
            response = analyze_csv_content(filename, content)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(
                {"error": "La solicitud no contiene JSON valido."},
                status=HTTPStatus.BAD_REQUEST,
            )
            return
        except (OSError, ValueError) as error:
            self._send_json(
                {"error": str(error)},
                status=HTTPStatus.BAD_REQUEST,
            )
            return

        self._send_json(response)

    def log_message(self, format: str, *args: object) -> None:
        return

    def _content_length(self) -> int | None:
        raw_length = self.headers.get("Content-Length")
        if not raw_length:
            self._send_json(
                {"error": "Falta Content-Length."},
                status=HTTPStatus.LENGTH_REQUIRED,
            )
            return None
        try:
            return int(raw_length)
        except ValueError:
            self._send_json(
                {"error": "Content-Length no es valido."},
                status=HTTPStatus.BAD_REQUEST,
            )
            return None

    def _serve_asset(self, name: str) -> None:
        if Path(name).name != name:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        asset = files("backtest_reality_check").joinpath("web_assets", name)
        try:
            content = asset.read_bytes()
        except (FileNotFoundError, IsADirectoryError):
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = ASSET_TYPES.get(Path(name).suffix, "application/octet-stream")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def _serve_example(self) -> None:
        example = files("backtest_reality_check").joinpath(
            "web_assets",
            "example.csv",
        )
        try:
            content = example.read_bytes()
        except FileNotFoundError:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header(
            "Content-Disposition",
            'inline; filename="trades_basic.csv"',
        )
        self.end_headers()
        self.wfile.write(content)

    def _send_json(
        self,
        payload: dict[str, Any],
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        content = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)
