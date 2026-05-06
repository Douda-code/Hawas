const STORAGE_COLLAPSED = "hawas-sidebar-collapsed";

function isMobileLayout() {
  return window.matchMedia("(max-width: 768px)").matches;
}

export function initSidebar() {
  const shell = document.getElementById("app-shell");
  const sidebar = document.getElementById("app-sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const collapseBtn = document.getElementById("sidebar-collapse-toggle");
  const mobileOpenBtn = document.getElementById("sidebar-mobile-open");

  const noop = () => {};
  if (!shell || !sidebar) return { closeMobileDrawer: noop };

  function closeMobileDrawer() {
    shell.classList.remove("sidebar-drawer-open");
    backdrop?.setAttribute("hidden", "");
    document.body.classList.remove("sidebar-drawer-active");
    mobileOpenBtn?.setAttribute("aria-expanded", "false");
  }

  function openMobileDrawer() {
    shell.classList.add("sidebar-drawer-open");
    backdrop?.removeAttribute("hidden");
    document.body.classList.add("sidebar-drawer-active");
    mobileOpenBtn?.setAttribute("aria-expanded", "true");
  }

  function applyDesktopCollapsed(collapsed) {
    shell.classList.toggle("sidebar-collapsed", collapsed);
    collapseBtn?.setAttribute("aria-expanded", collapsed ? "false" : "true");
    collapseBtn?.setAttribute(
      "aria-label",
      collapsed ? "Développer le menu" : "Réduire le menu"
    );
    if (!isMobileLayout()) {
      try {
        localStorage.setItem(STORAGE_COLLAPSED, collapsed ? "1" : "0");
      } catch {
        /* ignore */
      }
    }
  }

  if (!isMobileLayout()) {
    try {
      applyDesktopCollapsed(localStorage.getItem(STORAGE_COLLAPSED) === "1");
    } catch {
      applyDesktopCollapsed(false);
    }
  }

  collapseBtn?.addEventListener("click", () => {
    if (isMobileLayout()) {
      closeMobileDrawer();
      return;
    }
    applyDesktopCollapsed(!shell.classList.contains("sidebar-collapsed"));
  });

  mobileOpenBtn?.addEventListener("click", () => {
    if (shell.classList.contains("sidebar-drawer-open")) closeMobileDrawer();
    else openMobileDrawer();
  });

  backdrop?.addEventListener("click", () => closeMobileDrawer());

  window.addEventListener("resize", () => {
    if (!isMobileLayout()) {
      closeMobileDrawer();
      try {
        applyDesktopCollapsed(localStorage.getItem(STORAGE_COLLAPSED) === "1");
      } catch {
        /* ignore */
      }
    } else {
      shell.classList.remove("sidebar-collapsed");
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && shell.classList.contains("sidebar-drawer-open")) {
      closeMobileDrawer();
    }
  });

  return { closeMobileDrawer: closeMobileDrawer };
}
