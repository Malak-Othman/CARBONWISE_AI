import {
  useEffect,
  useId,
  useMemo,
  useState,
  type FormEvent,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import {
  createCaptureTechnology,
  createGasStream,
  createGasStreamFromDataset,
  createProcessConfiguration,
  createProcessScenario,
  generateProjectScenarios,
  runProjectTechnologyScreening,
  createProcessSource,
  createReferenceCase,
  compareProcessScenarios,
  deleteProcessScenario,
  duplicateProcessScenario,
  runLangmuirIsotherm,
  runFreundlichIsotherm,
  runClausiusClapeyron,
  runDualExponentialKinetics,
  runErgunPressureDrop,
  getApiErrorMessage,
  listCaptureTechnologies,
  listDatasets,
  listGasStreams,
  listIndustries,
  listMaterials,
  listProcessConfigurations,
  listProcessScenarios,
  listProcessSources,
  listProcessingVersions,
  listReferenceCases,
  renameProcessScenario,
  saveProcessScenarioAnalysisInputs,
  runEngineeringCalculation,
  listEngineeringCalculations,
  listEngineeringEquations,
  listEngineeringModelRuns,
  generateProcessSynthesis,
  getProcessSynthesis,
  runEngineeringModel,
  uploadDataset,
  verifyReferenceParameter,
  type CaptureTechnology,
  type Dataset,
  type GasComponent,
  type GasStream,
  type GasStreamConditions,
  type Industry,
  type IndustryCode,
  type LiteratureParameter,
  type LiteratureReferenceCase,
  type Material,
  type ProcessClassification,
  type ProcessConfiguration,
  type ProcessMeasurement,
  type ProcessScenario,
  type ProcessSource,
  type ProcessedDataset,
  type Project,
  type CalculationRun,
  type EngineeringCalculationType,
  type GeneratedScenarioBatch,
  type ProjectTechnologyScreening,
  type EngineeringModelRun,
  type ProcessSynthesisRun,
  type EngineeringEquationRecord,
  type ScenarioComparisonResult,
  type VerificationStatus,
} from "./api";
import {
  ProcessEngineeringVisualizations,
  TechnologySelectionVisualizations,
} from "./ModuleEngineeringVisualizations";
import ProjectEngineeringBasis from "./ProjectEngineeringBasis";
import { selectActiveProcessData } from "./processDesignerData";

interface ProcessDesignerProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
  onNavigateToProjects: () => void;
  onNavigateToDataset: () => void;
  onNavigateToMaterials: () => void;
  isScientificReviewer: boolean;
}

const COMPONENTS = [
  ["co2", "CO2"],
  ["n2", "N2"],
  ["o2", "O2"],
  ["h2o", "H2O"],
  ["sox", "SOx"],
  ["nox", "NOx"],
  ["particulates", "Particulates"],
] as const;

const CONDITION_FIELDS = [
  ["gas_flow_rate", "Gas flow rate"],
  ["flow_reference_temperature", "Flow reference temperature"],
  ["flow_reference_pressure", "Flow reference pressure"],
  ["operating_temperature", "Operating temperature"],
  ["total_pressure", "Total pressure"],
  ["co2_partial_pressure", "CO2 partial pressure"],
  ["humidity", "Humidity"],
] as const;

type ComponentCode = (typeof COMPONENTS)[number][0];
type ConditionKey = (typeof CONDITION_FIELDS)[number][0];
type ValueDraft = { value: string; unit: string; unitSource: string };
type ComponentDraft = Record<ComponentCode, ValueDraft>;
type ConditionDraft = Record<ConditionKey, ValueDraft>;
type ColumnSelections = Record<ComponentCode | ConditionKey, string>;
type ColumnUnits = Record<ComponentCode | ConditionKey, string>;
type ColumnUnitSources = Record<ComponentCode | ConditionKey, string>;

const componentLabels = Object.fromEntries(COMPONENTS) as Record<
  ComponentCode,
  string
>;
const conditionLabels = Object.fromEntries(CONDITION_FIELDS) as Record<
  ConditionKey,
  string
>;

function blankComponentDraft(): ComponentDraft {
  return Object.fromEntries(
    COMPONENTS.map(([code]) => [code, { value: "", unit: "", unitSource: "" }]),
  ) as ComponentDraft;
}

function blankConditionDraft(): ConditionDraft {
  return Object.fromEntries(
    CONDITION_FIELDS.map(([key]) => [key, { value: "", unit: "", unitSource: "" }]),
  ) as ConditionDraft;
}

function measurementText(value: unknown): string {
  if (typeof value !== "object" || value === null || !("value" in value)) {
    return "Unavailable";
  }
  const measurement = value as Record<string, unknown>;
  const measuredValue = measurement.value;
  const unit = measurement.unit;
  if (measuredValue === null || measuredValue === undefined || measuredValue === "") {
    return "Unavailable";
  }
  return `${String(measuredValue)}${unit ? ` ${String(unit)}` : ""}`;
}

function measurementSource(value: unknown): string {
  if (typeof value !== "object" || value === null || !("source_reference" in value)) {
    return "Source not stated";
  }
  const source = value.source_reference;
  return typeof source === "string" && source ? source : "Source not stated";
}

function blankColumnSelections(): ColumnSelections {
  return Object.fromEntries(
    [...COMPONENTS, ...CONDITION_FIELDS].map(([key]) => [key, ""]),
  ) as ColumnSelections;
}

function blankColumnUnits(): ColumnUnits {
  return Object.fromEntries(
    [...COMPONENTS, ...CONDITION_FIELDS].map(([key]) => [key, ""]),
  ) as ColumnUnits;
}

function blankColumnUnitSources(): ColumnUnitSources {
  return Object.fromEntries(
    [...COMPONENTS, ...CONDITION_FIELDS].map(([key]) => [key, ""]),
  ) as ColumnUnitSources;
}

function toMeasurement(value: string, unit: string, unitSource: string): ProcessMeasurement {
  const present = value.trim().length > 0;
  return {
    value: present ? value : null,
    unit: unit.trim() || null,
    unit_source: unitSource.trim() || null,
    basis: null,
    data_classification: "user_input",
    verification_status: present ? "user_supplied" : "missing",
    source_reference: null,
  };
}

function measurementSet(conditions: ConditionDraft): GasStreamConditions {
  return {
    gas_flow_rate: toMeasurement(
      conditions.gas_flow_rate.value,
      conditions.gas_flow_rate.unit,
      conditions.gas_flow_rate.unitSource,
    ),
    flow_reference_temperature: toMeasurement(
      conditions.flow_reference_temperature.value,
      conditions.flow_reference_temperature.unit,
      conditions.flow_reference_temperature.unitSource,
    ),
    flow_reference_pressure: toMeasurement(
      conditions.flow_reference_pressure.value,
      conditions.flow_reference_pressure.unit,
      conditions.flow_reference_pressure.unitSource,
    ),
    operating_temperature: toMeasurement(
      conditions.operating_temperature.value,
      conditions.operating_temperature.unit,
      conditions.operating_temperature.unitSource,
    ),
    total_pressure: toMeasurement(
      conditions.total_pressure.value,
      conditions.total_pressure.unit,
      conditions.total_pressure.unitSource,
    ),
    co2_partial_pressure: toMeasurement(
      conditions.co2_partial_pressure.value,
      conditions.co2_partial_pressure.unit,
      conditions.co2_partial_pressure.unitSource,
    ),
    humidity: toMeasurement(
      conditions.humidity.value,
      conditions.humidity.unit,
      conditions.humidity.unitSource,
    ),
    wet_dry_basis: "unknown",
  };
}

function warningKey(value: string) {
  return value.toLowerCase().replace(/_/g, " ");
}

