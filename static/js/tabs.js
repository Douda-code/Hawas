import { $$ } from "./ui.js";

/**
 * @param {string} target - data-tab value
 * @param {object} hooks
 * @param {{ closeMobileDrawer?: () => void }} [opts]
 */
export function activateTab(target, hooks, opts = {}) {
  $$(".tab").forEach((b) => {
    const on = b.dataset.tab === target;
    b.classList.toggle("active", on);
    b.setAttribute("aria-current", on ? "page" : "false");
  });
  $$(".tab-content").forEach((c) => c.classList.toggle("active", c.id === `tab-${target}`));

  if (target === "explore") hooks.loadCatalog();
  if (target === "map") hooks.initFullMap();
  if (target === "knowledge") {
    hooks.loadKnowledgeBase();
    hooks.loadStats();
  }
  if (target === "analyze") hooks.ensureMiniMap();
  if (target === "ner-model") hooks.loadNerModelInfo?.();

  opts.closeMobileDrawer?.();
}

export function initTabNavigation(hooks, sidebar) {
  const closeMobileDrawer = () => sidebar?.closeMobileDrawer?.();

  $$(".tab").forEach((btn) => {
    btn.addEventListener("click", () =>
      activateTab(btn.dataset.tab, hooks, { closeMobileDrawer })
    );
  });
  document.querySelectorAll(".hero-cta").forEach((btn) => {
    btn.addEventListener("click", () =>
      activateTab(btn.dataset.tab, hooks, { closeMobileDrawer })
    );
  });
}
