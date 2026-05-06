import { $, escapeHtml } from "./ui.js";
import { TYPE_ICONS } from "./constants.js";
import { articleLinksHtml } from "./catalog-links.js";
import { openSiteDetail } from "./detail-modal.js";

const SKELETON_COUNT = 6;

export { articleLinksHtml } from "./catalog-links.js";

function showCatalogSkeleton() {
  const grid = $("#catalog-grid");
  const countEl = $("#catalog-count");
  const cells = Array.from({ length: SKELETON_COUNT }, () => '<div class="skeleton-card" aria-hidden="true"></div>').join("");
  grid.innerHTML = `<div class="skeleton-grid">${cells}</div>`;
  if (countEl) countEl.textContent = "Chargement…";
}

export function renderCatalogGrid(sites, countLabel) {
  const grid = $("#catalog-grid");
  const countEl = $("#catalog-count");
  if (countEl) {
    if (countLabel) {
      countEl.textContent = countLabel;
    } else {
      countEl.textContent = sites.length ? `${sites.length} site${sites.length > 1 ? "s" : ""}` : "Aucun résultat";
    }
  }
  if (!sites.length) {
    grid.innerHTML = '<p class="muted" style="padding:2rem">Aucun site trouvé.</p>';
    return;
  }
  grid.innerHTML = sites
    .map((s) => {
      const icon = TYPE_ICONS[s.type] || "\u{1F4CD}";
      const safeId = String(s.id).replace(/"/g, "&quot;");
      return `<div class="catalog-card catalog-card-actionable" data-site-id="${safeId}" role="button" tabindex="0" aria-label="Fiche : ${escapeHtml(s.name_fr)}">
      <div class="card-header">
        <span class="card-icon">${icon}</span>
        <div>
          <h3>${s.name_fr}</h3>
          <p class="card-ar">${s.name_ar}</p>
        </div>
        ${s.unesco ? '<span class="unesco-badge-sm">UNESCO</span>' : ""}
      </div>
      <div class="card-meta">
        <span>\u{1F4CD} ${s.wilaya_name || ""}</span>
        <span>\u{1F3F7} ${s.type.replace(/_/g, " ")}</span>
        <span>\u{23F3} ${s.period}</span>
      </div>
      <p class="card-desc">${s.description_fr}</p>
      ${articleLinksHtml(s)}
      <p class="card-open-hint muted">Cliquer pour la fiche détaillée</p>
    </div>`;
    })
    .join("");

  grid.querySelectorAll(".catalog-card-actionable").forEach((el) => {
    const id = el.getAttribute("data-site-id");
    if (!id) return;
    const open = () => openSiteDetail(id);
    el.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      open();
    });
    el.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        open();
      }
    });
  });
}

function exploreFilterParams() {
  const params = new URLSearchParams();
  const wilaya = $("#filter-wilaya").value;
  const type = $("#filter-type").value;
  const period = $("#filter-period").value;
  const unesco = $("#filter-unesco").checked;
  const q = $("#filter-q").value;
  if (wilaya) params.set("wilaya", wilaya);
  if (type) params.set("type_site", type);
  if (period) params.set("period", period);
  if (unesco) params.set("unesco", "true");
  if (q) params.set("q", q);
  return params;
}

export async function loadCatalog() {
  showCatalogSkeleton();
  const params = exploreFilterParams();
  const url = "/api/catalog" + (params.toString() ? "?" + params : "");
  try {
    const sites = await fetch(url).then((r) => r.json());
    renderCatalogGrid(sites);
  } catch {
    const countEl = $("#catalog-count");
    if (countEl) countEl.textContent = "Erreur de chargement";
    $("#catalog-grid").innerHTML = '<p class="muted" style="padding:2rem">Impossible de charger le catalogue.</p>';
  }
}

/**
 * @param {"random" | "recommend"} mode
 */
export async function loadCatalogRandom(mode) {
  showCatalogSkeleton();
  const params = exploreFilterParams();
  params.set("n", "12");
  params.set("mode", mode);
  const url = "/api/catalog/random?" + params.toString();
  try {
    const sites = await fetch(url).then((r) => r.json());
    const label =
      mode === "recommend"
        ? `${sites.length} site${sites.length > 1 ? "s" : ""} recommandé${sites.length > 1 ? "s" : ""} (filtres appliqués)`
        : `${sites.length} site${sites.length > 1 ? "s" : ""} au hasard (filtres appliqués)`;
    renderCatalogGrid(sites, label);
  } catch {
    const countEl = $("#catalog-count");
    if (countEl) countEl.textContent = "Erreur de chargement";
    $("#catalog-grid").innerHTML = '<p class="muted" style="padding:2rem">Impossible de charger le catalogue.</p>';
  }
}

export function initDiscoverActions() {
  $("#btn-catalog-random")?.addEventListener("click", () => loadCatalogRandom("random"));
  $("#btn-catalog-recommend")?.addEventListener("click", () => loadCatalogRandom("recommend"));
  $("#btn-catalog-reset")?.addEventListener("click", () => loadCatalog());
}
