import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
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
  runProjectWorkflow,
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
  const [runningWorkflow, setRunningWorkflow] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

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
  }, [refreshTick, scenarioId, scenarios, selectedProjectId]);

  async function executePipeline() {
    if (!selectedProjectId) return;
    setRunningWorkflow(true);
    setError(null);
    try {
      const nextStatus = await runProjectWorkflow(selectedProjectId, scenarioId || null);
      setWorkflow(nextStatus);
      setRefreshTick((tick) => tick + 1);
    } catch (runError) {
      setError(getApiErrorMessage(runError));
    } finally {
      setRunningWorkflow(false);
    }
  }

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

  const modelOutputs = latestModel && ["ready", "preliminary", "out_of_domain"].includes(latestModel.status)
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
  const feedKgS = Number.isFinite(feedMolarFlow) ? feedMolarFlow * 44.0095 : NaN;
  const capturedMolarFlow = finiteNumber(
    modelOutputs.co2_captured_molar_flow_kmol_s ?? modelOutputs.captured_co2_molar_flow_kmol_s,
  );
  const directCapturedKgS = finiteNumber(modelOutputs.captured_co2_mass_flow_kg_s);
  const capturedKgS = Number.isFinite(directCapturedKgS)
    ? directCapturedKgS
    : Number.isFinite(capturedMolarFlow)
      ? capturedMolarFlow * 44.0095
      : NaN;
  const directRecovery = finiteNumber(modelOutputs.co2_recovery);
  const captureFraction = Number.isFinite(directRecovery)
    ? directRecovery
    : Number.isFinite(capturedMolarFlow) && Number.isFinite(feedMolarFlow) && feedMolarFlow > 0
      ? capturedMolarFlow / feedMolarFlow
      : NaN;
  const annualCaptured = finiteNumber(modelOutputs.annual_captured_tonnes);

  const scenariosChart = useMemo(() => scenarios.flatMap((scenario) => {
    const run = modelRuns
      .filter((item) => item.scenario_id === scenario.id && !item.is_stale)
      .sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
    const outs = run && ["ready", "preliminary", "out_of_domain"].includes(run.status)
      ? run.outputs
      : null;
    const direct = outs ? finiteNumber(outs.co2_recovery) : NaN;
    const capMol = outs ? finiteNumber(outs.co2_captured_molar_flow_kmol_s ?? outs.captured_co2_molar_flow_kmol_s) : NaN;
    const feedMol = outs ? finiteNumber(outs.co2_feed_molar_flow_kmol_s) : NaN;
    const capture = Number.isFinite(direct)
      ? direct
      : Number.isFinite(capMol) && Number.isFinite(feedMol) && feedMol > 0
        ? capMol / feedMol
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
  const activeProject = projects.find((project) => project.id === selectedProjectId);
  const activeScenarioObj = scenarios.find((scenario) => scenario.id === scenarioId);
  const chartColors = ["#315ee8", "#16856e", "#d28a2e", "#244dce"];
  const tooltipStyle = {
    background: "#ffffff",
    border: "1px solid #d9e3f0",
    borderRadius: "10px",
    color: "#172b4d",
    boxShadow: "0 10px 24px rgba(16, 42, 86, 0.12)",
    fontSize: "12px",
  };
  const annualCapturedCompact = Number.isFinite(annualCaptured)
    ? annualCaptured >= 1_000_000
      ? `${(annualCaptured / 1_000_000).toFixed(2)} Mt/y`
      : `${numberText(annualCaptured)} t/y`
    : "Unavailable";

  return (
    <section className="engineering-command">
      <header className="engineering-command__header">
        <div className="engineering-command__title-group">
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
          <button
            className="button button--primary cw-run-pipeline-btn"
            type="button"
            disabled={!selectedProjectId || runningWorkflow}
            onClick={() => void executePipeline()}
          >
            {runningWorkflow ? "Calculating…" : "Run Engineering Pipeline"}
          </button>
        </div>
      </header>

      <div className="demo-hero cw-command-hero">
        <div>
          <div className="demo-hero__kicker">
            {activeProject ? activeProject.name.toUpperCase() : "SELECT A PROJECT"}
            {activeScenarioObj ? ` · ${activeScenarioObj.name.toUpperCase()}` : ""}
          </div>
          <h2>
            {Number.isFinite(capturedKgS)
              ? `${numberText(capturedKgS)} kg/s CO₂ capture at ${numberText(Number.isFinite(captureFraction) ? captureFraction * 100 : undefined)}% efficiency`
              : "Engineering capture performance, flowsheet topology, and project economics — in one view."}
          </h2>
          <p>
            {latestModel
              ? `Persisted ${latestModel.status.replace(/_/g, " ")} calculation basis${Number.isFinite(annualCaptured) ? ` capturing ${numberText(annualCaptured, 0)} t CO₂/y` : ""}. All KPIs, equipment records, and financial metrics reflect real project calculations.`
              : "Upload a project dataset or select a scenario and run the engineering pipeline to compute verified mass, energy, TEA, and carbon metrics."}
          </p>
          <div className="cw-hero-actions">
            <button className="demo-button" type="button" onClick={() => onNavigate("process")}>
              Explore Process PFD →
            </button>
            <button className="demo-button demo-button--secondary" type="button" onClick={() => onNavigate("visualization")}>
              Launch Plant 3D
            </button>
          </div>
        </div>
        <div className="demo-hero__art" aria-hidden="true">
          <div className="demo-art-column demo-art-column--tall" />
          <div className="demo-art-column demo-art-column--short" />
          <div className="demo-art-pipe" />
          <div className="demo-art-base" />
        </div>
      </div>

      {(loading || runningWorkflow) && <div className="engineering-command__loading">{runningWorkflow ? "Executing engineering models, process synthesis, energy, TEA & carbon calculations…" : "Loading persisted engineering state…"}</div>}
      {error && <div className="process-error" role="alert">{error}</div>}
      {workflow && (workflow.blocking_reasons.length > 0 || workflow.warnings.length > 0) && (
        <div className={`engineering-workspace__notice cw-diagnostic-banner ${workflow.status === "blocked" ? "is-blocked" : "is-warning"}`} role="status">
          <span className="cw-diagnostic-pill">{workflow.status === "blocked" ? "BLOCKED INPUTS" : "DIAGNOSTICS"}</span>
          <span>{(workflow.blocking_reasons.length > 0 ? workflow.blocking_reasons : workflow.warnings).slice(0, 4).join(" · ")}</span>
        </div>
      )}

      <div className="engineering-kpi-grid cw-kpi-grid">
        <article className="demo-metric">
          <span>CO₂ FEED</span>
          <strong>{numberText(feedKgS)} kg/s</strong>
          <small>{Number.isFinite(feedKgS) ? "Calculated from persisted basis" : "Unavailable"}</small>
        </article>
        <article className="demo-metric demo-metric--accent">
          <span>CO₂ CAPTURED</span>
          <strong>{numberText(capturedKgS)} kg/s</strong>
          <small>{latestModel ? `${latestModel.status.replace(/_/g, " ")} · selected scenario` : "Run pipeline to calculate"}</small>
        </article>
        <article className="demo-metric">
          <span>CAPTURE EFFICIENCY</span>
          <strong>{numberText(Number.isFinite(captureFraction) ? captureFraction * 100 : undefined)}%</strong>
          <small>Selected scenario recovery</small>
        </article>
        <article className="demo-metric">
          <span>ANNUAL CAPTURED</span>
          <strong title={Number.isFinite(annualCaptured) ? `${numberText(annualCaptured)} t/y` : undefined}>{annualCapturedCompact}</strong>
          <small>{Number.isFinite(annualCaptured) ? `${numberText(annualCaptured, 0)} t CO₂/y` : "Model-derived annual result"}</small>
        </article>
        <article className="demo-metric">
          <span>SPECIFIC ELECTRICITY</span>
          <strong>{numberText(energyResults.specific_electricity_kwh_per_tonne_captured)} kWh/t</strong>
          <small>Utility parasitic load</small>
        </article>
        <article className="demo-metric">
          <span>LEVELIZED COST</span>
          <strong>{teaResults.cost_per_tonne_captured != null ? `$${numberText(teaResults.cost_per_tonne_captured)}/t` : "Unavailable"}</strong>
          <small>Preliminary TEA capture cost</small>
        </article>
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
            <ResponsiveContainer width="100%" height={235}>
              <BarChart data={scenariosChart} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid stroke="#e3e9f1" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" stroke="#5e6e86" fontSize={11} tickLine={false} />
                <YAxis stroke="#5e6e86" fontSize={11} unit="%" tickLine={false} domain={[0, 100]} />
                <Tooltip contentStyle={tooltipStyle} formatter={(value: unknown) => [`${Number(value).toFixed(1)}%`, "CO₂ Capture"]} />
                <Bar dataKey="capture" radius={[6, 6, 0, 0]} maxBarSize={54}>
                  {scenariosChart.map((_, index) => (
                    <Cell key={`scenario-bar-${index}`} fill={chartColors[index % chartColors.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">Not available: no current persisted model output reports CO₂ recovery for these scenarios.</div>}
        </article>

        <article className="engineering-panel">
          <header><div><span>UTILITY PROFILE</span><h2>Annual energy demand</h2></div></header>
          {energyData.length > 0 ? (
            <ResponsiveContainer width="100%" height={235}>
              <PieChart>
                <Pie
                  data={energyData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="48%"
                  innerRadius={56}
                  outerRadius={84}
                  paddingAngle={3}
                >
                  {energyData.map((_, index) => (
                    <Cell key={`energy-slice-${index}`} fill={chartColors[index % chartColors.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tooltipStyle} formatter={(value: unknown) => [`${Number(value).toLocaleString(undefined, { maximumFractionDigits: 1 })} MWh/y`, "Demand"]} />
                <Legend wrapperStyle={{ fontSize: "12px", color: "#526581" }} />
              </PieChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">Energy result unavailable.</div>}
        </article>

        <article className="engineering-panel engineering-command__wide">
          <header><div><span>ECONOMICS</span><h2>Annualized cost structure</h2></div><button onClick={() => onNavigate("investment")}>Open investment center</button></header>
          {costData.length > 0 || opexData.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={costData.length > 0 ? costData : opexData} margin={{ top: 10, right: 16, left: 10, bottom: 8 }}>
                <CartesianGrid stroke="#e3e9f1" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" stroke="#5e6e86" fontSize={11} tickLine={false} />
                <YAxis stroke="#5e6e86" fontSize={11} tickLine={false} tickFormatter={(value: number) => `$${(value / 1_000_000).toFixed(1)}M`} />
                <Tooltip contentStyle={tooltipStyle} formatter={(value: unknown) => [`$${Number(value).toLocaleString(undefined, { maximumFractionDigits: 0 })}/y`, "Annual Cost"]} />
                <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={68}>
                  {(costData.length > 0 ? costData : opexData).map((_, index) => (
                    <Cell key={`cost-bar-${index}`} fill={chartColors[index % chartColors.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">TEA result unavailable.</div>}
        </article>

        <article className="engineering-panel">
          <header><div><span>CARBON ACCOUNTING</span><h2>Captured vs residual</h2></div><button onClick={() => onNavigate("impact")}>Open carbon impact</button></header>
          {emissionData.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={emissionData} layout="vertical" margin={{ top: 10, right: 24, left: 12, bottom: 8 }}>
                <CartesianGrid stroke="#e3e9f1" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" stroke="#5e6e86" fontSize={11} unit=" kg/s" tickLine={false} />
                <YAxis type="category" dataKey="name" stroke="#5e6e86" fontSize={12} width={84} tickLine={false} />
                <Tooltip contentStyle={tooltipStyle} formatter={(value: unknown) => [`${Number(value).toFixed(2)} kg/s`, "CO₂ Rate"]} />
                <Bar dataKey="value" radius={[0, 6, 6, 0]} maxBarSize={36}>
                  {emissionData.map((entry, index) => (
                    <Cell key={`carbon-bar-${index}`} fill={entry.name === "Captured" ? "#16856e" : "#d28a2e"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="engineering-panel__empty">Carbon result unavailable.</div>}
        </article>
      </div>
    </section>
  );
}
