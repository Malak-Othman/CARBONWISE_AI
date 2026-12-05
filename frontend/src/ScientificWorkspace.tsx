import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  getApiErrorMessage,
  listEngineeringCalculations,
  listProcessScenarios,
  getVisualizationSnapshot,
  getProcessSynthesis,
  runEngineeringCalculation,
  type CalculationRun,
  type VisualizationSnapshot,
  type ProcessScenario,
  type Project,
  type ProcessSynthesisRun,
} from "./api";
import { extractScalarResults } from "./scientificData";
import { processTopologyFor } from "./processTopology";
import EngineeringBarChart from "./EngineeringBarChart";
import PresentationPlant3D from "./PresentationPlant3D";
import {
  MolecularScene,
  ProvenancePanel,
  ScientificStatus,
  type VisualizationStatus,
} from "./ScientificVisualization";

type ModuleId =
  | "molecular"
  | "chemical"
  | "graphs"
  | "process"
  | "processflow"
  | "optimization"
  | "economics"
  | "carbon"
  | "exploration";
type VisualizationMode = "demonstration" | "engineering";

const modules: Array<{
  id: ModuleId;
  title: string;
  description: string;
  status: VisualizationStatus;
  mode: VisualizationMode;
}> = [
  {
    id: "molecular",
    title: "Molecular & Atomic Studio",
    description: "Interactive O=C=O ball-and-stick visualization and atom labels.",
    status: "Illustrative",
    mode: "demonstration",
  },
  {
    id: "chemical",
    title: "Chemical Interaction Explorer",
    description: "Representative amine groups and qualified conceptual interaction states.",
    status: "Illustrative",
    mode: "demonstration",
  },
  {
    id: "graphs",
    title: "Animated Scientific Graphs",
    description: "Persisted calculation outputs are available as scalars; time-series graphs require compatible data.",
    status: "Requires data",
    mode: "engineering",
  },
  {
    id: "process",
    title: "3D Process Explorer",
    description: "Interactive plant geometry and routed streams from the selected scenario's persisted process synthesis.",
    status: "Engineering calculation",
    mode: "engineering",
  },
  {
    id: "exploration",
    title: "Interactive Process Exploration",
    description: "Project/scenario context, calculation history, missing inputs, and equipment limits.",
    status: "Requires data",
    mode: "engineering",
  },
  {
    id: "processflow",
    title: "Interactive Process Flow",
    description: "Steady-state equipment and stream representation driven by persisted calculation runs.",
    status: "Engineering calculation",
    mode: "engineering",
  },
  {
    id: "optimization",
    title: "Optimization & Sensitivity",
    description: "Baseline, optimized, constraint, and uncertainty data from persisted Phase 3 runs.",
    status: "Requires data",
    mode: "engineering",
  },
  {
    id: "economics",
    title: "Techno-Economic Dashboard",
    description: "CAPEX, OPEX, annualized cost, and financial indicators from source-backed TEA runs.",
    status: "Requires data",
    mode: "engineering",
  },
  {
    id: "carbon",
    title: "Carbon Accounting Dashboard",
    description: "Captured, residual, and avoided CO2 from persisted carbon-accounting runs.",
    status: "Requires data",
    mode: "engineering",
  },
];

function ModuleCard({
  title,
  status,
  description,
  onOpen,
}: {
  title: string;
  status: VisualizationStatus;
  description: string;
  onOpen: () => void;
}) {
  return (
    <button className="visualization-module-card" type="button" onClick={onOpen}>
      <div className="visualization-module-card__preview">
        <div className="visualization-orb" />
        <div className="visualization-grid" />
      </div>
      <div className="visualization-module-card__body">
        <ScientificStatus status={status} />
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
    </button>
  );
}

function ChemicalExplorer() {
  const [interaction, setInteraction] = useState<"approach" | "adsorption" | "desorption">("approach");
  const [amineRepresentation, setAmineRepresentation] = useState<"teta" | "pei">("teta");

  return (
    <div className="chemical-explorer">
      <div className="chemical-explorer__structure">
        <div
          className={`chemical-explorer__animation chemical-explorer__animation--${interaction}`}
          role="img"
          aria-label={`Illustrative CO2 ${interaction} state near an amine-functionalized surface`}
        >
          <span className="conceptual-co2">O=C=O</span>
          <div className="amine-surface" aria-hidden="true">
            <span>N</span><span>N</span><span>N</span>
          </div>
        </div>
        <div className="chemical-explorer__interaction-controls" aria-label="Conceptual interaction states">
          {(["approach", "adsorption", "desorption"] as const).map((state) => (
            <button
              key={state}
              type="button"
              className={interaction === state ? "active" : ""}
              aria-pressed={interaction === state}
              onClick={() => setInteraction(state)}
            >
              {state[0].toUpperCase() + state.slice(1)}
            </button>
          ))}
        </div>
        <div className="chemical-explorer__interaction-controls" aria-label="Amine representation">
          <button type="button" className={amineRepresentation === "teta" ? "active" : ""} aria-pressed={amineRepresentation === "teta"} onClick={() => setAmineRepresentation("teta")}>TETA schematic</button>
          <button type="button" className={amineRepresentation === "pei" ? "active" : ""} aria-pressed={amineRepresentation === "pei"} onClick={() => setAmineRepresentation("pei")}>PEI schematic</button>
        </div>
        {amineRepresentation === "teta" ? (
          <div className="amine-structure" aria-label="TETA schematic: H2N-CH2CH2-NH-CH2CH2-NH-CH2CH2-NH2">
            <span>H₂N</span><span>—CH₂CH₂—</span><span>NH</span><span>—CH₂CH₂—</span><span>NH</span><span>—CH₂CH₂—</span><span>NH₂</span>
          </div>
        ) : (
          <svg className="amine-network" viewBox="0 0 160 100" role="img" aria-label="PEI-like branched amine network schematic; branching and molecular weight are not specified">
            <g className="amine-network__bonds">
              <line x1="20" y1="50" x2="60" y2="50" />
              <line x1="60" y1="50" x2="100" y2="50" />
              <line x1="100" y1="50" x2="140" y2="50" />
              <line x1="60" y1="50" x2="60" y2="16" />
              <line x1="100" y1="50" x2="100" y2="84" />
            </g>
            <g className="amine-network__nodes">
              <circle cx="20" cy="50" r="11" /><text x="20" y="54">N</text>
              <circle cx="60" cy="50" r="11" /><text x="60" y="54">N</text>
              <circle cx="100" cy="50" r="11" /><text x="100" y="54">N</text>
              <circle cx="140" cy="50" r="11" /><text x="140" y="54">N</text>
              <circle cx="60" cy="16" r="11" /><text x="60" y="20">N</text>
              <circle cx="100" cy="84" r="11" /><text x="100" y="88">N</text>
            </g>
          </svg>
        )}
        <p>{amineRepresentation === "teta" ? "TETA connectivity schematic" : "PEI-like network schematic"}</p>
        <ScientificStatus status="Illustrative" />
        <small>
          Not to scale. The PEI branching/molecular weight and material-specific
          surface structure are unavailable. Motion is educational only; no
          reaction trajectory or product is modeled.
        </small>
      </div>
      <div className="chemical-explorer__states">
        {[
          ["1. Established structure", "CO₂ is represented as linear O=C=O, 180° geometry."],
          ["2. Mechanism context", "Carbamate and bicarbonate pathways depend on amine and moisture conditions; this explorer selects or simulates neither pathway."],
          ["3. Conceptual adsorption", "CO₂ approaches a schematic amine-functionalized surface."],
          ["4. Conceptual desorption", "Energy or conditions are required for desorption; no duty is inferred."],
        ].map(([title, copy]) => (
          <article key={title}>
            <strong>{title}</strong>
            <p>{copy}</p>
          </article>
        ))}
      </div>
      <ProvenancePanel title="Scientific qualification">
        Carbamate and bicarbonate pathways may occur under different
        material/moisture conditions. These diagrams do not assert a
        reaction product, bond formation, kinetics, or energy. Gibson et al.
        2015 is laboratory TGA evidence, not pilot performance.
      </ProvenancePanel>
    </div>
  );
}

