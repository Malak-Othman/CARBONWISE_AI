import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  getApiErrorMessage,
  getProjectWorkflow,
  getProcessSynthesis,
  listEngineeringModelRuns,
  listMP3Carbon,
  listMP3Energy,
  listMP3TEA,
  listProcessScenarios,
  type EngineeringModelRun,
  type ProcessSynthesisRun,
  type ProjectWorkflowStatus,
  type ProcessScenario,
  type Project,
} from "./api";
import { PersistedProcessPFD } from "./ProcessDesigner";

type PageId =
  | "overview"
  | "projects"
  | "dataset"
  | "materials"
  | "process"
  | "pilot"
  | "foundation"
  | "optimizer"
  | "impact"
  | "investment"
  | "scenarios"
  | "reports"
  | "visualization";

function numberText(value: unknown, digits = 1): string {
  if (typeof value !== "number" && typeof value !== "string") return "Unavailable";
  const number = Number(value);
  return Number.isFinite(number) ? number.toLocaleString(undefined, { maximumFractionDigits: digits }) : "Unavailable";
}

function finiteNumber(value: unknown): number {
  if (typeof value !== "number" && typeof value !== "string") return NaN;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : NaN;
}

export default function EngineeringCommandCenter({
  projects,
  selectedProjectId,
  onSelectProject,
  activeScenarioId,
  onSelectActiveScenario,
  onNavigate,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
  onNavigate: (page: PageId) => void;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [modelRuns, setModelRuns] = useState<EngineeringModelRun[]>([]);
  const [teaRuns, setTeaRuns] = useState<Record<string, unknown>[]>([]);
  const [carbonRuns, setCarbonRuns] = useState<Record<string, unknown>[]>([]);
  const [energyRuns, setEnergyRuns] = useState<Record<string, unknown>[]>([]);
  const [workflow, setWorkflow] = useState<ProjectWorkflowStatus | null>(null);
  const [synthesis, setSynthesis] = useState<ProcessSynthesisRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedProjectId && projects.length > 0) {
      onSelectProject(projects[0].id);
    }
  }, [projects, selectedProjectId, onSelectProject]);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setScenarioId("");
      setModelRuns([]);
      setTeaRuns([]);
      setCarbonRuns([]);
      setEnergyRuns([]);
      setWorkflow(null);
      setSynthesis(null);
      setError(null);
      return;
    }
    let active = true;
    setLoading(true);
    setScenarios([]);
    setScenarioId("");
    setModelRuns([]);
    setTeaRuns([]);
    setCarbonRuns([]);
    setEnergyRuns([]);
    setWorkflow(null);
    setSynthesis(null);
    setError(null);
    listProcessScenarios(selectedProjectId)
      .then((rows) => {
        if (active) setScenarios(rows);
      })
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId) return;
    const nextScenarioId = scenarios.some((scenario) => scenario.id === activeScenarioId)
      ? activeScenarioId ?? ""
      : scenarios[0]?.id ?? "";
    setScenarioId(nextScenarioId);
    if (nextScenarioId !== activeScenarioId) {
      onSelectActiveScenario(selectedProjectId, nextScenarioId || null);
    }
  }, [activeScenarioId, onSelectActiveScenario, scenarios, selectedProjectId]);

  useEffect(() => {
    if (
      !selectedProjectId ||
      !scenarioId ||
      !scenarios.some((scenario) => scenario.id === scenarioId && scenario.project_id === selectedProjectId)
    ) {
      setSynthesis(null);
      setModelRuns([]);
      setTeaRuns([]);
      setCarbonRuns([]);
      setEnergyRuns([]);
      setWorkflow(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    const loadErrors: string[] = [];
    const load = <T,>(label: string, request: Promise<T>) =>
      request.catch((loadError: unknown) => {
        loadErrors.push(`${label}: ${getApiErrorMessage(loadError)}`);
        return null;
      });
    Promise.all([
      load("Engineering model runs", listEngineeringModelRuns(selectedProjectId)),
      load("Techno-economic runs", listMP3TEA(selectedProjectId)),
      load("Carbon accounting runs", listMP3Carbon(selectedProjectId)),
      load("Energy runs", listMP3Energy(selectedProjectId)),
      load("Workflow status", getProjectWorkflow(selectedProjectId, scenarioId)),
      load("Process synthesis", getProcessSynthesis(selectedProjectId, scenarioId)),
    ] as const)
      .then(([models, teas, carbons, energies, status, process]) => {
        if (!active) return;
        setModelRuns(models ?? []);
        setTeaRuns((teas ?? []) as unknown as Record<string, unknown>[]);
        setCarbonRuns((carbons ?? []) as unknown as Record<string, unknown>[]);
        setEnergyRuns((energies ?? []) as unknown as Record<string, unknown>[]);
        setWorkflow(status);
        setSynthesis(process);
        setError(loadErrors.length ? loadErrors.join(" · ") : null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [scenarioId, scenarios, selectedProjectId]);

  const latestModel = modelRuns
    .filter((run) => run.scenario_id === scenarioId && !run.is_stale)
    .sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  const latestTea = teaRuns
    .filter((run) => run.scenario_id === scenarioId)
    .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];
  const latestCarbon = carbonRuns
    .filter((run) => run.scenario_id === scenarioId)
    .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];
  const latestEnergy = energyRuns
    .filter((run) => run.scenario_id === scenarioId)
    .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];

  const modelOutputs = latestModel && ["ready", "preliminary"].includes(latestModel.status)
    ? latestModel.outputs
    : {};
  const teaResults = latestTea?.status === "ready"
    ? latestTea.results as Record<string, unknown>
    : {};
  const carbonResults = latestCarbon?.status === "ready"
    ? latestCarbon.results as Record<string, unknown>
    : {};
  const energyResults = latestEnergy?.status === "ready"
    ? latestEnergy.results as Record<string, unknown>
    : {};

  const feedMolarFlow = finiteNumber(modelOutputs.co2_feed_molar_flow_kmol_s);
  const feedKgS = Number.isFinite(feedMolarFlow) ? feedMolarFlow * 44.009 : NaN;
  const captureFraction = finiteNumber(modelOutputs.co2_recovery);
  const annualCaptured = finiteNumber(modelOutputs.annual_captured_tonnes);

  const scenariosChart = useMemo(() => scenarios.flatMap((scenario) => {
    const run = modelRuns
      .filter((item) => item.scenario_id === scenario.id && !item.is_stale)
      .sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
    const capture = run && ["ready", "preliminary"].includes(run.status)
      ? finiteNumber(run.outputs.co2_recovery)
      : NaN;
    return Number.isFinite(capture)
      ? [{ name: scenario.name, capture: capture * 100 }]
      : [];
  }), [modelRuns, scenarios]);

  const energyData = [
    { name: "Electricity", value: finiteNumber(energyResults.annual_electricity_kwh) / 1000 },
    { name: "Thermal", value: finiteNumber(energyResults.annual_thermal_mj) / 277.7778 },
  ].filter((item) => Number.isFinite(item.value) && item.value > 0);
  const costData = [
    { name: "Annualized CAPEX", value: finiteNumber(teaResults.annualized_capex) },
    { name: "Fixed OPEX", value: finiteNumber(teaResults.annual_fixed_opex) },
  ].filter((item) => Number.isFinite(item.value) && item.value > 0);
  const opex = teaResults.opex_breakdown as Record<string, unknown> | undefined;
  const opexData = opex
    ? Object.entries(opex)
      .map(([name, value]) => ({ name, value: finiteNumber(value) }))
      .filter((item) => Number.isFinite(item.value) && item.value > 0)
    : [];
  const emissionData = [
    { name: "Captured", value: finiteNumber(carbonResults.co2_captured_kg_s) },
    { name: "Residual", value: finiteNumber(carbonResults.direct_process_emissions_kg_s) },
  ].filter((item) => Number.isFinite(item.value) && item.value > 0);

  const stageStatus = workflow?.stages ?? [];
  const equipment = synthesis?.equipment ?? [];

  return (
    <section className="engineering-command">
      <header className="engineering-command__header">
        <div>
          <span className="engineering-command__eyebrow">CCUS ENGINEERING COMMAND CENTER</span>
          <h1>Plant performance overview</h1>
        </div>
        <div className="engineering-command__controls">
          <label>
            <span>Project</span>
            <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
              <option value="">Select project</option>
              {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select>
          </label>
          <label>
            <span>Scenario</span>
            <select
              value={scenarioId}
              onChange={(event) => {
                const nextScenarioId = event.target.value;
                setScenarioId(nextScenarioId);
                if (selectedProjectId) {
                  onSelectActiveScenario(selectedProjectId, nextScenarioId || null);
                }
              }}
            >
              <option value="">Select scenario</option>
              {scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}
            </select>
          </label>
        </div>
      </header>

      {loading && <div className="engineering-command__loading">Loading persisted engineering state…</div>}
      {error && <div className="process-error" role="alert">{error}</div>}

      <div className="engineering-kpi-grid">
        <article><span>CO₂ feed</span><strong>{numberText(feedKgS)} kg/s</strong><small>{Number.isFinite(feedKgS) ? "Calculated from persisted model basis" : "Unavailable"}</small></article>
        <article><span>CO₂ captured</span><strong>{numberText(latestModel ? modelOutputs.captured_co2_mass_flow_kg_s : undefined)} kg/s</strong>        <small>{latestModel ? `${latestModel.status} · persisted selected-scenario result` : "Not available for selected scenario"}</small></article>
        <article><span>Capture efficiency</span><strong>{numberText(Number.isFinite(captureFraction) ? captureFraction * 100 : undefined)}%</strong><small>Selected scenario</small></article>
        <article><span>Annual captured</span><strong>{numberText(annualCaptured)} t/y</strong><small>Model-derived annual result</small></article>
        <article><span>Specific electricity</span><strong>{numberText(energyResults.specific_electricity_kwh_per_tonne_captured)} kWh/t</strong><small>Utility basis</small></article>
        <article><span>Levelized cost</span><strong>{teaResults.cost_per_tonne_captured != null ? `$${numberText(teaResults.cost_per_tonne_captured)}/t` : "Unavailable"}</strong><small>Preliminary economic result</small></article>
      </div>

      <div className="engineering-command__grid">
        <article className="engineering-panel engineering-command__plant">
          <header><div><span>PROCESS PLANT</span><h2>Selected scenario PFD</h2></div><button onClick={() => onNavigate("process")}>Open Process Designer</button></header>
          {synthesis && !synthesis.is_stale
            ? <PersistedProcessPFD synthesis={synthesis} />
            : <div className="engineering-panel__empty">Not available for this scenario: {synthesis?.stale_reason ?? "no current persisted process synthesis exists."}</div>}
          <div className="plant-mini__legend">
            <span>{equipment.length} persisted equipment records</span>
            <button type="button" onClick={() => onNavigate("visualization")}>Open project Plant 3D</button>
          </div>
        </article>

        <article className="engineering-panel">
          <header><div><span>MODEL STATE</span><h2>Workflow readiness</h2></div></header>
          <div className="readiness-list">
            {(stageStatus.length > 0 ? stageStatus : [
              { name: "engineering_simulation", status: latestModel?.status ?? "pending" },
              { name: "energy_utilities", status: latestEnergy?.status ?? "pending" },
              { name: "investment_tea", status: latestTea?.status ?? "pending" },
              { name: "carbon_impact", status: latestCarbon?.status ?? "pending" },
              { name: "process_synthesis", status: synthesis?.status ?? "pending" },
            ]).map((stage) => (
              <button key={String(stage.name)} onClick={() => {
                if (String(stage.name).includes("carbon")) onNavigate("impact");
                if (String(stage.name).includes("tea") || String(stage.name).includes("investment")) onNavigate("investment");
                if (String(stage.name).includes("simulation") || String(stage.name).includes("process")) onNavigate("process");
              }}>
                <i className={String(stage.status).includes("ready") || String(stage.status).includes("completed") ? "ready" : "pending"} />
                <span>{String(stage.name).replace(/_/g, " ")}</span>
                <strong>{String(stage.status).replace(/_/g, " ")}</strong>
              </button>
            ))}
          </div>
        </article>

        <article className="engineering-panel">
          <header><div><span>SCENARIO RESULTS</span><h2>Persisted capture efficiency</h2></div><button onClick={() => onNavigate("scenarios")}>Compare</button></header>
          {scenariosChart.length > 0 ? (
            <ResponsiveContainer width="100%" height={210}>
              <BarChart data={scenariosChart}>
                <CartesianGrid stroke="#263a58" strokeDasharray="3 3" />
                <XAxis dataKey="name" stroke="#7f91ac" fontSize={11} />
                <YAxis stroke="#7f91ac" fontSize={11} unit="%" />
                <Tooltip contentStyle={{ background: "#101a2c", border: "1px solid #29415f", color: "#edf5ff" }} />
                <Bar dataKey="capture" fill="#42a5f5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">Not available: no current persisted model output reports CO₂ recovery for these scenarios.</div>}
        </article>

        <article className="engineering-panel">
          <header><div><span>UTILITY PROFILE</span><h2>Annual energy demand</h2></div></header>
          {energyData.length > 0 ? (
            <ResponsiveContainer width="100%" height={210}>
              <PieChart>
                <Pie data={energyData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={54} outerRadius={82} fill="#42a5f5" />
                <Tooltip contentStyle={{ background: "#101a2c", border: "1px solid #29415f", color: "#edf5ff" }} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">Energy result unavailable.</div>}
        </article>

        <article className="engineering-panel engineering-command__wide">
          <header><div><span>ECONOMICS</span><h2>Annualized cost structure</h2></div><button onClick={() => onNavigate("investment")}>Open investment center</button></header>
          {costData.length > 0 || opexData.length > 0 ? (
            <ResponsiveContainer width="100%" height={230}>
              <LineChart data={costData.length > 0 ? costData : opexData}>
                <CartesianGrid stroke="#263a58" strokeDasharray="3 3" />
                <XAxis dataKey="name" stroke="#7f91ac" fontSize={11} />
                <YAxis stroke="#7f91ac" fontSize={11} />
                <Tooltip contentStyle={{ background: "#101a2c", border: "1px solid #29415f", color: "#edf5ff" }} />
                <Line type="monotone" dataKey="value" stroke="#f4b74a" strokeWidth={3} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">TEA result unavailable.</div>}
        </article>

        <article className="engineering-panel">
          <header><div><span>CARBON ACCOUNTING</span><h2>Captured vs residual</h2></div><button onClick={() => onNavigate("impact")}>Open carbon impact</button></header>
          {emissionData.length > 0 ? (
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={emissionData} layout="vertical">
                <CartesianGrid stroke="#263a58" strokeDasharray="3 3" />
                <XAxis type="number" stroke="#7f91ac" fontSize={11} />
                <YAxis type="category" dataKey="name" stroke="#7f91ac" fontSize={11} />
                <Tooltip contentStyle={{ background: "#101a2c", border: "1px solid #29415f", color: "#edf5ff" }} />
                <Bar dataKey="value" fill="#35c1c7" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">Carbon result unavailable.</div>}
        </article>
      </div>
    </section>
  );
}
