import { $, escapeHtml } from "./ui.js";

export async function loadKnowledgeBase(params) {
  const url = params
    ? "/api/search?" + new URLSearchParams(params)
    : "/api/sites";
  const sites = await fetch(url).then((r) => r.json());
  renderSiteList(sites);
}

function renderSiteList(sites) {
  const ul = $("#site-list");
  if (!sites.length) {
    ul.innerHTML = '<li class="muted">Aucun site enregistré.</li>';
    return;
  }
  ul.innerHTML = sites
    .map((s) => {
      const name = s.name || s.id.slice(0, 8);
      const wilaya = s.wilaya ? ` — ${s.wilaya}` : "";
      const type = s.site_type ? ` (${s.site_type})` : "";
      const preview = (s.text_source || "").slice(0, 100);
      return `<li>
      <strong>${escapeHtml(name)}${wilaya}</strong>${type}
      <p class="site-preview">${escapeHtml(preview)}${preview.length >= 100 ? "…" : ""}</p>
    </li>`;
    })
    .join("");
}

export async function loadStats() {
  const stats = await fetch("/api/stats").then((r) => r.json());
  const container = $("#stats-cards");
  container.innerHTML = `
    <div class="stat-card"><span class="stat-num">${stats.catalog_count}</span><span>Sites catalogue</span></div>
    <div class="stat-card"><span class="stat-num">${stats.user_sites_count}</span><span>Sites utilisateur</span></div>
    <div class="stat-card"><span class="stat-num">${stats.wilayas_covered}</span><span>Wilayas couvertes</span></div>
    <div class="stat-card"><span class="stat-num">${stats.unesco_count}</span><span>Sites UNESCO</span></div>
    <div class="stat-card"><span class="stat-num">${stats.types_count}</span><span>Types de sites</span></div>
    <div class="stat-card"><span class="stat-num">${stats.periods_count}</span><span>Périodes</span></div>
  `;
}