function ScientificChart({
  runs,
  loading,
}: {
  runs: CalculationRun[];
  loading: boolean;
}) {
  const [selectedRunId, setSelectedRunId] = useState("");
  const [selectedUnit, setSelectedUnit] = useState("");
  const selected = runs.find((run) => run.id === selectedRunId)
    ?? runs.find((run) => run.status === "ready")
    ?? runs[0];
  const values = selected?.status === "ready"
    ? extractScalarResults(
      selected.results,
      typeof selected.results.currency === "string" ? selected.results.currency : undefined,
    )
    : [];
  const availableUnits = [...new Set(
    values.filter((value) => value.unit !== "Unit unavailable").map((value) => value.unit),
  )];
  const activeUnit = availableUnits.includes(selectedUnit)
    ? selectedUnit
    : availableUnits[0] ?? "";
  const chartValues = values.filter((value) => value.unit === activeUnit);

  if (loading) {
    return <div className="process-empty-inline" role="status">Loading persisted calculation data…</div>;
  }

  if (!selected) {
    return (
      <div className="scientific-chart scientific-chart--blocked">
        <ScientificStatus status="Requires data" />
        <h3>No persisted calculation results</h3>
        <p>
          Select a project and scenario with a persisted calculation run. No
          isotherm, breakthrough curve, or other scientific curve is invented.
        </p>
      </div>
    );
  }

  return (
    <div className="scientific-chart">
      <div className="scientific-chart__heading">
        <div>
          <ScientificStatus status={selected.status === "ready" ? "Engineering calculation" : "Unavailable"} />
          <h3>{selected.calculation_type.replace(/_/g, " ")}</h3>
        </div>
        <label>
          Calculation run
          <select value={selected.id} onChange={(event) => setSelectedRunId(event.target.value)}>
            {runs.map((run) => (
              <option key={run.id} value={run.id}>
                {run.calculation_type} · {run.status} · {run.id.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="scientific-chart__unavailable">
        <ScientificStatus status="Requires data" label="Time-series unavailable" />
        <p>
          This persisted run contains calculation outputs, not compatible
          x/y samples. No scientific curve is drawn. Scalar results are grouped
          by their recorded unit; unlike units are never compared.
        </p>
      </div>
      {selected.status === "blocked" ? (
        <div className="scientific-chart--blocked" role="status">
          <h3>Calculation is blocked</h3>
          <p>Missing inputs: {selected.missing_inputs.join(", ") || "not supplied by this run"}</p>
        </div>
      ) : values.length > 0 ? (
        <>
          {availableUnits.length > 0 && (
            <label className="scientific-chart__unit-picker">
              Chart unit
              <select value={activeUnit} onChange={(event) => setSelectedUnit(event.target.value)}>
                {availableUnits.map((unit) => <option key={unit} value={unit}>{unit}</option>)}
              </select>
            </label>
          )}
          {chartValues.length > 0 && (
            <EngineeringBarChart
              description={`${selected.calculation_type.replace(/_/g, " ")} results`}
              unit={activeUnit}
              data={chartValues.map((result) => ({
                id: result.key,
                label: result.label,
                value: Number(result.value),
              }))}
            />
          )}
          <div className="scientific-result-grid">
            {values.map((result) => (
              <article key={result.key}>
                <span>{result.label}</span>
                <strong>{result.value}</strong>
                <small>{result.unit}</small>
              </article>
            ))}
          </div>
        </>
      ) : (
        <p>No numeric scalar outputs are available for this run.</p>
      )}
      <ProvenancePanel title="Traceability">
        <span>Calculation run: {selected.id}</span>
        <span>Version: {selected.calculation_version}</span>
        <span>Created: {selected.created_at}</span>
        <span>Input SHA-256: {selected.input_hash}</span>
        <span>Method: {String(selected.method.equation ?? "Unavailable")}</span>
        <span>Warnings: {selected.warnings.join(" ") || "None reported"}</span>
        <span>Sources: {selected.sources.map((source) => String(source.reference ?? source.source_id ?? "Source reference unavailable")).join("; ") || "Unavailable"}</span>
        <details>
          <summary>Persisted inputs and assumptions</summary>
          <pre>{JSON.stringify({ input_snapshot: selected.input_snapshot, assumptions: selected.assumptions }, null, 2)}</pre>
        </details>
      </ProvenancePanel>
    </div>
  );
}

function SnapshotTable({
  title,
  rows,
  empty,
}: {
  title: string;
  rows: Array<{ label: string; value: string; status: string }>;
  empty: string;
}) {
  return (
    <article className="visualization-snapshot-table">
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p>{empty}</p>
      ) : (
        <table>
          <thead><tr><th>Item</th><th>Status</th><th>Value</th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={`${row.label}-${row.status}`}><td>{row.label}</td><td>{row.status}</td><td>{row.value}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </article>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function recordedMeasurement(value: unknown): string {
  if (!isRecord(value)) return "Not available";
  const measurement = value.value;
  if (
    (typeof measurement !== "number" && typeof measurement !== "string") ||
    (typeof measurement === "string" && measurement.trim() === "")
  ) {
    return "Not available";
  }
  const unit = typeof value.unit === "string" && value.unit.trim()
    ? value.unit.trim()
    : "unit unavailable";
  return `${measurement} ${unit}`;
}

function VisualizationProcessFlow({
  snapshot,
  scenario,
}: {
  snapshot: VisualizationSnapshot | null;
  scenario: ProcessScenario | null;
}) {
  const [selected, setSelected] = useState("feed");
  const [flowAnimated, setFlowAnimated] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const updatePreference = () => {
      setReducedMotion(preference.matches);
      if (preference.matches) setFlowAnimated(false);
    };
    updatePreference();
    preference.addEventListener("change", updatePreference);
    return () => preference.removeEventListener("change", updatePreference);
  }, []);
  if (!snapshot) return <div className="process-empty-inline">No visualization snapshot is available.</div>;
  const scenarioIdForExport = snapshot.scenario.id;

  const massRun = snapshot.engineering.find((run) => run.calculation_type === "mass_balance");
  const captureRun = snapshot.engineering.find((run) => run.calculation_type === "co2_capture");
  const energyRun = snapshot.engineering.find((run) => run.calculation_type === "energy_balance");
  const equipmentRun = snapshot.engineering.find((run) => run.calculation_type === "equipment_sizing");
  const captureResults = captureRun?.status === "ready" ? captureRun.results : {};
  const massResults = massRun?.status === "ready" ? massRun.results : {};
  const energyResults = energyRun?.status === "ready" ? energyRun.results : {};
  const equipmentResults = equipmentRun?.status === "ready" ? equipmentRun.results : {};
  const topology = processTopologyFor(scenario?.technology_code);
  const processConfiguration = isRecord(scenario?.input_snapshot.process_configuration)
    ? scenario.input_snapshot.process_configuration
    : {};
  const processConfigurationName = typeof processConfiguration.name === "string"
    ? processConfiguration.name
    : null;
  const gasStream = isRecord(scenario?.input_snapshot.gas_stream)
    ? scenario.input_snapshot.gas_stream
    : {};
  const gasConditions = isRecord(gasStream.conditions) ? gasStream.conditions : {};
  const formatResult = (value: unknown, unit: string) => {
    const number = typeof value === "number" ? value : Number(value);
    return value !== undefined && value !== null && Number.isFinite(number)
      ? `${number.toLocaleString(undefined, { maximumSignificantDigits: 5 })} ${unit}`
      : "Value unavailable";
  };
  const gasFlowInput = recordedMeasurement(gasConditions.gas_flow_rate);
  const feedFlowDetail = gasFlowInput !== "Not available"
    ? `Recorded flow: ${gasFlowInput}`
    : `Mass flow: ${formatResult(massResults.total_gas_mass_flow_kg_s, "kg/s")}`;
  const feedComponents = Array.isArray(gasStream.components)
    ? gasStream.components.flatMap((component) => {
      if (!isRecord(component)) return [];
      const code = typeof component.component_code === "string"
        ? component.component_code.toUpperCase()
        : "Component";
      const value = component.value;
      if (
        (typeof value !== "string" && typeof value !== "number") ||
        (typeof value === "string" && value.trim() === "")
      ) {
        return [];
      }
      const unit = typeof component.unit === "string" && component.unit.trim()
        ? ` ${component.unit.trim()}`
        : "";
      return [`${code}: ${value}${unit}`];
    })
    : [];
  const capturedFlow = formatResult(captureResults.captured_co2_mass_flow_kg_s, "kg CO₂/s");
  const stages = [
    { id: "feed", name: "Feed gas", detail: feedFlowDetail, kind: "gas" as const },
    ...(topology.equipment.some((equipment) => equipment.id === "pretreatment")
      ? [{ id: "pretreatment", name: "Gas pretreatment", detail: "Operating values not available", kind: "equipment" as const }]
      : []),
    {
      id: "capture",
      name: topology.captureUnitLabel,
      detail: captureRun?.status === "ready" ? `Captured CO₂: ${capturedFlow}` : "Capture result unavailable",
      kind: "equipment" as const,
    },
    {
      id: "treated",
      name: topology.treatedGasLabel,
      detail: `CO₂ outlet: ${formatResult(captureResults.outlet_co2_mass_flow_kg_s, "kg CO₂/s")}`,
      kind: "gas" as const,
    },
  ];
  const mainPositions = stages.length === 4 ? [20, 240, 460, 680] : [130, 370, 610];
  const captureNodeIndex = stages.findIndex((stage) => stage.id === "capture");
  const captureNodeX = mainPositions[captureNodeIndex] ?? 370;
  const recoveryStages = topology.recoveryEquipment
    .filter((equipment) => equipment.id === "regeneration")
    .map((equipment) => ({
      id: equipment.id,
      name: equipment.label,
      detail: "Regeneration performance not available",
      kind: "co2" as const,
    }));
  const productStage = {
    id: "product",
    name: topology.family === "membrane" ? "CO₂-rich permeate" : "Captured CO₂",
    detail: captureRun?.status === "ready" ? capturedFlow : "Captured flow unavailable",
    kind: "co2" as const,
  };
  const branchStages = topology.family === "adsorption" || topology.family === "absorption"
    ? [...recoveryStages, productStage]
    : topology.family === "membrane"
      ? [productStage]
      : captureRun?.status === "ready"
        ? [productStage]
        : [];
  const selectedStage = [...stages, ...branchStages, ...topology.recoveryEquipment
    .filter((equipment) => equipment.id === "heat")
    .map((equipment) => ({ id: equipment.id, name: equipment.label, detail: formatResult(energyResults.total_sensible_heat_duty_kw, "kW"), kind: "thermal" as const }))]
    .find((stage) => stage.id === selected);
  const detail = selectedStage?.detail ?? "No value available";

  function exportCsv() {
    const exportStages = [...stages, ...branchStages];
    const header = "stage,value,status,source_run\n";
    const body = exportStages.map((stage) => {
      const sourceRun = stage.id === "feed" ? massRun : captureRun;
      const status = sourceRun?.status === "ready" ? "calculated" : "unavailable";
      return `"${stage.name}","${stage.detail}",${status},${sourceRun?.id ?? ""}`;
    }).join("\n");
    const blob = new Blob([header + body], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `process-flow-${scenarioIdForExport}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  const nodeWidth = 160;
  const nodeHeight = 76;
  const selectedEquipmentId = topology.equipment.find(
    (equipment) => equipment.label === selectedStage?.name,
  )?.id;
  const heatEquipment = topology.recoveryEquipment.find((equipment) => equipment.id === "heat");
  const selectedRun = selectedStage?.id === "feed"
    ? massRun
    : selectedStage?.id === "heat"
      ? energyRun
      : selectedStage?.id === "capture" || selectedStage?.id === "product"
        ? captureRun
        : undefined;

  return (
    <div className={`visualization-process-flow${flowAnimated && !reducedMotion ? " visualization-process-flow--animated" : ""}`}>
      <div className="visualization-process-flow__toolbar">
        <ScientificStatus
          status={captureRun?.status === "ready" ? "Engineering calculation" : "Requires data"}
          label={scenario
            ? `${processConfigurationName ?? topology.family} · ${captureRun?.status === "ready" ? "calculated values" : "values unavailable"}`
            : "Select a scenario"}
        />
        <button
          type="button"
          className="button button--secondary"
          disabled={reducedMotion}
          aria-pressed={flowAnimated && !reducedMotion}
          onClick={() => setFlowAnimated((current) => !current)}
        >
          {reducedMotion ? "Motion reduced" : flowAnimated ? "Pause flow" : "Animate flow"}
        </button>
        <button type="button" className="button button--secondary" onClick={exportCsv}>Export process values</button>
      </div>
      <div className="process-flow-legend" aria-label="Stream key">
        <span><i className="process-flow-legend__line process-flow-legend__line--gas" />Gas stream</span>
        <span><i className="process-flow-legend__line process-flow-legend__line--co2" />CO₂-rich stream</span>
        {heatEquipment && <span><i className="process-flow-legend__line process-flow-legend__line--thermal" />Thermal duty</span>}
        <span className="process-flow-legend__unavailable">Feed temperature and pressure appear on selection when recorded; liquid-stream values are not mapped.</span>
      </div>
      <div className="visualization-process-flow__diagram">
      <svg viewBox="0 0 900 450" role="group" aria-label="Scenario-specific engineering process flow diagram">
        <defs>
          <marker id="process-arrow-gas" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0 0 L8 4 L0 8 Z" />
          </marker>
          <marker id="process-arrow-co2" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0 0 L8 4 L0 8 Z" />
          </marker>
          <marker id="process-arrow-thermal" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0 0 L8 4 L0 8 Z" />
          </marker>
        </defs>
        {stages.slice(0, -1).map((stage, index) => (
          <line
            key={`gas-${stage.id}`}
            x1={(mainPositions[index] ?? 0) + nodeWidth}
            y1={98}
            x2={mainPositions[index + 1] ?? 0}
            y2={98}
            className="process-flow-line process-flow-line--gas"
            markerEnd="url(#process-arrow-gas)"
          />
        ))}
        {branchStages.length > 0 && (
          <>
            <path
              d={`M ${captureNodeX + nodeWidth / 2} ${98 + nodeHeight / 2} V 210 H 440 V 244`}
              className="process-flow-line process-flow-line--co2"
              markerEnd="url(#process-arrow-co2)"
            />
            {branchStages.slice(0, -1).map((stage, index) => (
              <line
                key={`co2-${stage.id}`}
                x1={440 + index * 240 + nodeWidth / 2}
                y1={282}
                x2={440 + (index + 1) * 240}
                y2={282}
                className="process-flow-line process-flow-line--co2"
                markerEnd="url(#process-arrow-co2)"
              />
            ))}
          </>
        )}
        {stages.map((stage, index) => {
          const x = mainPositions[index] ?? 0;
          return (
            <g
              key={stage.id}
              transform={`translate(${x} 60)`}
              onClick={() => setSelected(stage.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  setSelected(stage.id);
                }
              }}
              role="button"
              aria-label={`${stage.name}: ${stage.detail}`}
              aria-pressed={selected === stage.id}
              tabIndex={0}
            >
              <rect
                width={nodeWidth}
                height={nodeHeight}
                rx="12"
                className={`process-flow-node process-flow-node--${stage.kind}${selected === stage.id ? " process-flow-node--selected" : ""}`}
              />
              <text x={nodeWidth / 2} y="30" textAnchor="middle" className="process-flow-label">{stage.name}</text>
              <text x={nodeWidth / 2} y="53" textAnchor="middle" className="process-flow-value">{stage.detail}</text>
            </g>
          );
        })}
        {branchStages.map((stage, index) => {
          const x = 360 + index * 240;
          return (
            <g
              key={stage.id}
              transform={`translate(${x} 244)`}
              onClick={() => setSelected(stage.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  setSelected(stage.id);
                }
              }}
              role="button"
              aria-label={`${stage.name}: ${stage.detail}`}
              aria-pressed={selected === stage.id}
              tabIndex={0}
            >
              <rect
                width={nodeWidth}
                height={nodeHeight}
                rx="12"
                className={`process-flow-node process-flow-node--${stage.kind}${selected === stage.id ? " process-flow-node--selected" : ""}`}
              />
              <text x={nodeWidth / 2} y="30" textAnchor="middle" className="process-flow-label">{stage.name}</text>
              <text x={nodeWidth / 2} y="53" textAnchor="middle" className="process-flow-value">{stage.detail}</text>
            </g>
          );
        })}
        {heatEquipment && (
          <>
            <line
              x1="440"
              y1="320"
              x2="440"
              y2="356"
              className="process-flow-line process-flow-line--thermal"
              markerEnd="url(#process-arrow-thermal)"
            />
            <g
              transform="translate(360 356)"
              onClick={() => setSelected(heatEquipment.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  setSelected(heatEquipment.id);
                }
              }}
              role="button"
              aria-label={`${heatEquipment.label}: ${formatResult(energyResults.total_sensible_heat_duty_kw, "kW")}`}
              aria-pressed={selected === heatEquipment.id}
              tabIndex={0}
            >
              <rect
                width={nodeWidth}
                height={nodeHeight}
                rx="12"
                className={`process-flow-node process-flow-node--thermal${selected === heatEquipment.id ? " process-flow-node--selected" : ""}`}
              />
              <text x={nodeWidth / 2} y="30" textAnchor="middle" className="process-flow-label">{heatEquipment.label}</text>
              <text x={nodeWidth / 2} y="53" textAnchor="middle" className="process-flow-value">{formatResult(energyResults.total_sensible_heat_duty_kw, "kW")}</text>
            </g>
          </>
        )}
      </svg>
      </div>
      <aside className="visualization-process-flow__detail">
        <ScientificStatus
          status={selectedRun?.status === "ready" ? "Engineering calculation" : "Requires data"}
          label={selectedStage?.name ?? selected}
        />
        <h3>{selectedStage?.name ?? selected}</h3>
        <p>{detail}</p>
        {selectedEquipmentId && Object.keys(equipmentResults).length > 0 && (
          <pre>{JSON.stringify(equipmentResults, null, 2)}</pre>
        )}
        <dl>
          {selected === "feed" && (
            <>
              <dt>Feed temperature</dt>
              <dd>{recordedMeasurement(gasConditions.operating_temperature)}</dd>
              <dt>Feed pressure</dt>
              <dd>{recordedMeasurement(gasConditions.total_pressure)}</dd>
              <dt>CO₂ partial pressure</dt>
              <dd>{recordedMeasurement(gasConditions.co2_partial_pressure)}</dd>
              <dt>Recorded composition</dt>
              <dd>{feedComponents.join("; ") || "Not available"} · {typeof gasStream.composition_basis === "string" ? gasStream.composition_basis : "basis unavailable"} basis</dd>
            </>
          )}
          <dt>Mass closure</dt>
          <dd>{formatResult(massResults.closure_absolute, "fraction")}</dd>
          <dt>Calculation runs</dt>
          <dd>{snapshot.engineering.length ? snapshot.engineering.map((run) => run.calculation_type).join(", ") : "None"}</dd>
          <dt>Limitation</dt>
          <dd>Steady-state schematic. No compression, transport, storage, temperature, pressure, or liquid flow is inferred. Only values from ready persisted runs are displayed.</dd>
        </dl>
      </aside>
    </div>
  );
}

function OptimizationAndEconomicsView({
  snapshot,
}: {
  snapshot: VisualizationSnapshot | null;
}) {
  if (!snapshot) return <div className="process-empty-inline">No visualization snapshot is available.</div>;
  const optimizationRows = snapshot.optimization.map((run) => ({
    label: run.objective ?? "Optimization",
    status: run.status,
    value: run.status === "ready"
      ? JSON.stringify(run.results.decision_variables ?? run.results)
      : run.missing_inputs.join(", ") || "Missing inputs not reported",
  }));
  const uncertaintyRows = snapshot.uncertainty.map((run) => ({
    label: run.run_type ?? "Uncertainty",
    status: run.status,
    value: run.status === "ready" ? JSON.stringify(run.results) : run.missing_inputs.join(", ") || "Missing inputs not reported",
  }));
  const teaRows = snapshot.tea.map((run) => ({
    label: "TEA run",
    status: run.status,
    value: run.status === "ready" ? JSON.stringify(run.results) : run.missing_inputs.join(", ") || "Missing inputs not reported",
  }));
  const carbonRows = snapshot.carbon.map((run) => ({
    label: "Carbon run",
    status: run.status,
    value: run.status === "ready" ? JSON.stringify(run.results) : run.missing_inputs.join(", ") || "Missing inputs not reported",
  }));
  const mlRows = snapshot.ml.training_runs.map((run) => {
    const data = run as Record<string, unknown>;
    return {
      label: "Training run",
      status: String(data.status ?? "blocked"),
      value: data.status === "completed" ? JSON.stringify(data.summary_metrics ?? {}) : JSON.stringify(data.limitations ?? []),
    };
  });
  return (
    <div className="visualization-analytics-grid">
      <SnapshotTable title="Model governance" rows={mlRows} empty="No predictive model or training workflow is active." />
      <SnapshotTable title="Optimization runs" rows={optimizationRows} empty="No persisted optimization runs exist for this scenario." />
      <SnapshotTable title="Sensitivity / uncertainty runs" rows={uncertaintyRows} empty="No persisted uncertainty runs exist for this project." />
      <SnapshotTable title="Techno-economic runs" rows={teaRows} empty="No persisted TEA runs exist for this scenario." />
      <SnapshotTable title="Carbon accounting runs" rows={carbonRows} empty="No persisted carbon-accounting runs exist for this scenario." />
    </div>
  );
}

export default function ScientificWorkspace({
  projects,
  selectedProjectId,
  onSelectProject,
  activeScenarioId,
  onSelectActiveScenario,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
}) {
  const [activeModule, setActiveModule] = useState<ModuleId>("process");
  const [visualizationMode, setVisualizationMode] = useState<VisualizationMode>("engineering");
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [scenarioListProjectId, setScenarioListProjectId] = useState<string | null>(null);
  const [scenarioId, setScenarioId] = useState("");
  const [runs, setRuns] = useState<CalculationRun[]>([]);
  const [snapshot, setSnapshot] = useState<VisualizationSnapshot | null>(null);
  const [processSynthesis, setProcessSynthesis] = useState<ProcessSynthesisRun | null>(null);
  const [snapshotLoading, setSnapshotLoading] = useState(false);
  const [snapshotRefreshKey, setSnapshotRefreshKey] = useState(0);
  const [presentation, setPresentation] = useState(false);
  const [presentationSection, setPresentationSection] = useState(0);
  const [presentationStartSection, setPresentationStartSection] = useState(0);
  const [loading, setLoading] = useState(false);
  const [runsLoading, setRunsLoading] = useState(false);
  const [calculationRunning, setCalculationRunning] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const presentationDialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setScenarioListProjectId(null);
      setScenarioId("");
      setRuns([]);
      setLoading(false);
      setRunsLoading(false);
      setError(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setScenarios([]);
    setScenarioListProjectId(null);
    setRuns([]);
    listProcessScenarios(selectedProjectId)
      .then((rows) => {
        if (!active) return;
        setScenarios(rows);
        setScenarioListProjectId(selectedProjectId);
      })
      .catch((loadError) => {
        if (active) setError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId || scenarioListProjectId !== selectedProjectId) return;
    const nextScenarioId = scenarios.some(
      (scenario) => scenario.id === activeScenarioId,
    )
      ? activeScenarioId ?? ""
      : scenarios[0]?.id ?? "";
    setScenarioId(nextScenarioId);
    if (nextScenarioId !== activeScenarioId) {
      onSelectActiveScenario(selectedProjectId, nextScenarioId || null);
    }
  }, [
    activeScenarioId,
    onSelectActiveScenario,
    scenarioListProjectId,
    scenarios,
    selectedProjectId,
  ]);

  function selectScenario(scenarioId: string) {
    setScenarioId(scenarioId);
    if (selectedProjectId) {
      onSelectActiveScenario(selectedProjectId, scenarioId || null);
    }
  }

  async function runLiveEngineeringCalculations() {
    if (!selectedProjectId || !scenarioId) return;
    setCalculationRunning(true);
    setError(null);
    try {
      await runEngineeringCalculation(
        selectedProjectId,
        scenarioId,
        "phase1_integrity_chain",
      );
      await runEngineeringCalculation(
        selectedProjectId,
        scenarioId,
        "equipment_sizing",
        {},
      );
      await runEngineeringCalculation(
        selectedProjectId,
        scenarioId,
        "phase4_engineering_tea",
        {},
      );
      setRuns(await listEngineeringCalculations(selectedProjectId, scenarioId));
    } catch (calculationError) {
      setError(getApiErrorMessage(calculationError));
    } finally {
      setCalculationRunning(false);
    }
  }

  useEffect(() => {
    if (!selectedProjectId || !scenarioId) {
      setRuns([]);
      setProcessSynthesis(null);
      setRunsLoading(false);
      return;
    }
    let active = true;
    setRunsLoading(true);
    setSnapshotLoading(true);
    setError(null);
    Promise.all([
      listEngineeringCalculations(selectedProjectId, scenarioId),
      getVisualizationSnapshot(selectedProjectId, scenarioId),
      getProcessSynthesis(selectedProjectId, scenarioId).catch(() => null),
    ])
      .then(([rows, snapshotValue, synthesisValue]) => {
        if (active) {
          setRuns(rows);
          setSnapshot(snapshotValue);
          setProcessSynthesis(synthesisValue);
        }
      })
      .catch((loadError) => {
        if (active) setError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) {
          setRunsLoading(false);
          setSnapshotLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId, scenarioId, snapshotRefreshKey]);

  useEffect(() => {
    if (!presentation) return;
    const dialog = presentationDialogRef.current;
    const previousFocus = document.activeElement instanceof HTMLElement
      ? document.activeElement
      : null;
    dialog?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") void closePresentation();
      if (event.key === "ArrowRight") setPresentationSection((value) => Math.min(9, value + 1));
      if (event.key === "ArrowLeft") setPresentationSection((value) => Math.max(0, value - 1));
      if (event.key === "Tab" && dialog) {
        const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(
          'button:not([disabled]), select:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
        ));
        if (focusable.length === 0) {
          event.preventDefault();
        } else if (event.shiftKey && (
          document.activeElement === focusable[0] || document.activeElement === dialog
        )) {
          event.preventDefault();
          focusable[focusable.length - 1].focus();
        } else if (!event.shiftKey && document.activeElement === focusable[focusable.length - 1]) {
          event.preventDefault();
          focusable[0].focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, [presentation]);

  useEffect(() => {
    const updateFullscreen = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", updateFullscreen);
    return () => document.removeEventListener("fullscreenchange", updateFullscreen);
  }, []);

  const activeScenario = useMemo(
    () => scenarios.find((scenario) => scenario.id === scenarioId) ?? null,
    [scenarioId, scenarios],
  );

  async function toggleFullScreen() {
    try {
      if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
      else await document.exitFullscreen();
    } catch {
      setError("Full-screen mode is not available in this browser.");
    }
  }

  async function closePresentation() {
    setPresentation(false);
    if (!document.fullscreenElement) return;
    try {
      await document.exitFullscreen();
    } catch {
      setError("Presentation closed, but the browser could not exit full-screen mode.");
    }
  }

  const presentationSections = [
    "Project Introduction",
    "Molecular Structure",
    "Chemical Interactions",
    "Adsorption & Desorption",
    "Material Exploration",
    "Scientific Graphs",
    "3D Process Overview",
    "Engineering Calculations",
    "Carbon Impact",
    "Limitations & Readiness",
  ];
  const visibleModules = modules.filter((module) => module.mode === visualizationMode);

  function changeVisualizationMode(mode: VisualizationMode) {
    setVisualizationMode(mode);
    setActiveModule(mode === "demonstration" ? "molecular" : "process");
  }

  function renderActiveModule() {
    if (activeModule === "molecular") {
      return (
        <div className="visualization-stage">
          <MolecularScene />
          <ProvenancePanel title="Molecular structure">
            CO₂ is shown as linear O=C=O, approximately 180°. This is an
            established structural illustration, not a molecular-dynamics result.
          </ProvenancePanel>
        </div>
      );
    }
    if (activeModule === "chemical") return <ChemicalExplorer />;
    if (activeModule === "graphs") return <ScientificChart runs={runs} loading={runsLoading} />;
    if (activeModule === "processflow") {
      return <VisualizationProcessFlow snapshot={snapshot} scenario={activeScenario} />;
    }
    if (activeModule === "optimization") return <OptimizationAndEconomicsView snapshot={snapshot} />;
    if (activeModule === "economics") return <OptimizationAndEconomicsView snapshot={snapshot} />;
    if (activeModule === "carbon") return <OptimizationAndEconomicsView snapshot={snapshot} />;
    if (activeModule === "process") {
      const currentSynthesis = processSynthesis && !processSynthesis.is_stale
        ? processSynthesis
        : null;
      return (
        <div className="process-explorer">
          {currentSynthesis?.equipment.length
            ? <PresentationPlant3D key={currentSynthesis.id} model={currentSynthesis} />
            : <div className="process-empty-inline">
                Not available for the selected scenario: {processSynthesis?.stale_reason ?? processSynthesis?.missing_inputs.join(" · ") ?? "no current persisted process synthesis with equipment records exists."}
              </div>}
          {currentSynthesis && (
            <p className="process-empty-inline">
              {currentSynthesis.equipment.length} persisted equipment records · {currentSynthesis.streams.length} persisted streams · {currentSynthesis.status.replace(/_/g, " ")}
            </p>
          )}
        </div>
      );
    }
    return (
      <div className="interactive-process-explorer">
        <div className="interactive-process-explorer__context">
          <label>
            Project
            <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
              <option value="">Select project</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>{project.name}</option>
              ))}
            </select>
          </label>
          <label>
            Scenario
            <select value={scenarioId} onChange={(event) => selectScenario(event.target.value)}>
              <option value="">Select scenario</option>
              {scenarios.map((scenario) => (
                <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
              ))}
            </select>
          </label>
        </div>
        {activeScenario ? (
          <div className="interactive-process-explorer__grid">
            <article>
              <ScientificStatus status="Engineering calculation" />
              <h3>Phase 1–4 calculation chain</h3>
              <p>Uses backend calculation APIs; missing inputs are reported rather than replaced.</p>
              <button
                type="button"
                className="process-primary-button"
                onClick={() => void runLiveEngineeringCalculations()}
                disabled={calculationRunning}
              >
                {calculationRunning ? "Running engineering calculations…" : "Run live engineering calculations"}
              </button>
            </article>
            {[
              "phase1_integrity_chain",
              "equipment_sizing",
              "phase4_engineering_tea",
            ].map((calculationType) => {
              const run = runs.find((item) => item.calculation_type === calculationType);
              return (
                <article key={calculationType}>
                  <ScientificStatus
                    status={
                      run?.status === "ready"
                        ? "Engineering calculation"
                        : run
                          ? "Unavailable"
                          : "Requires data"
                    }
                  />
                  <h3>{calculationType.replace(/_/g, " ")}</h3>
                  {!run ? (
                    <p>Run the live calculation chain to populate this result.</p>
                  ) : run.status === "blocked" ? (
                    <p>Missing: {run.missing_inputs.join(", ") || "Not reported"}</p>
                  ) : (
                    <>
                      {extractScalarResults(
                        run.results,
                        typeof run.results.currency === "string" ? run.results.currency : undefined,
                      ).slice(0, 14).map((result) => (
                        <p key={result.key}>
                          {result.label}: {result.value} {result.unit}
                        </p>
                      ))}
                    </>
                  )}
                  {run && (
                    <>
                      <p>Version: {run.calculation_version}</p>
                      {run.sources.length > 0 && (
                        <p>
                          Sources: {run.sources.map((source) =>
                            String(source.reference ?? source.source_id ?? "Source unavailable")
                          ).join("; ")}
                        </p>
                      )}
                      {run.warnings.length > 0 && <p>Warnings: {run.warnings.join(" ")}</p>}
                    </>
                  )}
                </article>
              );
            })}
            <article>
              <ScientificStatus status="Available" label="Project inputs" />
              <h3>Scenario inputs</h3>
              <pre>{JSON.stringify(activeScenario.input_snapshot, null, 2)}</pre>
            </article>
            <article>
              <ScientificStatus status="Engineering calculation" />
              <h3>Persisted calculation runs</h3>
              {runsLoading ? (
                <p role="status">Loading calculation history…</p>
              ) : runs.length === 0 ? (
                <p>No calculation runs exist for this scenario.</p>
              ) : runs.map((run) => (
                <div className="visualization-run" key={run.id}>
                  <strong>{run.calculation_type}</strong>
                  <span>{run.status}</span>
                  <small>{run.calculation_version} · {run.id}</small>
                </div>
              ))}
            </article>
          </div>
        ) : (
          <div className="process-empty-inline">Select a project and scenario to inspect traceable context.</div>
        )}
      </div>
    );
  }

  function presentationContent(index: number) {
    if (index === 1) return <MolecularScene mode="presentation" />;
    if (index === 2) return <ChemicalExplorer />;
    if (index === 3) return (
      <div className="presentation-adsorption">
        <div>
          <ScientificStatus status="Illustrative" />
          <h2>Conceptual adsorption/desorption</h2>
          <p>Use the controls to switch conceptual approach, adsorption, and desorption states. The motion is illustrative; no trajectory, kinetic, or experimentally validated mechanism is claimed.</p>
        </div>
        <ChemicalExplorer />
      </div>
    );
    if (index === 5) return <ScientificChart runs={runs} loading={runsLoading} />;
    if (index === 6) {
      return (
        processSynthesis && !processSynthesis.is_stale && processSynthesis.equipment.length
          ? <PresentationPlant3D key={processSynthesis.id} model={processSynthesis} />
          : <p className="process-empty-inline">Not available: no current persisted process synthesis exists for this project and scenario.</p>
      );
    }
    if (index === 7) {
      return (
        <div className="presentation-data">
          {runsLoading ? (
            <p role="status">Loading persisted calculation runs…</p>
          ) : runs.map((run) => (
            <article key={run.id}>
              <ScientificStatus status={run.status === "ready" ? "Engineering calculation" : "Unavailable"} />
              <h3>{run.calculation_type}</h3>
              <p>Run {run.id} · {run.calculation_version} · {run.created_at}</p>
              <p>Input SHA-256: {run.input_hash}</p>
              <pre>{JSON.stringify(run.results, null, 2)}</pre>
              <p>Method: {String(run.method.equation ?? "Unavailable")}</p>
              <p>Sources: {run.sources.map((source) => String(source.reference ?? source.source_id ?? "Source reference unavailable")).join("; ") || "Unavailable"}</p>
              <details>
                <summary>Inputs and assumptions</summary>
                <pre>{JSON.stringify({ input_snapshot: run.input_snapshot, assumptions: run.assumptions }, null, 2)}</pre>
              </details>
              {run.warnings.length > 0 && <p>Warnings: {run.warnings.join(" ")}</p>}
              {run.missing_inputs.length > 0 && <p>Missing: {run.missing_inputs.join(", ")}</p>}
            </article>
          ))}
          {!runsLoading && runs.length === 0 && <p>No persisted calculation runs exist for the selected scenario.</p>}
        </div>
      );
    }
    if (index === 8) {
      const impactRuns = runs.filter((run) =>
        run.calculation_type === "carbon_accounting" || run.calculation_type === "emissions",
      );
      return (
        <div className="presentation-data">
          <h2>Carbon Impact</h2>
          <p>Only persisted carbon-accounting and emissions runs are shown. No additional impact values are inferred.</p>
          {runsLoading && <p role="status">Loading persisted impact runs…</p>}
          {impactRuns.map((run) => (
            <article key={run.id}>
              <ScientificStatus status={run.status === "ready" ? "Engineering calculation" : "Unavailable"} />
              <h3>{run.calculation_type}</h3>
              <p>Run {run.id} · {run.calculation_version}</p>
              <p>Input SHA-256: {run.input_hash}</p>
              {run.status === "ready" ? (
                extractScalarResults(
                  run.results,
                  typeof run.results.currency === "string" ? run.results.currency : undefined,
                ).map((result) => (
                  <p key={result.key}>{result.label}: {result.value} {result.unit}</p>
                ))
              ) : (
                <p>Missing inputs: {run.missing_inputs.join(", ") || "not supplied by this run"}</p>
              )}
              <p>Warnings: {run.warnings.join(" ") || "None reported"}</p>
            </article>
          ))}
          {!runsLoading && impactRuns.length === 0 && (
            <p>No persisted carbon-accounting or emissions results exist for the selected scenario.</p>
          )}
        </div>
      );
    }
    if (index === 9) return (
      <div className="presentation-panel">
        <ScientificStatus status="Unavailable" />
        <h2>Limitations & Research Readiness</h2>
        <p>Energy balance, equipment sizing, capture optimization, economics, process simulation, and predictive modeling remain blocked or incomplete.</p>
        <strong>NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION.</strong>
      </div>
    );
    if (index === 4) return (
      <div className="presentation-panel">
        <ScientificStatus status="Literature-backed" />
        <h2>Gibson et al. 2015 Material Evidence</h2>
        <p>meso-AC-TETA(30): 274 m²/g; 0.46 cc/g; 1.15 mmol/g after 5 h at 75 °C and 0.1 bar CO₂.</p>
        <p>Source: Gibson et al., <em>The effect of pore structure on the CO₂ adsorption efficiency of polyamine impregnated porous carbons</em>, DOI: 10.1016/j.micromeso.2015.01.044.</p>
        <p>These are laboratory TGA conditions and observations, not industrial working capacity or pilot performance. The source record does not establish a table/page locator for this display.</p>
      </div>
    );
    return (
      <div className="presentation-panel">
        <ScientificStatus status="Available" />
        <h2>CARBONWISE</h2>
        <p>Scientific data infrastructure, owner-scoped process exploration, transparent engineering calculations, and evidence-based visualization.</p>
      </div>
    );
  }

  return (
    <>
      <section className="visualization-control-center">
        <div className="visualization-control-center__header">
          <div>
            <div className="section-kicker">SCIENTIFIC VISUALIZATION CONTROL CENTER</div>
            <h2>Explore chemistry and engineering without invented evidence</h2>
          </div>
          <div className="presentation-launch">
            <label>
              Start at section
              <select
                value={presentationStartSection}
                onChange={(event) => setPresentationStartSection(Number(event.target.value))}
              >
                {presentationSections.map((section, index) => (
                  <option key={section} value={index}>{section}</option>
                ))}
              </select>
            </label>
            <button
              className="button button--primary"
              type="button"
              onClick={() => {
                setPresentationSection(presentationStartSection);
                setPresentation(true);
              }}
            >
              Enter Presentation Mode
            </button>
          </div>
        </div>

        <div className="visualization-mode-switch" role="group" aria-label="Visualization operating mode">
          <button
            type="button"
            className={visualizationMode === "demonstration" ? "active" : ""}
            aria-pressed={visualizationMode === "demonstration"}
            onClick={() => changeVisualizationMode("demonstration")}
          >
            Scientific Demonstration Mode
          </button>
          <button
            type="button"
            className={visualizationMode === "engineering" ? "active" : ""}
            aria-pressed={visualizationMode === "engineering"}
            onClick={() => changeVisualizationMode("engineering")}
          >
            Engineering Calculation Mode
          </button>
          <p>
            {visualizationMode === "demonstration"
              ? "Illustrative molecular and process visuals are educational and are not engineering results."
              : "Only existing persisted calculations and project/scenario data are shown; no calculation is started here."}
          </p>
        </div>

        <div className="visualization-context-bar">
          <label>
            Project
            <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
              <option value="">Select project</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>{project.name}</option>
              ))}
            </select>
          </label>
          <label>
            Scenario
            <select value={scenarioId} onChange={(event) => selectScenario(event.target.value)}>
              <option value="">Select scenario</option>
              {scenarios.map((scenario) => (
                <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
              ))}
            </select>
          </label>
          <ScientificStatus
            status={activeScenario ? "Available" : "Requires data"}
            label={activeScenario ? "Project scenario selected" : "Select a project scenario"}
          />
          <button
            type="button"
            className="button button--secondary"
            disabled={!selectedProjectId || !scenarioId || snapshotLoading}
            onClick={() => setSnapshotRefreshKey((value) => value + 1)}
          >
            {snapshotLoading ? "Refreshing…" : "Refresh visualization data"}
          </button>
        </div>

        {error && <div className="process-error" role="alert">{error}</div>}
        {loading && <div className="process-empty-inline" role="status">Loading scientific context…</div>}

        <div className="visualization-module-grid">
          {visibleModules.map((module) => (
            <ModuleCard
              key={module.id}
              title={module.title}
              status={module.status}
              description={module.description}
              onOpen={() => setActiveModule(module.id)}
            />
          ))}
        </div>

        <div className="visualization-active-panel">
          {!presentation && renderActiveModule()}
        </div>
      </section>

      {presentation && (
        <div
          className="presentation-mode"
          ref={presentationDialogRef}
          role="dialog"
          aria-modal="true"
          aria-label="Scientific presentation mode"
          tabIndex={-1}
        >
          <header className="presentation-mode__header">
            <div>
              <span>{String(presentationSection + 1).padStart(2, "0")} / {String(presentationSections.length).padStart(2, "0")}</span>
              <strong>{presentationSections[presentationSection]}</strong>
            </div>
            <div>
              <button
                type="button"
                onClick={() => void toggleFullScreen()}
                aria-label={isFullscreen ? "Exit full screen" : "Enter full screen"}
              >
                {isFullscreen ? "Exit full screen" : "Full screen"}
              </button>
              <button type="button" onClick={() => void closePresentation()} aria-label="Exit presentation mode">Exit</button>
            </div>
          </header>
          <main className="presentation-mode__content">
            {error && <div className="presentation-mode__error" role="alert">{error}</div>}
            {presentationContent(presentationSection)}
          </main>
          <footer className="presentation-mode__footer">
            <button type="button" disabled={presentationSection === 0} onClick={() => setPresentationSection((value) => Math.max(0, value - 1))}>Previous</button>
            <nav aria-label="Presentation sections">
              {presentationSections.map((title, index) => (
                <button
                  key={title}
                  type="button"
                  className={index === presentationSection ? "active" : ""}
                  onClick={() => setPresentationSection(index)}
                  aria-label={`Go to ${title}`}
                  aria-current={index === presentationSection ? "step" : undefined}
                />
              ))}
            </nav>
            <button type="button" disabled={presentationSection === presentationSections.length - 1} onClick={() => setPresentationSection((value) => Math.min(presentationSections.length - 1, value + 1))}>Next</button>
          </footer>
        </div>
      )}
    </>
  );
}
