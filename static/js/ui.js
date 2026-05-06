export const $ = (sel) => document.querySelector(sel);
export const $$ = (sel) => document.querySelectorAll(sel);

export function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

export function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

export function setStatus(msg, isError, statusSelector = "#status-msg") {
  const el = document.querySelector(statusSelector);
  if (!el) return;
  el.textContent = msg;
  el.className = "status-msg" + (isError ? " error" : " success");
  if (msg) setTimeout(() => (el.textContent = ""), 5000);
}
