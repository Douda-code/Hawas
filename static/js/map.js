import { state } from "./state.js";
import { $, escapeHtml } from "./ui.js";
import { TYPE_ICONS } from "./constants.js";
import { articleLinksHtml } from "./catalog-links.js";

export function ensureMiniMap() {
  initMiniMap();
  if (state.miniMap) {
    requestAnimationFrame(() => state.miniMap.invalidateSize());
  }
}

function initMiniMap() {
  if (state.miniMap) return;
  state.miniMap = L.map("mini-map").setView([28.5, 2.5], 5);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "&copy; OpenStreetMap",
  }).addTo(state.miniMap);
  state.miniMarkers = L.layerGroup().addTo(state.miniMap);
}

function normKey(s) {
  return String(s || "")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase();
}

export async function updateMiniMap(entities) {
  if (!state.miniMap) initMiniMap();
  state.miniMarkers.clearLayers();
  const siteEnts = entities.filter((e) => e.label === "SITE" || e.label === "WILAYA");
  if (!siteEnts.length) return;

  const [catalog, wilayas] = await Promise.all([
    fetch("/api/catalog").then((r) => r.json()),
    fetch("/api/wilayas").then((r) => r.json()),
  ]);

  for (const ent of siteEnts) {
    let lat = ent.lat;
    let lon = ent.lon;
    let title = ent.normalized || ent.word;
    let subtitle = ent.label;

    if (lat == null || lon == null) {
      const key = normKey(ent.normalized || ent.word);
      const match = catalog.find(
        (s) =>
          normKey(s.name_fr) === key ||
          normKey(s.name_ar) === normKey(ent.word) ||
          normKey(s.wilaya_name || "") === key
      );
      if (match) {
        lat = match.lat;
        lon = match.lon;
        title = match.name_fr;
        subtitle = `${match.wilaya_name || ""} · site catalogue`.trim();
      } else if (ent.label === "WILAYA") {
        const w = wilayas.find(
          (x) => normKey(x.name_fr) === key || normKey(x.name_ar || "") === normKey(ent.word)
        );
        if (w) {
          lat = w.lat;
          lon = w.lon;
          title = w.name_fr;
          subtitle = `Wilaya ${w.code || ""}`.trim();
        }
      }
    }

    if (lat != null && lon != null) {
      const marker = L.marker([lat, lon]).bindPopup(
        `<strong>${escapeHtml(title)}</strong><br><em>${escapeHtml(subtitle)}</em>`
      );
      state.miniMarkers.addLayer(marker);
    }
  }

  if (state.miniMarkers.getLayers().length) {
    const group = L.featureGroup(state.miniMarkers.getLayers());
    state.miniMap.fitBounds(group.getBounds().pad(0.3));
  }
}

export function initFullMap() {
  if (state.fullMapInitialized) return;
  state.fullMapInitialized = true;
  state.fullMap = L.map("full-map").setView([28.5, 2.5], 5);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "&copy; OpenStreetMap",
  }).addTo(state.fullMap);
  state.fullMarkers = L.markerClusterGroup();
  state.fullMap.addLayer(state.fullMarkers);
  loadMapData();

  $("#map-filter-wilaya").addEventListener("change", loadMapData);
  $("#map-filter-type").addEventListener("change", loadMapData);
  $("#map-filter-period").addEventListener("change", loadMapData);
  $("#map-filter-unesco").addEventListener("change", loadMapData);

  requestAnimationFrame(() => state.fullMap.invalidateSize());
}

