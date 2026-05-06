import { $, escapeHtml } from "./ui.js";
import { articleLinksHtml } from "./catalog-links.js";

function closeSiteDetailModal() {
  const modal = $("#site-detail-modal");
  if (!modal) return;
  modal.hidden = true;
  modal.setAttribute("aria-hidden", "true");
  document.body.classList.remove("modal-open");
}

export function initSiteDetailModal() {
  const modal = $("#site-detail-modal");
  if (!modal) return;
  $("#site-detail-close")?.addEventListener("click", closeSiteDetailModal);
  modal.querySelector(".site-detail-backdrop")?.addEventListener("click", closeSiteDetailModal);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !modal.hidden) closeSiteDetailModal();
  });
  modal.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-show-on-map]");
    if (!btn) return;
    e.preventDefault();
    const siteId = btn.getAttribute("data-catalog-id");
    const lat = parseFloat(btn.getAttribute("data-lat") || "", 10);
    const lon = parseFloat(btn.getAttribute("data-lon") || "", 10);
    if (!siteId || Number.isNaN(lat) || Number.isNaN(lon)) return;
    document.dispatchEvent(
      new CustomEvent("hawas:show-on-map", { detail: { siteId, lat, lon } })
    );
    closeSiteDetailModal();
  });
}

/**
 * @param {string} siteId - catalog id
 */
export async function openSiteDetail(siteId) {
  const modal = $("#site-detail-modal");
  const body = $("#site-detail-body");
  if (!modal || !body) return;

  modal.hidden = false;
  modal.setAttribute("aria-hidden", "false");
  document.body.classList.add("modal-open");
  body.innerHTML = '<p class="muted">Chargement…</p>';

  try {
    const [site, reviews] = await Promise.all([
      fetch(`/api/catalog/${encodeURIComponent(siteId)}`).then((r) => {
        if (!r.ok) throw new Error("Site introuvable");
        return r.json();
      }),
      fetch(`/api/catalog/${encodeURIComponent(siteId)}/reviews`).then((r) => r.json()),
    ]);

    const icon = site.type ? site.type.replace(/_/g, " ") : "";
    const reviewsHtml =
      reviews && reviews.length
        ? `<section class="site-detail-reviews"><h3>Avis enregistrés (${reviews.length})</h3><ul class="review-list">${reviews
            .map(
              (r) =>
                `<li><span class="review-sentiment">${escapeHtml(r.sentiment)}</span> <span class="muted">${escapeHtml(r.created_at || "")}</span><p>${escapeHtml(r.snippet || "")}</p></li>`
            )
            .join("")}</ul></section>`
        : '<p class="muted site-detail-no-reviews">Aucun avis enregistré pour ce site (enregistrez une analyse depuis l’onglet Analyser).</p>';

    body.innerHTML = `
      <header class="site-detail-header">
        <span class="site-detail-icon" aria-hidden="true">${site.unesco ? "🏛" : "📍"}</span>
        <div>
          <h2 id="site-detail-title" tabindex="-1">${escapeHtml(site.name_fr)}</h2>
          <p class="site-detail-ar" dir="rtl">${escapeHtml(site.name_ar)}</p>
        </div>
        ${site.unesco ? '<span class="unesco-badge">UNESCO</span>' : ""}
      </header>
      <div class="site-detail-meta">
        <span>${escapeHtml(site.wilaya_name || "")}</span>
        <span>${escapeHtml(icon)}</span>
        <span>${escapeHtml(site.period || "")}</span>
      </div>
      <p class="site-detail-desc">${escapeHtml(site.description_fr || "")}</p>
      <p class="site-detail-desc site-detail-desc-ar" dir="rtl">${escapeHtml(site.description_ar || "")}</p>
      <p class="site-detail-coords">
        <button type="button" class="btn-primary site-detail-map-btn" data-show-on-map data-catalog-id="${escapeHtml(site.id)}" data-lat="${site.lat}" data-lon="${site.lon}">
          Voir sur la carte Hawas
        </button>
        <span class="muted"> · ${site.lat}, ${site.lon}</span>
      </p>
      ${articleLinksHtml(site)}
      ${reviewsHtml}
    `;
    modal.querySelector("#site-detail-title")?.focus();
  } catch {
    body.innerHTML = '<p class="muted">Impossible de charger la fiche.</p>';
  }
}
