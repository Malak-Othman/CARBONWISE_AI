import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";
import Plotly from "plotly.js-dist-min";
import { FactoryScene } from "./factory_scene";
import { ColumnScene } from "./column_scene";
import {
  CHART_SPECS,
  autoscalePlot,
  downloadPlotImage,
  resetPlot,
  resizeAllCharts,
  resizePlot,
  setPlotDragMode,
  zoomPlot,
  type ChartId,
} from "./chart_toolbar";
import type {
  IsothermResponse,
  MOFProfileData,
  ProcessSnapshot,
  SelectedEquipmentInfo,
  SimConfigData,
} from "./types";
import "./mofPlant3d.css";

type SimulatorTab = "factory" | "column" | "charts" | "mofs" | "settings";

const THEME_STORAGE_KEY = "mof_sim_theme";
const API_BASE = "/api/mof-simulator";
const PLOT_CONFIG = { responsive: true, displayModeBar: false };

interface EquationItem {
  name: string;
  latex: string;
  desc: string;
  params: string[];
  where: string;
}

const EQUATION_CATEGORIES: Array<{ category: string; items: EquationItem[] }> = [
  {
    category: "Adsorption Isotherm",
    items: [
      {
        name: "Single-Site Langmuir Adsorption Isotherm",
        latex: String.raw`q^*(P_{\mathrm{CO_2}}, T) = \frac{q_{\max}\, b(T)\, P_{\mathrm{CO_2}}}{1 + b(T)\, P_{\mathrm{CO_2}}}`,
        desc: "Equilibrium CO₂ loading on energetically homogeneous monolayer sites at local partial pressure and temperature.",
        params: [
          "q*: Equilibrium CO₂ uptake [mmol/g = mol/kg]",
          "q_max: Maximum monolayer capacity [mmol/g]",
          "b(T): Temperature-dependent affinity constant [bar⁻¹]",
          "P_CO2: Local CO₂ partial pressure [bar]",
        ],
        where: "models/langmuir.py → langmuir_uptake(), fixed_bed_model.py, regeneration.py",
      },
      {
        name: "van 't Hoff Temperature Dependence of Affinity",
        latex: String.raw`b(T) = b_{\mathrm{ref}} \exp\!\left[\frac{\Delta H_{\mathrm{ads}}}{R}\left(\frac{1}{T} - \frac{1}{T_{\mathrm{ref}}}\right)\right]`,
        desc: "Models exothermic physisorption: higher temperatures reduce b(T), shifting equilibrium downward during TSA regeneration.",
        params: [
          "b_ref: Reference Langmuir constant at T_ref [bar⁻¹]",
          "ΔH_ads: Exothermic heat of adsorption magnitude [J/mol]",
          "R: Universal gas constant = 8.31446 J/(mol·K)",
          "T, T_ref: Operating and reference temperatures [K]",
        ],
        where: "models/langmuir.py → langmuir_b_at_temperature()",
      },
    ],
  },
  {
    category: "Adsorption Kinetics",
    items: [
      {
        name: "Linear Driving Force (LDF) Mass-Transfer Rate",
        latex: String.raw`\frac{dq}{dt} = k_{\mathrm{LDF}}\,(q^* - q), \qquad q_{n+1} = q^* - (q^* - q_n)\,e^{-k_{\mathrm{LDF}}\Delta t}`,
        desc: "Solid-phase adsorption/desorption rate integrated analytically over each substep for unconditional numerical stability.",
        params: [
          "q_n, q_{n+1}: Current and updated solid loading [mmol/g = mol/kg]",
          "k_LDF: Lumped mass-transfer kinetic coefficient [s⁻¹]",
          "Δt: Integration substep [s]",
        ],
        where: "models/adsorption_kinetics.py → ldf_step()",
      },
    ],
  },
  {
    category: "Fixed-Bed Dynamic Model",
    items: [
      {
        name: "1D Finite-Volume Axial Gas & Solid Mass Balance",
        latex: String.raw`n_{\mathrm{gas},i}^{n+1} = n_{\mathrm{gas},i}^{n} + Q_{\mathrm{act}}\,(C_{i-1} - C_i)\,\Delta t_{\mathrm{sub}} - \Delta q_i\,m_{\mathrm{cell}}`,
        desc: "Upwind axial advection coupled with solid-phase uptake in N finite-volume cells, bounded by gas availability in each cell.",
        params: [
          "C_i: Gas-phase CO₂ molar concentration in cell i [mol/m³]",
          "Q_act: Actual volumetric flow rate at column (T, P) [m³/s]",
          "m_cell: Adsorbent mass per cell = M_ads / N [kg]",
          "n_gas,i: Interstitial CO₂ moles in cell i [mol]",
        ],
        where: "models/fixed_bed_model.py → FixedBedColumnModel.step_adsorption()",
      },
      {
        name: "CFL Substep Stability & Interstitial Velocity",
        latex: String.raw`v_{\mathrm{int}} = \frac{Q_{\mathrm{act}}}{A\,\varepsilon}, \qquad \frac{v_{\mathrm{int}}\,\Delta t_{\mathrm{sub}}}{\Delta z} \le 0.45`,
        desc: "Ensures upwind advection remains numerically stable and mass-conserving regardless of flow rate or bed geometry.",
        params: [
          "A: Column cross-sectional area = π(D/2)² [m²]",
          "ε: Packed bed void porosity [-]",
          "Δz: Axial cell length = L / N [m]",
        ],
        where: "models/fixed_bed_model.py → FixedBedColumnModel.step_adsorption()",
      },
    ],
  },
  {
    category: "Mass Balance",
    items: [
      {
        name: "Facility-Wide CO₂ Mass Balance Closure",
        latex: String.raw`\mathrm{Closure\,(\%)} = \frac{m_{\mathrm{treated,out}} + m_{\mathrm{recovered}} + m_{\mathrm{regen,loss}} + m_{\mathrm{inv}}}{m_{\mathrm{CO_2,in}} + m_{\mathrm{inv},0}} \times 100`,
        desc: "Verifies conservation of CO₂ mass across feed, treated stack, column inventories, recovered product, and purge losses.",
        params: [
          "m_CO2,in: Cumulative CO₂ entering columns [kg]",
          "m_treated,out: Cumulative CO₂ leaving treated stack [kg]",
          "m_recovered: Cumulative CO₂ recovered to storage tank [kg]",
          "m_inv: Current CO₂ inventory in Columns A & B [kg]",
        ],
        where: "models/mass_balance.py → compute_mass_balance()",
      },
    ],
  },
  {
    category: "Capture Performance",
    items: [
      {
        name: "Instantaneous Capture Efficiency & Operating Bed Saturation",
        latex: String.raw`\eta_{\mathrm{cap}} = \frac{F_{\mathrm{in}} - F_{\mathrm{out}}}{F_{\mathrm{in}}} \times 100, \qquad S_{\mathrm{bed}} = \frac{\bar{q}}{q^*(P_{\mathrm{in}}, T_{\mathrm{in}})} \times 100`,
        desc: "Measures instantaneous CO₂ removal and bed saturation relative to the equilibrium capacity at pretreated feed conditions.",
        params: [
          "F_in, F_out: Inlet and outlet CO₂ molar/concentration flows",
          "q̄: Mean solid loading across all axial cells [mmol/g]",
          "q*(P_in, T_in): Feed-condition equilibrium uptake [mmol/g]",
        ],
        where: "models/mass_balance.py, models/fixed_bed_model.py, simulation/column_controller.py",
      },
    ],
  },
  {
    category: "Regeneration and Desorption",
    items: [
      {
        name: "TSA Thermal Ramp, Desorption Constraint & Purge Recovery",
        latex: String.raw`T_{n+1} = T_{\mathrm{target}} - (T_{\mathrm{target}} - T_n)\,e^{-\Delta t/\tau}, \qquad \Delta n_{\mathrm{rec}} = \eta_{\mathrm{purge}}\,\Delta n_{\mathrm{des}}`,
        desc: "First-order heating/cooling thermal ramp paired with desorption-only LDF release (q_next = min(q, q_LDF)) and purge recovery.",
        params: [
          "T_target: Target regeneration or cooling temperature [K]",
          "τ: Thermal time constant = duration / 3.5 [s]",
          "η_purge: Purge recovery fraction (default 0.92 [-])",
          "Δn_des: Desorbed CO₂ moles [mol]",
        ],
        where: "models/regeneration.py → step_tsa_regeneration(), step_tsa_cooling()",
      },
    ],
  },
  {
    category: "3D Visualization Relationships (Visual Coupling Only)",
    items: [
      {
        name: "Adsorption Front Position & 3D Pellet/Tank Coupling",
        latex: String.raw`z_{\mathrm{front}} = \frac{\mathrm{count}\!\left(q_i \ge 0.5\,q^*_{\mathrm{inlet}}\right)}{N_{\mathrm{nodes}}}, \qquad c_{\mathrm{pellet},i} = \mathrm{lerp}\!\left(c_{\mathrm{fresh}},\, c_{\mathrm{sat}},\, \frac{q_i}{q^*_{\mathrm{inlet}}}\right)`,
        desc: "Visual coupling only: drives the yellow front ring, axial MOF pellet color gradient in Detailed Column View, and tank fill height in Factory Overview.",
        params: [
          "z_front: Normalized axial front position [0.0 – 1.0]",
          "c_pellet,i: Interpolated 3D RGB color of pellet layer i",
        ],
        where: "models/fixed_bed_model.py, mofPlant3d/column_scene.ts, mofPlant3d/factory_scene.ts",
      },
    ],
  },
];

