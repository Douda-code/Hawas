import { state } from "./state.js";
import { $, escapeHtml, setStatus } from "./ui.js";
import { LABEL_COLORS } from "./constants.js";
import { updateMiniMap } from "./map.js";
/**
 * @param {string} text
 * @param {{ diagnostics?: boolean, ensemble?: boolean }} [options] — ensemble defaults true (multi-model, best extraction)
 */
export async function analyzeText(text, options = {}) {
  const body = { text };
  if (options.diagnostics) body.diagnostics = true;
  if (options.ensemble !== false) body.ensemble = true;
  const res = await fetch("/api/extract", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}
/**
 * @param {File} file
 * @param {{ ensemble?: boolean }} [options]
 */
export async function analyzeFile(file, options = {}) {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("ensemble", options.ensemble === false ? "false" : "true");
  const res = await fetch("/api/extract/file", { method: "POST", body: fd });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}
function renderAnnotatedText(text, entities) {
  if (!entities.length) {
    return `<p class="no-entities">${escapeHtml(text)}</p>`;
  }
  const sorted = [...entities].sort((a, b) => a.start - b.start);
  let html = "";
  let pos = 0;
  for (const ent of sorted) {
    if (ent.start > pos) {
      html += escapeHtml(text.slice(pos, ent.start));
    }
    const color = LABEL_COLORS[ent.label] || "#888";
    html += `<mark class="entity" style="--ent-color:${color}" title="${ent.label}${ent.normalized ? " → " + ent.normalized : ""}">${escapeHtml(ent.word)}<sup class="ent-label">${ent.label}</sup></mark>`;
    pos = ent.end;
  }
  if (pos < text.length) {
    html += escapeHtml(text.slice(pos));
  }
  return html;
}
function renderEntityTable(tableSelector, entities) {
  const tbody = document.querySelector(`${tableSelector} tbody`);
  if (!tbody) return;
  tbody.innerHTML = "";
  if (!entities.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="muted">Aucune entité détectée</td></tr>';
    return;
  }
  for (const ent of entities) {
    const color = LABEL_COLORS[ent.label] || "#888";
    const wikiLink = ent.wikidata_id
      ? `<a href="https://www.wikidata.org/wiki/${ent.wikidata_id}" target="_blank">${ent.wikidata_id}</a>`
      : "—";
    tbody.innerHTML += `<tr>
      <td dir="auto">${escapeHtml(ent.word)}</td>
      <td><span class="label-badge" style="background:${color}">${ent.label}</span></td>
      <td>${ent.normalized || "—"}</td>
      <td>${wikiLink}</td>
    </tr>`;
  }
}
function renderSentiment(boxSelector, sentiment, score) {
  const box = document.querySelector(boxSelector);
  if (!box) return;
  const icons = {
    positif: "\u{1F60A}",
    "négatif": "\u{1F61E}",
    neutre: "\u{1F610}",
    mixte: "\u{1F914}",
    inconnu: "\u{2753}",
  };
  box.innerHTML = `<span class="sentiment-icon">${icons[sentiment] || ""}</span>
    <span>Sentiment : <strong>${sentiment}</strong></span>
    <span class="sentiment-score">(score : ${score})</span>`;
}
/** @typedef {{ resultSection: string, annotatedText: string, entityTable: string, sentimentBox: string, outputJson: string, infoCards: string, extractionInfo: string, diagnosticsBox?: string }} NerPanelSelectors */
/** @type {NerPanelSelectors} */
export const PANEL_ANALYZE = {
  resultSection: "#result-section",
  annotatedText: "#annotated-text",
  entityTable: "#entity-table",
  sentimentBox: "#sentiment-box",
  outputJson: "#output-json",
  infoCards: "#info-cards",
  extractionInfo: "#extraction-info",
};
/** @type {NerPanelSelectors} */
export const PANEL_NER_LAB = {
  resultSection: "#ner-lab-result-section",
  annotatedText: "#ner-lab-annotated-text",
  entityTable: "#ner-lab-entity-table",
  sentimentBox: "#ner-lab-sentiment-box",
  outputJson: "#ner-lab-output-json",
  infoCards: "#ner-lab-info-cards",
  extractionInfo: "#ner-lab-extraction-info",
  diagnosticsBox: "#ner-lab-diagnostics",
};
function renderEnsembleNote(/* els, result */) {
  /** Backend may still return ensemble fields; we keep the UI neutral (no model choice / merge copy). */
  for (const id of ["#ensemble-selection-note", "#ner-lab-ensemble-note"]) {
    const el = document.querySelector(id);
    if (!el) continue;
    el.classList.add("hidden");
    el.innerHTML = "";
  }
}
function renderLabDiagnostics(boxSelector, diagnostics) {
  const box = document.querySelector(boxSelector);
  if (!box) return;
  if (!diagnostics) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  const conf =
    diagnostics.mean_prediction_confidence != null
      ? `${Math.round(diagnostics.mean_prediction_confidence * 1000) / 10} %`
      : "— (aucun jeton B-/I- ou modèle absent)";
  const mode =
    diagnostics.pipeline_mode === "gazetteer+transformer"
      ? "Gazetteer + transformeur"
      : "Gazetteer seul";
  box.classList.remove("hidden");
  box.innerHTML = `
    <h3 class="diagnostics-heading">Indicateurs de cette analyse</h3>
    <ul class="diagnostics-list">
      <li><strong>Pipeline</strong> : ${mode}</li>
      <li><strong>Transformeur chargé</strong> : ${diagnostics.transformer_loaded ? "oui" : "non"}</li>
      <li><strong>Confiance moyenne (sous-mots entité)</strong> : ${conf}</li>
      <li><strong>Jetons étiquetés entité</strong> : ${diagnostics.entity_token_predictions ?? 0}</li>
    </ul>`;
}
function renderInfoCards(result, infoCardsSel, extractionInfoSel) {
  const container = document.querySelector(infoCardsSel);
  const infoSection = document.querySelector(extractionInfoSel);
  if (!container || !infoSection) return;
  const cards = [];
  const sites = result.entities.filter((e) => e.label === "SITE");
  const wilayas = result.entities.filter((e) => e.label === "WILAYA");
  const types = result.entities.filter((e) => e.label === "TYPE");
  const periods = result.entities.filter((e) => e.label === "PERIOD");
  const attrs = result.entities.filter((e) => e.label === "ATTR");
  const sentimentSpans = result.entities.filter((e) => e.label === "SENTIMENT");
  if (sites.length) cards.push({ title: "Site", values: sites.map((e) => e.normalized || e.word) });
  if (wilayas.length) cards.push({ title: "Wilaya", values: wilayas.map((e) => e.normalized || e.word) });
  if (types.length) cards.push({ title: "Type", values: types.map((e) => e.normalized || e.word) });
  if (periods.length) cards.push({ title: "Période", values: periods.map((e) => e.normalized || e.word) });
  if (attrs.length) cards.push({ title: "Attribut", values: attrs.map((e) => e.normalized || e.word) });
  if (sentimentSpans.length)
    cards.push({
      title: "Sentiment (darija)",
      values: sentimentSpans.map((e) => e.word + (e.normalized ? ` → ${e.normalized}` : "")),
    });
  if (!cards.length) {
    infoSection.classList.add("hidden");
    return;
  }
  infoSection.classList.remove("hidden");
  container.innerHTML = cards
    .map(
      (c) =>
        `<div class="info-card"><h4>${c.title}</h4><p>${[...new Set(c.values)].join(", ")}</p></div>`
    )
    .join("");
}
/**
 * @param {object} result
 * @param {{ useMap?: boolean, els?: NerPanelSelectors }} [options]
 */
export function showResult(result, options = {}) {
  const useMap = options.useMap !== false;
  const els = options.els || PANEL_ANALYZE;
  const section = document.querySelector(els.resultSection);
  if (!section) return;
  section.classList.remove("hidden");
  renderEnsembleNote();
  const ann = document.querySelector(els.annotatedText);
  if (ann) ann.innerHTML = renderAnnotatedText(result.text, result.entities);
  renderEntityTable(els.entityTable, result.entities);
  renderSentiment(els.sentimentBox, result.sentiment, result.sentiment_score || 0);
  const jsonEl = document.querySelector(els.outputJson);
  if (jsonEl) jsonEl.textContent = JSON.stringify(result, null, 2);
  if (useMap) void updateMiniMap(result.entities);
  renderInfoCards(result, els.infoCards, els.extractionInfo);
  if (els.diagnosticsBox) {
    renderLabDiagnostics(els.diagnosticsBox, result.diagnostics);
  }
}
export async function loadNerModelProfile() {
  const host = document.querySelector("#ner-model-profile");
  if (!host) return;
  host.innerHTML = '<p class="muted">Chargement…</p>';
  try {
    const info = await fetch("/api/ner/model-info").then((r) => {
      if (!r.ok) throw new Error(r.statusText);
      return r.json();
    });
    const labels = (info.entity_labels || []).map((l) => `<span class="label-chip">${escapeHtml(l)}</span>`).join(" ");
    const steps = (info.pipeline_steps || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("");
    const strengths = (info.strengths || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("");
    const weaknesses = (info.weaknesses || []).map((w) => `<li>${escapeHtml(w)}</li>`).join("");
    const loaded = info.transformer_loaded
      ? '<span class="badge badge-ok">Transformeur actif</span>'
      : '<span class="badge badge-warn">Gazetteer seul (aucun bundle PyTorch/ONNX trouvé sous models/ner_tourism/)</span>';
    host.innerHTML = `
      <div class="model-profile-grid">
        <div class="model-profile-card">
          <h3>État</h3>
          <p>${loaded}</p>
          <p class="muted small">Répertoire modèle : <code>${escapeHtml(info.model_dir || "")}</code></p>
        </div>
        <div class="model-profile-card">
          <h3>Étiquettes d’entités</h3>
          <p class="label-chips">${labels || "<span class=\"muted\">—</span>"}</p>
        </div>
        <div class="model-profile-card model-profile-card--wide">
          <h3>Pipeline</h3>
          <ol class="pipeline-steps">${steps}</ol>
        </div>
        <div class="model-profile-card model-profile-card--wide">
          <h3>Confiance (extraction)</h3>
          <p class="small">${escapeHtml(info.confidence_note || "")}</p>
        </div>
        <div class="model-profile-card model-profile-card--wide">
          <h3>Sentiment</h3>
          <p class="small">${escapeHtml(info.sentiment_note || "")}</p>
        </div>
        <div class="model-profile-card">
          <h3>Forces</h3>
          <ul class="analysis-list">${strengths}</ul>
        </div>
        <div class="model-profile-card">
          <h3>Limites</h3>
          <ul class="analysis-list">${weaknesses}</ul>
        </div>
      </div>`;
  } catch (e) {
    host.innerHTML = `<p class="status-msg error">Impossible de charger le profil modèle : ${escapeHtml(e.message)}</p>`;
  }
}
/**
 * @param {object} opts
 * @param {string} opts.btnAnalyze
 * @param {string} opts.inputText
 * @param {string} opts.fileUpload
 * @param {string} opts.statusSelector
 * @param {NerPanelSelectors} opts.els
 * @param {boolean} opts.useMap
 * @param {boolean} opts.diagnostics
 * @param {"main" | "lab"} opts.persist
 * @param {string} opts.jsonToggle
 * @param {string} [opts.exportCsv]
 */
function wireNerPanel(opts) {
  const {
    btnAnalyze,
    inputText,
    fileUpload,
    statusSelector,
    els,
    useMap,
    diagnostics,
    persist,
    jsonToggle,
    exportCsv,
  } = opts;
  const btn = document.querySelector(btnAnalyze);
  if (!btn) return;
  btn.addEventListener("click", async () => {
    const text = document.querySelector(inputText)?.value?.trim() || "";
    if (!text) return;
    setStatus("Analyse en cours…", false, statusSelector);
    try {
      const result = await analyzeText(text, { diagnostics, ensemble: true });
      if (persist === "main") {
        state.lastResult = result;
        state.lastText = text;
        $("#btn-save").disabled = false;
      } else {
        state.lastLabResult = result;
      }
      showResult(result, { useMap, els });
      setStatus("Analyse terminée", false, statusSelector);
    } catch (e) {
      setStatus(e.message, true, statusSelector);
    }
  });
  const fileEl = document.querySelector(fileUpload);
  if (fileEl) {
    fileEl.addEventListener("change", async (ev) => {
      const f = ev.target.files[0];
      if (!f) return;
      setStatus("Analyse du fichier…", false, statusSelector);
      try {
        const result = await analyzeFile(f, { ensemble: true });
        const text = result.text || "";
        const input = document.querySelector(inputText);
        if (input) input.value = text.slice(0, 5000);
        if (persist === "main") {
          state.lastResult = result;
          state.lastText = text;
          $("#btn-save").disabled = false;
        } else {
          state.lastLabResult = result;
        }
        showResult(result, { useMap, els });
        if (diagnostics) {
          setStatus(
            "Fichier analysé — relancez « Lancer le test » sur le texte pour les diagnostics complets.",
            false,
            statusSelector
          );
        } else {
          setStatus("Fichier analysé", false, statusSelector);
        }
      } catch (e) {
        setStatus(e.message, true, statusSelector);
      }
      ev.target.value = "";
    });
  }
  document.querySelector(jsonToggle)?.addEventListener("click", () => {
    document.querySelector(els.outputJson)?.classList.toggle("hidden");
  });
  document.querySelector(exportCsv)?.addEventListener("click", () => {
    const result = persist === "main" ? state.lastResult : state.lastLabResult;
    if (!result?.entities?.length) return;
    const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const header = ["start", "end", "word", "label", "normalized", "wikidata_id"];
    const lines = [
      header.join(","),
      ...result.entities.map((e) =>
        [e.start, e.end, e.word, e.label, e.normalized ?? "", e.wikidata_id ?? ""].map(esc).join(",")
      ),
    ];
    const blob = new Blob(["\ufeff" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = persist === "lab" ? "hawas_ner_lab_entites.csv" : "hawas_entites.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  });
}
export function initNerEvents() {
  wireNerPanel({
    btnAnalyze: "#btn-analyze",
    inputText: "#input-text",
    fileUpload: "#file-upload",
    statusSelector: "#status-msg",
    els: PANEL_ANALYZE,
    useMap: true,
    diagnostics: false,
    persist: "main",
    jsonToggle: "#btn-json-toggle",
    exportCsv: "#btn-export-entities-csv",
  });
  wireNerPanel({
    btnAnalyze: "#ner-lab-btn-analyze",
    inputText: "#ner-lab-input-text",
    fileUpload: "#ner-lab-file-upload",
    statusSelector: "#ner-lab-status-msg",
    els: PANEL_NER_LAB,
    useMap: false,
    diagnostics: true,
    persist: "lab",
    jsonToggle: "#ner-lab-btn-json-toggle",
    exportCsv: "#ner-lab-btn-export-entities-csv",
  });
  $("#btn-save")?.addEventListener("click", async () => {
    if (!state.lastResult || !state.lastText) return;
    try {
      await fetch("/api/sites", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text_source: state.lastText, extraction: state.lastResult }),
      });
      setStatus("Site enregistré !", false);
      $("#btn-save").disabled = true;
    } catch (e) {
      setStatus(e.message, true);
    }
  });
}
