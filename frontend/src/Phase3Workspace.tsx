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
import { Phase3ModuleVisualizations } from "./ModuleEngineeringVisualizations";

type Phase = "carbon" | "energy" | "tea" | "sensitivity";

interface ImportedWorkbookField {
  label: string;
  value: unknown;
  unit: unknown;
  data_status: string | null;
  status: string;
  issue: string | null;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}

function importedFieldsForPhase(
  scenario: ProcessScenario | undefined,
  phase: Phase,
): ImportedWorkbookField[] {
  const imported = asRecord(scenario?.input_snapshot.imported_workbook_inputs);
  const worksheets = imported?.worksheet_values;
  if (!Array.isArray(worksheets)) return [];
  const modulesByPhase: Record<Phase, string[]> = {
    carbon: ["Plant & Flue Gas", "Scenario Comparison", "Environmental Analysis"],
    energy: ["Plant & Flue Gas", "Energy Analysis", "Equipment Design"],
    tea: ["Plant & Flue Gas", "Economic Analysis"],
    sensitivity: [
      "Plant & Flue Gas",
      "Technology & Adsorbent",
      "Energy Analysis",
      "Equipment Design",
      "Economic Analysis",
      "Environmental Analysis",
      "Scenario Comparison",
    ],
  };
  const fields: ImportedWorkbookField[] = [];
  for (const worksheetValue of worksheets) {
    const worksheet = asRecord(worksheetValue);
    if (!worksheet || typeof worksheet.module !== "string" || !modulesByPhase[phase].includes(worksheet.module)) continue;
    if (!Array.isArray(worksheet.fields)) continue;
    for (const fieldValue of worksheet.fields) {
      const field = asRecord(fieldValue);
      if (!field || typeof field.label !== "string") continue;
      fields.push({
        label: field.label,
        value: field.value,
        unit: field.unit,
        data_status: typeof field.data_status === "string" ? field.data_status : null,
        status: typeof field.status === "string" ? field.status : "unavailable",
        issue: typeof field.issue === "string" ? field.issue : null,
      });
    }
  }
  return fields;
}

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
      setCarbonRuns([]);
      setEnergyRuns([]);
      setTEARuns([]);
      setSensitivityRuns([]);
      return;
    }
    let active = true;
    setScenarios([]);
    setScenarioId("");
    setCarbonRuns([]);
    setEnergyRuns([]);
    setTEARuns([]);
    setSensitivityRuns([]);
    setError(null);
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
  const scenarioRuns = activeRuns.filter(
    (run) => run.scenario_id === (scenarioId || null),
  );
  const selectedScenario = scenarios.find((scenario) => scenario.id === scenarioId);
  const importedWorkbook = asRecord(selectedScenario?.input_snapshot.imported_workbook_inputs);
  const phaseDefaultsRoot = asRecord(importedWorkbook?.phase3_defaults);
  const phaseDefaults = asRecord(phaseDefaultsRoot?.[phase]) ?? {};
  const importedFields = importedFieldsForPhase(selectedScenario, phase);

  useEffect(() => {
    setJson(
      Object.keys(phaseDefaults).length > 0
        ? JSON.stringify(phaseDefaults, null, 2)
        : "{}",
    );
  }, [phase, phaseDefaults, scenarioId]);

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
            {Object.keys(phaseDefaults).length > 0 && (
              <button
                className="button button--quiet"
                type="button"
                onClick={() => setJson(JSON.stringify(phaseDefaults, null, 2))}
              >
                Reload compatible workbook values
              </button>
            )}
            <textarea aria-label={`${phase} analysis inputs`} value={json} onChange={(event) => setJson(event.target.value)} rows={14} />
          </div>
          <button className="button button--primary" type="submit" disabled={running}>
            {running ? "Calculating…" : "Run calculation"}
          </button>
        </form>
      )}
      {importedFields.length > 0 && (
        <details className="phase3-imported-values">
          <summary>
            Imported workbook values for this module ({importedFields.length})
          </summary>
          <div className="workbook-import-table-wrap">
            <table className="workbook-import-table">
              <thead>
                <tr><th>Field</th><th>Workbook value</th><th>Unit</th><th>Import status</th></tr>
              </thead>
              <tbody>
                {importedFields.map((field, index) => (
                  <tr key={`${field.label}-${index}`}>
                    <td>
                      <strong>{field.label}</strong>
                      {field.data_status && <small>{field.data_status}</small>}
                    </td>
                    <td>{field.value === null || field.value === undefined ? "Unavailable" : String(field.value)}</td>
                    <td>{field.unit === null || field.unit === undefined ? "Unavailable" : String(field.unit)}</td>
                    <td>
                      <span className={`workbook-import-status workbook-import-status--${field.status}`}>
                        {field.status}
                      </span>
                      {field.issue && <small>{field.issue}</small>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <small>
            Workbook values keep their original units and provenance. Compatible imported defaults
            are passed to calculations unless you override them; unsupported or incomplete inputs
            remain explicit blockers.
          </small>
        </details>
      )}
      {selectedProjectId && !loading && (
        <Phase3ModuleVisualizations phase={phase} runs={scenarioRuns} />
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
