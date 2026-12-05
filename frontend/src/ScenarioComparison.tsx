import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  comparePhase3Scenarios,
  compareProcessScenarios,
  compareIndependentEngineeringScenarios,
  getApiErrorMessage,
  listProcessScenarios,
  type ProcessScenario,
  type Project,
  type ScenarioComparisonResult,
  type IndependentScenarioComparisonResult,
} from "./api";
import EngineeringBarChart from "./EngineeringBarChart";
import { getScenarioComparisonMetrics } from "./scientificData";
import { defaultComparisonScenarioIds } from "./scenarioSelection";
import { Phase3ScenarioComparisonVisualizations } from "./ModuleEngineeringVisualizations";

function ScenarioComparisonChart({
  comparison,
  activeScenarioId,
}: {
  comparison: ScenarioComparisonResult;
  activeScenarioId: string | null;
}) {
  const metrics = useMemo(() => getScenarioComparisonMetrics(comparison), [comparison]);
  const [selectedMetricId, setSelectedMetricId] = useState("");
  const selectedMetric = metrics.find((metric) => metric.id === selectedMetricId)
    ?? metrics[0];

  useEffect(() => {
    if (selectedMetric?.id !== selectedMetricId) {
      setSelectedMetricId(selectedMetric?.id ?? "");
    }
  }, [selectedMetric, selectedMetricId]);

  if (!selectedMetric) {
    return (
      <div className="scenario-chart-empty">
        <strong>No comparable numeric result with known units</strong>
        <p>
          Charts require the same explicitly unit-mapped metric in every selected ready run.
          Missing, blocked, reference-only, unsupported-unit, and version-incompatible values
          remain in the raw results below and are not compared.
        </p>
      </div>
    );
  }

  return (
    <section className="scenario-chart" aria-labelledby="scenario-chart-title">
      <div className="scenario-chart__heading">
        <div>
          <span className="section-kicker">PERSISTED CALCULATION OUTPUTS</span>
          <h3 id="scenario-chart-title">Scenario comparison</h3>
        </div>
        <label>
          Calculation metric
          <select
            value={selectedMetric.id}
            onChange={(event) => setSelectedMetricId(event.target.value)}
          >
            {metrics.map((metric) => (
              <option key={metric.id} value={metric.id}>
                {metric.calculationType.replace(/_/g, " ")} · {metric.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <EngineeringBarChart
        description={`${selectedMetric.calculationType.replace(/_/g, " ")} · ${selectedMetric.label}`}
        unit={selectedMetric.unit}
        data={selectedMetric.values.map((value) => ({
          id: value.scenarioId,
          label: `${value.scenarioName}${value.scenarioId === activeScenarioId ? " · active" : ""}`,
          value: value.value,
          highlighted: value.scenarioId === activeScenarioId,
        }))}
      />
      <p className="scenario-chart__note">
        Only same-path calculated metrics with explicit matching units are plotted. Missing,
        blocked, reference-only, unsupported-unit, and version-incompatible values are not
        normalized or estimated.
      </p>
    </section>
  );
}

export default function ScenarioComparison({
  projects,
  selectedProjectId,
  onSelectProject,
  activeScenarioId = null,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  activeScenarioId?: string | null;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ScenarioComparisonResult | null>(null);
  const [phase3Comparison, setPhase3Comparison] = useState<Record<string, unknown> | null>(null);
  const [independentComparison, setIndependentComparison] = useState<IndependentScenarioComparisonResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setSelectedIds([]);
      setComparison(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    listProcessScenarios(selectedProjectId)
      .then((rows) => {
        if (!active) return;
        setScenarios(rows);
        setSelectedIds((current) => defaultComparisonScenarioIds(rows, current));
        setComparison(null);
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

  async function compare(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || selectedIds.length < 1) return;
    setComparing(true);
    setError(null);
    try {
      const [engineering, phase3] = await Promise.all([
        compareProcessScenarios(selectedProjectId, selectedIds),
        comparePhase3Scenarios(selectedProjectId, selectedIds),
      ]);
      const independent = await compareIndependentEngineeringScenarios(
        selectedProjectId,
        selectedIds,
      );
      setComparison(engineering);
      setPhase3Comparison(phase3);
      setIndependentComparison(independent);
    } catch (compareError) {
      setError(getApiErrorMessage(compareError));
    } finally {
      setComparing(false);
    }
  }

  function toggle(id: string) {
    setSelectedIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : current.length < 3
          ? [...current, id]
          : current,
    );
  }

  return (
    <section className="master3-page">
      <div className="master3-toolbar">
        <label className="process-field">
          <span>Project</span>
          <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
            <option value="">Select project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>{project.name}</option>
            ))}
          </select>
        </label>
        <div>
          <strong>Scenario selection</strong>
          <p>{selectedIds.length}/3 selected</p>
        </div>
      </div>

      {!selectedProjectId ? (
        <div className="process-empty-inline">Select a project to compare scenarios.</div>
      ) : loading ? (
        <div className="process-empty-inline">Loading scenarios…</div>
      ) : scenarios.length === 0 ? (
        <div className="process-empty-inline">No scenarios are available. Create scenarios in Process Designer first.</div>
      ) : (
        <form className="master3-form" onSubmit={compare}>
          <div className="scenario-compare-picker">
            {scenarios.map((scenario) => (
              <label key={scenario.id}>
                <input
                  type="checkbox"
                  checked={selectedIds.includes(scenario.id)}
                  onChange={() => toggle(scenario.id)}
                  disabled={!selectedIds.includes(scenario.id) && selectedIds.length >= 3}
                />
                <span>{scenario.name}</span>
              </label>
            ))}
          </div>
          <button className="button button--primary" type="submit" disabled={selectedIds.length === 0 || comparing}>
          {comparing ? "Comparing…" : "Compare live engineering scenarios"}
          </button>
        </form>
      )}

      {error && <div className="process-error" role="alert">{error}</div>}

      {independentComparison && (
        <div className="master3-results">
          <h3>Independent engineering scenario comparison</h3>
          {!independentComparison.common_basis.valid ? (
            <div className="process-error" role="alert">
              Common basis invalid:
              <ul>
                {independentComparison.common_basis.invalid.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : (
            <div className="process-status-badge ready">Common basis valid</div>
          )}
          {independentComparison.persistence && (
            <p>
              Comparison runs persisted: {independentComparison.persistence.calculation_types.join(", ")}
            </p>
          )}
          <div className="scenario-comparison-table" role="table">
            {independentComparison.scenarios.map((scenario) => (
              <article className="scenario-comparison-row" key={scenario.scenario_id} role="row">
                <div role="rowheader">
                  <strong>{scenario.name}</strong>
                  <span>{scenario.status}</span>
                </div>
                {Object.entries(scenario.metrics).map(([key, metric]) => (
                  <div key={key} role="cell">
                    <strong>{metric.label}</strong>
                    <span>{metric.status}</span>
                    {metric.value !== null ? (
                      <small>{metric.value} {metric.unit}</small>
                    ) : (
                      <p>Missing: {(metric.missing_inputs ?? []).join(", ") || "No comparable valid result"}</p>
                    )}
                  </div>
                ))}
              </article>
            ))}
          </div>
          <section className="scenario-recommendation" aria-labelledby="independent-winners-title">
            <h4 id="independent-winners-title">Per-metric winners</h4>
            {Object.keys(independentComparison.best_by_metric).length === 0 ? (
              <p>No metric has valid comparable values across every scenario.</p>
            ) : (
              <ul>
                {Object.entries(independentComparison.best_by_metric).map(([key, winner]) => (
                  <li key={key}>
                    {key}: {winner.name} — {winner.value} {winner.unit}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {independentComparison.scenarios.map((scenario) => (
            <details className="module-visual-trace" key={`trace-${scenario.scenario_id}`}>
              <summary>{scenario.name} traceability</summary>
              <pre>{JSON.stringify({
                phase2: scenario.phase2,
                phase3: scenario.phase3,
                phase4: scenario.phase4,
                input_snapshot: scenario.input_snapshot,
              }, null, 2)}</pre>
            </details>
          ))}
        </div>
      )}

      {comparison && (
        <div className="master3-results">
          <h3>Scenario calculation comparison</h3>
          <section className="scenario-recommendation" aria-labelledby="scenario-recommendation-title">
            <div className="section-kicker">EVIDENCE-BASED DECISION SUPPORT</div>
            <h4 id="scenario-recommendation-title">Recommendation {comparison.recommendation.status}</h4>
            <p>{comparison.recommendation.summary}</p>
            <div className="scenario-recommendation__columns">
              <div>
                <strong>Ranking criteria</strong>
                <ul>{comparison.recommendation.criteria.map((criterion) => <li key={criterion}>{criterion}</li>)}</ul>
              </div>
              <div>
                <strong>Required to rank</strong>
                <ul>{comparison.recommendation.required_data.map((item) => <li key={item}>{item}</li>)}</ul>
              </div>
            </div>
          </section>
          <ScenarioComparisonChart comparison={comparison} activeScenarioId={activeScenarioId} />
          {comparison.incompatible.length > 0 && (
            <div className="process-error">
              Version incompatibilities: {comparison.incompatible.join("; ")}
            </div>
          )}
          {phase3Comparison && (
            <div className="master3-results">
              <h3>Phase 3 carbon, energy, and TEA comparison</h3>
              <Phase3ScenarioComparisonVisualizations comparison={phase3Comparison} />
              <details className="module-visual-trace">
                <summary>Raw Phase 3 comparison response</summary>
                <pre>{JSON.stringify(phase3Comparison, null, 2)}</pre>
              </details>
            </div>
          )}
          <div className="scenario-comparison-table" role="table">
            {comparison.comparison.map((row) => (
              <article className="scenario-comparison-row" key={row.calculation_type} role="row">
                <div role="rowheader">
                  <strong>{row.calculation_type.replace(/_/g, " ")}</strong>
                  <span>{row.compatibility.replace(/_/g, " ")}</span>
                </div>
                {comparison.scenarios.map((scenario) => {
                  const value = row.scenarios[scenario.id];
                  return (
                    <div key={scenario.id} role="cell">
                      <strong>{scenario.name}</strong>
                      <span>{value?.status ?? "not_run"}</span>
                      {value?.calculation_version && <small>Version {value.calculation_version}</small>}
                      {value?.run_id && <small>Run {value.run_id}</small>}
                      {value?.missing_inputs.length > 0 && (
                        <p>Missing: {value.missing_inputs.join(", ")}</p>
                      )}
                      {Object.keys(value?.results ?? {}).length > 0 && (
                        <details>
                          <summary>Calculation results</summary>
                          <pre>{JSON.stringify(value.results, null, 2)}</pre>
                        </details>
                      )}
                    </div>
                  );
                })}
              </article>
            ))}
          </div>
          {comparison.limitations.map((item) => <p className="engineering-run__trace" key={item}>{item}</p>)}
        </div>
      )}
    </section>
  );
}
