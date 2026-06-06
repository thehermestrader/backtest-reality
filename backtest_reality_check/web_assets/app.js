const elements = {
  fileInput: document.querySelector("#file-input"),
  dropZone: document.querySelector("#drop-zone"),
  selectedFile: document.querySelector("#selected-file"),
  fileName: document.querySelector("#file-name"),
  fileSize: document.querySelector("#file-size"),
  removeFile: document.querySelector("#remove-file"),
  analyzeButton: document.querySelector("#analyze-button"),
  exampleButton: document.querySelector("#example-button"),
  emptyState: document.querySelector("#empty-state"),
  loadingState: document.querySelector("#loading-state"),
  errorState: document.querySelector("#error-state"),
  errorMessage: document.querySelector("#error-message"),
  reportView: document.querySelector("#report-view"),
  reportFilename: document.querySelector("#report-filename"),
  downloadButton: document.querySelector("#download-button"),
  scoreValue: document.querySelector("#score-value"),
  scoreMessage: document.querySelector("#score-message"),
  riskValue: document.querySelector("#risk-value"),
  confidenceValue: document.querySelector("#confidence-value"),
  sampleValue: document.querySelector("#sample-value"),
  criticalValue: document.querySelector("#critical-value"),
  warningsList: document.querySelector("#warnings-list"),
  positivesList: document.querySelector("#positives-list"),
  assumptionsList: document.querySelector("#assumptions-list"),
  nextSteps: document.querySelector("#next-steps"),
  metricsTable: document.querySelector("#metrics-table"),
  outlierCopy: document.querySelector("#outlier-copy"),
  outlierBars: document.querySelector("#outlier-bars"),
};

let selectedFile = null;
let latestReport = "";
let latestFilename = "backtest-reality-check.md";

elements.fileInput.addEventListener("change", () => {
  const [file] = elements.fileInput.files;
  if (file) {
    setSelectedFile(file);
  }
});

["dragenter", "dragover"].forEach((eventName) => {
  elements.dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    elements.dropZone.classList.add("is-dragging");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  elements.dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    elements.dropZone.classList.remove("is-dragging");
  });
});

elements.dropZone.addEventListener("drop", (event) => {
  const [file] = event.dataTransfer.files;
  if (file) {
    setSelectedFile(file);
  }
});

elements.removeFile.addEventListener("click", clearSelectedFile);
elements.analyzeButton.addEventListener("click", analyzeSelectedFile);
elements.exampleButton.addEventListener("click", analyzeExample);
elements.downloadButton.addEventListener("click", downloadReport);

function setSelectedFile(file) {
  if (!file.name.toLowerCase().endsWith(".csv")) {
    showError("Selecciona un archivo con extension .csv.");
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    showError("El archivo supera el limite de 10 MB.");
    return;
  }

  selectedFile = file;
  elements.fileName.textContent = file.name;
  elements.fileSize.textContent = formatBytes(file.size);
  elements.selectedFile.hidden = false;
  elements.analyzeButton.disabled = false;
  elements.errorState.hidden = true;
  if (elements.reportView.hidden) {
    elements.emptyState.hidden = false;
  }
}

function clearSelectedFile() {
  selectedFile = null;
  elements.fileInput.value = "";
  elements.selectedFile.hidden = true;
  elements.analyzeButton.disabled = true;
}

async function analyzeSelectedFile() {
  if (!selectedFile) {
    return;
  }

  setLoading(true);
  try {
    const content = await selectedFile.text();
    await requestAnalysis(selectedFile.name, content);
  } catch (error) {
    showError(error.message || "No se pudo leer el archivo.");
  }
}

async function analyzeExample() {
  setLoading(true);
  try {
    const response = await fetch("/example.csv");
    if (!response.ok) {
      throw new Error("No se pudo cargar el CSV de ejemplo.");
    }
    const content = await response.text();
    await requestAnalysis("trades_basic.csv", content);
  } catch (error) {
    showError(error.message || "No se pudo analizar el ejemplo.");
  }
}