function KatexFormula({ latex }: { latex: string }) {
  const html = katex.renderToString(latex, { displayMode: true, throwOnError: false });
  return <div className="eq-formula" dangerouslySetInnerHTML={{ __html: html }} />;
}

export default function MofPlant3DWorkspace() {
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    return localStorage.getItem(THEME_STORAGE_KEY) === "dark" ? "dark" : "light";
  });
  const [activeView, setActiveView] = useState<SimulatorTab>("factory");
  const [telemetryCollapsed, setTelemetryCollapsed] = useState<boolean>(() =>
    typeof window !== "undefined" ? window.innerHeight < 920 : true,
  );
  const [wsStatus, setWsStatus] = useState<"Connected" | "Connecting..." | "Reconnecting...">("Connecting...");
  const [snapshot, setSnapshot] = useState<ProcessSnapshot | null>(null);
  const [selectedEquipment, setSelectedEquipment] = useState<SelectedEquipmentInfo | null>(null);
  const [selectedColumnKey, setSelectedColumnKey] = useState<"A" | "B">("A");
  const [focusMode, setFocusMode] = useState<"both" | "A" | "B">("both");
  const [cutawayEnabled, setCutawayEnabled] = useState(true);

  const [mofs, setMofs] = useState<Record<string, MOFProfileData>>({});
  const [selectedMofId, setSelectedMofId] = useState<string>("calf_20");
  const [speedMultiplier, setSpeedMultiplier] = useState<string>("5");

  // Custom MOF form state
  const [cmName, setCmName] = useState("");
  const [cmQmax, setCmQmax] = useState("3.5");
  const [cmB, setCmB] = useState("4.2");
  const [cmKldf, setCmKldf] = useState("0.05");
  const [cmDh, setCmDh] = useState("32.0");
  const [cmTmax, setCmTmax] = useState("180");
  const [cmBet, setCmBet] = useState("");
  const [customMofMsg, setCustomMofMsg] = useState<string | null>(null);

  // Settings form state
  const [settingsForm, setSettingsForm] = useState<SimConfigData>({
    flow_rate_nm3_h: 1200,
    co2_mole_fraction: 0.15,
    inlet_temp_C: 140,
    inlet_pressure_bar: 1.2,
    outlet_temp_C: 35,
    bed_length_m: 1.6,
    bed_diameter_m: 0.7,
    adsorbent_mass_kg: 240,
    regeneration_temp_C: 120,
    regeneration_duration_s: 200,
    saturation_switch_pct: 82,
    breakthrough_threshold_ratio: 0.1,
    speed_multiplier: 5,
    selected_mof_id: "calf_20",
  });
  const [settingsMsg, setSettingsMsg] = useState<{ text: string; error: boolean } | null>(null);

  // Chart toolbar state
  const [dragModes, setDragModes] = useState<Record<string, "zoom" | "pan">>({});
  const [fullscreenChart, setFullscreenChart] = useState<ChartId | null>(null);

  // Refs for viewport sizing, Three.js scenes, and caching
  const rootRef = useRef<HTMLDivElement | null>(null);
  const factoryCanvasRef = useRef<HTMLDivElement | null>(null);
  const columnCanvasRef = useRef<HTMLDivElement | null>(null);
  const factorySceneRef = useRef<FactoryScene | null>(null);
  const columnSceneRef = useRef<ColumnScene | null>(null);
  const snapshotRef = useRef<ProcessSnapshot | null>(null);
  const activeViewRef = useRef<SimulatorTab>(activeView);
  const themeRef = useRef(theme);
  const isothermCacheRef = useRef<{ key: string | null; data: IsothermResponse | null }>({
    key: null,
    data: null,
  });

  activeViewRef.current = activeView;
  themeRef.current = theme;

  const getPlotLayoutBase = useCallback(() => {
    const isLight = themeRef.current === "light";
    return {
      uirevision: "persistent",
      paper_bgcolor: isLight ? "#ffffff" : "#111827",
      plot_bgcolor: isLight ? "#f8fafc" : "#0b1120",
      font: { color: isLight ? "#0f172a" : "#e2e8f0", size: 11 },
      margin: { t: 14, r: 16, b: 48, l: 54 },
      hovermode: "x unified",
      legend: {
        orientation: "h",
        y: -0.22,
        x: 0,
        itemclick: "toggle",
        itemdoubleclick: "toggleothers",
      },
      xaxis: { gridcolor: isLight ? "#e2e8f0" : "#1e293b", zerolinecolor: isLight ? "#cbd5e1" : "#334155" },
      yaxis: { gridcolor: isLight ? "#e2e8f0" : "#1e293b", zerolinecolor: isLight ? "#cbd5e1" : "#334155" },
    };
  }, []);

  const updateIsothermChart = useCallback(async (s: ProcessSnapshot) => {
    const plotEl = document.getElementById("mof-chart-isotherm");
    if (!plotEl) return;
    const isoKey = `${s.selected_mof_id}|${s.pretreated_temp_C}|${s.pretreated_pressure_bar}|${s.pretreated_co2_mol_pct}`;
    if (isoKey !== isothermCacheRef.current.key || !isothermCacheRef.current.data) {
      try {
        const res = await fetch(`${API_BASE}/isotherm/${encodeURIComponent(s.selected_mof_id)}?temp_C=${s.pretreated_temp_C}`);
        if (!res.ok) return;
        isothermCacheRef.current.data = (await res.json()) as IsothermResponse;
        isothermCacheRef.current.key = isoKey;
      } catch {
        return;
      }
    }
    const d = isothermCacheRef.current.data;
    if (!d) return;
    const traces: Array<Record<string, unknown>> = [
      {
        x: d.curve.pressure_bar,
        y: d.curve.uptake_mmol_g,
        mode: "lines",
        name: `Langmuir (${d.temp_C}°C Op.)`,
        line: { color: "#0ea5e9", width: 2.5 },
        hovertemplate: "P: %{x:.3f} bar<br>q*: %{y:.3f} mmol/g<extra>Langmuir (Op. T)</extra>",
      },
      {
        x: [d.p_op_bar],
        y: [d.q_op_mmol_g],
        mode: "markers",
        name: "Operating Point",
        marker: { color: "#f59e0b", size: 10, symbol: "diamond" },
        hovertemplate: "P_op: %{x:.3f} bar<br>q*_op: %{y:.3f} mmol/g<extra>Operating Point</extra>",
      },
    ];
    if (d.curve_ref_298K?.pressure_bar?.length) {
      traces.push({
        x: d.curve_ref_298K.pressure_bar,
        y: d.curve_ref_298K.uptake_mmol_g,
        mode: "lines",
        name: "Langmuir Fit (298 K)",
        line: { color: "#22c55e", width: 2, dash: "dash" },
        hovertemplate: "P: %{x:.3f} bar<br>q*_298K: %{y:.3f} mmol/g<extra>Langmuir Fit (298 K)</extra>",
      });
    }
    if (d.experimental_pressures_bar?.length) {
      traces.push({
        x: d.experimental_pressures_bar,
        y: d.experimental_uptakes_mmol_g,
        mode: "markers",
        name: "Anchor Data (298 K)",
        marker: { color: "#ef4444", size: 7 },
        hovertemplate: "P: %{x:.3f} bar<br>q_ref: %{y:.3f} mmol/g<extra>Anchor (298 K)</extra>",
      });
    }
    const plotLayoutBase = getPlotLayoutBase();
    void Plotly.react(
      plotEl,
      traces,
      {
        ...plotLayoutBase,
        hovermode: "closest",
        xaxis: { ...plotLayoutBase.xaxis, title: "CO₂ Partial Pressure [bar]" },
        yaxis: { ...plotLayoutBase.yaxis, title: "Uptake q [mmol/g]" },
      },
      PLOT_CONFIG,
    );
  }, [getPlotLayoutBase]);

  const updateCharts = useCallback((s: ProcessSnapshot) => {
    const h = s.history;
    const t = h?.time_s || [];
    const plotLayoutBase = getPlotLayoutBase();

    void updateIsothermChart(s);

    const elBt = document.getElementById("mof-chart-breakthrough");
    if (elBt) {
      void Plotly.react(
        elBt,
        [{
          x: t,
          y: h?.cout_cin || [],
          mode: "lines",
          name: "Cout / Cin",
          line: { color: "#ef4444", width: 2 },
          hovertemplate: "t=%{x:.1f} s | Cout/Cin=%{y:.4f}<extra>Cout/Cin</extra>",
        }],
        {
          ...plotLayoutBase,
          xaxis: { ...plotLayoutBase.xaxis, title: "Time [s]" },
          yaxis: { ...plotLayoutBase.yaxis, title: "Cout / Cin [-]", range: [0, 1.05] },
        },
        PLOT_CONFIG,
      );
    }

    const elConc = document.getElementById("mof-chart-conc");
    if (elConc) {
      void Plotly.react(
        elConc,
        [
          { x: t, y: h?.inlet_co2_pct || [], mode: "lines", name: "Inlet CO₂ [mol%]", line: { color: "#f59e0b", width: 2 }, hovertemplate: "%{y:.3f} mol%<extra>Inlet CO₂</extra>" },
          { x: t, y: h?.outlet_co2_pct || [], mode: "lines", name: "Outlet CO₂ [mol%]", line: { color: "#3b82f6", width: 2 }, hovertemplate: "%{y:.3f} mol%<extra>Outlet CO₂</extra>" },
        ],
        {
          ...plotLayoutBase,
          xaxis: { ...plotLayoutBase.xaxis, title: "Time [s]" },
          yaxis: { ...plotLayoutBase.yaxis, title: "CO₂ [mol%]" },
        },
        PLOT_CONFIG,
      );
    }

    const elLoad = document.getElementById("mof-chart-loading");
    if (elLoad) {
      void Plotly.react(
        elLoad,
        [
          { x: t, y: h?.col_a_q || [], mode: "lines", name: "Column A [mmol/g]", line: { color: "#22c55e", width: 2 }, hovertemplate: "%{y:.4f} mmol/g<extra>Column A</extra>" },
          { x: t, y: h?.col_b_q || [], mode: "lines", name: "Column B [mmol/g]", line: { color: "#a855f7", width: 2 }, hovertemplate: "%{y:.4f} mmol/g<extra>Column B</extra>" },
        ],
        {
          ...plotLayoutBase,
          xaxis: { ...plotLayoutBase.xaxis, title: "Time [s]" },
          yaxis: { ...plotLayoutBase.yaxis, title: "Mean q [mmol/g]" },
        },
        PLOT_CONFIG,
      );
    }

    const elStatus = document.getElementById("mof-chart-status");
    if (elStatus) {
      void Plotly.react(
        elStatus,
        [
          { x: t, y: h?.col_a_sat || [], mode: "lines", name: "Col A Sat [%]", line: { color: "#22c55e", width: 2 }, hovertemplate: "%{y:.2f}%<extra>Column A</extra>" },
          { x: t, y: h?.col_b_sat || [], mode: "lines", name: "Col B Sat [%]", line: { color: "#06b6d4", width: 2 }, hovertemplate: "%{y:.2f}%<extra>Column B</extra>" },
        ],
        {
          ...plotLayoutBase,
          xaxis: { ...plotLayoutBase.xaxis, title: "Time [s]" },
          yaxis: { ...plotLayoutBase.yaxis, title: "Saturation [%]", range: [0, 105] },
        },
        PLOT_CONFIG,
      );
    }

    const elCap = document.getElementById("mof-chart-captured");
    if (elCap) {
      void Plotly.react(
        elCap,
        [
          { x: t, y: h?.total_captured_kg || [], mode: "lines", name: "Adsorbed (Net) [kg]", line: { color: "#0ea5e9", width: 2 }, hovertemplate: "%{y:.2f} kg<extra>Adsorbed</extra>" },
          { x: t, y: h?.total_recovered_kg || [], mode: "lines", name: "Recovered to Tank [kg]", line: { color: "#ef4444", width: 2 }, hovertemplate: "%{y:.2f} kg<extra>Recovered</extra>" },
        ],
        {
          ...plotLayoutBase,
          xaxis: { ...plotLayoutBase.xaxis, title: "Time [s]" },
          yaxis: { ...plotLayoutBase.yaxis, title: "CO₂ Mass [kg]" },
        },
        PLOT_CONFIG,
      );
    }
  }, [getPlotLayoutBase, updateIsothermChart]);

  const applySnapshot = useCallback((s: ProcessSnapshot) => {
    snapshotRef.current = s;
    setSnapshot(s);
    setSelectedMofId(s.selected_mof_id);
    setSpeedMultiplier(String(s.speed_multiplier));
    factorySceneRef.current?.updateState(s);
    columnSceneRef.current?.updateState(s);
    if (activeViewRef.current === "charts") {
      updateCharts(s);
    }
  }, [updateCharts]);

  const loadMOFs = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/mofs`);
      if (!res.ok) return;
      const data = (await res.json()) as { mofs: Record<string, MOFProfileData>; selected_mof_id: string };
      setMofs(data.mofs || {});
      if (data.selected_mof_id) setSelectedMofId(data.selected_mof_id);
    } catch {
      // Ignore transient load error
    }
  }, []);

  const loadConfig = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/config`);
      if (!res.ok) return;
      const cfg = (await res.json()) as SimConfigData;
      setSettingsForm(cfg);
      setSpeedMultiplier(String(cfg.speed_multiplier));
    } catch {
      // Ignore transient load error
    }
  }, []);

  // Initialize Three.js scenes, initial state fetch, and WebSocket connection
  useEffect(() => {
    if (!factoryCanvasRef.current || !columnCanvasRef.current) return;

    const fScene = new FactoryScene(factoryCanvasRef.current, (eq) => {
      setSelectedEquipment(eq);
    });
    const cScene = new ColumnScene(columnCanvasRef.current, (colKey) => {
      setSelectedColumnKey(colKey);
    });
    fScene.setTheme(themeRef.current);
    cScene.setTheme(themeRef.current);

    factorySceneRef.current = fScene;
    columnSceneRef.current = cScene;

    let disposed = false;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;

    const connectWS = () => {
      if (disposed) return;
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const socket = new WebSocket(`${proto}://${window.location.host}${API_BASE}/ws`);
      ws = socket;

      socket.onopen = () => {
        if (!disposed) setWsStatus("Connected");
      };
      socket.onmessage = (event) => {
        if (disposed) return;
        const data = JSON.parse(event.data) as ProcessSnapshot & { type?: string };
        if (data.type !== "pong") applySnapshot(data);
      };
      socket.onclose = () => {
        if (disposed) return;
        setWsStatus("Reconnecting...");
        reconnectTimer = window.setTimeout(connectWS, 1500);
      };
    };

    void (async () => {
      try {
        const res = await fetch(`${API_BASE}/state`);
        if (!disposed && res.ok) {
          const initial = (await res.json()) as ProcessSnapshot;
          applySnapshot(initial);
        }
      } catch {
        // Fallback to WS snapshot
      }
    })();

    void loadMOFs();
    void loadConfig();
    connectWS();

    return () => {
      disposed = true;
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        ws.close();
      }
      fScene.dispose();
      cScene.dispose();
      factorySceneRef.current = null;
      columnSceneRef.current = null;
    };
  }, [applySnapshot, loadConfig, loadMOFs]);

  // Keep Three.js canvases and Plotly charts synced as the flex 100vh shell resizes
  useLayoutEffect(() => {
    const syncSceneSizes = () => {
      window.requestAnimationFrame(() => {
        factorySceneRef.current?.resize();
        columnSceneRef.current?.resize();
        if (activeViewRef.current === "charts") resizeAllCharts();
      });
    };

    syncSceneSizes();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(syncSceneSizes) : null;
    if (ro && rootRef.current) {
      ro.observe(rootRef.current);
    }
    window.addEventListener("resize", syncSceneSizes);
    return () => {
      ro?.disconnect();
      window.removeEventListener("resize", syncSceneSizes);
    };
  }, []);

  // Sync theme changes to localStorage, Three.js scenes, and charts
  useEffect(() => {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
    factorySceneRef.current?.setTheme(theme);
    columnSceneRef.current?.setTheme(theme);
    if (snapshotRef.current && activeView === "charts") {
      updateCharts(snapshotRef.current);
    }
  }, [theme, activeView, updateCharts]);

  // Resize canvases or charts when switching tabs
  useEffect(() => {
    if (activeView === "factory") {
      setTimeout(() => factorySceneRef.current?.resize(), 20);
    } else if (activeView === "column") {
      setTimeout(() => columnSceneRef.current?.resize(), 20);
    } else if (activeView === "charts") {
      if (snapshotRef.current) updateCharts(snapshotRef.current);
      setTimeout(() => resizeAllCharts(), 30);
    }
  }, [activeView, updateCharts]);

  // Window resize for charts + Escape key to exit chart fullscreen
  useEffect(() => {
    const onResize = () => resizeAllCharts();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && fullscreenChart) {
        const el = document.getElementById(fullscreenChart);
        setFullscreenChart(null);
        setTimeout(() => resizePlot(el), 30);
      }
    };
    window.addEventListener("resize", onResize);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("resize", onResize);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [fullscreenChart]);

  async function sendControl(action: "start" | "pause" | "resume" | "reset" | "switch") {
    const res = await fetch(`${API_BASE}/control`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    });
    if (res.ok) {
      const data = (await res.json()) as { snapshot?: ProcessSnapshot };
      if (data.snapshot) applySnapshot(data.snapshot);
    }
  }

  async function handleSpeedChange(value: string) {
    setSpeedMultiplier(value);
    const res = await fetch(`${API_BASE}/parameters`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ speed_multiplier: parseFloat(value) }),
    });
    if (res.ok) {
      const data = (await res.json()) as { snapshot?: ProcessSnapshot };
      if (data.snapshot) applySnapshot(data.snapshot);
    }
  }

  async function handleSelectMof(mofId: string) {
    const res = await fetch(`${API_BASE}/parameters`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ selected_mof_id: mofId }),
    });
    if (res.ok) {
      const data = (await res.json()) as { snapshot?: ProcessSnapshot };
      if (data.snapshot) applySnapshot(data.snapshot);
    }
    await loadMOFs();
  }

  async function handleCustomMofSubmit(e: FormEvent) {
    e.preventDefault();
    setCustomMofMsg(null);
    const payload = {
      name: cmName,
      q_max_mmol_g: parseFloat(cmQmax),
      b_bar_inv: parseFloat(cmB),
      k_ldf_s_inv: parseFloat(cmKldf),
      delta_h_ads_kj_mol: parseFloat(cmDh),
      max_regeneration_temp_C: parseFloat(cmTmax),
      bet_surface_area_m2_g: cmBet ? parseFloat(cmBet) : null,
      select: true,
    };
    const res = await fetch(`${API_BASE}/mofs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = (await res.json()) as { error?: string; snapshot?: ProcessSnapshot };
    if (!res.ok) {
      setCustomMofMsg(`Error: ${data.error ?? "Failed to add MOF"}`);
    } else {
      setCustomMofMsg("Custom MOF added and selected.");
      setCmName("");
      if (data.snapshot) applySnapshot(data.snapshot);
      await loadMOFs();
    }
  }

  async function handleApplySettings() {
    setSettingsMsg(null);
    const payload = {
      flow_rate_nm3_h: settingsForm.flow_rate_nm3_h,
      co2_mole_fraction: settingsForm.co2_mole_fraction,
      inlet_temp_C: settingsForm.inlet_temp_C,
      inlet_pressure_bar: settingsForm.inlet_pressure_bar,
      outlet_temp_C: settingsForm.outlet_temp_C,
      bed_length_m: settingsForm.bed_length_m,
      bed_diameter_m: settingsForm.bed_diameter_m,
      adsorbent_mass_kg: settingsForm.adsorbent_mass_kg,
      regeneration_temp_C: settingsForm.regeneration_temp_C,
      regeneration_duration_s: settingsForm.regeneration_duration_s,
      saturation_switch_pct: settingsForm.saturation_switch_pct,
      breakthrough_threshold_ratio: settingsForm.breakthrough_threshold_ratio,
    };
    const res = await fetch(`${API_BASE}/parameters`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = (await res.json()) as { error?: string; snapshot?: ProcessSnapshot };
    if (!res.ok) {
      setSettingsMsg({ text: `Error: ${data.error ?? "Invalid parameters"}`, error: true });
    } else {
      setSettingsMsg({ text: "Parameters applied successfully.", error: false });
      if (data.snapshot) applySnapshot(data.snapshot);
    }
  }

  function renderInspectorRows(): Array<[string, string]> {
    if (!selectedEquipment || !snapshot) return [];
    const s = snapshot;
    if (selectedEquipment.id === "furnace") {
      return [
        ["Flow Rate", `${s.flue_flow_nm3_h} Nm³/h`],
        ["CO₂ / N₂ / H₂O", `${s.flue_co2_mol_pct}% / ${s.flue_n2_mol_pct}% / ${s.flue_h2o_mol_pct}%`],
        ["Exhaust Temp", `${s.flue_temp_C} °C`],
        ["Pressure", `${s.flue_pressure_bar} bar`],
      ];
    }
    if (selectedEquipment.id === "cooler" || selectedEquipment.id === "filter") {
      return [
        ["Outlet Temp", `${s.pretreated_temp_C} °C`],
        ["Outlet Pressure", `${s.pretreated_pressure_bar} bar`],
        ["H₂O Knocked Out", `${s.h2o_removed_kg_h} kg/h`],
        ["Dry-Basis CO₂", `${s.pretreated_co2_mol_pct} %`],
      ];
    }
    if (selectedEquipment.id === "column_a" || selectedEquipment.id === "column_b") {
      const col = selectedEquipment.id === "column_a" ? s.column_a : s.column_b;
      return [
        ["Operating Mode", col.mode],
        ["Saturation", `${col.saturation_pct} %`],
        ["Mean Loading", `${col.mean_q_mmol_g} mmol/g`],
        ["Temperature", `${col.temperature_C} °C`],
        ["Pressure", `${col.pressure_bar} bar`],
        ["CO₂ Inventory", `${col.co2_inventory_kg} kg`],
      ];
    }
    if (selectedEquipment.id === "storage_tank" || selectedEquipment.id === "compressor") {
      return [
        ["Tank Fill", `${s.storage_tank_fill_pct} %`],
        ["Total Recovered", `${s.co2_recovered_total_kg} kg`],
        ["Recovery Rate", `${s.co2_recovery_rate_kg_h} kg/h`],
        ["Compressor P", `${s.compressor_pressure_bar} bar`],
      ];
    }
    if (selectedEquipment.id === "treated_stack") {
      return [
        ["Outlet CO₂", `${s.treated_gas_co2_mol_pct} %`],
        ["Capture Efficiency", `${s.capture_efficiency_pct} %`],
      ];
    }
    return [];
  }

  const activeCol = snapshot
    ? snapshot.active_adsorption_column === "B"
      ? snapshot.column_b
      : snapshot.column_a
    : null;

  const inspectorRows = renderInspectorRows();

  return (
    <div ref={rootRef} className="mof-plant3d-root" data-theme={theme}>
      {/* TOP CONTROL BAR */}
      <header className="mof-topbar">
        <div className="brand">
          <h2>MOF-Based CO₂ Capture Digital Twin</h2>
          <span className="pill">{snapshot?.selected_mof_name ?? "CALF-20"}</span>
          <span
            className="pill"
            style={{
              color: wsStatus === "Connected" ? "#4ade80" : "#fbbf24",
              background: wsStatus === "Connected" ? "rgba(34,197,94,0.12)" : "rgba(245,158,11,0.14)",
            }}
          >
            {wsStatus}
          </span>
        </div>
        <div className="controls-bar">
          <button type="button" className="primary" onClick={() => void sendControl("start")}>▶ Start</button>
          <button type="button" onClick={() => void sendControl("pause")}>⏸ Pause</button>
          <button type="button" onClick={() => void sendControl("resume")}>⏯ Resume</button>
          <button type="button" className="danger" onClick={() => void sendControl("reset")}>↺ Reset</button>
          <button type="button" className="warn" onClick={() => void sendControl("switch")}>⇄ Switch Columns</button>
          <label style={{ fontSize: "0.78rem", color: "var(--mof-text-muted)", marginLeft: "4px" }}>
            Speed:
          </label>
          <select value={speedMultiplier} onChange={(e) => void handleSpeedChange(e.target.value)}>
            <option value="0.5">0.5x</option>
            <option value="1">1x</option>
            <option value="2">2x</option>
            <option value="5">5x</option>
            <option value="10">10x</option>
            <option value="15">15x</option>
            <option value="20">20x</option>
          </select>
          <span style={{ fontSize: "0.81rem", marginLeft: "6px" }}>
            t = <strong>{(snapshot?.sim_time_s ?? 0).toFixed(1)} s</strong> | Cycle{" "}
            <strong>{snapshot?.cycle_count ?? 1}</strong>
          </span>
        </div>
      </header>

      {/* HORIZONTAL NAVIGATION BAR */}
      <nav className="topnav" aria-label="MOF 3D simulator tabs">
        <div className="nav-tabs">
          <button
            type="button"
            className={`nav-btn${activeView === "factory" ? " active" : ""}`}
            onClick={() => setActiveView("factory")}
          >
            <span>🏭</span>
            <span>Factory Overview (3D)</span>
          </button>
          <button
            type="button"
            className={`nav-btn${activeView === "column" ? " active" : ""}`}
            onClick={() => setActiveView("column")}
          >
            <span>🔬</span>
            <span>Detailed Column View (3D)</span>
          </button>
          <button
            type="button"
            className={`nav-btn${activeView === "charts" ? " active" : ""}`}
            onClick={() => setActiveView("charts")}
          >
            <span>📊</span>
            <span>Live Data &amp; Charts</span>
          </button>
          <button
            type="button"
            className={`nav-btn${activeView === "mofs" ? " active" : ""}`}
            onClick={() => setActiveView("mofs")}
          >
            <span>🧪</span>
            <span>MOF Selection &amp; Data</span>
          </button>
          <button
            type="button"
            className={`nav-btn${activeView === "settings" ? " active" : ""}`}
            onClick={() => setActiveView("settings")}
          >
            <span>⚙</span>
            <span>Simulation Settings</span>
          </button>
        </div>
        <div className="nav-user">
          <button
            type="button"
            title="Toggle Dark / Light Mode"
            onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
          >
            {theme === "light" ? "🌙 Dark Mode" : "☀ Light Mode"}
          </button>
        </div>
      </nav>

      {snapshot?.warnings && snapshot.warnings.length > 0 && (
        <div className="warning-banner" role="status">
          ⚠ {snapshot.warnings.join(" | ")}
        </div>
      )}

      <main className="content">
        {/* VIEW A: FACTORY OVERVIEW */}
        <section className={`view-pane view-pane--3d${activeView === "factory" ? " active" : ""}`}>
          <div ref={factoryCanvasRef} className="canvas-wrap" />
          <div className="overlay-box legend-box">
            <div className="legend-box__header">
              <strong>Process Stream Legend</strong>
              <button
                type="button"
                className="legend-reset-btn"
                onClick={() => factorySceneRef.current?.resetCamera()}
              >
                Reset Camera
              </button>
            </div>
            <div className="legend-items-grid">
              <div className="legend-item"><span className="dot" style={{ background: "#477faf" }} /> Flue Gas Inlet</div>
              <div className="legend-item"><span className="dot" style={{ background: "#315ee8" }} /> Clean Gas Stack</div>
              <div className="legend-item"><span className="dot" style={{ background: "#16856e" }} /> CO₂ Recovery</div>
              <div className="legend-item"><span className="dot" style={{ background: "#f97316" }} /> TSA Regen Heat</div>
              <div className="legend-item"><span className="dot" style={{ background: "#22c55e" }} /> Adsorption</div>
              <div className="legend-item"><span className="dot" style={{ background: "#06b6d4" }} /> Cooling</div>
            </div>
          </div>
          <div className="overlay-box inspector-box">
            <strong>{selectedEquipment?.name ?? "Click any 3D unit to inspect"}</strong>
            <div style={{ color: "var(--mof-text-muted)", margin: "4px 0 8px" }}>
              {selectedEquipment?.role ?? "Interactive facility digital twin"}
            </div>
            <div>
              {inspectorRows.map(([k, v]) => (
                <div className="kpi-row" key={k}>
                  <span>{k}</span>
                  <span className="kpi-val">{v}</span>
                </div>
              ))}
            </div>
            {(selectedEquipment?.id === "column_a" || selectedEquipment?.id === "column_b") && (
              <button
                type="button"
                className="primary"
                style={{ marginTop: "8px", width: "100%" }}
                onClick={() => {
                  const target = selectedEquipment.id === "column_b" ? "B" : "A";
                  setFocusMode(target);
                  setSelectedColumnKey(target);
                  columnSceneRef.current?.setFocusMode(target);
                  setActiveView("column");
                }}
              >
                Open Detailed Column View
              </button>
            )}
          </div>
        </section>

        {/* VIEW B: DETAILED DUAL-COLUMN VIEW */}
        <section className={`view-pane view-pane--3d${activeView === "column" ? " active" : ""}`}>
          <div ref={columnCanvasRef} className="canvas-wrap" />
          <div className="col-toolbar">
            <label>Camera:</label>
            <button
              type="button"
              className={focusMode === "both" ? "primary" : ""}
              onClick={() => {
                setFocusMode("both");
                columnSceneRef.current?.setFocusMode("both");
              }}
            >
              Both (Sync)
            </button>
            <button
              type="button"
              className={focusMode === "A" ? "primary" : ""}
              onClick={() => {
                setFocusMode("A");
                setSelectedColumnKey("A");
                columnSceneRef.current?.setFocusMode("A");
              }}
            >
              Column A
            </button>
            <button
              type="button"
              className={focusMode === "B" ? "primary" : ""}
              onClick={() => {
                setFocusMode("B");
                setSelectedColumnKey("B");
                columnSceneRef.current?.setFocusMode("B");
              }}
            >
              Column B
            </button>
            <button
              type="button"
              onClick={() => {
                const next = columnSceneRef.current?.toggleCutaway();
                if (typeof next === "boolean") setCutawayEnabled(next);
              }}
            >
              {cutawayEnabled ? "Toggle Cutaway (On)" : "Toggle Cutaway (Off)"}
            </button>
            <button type="button" onClick={() => columnSceneRef.current?.resetCamera()}>
              Reset Camera
            </button>
            {snapshot && (
              <span style={{ marginLeft: "8px", fontSize: "0.79rem" }}>
                <strong style={{ color: selectedColumnKey === "A" ? "var(--mof-accent)" : "inherit" }}>Col A:</strong>{" "}
                <span className={`badge badge-${snapshot.column_a.mode}`}>{snapshot.column_a.mode}</span>{" "}
                {snapshot.column_a.saturation_pct}% ({snapshot.column_a.temperature_C}°C) &nbsp;|&nbsp;{" "}
                <strong style={{ color: selectedColumnKey === "B" ? "var(--mof-accent)" : "inherit" }}>Col B:</strong>{" "}
                <span className={`badge badge-${snapshot.column_b.mode}`}>{snapshot.column_b.mode}</span>{" "}
                {snapshot.column_b.saturation_pct}% ({snapshot.column_b.temperature_C}°C)
              </span>
            )}
          </div>
          <div className="overlay-box legend-box">
            <strong>Cutaway &amp; Molecular Legend</strong>
            <div className="legend-item"><span className="dot" style={{ background: "#ef4444" }} /> CO₂ Molecule / Saturated MOF</div>
            <div className="legend-item"><span className="dot" style={{ background: "#3b82f6" }} /> N₂ Carrier Gas</div>
            <div className="legend-item"><span className="dot" style={{ background: "#22d3ee" }} /> H₂O Trace Vapor</div>
            <div className="legend-item"><span className="dot" style={{ background: "#0ea5e9" }} /> Fresh / Regenerated MOF Pellet</div>
          </div>
        </section>

        {/* LIVE DATA & CHARTS */}
        <section className={`view-pane view-pane--scroll${activeView === "charts" ? " active" : ""}`}>
          <div className="charts-grid">
            {CHART_SPECS.map((spec) => {
              const isFs = fullscreenChart === spec.id;
              const currentDrag = dragModes[spec.id] ?? "zoom";
              return (
                <div className={`chart-card${isFs ? " fullscreen" : ""}`} key={spec.id}>
                  <div className="chart-toolbar">
                    <span className="chart-title-label">{spec.title}</span>
                    <div className="chart-tools">
                      <button
                        type="button"
                        className="tool-btn"
                        title="Zoom In"
                        onClick={() => zoomPlot(document.getElementById(spec.id), 0.72)}
                      >
                        ＋
                      </button>
                      <button
                        type="button"
                        className="tool-btn"
                        title="Zoom Out"
                        onClick={() => zoomPlot(document.getElementById(spec.id), 1.38)}
                      >
                        －
                      </button>
                      <button
                        type="button"
                        className={`tool-btn${currentDrag === "zoom" ? " active-tool" : ""}`}
                        title="Box Zoom"
                        onClick={() => {
                          setDragModes((prev) => ({ ...prev, [spec.id]: "zoom" }));
                          setPlotDragMode(document.getElementById(spec.id), "zoom");
                        }}
                      >
                        ⬚
                      </button>
                      <button
                        type="button"
                        className={`tool-btn${currentDrag === "pan" ? " active-tool" : ""}`}
                        title="Pan"
                        onClick={() => {
                          setDragModes((prev) => ({ ...prev, [spec.id]: "pan" }));
                          setPlotDragMode(document.getElementById(spec.id), "pan");
                        }}
                      >
                        ✋
                      </button>
                      <button
                        type="button"
                        className="tool-btn"
                        title="Autoscale"
                        onClick={() => autoscalePlot(document.getElementById(spec.id))}
                      >
                        ⤢
                      </button>
                      <button
                        type="button"
                        className="tool-btn"
                        title="Reset Axes"
                        onClick={() => resetPlot(document.getElementById(spec.id), spec.id)}
                      >
                        ↺
                      </button>
                      <button
                        type="button"
                        className="tool-btn"
                        title="Download PNG"
                        onClick={() => downloadPlotImage(document.getElementById(spec.id), spec.id)}
                      >
                        📷
                      </button>
                      <button
                        type="button"
                        className={`tool-btn${isFs ? " active-tool" : ""}`}
                        title="Fullscreen"
                        onClick={() => {
                          const el = document.getElementById(spec.id);
                          setFullscreenChart((curr) => (curr === spec.id ? null : spec.id));
                          setTimeout(() => resizePlot(el), 30);
                        }}
                      >
                        {isFs ? "✕ Exit Fullscreen" : "⛶"}
                      </button>
                    </div>
                  </div>
                  <div id={spec.id} className="chart-plot" />
                </div>
              );
            })}
          </div>
        </section>

        {/* MOF SELECTION & DATA */}
        <section className={`view-pane view-pane--scroll${activeView === "mofs" ? " active" : ""}`}>
          <div className="panel-pad">
            <div>
              <h2>MOF Material Profiles &amp; Provenance</h2>
              <p style={{ color: "var(--mof-text-muted)", fontSize: "0.84rem", marginTop: "4px", lineHeight: 1.5 }}>
                <strong>Validation Status:</strong> <code>CONDITIONAL PASS — Mathematically validated under implemented assumptions</code>.
                <br />
                Mathematical mass conservation (100.0% CO₂ closure) and dual-column cycle logic are verified; however, this educational prototype is{" "}
                <strong>not experimentally validated at packed-bed industrial scale or industrially certified</strong>. Isotherms use{" "}
                <code>representative_anchor</code> points and kinetic/pellet parameters (<code>k_LDF</code>, pellet density, heat capacity, thermal limits) are{" "}
                <code>illustrative_assumption</code> values.
              </p>
            </div>

            <div className="mof-cards">
              {Object.values(mofs).map((mof) => {
                const isSelected = mof.id === selectedMofId;
                return (
                  <div className={`mof-card${isSelected ? " selected" : ""}`} key={mof.id}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <strong>{mof.name}</strong>
                      <span className="prov-tag">{mof.data_type}</span>
                    </div>
                    <div style={{ color: "var(--mof-text-muted)", fontSize: "0.75rem" }}>{mof.chemical_formula}</div>
                    <div className="kpi-row"><span>Langmuir q_max / b</span><span className="kpi-val">{mof.q_max_mmol_g} mmol/g | {mof.b_bar_inv} bar⁻¹</span></div>
                    <div className="kpi-row"><span>Fit Provenance</span><span className="kpi-val">{mof.langmuir_provenance}</span></div>
                    <div className="kpi-row"><span>Fit R² / RMSE</span><span className="kpi-val">{mof.langmuir_fit_r2 ?? "N/A"} | {mof.langmuir_fit_rmse ?? "N/A"}</span></div>
                    <div className="kpi-row"><span>BET Area ({mof.bet_status})</span><span className="kpi-val">{mof.bet_surface_area_m2_g ?? "Missing"} m²/g</span></div>
                    <div className="kpi-row"><span>Pore Vol ({mof.pore_volume_status})</span><span className="kpi-val">{mof.pore_volume_cm3_g ?? "Missing"} cm³/g</span></div>
                    <div className="kpi-row"><span>Max Regen Temp (Illustrative)</span><span className="kpi-val">{(mof.max_regeneration_temp_K - 273.15).toFixed(0)} °C</span></div>
                    <div className="kpi-row"><span>Kinetic k_LDF (Illustrative)</span><span className="kpi-val">{mof.k_ldf_s_inv} s⁻¹</span></div>
                    <button
                      type="button"
                      className={isSelected ? "primary" : ""}
                      onClick={() => void handleSelectMof(mof.id)}
                    >
                      {isSelected ? "✓ Active Material" : "Select Material"}
                    </button>
                  </div>
                );
              })}
            </div>

            <div className="kpi-card">
              <h3>Add Custom / User-Entered MOF Profile</h3>
              <form className="form-grid" onSubmit={(e) => void handleCustomMofSubmit(e)}>
                <div className="field"><label>MOF Name</label><input type="text" required placeholder="e.g., ZIF-8 (Custom)" value={cmName} onChange={(e) => setCmName(e.target.value)} /></div>
                <div className="field"><label>q_max [mmol/g]</label><input type="number" step="0.01" required value={cmQmax} onChange={(e) => setCmQmax(e.target.value)} /></div>
                <div className="field"><label>Langmuir b [bar⁻¹]</label><input type="number" step="0.01" required value={cmB} onChange={(e) => setCmB(e.target.value)} /></div>
                <div className="field"><label>k_LDF [s⁻¹]</label><input type="number" step="0.001" value={cmKldf} onChange={(e) => setCmKldf(e.target.value)} /></div>
                <div className="field"><label>ΔH_ads [kJ/mol]</label><input type="number" step="0.5" value={cmDh} onChange={(e) => setCmDh(e.target.value)} /></div>
                <div className="field"><label>Max Regen Temp [°C]</label><input type="number" step="1" value={cmTmax} onChange={(e) => setCmTmax(e.target.value)} /></div>
                <div className="field"><label>BET Surface Area [m²/g]</label><input type="number" step="1" placeholder="Optional" value={cmBet} onChange={(e) => setCmBet(e.target.value)} /></div>
                <div className="field" style={{ justifyContent: "flex-end" }}>
                  <button type="submit" className="primary">Add &amp; Select MOF</button>
                </div>
              </form>
              {customMofMsg && <p style={{ marginTop: "8px", fontSize: "0.8rem" }}>{customMofMsg}</p>}
            </div>

            <div className="section-box">
              <h2>Scientific Data Sources &amp; References</h2>
              <p style={{ color: "var(--mof-text-muted)", fontSize: "0.83rem" }}>
                Traceable literature sources for every MOF profile loaded in the simulator. Parameters without a verified primary source are explicitly labeled as unavailable or illustrative assumptions.
              </p>
              <div className="ref-grid">
                {Object.values(mofs).map((mof) => {
                  const ref = mof.reference_details || {};
                  const isUser = mof.data_type === "user_entered";
                  return (
                    <div className="ref-card" key={`ref-${mof.id}`}>
                      {isUser ? (
                        <>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                            <strong>{mof.name}</strong>
                            <span className="prov-tag">Manually Entered</span>
                          </div>
                          <div><strong>Source:</strong> User-entered parameters (no external peer-reviewed DOI verified).</div>
                          <div><strong>Parameters:</strong> q_max, b, k_LDF, ΔH_ads, and thermal limits provided manually.</div>
                        </>
                      ) : (
                        <>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                            <strong>{mof.name}</strong>
                            <span className="prov-tag">{mof.data_type.toUpperCase()}</span>
                          </div>
                          <div><strong>Paper Title:</strong> {ref.title || "Not specified"}</div>
                          <div><strong>Authors:</strong> {ref.authors || "Not specified"} ({ref.year || "N/A"})</div>
                          <div><strong>Journal:</strong> {ref.journal || mof.source_citation}</div>
                          <div><strong>Database / Indexing:</strong> {ref.database || "Peer-reviewed literature"}</div>
                          <div>
                            <strong>DOI / Link:</strong>{" "}
                            <a
                              href={ref.doi_url || `https://doi.org/${mof.source_doi}`}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              {mof.source_doi}
                            </a>
                          </div>
                          <div><strong>Parameters Obtained:</strong> {ref.parameters_obtained || "Isotherm & structural properties"}</div>
                          <div style={{ color: "#fcd34d" }}>
                            <strong>Assumed / Unavailable:</strong> {ref.assumed_or_unavailable || "Kinetic & pellet parameters are illustrative assumptions."}
                          </div>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="section-box">
              <h2>Mathematical Models &amp; Governing Equations</h2>
              <p style={{ color: "var(--mof-text-muted)", fontSize: "0.83rem" }}>
                All equations below are extracted directly from the active Python solver and 3D state coupling. Unmodeled phenomena (e.g., non-isothermal adsorption heat waves, competitive H₂O/N₂ co-adsorption, radial gradients) are excluded.
              </p>
              {EQUATION_CATEGORIES.map((cat) => (
                <div key={cat.category}>
                  <div className="eq-category-title">{cat.category}</div>
                  <div className="eq-grid" style={{ marginTop: "10px", marginBottom: "14px" }}>
                    {cat.items.map((eq) => (
                      <div className="eq-card" key={eq.name}>
                        <strong>{eq.name}</strong>
                        <KatexFormula latex={eq.latex} />
                        <div>{eq.desc}</div>
                        <ul className="eq-params">
                          {eq.params.map((p) => (
                            <li key={p}>{p}</li>
                          ))}
                        </ul>
                        <div className="eq-source">
                          Implemented in: <code>{eq.where}</code>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* SIMULATION SETTINGS */}
        <section className={`view-pane view-pane--scroll${activeView === "settings" ? " active" : ""}`}>
          <div className="panel-pad">
            <h2>Operating Conditions &amp; Design Parameters</h2>
            <form className="form-grid" onSubmit={(e) => { e.preventDefault(); void handleApplySettings(); }}>
              <div className="field"><label>Flue Gas Flow Rate [Nm³/h]</label><input type="number" step="50" value={settingsForm.flow_rate_nm3_h} onChange={(e) => setSettingsForm({ ...settingsForm, flow_rate_nm3_h: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Inlet CO₂ Mole Fraction [0.01 - 0.95]</label><input type="number" step="0.01" value={settingsForm.co2_mole_fraction} onChange={(e) => setSettingsForm({ ...settingsForm, co2_mole_fraction: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Raw Flue Gas Temp [°C]</label><input type="number" step="5" value={settingsForm.inlet_temp_C} onChange={(e) => setSettingsForm({ ...settingsForm, inlet_temp_C: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Operating Pressure [bar]</label><input type="number" step="0.05" value={settingsForm.inlet_pressure_bar} onChange={(e) => setSettingsForm({ ...settingsForm, inlet_pressure_bar: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Pretreatment Outlet Temp [°C]</label><input type="number" step="1" value={settingsForm.outlet_temp_C} onChange={(e) => setSettingsForm({ ...settingsForm, outlet_temp_C: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Bed Length [m]</label><input type="number" step="0.1" value={settingsForm.bed_length_m} onChange={(e) => setSettingsForm({ ...settingsForm, bed_length_m: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Bed Diameter [m]</label><input type="number" step="0.1" value={settingsForm.bed_diameter_m} onChange={(e) => setSettingsForm({ ...settingsForm, bed_diameter_m: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Adsorbent Mass per Column [kg]</label><input type="number" step="50" value={settingsForm.adsorbent_mass_kg} onChange={(e) => setSettingsForm({ ...settingsForm, adsorbent_mass_kg: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>TSA Regeneration Temp [°C]</label><input type="number" step="5" value={settingsForm.regeneration_temp_C} onChange={(e) => setSettingsForm({ ...settingsForm, regeneration_temp_C: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>TSA Regeneration Duration [s]</label><input type="number" step="10" value={settingsForm.regeneration_duration_s} onChange={(e) => setSettingsForm({ ...settingsForm, regeneration_duration_s: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Auto-Switch Saturation [%]</label><input type="number" step="1" value={settingsForm.saturation_switch_pct} onChange={(e) => setSettingsForm({ ...settingsForm, saturation_switch_pct: parseFloat(e.target.value) })} /></div>
              <div className="field"><label>Breakthrough Threshold (Cout/Cin)</label><input type="number" step="0.01" value={settingsForm.breakthrough_threshold_ratio} onChange={(e) => setSettingsForm({ ...settingsForm, breakthrough_threshold_ratio: parseFloat(e.target.value) })} /></div>
            </form>
            <div>
              <button type="button" className="primary" onClick={() => void handleApplySettings()}>
                Apply Operating Parameters
              </button>
              {settingsMsg && (
                <span style={{ marginLeft: "12px", fontSize: "0.82rem", color: settingsMsg.error ? "#f87171" : "#4ade80" }}>
                  {settingsMsg.text}
                </span>
              )}
            </div>
          </div>
        </section>
      </main>

      {/* EXPANDED COLLAPSIBLE ENGINEERING TELEMETRY WORKSPACE */}
      <section className={`telemetry-dock${telemetryCollapsed ? " collapsed" : ""}`}>
        <div className="telemetry-header">
          <div className="telemetry-summary">
            <strong>Live Telemetry</strong>
            <span className="telemetry-chip">
              Col A: {snapshot?.column_a.mode ?? "Adsorption"} ({snapshot?.column_a.saturation_pct ?? 0}%)
            </span>
            <span className="telemetry-chip">
              Col B: {snapshot?.column_b.mode ?? "Standby"} ({snapshot?.column_b.saturation_pct ?? 0}%)
            </span>
            <span className="telemetry-chip">
              Capture: {snapshot?.capture_efficiency_pct ?? 0}%
            </span>
            <span className="telemetry-chip">
              Recovered: {snapshot?.co2_recovered_total_kg ?? 0} kg
            </span>
            <span className="telemetry-chip">
              Mass Bal: {snapshot?.mass_balance_closure_pct ?? 100}%
            </span>
          </div>
          <button
            type="button"
            style={{ padding: "3px 10px", fontSize: "0.74rem", flexShrink: 0 }}
            onClick={() => {
              setTelemetryCollapsed((prev) => !prev);
              setTimeout(() => {
                factorySceneRef.current?.resize();
                columnSceneRef.current?.resize();
                resizeAllCharts();
              }, 50);
            }}
          >
            {telemetryCollapsed ? "▲ Expand Panel" : "▼ Collapse Panel"}
          </button>
        </div>
        <div className="telemetry-body">
          <div className="kpi-card">
            <h3>Dual-Column Operating Status</h3>
            <div className="kpi-row">
              <span>
                Column A{" "}
                <small style={{ color: "var(--mof-text-muted)" }}>
                  {snapshot
                    ? snapshot.column_a.mode === "Adsorption"
                      ? "(Active Feed)"
                      : snapshot.column_a.ready_for_adsorption
                        ? "(Ready)"
                        : "(Not Ready)"
                    : "(Active Feed)"}
                </small>
              </span>
              <span className={`badge badge-${snapshot?.column_a.mode ?? "Adsorption"}`}>
                {snapshot?.column_a.mode ?? "Adsorption"}
              </span>
            </div>
            <div className="kpi-row">
              <span>Sat / T / P / Out CO₂</span>
              <span className="kpi-val">
                {snapshot
                  ? `${snapshot.column_a.saturation_pct}% | ${snapshot.column_a.temperature_C} °C | ${snapshot.column_a.pressure_bar} bar | ${snapshot.column_a.co2_outlet_mol_pct}%`
                  : "0.0% | 35.0 °C | 1.15 bar | 0.0%"}
              </span>
            </div>
            <div className="kpi-row">
              <span>Ads / Des / Inv (kg)</span>
              <span className="kpi-val">
                {snapshot
                  ? `${snapshot.column_a.co2_adsorbed_cum_kg} / ${snapshot.column_a.co2_desorbed_cum_kg} / ${snapshot.column_a.co2_inventory_kg} kg`
                  : "0.0 / 0.0 / 0.0 kg"}
              </span>
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{ width: `${Math.min(100, snapshot?.column_a.saturation_pct ?? 0)}%` }}
              />
            </div>

            <div className="kpi-row">
              <span>
                Column B{" "}
                <small style={{ color: "var(--mof-text-muted)" }}>
                  {snapshot
                    ? snapshot.column_b.mode === "Adsorption"
                      ? "(Active Feed)"
                      : snapshot.column_b.ready_for_adsorption
                        ? "(Ready)"
                        : "(Not Ready)"
                    : "(Ready)"}
                </small>
              </span>
              <span className={`badge badge-${snapshot?.column_b.mode ?? "Standby"}`}>
                {snapshot?.column_b.mode ?? "Standby"}
              </span>
            </div>
            <div className="kpi-row">
              <span>Sat / T / P / Out CO₂</span>
              <span className="kpi-val">
                {snapshot
                  ? `${snapshot.column_b.saturation_pct}% | ${snapshot.column_b.temperature_C} °C | ${snapshot.column_b.pressure_bar} bar | ${snapshot.column_b.co2_outlet_mol_pct}%`
                  : "0.0% | 35.0 °C | 1.15 bar | 0.0%"}
              </span>
            </div>
            <div className="kpi-row">
              <span>Ads / Des / Inv (kg)</span>
              <span className="kpi-val">
                {snapshot
                  ? `${snapshot.column_b.co2_adsorbed_cum_kg} / ${snapshot.column_b.co2_desorbed_cum_kg} / ${snapshot.column_b.co2_inventory_kg} kg`
                  : "0.0 / 0.0 / 0.0 kg"}
              </span>
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, snapshot?.column_b.saturation_pct ?? 0)}%`,
                  background: "var(--mof-cyan)",
                }}
              />
            </div>
          </div>

          <div className="kpi-card">
            <h3>Adsorption &amp; Breakthrough Performance</h3>
            <div className="kpi-row"><span>Pretreated Inlet CO₂</span><span className="kpi-val">{snapshot?.pretreated_co2_mol_pct ?? 15.6} %</span></div>
            <div className="kpi-row"><span>Treated Outlet CO₂</span><span className="kpi-val">{snapshot?.treated_gas_co2_mol_pct ?? 0.0} %</span></div>
            <div className="kpi-row"><span>Active Bed Mean Uptake</span><span className="kpi-val">{activeCol?.mean_q_mmol_g ?? 0.0} mmol/g</span></div>
            <div className="kpi-row"><span>Instantaneous Capture Efficiency</span><span className="kpi-val">{snapshot?.capture_efficiency_pct ?? 0.0} %</span></div>
            <div className="kpi-row">
              <span>Breakthrough Time (Cout/Cin ≥ Thr)</span>
              <span className="kpi-val">
                {activeCol?.breakthrough_time_s != null ? `${activeCol.breakthrough_time_s} s` : "—"}
              </span>
            </div>
          </div>

          <div className="kpi-card">
            <h3>CO₂ Recovery, Storage &amp; Mass Balance</h3>
            <div className="kpi-row"><span>CO₂ Captured (Current Cycle)</span><span className="kpi-val">{snapshot?.co2_captured_current_cycle_kg ?? 0.0} kg</span></div>
            <div className="kpi-row"><span>Total CO₂ Recovered to Tank</span><span className="kpi-val">{snapshot?.co2_recovered_total_kg ?? 0.0} kg</span></div>
            <div className="kpi-row"><span>CO₂ Recovery Rate</span><span className="kpi-val">{snapshot?.co2_recovery_rate_kg_h ?? 0.0} kg/h</span></div>
            <div className="kpi-row"><span>Storage Tank Fill</span><span className="kpi-val">{snapshot?.storage_tank_fill_pct ?? 0.0} %</span></div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, snapshot?.storage_tank_fill_pct ?? 0)}%`,
                  background: "var(--mof-red)",
                }}
              />
            </div>
            <div className="kpi-row"><span>Facility Mass Balance Closure</span><span className="kpi-val">{snapshot?.mass_balance_closure_pct ?? 100.0} %</span></div>
          </div>
        </div>
      </section>
    </div>
  );
}
