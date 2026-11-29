import { useEffect, useState, type FormEvent } from "react";
import {
  getApiErrorMessage,
  listEngineeringCalculations,
  listProcessScenarios,
  runEngineeringCalculation,
  type CalculationRun,
  type EngineeringCalculationType,
  type ProcessScenario,
  type Project,
} from "./api";

type Mode = "impact" | "optimizer" | "investment" | "scenarios";

const modeCalculation: Record<Exclude<Mode, "scenarios">, EngineeringCalculationType> = {
  impact: "carbon_accounting",
  optimizer: "capture_optimization",
  investment: "economics",
};

export default function MasterPrompt3Studio({
  projects,
  selectedProjectId,
  onSelectProject,
  mode,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  mode: Mode;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [analysisJson, setAnalysisJson] = useState("{}");
  const [runs, setRuns] = useState<CalculationRun[]>([]);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setScenarioId("");
      setRuns([]);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      listProcessScenarios(selectedProjectId),
      ...[],
    ])
      .then(([scenarioRows]) => {
        if (!active) return;
        setScenarios(scenarioRows);
        setScenarioId((current) =>
          scenarioRows.some((item) => item.id === current)
            ? current
            : scenarioRows[0]?.id ?? "",
        );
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
    if (!selectedProjectId || !scenarioId) {
      setRuns([]);
      return;
    }
    let active = true;
    listEngineeringCalculations(selectedProjectId, scenarioId)
      .then((rows) => {
        if (active) setRuns(rows);
      })
      .catch((loadError) => {
        if (active) setError(getApiErrorMessage(loadError));
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId, scenarioId]);

  async function runAnalysis(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !scenarioId) return;
    let analysisInputs: Record<string, unknown>;
    try {
      analysisInputs = JSON.parse(analysisJson);
      if (Array.isArray(analysisInputs) || analysisInputs === null || typeof analysisInputs !== "object") {
        throw new Error("Inputs must be a JSON object.");
      }
    } catch (parseError) {
      setError(parseError instanceof Error ? parseError.message : "Invalid JSON.");
      return;
    }
    setRunning(true);
    setError(null);
    try {
      await runEngineeringCalculation(
        selectedProjectId,
        scenarioId,
        mode === "scenarios" ? "capture_optimization" : modeCalculation[mode],
        analysisInputs,
      );
      setRuns(await listEngineeringCalculations(selectedProjectId, scenarioId));
    } catch (runError) {
      setError(getApiErrorMessage(runError));
    } finally {
      setRunning(false);
    }
  }

  const title =
    mode === "impact"
      ? "Carbon Impact"
      : mode === "optimizer"
        ? "Capture Optimizer"
        : mode === "investment"
          ? "Investment Center"
          : "Scenario Comparison";

  const relevantTypes: EngineeringCalculationType[] =
    mode === "impact"
      ? ["carbon_accounting", "emissions"]
      : mode === "optimizer"
        ? ["capture_optimization"]
        : mode === "investment"
          ? ["economics"]
          : ["process_basis", "mass_balance", "co2_capture", "carbon_accounting", "emissions", "economics"];

  const visibleRuns = runs.filter((run) => relevantTypes.includes(run.calculation_type));

  return (
    <section className="master3-page">
      <div className="master3-toolbar">
        <label className="process-field">
          <span>Project</span>
          <select
            value={selectedProjectId ?? ""}
            onChange={(event) => onSelectProject(event.target.value || null)}
          >
            <option value="">Select project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>{project.name}</option>
            ))}
          </select>
        </label>
        <label className="process-field">
          <span>Scenario</span>
          <select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}>
            <option value="">Select scenario</option>
            {scenarios.map((scenario) => (
              <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
            ))}
          </select>
        </label>
      </div>

      {!selectedProjectId ? (
        <div className="process-empty-inline">Select a project to begin.</div>
      ) : loading ? (
        <div className="process-empty-inline">Loading scenarios…</div>
      ) : scenarios.length === 0 ? (
        <div className="process-empty-inline">No scenarios are available. Create a Process Designer scenario first.</div>
      ) : (
        <form className="master3-form" onSubmit={runAnalysis}>
          <div>
            <h3>{title} inputs</h3>
            <p>
              Supply only traceable values. JSON objects must include units and source metadata where required.
              No values are inferred or filled.
            </p>
            <textarea
              aria-label={`${title} analysis inputs`}
              value={analysisJson}
              onChange={(event) => setAnalysisJson(event.target.value)}
              rows={12}
            />
          </div>
          <button className="button button--primary" type="submit" disabled={running || !scenarioId}>
            {running ? "Running…" : `Run ${title}`}
          </button>
        </form>
      )}

      {error && <div className="process-error">{error}</div>}

      {visibleRuns.length > 0 && (
        <div className="master3-results">
          <h3>Calculation history</h3>
          {visibleRuns.slice(0, 10).map((run) => (
            <article className="engineering-run" key={run.id}>
              <div className="engineering-run__heading">
                <strong>{run.calculation_type.replace(/_/g, " ")}</strong>
                <span className={`process-status ${run.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                  {run.status === "ready" ? "READY" : "BLOCKED"}
                </span>
              </div>
              {run.missing_inputs.length > 0 && (
                <p><strong>Missing inputs:</strong> {run.missing_inputs.join(", ")}</p>
              )}
              {run.warnings.map((warning) => <p key={warning}><strong>Warning:</strong> {warning}</p>)}
              {Object.keys(run.results).length > 0 && <pre>{JSON.stringify(run.results, null, 2)}</pre>}
              <p className="engineering-run__trace">
                Version {run.calculation_version} · SHA-256 {run.input_hash.slice(0, 16)}…
              </p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
