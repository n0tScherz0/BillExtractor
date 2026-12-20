// Tree-shaken Apache ECharts + KPI Sparklines + Solar Energy Flow Diagram
import * as echarts from "echarts/core";
import { BarChart, LineChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { ICONS } from "./icons.js";

echarts.use([
  BarChart,
  LineChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  CanvasRenderer,
]);

const activeInstances = new Map();
let resizeObserver = null;

function ensureObserver() {
  if (resizeObserver || typeof ResizeObserver === "undefined") return resizeObserver;
  resizeObserver = new ResizeObserver((entries) => {
    for (const entry of entries) {
      const inst = activeInstances.get(entry.target);
      if (inst && !inst.isDisposed()) inst.resize();
    }
  });
  return resizeObserver;
}

export function disposeChartsIn(root) {
  for (const [el, inst] of Array.from(activeInstances.entries())) {
    if (!root || root.contains(el) || !document.body.contains(el)) {
      try { resizeObserver?.unobserve(el); } catch {}
      try { if (!inst.isDisposed()) inst.dispose(); } catch {}
      activeInstances.delete(el);
    }
  }
}

function makeGradient(hex, bottomAlpha = 0.08) {
  return new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: hex },
    { offset: 1, color: hexToRgba(hex, bottomAlpha) },
  ]);
}

