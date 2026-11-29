import { useEffect, useState, type FormEvent } from "react";
import {
  comparePhase3Scenarios,
  compareProcessScenarios,
  getApiErrorMessage,
  listProcessScenarios,
  type ProcessScenario,
  type Project,
  type ScenarioComparisonResult,
} from "./api";

export default function ScenarioComparison({
  projects,
  selectedProjectId,
  onSelectProject,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ScenarioComparisonResult | null>(null);
  const [phase3Comparison, setPhase3Comparison] = useState<Record<string, unknown> | null>(null);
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
        setSelectedIds((current) => current.filter((id) => rows.some((row) => row.id === id)));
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
      setComparison(engineering);
      setPhase3Comparison(phase3);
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
            {comparing ? "Comparing…" : "Compare persisted runs"}
          </button>
        </form>
      )}

      {error && <div className="process-error" role="alert">{error}</div>}

      {comparison && (
        <div className="master3-results">
          <h3>Scenario calculation comparison</h3>
          {comparison.incompatible.length > 0 && (
            <div className="process-error">
              Version incompatibilities: {comparison.incompatible.join("; ")}
            </div>
          )}
          {phase3Comparison && (
            <div className="master3-results">
              <h3>Phase 3 carbon, energy, and TEA comparison</h3>
              <pre>{JSON.stringify(phase3Comparison, null, 2)}</pre>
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
                        <pre>{JSON.stringify(value.results, null, 2)}</pre>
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