async function requestAnalysis(filename, content) {
  const response = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename, content }),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "El analisis no pudo completarse.");
  }
  renderReport(payload);
}

function setLoading(isLoading) {
  elements.emptyState.hidden = true;
  elements.errorState.hidden = true;
  elements.reportView.hidden = true;
  elements.loadingState.hidden = !isLoading;
  elements.analyzeButton.disabled = isLoading || !selectedFile;
  elements.exampleButton.disabled = isLoading;
}

function showError(message) {
  elements.emptyState.hidden = true;
  elements.loadingState.hidden = true;
  elements.reportView.hidden = true;
  elements.errorMessage.textContent = message;
  elements.errorState.hidden = false;
  elements.analyzeButton.disabled = !selectedFile;
  elements.exampleButton.disabled = false;
}

function renderReport(payload) {
  const analysis = payload.analysis;
  latestReport = payload.report;
  latestFilename = `${stripExtension(payload.filename)}.reality-check.md`;

  elements.reportFilename.textContent = payload.filename;
  elements.scoreValue.textContent = `${analysis.reality_score}/100`;
  elements.scoreValue.parentElement.style.setProperty(
    "--score-color",
    scoreColor(analysis.reality_score),
  );
  elements.scoreMessage.textContent = scoreMessage(analysis.reality_score);
  elements.riskValue.textContent = translateRisk(analysis.risk_level);
  elements.confidenceValue.textContent = translateConfidence(analysis.confidence);
  elements.sampleValue.textContent = translateSample(analysis.sample_size_label);
  elements.criticalValue.textContent = String(analysis.critical_warning_count);

  const warnings = analysis.findings.filter((item) =>
    ["critical", "warning"].includes(item.severity),
  );
  renderFindings(warnings);
  renderPositives(analysis.findings.filter((item) => item.severity === "positive"));
  renderAssumptions(analysis.missing_assumptions);
  renderNextSteps(analysis.next_steps);
  renderMetrics(analysis.metrics);
  renderOutliers(analysis);

  elements.loadingState.hidden = true;
  elements.errorState.hidden = true;
  elements.reportView.hidden = false;
  elements.analyzeButton.disabled = !selectedFile;
  elements.exampleButton.disabled = false;
  elements.reportView.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderFindings(findings) {
  elements.warningsList.replaceChildren();
  if (!findings.length) {
    elements.warningsList.append(createParagraph("No se detectaron alertas con las reglas actuales."));
    return;
  }

  findings.forEach((finding) => {
    const row = document.createElement("article");
    row.className = `finding ${finding.severity}`;

    const severity = document.createElement("span");
    severity.className = "severity";
    severity.textContent = finding.severity === "critical" ? "CRITICA" : "AVISO";

    const copy = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = finding.title;
    const detail = document.createElement("p");
    detail.textContent = finding.detail;
    copy.append(title, detail);
    row.append(severity, copy);
    elements.warningsList.append(row);
  });
}

function renderPositives(findings) {
  elements.positivesList.replaceChildren();
  if (!findings.length) {
    elements.positivesList.append(createParagraph("Todavia no hay suficiente evidencia positiva."));
    return;
  }
  findings.forEach((finding) => {
    const item = document.createElement("p");
    item.className = "plain-item";
    item.textContent = `${finding.title}. ${finding.detail}`;
    elements.positivesList.append(item);
  });
}

function renderAssumptions(assumptions) {
  elements.assumptionsList.replaceChildren();
  const values = assumptions.length
    ? assumptions
    : ["No se detectaron supuestos esenciales ausentes."];
  values.forEach((value) => {
    const item = document.createElement("p");
    item.className = assumptions.length ? "plain-item" : "empty-copy";
    item.textContent = value;
    elements.assumptionsList.append(item);
  });
}

function renderNextSteps(steps) {
  elements.nextSteps.replaceChildren();
  const values = steps.length
    ? steps
    : ["Valida la estrategia con datos no utilizados durante su desarrollo."];
  values.forEach((step) => {
    const item = document.createElement("li");
    item.textContent = step;
    elements.nextSteps.append(item);
  });
}

function renderMetrics(metrics) {
  const rows = [
    ["Operaciones", formatNumber(metrics.trade_count, 0)],
    ["PnL total", formatNumber(metrics.total_pnl)],
    ["Win rate", formatPercent(metrics.win_rate)],
    ["Profit factor", formatProfitFactor(metrics.profit_factor)],
    ["Drawdown maximo", formatNumber(metrics.max_drawdown)],
    ["Peor racha", `${metrics.longest_losing_streak} perdidas`],
    ["Mejor operacion", formatNumber(metrics.best_trade)],
    ["Peor operacion", formatNumber(metrics.worst_trade)],
  ];
  elements.metricsTable.replaceChildren();
  rows.forEach(([label, value]) => {
    const row = document.createElement("tr");
    const heading = document.createElement("th");
    const cell = document.createElement("td");
    heading.scope = "row";
    heading.textContent = label;
    cell.textContent = value;
    row.append(heading, cell);
    elements.metricsTable.append(row);
  });
}

function renderOutliers(analysis) {
  const share = analysis.best_trade_profit_share;
  elements.outlierCopy.textContent =
    share === null
      ? "No se puede calcular el peso de la mejor operacion porque el PnL total no es positivo."
      : `La mejor operacion aporta ${formatPercent(share)} del resultado total.`;

  elements.outlierBars.replaceChildren();
  const baseline = Math.max(Math.abs(analysis.metrics.total_pnl), 1);
  analysis.outlier_results.forEach((result) => {
    const row = document.createElement("div");
    row.className = "outlier-row";

    const label = document.createElement("span");
    label.textContent = `Sin top ${result.removed}`;

    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill";
    const width = Math.min(Math.abs(result.remaining_total_pnl) / baseline, 1) * 100;
    fill.style.setProperty("--bar-width", `${Math.max(width, 2)}%`);
    fill.style.setProperty(
      "--bar-color",
      result.remaining_total_pnl > 0 ? "var(--positive)" : "var(--critical)",
    );
    track.append(fill);

    const value = document.createElement("strong");
    value.textContent = formatNumber(result.remaining_total_pnl);
    row.append(label, track, value);
    elements.outlierBars.append(row);
  });
}

function downloadReport() {
  const blob = new Blob([latestReport], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = latestFilename;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function createParagraph(text) {
  const paragraph = document.createElement("p");
  paragraph.className = "empty-copy";
  paragraph.textContent = text;
  return paragraph;
}

function stripExtension(filename) {
  return filename.replace(/\.[^.]+$/, "");
}

function formatBytes(bytes) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatNumber(value, digits = 2) {
  return new Intl.NumberFormat("es-ES", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

function formatPercent(value) {
  return new Intl.NumberFormat("es-ES", {
    style: "percent",
    maximumFractionDigits: 1,
  }).format(value);
}

function formatProfitFactor(value) {
  if (value === null) {
    return "No disponible";
  }
  if (value === "infinite") {
    return "Infinito";
  }
  return formatNumber(value);
}

function translateRisk(value) {
  return { High: "Alto", Medium: "Medio", Low: "Bajo" }[value] || value;
}

function translateConfidence(value) {
  return { Low: "Baja", Medium: "Media", Higher: "Mayor" }[value] || value;
}

function translateSample(value) {
  return {
    "Very weak": "Muy debil",
    Preliminary: "Preliminar",
    Acceptable: "Aceptable",
    "Better base": "Mejor base",
  }[value] || value;
}

function scoreColor(score) {
  if (score < 50) {
    return "var(--critical)";
  }
  if (score < 75) {
    return "var(--warning)";
  }
  return "var(--positive)";
}

function scoreMessage(score) {
  if (score < 50) {
    return "Necesita una revision seria antes de confiar.";
  }
  if (score < 75) {
    return "Hay señales razonables, pero tambien dudas importantes.";
  }
  return "No elimina el riesgo, pero la base parece mas consistente.";
}
