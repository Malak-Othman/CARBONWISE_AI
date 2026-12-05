import { useEffect, useMemo, useState } from "react";
import {
  getProcessSynthesis,
  getProjectTechnologyScreening,
  listEngineeringModelRuns,
  listEngineeringModels,
  listMaterials,
  listProcessScenarios,
  runEngineeringModel,
  runProjectTechnologyScreening,
  type EngineeringModelDescriptor,
  type EngineeringModelRun,
  type Project,
  type ProcessScenario,
  type ProcessSynthesisRun,
  type ProjectTechnologyScreening,
  type TechnologyScreeningCandidate,
  type Material,
} from "./api";

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function statusClass(status: unknown): string {
  const value = String(status ?? "").toLowerCase();
  return value.includes("ready") || value.includes("preliminary") || value.includes("completed")
    ? "engineering-status--ready"
    : value.includes("blocked") || value.includes("unsupported") || value.includes("failed")
      ? "engineering-status--blocked"
      : "engineering-status--partial";
}

export function TechnologyDiscoveryPage({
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
  const [screening, setScreening] = useState<ProjectTechnologyScreening | null>(null);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!selectedProjectId) return;
    setLoading(true);
    listProcessScenarios(selectedProjectId)
      .then((rows) => {
        setScenarios(rows);
        setScenarioId((current) => rows.some((row) => row.id === current) ? current : rows[0]?.id ?? "");
      })
      .finally(() => setLoading(false));
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId) return;
    getProjectTechnologyScreening(selectedProjectId, scenarioId || null)
      .then(setScreening)
      .catch(() => setScreening(null));
  }, [selectedProjectId, scenarioId]);

  async function executeScreening() {
    if (!selectedProjectId) return;
    setRunning(true);
    try {
      setScreening(await runProjectTechnologyScreening(selectedProjectId, scenarioId || null));
    } finally {
      setRunning(false);
    }
  }

  const candidates = screening?.candidates ?? [];

  return (
    <section className="engineering-workspace">
      <header className="engineering-workspace__header">
        <div>
          <span>TECHNOLOGY DISCOVERY</span>
          <h1>Capture technology comparison</h1>
          <p>Project conditions, evidence quality, and model readiness for post-combustion capture routes.</p>
        </div>
        <div className="engineering-workspace__selectors">
          <label><span>Project</span><select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
          <label><span>Scenario</span><select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}><option value="">Project basis</option>{scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}</select></label>
          <button className="engineering-primary-button" type="button" disabled={!selectedProjectId || running} onClick={() => void executeScreening()}>{running ? "Screening…" : "Run screening"}</button>
        </div>
      </header>
      {loading ? <div className="engineering-workspace__loading">Loading persisted technology evidence…</div> : (
        <>
          {screening?.missing_information && screening.missing_information.length > 0 && (
            <div className="engineering-workspace__notice">
              <strong>Evidence gaps</strong>
              <span>{screening.missing_information.slice(0, 5).join(" · ")}</span>
            </div>
          )}
          <div className="technology-comparison">
            {candidates.length === 0 ? (
              <div className="engineering-workspace__empty">
                <strong>No persisted technology comparison</strong>
                <p>Run technology screening to evaluate registered capture routes against the selected gas basis.</p>
              </div>
            ) : candidates.map((candidate) => (
              <article className="technology-row" key={candidate.reference_record_id}>
                <div className="technology-row__identity">
                  <span>{candidate.capture_type ?? "Capture technology"}</span>
                  <h2>{candidate.name}</h2>
                  <p>{candidate.feed_scope ?? "Feed scope not stated"}</p>
                </div>
                <dl>
                  <div><dt>Eligibility</dt><dd>{candidate.eligibility.replace(/_/g, " ")}</dd></div>
                  <div><dt>Feasibility</dt><dd>{candidate.feasibility_status.replace(/_/g, " ")}</dd></div>
                  <div><dt>Evidence</dt><dd>{candidate.review_status.replace(/_/g, " ")}</dd></div>
                  <div><dt>Process model</dt><dd>{candidate.technology_process_model.status.replace(/_/g, " ")}</dd></div>
                </dl>
                <div className="technology-row__gates">
                  {candidate.constraints.slice(0, 5).map((constraint) => (
                    <span key={`${candidate.reference_record_id}-${constraint.criterion}`} className={statusClass(constraint.status)}>
                      {constraint.criterion.replace(/_/g, " ")} · {constraint.status.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

export function EngineeringModelsPage({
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
  const [registry, setRegistry] = useState<EngineeringModelDescriptor[]>([]);
  const [runs, setRuns] = useState<EngineeringModelRun[]>([]);
  const [running, setRunning] = useState("");

  useEffect(() => {
    if (!selectedProjectId) return;
    listProcessScenarios(selectedProjectId).then((rows) => {
      setScenarios(rows);
      setScenarioId((current) => rows.some((row) => row.id === current) ? current : rows[0]?.id ?? "");
    });
    listEngineeringModels().then((value) => setRegistry(value.models));
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId) return;
    listEngineeringModelRuns(selectedProjectId, scenarioId || null).then(setRuns);
  }, [selectedProjectId, scenarioId, running]);

  async function executeModel(modelId: string) {
    if (!selectedProjectId || !scenarioId) return;
    setRunning(modelId);
    try {
      await runEngineeringModel(selectedProjectId, scenarioId, modelId, {});
    } finally {
      setRunning("");
    }
  }

  return (
    <section className="engineering-workspace">
      <header className="engineering-workspace__header">
        <div><span>ENGINEERING MODELS</span><h1>Model execution workspace</h1><p>Registry-backed calculations with persisted inputs, outputs, assumptions, and limitations.</p></div>
        <div className="engineering-workspace__selectors">
          <label><span>Project</span><select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
          <label><span>Scenario</span><select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}><option value="">Select scenario</option>{scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}</select></label>
        </div>
      </header>
      <div className="model-workspace">
        <div className="model-registry">
          {registry.map((model) => (
            <article key={model.model_id}>
              <div>
                <span>{model.technology.replace(/_/g, " ")}</span>
                <h2>{model.name}</h2>
                <p>{model.model_type.replace(/_/g, " ")}</p>
              </div>
              <dl>
                <div><dt>Status</dt><dd className={statusClass(model.validation_status)}>{model.validation_status}</dd></div>
                <div><dt>Required inputs</dt><dd>{model.required_inputs.length}</dd></div>
              </dl>
              <button className="engineering-primary-button" type="button" disabled={!scenarioId || running === model.model_id} onClick={() => void executeModel(model.model_id)}>{running === model.model_id ? "Running…" : "Execute model"}</button>
            </article>
          ))}
        </div>
        <aside className="model-run-history">
          <header><span>PERSISTED HISTORY</span><h2>Engineering model runs</h2></header>
          {runs.length === 0 ? <p>No model runs exist for this scenario.</p> : runs.map((run) => (
            <article key={run.run_id}>
              <div><strong>{run.model_id}</strong><span className={statusClass(run.status)}>{run.status}</span></div>
              <small>{new Date(run.created_at).toLocaleString()}</small>
              {run.missing_inputs.length > 0 && <p>{run.missing_inputs.join(" · ")}</p>}
            </article>
          ))}
        </aside>
      </div>
    </section>
  );
}

export function EquipmentExplorerPage({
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
  const [synthesis, setSynthesis] = useState<ProcessSynthesisRun | null>(null);
  const [filter, setFilter] = useState("all");
  const [selectedTag, setSelectedTag] = useState("");

  useEffect(() => {
    if (!selectedProjectId) return;
    listProcessScenarios(selectedProjectId).then((rows) => {
      setScenarios(rows);
      setScenarioId((current) => rows.some((row) => row.id === current) ? current : rows[0]?.id ?? "");
    });
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId || !scenarioId) {
      setSynthesis(null);
      return;
    }
    getProcessSynthesis(selectedProjectId, scenarioId).then(setSynthesis).catch(() => setSynthesis(null));
  }, [selectedProjectId, scenarioId]);

  const equipment = useMemo(() => {
    const rows = synthesis?.equipment ?? [];
    return filter === "all" ? rows : rows.filter((row) => String(row.equipment_type).includes(filter));
  }, [synthesis, filter]);
  const selected = equipment.find((row) => String(row.tag) === selectedTag) ?? equipment[0] ?? null;

  return (
    <section className="engineering-workspace">
      <header className="engineering-workspace__header">
        <div><span>EQUIPMENT EXPLORER</span><h1>Plant equipment records</h1><p>Sizing status, duty, power, dimensions, and sources from the active process synthesis.</p></div>
        <div className="engineering-workspace__selectors">
          <label><span>Project</span><select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
          <label><span>Scenario</span><select value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}><option value="">Select scenario</option>{scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}</select></label>
        </div>
      </header>
      <div className="equipment-workspace">
        <aside>
          <label><span>Equipment type</span><select value={filter} onChange={(event) => setFilter(event.target.value)}><option value="all">All equipment</option><option value="blower">Blowers</option><option value="bed">Adsorption beds</option><option value="heater">Heaters</option><option value="cooler">Coolers</option><option value="compress">Compressors</option><option value="separator">Separators</option></select></label>
          <div className="equipment-list">
            {equipment.map((row) => (
              <button type="button" key={String(row.equipment_id)} className={selectedTag === String(row.tag) || (!selectedTag && selected === row) ? "active" : ""} onClick={() => setSelectedTag(String(row.tag))}>
                <span>{String(row.tag)}</span>
                <strong>{String(row.service ?? row.equipment_type)}</strong>
                <small>{String(row.sizing_status).replace(/_/g, " ")}</small>
              </button>
            ))}
          </div>
        </aside>
        <div className="equipment-detail">
          {!selected ? <div className="engineering-workspace__empty"><strong>No synthesis equipment records</strong><p>Generate process synthesis for the active scenario.</p></div> : (
            <>
              <header><span>EQUIPMENT RECORD</span><h2>{String(selected.tag)}</h2><p>{String(selected.service ?? selected.equipment_type)}</p></header>
              <dl>
                {Object.entries(selected).map(([key, value]) => (
                  <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{typeof value === "object" ? JSON.stringify(value) : String(value)}</dd></div>
                ))}
              </dl>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