function hexToRgba(hex, alpha) {
  const clean = hex.replace("#", "");
  if (clean.length !== 6) return hex;
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

/**
 * Mount an interactive gradient ECharts bar/line chart into `el`.
 * Returns the ECharts instance (supports PNG export via `exportChartPng`).
 */
export function mountEChart(el, { items, series, mode = "energy", isDark = false }) {
  if (!el || !items || !items.length) return null;

  const existing = activeInstances.get(el);
  if (existing && !existing.isDisposed()) {
    try { existing.dispose(); } catch {}
    activeInstances.delete(el);
  }

  const textMuted = isDark ? "#94A3B8" : "#64748B";
  const textMain = isDark ? "#F1F5F9" : "#0F172A";
  const gridLine = isDark ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.07)";
  const tipBg = isDark ? "rgba(15,23,42,0.96)" : "rgba(15,23,42,0.95)";

  const labels = items.map((d) => d.label);
  const showZoom = items.length > 12;

  const ecSeries = series.map((s) => {
    const data = items.map((d) => Number(d[s.key] || 0));
    if (s.type === "line") {
      return {
        name: s.label,
        type: "line",
        smooth: 0.38,
        symbol: "circle",
        symbolSize: 7,
        showSymbol: items.length <= 18,
        lineStyle: { width: 2.5, color: s.color },
        itemStyle: { color: s.color, borderColor: isDark ? "#0F172A" : "#FFFFFF", borderWidth: 2 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: hexToRgba(s.color, isDark ? 0.28 : 0.22) },
            { offset: 1, color: hexToRgba(s.color, 0.0) },
          ]),
        },
        data,
      };
    }
    return {
      name: s.label,
      type: "bar",
      barMaxWidth: 32,
      barGap: "18%",
      itemStyle: {
        color: makeGradient(s.color, isDark ? 0.45 : 0.62),
        borderRadius: [6, 6, 2, 2],
      },
      emphasis: {
        focus: "series",
        itemStyle: {
          shadowBlur: 12,
          shadowColor: hexToRgba(s.color, 0.38),
        },
      },
      data,
    };
  });

  const isCurrency = mode === "charges";
  const fmtVal = (v) =>
    isCurrency
      ? `₹${Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
      : `${Number(v).toLocaleString("en-IN")} kWh`;

  const chart = echarts.init(el, undefined, { renderer: "canvas" });
  chart.setOption({
    backgroundColor: "transparent",
    animationDuration: 520,
    animationEasing: "cubicOut",
    grid: {
      top: 18,
      left: 12,
      right: 16,
      bottom: showZoom ? 66 : 40,
      containLabel: true,
    },
    tooltip: {
      trigger: "axis",
      axisPointer: {
        type: "shadow",
        shadowStyle: {
          color: isDark ? "rgba(245,158,11,0.06)" : "rgba(15,23,42,0.04)",
        },
      },
      backgroundColor: tipBg,
      borderColor: "#334155",
      borderWidth: 1,
      padding: [10, 14],
      textStyle: { color: "#F8FAFC", fontSize: 12, fontFamily: "Inter Variable, Inter, sans-serif" },
      valueFormatter: (v) => fmtVal(v),
    },
    legend: {
      bottom: showZoom ? 32 : 4,
      left: 8,
      itemWidth: 10,
      itemHeight: 10,
      icon: "roundRect",
      textStyle: { color: textMuted, fontSize: 12, fontFamily: "Inter Variable, Inter, sans-serif" },
    },
    xAxis: {
      type: "category",
      data: labels,
      axisLine: { lineStyle: { color: gridLine } },
      axisTick: { show: false },
      axisLabel: { color: textMuted, fontSize: 11.5, margin: 10 },
    },
    yAxis: {
      type: "value",
      splitNumber: 4,
      splitLine: { lineStyle: { color: gridLine, type: "dashed" } },
      axisLabel: {
        color: textMuted,
        fontSize: 11,
        formatter: (v) =>
          isCurrency
            ? v >= 1000 ? `₹${(v / 1000).toFixed(v % 1000 === 0 ? 0 : 1)}k` : `₹${v}`
            : v >= 1000 ? `${(v / 1000).toFixed(v % 1000 === 0 ? 0 : 1)}k` : `${v}`,
      },
    },
    dataZoom: showZoom
      ? [
          {
            type: "slider",
            height: 18,
            bottom: 4,
            borderColor: "transparent",
            backgroundColor: isDark ? "rgba(148,163,184,0.08)" : "rgba(15,23,42,0.05)",
            fillerColor: "rgba(245,158,11,0.22)",
            handleStyle: { color: "#F59E0B" },
            textStyle: { color: textMain, fontSize: 10 },
          },
        ]
      : [],
    series: ecSeries,
  });

  activeInstances.set(el, chart);
  ensureObserver()?.observe(el);
  return chart;
}

export function exportChartAsPng(el, isDark = false) {
  const inst = activeInstances.get(el);
  if (!inst || inst.isDisposed()) return null;
  const dataUrl = inst.getDataURL({
    type: "png",
    pixelRatio: 2,
    backgroundColor: isDark ? "#0F172A" : "#FFFFFF",
  });
  return dataUrl;
}

/**
 * Tiny crisp inline SVG sparkline for Overview KPI cards.
 */
export function renderSparkline(values, color = "#F59E0B") {
  const nums = (values || []).map((v) => Number(v || 0));
  if (nums.length < 2) return "";
  const W = 96, H = 28, pad = 3;
  const min = Math.min(...nums);
  const max = Math.max(...nums);
  const span = max - min || 1;
  const pts = nums.map((v, i) => {
    const x = pad + (i / (nums.length - 1)) * (W - pad * 2);
    const y = H - pad - ((v - min) / span) * (H - pad * 2);
    return [x, y];
  });
  const lineD = pts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const areaD = `${lineD} L${pts[pts.length - 1][0].toFixed(1)},${H} L${pts[0][0].toFixed(1)},${H} Z`;
  const gradId = `sg-${Math.random().toString(36).slice(2, 8)}`;
  const last = pts[pts.length - 1];
  return `
    <svg class="sparkline" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">
      <defs>
        <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${color}" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="${color}" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <path d="${areaD}" fill="url(#${gradId})"/>
      <path d="${lineD}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="2.8" fill="${color}"/>
    </svg>`;
}

/**
 * Clean visual Solar Energy Flow diagram for Customer Detail & Bill Detail.
 * Solar Generated → Used at Site / Exported to Grid → Offset % → Balance.
 */
export function renderSolarFlowDiagram({ gen, exp, imp, offsetPct, amountLabel, isCredit }) {
  const g = Number(gen || 0);
  const e = Number(exp || 0);
  const im = Number(imp || 0);
  if (g <= 0 && e <= 0) return "";
  const selfUsed = Math.max(0, g - e);
  const fmt = (n) => Math.round(n).toLocaleString("en-IN");
  const pct = offsetPct != null ? `${offsetPct.toFixed(1)}%` : im > 0 && e > 0 ? `${((e / im) * 100).toFixed(0)}%` : "—";

  return `
    <div class="solar-flow">
      <div class="flow-node flow-gen">
        <div class="flow-icon">${ICONS.sun}</div>
        <div>
          <div class="flow-label">Solar Generated</div>
          <div class="flow-val num">${fmt(g)} <span>kWh</span></div>
          ${selfUsed > 0 ? `<div class="flow-sub num">~${fmt(selfUsed)} kWh used on site</div>` : ""}
        </div>
      </div>

      <div class="flow-connector" aria-hidden="true">
        <div class="flow-line"></div>
        <span class="flow-pill">${e > 0 ? `${fmt(e)} exported` : "Net metered"}</span>
      </div>

      <div class="flow-node flow-grid">
        <div class="flow-icon">${ICONS.importDown}</div>
        <div>
          <div class="flow-label">Grid Exchange</div>
          <div class="flow-val num">${fmt(im)} <span>kWh imported</span></div>
          <div class="flow-sub num">${e > 0 ? `${fmt(e)} kWh exported to grid` : "No export recorded"}</div>
        </div>
      </div>

      <div class="flow-connector" aria-hidden="true">
        <div class="flow-line emerald"></div>
        <span class="flow-pill emerald">${pct} offset</span>
      </div>

      <div class="flow-node ${isCredit ? "flow-credit" : "flow-bill"}">
        <div class="flow-icon">${isCredit ? ICONS.exportUp : ICONS.zap}</div>
        <div>
          <div class="flow-label">${isCredit ? "Net Credit Balance" : "Net Payable"}</div>
          <div class="flow-val num">${amountLabel}</div>
          <div class="flow-sub">${isCredit ? "Zero bill due — rolls forward" : "Current billing cycle"}</div>
        </div>
      </div>
    </div>`;
}
