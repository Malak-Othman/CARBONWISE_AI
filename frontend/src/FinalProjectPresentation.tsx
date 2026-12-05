import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  compareProcessScenarios,
  getApiErrorMessage,
  getProcessSynthesis,
  getProjectEngineeringBasis,
  getVisualizationSnapshot,
  listCaptureTechnologies,
  listDatasets,
  listMaterials,
  type CalculationRun,
  type CaptureTechnology,
  type Dataset,
  type Material,
  type ProcessScenario,
  type ProcessSynthesisRun,
  type Project,
  type ProjectEngineeringBasis,
  type ScenarioComparisonResult,
  type VisualizationRun,
  type VisualizationSnapshot,
} from "./api";
import EngineeringBarChart from "./EngineeringBarChart";
import PresentationPlant3D from "./PresentationPlant3D";
import { PersistedProcessPFD } from "./ProcessDesigner";
import {
  extractIndustrialCaseResults,
  extractScalarResults,
  getScenarioComparisonMetrics,
} from "./scientificData";

type PresentationRun = {
  id: string;
  calculation_type: string;
  status: "ready" | "blocked" | string;
  results: Record<string, unknown>;
  missing_inputs: string[];
  warnings: string[];
};

type Metric = {
  id: string;
  label: string;
  value: number;
  unit: string;
  calculationType: string;
  runId: string;
};