export function PersistedProcessPFD({
  synthesis,
}: {
  synthesis: ProcessSynthesisRun | null;
}) {
  const markerPrefix = useId().replace(/:/g, "");
  const [selectedTag, setSelectedTag] = useState("");
  const [zoom, setZoom] = useState(1);
  const equipment = synthesis?.equipment ?? [];
  const streams = synthesis?.streams ?? [];
  const operations = synthesis?.unit_operations ?? [];
  const selectedEquipment = equipment.find((item) => String(item.tag) === selectedTag) ?? null;
  const selectedStream = streams.find((item) => String(item.tag) === selectedTag) ?? null;

  if (!synthesis || synthesis.is_stale || equipment.length === 0) {
    return (
      <section className="engineering-pfd engineering-pfd--empty">
        <div className="engineering-pfd__empty-icon">PFD</div>
        <h3>Process flow diagram unavailable</h3>
        <p>{synthesis?.is_stale
          ? synthesis.stale_reason ?? "The persisted process synthesis is stale and must be regenerated."
          : synthesis?.missing_inputs.join(" · ") || "No persisted equipment records are available for this scenario."}</p>
      </section>
    );
  }

  const equipmentCount = equipment.length;
  const twoRows = equipmentCount >= 4;
  const colsPerRow = twoRows ? Math.ceil(equipmentCount / 2) : Math.max(equipmentCount, 1);
  const colSpacing = 228;
  const startX = 96;
  const rowYs = twoRows ? [132, 344] : [180];

  const equipmentMeta = equipment.map((item, index) => {
    const kind = `${String(item.equipment_type)} ${String(item.service ?? "")}`.toLowerCase();
    const isColumn = kind.includes("bed") || /absorber|stripper|desorber|column/.test(kind);
    const width = isColumn ? 92 : 112;
    const height = isColumn ? 136 : 72;
    const row = twoRows ? Math.floor(index / colsPerRow) : 0;
    const col = twoRows ? index % colsPerRow : index;
    const cx = startX + col * colSpacing + 56;
    const cy = rowYs[row] + (isColumn ? 58 : 48);
    return {
      item,
      index,
      kind,
      isColumn,
      width,
      height,
      x: cx - width / 2,
      y: cy - height / 2,
      cx,
      cy,
      row,
      col,
    };
  });

  const contentWidth = Math.max(760, startX * 2 + (colsPerRow - 1) * colSpacing + 112);
  const contentHeight = twoRows ? 545 : 365;

  const equipmentIndexByEndpoint = new Map<string, number>();
  const indexByTag = new Map(equipment.map((item, index) => [String(item.tag), index]));
  equipment.forEach((item, index) => {
    equipmentIndexByEndpoint.set(String(item.equipment_id ?? ""), index);
  });
  operations.forEach((operation) => {
    const operationId = String(operation.id ?? "");
    const equipmentIndex = indexByTag.get(String(operation.tag ?? ""));
    if (operationId && equipmentIndex !== undefined) {
      equipmentIndexByEndpoint.set(operationId, equipmentIndex);
    }
  });

  const connections = streams.flatMap((stream, index) => {
    const fromId = typeof stream.from_unit_id === "string" ? stream.from_unit_id : "";
    const toId = typeof stream.to_unit_id === "string" ? stream.to_unit_id : "";
    const fromIndex = fromId ? equipmentIndexByEndpoint.get(fromId) : undefined;
    const toIndex = toId ? equipmentIndexByEndpoint.get(toId) : undefined;
    if ((!fromId && !toId) || (fromId && fromIndex === undefined) || (toId && toIndex === undefined)) {
      return [];
    }
    const fromNode = fromIndex !== undefined ? equipmentMeta[fromIndex] : null;
    const toNode = toIndex !== undefined ? equipmentMeta[toIndex] : null;
    const offsetLane = ((index % 3) - 1) * 18;

    let pathD = "";
    let labelX = contentWidth / 2;
    let labelY = 120;

    if (fromNode && toNode) {
      const sameRow = fromNode.row === toNode.row;
      const adjacentForward = sameRow && toNode.col === fromNode.col + 1;
      if (adjacentForward) {
        const sx = fromNode.x + fromNode.width;
        const sy = fromNode.cy + offsetLane * 0.45;
        const ex = toNode.x;
        const ey = toNode.cy + offsetLane * 0.45;
        const midX = (sx + ex) / 2;
        pathD = sy === ey ? `M${sx} ${sy} H${ex}` : `M${sx} ${sy} H${midX} V${ey} H${ex}`;
        labelX = midX;
        labelY = (sy + ey) / 2 - 14;
      } else if (sameRow) {
        const sx = fromNode.cx;
        const sy = fromNode.y;
        const ex = toNode.cx;
        const ey = toNode.y;
        const laneY = Math.min(sy, ey) - 42 - (index % 3) * 16;
        pathD = `M${sx} ${sy} V${laneY} H${ex} V${ey}`;
        labelX = (sx + ex) / 2;
        labelY = laneY - 12;
      } else {
        const sx = fromNode.x + fromNode.width;
        const sy = fromNode.cy;
        const ex = toNode.x;
        const ey = toNode.cy;
        const dropY = (fromNode.cy + toNode.cy) / 2 + offsetLane * 0.6;
        const exitX = sx + 30;
        const entryX = ex - 30;
        pathD = `M${sx} ${sy} H${exitX} V${dropY} H${entryX} V${ey} H${ex}`;
        labelX = (exitX + entryX) / 2;
        labelY = dropY - 12;
      }
    } else if (toNode) {
      const sx = Math.max(16, toNode.x - 76);
      const sy = toNode.cy + offsetLane * 0.5;
      pathD = `M${sx} ${sy} H${toNode.x}`;
      labelX = (sx + toNode.x) / 2;
      labelY = sy - 14;
    } else if (fromNode) {
      const sx = fromNode.x + fromNode.width;
      const sy = fromNode.cy + offsetLane * 0.5;
      const ex = Math.min(contentWidth - 16, sx + 76);
      pathD = `M${sx} ${sy} H${ex}`;
      labelX = (sx + ex) / 2;
      labelY = sy - 14;
    }

    return [{
      stream,
      index,
      pathD,
      labelX,
      labelY,
    }];
  });

  const viewWidth = contentWidth / zoom;
  const viewHeight = contentHeight / zoom;
  const viewX = (contentWidth - viewWidth) / 2;
  const viewY = (contentHeight - viewHeight) / 2;
  const viewBox = `${viewX} ${viewY} ${viewWidth} ${viewHeight}`;

  return (
    <section className="engineering-pfd cw-pfd-shell">
      <div className="engineering-pfd__toolbar">
        <div>
          <span>PROCESS FLOW DIAGRAM</span>
          <h3>Persisted process topology</h3>
        </div>
        <div className="engineering-pfd__toolbar-actions">
          <button type="button" onClick={() => setZoom((value) => Math.max(1, value - 0.25))} aria-label="Zoom out">-</button>
          <button type="button" onClick={() => setZoom(1)} aria-label="Fit to screen">Fit</button>
          <button type="button" onClick={() => setZoom((value) => Math.min(2, value + 0.25))} aria-label="Zoom in">+</button>
          <div className="engineering-pfd__status">
            <i className={synthesis.status.includes("ready") || synthesis.status.includes("warnings") ? "ready" : "blocked"} />
            {synthesis.status.replace(/_/g, " ").toUpperCase()}
          </div>
        </div>
      </div>
      <div className="engineering-pfd__workspace">
        <div className="engineering-pfd__canvas-column">
          <div className="engineering-pfd__canvas">
            <svg viewBox={viewBox} role="img" aria-label="Persisted process flow diagram">
              <defs>
                <marker id={`${markerPrefix}-arrow-feed`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#315ee8" />
                </marker>
                <marker id={`${markerPrefix}-arrow-co2`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#16856e" />
                </marker>
                <marker id={`${markerPrefix}-arrow-cooling`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#0891b2" />
                </marker>
                <marker id={`${markerPrefix}-arrow-thermal`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="#d28a2e" />
                </marker>
                <linearGradient id={`${markerPrefix}-shell`} x1="0" x2="1">
                  <stop offset="0" stopColor="#d9e1e7" />
                  <stop offset="0.48" stopColor="#f9fbfc" />
                  <stop offset="1" stopColor="#bdc9d2" />
                </linearGradient>
              </defs>

              <g className="cw-pfd-zones">
                <rect x="26" y="42" width={contentWidth - 52} height={twoRows ? 222 : 284} rx="16" />
                <text x="44" y="64">FEED CONDITIONING &amp; CO₂ CAPTURE</text>
                {twoRows && (
                  <>
                    <rect x="26" y="280" width={contentWidth - 52} height="228" rx="16" />
                    <text x="44" y="302">REGENERATION, RECOVERY &amp; COMPRESSION</text>
                  </>
                )}
              </g>

              {connections.map(({ stream, index, pathD, labelX, labelY }) => {
                const label = `${String(stream.tag ?? "")} ${String(stream.name ?? "")}`.toLowerCase();
                const isCo2 = /co2|product|captured/.test(label);
                const isCooling = /cooling|water|cw/.test(label);
                const isThermal = /steam|thermal|heating|stm|regen/.test(label);
                const lineClass = isCo2
                  ? "pfd-line--co2"
                  : isCooling
                    ? "pfd-line--cooling"
                    : isThermal
                      ? "pfd-line--thermal"
                      : "pfd-line--feed";
                const marker = isCo2
                  ? `${markerPrefix}-arrow-co2`
                  : isCooling
                    ? `${markerPrefix}-arrow-cooling`
                    : isThermal
                      ? `${markerPrefix}-arrow-thermal`
                      : `${markerPrefix}-arrow-feed`;
                const streamTag = String(stream.tag ?? stream.name ?? `S-${index + 1}`);
                return (
                  <g
                    key={String(stream.stream_id ?? index)}
                    className={`pfd-stream-label ${selectedTag === String(stream.tag) ? "is-active" : ""}`}
                    role="button"
                    tabIndex={0}
                    aria-label={`Select stream ${String(stream.tag ?? stream.name ?? index + 1)}`}
                    onClick={() => setSelectedTag(String(stream.tag ?? ""))}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        setSelectedTag(String(stream.tag ?? ""));
                      }
                    }}
                  >
                    <path d={pathD} className={`pfd-line ${lineClass}`} markerEnd={`url(#${marker})`} />
                    <g className="cw-pfd-stream-pill" transform={`translate(${labelX} ${labelY})`}>
                      <rect x="-38" y="-11" width="76" height="22" rx="11" />
                      <text x="0" y="3.5" textAnchor="middle">{streamTag.slice(0, 12)}</text>
                    </g>
                  </g>
                );
              })}

              {equipmentMeta.map(({ item, kind, isColumn, x, y, width, height, cx, cy }) => {
                const active = String(item.tag) === selectedTag;
                const select = () => setSelectedTag(String(item.tag));
                const accessibility = {
                  className: `pfd-node ${active ? "is-active" : ""}`,
                  role: "button" as const,
                  tabIndex: 0,
                  "aria-label": `Select equipment ${String(item.tag)} ${String(item.service ?? item.equipment_type)}`,
                  onClick: select,
                  onKeyDown: (event: ReactKeyboardEvent<SVGGElement>) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      select();
                    }
                  },
                };
                const shellFill = active ? undefined : `url(#${markerPrefix}-shell)`;

                if (isColumn || kind.includes("bed")) {
                  return (
                    <g key={String(item.equipment_id)} {...accessibility}>
                      <rect x={x} y={y} width={width} height={height} rx={28} fill={shellFill} className="cw-pfd-column" />
                      <ellipse cx={cx} cy={y + 10} rx={width / 2 - 8} ry={10} className="cw-pfd-head" />
                      <ellipse cx={cx} cy={y + height - 10} rx={width / 2 - 8} ry={10} className="cw-pfd-head" />
                      {[0.28, 0.42, 0.56, 0.70].map((ratio) => (
                        <path
                          key={ratio}
                          d={`M${x + 18} ${y + height * ratio} L${cx} ${y + height * ratio - 8} L${x + width - 18} ${y + height * ratio}`}
                          className="cw-pfd-internal"
                        />
                      ))}
                    </g>
                  );
                }
                if (/blower|fan|compress/.test(kind)) {
                  return (
                    <g key={String(item.equipment_id)} {...accessibility}>
                      <circle cx={cx - 8} cy={cy} r={28} fill={shellFill} className="cw-pfd-vessel" />
                      <path
                        d={`M${cx - 8} ${cy - 20} V${cy + 20} M${cx - 26} ${cy} H${cx + 10} M${cx - 21} ${cy - 13} L${cx + 5} ${cy + 13}`}
                        className="cw-pfd-internal"
                      />
                      <rect x={x + width * 0.74} y={cy - 10} width="22" height="20" rx="5" className="cw-pfd-motor" />
                    </g>
                  );
                }
                if (/heater|cooler|exchanger|reboiler|condenser/.test(kind)) {
                  return (
                    <g key={String(item.equipment_id)} {...accessibility}>
                      <rect x={x} y={y + 8} width={width} height={height - 16} rx={16} fill={shellFill} className="cw-pfd-exchanger" />
                      {[0.32, 0.47, 0.62].map((ratio) => (
                        <line key={ratio} x1={x + 14} y1={y + height * ratio} x2={x + width - 14} y2={y + height * ratio} className="cw-pfd-internal" />
                      ))}
                      {kind.includes("reboiler") && (
                        <path d={`M${x + 20} ${y + height * 0.78} H${x + width - 20}`} className="cw-pfd-level" />
                      )}
                    </g>
                  );
                }
                if (kind.includes("pump")) {
                  return (
                    <g key={String(item.equipment_id)} {...accessibility}>
                      <circle cx={cx - 10} cy={cy} r={24} className="cw-pfd-pump" />
                      <circle cx={cx - 10} cy={cy} r={7} className="cw-pfd-pump-hub" />
                      <rect x={x + width * 0.66} y={cy - 9} width="24" height="18" rx="6" className="cw-pfd-motor" />
                    </g>
                  );
                }
                return (
                  <g key={String(item.equipment_id)} {...accessibility}>
                    <rect x={x} y={y + 8} width={width} height={height - 16} rx={(height - 16) / 2} fill={shellFill} className="cw-pfd-vessel" />
                    <line x1={x + 18} y1={cy} x2={x + width - 18} y2={cy} className="cw-pfd-level" />
                  </g>
                );
              })}

              {equipmentMeta.map(({ item, cx, y, height }) => (
                <g key={`label-${String(item.equipment_id)}`} className="pfd-label" pointerEvents="none">
                  <text x={cx} y={y + height + 20} textAnchor="middle">{String(item.tag)}</text>
                  <text x={cx} y={y + height + 36} textAnchor="middle">
                    {String(item.service ?? item.equipment_type).slice(0, 26)}
                  </text>
                </g>
              ))}
            </svg>
          </div>
          <div className="demo-pfd__legend cw-pfd-legend">
            <span><i className="demo-legend-gas" /> Flue gas / feed</span>
            <span><i className="demo-legend-liquid" /> CO₂ product / solvent loop</span>
            <span><i className="demo-legend-utility" /> Thermal / steam utility</span>
            <span>{equipment.length} equipment · {streams.length} streams</span>
          </div>
        </div>
        <aside className="engineering-pfd__properties">
          {selectedEquipment ? (
            <>
              <span>EQUIPMENT RECORD</span>
              <h3>{String(selectedEquipment.tag)}</h3>
              <p>{String(selectedEquipment.service ?? selectedEquipment.equipment_type)}</p>
              <dl>
                {Object.entries(selectedEquipment).slice(2).map(([key, value]) => (
                  <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{typeof value === "object" ? JSON.stringify(value) : String(value)}</dd></div>
                ))}
              </dl>
            </>
          ) : selectedStream ? (
            <>
              <span>STREAM RECORD</span>
              <h3>{String(selectedStream.tag)}</h3>
              <dl>
                {Object.entries(selectedStream).map(([key, value]) => (
                  <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{typeof value === "object" ? JSON.stringify(value) : String(value)}</dd></div>
                ))}
              </dl>
            </>
          ) : (
            <>
              <span>PROCESS SELECTION</span>
              <h3>Select equipment or stream</h3>
              <p>Choose a unit in the PFD to inspect persisted sizing, duty, power, and source status.</p>
              <div className="engineering-pfd__metrics">
                <span>{equipment.length} equipment</span>
                <span>{streams.length} streams</span>
                <span>{connections.length} streams with recorded endpoints</span>
              </div>
            </>
          )}
        </aside>
      </div>
      {streams.length > 0 && (
        <div className="engineering-pfd__stream-list" aria-label="Persisted process streams">
          <strong>Persisted streams</strong>
          {streams.map((stream, index) => (
            <button
              type="button"
              key={String(stream.stream_id ?? index)}
              className={selectedTag === String(stream.tag) ? "is-active" : ""}
              onClick={() => setSelectedTag(String(stream.tag ?? ""))}
            >
              <span>{String(stream.tag ?? `Stream ${index + 1}`)}</span>
              <span>{String(stream.name ?? stream.phase ?? "Service not available")}</span>
              <small>{stream.from_unit_id || stream.to_unit_id ? `${String(stream.from_unit_id ?? "External")} → ${String(stream.to_unit_id ?? "External")}` : "No unit endpoints recorded"}</small>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

export default function ProcessDesigner({
  projects,
  selectedProjectId,
  onSelectProject,
  onUnsavedChangesChange,
  activeScenarioId,
  onSelectActiveScenario,
  onNavigateToProjects,
  onNavigateToDataset,
  onNavigateToMaterials,
  isScientificReviewer,
}: ProcessDesignerProps) {
  const [industries, setIndustries] = useState<Industry[]>([]);
  const [technologies, setTechnologies] = useState<CaptureTechnology[]>([]);
  const [sources, setSources] = useState<ProcessSource[]>([]);
  const [gasStreams, setGasStreams] = useState<GasStream[]>([]);
  const [referenceCases, setReferenceCases] = useState<LiteratureReferenceCase[]>([]);
  const [configurations, setConfigurations] = useState<ProcessConfiguration[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [processedVersions, setProcessedVersions] = useState<ProcessedDataset[]>([]);
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [calculationRuns, setCalculationRuns] = useState<CalculationRun[]>([]);
  const [equationCatalog, setEquationCatalog] = useState<EngineeringEquationRecord[]>([]);
  const [runningCalculation, setRunningCalculation] = useState<string | null>(null);
  const [adsorptionModelJson, setAdsorptionModelJson] = useState("{}");
  const [adsorptionModelResult, setAdsorptionModelResult] = useState<Record<string, unknown> | null>(null);
  const [selectedProject, setSelectedProject] = useState("");
  const [industryCode, setIndustryCode] = useState<IndustryCode | "">("");
  const [sourceId, setSourceId] = useState("");
  const [gasStreamId, setGasStreamId] = useState("");
  const [referenceCaseId, setReferenceCaseId] = useState("");
  const [technologyCode, setTechnologyCode] = useState("");
  const [configurationId, setConfigurationId] = useState("");
  const [materialId, setMaterialId] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [sourceCategory, setSourceCategory] = useState("");
  const [sourceLocation, setSourceLocation] = useState("");
  const [sourceOperator, setSourceOperator] = useState("");
  const [streamName, setStreamName] = useState("");
  const [compositionBasis, setCompositionBasis] = useState<"wet" | "dry" | "unknown">("unknown");
  const [componentDraft, setComponentDraft] = useState<ComponentDraft>(blankComponentDraft);
  const [conditionDraft, setConditionDraft] = useState<ConditionDraft>(blankConditionDraft);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [datasetId, setDatasetId] = useState("");
  const [processedDatasetId, setProcessedDatasetId] = useState("");
  const [sourceRow, setSourceRow] = useState("2");
  const [importStreamName, setImportStreamName] = useState("");
  const [columnSelections, setColumnSelections] = useState<ColumnSelections>(blankColumnSelections);
  const [columnUnits, setColumnUnits] = useState<ColumnUnits>(blankColumnUnits);
  const [columnUnitSources, setColumnUnitSources] = useState<ColumnUnitSources>(blankColumnUnitSources);
  const [referenceName, setReferenceName] = useState("");
  const [referenceDoi, setReferenceDoi] = useState("");
  const [referenceUrl, setReferenceUrl] = useState("");
  const [referenceCitation, setReferenceCitation] = useState("");
  const [parameterName, setParameterName] = useState("");
  const [parameterValue, setParameterValue] = useState("");
  const [parameterUnit, setParameterUnit] = useState("");
  const [parameterUnitSource, setParameterUnitSource] = useState("");
  const [parameterDefinition, setParameterDefinition] = useState("");
  const [parameterBasis, setParameterBasis] = useState("");
  const [parameterPage, setParameterPage] = useState("");
  const [parameterTable, setParameterTable] = useState("");
  const [parameterFigure, setParameterFigure] = useState("");
  const [parameterConditions, setParameterConditions] = useState("{}");
  const [technologyName, setTechnologyName] = useState("");
  const [configurationName, setConfigurationName] = useState("");
  const [adsorberType, setAdsorberType] = useState("");
  const [cycleMetadata, setCycleMetadata] = useState("{}");
  const [operatingConditions, setOperatingConditions] = useState("{}");
  const [engineeringAnalysisJsons, setEngineeringAnalysisJsons] = useState<Record<string, string>>({});
  const [scenarioName, setScenarioName] = useState("");
  const [scenarioNotes, setScenarioNotes] = useState("");
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [engineeringComparison, setEngineeringComparison] =
    useState<ScenarioComparisonResult | null>(null);
  const [engineeringComparisonError, setEngineeringComparisonError] =
    useState<string | null>(null);
  const [technologyScreening, setTechnologyScreening] =
    useState<ProjectTechnologyScreening | null>(null);
  const [technologyScreeningLoading, setTechnologyScreeningLoading] = useState(false);
  const [technologyScreeningError, setTechnologyScreeningError] = useState<string | null>(null);
  const [engineeringModelRuns, setEngineeringModelRuns] = useState<EngineeringModelRun[]>([]);
  const [processSynthesis, setProcessSynthesis] = useState<ProcessSynthesisRun | null>(null);
  const [processSynthesisLoading, setProcessSynthesisLoading] = useState(false);
  const [processSynthesisError, setProcessSynthesisError] = useState<string | null>(null);
  const [generationResult, setGenerationResult] = useState<GeneratedScenarioBatch | null>(null);
  const [generatingScenarios, setGeneratingScenarios] = useState(false);
  const [renameValues, setRenameValues] = useState<Record<string, string>>({});
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [loadedProjectId, setLoadedProjectId] = useState<string | null>(null);
  const [savingAction, setSavingAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listEngineeringEquations()
      .then((records) => {
        if (active) setEquationCatalog(records);
      })
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      });
    return () => {
      active = false;
    };
  }, []);

  const hasUnsavedInputs = useMemo(() => {
    const textDrafts = [
      sourceName,
      sourceCategory,
      sourceLocation,
      sourceOperator,
      streamName,
      importStreamName,
      referenceName,
      referenceDoi,
      referenceUrl,
      referenceCitation,
      parameterName,
      parameterValue,
      parameterUnit,
      parameterUnitSource,
      parameterDefinition,
      parameterBasis,
      parameterPage,
      parameterTable,
      parameterFigure,
      technologyName,
      configurationName,
      adsorberType,
      scenarioName,
      scenarioNotes,
    ];
    const componentInputs = Object.values(componentDraft).some((draft) =>
      [draft.value, draft.unit, draft.unitSource].some((value) => value.trim()),
    );
    const conditionInputs = Object.values(conditionDraft).some((draft) =>
      [draft.value, draft.unit, draft.unitSource].some((value) => value.trim()),
    );
    const importMappings = Object.values(columnSelections).some(Boolean) ||
      Object.values(columnUnits).some(Boolean) ||
      Object.values(columnUnitSources).some(Boolean);
    const uncommittedRename = Object.entries(renameValues).some(
      ([scenarioId, value]) =>
        scenarios.find((scenario) => scenario.id === scenarioId)?.name !== value.trim(),
    );
    return (
      textDrafts.some((value) => value.trim()) ||
      componentInputs ||
      conditionInputs ||
      importMappings ||
      uncommittedRename ||
      Object.values(reviewNotes).some((value) => value.trim()) ||
      (parameterConditions.trim() !== "{}" && parameterConditions.trim() !== "") ||
      (cycleMetadata.trim() !== "{}" && cycleMetadata.trim() !== "") ||
      (operatingConditions.trim() !== "{}" && operatingConditions.trim() !== "")
      || Object.values(engineeringAnalysisJsons).some(
        (value) => value.trim() !== "{}" && value.trim() !== "",
      )
    );
  }, [
    adsorberType,
    columnSelections,
    columnUnitSources,
    columnUnits,
    componentDraft,
    conditionDraft,
    cycleMetadata,
    engineeringAnalysisJsons,
    importStreamName,
    operatingConditions,
    parameterBasis,
    parameterConditions,
    parameterDefinition,
    parameterFigure,
    parameterName,
    parameterPage,
    parameterTable,
    parameterUnit,
    parameterUnitSource,
    parameterValue,
    referenceCitation,
    referenceDoi,
    referenceName,
    referenceUrl,
    renameValues,
    reviewNotes,
    scenarioName,
    scenarioNotes,
    scenarios,
    sourceCategory,
    sourceLocation,
    sourceName,
    sourceOperator,
    streamName,
    technologyName,
    configurationName,
  ]);

  useEffect(() => {
    onUnsavedChangesChange("process-designer", hasUnsavedInputs);
    return () => onUnsavedChangesChange("process-designer", false);
  }, [hasUnsavedInputs, onUnsavedChangesChange]);

  useEffect(() => {
    if (projects.length === 0) {
      if (selectedProjectId !== null) onSelectProject(null);
      setSelectedProject("");
      return;
    }
    if (
      !selectedProjectId ||
      !projects.some((project) => project.id === selectedProjectId)
    ) {
      onSelectProject(projects[0].id);
      setSelectedProject(projects[0].id);
      return;
    }
    setSelectedProject(selectedProjectId);
  }, [onSelectProject, projects, selectedProjectId]);

  useEffect(() => {
    setLoadedProjectId(null);
    if (!selectedProject) {
      setLoading(false);
      setSources([]);
      setGasStreams([]);
      setReferenceCases([]);
      setConfigurations([]);
      setMaterials([]);
      setDatasets([]);
      setScenarios([]);
      setCalculationRuns([]);
      setTechnologies([]);
      setIndustries([]);
      return;
    }
    let active = true;
    setSources([]);
    setGasStreams([]);
    setReferenceCases([]);
    setConfigurations([]);
    setMaterials([]);
    setDatasets([]);
    setScenarios([]);
    setCalculationRuns([]);
    setSourceId("");
    setGasStreamId("");
    setReferenceCaseId("");
    setConfigurationId("");
    setMaterialId("");
    setLoading(true);
    setError(null);
    setNotice(null);
    setCompareIds([]);
    Promise.all([
      listIndustries(),
      listCaptureTechnologies(selectedProject),
      listProcessSources(selectedProject),
      listGasStreams(selectedProject),
      listReferenceCases(selectedProject),
      listProcessConfigurations(selectedProject),
      listMaterials(selectedProject),
      listDatasets(selectedProject),
      listProcessScenarios(selectedProject),
    ])
      .then(
        ([
          industryRows,
          technologyRows,
          sourceRows,
          streamRows,
          referenceRows,
          configurationRows,
          materialRows,
          datasetRows,
          scenarioRows,
        ]) => {
          if (!active) return;
          setIndustries(industryRows);
          setTechnologies(technologyRows);
          setSources(sourceRows);
          setGasStreams(streamRows);
          setReferenceCases(referenceRows);
          setConfigurations(configurationRows);
          setMaterials(materialRows);
          setDatasets(datasetRows);
          setScenarios(scenarioRows);
          setLoadedProjectId(selectedProject);
          setTechnologyCode((current) =>
            technologyRows.some((item) => item.code === current) ? current : "",
          );
        },
      )
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedProject]);

  useEffect(() => {
    if (!selectedProject || !datasetId) {
      setProcessedVersions([]);
      setProcessedDatasetId("");
      return;
    }
    let active = true;
    listProcessingVersions(selectedProject, datasetId)
      .then((versions) => {
        if (!active) return;
        setProcessedVersions(versions);
        setProcessedDatasetId((current) =>
          versions.some((version) => version.id === current)
            ? current
            : versions[0]?.id ?? "",
        );
      })
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      });
    return () => {
      active = false;
    };
  }, [datasetId, selectedProject]);

  const selectedVersion = useMemo(
    () => processedVersions.find((version) => version.id === processedDatasetId) ?? null,
    [processedDatasetId, processedVersions],
  );
  const comparisonScenarios = useMemo(
    () => scenarios.filter(
      (scenario) => scenario.project_id === selectedProject && compareIds.includes(scenario.id),
    ),
    [compareIds, scenarios, selectedProject],
  );
  const projectDataReady =
    Boolean(selectedProject) &&
    selectedProject === selectedProjectId &&
    loadedProjectId === selectedProject &&
    projects.some((project) => project.id === selectedProject);
  const activeProcessData = projectDataReady
    ? selectActiveProcessData({
        projectId: selectedProject,
        scenarioId: activeScenarioId,
        scenarios,
        sources,
        gasStreams,
        configurations,
        materials,
        runs: calculationRuns,
      })
    : {
        scenario: null,
        source: null,
        gasStream: null,
        configuration: null,
        material: null,
        runs: [],
      };
  const activeScenario = activeProcessData.scenario;
  const activeScenarioStream = activeProcessData.gasStream;
  const activeScenarioConfiguration = activeProcessData.configuration;
  const activeScenarioSource = activeProcessData.source;
  const activeScenarioMaterial = activeProcessData.material;

  useEffect(() => {
    if (!projectDataReady) {
      setTechnologyScreening(null);
      setGenerationResult(null);
      setTechnologyScreeningError(null);
      setTechnologyScreeningLoading(false);
      return;
    }
    let active = true;
    setTechnologyScreening(null);
    setTechnologyScreeningError(null);
    setTechnologyScreeningLoading(true);
    void runProjectTechnologyScreening(selectedProject, activeScenario?.id ?? null)
      .then((result) => {
        if (active) setTechnologyScreening(result);
      })
      .catch((requestError: unknown) => {
        if (active) setTechnologyScreeningError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setTechnologyScreeningLoading(false);
      });
    void listEngineeringModelRuns(selectedProject, activeScenario?.id ?? null)
      .then((runs) => {
        if (active) setEngineeringModelRuns(runs);
      })
      .catch(() => {
        if (active) setEngineeringModelRuns([]);
      });
    if (activeScenario) {
      setProcessSynthesisLoading(true);
      setProcessSynthesisError(null);
      void getProcessSynthesis(selectedProject, activeScenario.id)
        .then((result) => {
          if (active) setProcessSynthesis(result);
        })
        .catch(() => {
          if (active) {
            setProcessSynthesis(null);
          }
        })
        .finally(() => {
          if (active) setProcessSynthesisLoading(false);
        });
    } else {
      setProcessSynthesis(null);
      setProcessSynthesisLoading(false);
    }
    return () => {
      active = false;
    };
  }, [activeScenario?.id, projectDataReady, selectedProject]);

  useEffect(() => {
    if (!activeScenario) return;
    setIndustryCode(activeScenario.industry_code);
    setSourceId(activeScenario.source_id ?? "");
    setGasStreamId(activeScenario.gas_stream_id ?? "");
    setReferenceCaseId(activeScenario.literature_case_id ?? "");
    setTechnologyCode(activeScenario.technology_code);
    setConfigurationId(activeScenario.configuration_id ?? "");
    setMaterialId(activeScenario.material_id ?? "");
  }, [activeScenario?.id]);

  function analysisJsonFor(scenario: ProcessScenario): string {
    return engineeringAnalysisJsons[scenario.id] ??
      JSON.stringify(scenario.input_snapshot.analysis_inputs ?? {}, null, 2);
  }

  useEffect(() => {
    if (
      !selectedProject ||
      scenarios.some((scenario) => scenario.project_id !== selectedProject)
    ) {
      setCalculationRuns([]);
      return;
    }
    if (scenarios.length === 0) {
      setCalculationRuns([]);
      return;
    }
    let active = true;
    Promise.all(
      scenarios.map((scenario) =>
        listEngineeringCalculations(selectedProject, scenario.id),
      ),
    )
      .then((runGroups) => {
        if (active) setCalculationRuns(runGroups.flat());
      })
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      });
    return () => {
      active = false;
    };
  }, [scenarios, selectedProject]);

  useEffect(() => {
    if (
      !selectedProject ||
      comparisonScenarios.length < 2 ||
      comparisonScenarios.some((scenario) => scenario.project_id !== selectedProject)
    ) {
      setEngineeringComparison(null);
      setEngineeringComparisonError(null);
      return;
    }
    let active = true;
    setEngineeringComparison(null);
    setEngineeringComparisonError(null);
    compareProcessScenarios(
      selectedProject,
      comparisonScenarios.map((scenario) => scenario.id),
    )
      .then((result) => {
        if (active) setEngineeringComparison(result);
      })
      .catch((comparisonError: unknown) => {
        if (active) setEngineeringComparisonError(getApiErrorMessage(comparisonError));
      });
    return () => {
      active = false;
    };
  }, [comparisonScenarios, selectedProject]);

  async function reloadProjectData() {
    if (!selectedProject) return;
    const [
      technologyRows,
      sourceRows,
      streamRows,
      referenceRows,
      configurationRows,
      materialRows,
      datasetRows,
      scenarioRows,
    ] = await Promise.all([
      listCaptureTechnologies(selectedProject),
      listProcessSources(selectedProject),
      listGasStreams(selectedProject),
      listReferenceCases(selectedProject),
      listProcessConfigurations(selectedProject),
      listMaterials(selectedProject),
      listDatasets(selectedProject),
      listProcessScenarios(selectedProject),
    ]);
    setTechnologies(technologyRows);
    setSources(sourceRows);
    setGasStreams(streamRows);
    setReferenceCases(referenceRows);
    setConfigurations(configurationRows);
    setMaterials(materialRows);
    setDatasets(datasetRows);
    setScenarios(scenarioRows);
  }

  async function generateAndEvaluateScenarios() {
    if (!selectedProject || !projectDataReady) return;
    setGeneratingScenarios(true);
    setTechnologyScreeningError(null);
    setGenerationResult(null);
    try {
      const result = await generateProjectScenarios(
        selectedProject,
        activeScenario?.id ?? null,
      );
      setGenerationResult(result);
      await reloadProjectData();
      const firstCreated = result.created[0]?.scenario;
      if (firstCreated) onSelectActiveScenario(selectedProject, firstCreated.id);
    } catch (requestError) {
      setTechnologyScreeningError(getApiErrorMessage(requestError));
    } finally {
      setGeneratingScenarios(false);
    }
  }

  async function runAction(action: string, operation: () => Promise<void>) {
    setSavingAction(action);
    setError(null);
    setNotice(null);
    try {
      await operation();
      await reloadProjectData();
    } catch (actionError) {
      setError(getApiErrorMessage(actionError));
    } finally {
      setSavingAction(null);
    }
  }

  async function submitSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode) return;
    await runAction("source", async () => {
      const source = await createProcessSource(selectedProject, {
        industry_code: industryCode,
        name: sourceName,
        source_category: sourceCategory,
        location: sourceLocation || null,
        operator: sourceOperator || null,
        metadata_values: {},
        data_classification: "user_input",
        verification_status: "user_supplied",
        source_reference: null,
      });
      setSourceId(source.id);
      setSourceName("");
      setSourceCategory("");
      setSourceLocation("");
      setSourceOperator("");
      setNotice("Emission source saved to this project.");
    });
  }

  async function submitGasStream(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode) return;
    const components: GasComponent[] = [];
    for (const [code] of COMPONENTS) {
      const draft = componentDraft[code];
      if (!draft.value.trim()) continue;
      if (!draft.unit.trim()) {
        setError(`Add the original unit for ${componentLabels[code]}.`);
        return;
      }
      components.push({
        component_code: code,
        value: draft.value,
        unit: draft.unit.trim(),
        unit_source: draft.unitSource.trim() || null,
        data_classification: "user_input",
        verification_status: "user_supplied",
        source_reference: null,
      });
    }
    await runAction("gas-stream", async () => {
      const stream = await createGasStream(selectedProject, {
        industry_code: industryCode,
        source_id: sourceId || null,
        name: streamName,
        composition_basis: compositionBasis,
        components,
        conditions: {
          ...measurementSet(conditionDraft),
          wet_dry_basis: compositionBasis,
        },
        data_classification: "user_input",
        verification_status: "user_supplied",
        source_reference: null,
      });
      setGasStreamId(stream.id);
      setStreamName("");
      setComponentDraft(blankComponentDraft());
      setConditionDraft(blankConditionDraft());
      setNotice("Gas stream saved. Missing inputs remain visible in validation.");
    });
  }

  async function uploadGasFile(file: File | undefined) {
    if (!file || !selectedProject) return;
    setUploading(true);
    setUploadProgress(0);
    setError(null);
    setNotice(null);
    try {
      const uploaded = await uploadDataset(
        selectedProject,
        file,
        (percentage) => setUploadProgress(percentage),
      );
      const rows = await listDatasets(selectedProject);
      setDatasets(rows);
      setDatasetId(uploaded.id);
      setImportStreamName(uploaded.original_filename.replace(/\.[^.]+$/, ""));
      setNotice("Original dataset uploaded unchanged. Map its columns in Dataset Explorer before importing a row.");
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError));
    } finally {
      setUploading(false);
    }
  }

  async function importGasStream(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !selectedVersion || !industryCode) return;
    const componentColumns: Record<string, number> = {};
    const conditionColumns: Record<string, number> = {};
    const componentUnits: Record<string, string> = {};
    const componentUnitSources: Record<string, string> = {};
    const conditionUnits: Record<string, string> = {};
    const conditionUnitSources: Record<string, string> = {};
    for (const [code] of COMPONENTS) {
      const index = columnSelections[code];
      if (!index) continue;
      const sourceMapping = selectedVersion.mappings.find(
        (mapping) => mapping.source_column_index === Number(index),
      );
      const unit = columnUnits[code].trim() || sourceMapping?.unit?.trim() || "";
      if (!unit) {
        setError(`Add the original unit for the mapped ${componentLabels[code]} column.`);
        return;
      }
      componentColumns[code] = Number(index);
      componentUnits[code] = unit;
      const unitSource =
        columnUnitSources[code].trim() || sourceMapping?.unit_source?.trim() || "";
      if (unitSource) componentUnitSources[code] = unitSource;
    }
    for (const [key] of CONDITION_FIELDS) {
      const index = columnSelections[key];
      if (!index) continue;
      const sourceMapping = selectedVersion.mappings.find(
        (mapping) => mapping.source_column_index === Number(index),
      );
      const unit = columnUnits[key].trim() || sourceMapping?.unit?.trim() || "";
      if (!unit) {
        setError(`Add the original unit for the mapped ${conditionLabels[key]} column.`);
        return;
      }
      conditionColumns[key] = Number(index);
      conditionUnits[key] = unit;
      const unitSource =
        columnUnitSources[key].trim() || sourceMapping?.unit_source?.trim() || "";
      if (unitSource) conditionUnitSources[key] = unitSource;
    }
    await runAction("dataset-gas-stream", async () => {
      const stream = await createGasStreamFromDataset(selectedProject, {
        industry_code: industryCode,
        source_id: sourceId || null,
        processed_dataset_id: selectedVersion.id,
        source_row_number: Number(sourceRow),
        name: importStreamName,
        composition_basis: compositionBasis,
        component_columns: componentColumns,
        component_units: componentUnits,
        component_unit_sources: componentUnitSources,
        condition_columns: conditionColumns,
        condition_units: conditionUnits,
        condition_unit_sources: conditionUnitSources,
        source_reference: null,
      });
      setGasStreamId(stream.id);
      setColumnSelections(blankColumnSelections());
      setColumnUnits(blankColumnUnits());
      setColumnUnitSources(blankColumnUnitSources());
      setNotice("Gas stream imported with explicit column and unit mappings.");
    });
  }

  async function submitReferenceCase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode) return;
    let conditions: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(parameterConditions);
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        throw new Error("Experimental conditions must be a JSON object.");
      }
      conditions = parsed as Record<string, unknown>;
    } catch (parseError) {
      setError(getApiErrorMessage(parseError));
      return;
    }
    const parameters: LiteratureParameter[] = parameterName.trim()
      ? [
          {
            parameter_name: parameterName.trim(),
            value: parameterValue.trim() || null,
            unit: parameterUnit.trim() || null,
            unit_source: parameterUnitSource.trim() || null,
            parameter_definition: parameterDefinition.trim() || null,
            basis: parameterBasis.trim() || null,
            source_doi: referenceDoi.trim() || null,
            source_url: referenceUrl.trim() || null,
            full_citation: referenceCitation.trim() || null,
            page: parameterPage.trim() || null,
            table: parameterTable.trim() || null,
            figure: parameterFigure.trim() || null,
            experimental_conditions: conditions,
            data_classification: "literature_data",
            verification_status: "unverified",
            applicability: null,
            uncertainty: null,
            limitations: [],
          },
        ]
      : [];
    await runAction("reference-case", async () => {
      const referenceCase = await createReferenceCase(selectedProject, {
        industry_code: industryCode,
        source_id: sourceId || null,
        name: referenceName,
        doi: referenceDoi.trim() || null,
        source_url: referenceUrl.trim() || null,
        full_citation: referenceCitation.trim() || null,
        parameters,
        experimental_conditions: conditions,
        data_classification: "literature_data",
        verification_status: "unverified",
        applicability: null,
        uncertainty: null,
        limitations: [],
      });
      setReferenceCaseId(referenceCase.id);
      setReferenceName("");
      setParameterName("");
      setParameterValue("");
      setParameterUnit("");
      setParameterUnitSource("");
      setParameterDefinition("");
      setParameterBasis("");
      setParameterPage("");
      setParameterTable("");
      setParameterFigure("");
      setNotice("Reference case saved as unverified. Metadata alone does not verify a source.");
    });
  }

  async function submitTechnology(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject) return;
    await runAction("technology", async () => {
      const technology = await createCaptureTechnology(selectedProject, {
        name: technologyName,
        description: null,
      });
      setTechnologyCode(technology.code);
      setTechnologyName("");
      setNotice("Project capture technology added.");
    });
  }

  async function submitConfiguration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !technologyCode) return;
    let cycle: Record<string, unknown>;
    let conditions: Record<string, unknown>;
    try {
      const cycleValue: unknown = JSON.parse(cycleMetadata);
      const conditionsValue: unknown = JSON.parse(operatingConditions);
      if (
        typeof cycleValue !== "object" ||
        cycleValue === null ||
        Array.isArray(cycleValue) ||
        typeof conditionsValue !== "object" ||
        conditionsValue === null ||
        Array.isArray(conditionsValue)
      ) {
        throw new Error("Cycle and operating metadata must be JSON objects.");
      }
      cycle = cycleValue as Record<string, unknown>;
      conditions = conditionsValue as Record<string, unknown>;
    } catch (parseError) {
      setError(getApiErrorMessage(parseError));
      return;
    }
    await runAction("configuration", async () => {
      const configuration = await createProcessConfiguration(selectedProject, {
        technology_code: technologyCode,
        name: configurationName,
        adsorber_type: adsorberType.trim() || null,
        cycle_metadata: cycle,
        operating_conditions: conditions,
        data_classification: "user_input",
      });
      setConfigurationId(configuration.id);
      setConfigurationName("");
      setNotice("Process configuration saved without calculating process performance.");
    });
  }

  async function submitScenario(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode || !technologyCode) return;
    await runAction("scenario", async () => {
      const scenario = await createProcessScenario(selectedProject, {
        name: scenarioName,
        industry_code: industryCode,
        source_id: sourceId || null,
        gas_stream_id: gasStreamId || null,
        literature_case_id: gasStreamId ? null : referenceCaseId || null,
        technology_code: technologyCode,
        configuration_id: configurationId || null,
        material_id: materialId || null,
        operating_overrides: {},
        notes: scenarioNotes.trim() || null,
      });
      setScenarioName("");
      setScenarioNotes("");
      onSelectActiveScenario(selectedProject, scenario.id);
      setNotice(
        scenario.validation_report.missing_inputs.length
          ? `Scenario saved as a draft with ${scenario.validation_report.missing_inputs.length} missing input(s).`
          : "Scenario saved as a draft; scientific verification and process calculations are not assessed.",
      );
    });
  }

  async function changeVerification(
    referenceCase: LiteratureReferenceCase,
    parameterIndex: number,
    note: string,
  ) {
    try {
      setSavingAction(`verify-${referenceCase.id}-${parameterIndex}`);
      setError(null);
      const updated = await verifyReferenceParameter(referenceCase.id, {
        parameter_index: parameterIndex,
        verification_status: "verified",
        note,
      });
      setReferenceCases((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice("Verification status recorded by the assigned reviewer.");
    } catch (reviewError) {
      setError(getApiErrorMessage(reviewError));
    } finally {
      setSavingAction(null);
    }
  }

  async function submitRename(scenario: ProcessScenario) {
    const name = renameValues[scenario.id]?.trim();
    if (!name || name === scenario.name || !selectedProject) return;
    try {
      setSavingAction(`rename-${scenario.id}`);
      setError(null);
      const updated = await renameProcessScenario(
        selectedProject,
        scenario.id,
        name,
      );
      setScenarios((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice("Scenario name updated.");
    } catch (renameError) {
      setError(getApiErrorMessage(renameError));
    } finally {
      setSavingAction(null);
    }
  }

  async function duplicateScenario(scenario: ProcessScenario) {
    if (!selectedProject) return;
    try {
      setSavingAction(`duplicate-${scenario.id}`);
      setError(null);
      const copied = await duplicateProcessScenario(selectedProject, scenario.id);
      setScenarios((current) => [copied, ...current]);
      setNotice("Scenario duplicated.");
    } catch (duplicateError) {
      setError(getApiErrorMessage(duplicateError));
    } finally {
      setSavingAction(null);
    }
  }

  async function removeScenario(scenario: ProcessScenario) {
    if (
      !selectedProject ||
      !window.confirm(
        `Delete "${scenario.name}"? Scenarios with saved calculation runs cannot be deleted.`,
      )
    ) return;
    try {
      setSavingAction(`delete-${scenario.id}`);
      setError(null);
      const runs = await listEngineeringCalculations(selectedProject, scenario.id);
      if (runs.length > 0) {
        throw new Error(
          "This scenario has saved calculation runs and cannot be deleted.",
        );
      }
      await deleteProcessScenario(selectedProject, scenario.id);
      setScenarios((current) =>
        current.filter((item) => item.id !== scenario.id),
      );
      setCompareIds((current) => current.filter((id) => id !== scenario.id));
      if (activeScenarioId === scenario.id) {
        onSelectActiveScenario(selectedProject, null);
      }
      setNotice("Scenario deleted.");
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError));
    } finally {
      setSavingAction(null);
    }
  }

  async function runCalculation(
    scenario: ProcessScenario,
    calculationType: EngineeringCalculationType,
  ) {
    if (!selectedProject) return;
    setRunningCalculation(`${scenario.id}:${calculationType}`);
    setError(null);
    try {
      let analysisInputs: Record<string, unknown>;
      if (calculationType === "industrial_case") {
        analysisInputs = {};
      } else {
        try {
          analysisInputs = JSON.parse(analysisJsonFor(scenario));
          if (analysisInputs === null || Array.isArray(analysisInputs) || typeof analysisInputs !== "object") {
            throw new Error("Engineering analysis inputs must be a JSON object.");
          }
        } catch (parseError) {
          throw parseError instanceof Error ? parseError : new Error("Invalid engineering analysis JSON.");
        }
      }
      await runEngineeringCalculation(selectedProject, scenario.id, calculationType, analysisInputs);
      const runs = await listEngineeringCalculations(selectedProject, scenario.id);
      setCalculationRuns((current) => [
        ...runs,
        ...current.filter((item) => item.scenario_id !== scenario.id),
      ]);
      setNotice(
        calculationType === "mass_balance"
          ? "Mass-balance calculation run recorded."
          : "Engineering calculation run recorded; review its readiness and limitations.",
      );
    } catch (calculationError) {
      setError(getApiErrorMessage(calculationError));
    } finally {
      setRunningCalculation(null);
    }
  }

  async function generateSynthesis(scenario: ProcessScenario) {
    if (!selectedProject) return;
    setProcessSynthesisLoading(true);
    setProcessSynthesisError(null);
    setError(null);
    try {
      const result = await generateProcessSynthesis(selectedProject, scenario.id);
      setProcessSynthesis(result);
      setNotice("Process synthesis generated from the latest compatible engineering model run.");
    } catch (requestError) {
      setProcessSynthesisError(getApiErrorMessage(requestError));
      setError(getApiErrorMessage(requestError));
    } finally {
      setProcessSynthesisLoading(false);
    }
  }

  async function saveScenarioAnalysisInputs(scenario: ProcessScenario) {
    if (!selectedProject) return;
    let analysisInputs: Record<string, unknown>;
    try {
      const parsed = JSON.parse(analysisJsonFor(scenario));
      if (parsed === null || Array.isArray(parsed) || typeof parsed !== "object") {
        throw new Error("Engineering analysis inputs must be a JSON object.");
      }
      analysisInputs = parsed as Record<string, unknown>;
    } catch (parseError) {
      setError(parseError instanceof Error ? parseError.message : "Invalid engineering analysis JSON.");
      return;
    }
    setSavingAction(`analysis-inputs-${scenario.id}`);
    setError(null);
    try {
      const updated = await saveProcessScenarioAnalysisInputs(
        selectedProject,
        scenario.id,
        scenario.name,
        analysisInputs,
      );
      setScenarios((current) =>
        current.map((item) => item.id === updated.id ? updated : item),
      );
      setEngineeringAnalysisJsons((current) => {
        const next = { ...current };
        delete next[scenario.id];
        return next;
      });
      setNotice(`Engineering analysis inputs saved to ${scenario.name}.`);
    } catch (saveError) {
      setError(getApiErrorMessage(saveError));
    } finally {
      setSavingAction(null);
    }
  }

  async function runAdsorptionModel(
    model: "langmuir" | "freundlich" | "clausius" | "dual" | "ergun",
  ) {
    try {
      const payload = JSON.parse(adsorptionModelJson);
      if (payload === null || Array.isArray(payload) || typeof payload !== "object") {
        throw new Error("Adsorption model inputs must be a JSON object.");
      }
      setError(null);
      const response =
        model === "langmuir" ? await runLangmuirIsotherm(payload) :
        model === "freundlich" ? await runFreundlichIsotherm(payload) :
        model === "clausius" ? await runClausiusClapeyron(payload) :
        model === "dual" ? await runDualExponentialKinetics(payload) :
        await runErgunPressureDrop(payload);
      setAdsorptionModelResult(response);
      setNotice("Source-declared adsorption or pressure model evaluated.");
    } catch (modelError) {
      setError(getApiErrorMessage(modelError));
    }
  }

  function toggleCompare(id: string) {
    setCompareIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : current.length < 3
          ? [...current, id]
          : current,
    );
  }

  if (projects.length === 0) {
    return (
      <section className="process-empty">
        <div className="process-empty__eyebrow">PROJECT WORKSPACE REQUIRED</div>
        <h2>Create a project to begin process design</h2>
        <p>Process sources, datasets, and scenarios are kept inside their owning project.</p>
        <button className="button button--primary" type="button" onClick={onNavigateToProjects}>
          Open projects
        </button>
      </section>
    );
  }

  return (
    <div className="process-designer">
      <PersistedProcessPFD synthesis={processSynthesis} />
      <details className="process-advanced-settings">
        <summary>Advanced Settings · Process inputs, assumptions and configuration</summary>
      <div className="process-advanced-settings__body">
      <div className="process-hero advanced-settings__group">
        <div className="process-hero__body">
        <div>
          <div className="process-kicker">PROJECT PROCESS DESIGN · TRACEABLE SCENARIOS</div>
          <h2>Process Designer</h2>
          <p>
            Review the selected project’s process basis, scenario-linked flow
            diagram, equipment records, and persisted engineering calculations.
            Unavailable data is identified rather than inferred.
          </p>
        </div>
        <label className="process-field engineering-analysis-input">
          <span>Source-declared adsorption science inputs (JSON)</span>
          <textarea
            value={adsorptionModelJson}
            onChange={(event) => setAdsorptionModelJson(event.target.value)}
            aria-label="Adsorption science inputs"
          />
        </label>
        <div className="engineering-actions" aria-label="Adsorption science calculations">
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("langmuir")}>Langmuir isotherm</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("freundlich")}>Freundlich isotherm</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("clausius")}>Clausius-Clapeyron</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("dual")}>Dual-exponential kinetics</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("ergun")}>Ergun pressure drop</button>
        </div>
        {adsorptionModelResult && (
          <div className="engineering-run">
            <div className="engineering-run__heading">
              <strong>Adsorption science result</strong>
              <span className={`process-status ${adsorptionModelResult.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                {adsorptionModelResult.status === "ready" ? "READY" : "BLOCKED"}
              </span>
            </div>
            <pre>{JSON.stringify(adsorptionModelResult, null, 2)}</pre>
          </div>
        )}
        <div className="process-hero__badge">
          <span aria-hidden="true" />
          SCENARIO WORKSPACE
        </div>
        </div>
      </div>

      <details className="engineering-run">
        <summary>Scientific equation catalog ({equationCatalog.length})</summary>
        {equationCatalog.map((equation) => (
          <details className="engineering-equation" key={`${equation.equation_id}:${equation.version}`}>
            <summary>{equation.name} · {equation.equation_id}</summary>
            <p><strong>Formula:</strong> {equation.formula}</p>
            <p><strong>Purpose:</strong> {equation.engineering_purpose}</p>
            <p><strong>Variables:</strong> {equation.variables.map((variable) => `${variable.symbol} (${variable.unit}): ${variable.definition}`).join("; ")}</p>
            <p><strong>Inputs:</strong> {equation.required_inputs.map((input) => `${input.name} (${input.unit})`).join("; ")}</p>
            <p><strong>Outputs:</strong> {equation.calculated_outputs.map((output) => `${output.name} (${output.unit})`).join("; ")}</p>
            <p><strong>Applicability:</strong> {equation.applicable_technology.join(", ")}</p>
            <p><strong>Workflow:</strong> {equation.workflow_stages.join("; ")}</p>
            <p><strong>Assumptions:</strong> {equation.assumptions.join("; ")}</p>
            <p><strong>Validity:</strong> {Object.entries(equation.validity_range).map(([key, value]) => `${key}: ${value}`).join("; ")}</p>
            <p><strong>Limitations:</strong> {equation.limitations.join("; ")}</p>
            <p><strong>Implementation:</strong> {equation.implementation_path} · {equation.implementation_function}</p>
            <p><strong>Verification:</strong> {equation.validation_status.join(", ")}</p>
            {equation.sources.map((source) => (
              <p key={`${equation.equation_id}:${source.source_id}`}>
                <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
                {" "}({source.publication_year}), {source.source_location}.
              </p>
            ))}
          </details>
        ))}
      </details>

      <div className="process-toolbar">
        <label className="process-field process-field--project">
          <span>Project</span>
          <select
            aria-label="Process project"
            value={selectedProject}
            onChange={(event) => {
              const nextProject = event.target.value;
              if (
                nextProject !== selectedProject &&
                hasUnsavedInputs &&
                !window.confirm("You have unsaved process inputs. Switch projects and discard them?")
              ) {
                return;
              }
              if (nextProject !== selectedProject) {
                onUnsavedChangesChange("process-designer", false);
              }
              setSelectedProject(nextProject);
              setLoadedProjectId(null);
              setIndustryCode("");
              setTechnologyCode("");
              setSourceId("");
              setGasStreamId("");
              setReferenceCaseId("");
              setConfigurationId("");
              setMaterialId("");
              setDatasetId("");
              setProcessedDatasetId("");
              onSelectProject(nextProject || null);
            }}
          >
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
        <label className="process-field process-field--industry">
          <span>Industry</span>
          <select
            aria-label="Industry"
            required
            value={industryCode}
            onChange={(event) => {
              const selected = industries.find((industry) => industry.code === event.target.value);
              setIndustryCode(selected?.code ?? "");
            }}
          >
            <option value="">Select an industry</option>
            {industries.map((industry) => (
              <option key={industry.code} value={industry.code}>
                {industry.name}
              </option>
            ))}
          </select>
        </label>
        <label className="process-field process-field--scenario">
          <span>Active scenario</span>
          <select
            aria-label="Active process scenario"
            value={activeScenario?.id ?? ""}
            disabled={!projectDataReady || scenarios.length === 0}
            onChange={(event) =>
              onSelectActiveScenario(selectedProject, event.target.value || null)
            }
          >
            <option value="">Select a saved scenario</option>
            {scenarios
              .filter((scenario) => scenario.project_id === selectedProject)
              .map((scenario) => (
                <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
              ))}
          </select>
        </label>
        <div className="process-toolbar__meta">
          <span>{sources.length} sources</span>
          <span>{gasStreams.length} gas streams</span>
          <span>{scenarios.length} scenarios</span>
        </div>
      </div>

      <ProjectEngineeringBasis projectId={selectedProject || null} />

      {error && <div className="process-alert process-alert--error" role="alert">{error}</div>}
      {notice && <div className="process-alert process-alert--notice" role="status">{notice}</div>}
      {(loading || (!error && !projectDataReady)) && (
        <div className="process-loading" role="status">Loading selected project process data…</div>
      )}
      {activeScenario && (
        <section className="process-card process-card--wide" aria-labelledby="active-scenario-data-heading">
          <div className="process-card__heading">
            <div>
              <h3 id="active-scenario-data-heading">Active scenario project data</h3>
              <p>
                Persisted project inputs are selected below. Original units and workbook provenance
                remain attached; missing and unverified values are not inferred.
              </p>
            </div>
          </div>
          {activeScenarioSource && (
            <div className="workbook-import-table-wrap">
              <table className="workbook-import-table">
                <thead><tr><th>Imported plant input</th><th>Value and unit</th><th>Source</th></tr></thead>
                <tbody>
                  {Object.entries(activeScenarioSource.metadata_values).map(([key, measurement]) => {
                    return (
                      <tr key={key}>
                        <td>{key.replace(/_/g, " ")}</td>
                        <td>{measurementText(measurement)}</td>
                        <td>{measurementSource(measurement)}</td>
                      </tr>
                    );
                  })}
                  {activeScenarioStream?.components.map((component) => (
                    <tr key={component.component_code}>
                      <td>{component.component_code.toUpperCase()} composition ({activeScenarioStream.composition_basis})</td>
                      <td>{measurementText(component)}</td>
                      <td>{measurementSource(component)}</td>
                    </tr>
                  ))}
                  {activeScenarioStream && (
                    <tr>
                      <td>Flue-gas flow</td>
                      <td>{measurementText(activeScenarioStream.conditions.gas_flow_rate)}</td>
                      <td>{measurementSource(activeScenarioStream.conditions.gas_flow_rate)}</td>
                    </tr>
                  )}
                  {activeScenarioMaterial && (
                    <tr>
                      <td>Adsorbent</td>
                      <td>{activeScenarioMaterial.name} · {activeScenarioMaterial.properties.length} properties</td>
                      <td>{activeScenarioMaterial.source_reference ?? "Source not stated"}</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
          {activeScenario.validation_report.missing_inputs.length > 0 && (
            <p className="process-helper">
              Requires attention: {activeScenario.validation_report.missing_inputs.join(", ")}
            </p>
          )}
        </section>
      )}

      <section className="process-card process-card--wide" aria-labelledby="technology-screening-heading">
        <div className="process-card__heading process-card__heading--actions">
          <div>
            <h3 id="technology-screening-heading">Technology screening & scenario generation</h3>
            <p>
              Options are checked against this project's persisted gas stream and the source workbook.
              Reference rows remain distinct from plant inputs and retain their review status.
            </p>
          </div>
          <button
            className="button button--primary"
            type="button"
            onClick={() => void generateAndEvaluateScenarios()}
            disabled={
              !projectDataReady ||
              technologyScreeningLoading ||
              generatingScenarios ||
              !technologyScreening?.candidates.length
            }
          >
            {generatingScenarios ? "Generating & evaluating…" : "Generate & evaluate candidate scenarios"}
          </button>
        </div>
        {technologyScreeningLoading ? (
          <div className="pipeline-empty" role="status">Screening the selected project's persisted gas stream…</div>
        ) : technologyScreeningError ? (
          <div className="process-alert process-alert--error" role="alert">{technologyScreeningError}</div>
        ) : !technologyScreening ? (
          <div className="pipeline-empty">Select a project to load its technology screening.</div>
        ) : technologyScreening.candidates.length === 0 &&
          technologyScreening.major_retrofit_alternatives.length === 0 &&
          technologyScreening.out_of_scope_alternatives.length === 0 ? (
          <div className="pipeline-empty">
            No current technology reference rows are available. No candidate scenarios were generated.
          </div>
        ) : (
          <>
            <p className="process-helper">
              Persisted assessment {technologyScreening.screening_run_id} · basis revision{" "}
              {technologyScreening.basis_revision} · {technologyScreening.created_at}
              {technologyScreening.stale
                ? ` · STALE: ${technologyScreening.stale_reason ?? "inputs changed"}`
                : " · current"}
            </p>
            <div className="process-alert">
              Ranking: {technologyScreening.ranking.status.replace(/_/g, " ")}.{" "}
              {technologyScreening.ranking.reason}
            </div>
            <div className="technology-screening-list">
              {technologyScreening.candidates.map((candidate) => (
                <article className="technology-screening-candidate" key={candidate.reference_record_id}>
                  <div className="engineering-run__heading">
                    <strong>{candidate.name}</strong>
                    <span className={`process-status ${candidate.feasibility_status === "unsuitable" || candidate.feasibility_status === "insufficient_data" ? "process-status--blocked" : candidate.feasibility_status === "suitable" ? "process-status--ready" : "process-status--conditional"}`}>
                      {candidate.feasibility_status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <p>
                    {candidate.capture_type ?? "Capture type not stated"} · {candidate.feed_scope ?? "Feed scope not stated"}
                    {" · "}Application: {candidate.capture_application.replace(/_/g, " ")}
                  </p>
                  <ul>
                    {candidate.reason.map((reason) => <li key={reason}>{reason}</li>)}
                    {candidate.missing_information.map((missing) => <li key={missing}>Missing: {missing}</li>)}
                  </ul>
                  <details>
                    <summary>Feasibility constraints and ranking evidence</summary>
                    <ul>
                      {candidate.constraints.map((constraint) => (
                        <li key={constraint.criterion}>
                          {constraint.criterion}: {constraint.status}
                          {constraint.mandatory ? " (mandatory)" : " (informational)"}
                          {" · observed: "}
                          {constraint.observed === null ? "unavailable" : JSON.stringify(constraint.observed)}
                          {" · reference: "}
                          {constraint.reference === null ? "not stated" : JSON.stringify(constraint.reference)}
                        </li>
                      ))}
                    </ul>
                    <p>{candidate.ranking.reason}</p>
                    <p>Material assessment: {candidate.material_selection.reason}</p>
                    <p>Process model: {candidate.technology_process_model.reason}</p>
                    {candidate.technology_process_model.model_id &&
                      engineeringModelRuns
                        .filter((run) => run.model_id === candidate.technology_process_model.model_id)
                        .slice(0, 1)
                        .map((run) => (
                          <div className="process-alert" key={run.run_id}>
                            <strong>Persisted model result:</strong> {run.status.replace(/_/g, " ")}
                            {run.is_stale ? " · stale" : " · current"}
                            {" · "}CO2 captured: {
                              typeof run.outputs.co2_captured_molar_flow_kmol_s === "number"
                                ? `${run.outputs.co2_captured_molar_flow_kmol_s} kmol/s`
                                : "not calculated"
                            }
                            {run.missing_inputs.length > 0 && (
                              <span> · Missing: {run.missing_inputs.join(", ")}</span>
                            )}
                          </div>
                        ))}
                  </details>
                  <small>
                    {candidate.reference.source_filename} · {candidate.reference.worksheet_name} row {candidate.reference.source_row_number} · review: {candidate.review_status}
                  </small>
                  {candidate.material_reference_candidates.length > 0 && (
                    <small>
                      Name-matched reference material: {candidate.material_reference_candidates
                        .map((material) => `${material.name} (${material.review_status.replace(/_/g, " ")})`)
                        .join(", ")}. Material reference is not used as a project input.
                    </small>
                  )}
                </article>
              ))}
            </div>
            {technologyScreening.missing_information.map((missing) => (
              <p className="process-helper" key={missing}>Missing: {missing}</p>
            ))}
            <ul className="process-helper">
              {technologyScreening.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
            </ul>
            {technologyScreening.major_retrofit_alternatives.length > 0 && (
              <section aria-labelledby="major-retrofit-alternatives-heading">
                <h4 id="major-retrofit-alternatives-heading">
                  Major Retrofit / Plant Modification Alternatives
                </h4>
                <p className="process-helper">
                  These alternatives are not included in the post-combustion retrofit set or its ranking.
                </p>
                <div className="technology-screening-list">
                  {technologyScreening.major_retrofit_alternatives.map((candidate) => (
                    <article
                      className="technology-screening-candidate"
                      key={candidate.reference_record_id}
                    >
                      <div className="engineering-run__heading">
                        <strong>{candidate.name}</strong>
                        <span className="process-status process-status--conditional">
                          major retrofit required
                        </span>
                      </div>
                      <p>{candidate.capture_type ?? "Capture type not stated"}</p>
                      <ul>
                        {candidate.reason.map((reason) => <li key={reason}>{reason}</li>)}
                        {candidate.missing_information.map((missing) => (
                          <li key={missing}>Missing: {missing}</li>
                        ))}
                      </ul>
                      <small>
                        {candidate.reference.source_filename} · {candidate.reference.worksheet_name} row{" "}
                        {candidate.reference.source_row_number} · review: {candidate.review_status}
                      </small>
                    </article>
                  ))}
                </div>
              </section>
            )}
            {technologyScreening.out_of_scope_alternatives.length > 0 && (
              <section aria-labelledby="out-of-scope-alternatives-heading">
                <h4 id="out-of-scope-alternatives-heading">
                  Outside the Primary Post-combustion Retrofit Scope
                </h4>
                <p className="process-helper">
                  These options are shown for traceability but are not compared or used to
                  generate primary retrofit scenarios.
                </p>
                <div className="technology-screening-list">
                  {technologyScreening.out_of_scope_alternatives.map((candidate) => (
                    <article
                      className="technology-screening-candidate"
                      key={candidate.reference_record_id}
                    >
                      <div className="engineering-run__heading">
                        <strong>{candidate.name}</strong>
                        <span className="process-status process-status--blocked">
                          outside primary scope
                        </span>
                      </div>
                      <p>
                        {candidate.capture_type ?? "Capture type not stated"} ·{" "}
                        {candidate.feed_scope ?? "Feed scope not stated"}
                      </p>
                      <ul>
                        {candidate.reason.map((reason) => <li key={reason}>{reason}</li>)}
                        {candidate.missing_information.map((missing) => (
                          <li key={missing}>Missing: {missing}</li>
                        ))}
                      </ul>
                      <small>
                        {candidate.reference.source_filename} · {candidate.reference.worksheet_name} row{" "}
                        {candidate.reference.source_row_number} · review: {candidate.review_status}
                      </small>
                    </article>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
        {generationResult && (
          <div className="process-generation-result" role="status">
            <strong>
              {generationResult.created_count} new scenarios generated; {generationResult.existing_count} already existed.
            </strong>
            {generationResult.created.map(({ scenario, evaluations }) => (
              <article key={scenario.id}>
                <h4>{scenario.name}</h4>
                <p>Each calculation below was run through the existing service and persisted with its actual readiness state.</p>
                <ul>
                  {evaluations.map((evaluation) => (
                    <li key={evaluation.calculation_type}>
                      {evaluation.calculation_type.replace(/_/g, " ")}: {evaluation.status}
                      {evaluation.missing_inputs.length > 0 && ` · missing ${evaluation.missing_inputs.join(", ")}`}
                    </li>
                  ))}
                </ul>
              </article>
            ))}
            {generationResult.excluded.map((candidate) => (
              <p key={candidate.reference_record_id}>
                Excluded {candidate.name}: {candidate.reason.join(" ")}
              </p>
            ))}
          </div>
        )}
      </section>

      <div className="process-workflow">
        <section className="process-card" aria-labelledby="process-source-heading">
          <div className="process-card__heading">
            <span className="process-step">01</span>
            <div>
              <h3 id="process-source-heading">Emission source</h3>
              <p>Review the active scenario’s imported source above, or add another project-owned source.</p>
            </div>
          </div>
          <form className="process-form" onSubmit={submitSource}>
            <label className="process-field">
              <span>Source name</span>
              <input required maxLength={160} value={sourceName} onChange={(event) => setSourceName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Source category</span>
              <input required maxLength={96} placeholder="Enter the source type as supplied" value={sourceCategory} onChange={(event) => setSourceCategory(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Location (optional)</span>
              <input maxLength={240} value={sourceLocation} onChange={(event) => setSourceLocation(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Operator (optional)</span>
              <input maxLength={240} value={sourceOperator} onChange={(event) => setSourceOperator(event.target.value)} />
            </label>
            <button className="button button--primary" disabled={!selectedProject || !industryCode || savingAction === "source"} type="submit">
              {savingAction === "source" ? "Saving…" : "Save source"}
            </button>
          </form>
          <label className="process-field process-field--full">
            <span>Selected source</span>
            <select aria-label="Selected emission source" value={sourceId} onChange={(event) => setSourceId(event.target.value)}>
              <option value="">Not selected</option>
              {sources.filter((source) => source.industry_code === industryCode).map((source) => (
                <option key={source.id} value={source.id}>{source.name} · {source.source_category}</option>
              ))}
            </select>
          </label>
        </section>

        <section className="process-card" aria-labelledby="process-gas-heading">
          <div className="process-card__heading">
            <span className="process-step">02</span>
            <div>
              <h3 id="process-gas-heading">Gas stream & conditions</h3>
              <p>Enter supplied values with their original units, or import a row from a processed dataset.</p>
            </div>
          </div>
          <form className="process-form" onSubmit={submitGasStream}>
            <label className="process-field process-field--full">
              <span>Stream name</span>
              <input required maxLength={160} value={streamName} onChange={(event) => setStreamName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Composition basis</span>
              <select value={compositionBasis} onChange={(event) => setCompositionBasis(event.target.value as "wet" | "dry" | "unknown")}>
                <option value="unknown">Unknown / not supplied</option>
                <option value="wet">Wet basis</option>
                <option value="dry">Dry basis</option>
              </select>
            </label>
            <div className="process-subheading process-field--full">Gas composition · preserve source units</div>
            {COMPONENTS.map(([code, label]) => (
              <div className="process-value-pair" key={code}>
                <label className="process-field">
                  <span>{label} value</span>
                  <input inputMode="decimal" aria-label={`${label} value`} value={componentDraft[code].value} onChange={(event) => setComponentDraft((current) => ({ ...current, [code]: { ...current[code], value: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Original unit</span>
                  <input aria-label={`${label} original unit`} placeholder="Not inferred" value={componentDraft[code].unit} onChange={(event) => setComponentDraft((current) => ({ ...current, [code]: { ...current[code], unit: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Unit source (optional)</span>
                  <input aria-label={`${label} unit source`} placeholder="Not supplied" value={componentDraft[code].unitSource} onChange={(event) => setComponentDraft((current) => ({ ...current, [code]: { ...current[code], unitSource: event.target.value } }))} />
                </label>
              </div>
            ))}
            <div className="process-subheading process-field--full">Flow and operating conditions</div>
            {CONDITION_FIELDS.map(([key, label]) => (
              <div className="process-value-pair" key={key}>
                <label className="process-field">
                  <span>{label}</span>
                  <input inputMode="decimal" aria-label={label} value={conditionDraft[key].value} onChange={(event) => setConditionDraft((current) => ({ ...current, [key]: { ...current[key], value: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Original unit</span>
                  <input aria-label={`${label} unit`} placeholder="Not inferred" value={conditionDraft[key].unit} onChange={(event) => setConditionDraft((current) => ({ ...current, [key]: { ...current[key], unit: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Unit source (optional)</span>
                  <input aria-label={`${label} unit source`} placeholder="Not supplied" value={conditionDraft[key].unitSource} onChange={(event) => setConditionDraft((current) => ({ ...current, [key]: { ...current[key], unitSource: event.target.value } }))} />
                </label>
              </div>
            ))}
            <button className="button button--primary" disabled={!selectedProject || !industryCode || savingAction === "gas-stream"} type="submit">
              {savingAction === "gas-stream" ? "Saving…" : "Save manual gas stream"}
            </button>
          </form>

          <div className="process-divider"><span>OR USE AN UPLOADED DATASET</span></div>
          <div className="process-upload">
            <label className="process-file">
              <span>{uploading ? "Uploading original file…" : "Upload CSV or XLSX"}</span>
              <input
                type="file"
                accept=".csv,.xlsx"
                disabled={uploading || !selectedProject}
                onChange={(event) => {
                  void uploadGasFile(event.target.files?.[0]);
                  event.currentTarget.value = "";
                }}
              />
            </label>
            {uploadProgress !== null && (
              <div className="process-progress" aria-live="polite">
                <div><span style={{ width: `${uploadProgress}%` }} /></div>
                <small>{uploadProgress}%</small>
              </div>
            )}
            {datasets.length === 0 ? (
              <p className="process-helper">Uploaded files remain in Dataset Explorer. Map columns there before using a row as a gas stream.</p>
            ) : (
              <div className="process-import">
                <label className="process-field">
                  <span>Uploaded dataset</span>
                  <select value={datasetId} onChange={(event) => setDatasetId(event.target.value)}>
                    <option value="">Choose a dataset</option>
                    {datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.original_filename}</option>)}
                  </select>
                </label>
                <button className="button button--secondary" type="button" onClick={onNavigateToDataset}>
                  Map columns in Dataset Explorer
                </button>
                {processedVersions.length === 0 && datasetId && (
                  <p className="process-helper">Create a processed version with explicit column mappings in Dataset Explorer, then return here.</p>
                )}
                {processedVersions.length > 0 && (
                  <form className="process-form" onSubmit={importGasStream}>
                    <label className="process-field">
                      <span>Processed version</span>
                      <select value={processedDatasetId} onChange={(event) => setProcessedDatasetId(event.target.value)}>
                        {processedVersions.map((version) => <option key={version.id} value={version.id}>Version {version.version} · {version.status}</option>)}
                      </select>
                    </label>
                    <label className="process-field">
                      <span>Source row number</span>
                      <input type="number" min="2" step="1" value={sourceRow} onChange={(event) => setSourceRow(event.target.value)} />
                    </label>
                    <label className="process-field process-field--full">
                      <span>Gas stream name</span>
                      <input required value={importStreamName} onChange={(event) => setImportStreamName(event.target.value)} />
                    </label>
                    <div className="process-subheading process-field--full">Map columns explicitly · select only fields present in the file</div>
                    {[...COMPONENTS, ...CONDITION_FIELDS].map(([key, label]) => {
                      const mappingOptions = selectedVersion?.mappings ?? [];
                      const selectedMapping = mappingOptions.find((mapping) => mapping.source_column_index === Number(columnSelections[key]));
                      return (
                        <div className="process-value-pair" key={key}>
                          <label className="process-field">
                            <span>{label} source column</span>
                            <select
                              value={columnSelections[key]}
                              onChange={(event) => setColumnSelections((current) => ({ ...current, [key]: event.target.value }))}
                            >
                              <option value="">Not mapped</option>
                              {mappingOptions.map((mapping) => (
                                <option key={`${mapping.source_column_index}-${mapping.source_column_name}`} value={mapping.source_column_index}>
                                  {mapping.source_column_name} · {mapping.meaning_label}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="process-field">
                            <span>Original unit</span>
                            <input
                              aria-label={`${label} imported unit`}
                              placeholder={selectedMapping?.unit ?? "Required if mapped"}
                              value={columnUnits[key]}
                              onChange={(event) => setColumnUnits((current) => ({ ...current, [key]: event.target.value }))}
                            />
                          </label>
                          <label className="process-field">
                            <span>Unit source (optional)</span>
                            <input
                              aria-label={`${label} imported unit source`}
                              placeholder={selectedMapping?.unit_source ?? "Not supplied"}
                              value={columnUnitSources[key]}
                              onChange={(event) => setColumnUnitSources((current) => ({ ...current, [key]: event.target.value }))}
                            />
                          </label>
                        </div>
                      );
                    })}
                    <label className="process-field">
                      <span>Composition basis</span>
                      <select value={compositionBasis} onChange={(event) => setCompositionBasis(event.target.value as "wet" | "dry" | "unknown")}>
                        <option value="unknown">Unknown / not supplied</option>
                        <option value="wet">Wet basis</option>
                        <option value="dry">Dry basis</option>
                      </select>
                    </label>
                    <button className="button button--primary" disabled={!selectedVersion || !industryCode || savingAction === "dataset-gas-stream"} type="submit">
                      {savingAction === "dataset-gas-stream" ? "Importing…" : "Create gas stream from row"}
                    </button>
                  </form>
                )}
              </div>
            )}
          </div>

          <label className="process-field process-field--full">
            <span>Selected gas stream</span>
            <select aria-label="Selected gas stream" value={gasStreamId} onChange={(event) => { setGasStreamId(event.target.value); if (event.target.value) setReferenceCaseId(""); }}>
              <option value="">Not selected</option>
              {gasStreams.filter((stream) => stream.industry_code === industryCode).map((stream) => (
                <option key={stream.id} value={stream.id}>{stream.name}{stream.source_filename ? ` · ${stream.source_filename}` : ""}</option>
              ))}
            </select>
          </label>
          <div className="process-record-list">
            {gasStreams.filter((stream) => stream.industry_code === industryCode).map((stream) => (
              <details className="process-record" key={stream.id}>
                <summary>{stream.name}<span>{stream.validation_warnings.length} input warnings</span></summary>
                {stream.source_dataset_id && (
                  <p>Lineage: {stream.source_filename} · row {stream.source_row_number} · SHA-256 {stream.source_sha256}</p>
                )}
                <ul>{stream.validation_warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
              </details>
            ))}
          </div>
        </section>

        <section className="process-card" aria-labelledby="process-literature-heading">
          <div className="process-card__heading">
            <span className="process-step">03</span>
            <div>
              <h3 id="process-literature-heading">Literature reference cases</h3>
              <p>Enter only source evidence you have. New records remain unverified until reviewed against the original source.</p>
            </div>
          </div>
          <form className="process-form" onSubmit={submitReferenceCase}>
            <label className="process-field process-field--full">
              <span>Reference case name</span>
              <input required maxLength={160} value={referenceName} onChange={(event) => setReferenceName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>DOI (optional)</span>
              <input value={referenceDoi} onChange={(event) => setReferenceDoi(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Source URL (optional)</span>
              <input value={referenceUrl} onChange={(event) => setReferenceUrl(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Full citation (optional)</span>
              <textarea rows={2} value={referenceCitation} onChange={(event) => setReferenceCitation(event.target.value)} />
            </label>
            <div className="process-subheading process-field--full">One parameter record (optional)</div>
            <label className="process-field">
              <span>Parameter name</span>
              <input value={parameterName} onChange={(event) => setParameterName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Value (as reported)</span>
              <input value={parameterValue} onChange={(event) => setParameterValue(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Original unit</span>
              <input value={parameterUnit} onChange={(event) => setParameterUnit(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Unit source (optional)</span>
              <input value={parameterUnitSource} onChange={(event) => setParameterUnitSource(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Parameter definition</span>
              <input value={parameterDefinition} onChange={(event) => setParameterDefinition(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Basis</span>
              <input value={parameterBasis} onChange={(event) => setParameterBasis(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Page</span>
              <input value={parameterPage} onChange={(event) => setParameterPage(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Table</span>
              <input value={parameterTable} onChange={(event) => setParameterTable(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Figure</span>
              <input value={parameterFigure} onChange={(event) => setParameterFigure(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Experimental conditions (JSON, optional)</span>
              <textarea rows={2} value={parameterConditions} onChange={(event) => setParameterConditions(event.target.value)} />
            </label>
            <button className="button button--primary" disabled={!selectedProject || !industryCode || savingAction === "reference-case"} type="submit">
              {savingAction === "reference-case" ? "Saving…" : "Save unverified reference case"}
            </button>
          </form>
          <label className="process-field process-field--full">
            <span>Selected literature reference case</span>
            <select aria-label="Selected reference case" value={referenceCaseId} onChange={(event) => { setReferenceCaseId(event.target.value); if (event.target.value) setGasStreamId(""); }}>
              <option value="">Not selected</option>
              {referenceCases.filter((item) => item.industry_code === industryCode).map((item) => (
                <option key={item.id} value={item.id}>{item.name} · {item.verification_status}</option>
              ))}
            </select>
          </label>
          <div className="process-record-list">
            {referenceCases.filter((item) => item.industry_code === industryCode).map((item) => (
              <details className="process-record" key={item.id}>
                <summary>{item.name}<span>{item.verification_status.replace(/_/g, " ")}</span></summary>
                <p>{item.doi || item.source_url || "DOI/URL unavailable"} · {item.full_citation || "Citation unavailable"}</p>
                {item.validation_warnings.length > 0 && <ul>{item.validation_warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>}
                {item.parameters.map((parameter, index) => (
                  <div className="process-evidence" key={`${parameter.parameter_name}-${index}`}>
                    <div>
                      <strong>{parameter.parameter_name}</strong>
                      <span>{parameter.value ?? "Value unavailable"} {parameter.unit ?? "unit unavailable"} · {parameter.verification_status.replace(/_/g, " ")}</span>
                      <span>
                        Source location: {[parameter.page && `p. ${parameter.page}`, parameter.table && `Table ${parameter.table}`, parameter.figure && `Figure ${parameter.figure}`].filter(Boolean).join(" · ") || "Unavailable"}
                      </span>
                      <span>
                        Definition: {parameter.parameter_definition || "Unavailable"} · Basis: {parameter.basis || "Unavailable"}
                      </span>
                      <span>Unit source: {parameter.unit_source || "Unavailable"}</span>
                      {(parameter.source_url || parameter.source_doi || item.source_url || item.doi) && (
                        <a
                          href={
                            parameter.source_url ??
                            item.source_url ??
                            `https://doi.org/${(parameter.source_doi ?? item.doi ?? "").replace(/^https?:\/\/doi\.org\//i, "")}`
                          }
                          target="_blank"
                          rel="noreferrer"
                        >
                          Open primary source
                        </a>
                      )}
                    </div>
                    {isScientificReviewer && parameter.verification_status !== "verified" && (
                      <div className="process-review-action">
                        <label className="process-field">
                          <span>Reviewer note after checking the original source</span>
                          <textarea
                            rows={2}
                            value={reviewNotes[`${item.id}-${index}`] ?? ""}
                            onChange={(event) => setReviewNotes((current) => ({ ...current, [`${item.id}-${index}`]: event.target.value }))}
                          />
                        </label>
                        <button
                          className="button button--secondary"
                          disabled={savingAction === `verify-${item.id}-${index}` || !(reviewNotes[`${item.id}-${index}`] ?? "").trim()}
                          type="button"
                          onClick={() => void changeVerification(item, index, reviewNotes[`${item.id}-${index}`].trim())}
                        >
                          {savingAction === `verify-${item.id}-${index}` ? "Reviewing…" : "Record source verification"}
                        </button>
                      </div>
                    )}
                  </div>
                ))}
                {!isScientificReviewer && <small className="process-helper">Verification status can be changed only by an assigned scientific reviewer.</small>}
              </details>
            ))}
          </div>
        </section>

        <section className="process-card" aria-labelledby="process-technology-heading">
          <div className="process-card__heading">
            <span className="process-step">04</span>
            <div>
              <h3 id="process-technology-heading">Capture technology & configuration</h3>
              <p>The initial registry entry is a scope label, not a validated performance claim.</p>
            </div>
          </div>
          <label className="process-field process-field--full">
            <span>Capture technology</span>
            <select aria-label="Capture technology" value={technologyCode} onChange={(event) => setTechnologyCode(event.target.value)}>
              <option value="">Choose a technology</option>
              {technologies.map((technology) => <option key={technology.code} value={technology.code}>{technology.name}{technology.is_builtin ? " · platform scope" : " · project-defined"}</option>)}
            </select>
          </label>
          <form className="process-form" onSubmit={submitTechnology}>
            <label className="process-field process-field--full">
              <span>Add a project-defined technology</span>
              <input required maxLength={160} value={technologyName} onChange={(event) => setTechnologyName(event.target.value)} />
            </label>
            <button className="button button--secondary" disabled={!selectedProject || savingAction === "technology"} type="submit">
              {savingAction === "technology" ? "Saving…" : "Add technology"}
            </button>
          </form>
          <form className="process-form process-form--configuration" onSubmit={submitConfiguration}>
            <div className="process-subheading process-field--full">Add process configuration</div>
            <label className="process-field">
              <span>Configuration name</span>
              <input required maxLength={160} value={configurationName} onChange={(event) => setConfigurationName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Adsorber type</span>
              <input placeholder="Not prefilled" value={adsorberType} onChange={(event) => setAdsorberType(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Adsorption/desorption cycle metadata (JSON)</span>
              <textarea rows={3} value={cycleMetadata} onChange={(event) => setCycleMetadata(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Operating conditions (JSON)</span>
              <textarea rows={3} value={operatingConditions} onChange={(event) => setOperatingConditions(event.target.value)} />
              <small className="process-helper">Use unit-bearing fields: {"{ value, unit, unit_source, basis, data_classification, verification_status }"}.</small>
            </label>
            <button className="button button--primary" disabled={!selectedProject || !technologyCode || savingAction === "configuration"} type="submit">
              {savingAction === "configuration" ? "Saving…" : "Save configuration"}
            </button>
          </form>
          <label className="process-field process-field--full">
            <span>Selected process configuration</span>
            <select aria-label="Process configuration" value={configurationId} onChange={(event) => setConfigurationId(event.target.value)}>
              <option value="">Not selected</option>
              {configurations.filter((configuration) => configuration.technology_code === technologyCode).map((configuration) => (
                <option key={configuration.id} value={configuration.id}>{configuration.name}{configuration.adsorber_type ? ` · ${configuration.adsorber_type}` : ""}</option>
              ))}
            </select>
          </label>
          <TechnologySelectionVisualizations
            technologies={technologies}
            selectedTechnologyCode={technologyCode}
            comparison={engineeringComparison}
            gasStream={
              activeScenarioStream
              ?? gasStreams.find((stream) => stream.id === gasStreamId)
              ?? null
            }
          />
          {engineeringComparisonError && (
            <div className="process-error" role="alert">
              Technology comparison could not be loaded: {engineeringComparisonError}
            </div>
          )}
        </section>

        <section className="process-card" aria-labelledby="process-material-heading">
          <div className="process-card__heading">
            <span className="process-step">05</span>
            <div>
              <h3 id="process-material-heading">Material record</h3>
              <p>Reuse project material records and their provenance. No prediction is available.</p>
            </div>
          </div>
          <label className="process-field process-field--full">
            <span>Selected material</span>
            <select aria-label="Material record" value={materialId} onChange={(event) => setMaterialId(event.target.value)}>
              <option value="">Not selected</option>
              {materials.map((material) => <option key={material.id} value={material.id}>{material.name}</option>)}
            </select>
          </label>
          {materialId && (
            <div className="process-material-note">
              {materials.find((material) => material.id === materialId)?.properties.length ?? 0} material properties recorded.
            </div>
          )}
          <button className="button button--secondary" type="button" onClick={onNavigateToMaterials}>
            Add or review materials
          </button>
        </section>

        <section className="process-card process-card--wide" aria-labelledby="process-scenario-heading">
          <div className="process-card__heading">
            <span className="process-step">06</span>
            <div>
              <h3 id="process-scenario-heading">Review and save a scenario</h3>
              <p>Save drafts even when incomplete; missing values stay visible and are never auto-filled.</p>
            </div>
          </div>
          <form className="process-form process-form--scenario" onSubmit={submitScenario}>
            <label className="process-field">
              <span>Scenario name</span>
              <input required maxLength={160} value={scenarioName} onChange={(event) => setScenarioName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Input source</span>
              <select
                aria-label="Scenario input source"
                value={gasStreamId ? "gas" : referenceCaseId ? "literature" : ""}
                onChange={(event) => {
                  if (event.target.value === "gas") setReferenceCaseId("");
                  if (event.target.value === "literature") setGasStreamId("");
                  if (!event.target.value) {
                    setGasStreamId("");
                    setReferenceCaseId("");
                  }
                }}
              >
                <option value="">Not selected</option>
                <option value="gas">Project gas stream</option>
                <option value="literature">Literature reference case</option>
              </select>
            </label>
            <label className="process-field process-field--full">
              <span>Scenario notes (optional)</span>
              <textarea rows={2} value={scenarioNotes} onChange={(event) => setScenarioNotes(event.target.value)} />
            </label>
            <button className="button button--primary" disabled={!selectedProject || !industryCode || !technologyCode || savingAction === "scenario"} type="submit">
              {savingAction === "scenario" ? "Saving…" : "Save scenario draft"}
            </button>
          </form>
          <div className="process-limit-note">
            <strong>Scientific boundary</strong>
            <p>
              No prediction model is used. Process results shown here come only
              from persisted engineering calculation runs; a result remains
              unavailable until its backend calculation is run with sufficient
              inputs. Time-resolved process profiles are not inferred.
            </p>
          </div>
          <div className="process-scenarios">
            <div className="process-scenarios__heading">
              <div>
                <h4>Saved scenarios</h4>
                <p>Select up to three to compare recorded inputs.</p>
              </div>
              <span>{scenarios.length} saved</span>
            </div>
            {scenarios.length === 0 ? (
              <div className="process-empty-inline">No scenarios saved for this project yet.</div>
            ) : (
              <div className="process-scenario-list">
                {scenarios.map((scenario) => (
                  <article className="process-scenario" key={scenario.id}>
                    <label className="process-compare-check">
                      <input
                        type="checkbox"
                        checked={compareIds.includes(scenario.id)}
                        onChange={() => toggleCompare(scenario.id)}
                        disabled={!compareIds.includes(scenario.id) && compareIds.length >= 3}
                        aria-label={`Compare ${scenario.name}`}
                      />
                      <span>Compare</span>
                    </label>
                    <div className="process-scenario__main">
                      <div className="process-scenario__title">
                        <strong>{scenario.name}</strong>
                        <span className="process-status">{scenario.validation_report.completeness === "incomplete" ? "INPUTS INCOMPLETE" : "INPUTS RECORDED"}</span>
                      </div>
                      <p>{scenario.industry_code.replace(/_/g, " ")} · {scenario.input_snapshot.capture_technology && typeof scenario.input_snapshot.capture_technology === "object" && "name" in scenario.input_snapshot.capture_technology ? String(scenario.input_snapshot.capture_technology.name) : scenario.technology_code}</p>
                      <ul className="process-missing">
                        {scenario.validation_report.missing_inputs.slice(0, 5).map((item) => <li key={item}>{warningKey(item)}</li>)}
                      </ul>
                    </div>
                    <div className="process-scenario__actions">
                      <button
                        className="button button--secondary"
                        type="button"
                        disabled={activeScenarioId === scenario.id}
                        aria-pressed={activeScenarioId === scenario.id}
                        onClick={() => onSelectActiveScenario(selectedProject, scenario.id)}
                      >
                        {activeScenarioId === scenario.id ? "Active" : "Set active"}
                      </button>
                      <input
                        aria-label={`Rename ${scenario.name}`}
                        value={renameValues[scenario.id] ?? scenario.name}
                        onChange={(event) => setRenameValues((current) => ({ ...current, [scenario.id]: event.target.value }))}
                      />
                      <button className="button button--secondary" type="button" disabled={savingAction === `rename-${scenario.id}`} onClick={() => void submitRename(scenario)}>Rename</button>
                      <button className="button button--secondary" type="button" disabled={savingAction === `duplicate-${scenario.id}`} onClick={() => void duplicateScenario(scenario)}>Duplicate</button>
                      <button className="process-delete" type="button" disabled={savingAction === `delete-${scenario.id}`} onClick={() => void removeScenario(scenario)}>Delete</button>
                      <label className="process-field engineering-analysis-input">
                        <span>Traceable engineering analysis inputs (JSON)</span>
                        <textarea
                          value={analysisJsonFor(scenario)}
                          onChange={(event) => setEngineeringAnalysisJsons((current) => ({
                            ...current,
                            [scenario.id]: event.target.value,
                          }))}
                          aria-label={`Engineering analysis inputs for ${scenario.name}`}
                        />
                        <small>
                          For Nm3/h, include the confirmed flow_reference_temperature and
                          flow_reference_pressure here. Save them to this scenario so
                          engineering and Phase 3 calculations use the same explicit basis.
                        </small>
                      </label>
                      <button
                        className="button button--secondary"
                        type="button"
                        disabled={savingAction === `analysis-inputs-${scenario.id}`}
                        onClick={() => void saveScenarioAnalysisInputs(scenario)}
                      >
                        {savingAction === `analysis-inputs-${scenario.id}` ? "Saving…" : "Save analysis inputs"}
                      </button>
                      <div className="engineering-actions" aria-label={`Engineering calculations for ${scenario.name}`}>
                        {(["industrial_case", "process_chain", "process_basis", "process_run", "mass_balance", "molar_balance", "co2_capture", "adsorption_cycle", "regeneration_cycle", "adsorbent_degradation", "energy_balance", "equipment_sizing"] as EngineeringCalculationType[]).map((calculationType) => (
                          <button
                            className="button button--secondary"
                            type="button"
                            key={calculationType}
                            disabled={runningCalculation === `${scenario.id}:${calculationType}`}
                            onClick={() => void runCalculation(scenario, calculationType)}
                          >
                            {runningCalculation === `${scenario.id}:${calculationType}` ? "Running…" : calculationType === "industrial_case" ? "Excel cement benchmark" : calculationType.replace(/_/g, " ")}
                          </button>
                        ))}
                      </div>
                      {activeScenarioId === scenario.id && (
                        <div className="engineering-actions" aria-label={`Process synthesis for ${scenario.name}`}>
                          <button
                            className="button button--primary"
                            type="button"
                            disabled={processSynthesisLoading}
                            onClick={() => void generateSynthesis(scenario)}
                          >
                            {processSynthesisLoading ? "Synthesizing…" : "Generate process synthesis"}
                          </button>
                        </div>
                      )}
                    </div>
                    {activeScenarioId === scenario.id && processSynthesisLoading ? (
                      <p className="process-helper">Loading persisted process synthesis…</p>
                    ) : null}
                    {activeScenarioId === scenario.id && processSynthesisError ? (
                      <div className="process-alert process-alert--error" role="alert">{processSynthesisError}</div>
                    ) : null}
                    {activeScenarioId === scenario.id && processSynthesis ? (
                      <div className="engineering-run" aria-label="Persisted process synthesis">
                        <div className="engineering-run__heading">
                          <strong>Generated process topology</strong>
                          <span className={`process-status ${processSynthesis.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                            {processSynthesis.status.replace(/_/g, " ").toUpperCase()}
                          </span>
                        </div>
                        <p><strong>Unit operations:</strong> {processSynthesis.unit_operations.map((item) => String(item.tag)).join(", ") || "None"}</p>
                        <p><strong>Streams:</strong> {processSynthesis.streams.map((item) => String(item.tag)).join(", ") || "None"}</p>
                        <p><strong>Equipment:</strong> {processSynthesis.equipment.map((item) => String(item.tag)).join(", ") || "None"}</p>
                        <p><strong>Balance:</strong> {String(processSynthesis.balance_status.status ?? "not_reported")}</p>
                        {processSynthesis.missing_inputs.length > 0 && (
                          <p><strong>Missing:</strong> {processSynthesis.missing_inputs.join(", ")}</p>
                        )}
                        {processSynthesis.warnings.length > 0 && (
                          <p><strong>Warnings:</strong> {processSynthesis.warnings.join(" ")}</p>
                        )}
                        {processSynthesis.limitations.length > 0 && (
                          <p><strong>Limitations:</strong> {processSynthesis.limitations.join(" ")}</p>
                        )}
                      </div>
                    ) : null}
                    {calculationRuns.filter((run) => run.scenario_id === scenario.id).slice(0, 3).map((run) => (
                      <div className="engineering-run" key={run.id}>
                        <div className="engineering-run__heading">
                          <strong>{run.calculation_type.replace(/_/g, " ")}</strong>
                          <span className={`process-status ${run.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                            {run.status === "ready" ? "READY" : "BLOCKED"}
                          </span>
                        </div>
                        <p><strong>Method:</strong> {String(run.method.equation ?? "No equation recorded")}</p>
                        {run.method.equations?.map((equation) => (
                          <details className="engineering-equation" key={`${equation.equation_id}:${equation.version}`}>
                            <summary>
                              {equation.name} · {equation.equation_id} v{equation.version}
                            </summary>
                            <p><strong>Formula:</strong> {equation.formula}</p>
                            <p><strong>Engineering form:</strong> {equation.formula_notation}</p>
                            <p><strong>Purpose:</strong> {equation.engineering_purpose}</p>
                            <p><strong>Variables and units:</strong> {equation.variables.map((variable) => `${variable.symbol} (${variable.unit}): ${variable.definition}`).join("; ")}</p>
                            <p><strong>Technology:</strong> {equation.applicable_technology.join(", ")}</p>
                            <p><strong>Workflow:</strong> {equation.workflow_stages.join("; ")}</p>
                            <p><strong>Validity:</strong> {Object.entries(equation.validity_range).map(([key, value]) => `${key}: ${value}`).join("; ")}</p>
                            <p><strong>Assumptions:</strong> {equation.assumptions.join("; ")}</p>
                            <p><strong>Limitations:</strong> {equation.limitations.join("; ")}</p>
                            <p><strong>Implementation:</strong> {equation.implementation_path} · {equation.implementation_function}</p>
                            <p><strong>Validation:</strong> {equation.validation_status.join(", ")}</p>
                            {equation.sources.map((source) => (
                              <p key={`${equation.equation_id}:${source.source_id}`}>
                                <strong>Source:</strong> {source.authors} ({source.publication_year}), <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>, {source.source_location}. Source: {source.source_verification_status}; independent check: {source.independent_validation_status}.
                              </p>
                            ))}
                          </details>
                        ))}
                        {run.missing_inputs.length > 0 && (
                          <p><strong>Missing inputs:</strong> {run.missing_inputs.join(", ")}</p>
                        )}
                        {run.warnings.length > 0 && (
                          <p><strong>Warnings:</strong> {run.warnings.join(" ")}</p>
                        )}
                        {Object.keys(run.results).length > 0 && (
                          <pre>{JSON.stringify(run.results, null, 2)}</pre>
                        )}
                        <p className="engineering-run__trace">
                          Version {run.calculation_version} · SHA-256 {run.input_hash.slice(0, 16)}…
                        </p>
                      </div>
                    ))}
                  </article>
                ))}
              </div>
            )}
          </div>
          {comparisonScenarios.length > 0 && (
            <div className="process-comparison" aria-label="Scenario input comparison">
              <h4>Scenario input comparison</h4>
              <div className="process-comparison__table">
                <div className="process-comparison__row process-comparison__row--head">
                  <strong>Recorded field</strong>
                  {comparisonScenarios.map((scenario) => <strong key={scenario.id}>{scenario.name}</strong>)}
                </div>
                {[
                  ["Industry", (scenario: ProcessScenario) => scenario.industry_code],
                  ["Emission source", (scenario: ProcessScenario) => scenario.source_id ?? "Not selected"],
                  ["Gas stream", (scenario: ProcessScenario) => scenario.gas_stream_id ?? "Not selected"],
                  ["Literature case", (scenario: ProcessScenario) => scenario.literature_case_id ?? "Not selected"],
                  ["Capture technology", (scenario: ProcessScenario) => scenario.technology_code],
                  ["Configuration", (scenario: ProcessScenario) => scenario.configuration_id ?? "Not selected"],
                  ["Material", (scenario: ProcessScenario) => scenario.material_id ?? "Not selected"],
                  ["Missing inputs", (scenario: ProcessScenario) => scenario.validation_report.missing_inputs.map(warningKey).join(", ") || "None reported"],
                ].map(([label, getter]) => (
                  <div className="process-comparison__row" key={String(label)}>
                    <span>{String(label)}</span>
                    {comparisonScenarios.map((scenario) => (
                      <span key={scenario.id}>{String((getter as (item: ProcessScenario) => string)(scenario))}</span>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
        <ProcessEngineeringVisualizations
          scenario={activeScenario}
          gasStream={activeScenarioStream}
          configuration={activeScenarioConfiguration}
          technologies={projectDataReady ? technologies : []}
          runs={activeProcessData.runs}
        />
      </div>
      </div>
      </details>
    </div>
  );
}
