import { useEffect, useState, type FormEvent } from "react";
import {
  getApiErrorMessage,
  getPilotAssessment,
  listProcessScenarios,
  runPilotAssessment,
  type CCUSPilotRun,
  type ProcessScenario,
  type Project,
} from "./api";

export default function PilotPlantWorkspace({
  projects,
  selectedProjectId,
  onSelectProject,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [pilotRun, setPilotRun] = useState<CCUSPilotRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setScenarioId("");
      setPilotRun(null);
      return;
    }
    let active = true;
    setLoading(true);
    listProcessScenarios(selectedProjectId)
      .then((rows) => {
        if (!active) return;
        setScenarios(rows);
        setScenarioId((current) => rows.some((row) => row.id === current) ? current : rows[0]?.id ?? "");
      })
      .catch((item) => active && setError(getApiErrorMessage(item)))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId || !scenarioId) {
      setPilotRun(null);
      return;
    }
    let active = true;
    getPilotAssessment(selectedProjectId, scenarioId)
      .then((run) => active && setPilotRun(run))
      .catch(() => active && setPilotRun(null));
    return () => { active = false; };
  }, [selectedProjectId, scenarioId]);

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !scenarioId) return;
    setRunning(true);
    setError(null);
    try {
      setPilotRun(await runPilotAssessment(selectedProjectId, scenarioId));
    } catch (item) {
      setError(getApiErrorMessage(item));
    } finally {
      setRunning(false);
    }
  }

  return (
    <section className="master3-page">
      <div className="master3-toolbar">
        <label className="process-field">
          <span>Project</span>
          <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
            <option value="">Select project</option>
            {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
        <label className="process-field">
          <span>Scenario</span>
          <select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}>
            <option value="">Select scenario</option>
            {scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}
          </select>
        </label>
      </div>
      {error && <div className="process-error" role="alert">{error}</div>}
      {loading ? <p role="status">Loading scenarios…</p> : (
        <form className="master3-form" onSubmit={run}>
          <div>
            <h3>Pilot scale-down basis</h3>
            <p>Preliminary 1:100 capacity scale-down with explicit uncertainty. This does not claim pilot performance or validated scale-up.</p>
          </div>
          <button className="button button--primary" type="submit" disabled={running || !scenarioId}>
            {running ? "Calculating…" : "Run pilot assessment"}
          </button>
        </form>
      )}
      {pilotRun && (
        <div className="master3-results">
          <div className="engineering-run__heading">
            <strong>Pilot / industrial comparison</strong>
            <span className={`process-status ${pilotRun.status === "completed_with_warnings" ? "process-status--ready" : "process-status--blocked"}`}>
              {pilotRun.status.toUpperCase()}
            </span>
          </div>
          {pilotRun.missing_inputs.length > 0 && <p><strong>Missing:</strong> {pilotRun.missing_inputs.join(", ")}</p>}
          {pilotRun.warnings.map((warning) => <p key={warning}><strong>Warning:</strong> {warning}</p>)}
          {Object.keys(pilotRun.results).length > 0 && <pre>{JSON.stringify(pilotRun.results, null, 2)}</pre>}
          <p className="engineering-run__trace">Input SHA-256 {pilotRun.input_hash.slice(0, 16)}…</p>
        </div>
      )}
    </section>
  );
}