export async function loadMapData() {
  const params = new URLSearchParams();
  const wilayaVal = $("#map-filter-wilaya")?.value ?? "";
  const typeVal = $("#map-filter-type")?.value ?? "";
  const periodVal = $("#map-filter-period")?.value ?? "";
  const unescoVal = $("#map-filter-unesco")?.checked ?? false;
  if (wilayaVal) params.set("wilaya", wilayaVal);
  if (typeVal) params.set("type_site", typeVal);
  if (periodVal) params.set("period", periodVal);
  if (unescoVal) params.set("unesco", "true");

  const url = "/api/catalog" + (params.toString() ? "?" + params : "");
  const [sites, reviewAgg] = await Promise.all([
    fetch(url).then((r) => r.json()),
    fetch("/api/reviews/aggregate-by-catalog").then((r) => r.json()),
  ]);
  state.fullMarkers.clearLayers();
  state.catalogMarkerById = new Map();
  for (const s of sites) {
    const icon = TYPE_ICONS[s.type] || "\u{1F4CD}";
    const divIcon = L.divIcon({
      className: "map-icon",
      html: `<span class="map-marker-icon">${icon}</span>`,
      iconSize: [30, 30],
      iconAnchor: [15, 15],
    });
    const rev = reviewAgg[s.id];
    const reviewsBlock =
      rev && rev.count
        ? `<div class="map-popup-reviews"><strong>Avis enregistrés :</strong> ${rev.count} · dernier : ${escapeHtml(rev.latest_sentiment)}<p class="map-popup-snippet">${escapeHtml(rev.latest_snippet || "")}</p></div>`
        : "";
    const marker = L.marker([s.lat, s.lon], { icon: divIcon }).bindPopup(`
      <div class="map-popup">
        <h4>${s.name_fr}</h4>
        <p class="ar-name">${s.name_ar}</p>
        <p><strong>Wilaya:</strong> ${s.wilaya_name || s.wilaya_code}</p>
        <p><strong>Type:</strong> ${s.type.replace(/_/g, " ")}</p>
        <p><strong>Période:</strong> ${s.period}</p>
        <p>${s.description_fr.slice(0, 150)}${s.description_fr.length > 150 ? "…" : ""}</p>
        ${s.unesco ? '<span class="unesco-badge">UNESCO</span>' : ""}
        ${reviewsBlock}
        ${articleLinksHtml(s)}
      </div>
    `);
    state.catalogMarkerById.set(s.id, marker);
    state.fullMarkers.addLayer(marker);
  }

  const userSites = await fetch("/api/sites").then((r) => r.json());
  for (const s of userSites) {
    if (s.lat && s.lon) {
      const marker = L.marker([s.lat, s.lon], {
        icon: L.divIcon({
          className: "map-icon user-marker",
          html: '<span class="map-marker-icon">\u{2B50}</span>',
          iconSize: [30, 30],
          iconAnchor: [15, 15],
        }),
      }).bindPopup(`
        <div class="map-popup">
          <h4>${s.name || "Site utilisateur"}</h4>
          <p><strong>Sentiment :</strong> ${s.extraction?.sentiment ?? "—"}</p>
          <p>${(s.text_source || "").slice(0, 120)}</p>
        </div>
      `);
      state.fullMarkers.addLayer(marker);
    }
  }

  const pending = state.pendingMapFocus;
  if (pending && state.fullMap) {
    state.pendingMapFocus = null;
    requestAnimationFrame(() => {
      applyPendingMapFocus(pending.siteId, pending.lat, pending.lon);
    });
  }
}

/**
 * Center full map on a catalog site and open its popup (in-app).
 */
function applyPendingMapFocus(siteId, lat, lon) {
  if (!state.fullMap || !state.fullMarkers) return;
  state.fullMap.invalidateSize();
  const marker = state.catalogMarkerById?.get(siteId);
  if (marker && typeof state.fullMarkers.zoomToShowLayer === "function") {
    state.fullMarkers.zoomToShowLayer(marker, () => {
      marker.openPopup();
    });
    return;
  }
  if (marker) {
    state.fullMap.setView([lat, lon], 13, { animate: true });
    marker.openPopup();
    return;
  }
  state.fullMap.setView([lat, lon], 13, { animate: true });
  L.popup()
    .setLatLng([lat, lon])
    .setContent(
      "<p>Ce site n’apparaît pas sous les filtres actuels de la carte. Réinitialisez les filtres pour voir le marqueur.</p>"
    )
    .openOn(state.fullMap);
}
