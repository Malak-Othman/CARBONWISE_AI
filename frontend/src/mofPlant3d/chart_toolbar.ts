// Reusable Standard Chart Toolbar & Fullscreen Manager for all Plotly charts
import Plotly from "plotly.js-dist-min";

export const CHART_SPECS = [
  { id: "mof-chart-isotherm", title: "CO₂ Adsorption Isotherm" },
  { id: "mof-chart-breakthrough", title: "Breakthrough Curve (Cout / Cin vs Time)" },
  { id: "mof-chart-conc", title: "CO₂ Concentration vs Time" },
  { id: "mof-chart-loading", title: "Adsorption Loading vs Time" },
  { id: "mof-chart-status", title: "Dual-Column Saturation Cycle" },
  { id: "mof-chart-captured", title: "Cumulative CO₂ Captured & Recovered" },
] as const;

export type ChartId = (typeof CHART_SPECS)[number]["id"];

export const DEFAULT_Y_RANGES: Partial<Record<ChartId, [number, number]>> = {
  "mof-chart-breakthrough": [0, 1.05],
  "mof-chart-status": [0, 105],
};

interface PlotlyElement extends HTMLElement {
  data?: unknown[];
  _fullLayout?: {
    xaxis?: { range?: [number, number] };
    yaxis?: { range?: [number, number] };
  };
}

export function zoomPlot(plotEl: HTMLElement | null, factor: number) {
  if (!plotEl) return;
  const pEl = plotEl as PlotlyElement;
  const layout = pEl._fullLayout;
  if (!layout || !layout.xaxis || !layout.yaxis) return;

  const xr = layout.xaxis.range;
  const yr = layout.yaxis.range;
  if (!xr || !yr) return;

  const xMid = (Number(xr[0]) + Number(xr[1])) / 2;
  const xHalf = ((Number(xr[1]) - Number(xr[0])) / 2) * factor;
  const yMid = (Number(yr[0]) + Number(yr[1])) / 2;
  const yHalf = ((Number(yr[1]) - Number(yr[0])) / 2) * factor;

  void Plotly.relayout(plotEl, {
    "xaxis.autorange": false,
    "yaxis.autorange": false,
    "xaxis.range": [xMid - xHalf, xMid + xHalf],
    "yaxis.range": [yMid - yHalf, yMid + yHalf],
  });
}

export function setPlotDragMode(plotEl: HTMLElement | null, mode: "zoom" | "pan") {
  if (!plotEl) return;
  void Plotly.relayout(plotEl, { dragmode: mode });
}

export function autoscalePlot(plotEl: HTMLElement | null) {
  if (!plotEl) return;
  void Plotly.relayout(plotEl, {
    "xaxis.autorange": true,
    "yaxis.autorange": true,
  });
}

export function resetPlot(plotEl: HTMLElement | null, chartId: ChartId) {
  if (!plotEl) return;
  const defY = DEFAULT_Y_RANGES[chartId];
  const update: Record<string, unknown> = { "xaxis.autorange": true };
  if (defY) {
    update["yaxis.autorange"] = false;
    update["yaxis.range"] = [...defY];
  } else {
    update["yaxis.autorange"] = true;
  }
  void Plotly.relayout(plotEl, update);
}

export function downloadPlotImage(plotEl: HTMLElement | null, chartId: ChartId) {
  if (!plotEl) return;
  void Plotly.downloadImage(plotEl, {
    format: "png",
    width: 1400,
    height: 800,
    scale: 2,
    filename: chartId,
  });
}

export function resizePlot(plotEl: HTMLElement | null) {
  if (!plotEl) return;
  const pEl = plotEl as PlotlyElement;
  if (pEl.data) {
    void Plotly.Plots.resize(plotEl);
  }
}

export function resizeAllCharts() {
  CHART_SPECS.forEach((spec) => {
    const el = document.getElementById(spec.id);
    resizePlot(el);
  });
}
