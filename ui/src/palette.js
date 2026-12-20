// Linear/Vercel-style Ctrl+K Command Palette
import { ICONS } from "./icons.js";

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function createCommandPalette({ getItems }) {
  let backdrop = null;
  let input = null;
  let listEl = null;
  let items = [];
  let filtered = [];
  let activeIdx = 0;

  function ensureDom() {
    if (backdrop) return;
    backdrop = document.createElement("div");
    backdrop.className = "palette-backdrop";
    backdrop.hidden = true;
    backdrop.innerHTML = `
      <div class="palette-card" role="dialog" aria-modal="true" aria-label="Command palette">
        <div class="palette-input-row">
          <span class="palette-search-icon">${ICONS.search}</span>
          <input id="palette-input" type="text" placeholder="Jump to customer, bill, or run an action..." autocomplete="off" />
          <kbd class="search-kbd">Esc</kbd>
        </div>
        <div class="palette-list" id="palette-list"></div>
        <div class="palette-foot">
          <span><kbd class="search-kbd">↑↓</kbd> navigate</span>
          <span><kbd class="search-kbd">Enter</kbd> open</span>
          <span><kbd class="search-kbd">Ctrl+K</kbd> toggle</span>
        </div>
      </div>`;
    document.body.appendChild(backdrop);

    input = backdrop.querySelector("#palette-input");
    listEl = backdrop.querySelector("#palette-list");

    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) close();
    });
    input.addEventListener("input", () => {
      activeIdx = 0;
      renderList();
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (filtered.length) activeIdx = (activeIdx + 1) % filtered.length;
        renderList();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (filtered.length) activeIdx = (activeIdx - 1 + filtered.length) % filtered.length;
        renderList();
      } else if (e.key === "Enter") {
        e.preventDefault();
        runItem(filtered[activeIdx]);
      } else if (e.key === "Escape") {
        e.preventDefault();
        close();
      }
    });
  }

  function renderList() {
    const q = (input.value || "").trim().toLowerCase();
    filtered = !q
      ? items
      : items.filter((it) => `${it.title} ${it.subtitle || ""} ${it.group} ${it.keywords || ""}`.toLowerCase().includes(q));

    if (!filtered.length) {
      listEl.innerHTML = `<div class="palette-empty">No matching commands, customers, or bills.</div>`;
      return;
    }

    let lastGroup = "";
    listEl.innerHTML = filtered
      .slice(0, 40)
      .map((it, idx) => {
        const hdr = it.group !== lastGroup ? `<div class="palette-group">${esc(it.group)}</div>` : "";
        lastGroup = it.group;
        return `${hdr}
          <button type="button" class="palette-item ${idx === activeIdx ? "active" : ""}" data-pidx="${idx}">
            <span class="palette-item-icon">${it.icon || ICONS.doc}</span>
            <span class="palette-item-main">
              <span class="palette-item-title">${esc(it.title)}</span>
              ${it.subtitle ? `<span class="palette-item-sub">${esc(it.subtitle)}</span>` : ""}
            </span>
            ${it.hint ? `<kbd class="search-kbd">${esc(it.hint)}</kbd>` : ""}
          </button>`;
      })
      .join("");

    listEl.querySelectorAll("[data-pidx]").forEach((btn) => {
      btn.addEventListener("mouseenter", () => {
        activeIdx = Number(btn.dataset.pidx);
        listEl.querySelectorAll(".palette-item").forEach((b, i) => b.classList.toggle("active", i === activeIdx));
      });
      btn.addEventListener("click", () => runItem(filtered[Number(btn.dataset.pidx)]));
    });

    const activeEl = listEl.querySelector(".palette-item.active");
    if (activeEl) activeEl.scrollIntoView({ block: "nearest" });
  }

  function runItem(item) {
    if (!item) return;
    close();
    item.run?.();
  }

  function open() {
    ensureDom();
    items = getItems() || [];
    input.value = "";
    activeIdx = 0;
    backdrop.hidden = false;
    renderList();
    requestAnimationFrame(() => input.focus());
  }

  function close() {
    if (!backdrop || backdrop.hidden) return;
    backdrop.hidden = true;
  }

  function toggle() {
    if (backdrop && !backdrop.hidden) close();
    else open();
  }

  return { open, close, toggle, isOpen: () => Boolean(backdrop && !backdrop.hidden) };
}
