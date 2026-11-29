import { useEffect, useState, type FormEvent } from "react";
import {
  getApiErrorMessage,
  listMP3Carbon,
  listMP3Energy,
  listMP3Sensitivity,
  listMP3TEA,
  listProcessScenarios,
  runMP3Carbon,
  runMP3Energy,
  runMP3Sensitivity,
  runMP3TEA,
  type MP3CarbonRun,
  type MP3EnergyRun,
  type MP3SensitivityRun,
  type MP3TEARun,
  type ProcessScenario,
  type Project,
} from "./api";

type Phase = "carbon" | "energy" | "tea" | "sensitivity";

export default function Phase3Workspace({
  projects,
  selectedProjectId,
  onSelectProject,
  initialPhase = "carbon",
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  initialPhase?: Phase;
}) {
  const [phase, setPhase] = useState<Phase>(initialPhase);
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [json, setJson] = useState("{}");
  const [carbonRuns, setCarbonRuns] = useState<MP3CarbonRun[]>([]);
  const [energyRuns, setEnergyRuns] = useState<MP3EnergyRun[]>([]);
  const [teaRuns, setTEARuns] = useState<MP3TEARun[]>([]);
  const [sensitivityRuns, setSensitivityRuns] = useState<MP3SensitivityRun[]>([]);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPhase(initialPhase);
  }, [initialPhase]);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setScenarioId("");
      return;
    }
    let active = true;
    setLoading(true);
    Promise.all([
      listProcessScenarios(selectedProjectId),
      listMP3Carbon(selectedProjectId),
      listMP3Energy(selectedProjectId),
      listMP3TEA(selectedProjectId),
      listMP3Sensitivity(selectedProjectId),
    ]).then(([scenarioRows, carbon, energy, tea, sensitivity]) => {
      if (!active) return;
      setScenarios(scenarioRows);
      setCarbonRuns(carbon);
      setEnergyRuns(energy);
      setTEARuns(tea);
      setSensitivityRuns(sensitivity);
      setScenarioId((current) =>
        scenarioRows.some((item) => item.id === current) ? current : scenarioRows[0]?.id ?? "",
      );
    }).catch((loadError) => {
      if (active) setError(getApiErrorMessage(loadError));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [selectedProjectId]);

  async function refresh() {
    if (!selectedProjectId) return;
    const [carbon, energy, tea, sensitivity] = await Promise.all([
      listMP3Carbon(selectedProjectId),
      listMP3Energy(selectedProjectId),
      listMP3TEA(selectedProjectId),
      listMP3Sensitivity(selectedProjectId),
    ]);
    setCarbonRuns(carbon);
    setEnergyRuns(energy);
    setTEARuns(tea);
    setSensitivityRuns(sensitivity);
  }

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId) return;
    let inputs: Record<string, unknown>;
    try {
      inputs = JSON.parse(json);
      if (!inputs || Array.isArray(inputs) || typeof inputs !== "object") throw new Error("Inputs must be a JSON object.");
    } catch (parseError) {
      setError(parseError instanceof Error ? parseError.message : "Invalid JSON.");
      return;
    }
    setRunning(true);
    setError(null);
    try {
      if (phase === "carbon") await runMP3Carbon(selectedProjectId, { scenario_id: scenarioId || null, carbon_accounting: inputs });
      if (phase === "energy") await runMP3Energy(selectedProjectId, { scenario_id: scenarioId || null, energy: inputs });
      if (phase === "tea") await runMP3TEA(selectedProjectId, { scenario_id: scenarioId || null, tea: inputs });
      if (phase === "sensitivity") {
        const sensitivityInputs = inputs as {
          tea?: Record<string, unknown>;
          carbon_accounting?: Record<string, unknown>;
          energy?: Record<string, unknown>;
          perturbations?: Record<string, unknown>;
        };
        await runMP3Sensitivity(selectedProjectId, {
          scenario_id: scenarioId || null,
          tea: sensitivityInputs.tea ?? {},
          carbon_accounting: sensitivityInputs.carbon_accounting ?? {},
          energy: sensitivityInputs.energy ?? {},
          perturbations: sensitivityInputs.perturbations ?? {},
        });
      }
      await refresh();
    } catch (runError) {
      setError(getApiErrorMessage(runError));
    } finally {
      setRunning(false);
    }
  }

  const activeRuns =
    phase === "carbon" ? carbonRuns :
    phase === "energy" ? energyRuns :
    phase === "tea" ? teaRuns : sensitivityRuns;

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
          <span>Process scenario</span>
          <select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}>
            <option value="">No scenario</option>
            {scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}
          </select>
        </label>
      </div>
      <div className="mp8-tabs" role="tablist">
        {([
          ["carbon", "Carbon accounting"],
          ["energy", "Energy & utilities"],
          ["tea", "Techno-economic analysis"],
          ["sensitivity", "Sensitivity"],
        ] as [Phase, string][]).map(([id, label]) => (
          <button type="button" role="tab" aria-selected={phase === id} className={phase === id ? "active" : ""} key={id} onClick={() => setPhase(id)}>
            {label}
          </button>
        ))}
      </div>
      {error && <div className="process-error" role="alert">{error}</div>}
      {!selectedProjectId ? (
        <div className="process-empty-inline">Select a project to begin.</div>
      ) : loading ? (
        <div className="process-empty-inline">Loading Phase 3 workspace…</div>
      ) : (
        <form className="master3-form" onSubmit={run}>
          <div>
            <h3>{phase === "carbon" ? "Carbon accounting inputs" : phase === "energy" ? "Energy and utility inputs" : phase === "tea" ? "TEA inputs" : "Sensitivity inputs"}</h3>
            <p>Supply traceable units and source metadata. Missing factors and prices block only dependent outputs.</p>
            <textarea aria-label={`${phase} analysis inputs`} value={json} onChange={(event) => setJson(event.target.value)} rows={14} />
          </div>
          <button className="button button--primary" type="submit" disabled={running}>
            {running ? "Calculating…" : "Run calculation"}
          </button>
        </form>
      )}
      {activeRuns.length > 0 && (
        <div className="master3-results">
          <h3>Saved {phase} runs</h3>
          {activeRuns.slice(0, 10).map((run) => (
            <article className="engineering-run" key={run.id}>
              <div className="engineering-run__heading">
                <strong>{new Date(run.created_at).toLocaleString()}</strong>
                <span className={`process-status ${run.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                  {run.status === "ready" ? "READY" : "BLOCKED"}
                </span>
              </div>
              {run.missing_inputs.length > 0 && <p><strong>Missing inputs:</strong> {run.missing_inputs.join(", ")}</p>}
              {run.warnings.map((warning) => <p key={warning}><strong>Warning:</strong> {warning}</p>)}
              {Object.keys(run.results).length > 0 && <pre>{JSON.stringify(run.results, null, 2)}</pre>}
              <p className="engineering-run__trace">Input SHA-256 {run.input_hash.slice(0, 16)}…</p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
