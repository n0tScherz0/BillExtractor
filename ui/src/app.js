
import { ICONS } from "./icons.js";
import {
  mountEChart,
  disposeChartsIn,
  exportChartAsPng,
  renderSparkline,
  renderSolarFlowDiagram,
} from "./charts.js";
import { createCommandPalette } from "./palette.js";

/* ═══════════════════════════════════════════════════════════════════════════
   SolarGrid Bill Ops — Frontend Controller (Vite ES Module)
   Designed for solar businesses managing multi-customer MSEDCL bill portfolios.
   Connects to app.py (msedcl/ stays untouched).
   ═══════════════════════════════════════════════════════════════════════════ */

(() => {
  "use strict";

  const state = {
    data: null,
    view: "dashboard",
    chartTab: "energy",       // "energy" | "charges"
    customerView: "table",    // "table" | "grid"
    customerFilter: "all",    // "all" | "attention" | "solar" | "credit"
    customerSort: { col: "name", dir: "asc" },
    billKey: null,
    billDetail: null,
    billTab: "overview",
    consumerNo: null,
    search: "",
    billFilter: "all",
    billMonthFilter: "all",
    billConsumerFilter: "all",
    billSort: { col: "bill_date", dir: "desc" },
    activityFilter: "all",
    settingsTab: "preferences",
    diagResult: null,
    diagWords: null,
    diagWordSearch: "",
    lastImportResult: null,
    confirmCallback: null,
    initialized: false,
  };

  const isDarkTheme = () => document.documentElement.dataset.theme === "dark";

  function copyChipHtml(val, label = "") {
    if (val === null || val === undefined || val === "") return "—";
    const s = String(val);
    return `<button type="button" class="copy-chip num" data-copy-val="${esc(s)}" title="Click to copy ${esc(label || s)}"><span>${esc(s)}</span>${ICONS.copyTiny}</button>`;
  }

  function bindCopyChips(root) {
    root.querySelectorAll("[data-copy-val]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const val = btn.dataset.copyVal;
        navigator.clipboard?.writeText(val).then(() => {
          btn.classList.add("copied");
          const oldSvg = btn.querySelector("svg");
          if (oldSvg) {
            const tmp = document.createElement("span");
            tmp.innerHTML = ICONS.checkTiny;
            oldSvg.replaceWith(tmp.firstElementChild);
          }
          toast(`Copied ${val}`, "success");
          setTimeout(() => {
            btn.classList.remove("copied");
            const chk = btn.querySelector("svg");
            if (chk) {
              const tmp = document.createElement("span");
              tmp.innerHTML = ICONS.copyTiny;
              chk.replaceWith(tmp.firstElementChild);
            }
          }, 1300);
        });
      });
    });
  }

  function bindPngExportBtn(btn, chartEl, baseName) {
    if (!btn || !chartEl) return;
    btn.addEventListener("click", async () => {
      const dataUrl = exportChartAsPng(chartEl, isDarkTheme());
      if (!dataUrl) { toast("Chart not ready yet.", "error"); return; }
      const resp = await fetch(dataUrl);
      const blob = await resp.blob();
      const suggested = `${baseName}.png`;
      const target = await pickSaveHandle(suggested, {
        description: "PNG Image",
        mime: "image/png",
        extensions: [".png"],
      });
      if (target.mode === "cancelled") return;
      const out = await writeWithTarget(target, blob, target.filename || suggested, ["PNG Images (*.png)"]);
      if (out?.saved) toast(`Saved ${out.filename}`, "success");
    });
  }

  function renderDelta(curr, prev, unit = "") {
    if (curr == null || prev == null || prev === 0) return "";
    const diff = curr - prev;
    if (Math.abs(diff) < 0.01) return `<span class="compare-delta neutral">0%</span>`;
    const pct = (diff / Math.abs(prev)) * 100;
    const sign = diff > 0 ? "+" : "";
    const cls = diff > 0 ? "up" : "down";
    return `<span class="compare-delta ${cls}">${sign}${pct.toFixed(0)}%${unit ? " " + esc(unit) : ""}</span>`;
  }

  // ── Formatters ──────────────────────────────────────────────────────────────
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function fmtINR(v, decimals = 2) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const abs = Math.abs(n).toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    return (n < 0 ? "−" : "") + "₹" + abs;
  }

  function fmtNum(v, decimals = 0) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  }

  function fmtBytes(b) {
    if (!b) return "0 B";
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(2)} MB`;
  }

  function fmtDate(iso) {
    if (!iso) return "—";
    const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
    return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  }

  function fmtDateTime(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  }

  function fmtMonth(ym) {
    if (!ym || ym === "unknown") return "Unknown";
    const parts = ym.split("-");
    if (parts.length !== 2) return ym;
    const d = new Date(Number(parts[0]), Number(parts[1]) - 1, 1);
    return Number.isNaN(d.getTime()) ? ym : d.toLocaleDateString("en-IN", { month: "short", year: "numeric" });
  }

  function initials(name) {
    const words = String(name || "?").replace(/^(SHRI|SMT|MRS|MR|MS|M\/S)\.?\s+/i, "").trim().split(/\s+/);
    if (!words.length) return "?";
    return words.length === 1 ? words[0].slice(0, 2).toUpperCase() : (words[0][0] + words[words.length - 1][0]).toUpperCase();
  }

  function amountCell(amt) {
    if (!amt) return "—";
    if (amt.is_credit) {
      return `<div class="num" style="font-weight:600;color:var(--export)">₹0.00</div><div class="row-secondary num" style="color:var(--export)">Cr ${esc(fmtINR(amt.credit_balance, 0))}</div>`;
    }
    return `<div class="num" style="font-weight:600">${esc(fmtINR(amt.payable))}</div>`;
  }

  function offsetCell(pct) {
    if (pct === null || pct === undefined) return `<span class="muted">—</span>`;
    const clamped = Math.min(100, Math.max(0, pct));
    const cls = pct === 0 ? "zero" : pct < 60 ? "low" : "";
    return `<div class="offset-cell"><span class="num small" style="font-weight:600">${pct.toFixed(0)}%</span><div class="offset-track"><div class="offset-fill ${cls}" style="width:${clamped}%"></div></div></div>`;
  }

  function billStatusBadges(b) {
    const out = [];
    if (b.hard_warning_count > 0) out.push(`<span class="badge badge-danger">${b.hard_warning_count} issue${b.hard_warning_count > 1 ? "s" : ""}</span>`);
    else if (b.amount?.is_credit) out.push(`<span class="badge badge-export">Credit</span>`);
    else out.push(`<span class="badge badge-neutral">OK</span>`);
    if (b.revision_count > 0) out.push(`<span class="badge badge-import">Rev ×${b.revision_count}</span>`);
    if (b.bill_type === "type2") out.push(`<span class="badge badge-purple">T2</span>`);
    return out.join(" ");
  }

  // ── API ─────────────────────────────────────────────────────────────────────
  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const text = await res.text();
    let json = {};
    try { json = text ? JSON.parse(text) : {}; } catch { json = { error: text }; }
    if (!res.ok) throw new Error(json.error || `Request failed (${res.status})`);
    return json;
  }

  // ── Motion Helpers (GPU-accelerated, zero deps) ─────────────────────────────
  const REDUCED_MOTION = () => Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  let _busyCount = 0;
  function setBusy(on) {
    _busyCount = Math.max(0, _busyCount + (on ? 1 : -1));
    document.body.classList.toggle("is-busy", _busyCount > 0);
  }

  let _navIndicator = null;
  function syncNavIndicator() {
    if (!_navIndicator) {
      _navIndicator = document.createElement("div");
      _navIndicator.className = "nav-indicator";
      document.body.appendChild(_navIndicator);
    }
    const active = document.querySelector(".sidebar .nav-item.active");
    if (!active) { _navIndicator.style.opacity = "0"; return; }
    const rect = active.getBoundingClientRect();
    _navIndicator.style.top = `${rect.top + 7}px`;
    _navIndicator.style.height = `${Math.max(16, rect.height - 14)}px`;
    _navIndicator.style.opacity = "1";
  }

  function syncTabIndicator(root) {
    root.querySelectorAll(".tabs").forEach((bar) => {
      const active = bar.querySelector(".tab-btn.active");
      if (!active) return;
      let ind = bar.querySelector(".tab-indicator");
      if (!ind) {
        ind = document.createElement("div");
        ind.className = "tab-indicator";
        bar.appendChild(ind);
      }
      ind.style.left = `${active.offsetLeft}px`;
      ind.style.width = `${active.offsetWidth}px`;
    });
  }

  function animateView(host) {
    if (REDUCED_MOTION()) return;
    host.classList.remove("view-enter");
    void host.offsetWidth;
    host.classList.add("view-enter");
  }

  function animateCountUps(root) {
    if (REDUCED_MOTION()) return;
    root.querySelectorAll(".metric-value").forEach((el) => {
      const firstTextNode = Array.from(el.childNodes).find((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim());
      if (!firstTextNode) return;
      const raw = firstTextNode.textContent;
      const m = raw.match(/^([^0-9]*)([0-9][0-9,]*(?:\.[0-9]+)?)(.*)$/);
      if (!m) return;
      const prefix = m[1], numStr = m[2], suffix = m[3];
      const target = Number(numStr.replace(/,/g, ""));
      if (!Number.isFinite(target) || target === 0) return;
      const decimals = (numStr.split(".")[1] || "").length;
      const start = performance.now();
      const duration = 280;
      const step = (now) => {
        const t = Math.min(1, (now - start) / duration);
        const eased = 0.6 + 0.4 * (1 - Math.pow(1 - t, 3));
        const val = target * eased;
        const formatted = val.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
        firstTextNode.textContent = `${prefix}${formatted}${suffix}`;
        if (t < 1) requestAnimationFrame(step);
        else firstTextNode.textContent = raw;
      };
      requestAnimationFrame(step);
    });
  }

  function closeModalAnimated(id, onAfter) {
    const el = document.getElementById(id);
    if (!el || el.hidden) { if (onAfter) onAfter(); return; }
    if (REDUCED_MOTION()) { el.hidden = true; if (onAfter) onAfter(); return; }
    el.classList.add("closing");
    setTimeout(() => {
      el.classList.remove("closing");
      el.hidden = true;
      if (onAfter) onAfter();
    }, 145);
  }

  // ── Toasts & Confirm ────────────────────────────────────────────────────────
  function toast(message, kind = "info") {
    const stack = document.getElementById("toast-stack");
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.classList.add("leaving");
      setTimeout(() => el.remove(), 220);
    }, 3200);
  }

  function showConfirm({ title, message, okLabel = "Confirm", danger = true, showBackupOption = false, onConfirm }) {
    document.getElementById("confirm-title").textContent = title;
    document.getElementById("confirm-message").textContent = message;
    const okBtn = document.getElementById("btn-confirm-ok");
    okBtn.textContent = okLabel;
    okBtn.className = danger ? "btn btn-danger" : "btn btn-primary";
    document.getElementById("confirm-backup-row").style.display = showBackupOption ? "flex" : "none";
    document.getElementById("confirm-backup-check").checked = true;
    document.getElementById("confirm-modal").hidden = false;
    state.confirmCallback = onConfirm;
  }

  function closeConfirm() {
    closeModalAnimated("confirm-modal");
    state.confirmCallback = null;
  }

  // ── Theme ───────────────────────────────────────────────────────────────────
  function applyTheme(pref, animate = false) {
    if (animate && !REDUCED_MOTION()) {
      document.documentElement.classList.add("theme-anim");
      setTimeout(() => document.documentElement.classList.remove("theme-anim"), 280);
    }
    let resolved = pref;
    if (pref === "system") {
      resolved = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    document.documentElement.dataset.theme = resolved;
    const isDark = resolved === "dark";
    document.getElementById("theme-icon-sun").style.display = isDark ? "none" : "block";
    document.getElementById("theme-icon-moon").style.display = isDark ? "block" : "none";
  }

  // ── Save-As File Picker (Browser FSA + Native pywebview) ────────────────────
  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.onerror = () => reject(new Error(`Could not read ${file.name}`));
      r.readAsDataURL(file);
    });
  }

  async function blobToRawBase64(blob) {
    const dataUrl = await fileToBase64(blob);
    const s = String(dataUrl || "");
    return s.includes(",") ? s.split(",", 2)[1] : s;
  }

  function triggerBrowserDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  async function pickSaveHandle(suggestedName, { description, mime, extensions }) {
    if (window.pywebview?.api?.save_file_as) return { mode: "pywebview" };
    if (typeof window.showSaveFilePicker === "function") {
      try {
        const handle = await window.showSaveFilePicker({
          suggestedName,
          types: [{ description, accept: { [mime]: extensions } }],
        });
        return { mode: "fsa", handle, filename: handle.name || suggestedName };
      } catch (err) {
        if (err && err.name === "AbortError") return { mode: "cancelled" };
      }
    }
    return { mode: "download", filename: suggestedName };
  }

  async function writeWithTarget(target, blob, fallbackName, pywebviewTypes = []) {
    if (target.mode === "cancelled") return { cancelled: true };
    if (target.mode === "pywebview") {
      const b64 = await blobToRawBase64(blob);
      const res = await window.pywebview.api.save_file_as(fallbackName, b64, pywebviewTypes);
      if (res?.cancelled) return { cancelled: true };
      return { saved: true, filename: res.filename || fallbackName, location: res.path || res.filename || fallbackName };
    }
    if (target.mode === "fsa") {
      const w = await target.handle.createWritable();
      await w.write(blob);
      await w.close();
      return { saved: true, filename: target.filename || fallbackName, location: target.filename || fallbackName };
    }
    triggerBrowserDownload(blob, fallbackName);
    return { saved: true, filename: fallbackName, location: "browser downloads" };
  }

  async function saveUrlAs(url, suggestedName, opts) {
    const target = await pickSaveHandle(suggestedName, opts);
    if (target.mode === "cancelled") return;
    try {
      const resp = await fetch(url);
      if (!resp.ok) throw new Error(`Download failed (${resp.status})`);
      const blob = await resp.blob();
      const out = await writeWithTarget(target, blob, target.filename || suggestedName, opts.pywebviewTypes);
      if (out?.saved) toast(`Saved ${out.filename}`, "success");
    } catch (err) {
      toast(`Could not save: ${err.message}`, "error");
    }
  }

  function stampName(prefix, ext) {
    const d = new Date();
    const p = (n) => String(n).padStart(2, "0");
    return `${prefix}_${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}.${ext}`;
  }

  async function runExcelExport(opts = {}) {
    const askLocation = opts.forceFolder ? false : (state.data?.settings?.ask_save_location !== false);
    if (askLocation) {
      const suggested = stampName("bills", "xlsx");
      const target = await pickSaveHandle(suggested, {
        description: "Excel Workbook",
        mime: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        extensions: [".xlsx"],
      });
      if (target.mode === "cancelled") return;

      toast("Building Excel workbook...", "info");
      setBusy(true);
      try {
        const resp = await fetch("/api/export/excel-file", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        if (!resp.ok) {
          const e = await resp.json().catch(() => ({}));
          throw new Error(e.error || `Export failed (${resp.status})`);
        }
        const billCount = Number(resp.headers.get("X-Bill-Count") || 0);
        const serverName = resp.headers.get("X-Suggested-Filename") || suggested;
        const blob = await resp.blob();
        const out = await writeWithTarget(target, blob, target.filename || serverName, ["Excel Workbook (*.xlsx)"]);
        if (out?.saved) {
          toast(`Saved ${out.filename} (${billCount} bills)`, "success");
          await api("/api/activity/export-saved", {
            method: "POST",
            body: JSON.stringify({ filename: out.filename, bill_count: billCount, location: out.location }),
          }).catch(() => { });
          await loadBootstrap(true);
        }
      } catch (err) {
        toast(`Export failed: ${err.message}`, "error");
      } finally {
        setBusy(false);
      }
      return;
    }

    toast("Saving snapshot to default folder...", "info");
    setBusy(true);
    try {
      const res = await api("/api/export/excel", { method: "POST", body: "{}" });
      toast(`Saved ${res.xlsx_name} (${res.bill_count} bills)`, "success");
      await loadBootstrap(true);
    } catch (err) {
      toast(`Export failed: ${err.message}`, "error");
    } finally {
      setBusy(false);
    }
  }

  // ── SVG Bar Chart with Hover Tooltip ────────────────────────────────────────
  function bindChartTooltips(root) {
    const tip = document.getElementById("chart-tooltip");
    root.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("mouseenter", () => { tip.innerHTML = el.getAttribute("data-tip"); tip.hidden = false; });
      el.addEventListener("mousemove", (e) => {
        tip.style.left = `${Math.min(window.innerWidth - tip.offsetWidth - 12, e.clientX + 12)}px`;
        tip.style.top = `${Math.min(window.innerHeight - tip.offsetHeight - 12, e.clientY + 12)}px`;
      });
      el.addEventListener("mouseleave", () => { tip.hidden = true; });
    });
  }

  // ── Data Loading & Navigation ───────────────────────────────────────────────
  async function loadBootstrap(silent = false) {
    try {
      const data = await api("/api/bootstrap");
      state.data = data;
      applyTheme(data.settings?.theme || "system");
      document.getElementById("nav-bills-count").textContent = data.stats.total_bills;
      document.getElementById("nav-customers-count").textContent = data.stats.total_consumers;
      const expBtn = document.getElementById("btn-export-top");
      if (expBtn) expBtn.disabled = data.stats.total_bills === 0;
      const firstLoad = !state.initialized;
      state.initialized = true;
      render(!silent && firstLoad);
    } catch (err) {
      if (!silent) toast(`Failed to load data: ${err.message}`, "error");
      document.getElementById("main-content").innerHTML = `<div class="empty-state"><div class="empty-icon">${ICONS.alert}</div><h3>Backend unreachable</h3><p>${esc(err.message)}</p><button class="btn btn-primary" onclick="location.reload()">Retry</button></div>`;
    }
  }

  function navigate(view, opts = {}) {
    if (view === "diagnostics") { state.view = "settings"; state.settingsTab = "diagnostics"; }
    else if (view === "exports") { state.view = "settings"; state.settingsTab = "data"; }
    else state.view = view;

    if (opts.billKey !== undefined) state.billKey = opts.billKey;
    if (opts.billTab !== undefined) state.billTab = opts.billTab;
    if (opts.consumerNo !== undefined) state.consumerNo = opts.consumerNo;
    if (opts.billFilter !== undefined) state.billFilter = opts.billFilter;
    if (opts.customerFilter !== undefined) state.customerFilter = opts.customerFilter;
    if (opts.settingsTab !== undefined) state.settingsTab = opts.settingsTab;

    document.querySelectorAll(".nav-item").forEach((b) => {
      const v = b.dataset.view;
      b.classList.toggle("active", v === state.view || (state.view === "bill_detail" && v === "bills") || (state.view === "consumer_detail" && v === "consumers"));
    });
    document.getElementById("main-content").scrollTop = 0;
    syncNavIndicator();
    if (state.view === "bill_detail" && state.billKey) { openBillDetail(state.billKey, state.billTab); return; }
    render(true);
  }

  async function openBillDetail(key, tab = "overview") {
    state.view = "bill_detail";
    state.billKey = key;
    state.billTab = tab;
    document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === "bills"));
    syncNavIndicator();
    document.getElementById("main-content").innerHTML = `
      <div class="skeleton-wrap">
        <div class="skeleton" style="width:120px;height:18px"></div>
        <div class="skeleton" style="width:320px;height:30px"></div>
        <div class="metric-strip" style="margin-top:8px">
          <div class="skeleton" style="height:88px"></div>
          <div class="skeleton" style="height:88px"></div>
          <div class="skeleton" style="height:88px"></div>
          <div class="skeleton" style="height:88px"></div>
        </div>
        <div class="skeleton" style="height:260px"></div>
      </div>`;
    try {
      state.billDetail = await api(`/api/bills/${encodeURIComponent(key)}`);
      render(true);
    } catch (err) {
      toast(err.message, "error");
      navigate("bills");
    }
  }

  // ── Import Flows ────────────────────────────────────────────────────────────
  function openImportModal() { document.getElementById("import-modal").hidden = false; renderImportResults(); }
  function closeImportModal() { closeModalAnimated("import-modal"); }

  async function uploadPdfFiles(fileList) {
    const pdfs = Array.from(fileList || []).filter((f) => f.name.toLowerCase().endsWith(".pdf"));
    if (!pdfs.length) { toast("Please drop or choose PDF files.", "error"); return; }
    openImportModal();
    document.getElementById("import-results").innerHTML = `<div class="loading-state" style="padding:28px 0"><div class="spinner"></div><p>Processing ${pdfs.length} bill${pdfs.length > 1 ? "s" : ""}...</p></div>`;
    setBusy(true);
    try {
      const files = [];
      for (const f of pdfs) files.push({ name: f.name, content_base64: await fileToBase64(f) });
      const res = await api("/api/import/upload", { method: "POST", body: JSON.stringify({ files }) });
      state.lastImportResult = res;
      renderImportResults();
      const c = res.counts;
      toast(`Imported: ${c.added} added, ${c.skipped} skipped, ${c.revised} revised${c.failed ? `, ${c.failed} failed` : ""}`, c.failed ? "error" : "success");
      await loadBootstrap(true);
    } catch (err) {
      document.getElementById("import-results").innerHTML = `<div class="banner banner-danger">${ICONS.alert}<div class="banner-content"><div class="banner-title">Import failed</div><div class="banner-desc">${esc(err.message)}</div></div></div>`;
      toast(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  function renderImportResults() {
    const host = document.getElementById("import-results");
    const res = state.lastImportResult;
    if (!res) { host.innerHTML = ""; return; }
    const c = res.counts;
    const chip = {
      added: `<span class="badge badge-export">Added</span>`,
      skipped: `<span class="badge badge-neutral">Duplicate</span>`,
      revised: `<span class="badge badge-import">Revised</span>`,
      failed: `<span class="badge badge-danger">Failed</span>`,
    };
    host.innerHTML = `
      <div class="import-summary">
        <div class="banner ${c.failed ? "banner-warning" : "banner-success"}" style="margin-bottom:2px">
          ${c.failed ? ICONS.alert : ICONS.check}
          <div class="banner-content">
            <div class="banner-title">Batch complete</div>
            <div class="banner-desc">${c.added} added · ${c.skipped} skipped · ${c.revised} revised · ${c.failed} failed</div>
          </div>
          <button class="btn btn-secondary btn-xs" id="btn-import-export" type="button">Export Excel</button>
        </div>
        ${res.items.map((it, idx) => `
          <div class="import-row" style="animation-delay:${Math.min(480, idx * 55)}ms">
            <div style="min-width:0">
              <div class="row-primary">${esc(it.source_file)}</div>
              <div class="row-secondary">${it.action === "failed" ? esc(it.error) : `${esc(it.consumer_name)} (${esc(it.consumer_number)}) · ${esc(fmtMonth(it.bill_month))}`}</div>
            </div>
            <div style="display:flex;gap:6px;align-items:center;flex-shrink:0">
              ${chip[it.action] || ""}
              ${it.key ? `<button class="btn btn-ghost btn-xs" data-open-bill="${esc(it.key)}" type="button">Open</button>` : ""}
            </div>
          </div>`).join("")}
      </div>`;
    host.querySelector("#btn-import-export")?.addEventListener("click", () => runExcelExport());
    host.querySelectorAll("[data-open-bill]").forEach((b) => b.addEventListener("click", () => { closeImportModal(); openBillDetail(b.dataset.openBill); }));
  }

  // ── Render Router ───────────────────────────────────────────────────────────
  function render(withMotion = false) {
    if (!state.data) return;
    const host = document.getElementById("main-content");
    disposeChartsIn(host);
    switch (state.view) {
      case "dashboard": renderOverview(host); break;
      case "consumers": renderCustomers(host); break;
      case "consumer_detail": renderCustomerDetail(host); break;
      case "bills": renderBills(host); break;
      case "bill_detail": renderBillDetail(host); break;
      case "activity": renderActivity(host); break;
      case "settings": renderSettings(host); break;
      default: renderOverview(host);
    }
    bindChartTooltips(host);
    bindCopyChips(host);
    requestAnimationFrame(() => {
      syncNavIndicator();
      syncTabIndicator(host);
    });
    if (withMotion) {
      animateView(host);
      animateCountUps(host);
    }
  }

  // ── 1. Overview (Solar Portfolio Console) ───────────────────────────────────
  function renderOverview(host) {
    const d = state.data;
    const st = d.stats;

    if (!st.total_bills) {
      host.innerHTML = `
        <div class="page-header"><div><h1 class="page-title">Overview</h1><p class="page-subtitle">Import customer MSEDCL bills to start tracking your solar portfolio.</p></div></div>
        <div class="dropzone" id="empty-drop" style="padding:72px 24px">
          <div class="dropzone-icon">${ICONS.sun}</div>
          <div class="dropzone-title">Drop your first batch of PDF bills</div>
          <div class="dropzone-sub">Automatically detects Type 1 &amp; Type 2 bills, tracks solar output, and flags anomalies across customers.</div>
          <div class="dropzone-actions" style="flex-direction:column;align-items:center;gap:10px">
            <button class="btn btn-primary" id="btn-empty-pick" type="button">Choose PDFs</button>
            <button class="inline-link small" id="btn-empty-folder" type="button">or import an entire folder</button>
          </div>
        </div>`;
      host.querySelector("#btn-empty-pick")?.addEventListener("click", () => document.getElementById("file-picker-pdfs").click());
      host.querySelector("#btn-empty-folder")?.addEventListener("click", () => document.getElementById("file-picker-folder").click());
      host.querySelector("#empty-drop")?.addEventListener("click", (e) => { if (!e.target.closest("button")) document.getElementById("file-picker-pdfs").click(); });
      return;
    }

    const monthlyItems = d.monthly.map((m) => ({
      label: fmtMonth(m.month),
      generation: m.generation_units || 0,
      export: m.export_units || 0,
      import: m.import_units || 0,
      charges: m.current_total || 0,
      payable: m.payable || 0,
    }));
    const hasSolar = st.total_generation > 0 || st.total_export > 0;
    const effectiveChartTab = hasSolar ? state.chartTab : "charges";
    const genSpark = renderSparkline(d.monthly.map((m) => m.generation_units || 0), "#F59E0B");
    const expSpark = renderSparkline(d.monthly.map((m) => m.export_units || 0), "#10B981");
    const paySpark = renderSparkline(d.monthly.map((m) => m.current_total || 0), "#3B82F6");

    const attention = d.attention || [];
    const balanceVal = st.latest_month_payable === 0 && st.total_credit_balance > 0 ? "₹0" : fmtINR(st.latest_month_payable, 0);
    const balanceSub = st.latest_month_payable === 0 && st.total_credit_balance > 0
      ? `Net credit ${fmtINR(st.total_credit_balance, 0)}`
      : `${st.latest_month ? fmtMonth(st.latest_month) : "Latest"} billed total`;

    host.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Portfolio Overview</h1>
          <p class="page-subtitle">
            ${st.total_consumers} customer${st.total_consumers === 1 ? "" : "s"} · ${st.total_capacity_kw ? `${st.total_capacity_kw} kW total load · ` : ""}${st.latest_month ? `Latest cycle: ${esc(fmtMonth(st.latest_month))}` : ""}
          </p>
        </div>
      </div>

      <div class="metric-strip">
        <div class="metric-card clickable" data-go="consumers">
          <div class="metric-label"><span>Customers</span><span class="metric-dot" style="background:var(--text)"></span></div>
          <div class="metric-value num">${st.total_consumers}</div>
          <div class="metric-sub">${st.solar_customers} solar · ${st.latest_month_customers}/${st.total_consumers} billed ${st.latest_month ? esc(fmtMonth(st.latest_month)) : ""}</div>
        </div>

        <div class="metric-card hero-solar">
          <div class="metric-label"><span>${st.latest_month ? esc(fmtMonth(st.latest_month)) : "Latest"} Generation</span><span class="metric-dot" style="background:var(--solar-bright)"></span></div>
          <div class="metric-row-val">
            <div class="metric-value num" style="color:var(--solar)">${esc(fmtNum(st.latest_month_gen))} <span style="font-size:14px;font-weight:500">kWh</span></div>
            ${genSpark}
          </div>
          <div class="metric-sub">Total tracked: ${esc(fmtNum(st.total_generation))} kWh</div>
        </div>

        <div class="metric-card">
          <div class="metric-label"><span>Grid Export &amp; Offset</span><span class="metric-dot" style="background:var(--export-bright)"></span></div>
          <div class="metric-row-val">
            <div class="metric-value num" style="color:var(--export)">${st.portfolio_offset_pct !== null ? `${st.portfolio_offset_pct}%` : esc(fmtNum(st.latest_month_export))}</div>
            ${expSpark}
          </div>
          <div class="metric-sub">${esc(fmtNum(st.latest_month_export))} kWh exported vs ${esc(fmtNum(st.latest_month_import))} kWh imported</div>
        </div>

        <div class="metric-card clickable" data-go="bills">
          <div class="metric-label"><span>${st.latest_month ? esc(fmtMonth(st.latest_month)) : "Latest"} Payable</span><span class="metric-dot" style="background:var(--import-bright)"></span></div>
          <div class="metric-row-val">
            <div class="metric-value num">${esc(balanceVal)}</div>
            ${paySpark}
          </div>
          <div class="metric-sub" style="${st.total_credit_balance > 0 && st.latest_month_payable === 0 ? "color:var(--export);font-weight:600" : ""}">${esc(balanceSub)}</div>
        </div>
      </div>

      <div class="ops-grid">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">${effectiveChartTab === "energy" ? "Portfolio Solar Energy Flow" : "Monthly Billing & Payable"}</h3>
              <p class="card-sub">${effectiveChartTab === "energy" ? "Aggregated kWh across all customer bills" : "Current bill charges vs net payable"}</p>
            </div>
            <div style="display:flex;gap:8px;align-items:center">
              <button class="icon-btn" id="btn-ov-chart-png" type="button" title="Save chart as PNG">${ICONS.imageDown}</button>
              ${hasSolar ? `
                <div class="segmented">
                  <button type="button" data-ctab="energy" class="${effectiveChartTab === "energy" ? "active" : ""}">Solar kWh</button>
                  <button type="button" data-ctab="charges" class="${effectiveChartTab === "charges" ? "active" : ""}">Charges ₹</button>
                </div>` : ""}
            </div>
          </div>
          <div class="echart-box" id="ov-echart"></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Action Queue</h3>
              <p class="card-sub">Follow-ups detected across customer bills</p>
            </div>
            ${attention.length ? `<span class="badge badge-solar">${attention.length}</span>` : ""}
          </div>
          ${attention.length ? `
            <div class="queue-list">
              ${attention.slice(0, 6).map((a) => `
                <div class="queue-item" ${a.bill_key ? `data-q-bill="${esc(a.bill_key)}"` : a.consumer_number ? `data-q-cust="${esc(a.consumer_number)}"` : ""}>
                  <div class="queue-item-icon">${ICONS.alert}</div>
                  <div style="min-width:0">
                    <div class="queue-item-title">${esc(a.title)}</div>
                    <div class="queue-item-desc">${esc(a.detail)}</div>
                  </div>
                </div>`).join("")}
            </div>
          ` : `
            <div class="queue-clean">
              <div class="queue-clean-icon">${ICONS.check}</div>
              <div style="font-weight:600;color:var(--text);font-size:13px">All accounts healthy</div>
              <div class="small">No missing months, meter changes, reading gaps, or zero-generation alerts.</div>
            </div>
          `}
        </div>
      </div>

      <div class="card card-flush">
        <div class="card-header">
          <div><h3 class="card-title">Recent Bills</h3></div>
          <button class="btn btn-ghost btn-xs" data-go="bills" type="button">View all →</button>
        </div>
        ${renderBillsTable(d.bills.slice(0, 6), { compact: true })}
      </div>`;

    const ovChartEl = host.querySelector("#ov-echart");
    mountEChart(ovChartEl, {
      items: monthlyItems,
      mode: effectiveChartTab,
      isDark: isDarkTheme(),
      series: effectiveChartTab === "energy"
        ? [
          { key: "generation", label: "Solar Gen", color: "#F59E0B", type: "bar" },
          { key: "export", label: "Grid Export", color: "#10B981", type: "bar" },
          { key: "import", label: "Grid Import", color: "#2563EB", type: "line" },
        ]
        : [
          { key: "charges", label: "Current Charges", color: "#2563EB", type: "bar" },
          { key: "payable", label: "Net Payable", color: "#10B981", type: "bar" },
        ],
    });
    bindPngExportBtn(host.querySelector("#btn-ov-chart-png"), ovChartEl, `solargrid_portfolio_${effectiveChartTab}`);

    host.querySelectorAll("[data-go]").forEach((el) => el.addEventListener("click", () => navigate(el.dataset.go)));
    host.querySelectorAll("[data-ctab]").forEach((b) => b.addEventListener("click", () => { state.chartTab = b.dataset.ctab; render(); }));
    host.querySelectorAll("[data-q-bill]").forEach((el) => el.addEventListener("click", () => openBillDetail(el.dataset.qBill)));
    host.querySelectorAll("[data-q-cust]").forEach((el) => el.addEventListener("click", () => navigate("consumer_detail", { consumerNo: el.dataset.qCust })));
    bindBillsTableEvents(host);
  }

  // ── 2. Customers (Table + Card toggle for multi-customer ops) ───────────────
  function getFilteredCustomers() {
    const q = state.search.trim().toLowerCase();
    let list = [...state.data.consumers];
    if (state.customerFilter === "attention") list = list.filter((c) => c.alert_count > 0 || c.behind_latest_month);
    else if (state.customerFilter === "solar") list = list.filter((c) => c.is_solar);
    else if (state.customerFilter === "credit") list = list.filter((c) => c.latest_amount?.is_credit);

    if (q) {
      list = list.filter((c) =>
        c.consumer_name.toLowerCase().includes(q) ||
        c.consumer_number.toLowerCase().includes(q) ||
        c.meter_no.toLowerCase().includes(q) ||
        c.billing_unit.toLowerCase().includes(q)
      );
    }

    const { col, dir } = state.customerSort;
    const mul = dir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      let va, vb;
      if (col === "gen") { va = a.latest_units?.generation ?? 0; vb = b.latest_units?.generation ?? 0; }
      else if (col === "export") { va = a.latest_units?.export ?? 0; vb = b.latest_units?.export ?? 0; }
      else if (col === "offset") { va = a.solar_offset_pct ?? -1; vb = b.solar_offset_pct ?? -1; }
      else if (col === "load") { va = a.sanctioned_load_kw ?? 0; vb = b.sanctioned_load_kw ?? 0; }
      else if (col === "bills") { va = a.bill_count; vb = b.bill_count; }
      else { va = a.consumer_name; vb = b.consumer_name; }
      return typeof va === "string" ? va.localeCompare(vb) * mul : (va - vb) * mul;
    });
    return list;
  }

  function renderCustomers(host) {
    const d = state.data;
    const list = getFilteredCustomers();
    const attCount = d.consumers.filter((c) => c.alert_count > 0 || c.behind_latest_month).length;
    const creditCount = d.consumers.filter((c) => c.latest_amount?.is_credit).length;

    const filters = [["all", `All (${d.consumers.length})`]];
    if (attCount > 0) filters.push(["attention", `Needs attention (${attCount})`]);
    if (d.stats.solar_customers > 0 && d.stats.solar_customers < d.consumers.length) filters.push(["solar", `Solar (${d.stats.solar_customers})`]);
    if (creditCount > 0 && creditCount < d.consumers.length) filters.push(["credit", `Credit (${creditCount})`]);

    const sa = (col) => state.customerSort.col === col ? (state.customerSort.dir === "asc" ? " ↑" : " ↓") : "";

    host.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Customers</h1>
          <p class="page-subtitle">${list.length} account${list.length === 1 ? "" : "s"} · ${d.stats.solar_customers} solar · ${d.stats.total_capacity_kw} kW total sanctioned load</p>
        </div>
        <div style="display:flex;gap:8px;align-items:center">
          ${(state.customerFilter !== "all" || state.search.trim()) ? `<button class="btn btn-ghost btn-sm" id="btn-cust-clear" type="button">Clear filters</button>` : ""}
          <div class="segmented">
            <button type="button" data-cview="table" class="${state.customerView === "table" ? "active" : ""}">Table</button>
            <button type="button" data-cview="grid" class="${state.customerView === "grid" ? "active" : ""}">Cards</button>
          </div>
        </div>
      </div>

      ${filters.length > 1 ? `
        <div class="toolbar">
          <div class="filter-pills">
            ${filters.map(([id, lbl]) => `<button type="button" class="filter-pill ${state.customerFilter === id ? "active" : ""}" data-cf="${id}">${esc(lbl)}</button>`).join("")}
          </div>
        </div>` : ""}

      ${!list.length ? `<div class="empty-state"><div class="empty-icon">${ICONS.users}</div><h3>No matching customers</h3><p>Import customer bills or adjust your search.</p></div>` :
        state.customerView === "table" ? `
          <div class="card-table">
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th class="sortable" data-csort="name">Customer${sa("name")}</th>
                    <th>Meter / Load</th>
                    <th>Latest Bill</th>
                    <th class="sortable r" data-csort="gen">Gen kWh${sa("gen")}</th>
                    <th class="sortable r" data-csort="export">Export kWh${sa("export")}</th>
                    <th class="r">Import kWh</th>
                    <th class="sortable r" data-csort="offset">Offset${sa("offset")}</th>
                    <th class="r">Balance</th>
                    <th>Health</th>
                  </tr>
                </thead>
                <tbody>
                  ${list.map((c) => `
                    <tr class="row-click" data-customer="${esc(c.consumer_number)}">
                      <td>
                        <div class="row-primary">${esc(c.consumer_name)}</div>
                        <div class="row-secondary num">${esc(c.consumer_number)} · ${c.bill_count} bill${c.bill_count === 1 ? "" : "s"}</div>
                      </td>
                      <td>
                        <div class="num">${esc(c.meter_no || "—")}</div>
                        <div class="row-secondary num">${c.sanctioned_load_kw ? `${c.sanctioned_load_kw} kW` : "—"}</div>
                      </td>
                      <td>
                        <div>${esc(fmtMonth(c.latest_month))}</div>
                        ${c.behind_latest_month ? `<div class="row-secondary" style="color:var(--warning)">Missing latest</div>` : ""}
                      </td>
                      <td class="r num" style="color:var(--solar);font-weight:600">${esc(fmtNum(c.latest_units?.generation))}</td>
                      <td class="r num" style="color:var(--export);font-weight:600">${esc(fmtNum(c.latest_units?.export))}</td>
                      <td class="r num">${esc(fmtNum(c.latest_units?.import))}</td>
                      <td class="r">${offsetCell(c.solar_offset_pct)}</td>
                      <td class="r">${amountCell(c.latest_amount)}</td>
                      <td>
                        ${c.alert_count ? `<span class="badge badge-danger">${c.alert_count} alert${c.alert_count > 1 ? "s" : ""}</span>`
            : c.behind_latest_month ? `<span class="badge badge-solar">Pending</span>`
              : `<span class="badge badge-export">Healthy</span>`}
                      </td>
                    </tr>`).join("")}
                </tbody>
              </table>
            </div>
          </div>` : `
          <div class="grid-3">
            ${list.map((c) => `
              <div class="customer-card" data-customer="${esc(c.consumer_number)}">
                <div style="display:flex;align-items:center;gap:10px">
                  <div class="avatar">${esc(initials(c.consumer_name))}</div>
                  <div style="min-width:0;flex:1">
                    <div class="row-primary" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.consumer_name)}</div>
                    <div class="row-secondary num">${esc(c.consumer_number)} · ${c.sanctioned_load_kw ? `${c.sanctioned_load_kw} kW` : ""}</div>
                  </div>
                  ${c.alert_count ? `<span class="badge badge-danger">${c.alert_count}</span>` : `<span class="badge badge-export">OK</span>`}
                </div>
                <div class="kv-grid" style="grid-template-columns:1fr 1fr;gap:8px;padding-top:8px;border-top:1px solid var(--border)">
                  <div><div class="kv-label">Solar Gen</div><div class="kv-value num" style="color:var(--solar)">${esc(fmtNum(c.latest_units?.generation))} kWh</div></div>
                  <div><div class="kv-label">Export</div><div class="kv-value num" style="color:var(--export)">${esc(fmtNum(c.latest_units?.export))} kWh</div></div>
                  <div><div class="kv-label">Offset</div><div class="kv-value num">${c.solar_offset_pct != null ? `${c.solar_offset_pct}%` : "—"}</div></div>
                  <div><div class="kv-label">Latest</div><div class="kv-value">${esc(fmtMonth(c.latest_month))}</div></div>
                </div>
              </div>`).join("")}
          </div>`}`;

    host.querySelector("#btn-cust-clear")?.addEventListener("click", () => { state.customerFilter = "all"; state.search = ""; document.getElementById("global-search").value = ""; render(); });
    host.querySelectorAll("[data-cview]").forEach((b) => b.addEventListener("click", () => { state.customerView = b.dataset.cview; render(); }));
    host.querySelectorAll("[data-cf]").forEach((b) => b.addEventListener("click", () => { state.customerFilter = b.dataset.cf; render(); }));
    host.querySelectorAll("[data-csort]").forEach((th) => th.addEventListener("click", () => {
      const col = th.dataset.csort;
      if (state.customerSort.col === col) state.customerSort.dir = state.customerSort.dir === "asc" ? "desc" : "asc";
      else state.customerSort = { col, dir: col === "name" ? "asc" : "desc" };
      render();
    }));
    host.querySelectorAll("[data-customer]").forEach((el) => el.addEventListener("click", () => navigate("consumer_detail", { consumerNo: el.dataset.customer })));
  }

  function renderCustomerDetail(host) {
    const c = state.data.consumers.find((x) => x.consumer_number === state.consumerNo);
    if (!c) { navigate("consumers"); return; }

    const chrono = [...c.bills].sort((a, b) => (a.bill_date || "").localeCompare(b.bill_date || ""));
    const chartItems = chrono.map((b) => ({
      label: fmtMonth(b.bill_month),
      generation: b.units?.generation ?? 0,
      export: b.units?.export ?? 0,
      import: b.units?.import ?? 0,
    }));

    const latestBill = chrono[chrono.length - 1];
    const prevBill = chrono.length >= 2 ? chrono[chrono.length - 2] : null;
    const flowHtml = renderSolarFlowDiagram({
      gen: c.total_generation,
      exp: c.total_export,
      imp: c.total_import,
      offsetPct: c.solar_offset_pct,
      amountLabel: c.latest_amount.is_credit ? `Cr ${fmtINR(c.latest_amount.credit_balance, 0)}` : fmtINR(c.latest_amount.payable, 0),
      isCredit: c.latest_amount.is_credit,
    });

    const compareHtml = prevBill && latestBill ? `
      <div class="card" style="margin-bottom:16px">
        <div class="card-header">
          <div>
            <h3 class="card-title">Month-over-Month Comparison</h3>
            <p class="card-sub">${esc(fmtMonth(prevBill.bill_month))} → ${esc(fmtMonth(latestBill.bill_month))}</p>
          </div>
          <span class="badge badge-neutral">${ICONS.compare} Latest vs Previous</span>
        </div>
        <div class="compare-strip">
          <div class="compare-card">
            <div class="kv-label">Solar Generation</div>
            <div class="kv-value num" style="margin-top:3px;color:var(--solar);font-weight:700">${esc(fmtNum(latestBill.units?.generation))} kWh ${renderDelta(latestBill.units?.generation, prevBill.units?.generation)}</div>
            <div class="row-secondary num">Prev: ${esc(fmtNum(prevBill.units?.generation))} kWh</div>
          </div>
          <div class="compare-card">
            <div class="kv-label">Grid Export</div>
            <div class="kv-value num" style="margin-top:3px;color:var(--export);font-weight:700">${esc(fmtNum(latestBill.units?.export))} kWh ${renderDelta(latestBill.units?.export, prevBill.units?.export)}</div>
            <div class="row-secondary num">Prev: ${esc(fmtNum(prevBill.units?.export))} kWh</div>
          </div>
          <div class="compare-card">
            <div class="kv-label">Grid Import</div>
            <div class="kv-value num" style="margin-top:3px;font-weight:700">${esc(fmtNum(latestBill.units?.import))} kWh ${renderDelta(latestBill.units?.import, prevBill.units?.import)}</div>
            <div class="row-secondary num">Prev: ${esc(fmtNum(prevBill.units?.import))} kWh</div>
          </div>
          <div class="compare-card">
            <div class="kv-label">Current Charges</div>
            <div class="kv-value num" style="margin-top:3px;font-weight:700">${esc(fmtINR(latestBill.amount?.current_total, 0))} ${renderDelta(latestBill.amount?.current_total, prevBill.amount?.current_total)}</div>
            <div class="row-secondary num">Prev: ${esc(fmtINR(prevBill.amount?.current_total, 0))}</div>
          </div>
        </div>
      </div>` : "";

    host.innerHTML = `
      <button class="back-link" id="btn-back-cust" type="button">${ICONS.back}<span>Back to Customers</span></button>
      <div class="page-header">
        <div style="display:flex;align-items:center;gap:12px">
          <div class="avatar" style="width:44px;height:44px;font-size:15px">${esc(initials(c.consumer_name))}</div>
          <div>
            <h1 class="page-title">${esc(c.consumer_name)}</h1>
            <p class="page-subtitle num">${copyChipHtml(c.consumer_number, "consumer number")} · Meter ${copyChipHtml(c.meter_no, "meter number")}${c.sanctioned_load_kw ? ` · ${c.sanctioned_load_kw} kW` : ""} · ${esc(c.billing_unit || "—")}</p>
          </div>
        </div>
        <div class="page-actions">
          ${c.solar_agreement_date ? `<span class="badge badge-solar">Solar since ${esc(fmtDate(c.solar_agreement_date))}</span>` : ""}
          ${c.solar_offset_pct != null ? `<span class="badge badge-export">${c.solar_offset_pct}% Offset</span>` : ""}
        </div>
      </div>

      ${(c.zero_gen_alert || c.missing_gaps.length || c.continuity_warnings.length) ? `
        <div class="check-list" style="margin-bottom:16px">
          ${c.zero_gen_alert ? `<div class="check-item warning"><div class="check-icon">${ICONS.alert}</div><div><div class="check-title">Zero solar generation on latest bill</div><div class="check-desc">${esc(fmtMonth(c.latest_month))} shows 0 kWh generation. Check inverter status or meter connection.</div></div></div>` : ""}
          ${c.missing_gaps.map((g) => `<div class="check-item warning"><div class="check-icon">${ICONS.alert}</div><div><div class="check-title">Missing bill month(s)</div><div class="check-desc">${g.missing_count} bill(s) missing between <strong>${esc(fmtMonth(g.from_month))}</strong> and <strong>${esc(fmtMonth(g.to_month))}</strong>.</div></div></div>`).join("")}
          ${c.continuity_warnings.map((w) => `<div class="check-item warning"><div class="check-icon">${ICONS.alert}</div><div><div class="check-title">Continuity notice</div><div class="check-desc">${esc(w)}</div></div></div>`).join("")}
        </div>` : ""}

      ${flowHtml}
      ${compareHtml}

      <div class="card" style="margin-bottom:16px">
        <div class="card-header">
          <div><h3 class="card-title">Solar Performance History</h3><p class="card-sub">Monthly generation, export, and grid import</p></div>
          <button class="icon-btn" id="btn-cust-chart-png" type="button" title="Save chart as PNG">${ICONS.imageDown}</button>
        </div>
        <div class="echart-box tall" id="cust-echart"></div>
      </div>

      <div class="card card-flush">
        <div class="card-header"><h3 class="card-title">Billing History</h3></div>
        ${renderBillsTable(c.bills)}
      </div>`;

    const custChartEl = host.querySelector("#cust-echart");
    mountEChart(custChartEl, {
      items: chartItems,
      mode: "energy",
      isDark: isDarkTheme(),
      series: [
        ...(c.total_generation > 0 ? [{ key: "generation", label: "Solar Gen", color: "#F59E0B", type: "bar" }] : []),
        ...(c.total_export > 0 ? [{ key: "export", label: "Export", color: "#10B981", type: "bar" }] : []),
        { key: "import", label: "Import", color: "#2563EB", type: "line" },
      ],
    });
    bindPngExportBtn(host.querySelector("#btn-cust-chart-png"), custChartEl, `solargrid_${c.consumer_number}`);

    host.querySelector("#btn-back-cust")?.addEventListener("click", () => navigate("consumers"));
    bindBillsTableEvents(host);
  }

  // ── 3. Bills Library (Solar-first columns) ──────────────────────────────────
  function getFilteredBills() {
    const q = state.search.trim().toLowerCase();
    let list = [...state.data.bills];
    if (state.billFilter === "type1") list = list.filter((b) => b.bill_type === "type1");
    else if (state.billFilter === "type2") list = list.filter((b) => b.bill_type === "type2");
    else if (state.billFilter === "warnings") list = list.filter((b) => b.hard_warning_count > 0);
    else if (state.billFilter === "credit") list = list.filter((b) => b.amount?.is_credit);
    else if (state.billFilter === "revised") list = list.filter((b) => b.revision_count > 0);

    if (state.billMonthFilter !== "all") list = list.filter((b) => b.bill_month === state.billMonthFilter);
    if (state.billConsumerFilter !== "all") list = list.filter((b) => b.consumer_number === state.billConsumerFilter);
    if (q) {
      list = list.filter((b) =>
        `${b.consumer_name} ${b.consumer_number} ${b.meter_no} ${b.bill_no} ${b.source_file} ${b.bill_month}`.toLowerCase().includes(q)
      );
    }

    const { col, dir } = state.billSort;
    const mul = dir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      let va, vb;
      if (col === "payable") { va = a.amount?.payable ?? 0; vb = b.amount?.payable ?? 0; }
      else if (col === "current") { va = a.amount?.current_total ?? 0; vb = b.amount?.current_total ?? 0; }
      else if (col === "consumer") { va = a.consumer_name; vb = b.consumer_name; }
      else if (col === "gen") { va = a.units?.generation ?? 0; vb = b.units?.generation ?? 0; }
      else if (col === "export") { va = a.units?.export ?? 0; vb = b.units?.export ?? 0; }
      else if (col === "import") { va = a.units?.import ?? 0; vb = b.units?.import ?? 0; }
      else { va = a.bill_date || ""; vb = b.bill_date || ""; }
      return typeof va === "string" ? va.localeCompare(vb) * mul : (va - vb) * mul;
    });
    return list;
  }

  function renderBillsTable(rows, opts = {}) {
    if (!rows.length) {
      return `<div class="empty-state" style="padding:36px 20px"><div class="empty-icon">${ICONS.doc}</div><h3>No matching bills</h3><p>Try clearing filters or import more customer PDFs.</p></div>`;
    }
    const sa = (col) => state.billSort.col === col ? (state.billSort.dir === "asc" ? " ↑" : " ↓") : "";
    const wrapStart = opts.compact ? `<div class="table-wrap">` : `<div class="card-table"><div class="table-wrap">`;
    const wrapEnd = opts.compact ? `</div>` : `</div></div>`;
    return `
      ${wrapStart}
        <table>
          <thead>
            <tr>
              <th class="sortable" data-sort="consumer">Customer${sa("consumer")}</th>
              <th class="sortable" data-sort="bill_date">Month${sa("bill_date")}</th>
              <th class="sortable r" data-sort="gen">Gen kWh${sa("gen")}</th>
              <th class="sortable r" data-sort="export">Export kWh${sa("export")}</th>
              <th class="sortable r" data-sort="import">Import kWh${sa("import")}</th>
              <th class="sortable r" data-sort="current">Current${sa("current")}</th>
              <th class="sortable r" data-sort="payable">Payable${sa("payable")}</th>
              <th>Status</th>
              ${opts.compact ? "" : `<th class="r"></th>`}
            </tr>
          </thead>
          <tbody>
            ${rows.map((b) => `
              <tr class="row-click" data-bill-key="${esc(b.key)}">
                <td>
                  <div class="row-primary">${esc(b.consumer_name)}</div>
                  <div class="row-secondary num">${esc(b.consumer_number)} · ${esc(b.bill_no)}</div>
                </td>
                <td>
                  <div>${esc(fmtMonth(b.bill_month))}</div>
                  <div class="row-secondary num">${esc(fmtDate(b.bill_date))}</div>
                </td>
                <td class="r num" style="color:var(--solar);font-weight:600">${esc(fmtNum(b.units?.generation))}</td>
                <td class="r num" style="color:var(--export);font-weight:600">${esc(fmtNum(b.units?.export))}</td>
                <td class="r num">${esc(fmtNum(b.units?.import))}</td>
                <td class="r num">${esc(fmtINR(b.amount?.current_total))}</td>
                <td class="r">${amountCell(b.amount)}</td>
                <td>${billStatusBadges(b)}</td>
                ${opts.compact ? "" : `
                  <td class="r" onclick="event.stopPropagation()">
                    <div class="row-actions">
                      <button class="icon-btn" data-save-bill-json="${esc(b.key)}" title="Save JSON as..." type="button">${ICONS.download}</button>
                      <button class="icon-btn" data-delete-bill="${esc(b.key)}" data-delete-label="${esc(b.consumer_name + ' (' + fmtMonth(b.bill_month) + ')')}" title="Delete bill" type="button" style="color:var(--danger)">${ICONS.trash}</button>
                    </div>
                  </td>`}
              </tr>`).join("")}
          </tbody>
        </table>
      ${wrapEnd}`;
  }

  function bindBillsTableEvents(host) {
    host.querySelectorAll("[data-bill-key]").forEach((tr) => tr.addEventListener("click", () => openBillDetail(tr.dataset.billKey)));
    host.querySelectorAll("th[data-sort]").forEach((th) => th.addEventListener("click", () => {
      const col = th.dataset.sort;
      if (state.billSort.col === col) state.billSort.dir = state.billSort.dir === "asc" ? "desc" : "asc";
      else state.billSort = { col, dir: col === "consumer" ? "asc" : "desc" };
      render();
    }));
    host.querySelectorAll("[data-save-bill-json]").forEach((btn) => btn.addEventListener("click", () => {
      const key = btn.dataset.saveBillJson;
      saveUrlAs(`/api/bills/${encodeURIComponent(key)}/json`, `bill_${key.replace(/\|/g, "_")}.json`, {
        description: "JSON File", mime: "application/json", extensions: [".json"], pywebviewTypes: ["JSON Files (*.json)"],
      });
    }));
    host.querySelectorAll("[data-delete-bill]").forEach((btn) => btn.addEventListener("click", () => {
      const key = btn.dataset.deleteBill;
      showConfirm({
        title: "Delete bill?",
        message: `Remove "${btn.dataset.deleteLabel}" from the local store? The original PDF is untouched.`,
        okLabel: "Delete",
        onConfirm: async () => {
          await api(`/api/bills/${encodeURIComponent(key)}`, { method: "DELETE" });
          toast("Bill removed.", "success");
          await loadBootstrap(true);
        },
      });
    }));
  }

  function renderBills(host) {
    const d = state.data;
    const rows = getFilteredBills();
    const revCount = d.bills.filter((b) => b.revision_count > 0).length;
    const filters = [["all", `All (${d.bills.length})`]];
    if (d.stats.hard_warning_bills > 0) filters.push(["warnings", `Issues (${d.stats.hard_warning_bills})`]);
    if (d.stats.credit_bills > 0) filters.push(["credit", `Credit (${d.stats.credit_bills})`]);
    if (d.stats.type1_count > 0 && d.stats.type2_count > 0) {
      filters.push(["type1", `Type 1 (${d.stats.type1_count})`]);
      filters.push(["type2", `Type 2 (${d.stats.type2_count})`]);
    }
    if (revCount > 0) filters.push(["revised", `Revised (${revCount})`]);
    const hasActive = state.billFilter !== "all" || state.billMonthFilter !== "all" || state.billConsumerFilter !== "all" || Boolean(state.search.trim());

    host.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Bills</h1>
          <p class="page-subtitle">Showing ${rows.length} of ${d.bills.length} extracted bill${d.bills.length === 1 ? "" : "s"}</p>
        </div>
        ${hasActive ? `<button class="btn btn-ghost btn-sm" id="btn-clear-filters" type="button">Clear filters</button>` : ""}
      </div>

      ${(filters.length > 1 || d.months.length > 1 || d.consumers.length > 1) ? `
        <div class="toolbar">
          <div class="filter-pills">
            ${filters.length > 1 ? filters.map(([id, lbl]) => `<button type="button" class="filter-pill ${state.billFilter === id ? "active" : ""}" data-filter="${id}">${esc(lbl)}</button>`).join("") : ""}
          </div>
          <div class="filter-selects">
            ${d.months.length > 1 ? `<select class="select-input" id="sel-month-filter"><option value="all">All months</option>${d.months.map((m) => `<option value="${esc(m)}" ${state.billMonthFilter === m ? "selected" : ""}>${esc(fmtMonth(m))}</option>`).join("")}</select>` : ""}
            ${d.consumers.length > 1 ? `<select class="select-input" id="sel-consumer-filter"><option value="all">All customers</option>${d.consumers.map((c) => `<option value="${esc(c.consumer_number)}" ${state.billConsumerFilter === c.consumer_number ? "selected" : ""}>${esc(c.consumer_name)}</option>`).join("")}</select>` : ""}
          </div>
        </div>` : ""}

      ${renderBillsTable(rows)}`;

    host.querySelector("#btn-clear-filters")?.addEventListener("click", () => {
      state.billFilter = "all"; state.billMonthFilter = "all"; state.billConsumerFilter = "all"; state.search = "";
      document.getElementById("global-search").value = ""; render();
    });
    host.querySelectorAll("[data-filter]").forEach((b) => b.addEventListener("click", () => { state.billFilter = b.dataset.filter; render(); }));
    host.querySelector("#sel-month-filter")?.addEventListener("change", (e) => { state.billMonthFilter = e.target.value; render(); });
    host.querySelector("#sel-consumer-filter")?.addEventListener("change", (e) => { state.billConsumerFilter = e.target.value; render(); });
    bindBillsTableEvents(host);
  }

  // ── 4. Bill Detail View ─────────────────────────────────────────────────────
  function renderBillDetail(host) {
    const det = state.billDetail;
    if (!det) { navigate("bills"); return; }
    const s = det.summary;
    const r = det.result;
    const f = r.fields || {};
    const entry = det.entry || {};
    const checksLbl = s.hard_warning_count > 0 ? `Checks (${s.hard_warning_count})` : s.info_warning_count > 0 ? `Notes (${s.info_warning_count})` : "Checks ✓";
    const tabs = [
      ["overview", "Overview"],
      ["charges", "Charges"],
      ["meter", "Meter & Solar"],
      ["slabs", r.bill_type === "type2" ? "Tariff Tables" : "Tariff Slabs"],
      ["checks", checksLbl],
      ...(entry.history?.length ? [["revisions", `Revisions (${entry.history.length})`]] : []),
      ["json", "Raw JSON"],
    ];

    if (state.billTab === "history") state.billTab = "overview";
    let body = "";
    if (state.billTab === "overview") body = renderBillOverviewTab(s, r, f, entry);
    else if (state.billTab === "charges") body = renderBillChargesTab(s, r, f);
    else if (state.billTab === "meter") body = renderBillMeterTab(r, f);
    else if (state.billTab === "slabs") body = renderBillSlabsTab(r);
    else if (state.billTab === "checks") body = renderBillChecksTab(s);
    else if (state.billTab === "revisions") body = renderBillRevisionsTab(entry);
    else if (state.billTab === "json") body = `<div class="card"><div class="card-header"><div><h3 class="card-title">Raw Extracted JSON</h3></div><button class="btn btn-secondary btn-xs" id="btn-copy-json" type="button">${ICONS.copy}<span>Copy</span></button></div><pre class="json-viewer"><code>${esc(JSON.stringify(r, null, 2))}</code></pre></div>`;

    host.innerHTML = `
      <button class="back-link" id="btn-back-bills" type="button">${ICONS.back}<span>Back to Bills</span></button>
      <div class="page-header">
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h1 class="page-title">${esc(s.consumer_name)}</h1>
            ${billStatusBadges(s)}
          </div>
          <p class="page-subtitle num">
            <button class="inline-link" id="btn-open-cust-inline" type="button">${esc(s.consumer_number)}</button> · Bill ${copyChipHtml(s.bill_no, "bill number")} · ${esc(fmtMonth(s.bill_month))} · ${esc(s.source_file)}
          </p>
        </div>
        <div class="page-actions">
          <button class="btn btn-secondary btn-sm" id="btn-save-detail-json" type="button">${ICONS.download}<span>Save JSON</span></button>
          <button class="btn btn-danger-soft btn-sm" id="btn-del-detail" type="button">${ICONS.trash}<span>Delete</span></button>
        </div>
      </div>

      <div class="tabs">${tabs.map(([id, lbl]) => `<button class="tab-btn ${state.billTab === id ? "active" : ""}" data-tab="${id}" type="button">${esc(lbl)}</button>`).join("")}</div>
      <div>${body}</div>`;

    host.querySelector("#btn-back-bills")?.addEventListener("click", () => navigate("bills"));
    host.querySelector("#btn-open-cust-inline")?.addEventListener("click", () => navigate("consumer_detail", { consumerNo: s.consumer_number }));
    host.querySelector("#btn-save-detail-json")?.addEventListener("click", () => {
      saveUrlAs(`/api/bills/${encodeURIComponent(s.key)}/json`, `bill_${s.key.replace(/\|/g, "_")}.json`, {
        description: "JSON File", mime: "application/json", extensions: [".json"], pywebviewTypes: ["JSON Files (*.json)"],
      });
    });
    host.querySelector("#btn-del-detail")?.addEventListener("click", () => {
      showConfirm({
        title: "Delete bill?",
        message: `Remove "${s.consumer_name} (${fmtMonth(s.bill_month)})" from the local store?`,
        okLabel: "Delete",
        onConfirm: async () => {
          await api(`/api/bills/${encodeURIComponent(s.key)}`, { method: "DELETE" });
          toast("Bill deleted.", "success");
          await loadBootstrap(true);
          navigate("bills");
        },
      });
    });
    host.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { state.billTab = b.dataset.tab; render(); }));
    host.querySelector("#btn-copy-json")?.addEventListener("click", () => navigator.clipboard.writeText(JSON.stringify(r, null, 2)).then(() => toast("Copied JSON", "success")));
  }

  function renderBillOverviewTab(s, r, f, entry) {
    // Automatically omit fields that are blank/absent on this bill
    const kv = (l, v) => {
      if (v === null || v === undefined || v === "" || v === "—") return "";
      return `<div class="kv-item"><span class="kv-label">${esc(l)}</span><span class="kv-value num">${esc(String(v))}</span></div>`;
    };
    const metricCard = (label, value, dotColor, valStyle, sub) => `
      <div class="metric-card">
        <div class="metric-label"><span>${esc(label)}</span>${dotColor ? `<span class="metric-dot" style="background:${dotColor}"></span>` : ""}</div>
        <div class="metric-value num" style="${valStyle || ""}">${value}</div>
        ${sub ? `<div class="metric-sub">${esc(sub)}</div>` : ""}
      </div>`;
    const billFlow = renderSolarFlowDiagram({
      gen: s.units.generation,
      exp: s.units.export,
      imp: s.units.import,
      offsetPct: (s.units.import > 0 && s.units.export > 0) ? (s.units.export / s.units.import) * 100 : null,
      amountLabel: s.amount.is_credit ? `Cr ${fmtINR(s.amount.credit_balance, 0)}` : fmtINR(s.amount.payable, 0),
      isCredit: s.amount.is_credit,
    });
    return `
      ${billFlow || `
      <div class="metric-strip">
        ${s.units.generation != null ? metricCard("Solar Generation", `${esc(fmtNum(s.units.generation))} <span style="font-size:13px;font-weight:500">kWh</span>`, "var(--solar-bright)", "color:var(--solar)", f.meter_no ? `Meter ${f.meter_no}` : "") : ""}
        ${s.units.export != null ? metricCard("Grid Export", `${esc(fmtNum(s.units.export))} <span style="font-size:13px;font-weight:500">kWh</span>`, "var(--export-bright)", "color:var(--export)", "Offset solar units") : ""}
        ${s.units.import != null ? metricCard("Grid Import", `${esc(fmtNum(s.units.import))} <span style="font-size:13px;font-weight:500">kWh</span>`, "var(--import-bright)", "", s.units.net_billed != null ? `Net billed: ${fmtNum(s.units.net_billed)} kWh` : "") : ""}
        ${metricCard("Amount Payable", esc(s.amount.is_credit ? "₹0.00" : fmtINR(s.amount.payable)), "", s.amount.is_credit ? "color:var(--export)" : "", s.amount.is_credit ? `Credit ${fmtINR(s.amount.credit_balance)}` : (f.due_date ? `Due ${fmtDate(f.due_date)}` : ""))}
      </div>`}

      <div class="grid-2-eq">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Customer &amp; Site</h3></div>
          <div class="kv-grid">
            ${kv("Customer Name", f.consumer_name)}
            ${kv("Consumer No.", f.consumer_number)}
            ${kv("Address", f.address)}
            ${kv("Billing Unit", f.billing_unit)}
            ${kv("Tariff Code", f.tariff_code || f.tariff)}
            ${kv("Meter No.", f.meter_no)}
            ${kv("Sanctioned Load (kW)", f.sanctioned_load_kw)}
            ${kv("Solar Agreement", f.solar_agreement_date ? fmtDate(f.solar_agreement_date) : null)}
            ${kv("Supply Date", f.supply_date ? fmtDate(f.supply_date) : null)}
            ${kv("Security Deposit", f.security_deposit != null ? fmtINR(f.security_deposit) : null)}
            ${kv("Mobile", f.mobile_masked)}
            ${kv("Pole / Route", f.pole_no || f.pc_route_dc)}
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Dates &amp; Billing</h3></div>
          <div class="kv-grid">
            ${kv("Bill No.", f.bill_no)}
            ${kv("Bill Date", f.bill_date ? fmtDate(f.bill_date) : null)}
            ${kv("Due Date", f.due_date ? fmtDate(f.due_date) : null)}
            ${kv("Prompt Pay Date", f.prompt_payment_date ? fmtDate(f.prompt_payment_date) : null)}
            ${kv("Prompt Pay Amount", f.prompt_payment_amount != null ? fmtINR(f.prompt_payment_amount) : null)}
            ${kv("After Due Date", (f.amount_after_due_date ?? f.amount_if_late) != null ? fmtINR(f.amount_after_due_date ?? f.amount_if_late) : null)}
            ${kv("Last Receipt Date", f.last_receipt_date ? fmtDate(f.last_receipt_date) : null)}
            ${kv("Last Paid Amount", f.last_receipt_amount != null ? fmtINR(f.last_receipt_amount) : null)}
            ${kv("GSTIN", f.gstin)}
            ${kv("Imported", entry.added_at ? fmtDateTime(entry.added_at) : null)}
          </div>
        </div>
      </div>`;
  }

  function renderBillChargesTab(s, r, f) {
    const parts = r.bill_type === "type2" ? [
      ["Demand Charges", f.demand_charges, "#2563EB"],
      ["Energy Charges", f.energy_charges, "#10B981"],
      ["Wheeling Charge", f.wheeling_charge, "#F59E0B"],
      ["TOD Tariff EC", f.tod_tariff_ec, "#7C3AED"],
      ["FAC Charge", f.fac_charge, "#D97706"],
      ["Electricity Duty", f.electricity_duty, "#DC2626"],
      ["Tax on Sale", f.tax_on_sale, "#0D9488"],
      ["PF Penal / Incentive", f.pf_penal_incentive, "#6366F1"],
      ["Excess Demand", f.excess_demand_charges, "#991B1B"],
      ["Other Charges", f.other_charges, "#64748B"],
    ] : [
      ["Fixed Charge", f.fixed_charge, "#2563EB"],
      ["Energy Charge", f.energy_charge, "#10B981"],
      ["Wheeling Charge", f.wheeling_charge, "#F59E0B"],
      ["FAC Charge", f.fuel_adjustment_charge, "#7C3AED"],
      ["Electricity Duty", f.electricity_duty, "#DC2626"],
      ["Tax on Sale", f.tax_on_sale, "#0D9488"],
      ["Other Charges", f.other_charges, "#64748B"],
    ];
    const posTotal = parts.reduce((a, [, v]) => a + (v && v > 0 ? v : 0), 0) || 1;
    const segs = parts.filter(([, v]) => v && v > 0).map(([lbl, v, col]) =>
      `<div class="stack-seg" style="width:${((v / posTotal) * 100).toFixed(2)}%;background:${col}" data-tip="${esc(`<strong>${lbl}</strong><br>${fmtINR(v)} (${((v / posTotal) * 100).toFixed(1)}%)`)}"></div>`
    ).join("");
    const presentParts = parts.filter(([, v]) => v !== null && v !== undefined);
    const arrearsBase = f.net_arrears ?? f.principal_arrears;
    const interestTotal = (f.interest ?? f.current_interest ?? 0) + (f.interest_arrears ?? 0);
    return `
      <div class="card card-flush">
        <div class="card-header">
          <div><h3 class="card-title">Charge Breakdown</h3></div>
          <span class="badge badge-neutral num">Current: ${esc(fmtINR(s.amount.current_total))}</span>
        </div>
        <div style="padding:14px 18px 4px">
          <div class="stack-bar">${segs}</div>
          <div class="chart-legend" style="margin-bottom:10px">${parts.filter(([, v]) => v && v > 0).map(([lbl, , col]) => `<span class="legend-item"><span class="legend-swatch" style="background:${col}"></span>${esc(lbl)}</span>`).join("")}</div>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Component</th><th class="r">Amount</th></tr></thead>
            <tbody>
              ${presentParts.map(([lbl, v]) => `<tr><td>${esc(lbl)}</td><td class="r num">${esc(fmtINR(v))}</td></tr>`).join("")}
              <tr class="total-row"><td>Current Bill Total</td><td class="r num">${esc(fmtINR(s.amount.current_total))}</td></tr>
              ${arrearsBase != null ? `<tr><td>Net / Principal Arrears</td><td class="r num">${esc(fmtINR(arrearsBase))}</td></tr>` : ""}
              ${f.adjustment_amount != null ? `<tr><td>Adjustment</td><td class="r num">${esc(fmtINR(f.adjustment_amount))}</td></tr>` : ""}
              ${interestTotal !== 0 ? `<tr><td>Interest</td><td class="r num">${esc(fmtINR(interestTotal))}</td></tr>` : ""}
              ${s.amount.arrears_total != null ? `<tr class="total-row"><td>Total Arrears</td><td class="r num">${esc(fmtINR(s.amount.arrears_total))}</td></tr>` : ""}
              <tr class="total-row"><td>Net Payable</td><td class="r num">${esc(s.amount.is_credit ? `₹0.00 (Credit ${fmtINR(s.amount.credit_balance)})` : fmtINR(s.amount.payable))}</td></tr>
            </tbody>
          </table>
        </div>
      </div>`;
  }

  function renderGenericTableCard(tbl) {
    if (!tbl) return `<div class="card"><p class="muted">No table data.</p></div>`;
    const cols = tbl.columns || [];
    const rows = tbl.rows || [];
    return `<div class="card card-flush"><div class="card-header"><h3 class="card-title">${esc(tbl.title || tbl.key)}</h3></div>${!rows.length ? `<div style="padding:18px" class="muted small">No rows extracted.</div>` : `<div class="table-wrap"><table><thead><tr>${cols.map(([k, l]) => `<th>${esc(l || k)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${cols.map(([k]) => `<td class="num">${esc(row[k] ?? "—")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`}</div>`;
  }

  function renderBillMeterTab(r, f) {
    if (r.bill_type === "type2") {
      const cons = (r.tables || []).find((t) => t.key === "consumption");
      const solar = (r.tables || []).find((t) => t.key === "solar");
      return `<div class="grid-2-eq">${renderGenericTableCard(cons)}${renderGenericTableCard(solar)}</div>`;
    }
    const mr = r.meter_readings || {};
    const channels = [["Import", mr.import], ["Export", mr.export], ["Solar Generation", mr.generation]].filter(([, v]) => v);
    const solar = f.rooftop_solar;
    return `
      <div class="card card-flush" style="margin-bottom:14px">
        <div class="card-header"><div><h3 class="card-title">Meter Readings</h3><p class="card-sub">Meter ${esc(f.meter_no || "—")} · ${esc(fmtDate(f.previous_reading_date))} → ${esc(fmtDate(f.current_reading_date))}</p></div></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Channel</th><th class="r">Previous</th><th class="r">Current</th><th class="r">MF</th><th class="r">Consumption (kWh)</th></tr></thead>
            <tbody>${channels.map(([l, d]) => `<tr><td><strong>${esc(l)}</strong></td><td class="r num">${esc(fmtNum(d.previous_reading))}</td><td class="r num">${esc(fmtNum(d.current_reading))}</td><td class="r num">${esc(d.mf ?? 1)}</td><td class="r num"><strong>${esc(fmtNum(d.consumption))}</strong></td></tr>`).join("")}</tbody>
          </table>
        </div>
      </div>
      ${solar || f.export_offset_solar != null ? `
        <div class="card">
          <div class="card-header"><h3 class="card-title">Net Metering &amp; Banking</h3><span class="badge badge-solar">Rooftop Solar</span></div>
          <div class="kv-grid">
            ${solar?.import != null ? `<div class="kv-item"><span class="kv-label">Solar Import</span><span class="kv-value num">${esc(fmtNum(solar.import))} kWh</span></div>` : ""}
            ${(solar?.export ?? f.export_offset_solar) != null ? `<div class="kv-item"><span class="kv-label">Solar Export</span><span class="kv-value num">${esc(fmtNum(solar?.export ?? f.export_offset_solar))} kWh</span></div>` : ""}
            ${(solar?.adjusted ?? f.solar_adjusted_units) != null ? `<div class="kv-item"><span class="kv-label">Adjusted Units</span><span class="kv-value num">${esc(fmtNum(solar?.adjusted ?? f.solar_adjusted_units))} kWh</span></div>` : ""}
            ${(solar?.bank ?? f.bank_solar_units) != null ? `<div class="kv-item"><span class="kv-label">Banked (This Month)</span><span class="kv-value num">${esc(fmtNum(solar?.bank ?? f.bank_solar_units))} kWh</span></div>` : ""}
            ${f.prev_bank_units != null ? `<div class="kv-item"><span class="kv-label">Prev. Banked</span><span class="kv-value num">${esc(fmtNum(f.prev_bank_units))} kWh</span></div>` : ""}
          </div>
        </div>` : ""}`;
  }

  function renderBillSlabsTab(r) {
    if (r.bill_type === "type2") {
      return `<div style="display:flex;flex-direction:column;gap:14px">${(r.tables || []).filter((t) => ["categories", "ed", "tod"].includes(t.key)).map(renderGenericTableCard).join("")}</div>`;
    }
    const slabs = r.tariff_slabs || [];
    return `<div class="card card-flush"><div class="card-header"><h3 class="card-title">Tariff Slabs</h3></div>${!slabs.length ? `<div style="padding:18px" class="muted">No slab rows.</div>` : `<div class="table-wrap"><table><thead><tr><th>Slab</th><th class="r">Energy Rate (₹/kWh)</th><th class="r">FAC Rate (₹/kWh)</th></tr></thead><tbody>${slabs.map((s) => `<tr><td><strong>${esc(s.slab || s.range || "—")}</strong></td><td class="r num">${s.energy_rate != null ? `₹${Number(s.energy_rate).toFixed(2)}` : "—"}</td><td class="r num">${s.fac_rate != null ? `₹${Number(s.fac_rate).toFixed(2)}` : "—"}</td></tr>`).join("")}</tbody></table></div>`}</div>`;
  }

  function renderBillChecksTab(s) {
    if (!s.warnings.length) {
      return `<div class="check-list"><div class="check-item ok"><div class="check-icon" style="color:var(--export)">${ICONS.check}</div><div><div class="check-title">All consistency checks passed</div><div class="check-desc">Charges, meter math, repeated fields, and template match cleanly.</div></div></div></div>`;
    }
    return `<div class="check-list">${s.warnings.map((w) => `<div class="check-item ${esc(w.severity)}"><div class="check-icon">${w.severity === "info" ? ICONS.info : ICONS.alert}</div><div style="flex:1"><div class="check-title">${esc(w.title)}</div><div class="check-desc">${esc(w.explanation)}</div><details style="margin-top:6px"><summary class="small muted" style="cursor:pointer">Technical detail</summary><code class="small" style="display:block;margin-top:4px;word-break:break-word">${esc(w.raw)}</code></details></div></div>`).join("")}</div>`;
  }

  function renderBillRevisionsTab(entry) {
    return `<div class="card"><div class="card-header"><h3 class="card-title">Revision History</h3><span class="badge badge-import">${entry.revision_count} revision(s)</span></div><div class="timeline"><div class="timeline-item"><div class="timeline-icon revised">${ICONS.refresh}</div><div><div class="row-primary">${esc(entry.source_file)} (Active)</div><div class="row-secondary num">${esc(entry.hash)} · ${esc(fmtDateTime(entry.revised_at || entry.added_at))}</div></div><span class="badge badge-export">Current</span></div>${(entry.history || []).slice().reverse().map((h) => `<div class="timeline-item"><div class="timeline-icon">${ICONS.doc}</div><div><div class="row-primary">${esc(h.source_file || "Previous PDF")}</div><div class="row-secondary num">${esc(h.hash)} · Replaced ${esc(fmtDateTime(h.superseded_at))}</div></div><span class="badge badge-neutral">Archived</span></div>`).join("")}</div></div>`;
  }

  // ── 5. Activity Log ─────────────────────────────────────────────────────────
  function renderActivity(host) {
    const q = state.search.trim().toLowerCase();
    let list = state.data.activity || [];
    if (state.activityFilter !== "all") list = list.filter((a) => a.action === state.activityFilter);
    if (q) list = list.filter((a) => `${a.source_file} ${a.consumer_name} ${a.consumer_number} ${a.detail}`.toLowerCase().includes(q));

    const iconFor = (a) => ({ added: ICONS.plus, revised: ICONS.refresh, skipped: ICONS.skip, failed: ICONS.alert, deleted: ICONS.trash, reset: ICONS.trash, exported: ICONS.download, restored: ICONS.upload }[a] || ICONS.doc);
    const badgeFor = (a) => ({ added: "badge-export", revised: "badge-import", skipped: "badge-neutral", failed: "badge-danger", deleted: "badge-danger", reset: "badge-danger", exported: "badge-solar", restored: "badge-solar" }[a] || "badge-neutral");

    host.innerHTML = `
      <div class="page-header"><div><h1 class="page-title">Activity</h1><p class="page-subtitle">Audit trail of imports, skipped duplicates, revisions, and exports.</p></div></div>
      <div class="toolbar"><div class="filter-pills">${["all", "added", "revised", "skipped", "exported", "failed", "deleted"].map((f) => `<button type="button" class="filter-pill ${state.activityFilter === f ? "active" : ""}" data-af="${f}">${esc(f[0].toUpperCase() + f.slice(1))}</button>`).join("")}</div></div>
      <div class="card">
        ${!list.length ? `<div class="empty-state" style="padding:32px"><p>No matching events.</p></div>` : `
          <div class="timeline">
            ${list.map((a) => `
              <div class="timeline-item">
                <div class="timeline-icon ${esc(a.action)}">${iconFor(a.action)}</div>
                <div style="min-width:0"><div class="row-primary">${esc(a.source_file || a.action)}${a.consumer_name ? ` — ${esc(a.consumer_name)}` : ""}</div><div class="row-secondary">${esc(fmtDateTime(a.timestamp))}${a.detail ? ` · ${esc(a.detail)}` : ""}</div></div>
                <div style="display:flex;gap:8px;align-items:center">
                  <span class="badge ${badgeFor(a.action)}">${esc(a.action)}</span>
                  ${a.bill_key && state.data.bills.some((b) => b.key === a.bill_key) ? `<button class="btn btn-ghost btn-xs" data-open-act="${esc(a.bill_key)}" type="button">Open</button>` : ""}
                </div>
              </div>`).join("")}
          </div>`}
      </div>`;

    host.querySelectorAll("[data-af]").forEach((b) => b.addEventListener("click", () => { state.activityFilter = b.dataset.af; render(); }));
    host.querySelectorAll("[data-open-act]").forEach((b) => b.addEventListener("click", () => openBillDetail(b.dataset.openAct)));
  }

  // ── 6. Settings (Preferences / Data & Backup / Diagnostics) ─────────────────
  function renderSettings(host) {
    const d = state.data;
    const set = d.settings;
    const tab = state.settingsTab || "preferences";

    host.innerHTML = `
      <div class="page-header"><div><h1 class="page-title">Settings</h1><p class="page-subtitle">Workspace preferences, backups, and PDF calibration tools.</p></div></div>
      <div class="tabs">
        <button class="tab-btn ${tab === "preferences" ? "active" : ""}" data-stab="preferences" type="button">Preferences</button>
        <button class="tab-btn ${tab === "data" ? "active" : ""}" data-stab="data" type="button">Data &amp; Backup</button>
        <button class="tab-btn ${tab === "diagnostics" ? "active" : ""}" data-stab="diagnostics" type="button">Diagnostics</button>
      </div>
      <div id="settings-body"></div>`;

    host.querySelectorAll("[data-stab]").forEach((b) => b.addEventListener("click", () => { state.settingsTab = b.dataset.stab; render(); }));
    const body = host.querySelector("#settings-body");

    if (tab === "diagnostics") { renderDiagnostics(body); return; }

    if (tab === "data") {
      body.innerHTML = `
        <div class="card" style="margin-bottom:14px">
          <div class="card-header"><h3 class="card-title">Bill Database &amp; Backups</h3></div>
          <div class="setting-row"><div class="setting-info"><h4>Persistent Store</h4><p><code>${esc(d.storage.store_path)}</code> · ${d.stats.total_bills} bill(s) · ${esc(fmtBytes(d.storage.size_bytes))}</p></div><button class="btn btn-secondary btn-sm" id="btn-backup" type="button">${ICONS.download}<span>Backup JSON</span></button></div>
          <div class="setting-row"><div class="setting-info"><h4>Restore Backup</h4><p>Merge a <code>bills_store.json</code> backup from another PC without overwriting newer entries.</p></div><button class="btn btn-secondary btn-sm" id="btn-restore" type="button">${ICONS.upload}<span>Import Backup</span></button></div>
          <div class="setting-row"><div class="setting-info"><h4 style="color:var(--danger)">Reset Local Store</h4><p>Clears all extracted bills from the database. Original PDF files are never deleted.</p></div><button class="btn btn-danger-soft btn-sm" id="btn-reset" type="button">${ICONS.trash}<span>Reset Store</span></button></div>
        </div>
        <div class="card">
          <div class="card-header"><div><h3 class="card-title">Optional Default Excel Folder</h3><p class="card-sub">Only used if you turn off Save As prompts or click Save snapshot.</p></div><button class="btn btn-secondary btn-sm" id="btn-snapshot" type="button" ${!d.stats.total_bills ? "disabled" : ""}>${ICONS.folder}<span>Save snapshot</span></button></div>
          <div class="setting-row"><div class="setting-info"><h4>Auto-save snapshot after imports</h4><p>Keep an updated Excel file inside the folder below after each batch import.</p></div><label class="switch"><input type="checkbox" id="sw-auto-exp" ${set.auto_export_excel ? "checked" : ""} /><span class="slider"></span></label></div>
          <div class="setting-row" style="flex-direction:column;align-items:stretch;gap:8px"><label class="kv-label">Output folder path</label><div style="display:flex;gap:8px"><input class="text-input full" id="inp-out" value="${esc(set.output_dir)}" /><button class="btn btn-secondary btn-sm" id="btn-save-out" type="button">Save</button><button class="btn btn-ghost btn-sm" id="btn-open-out" type="button">Open</button></div></div>
        </div>`;

      body.querySelector("#btn-backup")?.addEventListener("click", () => saveUrlAs("/api/store/backup", stampName("bills_store_backup", "json"), { description: "JSON Backup", mime: "application/json", extensions: [".json"], pywebviewTypes: ["JSON Files (*.json)"] }));
      body.querySelector("#btn-restore")?.addEventListener("click", () => document.getElementById("file-picker-restore").click());
      body.querySelector("#btn-snapshot")?.addEventListener("click", () => runExcelExport({ forceFolder: true }));
      body.querySelector("#btn-open-out")?.addEventListener("click", () => api("/api/exports/open", { method: "POST", body: JSON.stringify({ folder: true }) }).catch((e) => toast(e.message, "error")));
      body.querySelector("#sw-auto-exp")?.addEventListener("change", async (e) => { const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ auto_export_excel: e.target.checked }) }); state.data.settings = r.settings; toast("Saved", "success"); });
      body.querySelector("#btn-save-out")?.addEventListener("click", async () => { const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ output_dir: body.querySelector("#inp-out").value }) }); state.data.settings = r.settings; toast("Folder saved", "success"); await loadBootstrap(true); });
      body.querySelector("#btn-reset")?.addEventListener("click", () => showConfirm({
        title: "Reset entire bill store?",
        message: `Remove all ${d.stats.total_bills} bills from bills_store.json? Your PDFs stay safe on disk.`,
        okLabel: "Reset Store",
        showBackupOption: true,
        onConfirm: async () => {
          const backup_first = document.getElementById("confirm-backup-check").checked;
          const res = await api("/api/store/reset", { method: "POST", body: JSON.stringify({ backup_first }) });
          toast(res.backup_path ? "Store reset (backup saved)." : "Store reset.", "success");
          await loadBootstrap(true);
        },
      }));
      return;
    }

    // Preferences + About
    body.innerHTML = `
      <div class="card" style="margin-bottom:14px">
        <div class="card-header"><h3 class="card-title">Preferences</h3></div>
        <div class="setting-row"><div class="setting-info"><h4>Appearance</h4><p>Light, Dark, or follow system theme.</p></div><div class="segmented">${["system", "light", "dark"].map((t) => `<button type="button" data-theme-opt="${t}" class="${set.theme === t ? "active" : ""}">${esc(t[0].toUpperCase() + t.slice(1))}</button>`).join("")}</div></div>
        <div class="setting-row"><div class="setting-info"><h4>Ask where to save files</h4><p>Open a Save As dialog for every Excel export, JSON backup, and debug PDF.</p></div><label class="switch"><input type="checkbox" id="sw-ask" ${set.ask_save_location !== false ? "checked" : ""} /><span class="slider"></span></label></div>
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">About</h3></div>
        <div class="kv-grid">
          <div class="kv-item"><span class="kv-label">Application</span><span class="kv-value">${esc(d.storage.app_name || "SolarGrid Bill Ops")}</span></div>
          <div class="kv-item"><span class="kv-label">Version</span><span class="kv-value num">v${esc(d.storage.version || "1.0.0")}</span></div>
          <div class="kv-item"><span class="kv-label">Platform</span><span class="kv-value">${esc(d.storage.platform || "—")}</span></div>
          <div class="kv-item"><span class="kv-label">Data Directory</span><span class="kv-value small"><code>${esc(d.storage.data_dir || d.storage.store_path)}</code></span></div>
        </div>
      </div>`;
    body.querySelectorAll("[data-theme-opt]").forEach((b) => b.addEventListener("click", async () => { const t = b.dataset.themeOpt; const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ theme: t }) }); state.data.settings = r.settings; applyTheme(t, true); render(); }));
    body.querySelector("#sw-ask")?.addEventListener("change", async (e) => { const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ ask_save_location: e.target.checked }) }); state.data.settings = r.settings; toast("Saved", "success"); });
  }

  function renderDiagnostics(host) {
    const d = state.data;
    const words = (state.diagWords?.words || []).filter((w) => !state.diagWordSearch || w.text.toLowerCase().includes(state.diagWordSearch.toLowerCase()));
    host.innerHTML = `
      <div class="grid-2-eq">
        <div class="card">
          <div class="card-header"><h3 class="card-title">PDF Box Overlay &amp; Word Inspector</h3></div>
          <p class="muted small" style="margin:0 0 12px">Use this whenever MSEDCL updates a bill layout to verify extraction boxes.</p>
          <div style="display:flex;flex-direction:column;gap:8px">
            <label class="kv-label">Select a PDF bill from your computer</label>
            <input type="file" id="diag-file-input" accept=".pdf" class="text-input" style="padding:6px 10px;height:auto" />
            <div style="display:flex;gap:8px;margin-top:6px;flex-wrap:wrap">
              <button class="btn btn-primary btn-sm" id="btn-diag-boxes" type="button">Save Debug PDF As...</button>
              <button class="btn btn-secondary btn-sm" id="btn-diag-w0" type="button">Words Page 0</button>
              <button class="btn btn-secondary btn-sm" id="btn-diag-w1" type="button">Page 1</button>
            </div>
          </div>
          ${state.diagResult ? `<div class="banner banner-success" style="margin:14px 0 0">${ICONS.check}<div class="banner-content"><div class="banner-title">Saved ${esc(state.diagResult.name)}</div></div></div>` : ""}
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Supported Templates</h3></div>
          <div class="check-list">
            ${d.templates.map((t) => `<div class="check-item ok"><div class="check-icon" style="color:var(--export)">${ICONS.check}</div><div><div class="check-title">${esc(t.name)}</div><div class="check-desc">Template <code>${esc(t.version)}</code> · ${t.pages} pages · Auto-detected</div></div></div>`).join("")}
          </div>
          <p class="small muted" style="margin:12px 0 0">Digital MSEDCL PDFs only (scanned image PDFs without embedded text are not supported).</p>
        </div>
      </div>

      ${state.diagWords ? `
        <div class="card card-flush">
          <div class="card-header"><div><h3 class="card-title">Word Coordinates — ${esc(state.diagWords.name)} (Page ${state.diagWords.page})</h3><p class="card-sub">${state.diagWords.word_count} words</p></div><input class="text-input" id="diag-word-filter" placeholder="Filter..." value="${esc(state.diagWordSearch)}" /></div>
          <div class="table-wrap" style="max-height:360px;overflow-y:auto"><table><thead><tr><th class="r">x0</th><th class="r">y0</th><th class="r">x1</th><th class="r">y1</th><th>Text</th></tr></thead><tbody>${words.slice(0, 400).map((w) => `<tr><td class="r num">${w.x0}</td><td class="r num">${w.y0}</td><td class="r num">${w.x1}</td><td class="r num">${w.y1}</td><td><code>${esc(w.text)}</code></td></tr>`).join("")}</tbody></table></div>
        </div>` : ""}`;

    const buildBody = async () => {
      const f = host.querySelector("#diag-file-input")?.files?.[0];
      if (!f) throw new Error("Choose a PDF file first.");
      return { name: f.name, content_base64: await fileToBase64(f) };
    };

    host.querySelector("#btn-diag-boxes")?.addEventListener("click", async () => {
      try {
        const f = host.querySelector("#diag-file-input")?.files?.[0];
        if (!f) throw new Error("Choose a PDF file first.");
        const stem = f.name.replace(/\.pdf$/i, "").replace(/[^a-zA-Z0-9\-_.]/g, "_");
        const suggested = `debug_boxes_${stem}.pdf`;
        const target = await pickSaveHandle(suggested, { description: "PDF Document", mime: "application/pdf", extensions: [".pdf"] });
        if (target.mode === "cancelled") return;
        toast("Generating debug PDF...", "info");
        const resp = await fetch("/api/debug/boxes-file", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(await buildBody()) });
        if (!resp.ok) { const e = await resp.json().catch(() => ({})); throw new Error(e.error || "Failed"); }
        const out = await writeWithTarget(target, await resp.blob(), target.filename || suggested, ["PDF Files (*.pdf)"]);
        if (out?.saved) { state.diagResult = { name: out.filename }; toast(`Saved ${out.filename}`, "success"); render(); }
      } catch (err) { toast(err.message, "error"); }
    });

    const loadW = async (page) => {
      try { state.diagWords = await api("/api/debug/words", { method: "POST", body: JSON.stringify({ ...(await buildBody()), page }) }); render(); }
      catch (err) { toast(err.message, "error"); }
    };
    host.querySelector("#btn-diag-w0")?.addEventListener("click", () => loadW(0));
    host.querySelector("#btn-diag-w1")?.addEventListener("click", () => loadW(1));
    host.querySelector("#diag-word-filter")?.addEventListener("input", (e) => {
      state.diagWordSearch = e.target.value;
      const pos = e.target.selectionStart;
      render();
      const inp = document.getElementById("diag-word-filter");
      if (inp) { inp.focus(); inp.setSelectionRange(pos, pos); }
    });
  }

  // ── Init ────────────────────────────────────────────────────────────────────
  function init() {
    document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => navigate(b.dataset.view)));
    document.getElementById("brand-home").addEventListener("click", () => navigate("dashboard"));
    document.getElementById("btn-import-fab").addEventListener("click", openImportModal);
    document.getElementById("btn-close-import").addEventListener("click", closeImportModal);
    document.getElementById("btn-browse-pdfs").addEventListener("click", (e) => { e.stopPropagation(); document.getElementById("file-picker-pdfs").click(); });
    document.getElementById("btn-browse-folder").addEventListener("click", (e) => { e.stopPropagation(); document.getElementById("file-picker-folder").click(); });
    document.getElementById("btn-export-top").addEventListener("click", () => runExcelExport());
    const palette = createCommandPalette({
      getItems: () => {
        const d = state.data;
        const out = [
          { group: "Actions", icon: ICONS.plus, title: "Import PDF Bills", subtitle: "Upload single or batch PDFs", hint: "I", run: () => openImportModal() },
          ...(d?.stats?.total_bills ? [{ group: "Actions", icon: ICONS.download, title: "Export Excel Workbook", subtitle: "Save formatted multi-sheet .xlsx", run: () => runExcelExport() }] : []),
          { group: "Actions", icon: isDarkTheme() ? ICONS.sun : ICONS.moon, title: `Switch to ${isDarkTheme() ? "Light" : "Dark"} Mode`, run: async () => { const next = isDarkTheme() ? "light" : "dark"; applyTheme(next, true); render(); try { const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ theme: next }) }); if (state.data) state.data.settings = r.settings; } catch {} } },
          { group: "Navigate", icon: ICONS.dashboard, title: "Overview", run: () => navigate("dashboard") },
          { group: "Navigate", icon: ICONS.users, title: "Customers", run: () => navigate("consumers") },
          { group: "Navigate", icon: ICONS.doc, title: "Bills", run: () => navigate("bills") },
          { group: "Navigate", icon: ICONS.activity, title: "Activity Log", run: () => navigate("activity") },
          { group: "Navigate", icon: ICONS.wrench, title: "Diagnostics & Templates", run: () => navigate("settings", { settingsTab: "diagnostics" }) },
          { group: "Navigate", icon: ICONS.settings, title: "Settings", run: () => navigate("settings", { settingsTab: "preferences" }) },
        ];
        if (d) {
          d.consumers.forEach((c) => out.push({
            group: "Customers",
            icon: ICONS.users,
            title: c.consumer_name,
            subtitle: `${c.consumer_number}${c.meter_no ? ` · ${c.meter_no}` : ""} · ${c.bill_count} bill(s)`,
            keywords: c.billing_unit,
            run: () => navigate("consumer_detail", { consumerNo: c.consumer_number }),
          }));
          d.bills.slice(0, 30).forEach((b) => out.push({
            group: "Bills",
            icon: ICONS.doc,
            title: `${b.consumer_name} — ${fmtMonth(b.bill_month)}`,
            subtitle: `#${b.bill_no} · ${b.amount?.is_credit ? `Credit ${fmtINR(b.amount.credit_balance, 0)}` : fmtINR(b.amount?.payable, 0)}`,
            run: () => openBillDetail(b.key),
          }));
        }
        return out;
      },
    });

    document.getElementById("btn-cmd-palette")?.addEventListener("click", () => palette.open());
    document.getElementById("btn-theme-toggle").addEventListener("click", async () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next, true);
      render();
      try { const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ theme: next }) }); if (state.data) state.data.settings = r.settings; } catch { }
    });
    window.addEventListener("resize", () => { syncNavIndicator(); syncTabIndicator(document.getElementById("main-content")); });
    document.getElementById("modal-dropzone").addEventListener("click", (e) => { if (!e.target.closest("button")) document.getElementById("file-picker-pdfs").click(); });
    document.getElementById("import-modal").addEventListener("click", (e) => { if (e.target.id === "import-modal") closeImportModal(); });
    document.getElementById("btn-confirm-cancel").addEventListener("click", closeConfirm);
    document.getElementById("confirm-modal").addEventListener("click", (e) => { if (e.target.id === "confirm-modal") closeConfirm(); });
    document.getElementById("btn-confirm-ok").addEventListener("click", async () => { const cb = state.confirmCallback; closeConfirm(); if (cb) try { await cb(); } catch (err) { toast(err.message, "error"); } });
    document.getElementById("file-picker-pdfs").addEventListener("change", (e) => { if (e.target.files?.length) uploadPdfFiles(e.target.files); e.target.value = ""; });
    document.getElementById("file-picker-folder").addEventListener("change", (e) => { if (e.target.files?.length) uploadPdfFiles(e.target.files); e.target.value = ""; });
    document.getElementById("file-picker-restore").addEventListener("change", async (e) => {
      const f = e.target.files?.[0]; e.target.value = ""; if (!f) return;
      try {
        const res = await api("/api/store/restore", { method: "POST", body: JSON.stringify({ mode: "merge", store: JSON.parse(await f.text()) }) });
        toast(`Merged: ${res.added} added, ${res.revised} revised, ${res.skipped} skipped`, "success");
        await loadBootstrap(true);
      } catch (err) { toast(`Restore failed: ${err.message}`, "error"); }
    });

    const searchInput = document.getElementById("global-search");
    searchInput.addEventListener("input", () => {
      state.search = searchInput.value;
      if (!["consumers", "bills", "activity"].includes(state.view) && state.search.trim()) navigate("consumers");
      else render();
    });

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); palette.toggle(); return; }
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) { e.preventDefault(); searchInput.focus(); }
      if (e.key === "Escape") { palette.close(); closeImportModal(); closeConfirm(); }
    });

    const overlay = document.getElementById("drop-overlay");
    let dragCounter = 0;
    window.addEventListener("dragenter", (e) => { if (!Array.from(e.dataTransfer?.types || []).includes("Files")) return; dragCounter++; overlay.classList.add("show"); });
    window.addEventListener("dragover", (e) => { if (Array.from(e.dataTransfer?.types || []).includes("Files")) e.preventDefault(); });
    window.addEventListener("dragleave", () => { dragCounter = Math.max(0, dragCounter - 1); if (dragCounter === 0) overlay.classList.remove("show"); });
    window.addEventListener("drop", (e) => { if (!e.dataTransfer?.files?.length) return; e.preventDefault(); dragCounter = 0; overlay.classList.remove("show"); uploadPdfFiles(e.dataTransfer.files); });

    if (window.matchMedia) window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if ((state.data?.settings?.theme || "system") === "system") applyTheme("system"); });
    loadBootstrap();
  }

  init();
})();