const slideTitles = [
  "Project cover",
  "Executive summary",
  "Facility & design basis",
  "Technology selection",
  "Process description",
  "3D plant visualization",
  "Equipment design",
  "Capture performance",
  "Energy & utilities",
  "Economic assessment",
  "Environmental impact",
  "Scenario comparison",
  "Engineering conclusions",
  "Closing",
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringValue(value: unknown): string | null {
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  if (typeof value === "boolean") return String(value);
  return null;
}

function capture<T>(
  label: string,
  promise: Promise<T>,
): Promise<{ label: string; value: T | null; error: string | null }> {
  return promise.then(
    (value) => ({ label, value, error: null }),
    (error: unknown) => ({ label, value: null, error: `${label}: ${getApiErrorMessage(error)}` }),
  );
}

function normalizeVisualizationRun(
  run: VisualizationRun,
  fallbackType: string,
): PresentationRun {
  return {
    id: run.id,
    calculation_type: run.calculation_type ?? run.objective ?? fallbackType,
    status: run.status,
    results: run.results,
    missing_inputs: run.missing_inputs ?? [],
    warnings: run.warnings ?? [],
  };
}

function collectMetrics(runs: PresentationRun[]): Metric[] {
  const metrics: Metric[] = [];

  runs.filter((run) => run.status === "ready").forEach((run) => {
    const industrialCaseResults = run.calculation_type === "industrial_case"
      ? extractIndustrialCaseResults(run.results)
      : [];
    industrialCaseResults.forEach((result) => {
      const value = Number(result.value);
      if (!Number.isFinite(value)) return;
      metrics.push({
        id: `${run.id}:${result.key}`,
        label: result.label,
        value,
        unit: result.unit,
        calculationType: run.calculation_type,
        runId: run.id,
      });
    });
    const industrialCasePaths = new Set(industrialCaseResults.map((result) => result.key));
    const visit = (
      value: unknown,
      path: string[],
      inheritedUnit: string | null,
      depth: number,
    ) => {
      if (depth > 6 || metrics.length >= 160) return;
      if (Array.isArray(value)) {
        value.forEach((item, index) => visit(item, [...path, String(index + 1)], inheritedUnit, depth + 1));
        return;
      }
      if (isRecord(value)) {
        const numericValue = Number(value.value);
        const explicitUnit = stringValue(value.unit);
        if (Number.isFinite(numericValue) && explicitUnit) {
          metrics.push({
            id: `${run.id}:${path.join(".")}`,
            label: path.join(" · ").replace(/_/g, " ") || run.calculation_type,
            value: numericValue,
            unit: explicitUnit,
            calculationType: run.calculation_type,
            runId: run.id,
          });
          return;
        }
        Object.entries(value).forEach(([key, child]) => {
          if (key === "unit" || key === "units" || key.endsWith("_id")) return;
          visit(child, [...path, key], inheritedUnit, depth + 1);
        });
        return;
      }
      if (typeof value !== "number" && typeof value !== "string") return;
      if (typeof value === "string" && !value.trim()) return;
      const numericValue = typeof value === "number" ? value : Number(value);
      if (!Number.isFinite(numericValue)) return;
      if (industrialCasePaths.has(path.join("."))) return;
      const key = path[path.length - 1] ?? run.calculation_type;
      if (/^(id|status|version|count|index)$/i.test(key) || key.endsWith("_id")) return;
      const scalar = extractScalarResults({ [key]: value })[0];
      metrics.push({
        id: `${run.id}:${path.join(".")}`,
        label: path.join(" · ").replace(/_/g, " "),
        value: numericValue,
        unit: inheritedUnit ?? scalar?.unit ?? "Unit not reported",
        calculationType: run.calculation_type,
        runId: run.id,
      });
    };

    visit(run.results, [], null, 0);
  });

  return metrics;
}

function categoryMetrics(metrics: Metric[], pattern: RegExp): Metric[] {
  return metrics.filter((metric) => pattern.test(`${metric.calculationType} ${metric.label}`));
}

function formatValue(value: number) {
  return value.toLocaleString(undefined, { maximumFractionDigits: 5 });
}

function MetricTable({
  metrics,
  emptyMessage,
}: {
  metrics: Metric[];
  emptyMessage: string;
}) {
  if (metrics.length === 0) {
    return <p className="project-presentation__empty">{emptyMessage}</p>;
  }
  return (
    <div className="project-presentation__table-wrap">
      <table className="project-presentation__table">
        <thead>
          <tr><th>Persisted result</th><th>Value</th><th>Calculation</th></tr>
        </thead>
        <tbody>
          {metrics.map((metric) => (
            <tr key={metric.id}>
              <td>{metric.label}</td>
              <td>{formatValue(metric.value)} {metric.unit}</td>
              <td>{metric.calculationType.replace(/_/g, " ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ZoomableChart({ children }: { children: ReactNode }) {
  const [zoom, setZoom] = useState(1);
  return (
    <div className="project-presentation__chart">
      <label>
        Chart zoom
        <input
          type="range"
          min="1"
          max="1.6"
          step="0.1"
          value={zoom}
          onChange={(event) => setZoom(Number(event.target.value))}
          aria-label="Chart zoom"
        />
        <output>{Math.round(zoom * 100)}%</output>
      </label>
      <div className="project-presentation__chart-viewport">
        <div
          className="project-presentation__chart-scaled"
          style={{ transform: `scale(${zoom})`, width: `${100 / zoom}%` }}
        >
          {children}
        </div>
      </div>
    </div>
  );
}

function ResultChart({
  metrics,
  title,
}: {
  metrics: Metric[];
  title: string;
}) {
  const unit = metrics.find((metric) =>
    !["Unit not reported", "Unit unavailable", "Currency unavailable"].includes(metric.unit),
  )?.unit;
  const data = unit
    ? metrics.filter((metric) => metric.unit === unit).slice(0, 6)
    : [];
  if (!unit || data.length === 0) {
    return <p className="project-presentation__empty">No chartable result with an explicit unit is available.</p>;
  }
  return (
    <ZoomableChart>
      <EngineeringBarChart
        description={title}
        unit={unit}
        data={data.map((metric) => ({
          id: metric.id,
          label: metric.label,
          value: metric.value,
        }))}
      />
    </ZoomableChart>
  );
}

function RecordList({
  rows,
  emptyMessage,
}: {
  rows: Array<{ label: string; value: string }>;
  emptyMessage: string;
}) {
  if (rows.length === 0) return <p className="project-presentation__empty">{emptyMessage}</p>;
  return (
    <dl className="project-presentation__record-list">
      {rows.map((row) => (
        <div key={row.label}>
          <dt>{row.label}</dt>
          <dd>{row.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function basisRows(basis: ProjectEngineeringBasis | null) {
  return (basis?.groups ?? [])
    .filter((group) => group.resolved_value)
    .map((group) => ({
      label: `${group.parameter}${group.scope ? ` · ${group.scope}` : ""}`,
      value: [
        stringValue(group.resolved_value?.raw_value) ?? "Not available",
        group.resolved_value?.unit,
        group.resolved_value?.classification,
        group.resolved_value?.verification_status,
      ].filter(Boolean).join(" · "),
    }));
}

function snapshotRows(snapshot: Record<string, unknown>) {
  return Object.entries(snapshot)
    .filter(([, value]) => value === null || typeof value !== "object")
    .map(([label, value]) => ({
      label: label.replace(/_/g, " "),
      value: stringValue(value) ?? "Not available",
    }));
}

function resultFromEquipment(value: unknown) {
  if (!isRecord(value)) return null;
  const dimensions = isRecord(value.preliminary_dimensions) ? value.preliminary_dimensions : null;
  const duty = isRecord(value.design_duty) ? value.design_duty : null;
  const power = isRecord(value.design_power) ? value.design_power : null;
  const details = [
    dimensions ? `Dimensions ${JSON.stringify(dimensions)}` : null,
    duty ? `Duty ${stringValue(duty.value) ?? "Not available"} ${stringValue(duty.unit) ?? ""}` : null,
    power ? `Power ${stringValue(power.value) ?? "Not available"} ${stringValue(power.unit) ?? ""}` : null,
  ].filter(Boolean);
  return {
    tag: stringValue(value.tag) ?? "Tag not available",
    name: stringValue(value.service) ?? stringValue(value.equipment_type) ?? "Name not available",
    type: stringValue(value.equipment_type) ?? "Not available",
    status: stringValue(value.sizing_status) ?? "Not available",
    details: details.length ? details.join("; ") : "Sizing parameters not available in current synthesis.",
  };
}

function SlideFrame({
  number,
  kicker,
  title,
  children,
}: {
  number: string;
  kicker: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="project-presentation__slide" key={number}>
      <div className="project-presentation__slide-heading">
        <span>{number} / 14 · {kicker}</span>
        <h1>{title}</h1>
      </div>
      {children}
    </section>
  );
}

export default function FinalProjectPresentation({
  project,
  scenario,
  scenarios,
  calculationRuns,
  onClose,
}: {
  project: Project;
  scenario: ProcessScenario;
  scenarios: ProcessScenario[];
  calculationRuns: CalculationRun[];
  onClose: () => void;
}) {
  const rootRef = useRef<HTMLDivElement>(null);
  const [activeSlide, setActiveSlide] = useState(0);
  const [showOverview, setShowOverview] = useState(false);
  const [basis, setBasis] = useState<ProjectEngineeringBasis | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [technologies, setTechnologies] = useState<CaptureTechnology[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [synthesis, setSynthesis] = useState<ProcessSynthesisRun | null>(null);
  const [visualization, setVisualization] = useState<VisualizationSnapshot | null>(null);
  const [comparison, setComparison] = useState<ScenarioComparisonResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadIssues, setLoadIssues] = useState<string[]>([]);
  const [fullscreen, setFullscreen] = useState(false);
  const [interactionIssue, setInteractionIssue] = useState<string | null>(null);

  const comparisonScenarioIds = useMemo(
    () => [scenario.id, ...scenarios.filter((item) => item.id !== scenario.id).map((item) => item.id)].slice(0, 3),
    [scenario.id, scenarios],
  );

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadIssues([]);
    const requests = [
      capture("Project engineering basis", getProjectEngineeringBasis(project.id)),
      capture("Project datasets", listDatasets(project.id)),
      capture("Capture technology catalog", listCaptureTechnologies(project.id)),
      capture("Project materials", listMaterials(project.id)),
      capture("Process synthesis", getProcessSynthesis(project.id, scenario.id)),
      capture("Engineering result snapshot", getVisualizationSnapshot(project.id, scenario.id)),
      comparisonScenarioIds.length > 1
        ? capture("Scenario comparison", compareProcessScenarios(project.id, comparisonScenarioIds))
        : Promise.resolve({ label: "Scenario comparison", value: null, error: null }),
    ];

    void Promise.all(requests).then((results) => {
      if (!active) return;
      const [basisResult, datasetResult, technologyResult, materialResult, synthesisResult, snapshotResult, comparisonResult] = results;
      if (basisResult.value) setBasis(basisResult.value as ProjectEngineeringBasis);
      if (datasetResult.value) setDatasets(datasetResult.value as Dataset[]);
      if (technologyResult.value) setTechnologies(technologyResult.value as CaptureTechnology[]);
      if (materialResult.value) setMaterials(materialResult.value as Material[]);
      if (synthesisResult.value) setSynthesis(synthesisResult.value as ProcessSynthesisRun);
      if (snapshotResult.value) setVisualization(snapshotResult.value as VisualizationSnapshot);
      if (comparisonResult.value) setComparison(comparisonResult.value as ScenarioComparisonResult);
      setLoadIssues(results.flatMap((result) => result.error ? [result.error] : []));
      setLoading(false);
    });

    return () => {
      active = false;
    };
  }, [project.id, scenario.id, comparisonScenarioIds]);

  useEffect(() => {
    const syncFullscreen = () => setFullscreen(document.fullscreenElement === rootRef.current);
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target;
      if (target instanceof HTMLElement && (
        target.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)
      )) return;
      if (event.key === "Escape") {
        event.preventDefault();
        if (document.fullscreenElement) {
          void document.exitFullscreen().then(onClose).catch((error: unknown) => {
            setInteractionIssue(`Could not exit browser full screen: ${getApiErrorMessage(error)}`);
          });
        } else {
          onClose();
        }
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        setActiveSlide((current) => Math.min(slideTitles.length - 1, current + 1));
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        setActiveSlide((current) => Math.max(0, current - 1));
      }
    };
    document.addEventListener("fullscreenchange", syncFullscreen);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("fullscreenchange", syncFullscreen);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [onClose]);

  const resultRuns = useMemo(() => {
    const normalized: PresentationRun[] = calculationRuns.map((run) => ({
      id: run.id,
      calculation_type: run.calculation_type,
      status: run.status,
      results: run.results,
      missing_inputs: run.missing_inputs,
      warnings: run.warnings,
    }));
    if (visualization) {
      const extra = [
        ...visualization.engineering.map((run) => normalizeVisualizationRun(run, "engineering")),
        ...visualization.tea.map((run) => normalizeVisualizationRun(run, "economics")),
        ...visualization.carbon.map((run) => normalizeVisualizationRun(run, "carbon_accounting")),
      ];
      const ids = new Set(normalized.map((run) => run.id));
      extra.forEach((run) => {
        if (!ids.has(run.id)) normalized.push(run);
      });
    }
    return normalized;
  }, [calculationRuns, visualization]);
  const metrics = useMemo(() => collectMetrics(resultRuns), [resultRuns]);
  const captureMetrics = useMemo(
    () => categoryMetrics(metrics, /capture|co2|mass.balance|industrial.case|carbon.accounting|emission/i),
    [metrics],
  );
  const energyMetrics = useMemo(
    () => categoryMetrics(metrics, /energy|utility|power|duty|heat|electric|steam|cooling/i),
    [metrics],
  );
  const economicMetrics = useMemo(
    () => categoryMetrics(metrics, /econom|tea|cost|capex|opex|lcoc|npv|payback/i),
    [metrics],
  );
  const environmentalMetrics = useMemo(
    () => categoryMetrics(metrics, /carbon|emission|avoided|stored|sequestered|captured_annual|annual captured/i),
    [metrics],
  );
  const comparisonMetrics = useMemo(
    () => comparison ? getScenarioComparisonMetrics(comparison) : [],
    [comparison],
  );
  const comparisonNames = comparison?.scenarios.map((item) => item.name) ?? [];
  const basisInformation = basisRows(basis);
  const inputInformation = snapshotRows(scenario.input_snapshot);
  const selectedTechnology = technologies.find((item) => item.code === scenario.technology_code);
  const selectedMaterial = materials.find((item) => item.id === scenario.material_id);
  const sourceDatasetIds = [
    scenario.input_snapshot.dataset_id,
    scenario.input_snapshot.source_dataset_id,
    scenario.input_snapshot.gas_stream_dataset_id,
  ].flatMap((value) => typeof value === "string" ? [value] : []);
  const linkedDatasets = datasets.filter((dataset) => sourceDatasetIds.includes(dataset.id));
  const currentSynthesis = synthesis && !synthesis.is_stale ? synthesis : null;
  const equipmentRows = (currentSynthesis?.equipment ?? []).map(resultFromEquipment).filter(
    (item): item is NonNullable<ReturnType<typeof resultFromEquipment>> => item !== null,
  );
  const missingInputs = [...new Set([
    ...resultRuns.flatMap((run) => run.missing_inputs),
    ...(synthesis?.missing_inputs ?? []),
    ...(synthesis?.is_stale && synthesis.stale_reason ? [synthesis.stale_reason] : []),
    ...Object.values(basis?.module_gaps ?? {}).flat(),
  ])];
  const warnings = [...new Set([
    ...resultRuns.flatMap((run) => run.warnings),
    ...(synthesis?.warnings ?? []),
    ...(synthesis?.limitations ?? []),
  ])];

  async function toggleFullscreen() {
    const root = rootRef.current;
    if (!root) return;
    setInteractionIssue(null);
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await root.requestFullscreen();
    } catch (error) {
      setInteractionIssue(`Full-screen mode could not be changed: ${getApiErrorMessage(error)}`);
    }
  }

  const renderSlide = () => {
    switch (activeSlide) {
      case 0:
        return (
          <SlideFrame number="01" kicker="CARBONWISE · ENGINEERING PRESENTATION" title={project.name}>
            <div className="project-presentation__cover">
              <div>
                <span className="project-presentation__eyebrow">CCUS PROJECT PRESENTATION</span>
                <h2>{project.name}</h2>
                <p>{scenario.name} · {scenario.industry_code.replace(/_/g, " ")}</p>
                <p>{project.description || "Facility description not available in project record."}</p>
              </div>
              <dl>
                <div><dt>Capture technology</dt><dd>{(selectedTechnology?.name ?? scenario.technology_code) || "Not available"}</dd></div>
                <div><dt>Presentation date</dt><dd>{new Date().toLocaleDateString()}</dd></div>
                <div><dt>Scenario status</dt><dd>{scenario.status}</dd></div>
              </dl>
            </div>
          </SlideFrame>
        );
      case 1:
        return (
          <SlideFrame number="02" kicker="RESULTS AT A GLANCE" title="Executive summary">
            <p className="project-presentation__lead">
              Selected project and scenario results are read from persisted calculation runs. Values below retain their calculation type and reported units.
            </p>
            <div className="project-presentation__summary-grid">
              {[
                ["Capture performance", captureMetrics],
                ["Energy & utilities", energyMetrics],
                ["Economics", economicMetrics],
                ["Environmental impact", environmentalMetrics],
              ].map(([label, rows]) => {
                const metricsForGroup = rows as Metric[];
                const primary = metricsForGroup[0];
                return (
                  <article key={label as string}>
                    <span>{label as string}</span>
                    <strong>{primary ? `${formatValue(primary.value)} ${primary.unit}` : "Not available"}</strong>
                    <small>{primary ? primary.label : "No ready result in this category"}</small>
                  </article>
                );
              })}
            </div>
            <p className="project-presentation__note">
              Results are preliminary to the extent indicated by the selected run’s status, assumptions, warnings, and evidence classification; no additional calculations are performed for this presentation.
            </p>
          </SlideFrame>
        );
      case 2:
        return (
          <SlideFrame number="03" kicker="INDUSTRIAL FACILITY" title="Facility & design basis">
            <div className="project-presentation__columns">
              <div>
                <h2>Scenario inputs</h2>
                <RecordList rows={inputInformation} emptyMessage="No scalar design-basis inputs are recorded in the selected scenario snapshot." />
                <h2>Resolved engineering basis</h2>
                <RecordList rows={basisInformation.slice(0, 14)} emptyMessage="No resolved engineering-basis values are available." />
              </div>
              <aside className="project-presentation__provenance">
                <h2>Data provenance</h2>
                <p>Selected scenario dataset association</p>
                {linkedDatasets.length > 0 ? linkedDatasets.map((dataset) => (
                  <div key={dataset.id}><strong>{dataset.original_filename}</strong><small>{dataset.validation_status} · uploaded {new Date(dataset.uploaded_at).toLocaleDateString()}</small></div>
                )) : <p className="project-presentation__empty">Not explicitly linked in the selected scenario snapshot.</p>}
                <p>Project datasets</p>
                {datasets.length > 0 ? datasets.map((dataset) => (
                  <div key={dataset.id}><strong>{dataset.original_filename}</strong><small>{dataset.row_count} rows · {dataset.validation_status}</small></div>
                )) : <p className="project-presentation__empty">Not available in current project data.</p>}
                <small>Only project records and their recorded classifications are shown; dataset association is not inferred.</small>
              </aside>
            </div>
          </SlideFrame>
        );
      case 3:
        return (
          <SlideFrame number="04" kicker="TECHNOLOGY DECISION" title="Technology selection">
            <div className="project-presentation__decision">
              <div>
                <span>Selected technology</span>
                <h2>{(selectedTechnology?.name ?? scenario.technology_code) || "Not available"}</h2>
                <p>{selectedTechnology?.description ?? "Technology description is not available in the selected project catalog."}</p>
                <small>Technology code: {scenario.technology_code || "Not available"}</small>
              </div>
              <div>
                <span>Selected material / solvent</span>
                <h2>{selectedMaterial?.name ?? "Not selected / not available"}</h2>
                <p>{selectedMaterial?.description ?? "No selected material description is available."}</p>
                {selectedMaterial && (
                  <ul>{selectedMaterial.properties.slice(0, 8).map((property) => (
                    <li key={`${property.label}:${property.value}`}>{property.label}: {property.value}{property.unit ? ` ${property.unit}` : ""} · {property.classification}</li>
                  ))}</ul>
                )}
              </div>
            </div>
            <p className="project-presentation__note">
              Selection rationale and alternative assessments are shown only when recorded in this project; absent evidence is not replaced with a generated recommendation.
            </p>
            <RecordList
              rows={resultRuns.flatMap((run) => run.warnings.map((warning) => ({
                label: run.calculation_type.replace(/_/g, " "),
                value: warning,
              })))}
              emptyMessage="No selection-related warnings were recorded in the available calculation runs."
            />
          </SlideFrame>
        );
      case 4:
        return (
          <SlideFrame number="05" kicker="PERSISTED PROCESS TOPOLOGY" title="Process description">
            {currentSynthesis?.equipment.length ? (
              <>
                <p className="project-presentation__lead">
                  Unit operations and streams are displayed from the selected scenario’s persisted process synthesis.
                </p>
                <PersistedProcessPFD synthesis={currentSynthesis} />
                <div className="project-presentation__steps">
                  {currentSynthesis.unit_operations.map((unit, index) => (
                    <article key={String(unit.id ?? index)}>
                      <span>{String(unit.tag ?? unit.id ?? `Unit ${index + 1}`)}</span>
                      <strong>{String(unit.service ?? unit.type ?? "Unit operation")}</strong>
                      <small>{String(unit.status ?? "Status not available")}</small>
                    </article>
                  ))}
                </div>
                <p className="project-presentation__note">
                  The PFD draws only stored unit endpoints and stream records. Unrecorded connections and operating conditions are not inferred.
                </p>
              </>
            ) : (
              <p className="project-presentation__empty">Not available in current project data: {synthesis?.stale_reason ?? "no current persisted process-synthesis equipment topology exists for this scenario."}</p>
            )}
          </SlideFrame>
        );
      case 5:
        return (
          <SlideFrame number="06" kicker="SPATIAL EQUIPMENT VIEW" title="3D plant visualization">
            {currentSynthesis?.equipment.length ? (
              <>
                <p className="project-presentation__note">
                  Equipment records and explicit stream endpoints come from the selected scenario’s process synthesis. Relative placement is conceptual unless project sizing dimensions are available.
                </p>
                <PresentationPlant3D key={currentSynthesis.id} model={currentSynthesis} />
              </>
            ) : (
              <p className="project-presentation__empty">Not available in current project data: {synthesis?.stale_reason ?? "no current persisted process synthesis exists for this scenario."}</p>
            )}
          </SlideFrame>
        );
      case 6:
        return (
          <SlideFrame number="07" kicker="EQUIPMENT REGISTER" title="Equipment design">
            {equipmentRows.length > 0 ? (
              <div className="project-presentation__table-wrap">
                <table className="project-presentation__table">
                  <thead><tr><th>Tag</th><th>Equipment / function</th><th>Design status</th><th>Available sizing basis</th></tr></thead>
                  <tbody>{equipmentRows.map((item) => (
                    <tr key={item.tag}><td>{item.tag}</td><td>{item.name}<small>{item.type}</small></td><td>{item.status}</td><td>{item.details}</td></tr>
                  ))}</tbody>
                </table>
              </div>
            ) : (
              <p className="project-presentation__empty">Not available in current project data: no equipment records are present in process synthesis.</p>
            )}
            <p className="project-presentation__note">No dimensions or duties are estimated for this presentation; unavailable parameters are explicitly identified above.</p>
          </SlideFrame>
        );
      case 7:
        return (
          <SlideFrame number="08" kicker="PERSISTED CALCULATION OUTPUTS" title="Capture performance">
            <ResultChart metrics={captureMetrics} title="Available capture results" />
            <MetricTable metrics={captureMetrics} emptyMessage="Not available in current project results: no ready capture-related calculation output." />
          </SlideFrame>
        );
      case 8:
        return (
          <SlideFrame number="09" kicker="UTILITIES AND DUTIES" title="Energy & utilities">
            <ResultChart metrics={energyMetrics} title="Available energy and utility results" />
            <MetricTable metrics={energyMetrics} emptyMessage="Not available in current project results: no ready energy or utility calculation output." />
          </SlideFrame>
        );
      case 9:
        return (
          <SlideFrame number="10" kicker="TECHNO-ECONOMIC OUTPUTS" title="Economic assessment">
            <ResultChart metrics={economicMetrics} title="Available economic results" />
            <MetricTable metrics={economicMetrics} emptyMessage="Not available in current project results: no ready economic calculation output." />
            <p className="project-presentation__note">Economic assumptions and currency are shown only where present in persisted calculation results or their input snapshots.</p>
          </SlideFrame>
        );
      case 10:
        return (
          <SlideFrame number="11" kicker="CARBON ACCOUNTING" title="Environmental impact">
            <ResultChart metrics={environmentalMetrics} title="Available environmental results" />
            <MetricTable metrics={environmentalMetrics} emptyMessage="Not available in current project results: no ready carbon or emissions calculation output." />
            <p className="project-presentation__note">Calculation boundaries and source classification are defined by the originating persisted calculation run.</p>
          </SlideFrame>
        );
      case 11:
        return (
          <SlideFrame number="12" kicker="PROJECT SCENARIOS" title="Scenario comparison">
            {comparisonMetrics.length > 0 ? (
              <>
                <ZoomableChart>
                  <EngineeringBarChart
                    description={comparisonMetrics[0].label}
                    unit={comparisonMetrics[0].unit}
                    data={comparisonMetrics[0].values.map((item) => ({
                      id: item.scenarioId,
                      label: item.scenarioName,
                      value: item.value,
                      highlighted: item.scenarioId === scenario.id,
                    }))}
                  />
                </ZoomableChart>
                <div className="project-presentation__table-wrap">
                  <table className="project-presentation__table">
                    <thead><tr><th>Comparable metric</th>{comparisonNames.map((name) => <th key={name}>{name}</th>)}</tr></thead>
                    <tbody>{comparisonMetrics.slice(0, 12).map((metric) => (
                      <tr key={metric.id}>
                        <td>{metric.label} · {metric.unit}</td>
                        {metric.values.map((item) => <td key={item.scenarioId}>{formatValue(item.value)}</td>)}
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
              </>
            ) : (
              <p className="project-presentation__empty">
                {comparisonScenarioIds.length < 2
                  ? "Not available: this project has fewer than two scenarios to compare."
                  : "No compatible same-unit metrics are available for the selected project scenarios."}
              </p>
            )}
            {loadIssues.some((issue) => issue.startsWith("Scenario comparison:")) && (
              <p className="project-presentation__error">{loadIssues.find((issue) => issue.startsWith("Scenario comparison:"))}</p>
            )}
            <p className="project-presentation__note">Scenario names are taken from project records; they are not relabeled as conservative, base, or high-capture cases unless the project uses those names.</p>
          </SlideFrame>
        );
      case 12:
        return (
          <SlideFrame number="13" kicker="ENGINEERING REVIEW" title="Engineering conclusions">
            <div className="project-presentation__conclusion-columns">
              <section><h2>Persisted result status</h2><MetricTable metrics={metrics.slice(0, 12)} emptyMessage="No ready calculation outputs are available." /></section>
              <section><h2>Missing inputs / limitations</h2><RecordList rows={missingInputs.map((item, index) => ({ label: `Gap ${index + 1}`, value: item }))} emptyMessage="No missing-input messages were reported by the available runs." /></section>
            </div>
            <h2>Warnings and synthesis limitations</h2>
            <RecordList rows={warnings.map((item, index) => ({ label: `Notice ${index + 1}`, value: item }))} emptyMessage="No warnings or limitations were reported." />
            <p className="project-presentation__note">Use the recorded gaps and assumptions to define the next engineering work package. This presentation does not certify technical feasibility or detailed-design readiness.</p>
          </SlideFrame>
        );
      default:
        return (
          <SlideFrame number="14" kicker="CARBONWISE" title="Thank you">
            <div className="project-presentation__closing">
              <span>{project.name}</span>
              <strong>{captureMetrics[0] ? `${captureMetrics[0].label}: ${formatValue(captureMetrics[0].value)} ${captureMetrics[0].unit}` : "Project outcome not available in current persisted results."}</strong>
              <p>{scenario.name} · {scenario.technology_code}</p>
            </div>
          </SlideFrame>
        );
    }
  };

  return (
    <div className="project-presentation" ref={rootRef} role="dialog" aria-modal="true" aria-label={`${project.name} project presentation`}>
      <header className="project-presentation__header">
        <div className="project-presentation__brand">
          <strong>CARBONWISE</strong>
          <span>{project.name} · {scenario.name}</span>
        </div>
        <div className="project-presentation__header-actions">
          <button type="button" onClick={() => setShowOverview((current) => !current)} aria-expanded={showOverview}>Slide overview</button>
          <button type="button" onClick={() => void toggleFullscreen()}>{fullscreen ? "Exit full screen" : "Enter full screen"}</button>
          <button type="button" onClick={onClose}>Exit presentation</button>
        </div>
      </header>
      <div className="project-presentation__progress" aria-hidden="true">
        <span style={{ width: `${((activeSlide + 1) / slideTitles.length) * 100}%` }} />
      </div>
      <main className="project-presentation__main">
        {loading && <div className="project-presentation__loading" role="status">Loading selected project records…</div>}
        {loadIssues.length > 0 && (
          <div className="project-presentation__error" role="status">
            Some presentation sources could not be loaded: {loadIssues.join(" · ")}
          </div>
        )}
        {interactionIssue && <div className="project-presentation__error" role="alert">{interactionIssue}</div>}
        {renderSlide()}
      </main>
      {showOverview && (
        <nav className="project-presentation__overview" aria-label="Presentation slide overview">
          {slideTitles.map((title, index) => (
            <button
              type="button"
              key={title}
              className={index === activeSlide ? "is-active" : ""}
              onClick={() => {
                setActiveSlide(index);
                setShowOverview(false);
              }}
            >
              <span>{String(index + 1).padStart(2, "0")}</span>{title}
            </button>
          ))}
        </nav>
      )}
      <footer className="project-presentation__footer">
        <button type="button" onClick={() => setActiveSlide((current) => Math.max(0, current - 1))} disabled={activeSlide === 0}>Previous</button>
        <div>
          <span>{String(activeSlide + 1).padStart(2, "0")} / {slideTitles.length}</span>
          <nav aria-label="Slide navigation">
            {slideTitles.map((title, index) => (
              <button
                type="button"
                key={title}
                aria-label={`Go to slide ${index + 1}: ${title}`}
                aria-current={index === activeSlide ? "step" : undefined}
                className={index === activeSlide ? "is-active" : ""}
                onClick={() => setActiveSlide(index)}
              />
            ))}
          </nav>
          <span>Arrow keys · Esc to exit</span>
        </div>
        <button type="button" onClick={() => setActiveSlide((current) => Math.min(slideTitles.length - 1, current + 1))} disabled={activeSlide === slideTitles.length - 1}>Next</button>
      </footer>
    </div>
  );
}
