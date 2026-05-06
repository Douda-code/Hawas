import { $, debounce } from "./ui.js";
import { state } from "./state.js";
import { initNerEvents, loadNerModelProfile } from "./ner.js";
import { initFullMap, ensureMiniMap, loadMapData } from "./map.js";
import { loadCatalog, initDiscoverActions } from "./catalog.js";
import { initSiteDetailModal } from "./detail-modal.js";
import { loadKnowledgeBase, loadStats } from "./knowledge.js";
import { initTabNavigation, activateTab } from "./tabs.js";
import { initSidebar } from "./sidebar.js";

async function populateFilters() {
  const [wilayas, lexicon] = await Promise.all([
    fetch("/api/wilayas").then((r) => r.json()),
    fetch("/api/lexicon").then((r) => r.json()),
  ]);

  const wilayaSelects = [$("#filter-wilaya"), $("#map-filter-wilaya")];
  for (const sel of wilayaSelects) {
    if (!sel) continue;
    for (const w of wilayas) {
      const opt = document.createElement("option");
      opt.value = w.name_fr;
      opt.textContent = `${w.code} — ${w.name_fr}`;
      sel.appendChild(opt);
    }
  }

  const typeSelects = [$("#filter-type"), $("#map-filter-type"), $("#kb-type")];
  for (const sel of typeSelects) {
    if (!sel) continue;
    for (const t of lexicon.site_types || []) {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = t.fr;
      sel.appendChild(opt);
    }
  }

  const periodSelects = [$("#filter-period"), $("#map-filter-period")];
  for (const sel of periodSelects) {
    if (!sel) continue;
    for (const p of lexicon.periods || []) {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = p.fr;
      sel.appendChild(opt);
    }
  }
}

function initExploreFilterListeners() {
  const exploreFilters = ["#filter-wilaya", "#filter-type", "#filter-period", "#filter-unesco", "#filter-q"];
  for (const sel of exploreFilters) {
    const el = document.querySelector(sel);
    if (!el) continue;
    el.addEventListener("change", () => loadCatalog());
    if (el.type === "search") el.addEventListener("input", debounce(() => loadCatalog(), 300));
  }
}

function initKnowledgeListeners() {
  $("#btn-kb-search").addEventListener("click", () => {
    loadKnowledgeBase({
      q: $("#kb-q").value || undefined,
      wilaya: $("#kb-wilaya").value || undefined,
      type_site: $("#kb-type").value || undefined,
    });
  });
  $("#btn-kb-refresh").addEventListener("click", () => {
    $("#kb-q").value = "";
    $("#kb-wilaya").value = "";
    $("#kb-type").value = "";
    loadKnowledgeBase();
  });
}

const hooks = {
  loadCatalog,
  initFullMap,
  loadKnowledgeBase: () => loadKnowledgeBase(),
  loadStats,
  ensureMiniMap,
  loadNerModelInfo: () => loadNerModelProfile(),
};

document.addEventListener("DOMContentLoaded", async () => {
  const sidebar = initSidebar();
  initTabNavigation(hooks, sidebar);
  initNerEvents();
  initExploreFilterListeners();
  initKnowledgeListeners();
  initDiscoverActions();
  initSiteDetailModal();
  await populateFilters();
  activateTab("analyze", hooks);

  document.addEventListener("hawas:show-on-map", async (e) => {
    const { siteId, lat, lon } = e.detail || {};
    if (!siteId || lat == null || lon == null) return;
    state.pendingMapFocus = { siteId, lat, lon };
    const wasMapReady = state.fullMapInitialized;
    activateTab("map", hooks, { closeMobileDrawer: sidebar?.closeMobileDrawer });
    requestAnimationFrame(() => {
      state.fullMap?.invalidateSize();
    });
    if (wasMapReady) {
      await loadMapData();
    }
  });

  window.addEventListener(
    "resize",
    debounce(() => {
      requestAnimationFrame(() => {
        state.miniMap?.invalidateSize();
        state.fullMap?.invalidateSize();
      });
    }, 120)
  );
});
