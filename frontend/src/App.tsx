import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  ApiError,
  createProcessScenario,
  createProject,
  deleteProject,
  deleteProcessScenario,
  getApiErrorMessage,
  getCurrentUser,
  getCsrfToken,
  listCaptureTechnologies,
  listEngineeringCalculations,
  listIndustries,
  listProcessScenarios,
  listProjects,
  loginAccount,
  logoutAccount,
  renameProcessScenario,
  registerAccount,
  subscribeToSessionExpired,
  updateProject,
  getPilotAssessment,
  runPilotAssessment,
  type CaptureTechnology,
  type Industry,
  type IndustryCode,
  type ProcessScenario,
  type Project,
  type User,
  type CCUSPilotRun,
} from "./api";
import DatasetExplorer from "./DatasetExplorer";
import MaterialLab from "./MaterialLab";
import ProcessDesigner from "./ProcessDesigner";
import MasterPrompt3Studio from "./MasterPrompt3Studio";
import ReportsCenter from "./ReportsCenter";
import ScenarioComparison from "./ScenarioComparison";
import ScientificFoundation from "./ScientificFoundation";
import Phase3Workspace from "./Phase3Workspace";
import PilotPlantWorkspace from "./PilotPlantWorkspace";
import EngineeringCommandCenter from "./EngineeringCommandCenter";
import PresentationDemo from "./PresentationDemo";
import type { PresentationPage } from "./presentationDemoData";
import {
  TechnologyDiscoveryPage,
  EquipmentExplorerPage,
} from "./EngineeringWorkspacePages";

const MofPlant3DWorkspace = lazy(() => import("./mofPlant3d/MofPlant3DWorkspace"));

type PageId =
  | "overview"
  | "projects"
  | "dataset"
  | "materials"
  | "process"
  | "pilot"
  | "technology"
  | "equipment"
  | "foundation"
  | "optimizer"
  | "impact"
  | "investment"
  | "scenarios"
  | "reports"
  | "visualization";

type IconName =
  | "overview"
  | "projects"
  | "dataset"
  | "materials"
  | "process"
  | "technology"
  | "equipment"
  | "optimizer"
  | "impact"
  | "investment"
  | "scenarios"
  | "reports"
  | "visualization"
  | "chevron"
  | "menu"
  | "close"
  | "spark"
  | "arrow"
  | "beaker"
  | "layers"
  | "clock"
  | "external";

type NavItem = {
  id: PageId;
  label: string;
  icon: IconName;
};

const navigation: NavItem[] = [
  { id: "overview", label: "Overview", icon: "overview" },
  { id: "projects", label: "My Projects", icon: "projects" },
  { id: "dataset", label: "Dataset Explorer", icon: "dataset" },
  { id: "technology", label: "Technology Discovery", icon: "layers" },
  { id: "materials", label: "Material Selection", icon: "materials" },
  { id: "foundation", label: "Engineering Basis", icon: "beaker" },
  { id: "process", label: "Process Designer", icon: "process" },
  { id: "equipment", label: "Equipment Explorer", icon: "layers" },
  { id: "pilot", label: "Pilot Plant", icon: "beaker" },
  { id: "optimizer", label: "Capture Optimizer", icon: "optimizer" },
  { id: "impact", label: "Carbon Impact", icon: "impact" },
  { id: "investment", label: "Investment Center", icon: "investment" },
  { id: "scenarios", label: "Scenario Comparison", icon: "scenarios" },
  { id: "reports", label: "Reports Center", icon: "reports" },
  { id: "visualization", label: "Plant 3D", icon: "visualization" },
];

const descriptions: Record<PageId, string> = {
  overview: "Live carbon capture performance, scenario readiness, economics, and process topology.",
  projects: "Create and organize account-owned project workspaces.",
  dataset: "Upload and inspect CSV, Excel, and JSON datasets with traceable engineering provenance.",
  technology: "Compare capture technologies against project conditions and evidence.",
  materials: "Compare qualified and candidate capture materials.",
  process: "Configure process inputs, inspect interactive PFDs, and review persisted equipment sizing.",
  equipment: "Inspect persisted equipment tags, duties, dimensions, and sizing status.",
  pilot: "Scale the selected industrial scenario to a preliminary pilot basis.",
  foundation: "Versioned engineering basis, provenance, assumptions, and data gaps.",
  optimizer: "Compare operating choices when calculation services are connected.",
  impact: "Assess environmental boundaries and impact assumptions.",
  investment: "Structure economic inputs and investment scenarios.",
  scenarios: "Compare reviewed scenarios side by side.",
  reports: "Review persisted calculation runs, preview executive summaries, and export engineering deliverables.",
  visualization: "Explore the interactive 3D industrial carbon capture plant and dynamic dual-column digital twin.",
};

const placeholderDetails: Record<PageId, { title: string; detail: string }> = {
  overview: { title: "", detail: "" },
  projects: { title: "", detail: "" },
  dataset: {
    title: "Dataset Explorer",
    detail:
      "Upload CSV, Excel, or JSON datasets, inspect column structure, and import recognized engineering fields.",
  },
  technology: {
    title: "Technology Discovery",
    detail: "Project-specific technology comparison and evidence status.",
  },
  equipment: {
    title: "Equipment Explorer",
    detail: "Persisted process equipment records, sizing status, duty, power, and dimensions.",
  },
  materials: {
    title: "Material Lab",
    detail:
      "Material properties are entered as explicit source-labelled inputs; no prediction service is used.",
  },
  process: {
    title: "Process Designer",
    detail:
      "Inspect persisted PFD topology, unit operations, stream connections, and scenario configurations.",
  },
  pilot: {
    title: "Pilot Plant",
    detail:
      "Project-specific preliminary scale-down and scale-up comparison.",
  },
  foundation: {
    title: "Scientific Foundation",
    detail:
      "Traceable registry, evidence review, versioned design basis, and explicit data gaps.",
  },
  optimizer: {
    title: "Capture Optimizer",
    detail:
      "Optimization remains BLOCKED unless a validated process model, objective, bounds, constraints, and validation domain are supplied.",
  },
  impact: {
    title: "Carbon Impact",
    detail:
      "Carbon accounting requires explicit capture, baseline, storage/recovery allocations, and indirect-emissions inputs.",
  },
  investment: {
    title: "Investment Center",
    detail:
      "NPV/payback results require traceable CAPEX, OPEX, lifetime, discount-rate, and cash-flow inputs.",
  },
  scenarios: {
    title: "Scenario Comparison",
    detail:
      "Compare traceable scenario calculations side by side.",
  },
  reports: {
    title: "Reports Center",
    detail:
      "Export traceable PDF, Excel, and CSV deliverables or present persisted scenario calculations.",
  },
  visualization: {
    title: "",
    detail: "",
  },
};

function Icon({
  name,
  size = 20,
}: {
  name: IconName;
  size?: number;
}) {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.7,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true as const,
  };

  const paths: Record<IconName, ReactNode> = {
    overview: (
      <>
        <rect x="3.5" y="3.5" width="7" height="7" rx="1.5" />
        <rect x="13.5" y="3.5" width="7" height="5" rx="1.5" />
        <rect x="13.5" y="11.5" width="7" height="9" rx="1.5" />
        <rect x="3.5" y="13.5" width="7" height="7" rx="1.5" />
      </>
    ),
    projects: (
      <>
        <path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z" />
        <path d="M3 10h18" />
      </>
    ),
    dataset: (
      <>
        <ellipse cx="12" cy="5" rx="8" ry="3" />
        <path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5" />
        <path d="M4 12v7c0 1.7 3.6 3 8 3 2 0 3.8-.3 5.2-.9" />
        <path d="M20 12v3" />
      </>
    ),
    materials: (
      <>
        <path d="M9 3h6M10 3v6.2l-5.3 8.6A2.1 2.1 0 0 0 6.5 21h11a2.1 2.1 0 0 0 1.8-3.2L14 9.2V3" />
        <path d="M7.4 15h9.2M9.3 12h5.4" />
      </>
    ),
    process: (
      <>
        <rect x="3" y="4" width="7" height="6" rx="1.5" />
        <rect x="14" y="14" width="7" height="6" rx="1.5" />
        <path d="M10 7h3a2 2 0 0 1 2 2v3a2 2 0 0 0 2 2h1" />
        <path d="m16 11 2 2 2-2" />
      </>
    ),
    technology: (
      <>
        <circle cx="12" cy="12" r="8" />
        <path d="m8 12 3 3 5-6" />
      </>
    ),
    equipment: (
      <>
        <rect x="4" y="5" width="16" height="14" rx="2" />
        <path d="M8 5V3h8v2M8 19v2h8v-2M9 9h6M9 13h6" />
      </>
    ),
    optimizer: (
      <>
        <path d="M4 19V5M4 19h16" />
        <path d="m7 15 4-4 3 2 5-6" />
        <path d="M16 7h3v3" />
      </>
    ),
    impact: (
      <>
        <circle cx="12" cy="12" r="8.5" />
        <path d="M7.5 14.5c2.4-4.9 6.3-6.1 10-5.2-1.1 4.4-4.1 7.3-8.6 7.2" />
        <path d="M9 16c.9-2 2.1-3.5 4-5" />
      </>
    ),
    investment: (
      <>
        <path d="M4 20V8M10 20V4M16 20v-9M22 20H2" />
        <path d="m3 6 6-3 6 4 6-3" />
      </>
    ),
    scenarios: (
      <>
        <rect x="3" y="4" width="8" height="16" rx="1.5" />
        <rect x="13" y="4" width="8" height="16" rx="1.5" />
        <path d="M6 8h2M6 12h2M16 8h2M16 12h2" />
      </>
    ),
    reports: (
      <>
        <path d="M6 3.5h8l4 4V20a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5 20V5a1.5 1.5 0 0 1 1-1.5Z" />
        <path d="M14 3.5V8h4M8 12h8M8 16h8" />
      </>
    ),
    visualization: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M12 3v6M12 15v6M3 12h6M15 12h6" />
        <circle cx="12" cy="12" r="8" strokeDasharray="3 3" />
      </>
    ),
    chevron: <path d="m9 18 6-6-6-6" />,
    menu: (
      <>
        <path d="M4 7h16M4 12h16M4 17h16" />
      </>
    ),
    close: <path d="m6 6 12 12M18 6 6 18" />,
    spark: (
      <>
        <path d="m12 3 1.6 6.4L20 11l-6.4 1.6L12 19l-1.6-6.4L4 11l6.4-1.6L12 3Z" />
        <path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z" />
      </>
    ),
    arrow: (
      <>
        <path d="M5 12h14M13 6l6 6-6 6" />
      </>
    ),
    beaker: (
      <>
        <path d="M9 3h6M10 3v6.2l-5.3 8.6A2.1 2.1 0 0 0 6.5 21h11a2.1 2.1 0 0 0 1.8-3.2L14 9.2V3" />
        <path d="M8 15h8" />
      </>
    ),
    layers: (
      <>
        <path d="m12 3 9 5-9 5-9-5 9-5Z" />
        <path d="m3 12 9 5 9-5M3 16l9 5 9-5" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    external: (
      <>
        <path d="M14 4h6v6M20 4l-9 9" />
        <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
      </>
    ),
  };

  return <svg {...common}>{paths[name]}</svg>;
}

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`brand${compact ? " brand--compact" : ""}`}>
      <div className="brand__mark" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <div className="brand__wordmark">
        <span className="brand__name">CARBONWISE</span>
        {!compact && <span className="brand__descriptor">RESEARCH WORKSPACE</span>}
      </div>
    </div>
  );
}

function ProjectScenarioManager({
  projectId,
  activeScenarioId,
  onSelectActiveScenario,
  startWithCreateForm,
  onCreateFormVisibilityChange,
  onOpenProcessDesigner,
  onUnsavedChangesChange,
}: {
  projectId: string;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
  startWithCreateForm: boolean;
  onCreateFormVisibilityChange: (open: boolean) => void;
  onOpenProcessDesigner: () => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [industries, setIndustries] = useState<Industry[]>([]);
  const [technologies, setTechnologies] = useState<CaptureTechnology[]>([]);
  const [loadedProjectId, setLoadedProjectId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingAction, setSavingAction] = useState<string | null>(null);
  const [showCreateForm, setShowCreateForm] = useState(startWithCreateForm);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [industryCode, setIndustryCode] = useState<IndustryCode | "">("");
  const [technologyCode, setTechnologyCode] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const editingScenario = scenarios.find((scenario) => scenario.id === editingId);
  const editingDescription =
    typeof editingScenario?.input_snapshot.notes === "string"
      ? editingScenario.input_snapshot.notes
      : "";
  const hasUnsavedScenarioInputs =
    (showCreateForm &&
      [name, description, industryCode, technologyCode].some((value) =>
        Boolean(value.trim()),
      )) ||
    Boolean(
      editingScenario &&
        (editName !== editingScenario.name || editDescription !== editingDescription),
    );

  useEffect(() => {
    const source = `scenario-manager:${projectId}`;
    onUnsavedChangesChange(source, hasUnsavedScenarioInputs);
    return () => onUnsavedChangesChange(source, false);
  }, [hasUnsavedScenarioInputs, onUnsavedChangesChange, projectId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadedProjectId(null);
    setError(null);
    Promise.all([
      listIndustries(),
      listCaptureTechnologies(projectId),
      listProcessScenarios(projectId),
    ])
      .then(([industryRows, technologyRows, scenarioRows]) => {
        if (!active) return;
        setIndustries(industryRows);
        setTechnologies(technologyRows);
        setScenarios(scenarioRows);
        setLoadedProjectId(projectId);
      })
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  useEffect(() => {
    if (loadedProjectId !== projectId) return;
    const nextActiveScenarioId = scenarios.some(
      (scenario) => scenario.id === activeScenarioId,
    )
      ? activeScenarioId
      : scenarios[0]?.id ?? null;
    if (nextActiveScenarioId !== activeScenarioId) {
      onSelectActiveScenario(projectId, nextActiveScenarioId);
    }
  }, [
    activeScenarioId,
    loadedProjectId,
    onSelectActiveScenario,
    projectId,
    scenarios,
  ]);

  async function submitCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!industryCode || !technologyCode) return;
    setSavingAction("create");
    setError(null);
    setNotice(null);
    try {
      const created = await createProcessScenario(projectId, {
        name: name.trim(),
        industry_code: industryCode,
        source_id: null,
        gas_stream_id: null,
        literature_case_id: null,
        technology_code: technologyCode,
        configuration_id: null,
        material_id: null,
        operating_overrides: {},
        notes: description.trim() || null,
      });
      const refreshed = await listProcessScenarios(projectId);
      setScenarios(refreshed);
      onSelectActiveScenario(projectId, created.id);
      setName("");
      setDescription("");
      setIndustryCode("");
      setTechnologyCode("");
      setShowCreateForm(false);
      onCreateFormVisibilityChange(false);
      setNotice(
        "Scenario created as an incomplete draft. No engineering conditions or performance results were populated.",
      );
    } catch (createError: unknown) {
      setError(getApiErrorMessage(createError));
    } finally {
      setSavingAction(null);
    }
  }

  async function saveScenarioEdit(scenario: ProcessScenario) {
    if (!editName.trim()) {
      setError("Enter a scenario name.");
      return;
    }
    setSavingAction(`edit-${scenario.id}`);
    setError(null);
    setNotice(null);
    try {
      const updated = await renameProcessScenario(
        projectId,
        scenario.id,
        editName.trim(),
        editDescription.trim() || null,
      );
      setScenarios((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setEditingId(null);
      setNotice("Scenario name and description updated.");
    } catch (editError: unknown) {
      setError(getApiErrorMessage(editError));
    } finally {
      setSavingAction(null);
    }
  }

  async function removeScenario(scenario: ProcessScenario) {
    if (
      !window.confirm(
        `Delete "${scenario.name}"? Scenarios with saved calculation runs cannot be deleted.`,
      )
    ) {
      return;
    }
    setSavingAction(`delete-${scenario.id}`);
    setError(null);
    setNotice(null);
    try {
      const runs = await listEngineeringCalculations(projectId, scenario.id);
      if (runs.length > 0) {
        throw new Error(
          "This scenario has saved calculation runs and cannot be deleted.",
        );
      }
      await deleteProcessScenario(projectId, scenario.id);
      const refreshed = await listProcessScenarios(projectId);
      setScenarios(refreshed);
      if (editingId === scenario.id) setEditingId(null);
      setNotice("Scenario deleted.");
    } catch (deleteError: unknown) {
      setError(getApiErrorMessage(deleteError));
    } finally {
      setSavingAction(null);
    }
  }

  return (
    <section className="project-scenario-manager" aria-labelledby="project-scenarios-heading">
      <div className="project-scenario-manager__heading">
        <div>
          <div className="section-kicker">PROJECT CONFIGURATIONS</div>
          <h3 id="project-scenarios-heading">Scenarios</h3>
          <p>
            Each scenario is a project-owned draft. Creating one does not validate
            a design or add engineering inputs.
          </p>
        </div>
        <div className="project-scenario-manager__actions">
          <button
            className="button button--secondary"
            type="button"
            onClick={onOpenProcessDesigner}
          >
            Open Process Designer
          </button>
          <button
            className="button button--primary"
            type="button"
            onClick={() => {
              const next = !showCreateForm;
              setShowCreateForm(next);
              onCreateFormVisibilityChange(next);
            }}
          >
            {showCreateForm ? "Cancel" : "Create Scenario"}
          </button>
        </div>
      </div>

      {error && <p className="project-scenario-manager__message project-scenario-manager__message--error" role="alert">{error}</p>}
      {notice && <p className="project-scenario-manager__message" role="status">{notice}</p>}

      {showCreateForm && (
        <form className="project-scenario-form surface-card" onSubmit={submitCreate}>
          <div>
            <h4>Create a scenario draft</h4>
            <p>
              Industry and capture technology are required by the existing
              scenario model. No stream, operating conditions, material
              properties, or calculated results are supplied here.
            </p>
          </div>
          <label className="field-label" htmlFor="project-scenario-name">Scenario name</label>
          <input
            id="project-scenario-name"
            required
            maxLength={160}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <label className="field-label" htmlFor="project-scenario-description">
            Description <span>Optional</span>
          </label>
          <textarea
            id="project-scenario-description"
            rows={3}
            maxLength={4000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
          <label className="field-label" htmlFor="project-scenario-industry">Industry</label>
          <select
            id="project-scenario-industry"
            required
            value={industryCode}
            onChange={(event) => {
              const selected = industries.find((industry) => industry.code === event.target.value);
              setIndustryCode(selected?.code ?? "");
            }}
          >
            <option value="">Select an industry</option>
            {industries.map((industry) => (
              <option key={industry.code} value={industry.code}>{industry.name}</option>
            ))}
          </select>
          <label className="field-label" htmlFor="project-scenario-technology">Capture technology</label>
          <select
            id="project-scenario-technology"
            required
            value={technologyCode}
            onChange={(event) => setTechnologyCode(event.target.value)}
          >
            <option value="">Select a capture technology</option>
            {technologies.map((technology) => (
              <option key={technology.code} value={technology.code}>{technology.name}</option>
            ))}
          </select>
          {technologies.length === 0 && !loading && (
            <p className="project-scenario-manager__message">
              No capture technology is available for this project. Add or review
              one in Process Designer before creating a scenario.
            </p>
          )}
          <div className="project-scenario-form__footer">
            <span>Drafts may be incomplete; missing inputs remain explicit.</span>
            <button
              className="button button--primary"
              type="submit"
              disabled={loading || savingAction === "create" || technologies.length === 0}
            >
              {savingAction === "create" ? "Creating…" : "Create Scenario"}
            </button>
          </div>
        </form>
      )}

      <label className="field-label project-scenario-manager__active-label" htmlFor="active-project-scenario">
        Active scenario
      </label>
      <select
        id="active-project-scenario"
        value={activeScenarioId ?? ""}
        disabled={loading || scenarios.length === 0}
        onChange={(event) =>
          onSelectActiveScenario(projectId, event.target.value || null)
        }
      >
        <option value="">Select a scenario</option>
        {scenarios.map((scenario) => (
          <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
        ))}
      </select>

      {loading ? (
        <div className="project-section-empty surface-card" role="status">
          Loading project scenarios…
        </div>
      ) : scenarios.length === 0 ? (
        <div className="project-section-empty surface-card">
          <div className="empty-state__symbol"><Icon name="scenarios" size={21} /></div>
          <span className="preview-badge">NO SCENARIOS</span>
          <h3>No scenarios yet</h3>
          <p>Create your first scenario to begin exploring process configurations.</p>
        </div>
      ) : (
        <div className="project-scenario-list">
          {scenarios.map((scenario) => {
            const scenarioDescription =
              typeof scenario.input_snapshot.notes === "string"
                ? scenario.input_snapshot.notes
                : "";
            const isEditing = editingId === scenario.id;
            return (
              <article className="project-scenario-card surface-card" key={scenario.id}>
                {isEditing ? (
                  <div className="project-scenario-card__edit">
                    <label className="field-label" htmlFor={`scenario-name-${scenario.id}`}>Scenario name</label>
                    <input
                      id={`scenario-name-${scenario.id}`}
                      required
                      maxLength={160}
                      value={editName}
                      onChange={(event) => setEditName(event.target.value)}
                    />
                    <label className="field-label" htmlFor={`scenario-description-${scenario.id}`}>Description</label>
                    <textarea
                      id={`scenario-description-${scenario.id}`}
                      rows={2}
                      maxLength={4000}
                      value={editDescription}
                      onChange={(event) => setEditDescription(event.target.value)}
                    />
                    <div className="project-scenario-card__actions">
                      <button
                        className="button button--quiet"
                        type="button"
                        disabled={savingAction === `edit-${scenario.id}`}
                        onClick={() => setEditingId(null)}
                      >
                        Cancel
                      </button>
                      <button
                        className="button button--primary"
                        type="button"
                        disabled={savingAction === `edit-${scenario.id}`}
                        onClick={() => void saveScenarioEdit(scenario)}
                      >
                        {savingAction === `edit-${scenario.id}` ? "Saving…" : "Save"}
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="project-scenario-card__content">
                      <div className="project-scenario-card__title">
                        <h4>{scenario.name}</h4>
                        <span className="preview-badge">DRAFT</span>
                        {activeScenarioId === scenario.id && (
                          <span className="preview-badge">ACTIVE</span>
                        )}
                      </div>
                      <p>{scenarioDescription || "No description provided."}</p>
                      <span>
                        {scenario.industry_code.replace(/_/g, " ")} ·{" "}
                        {scenario.input_snapshot.capture_technology &&
                        typeof scenario.input_snapshot.capture_technology === "object" &&
                        "name" in scenario.input_snapshot.capture_technology
                          ? String(scenario.input_snapshot.capture_technology.name)
                          : scenario.technology_code}
                      </span>
                      <span>
                        {scenario.validation_report.missing_inputs.length} missing
                        input{scenario.validation_report.missing_inputs.length === 1 ? "" : "s"};
                        validation not assessed
                      </span>
                    </div>
                    <div className="project-scenario-card__actions">
                      <button
                        className="button button--secondary"
                        type="button"
                        disabled={activeScenarioId === scenario.id}
                        aria-pressed={activeScenarioId === scenario.id}
                        onClick={() => onSelectActiveScenario(projectId, scenario.id)}
                      >
                        {activeScenarioId === scenario.id ? "Active" : "Set active"}
                      </button>
                      <button
                        className="button button--quiet"
                        type="button"
                        onClick={() => {
                          setEditName(scenario.name);
                          setEditDescription(scenarioDescription);
                          setEditingId(scenario.id);
                        }}
                      >
                        Edit
                      </button>
                      <button
                        className="button button--quiet project-delete"
                        type="button"
                        disabled={savingAction === `delete-${scenario.id}`}
                        onClick={() => void removeScenario(scenario)}
                      >
                        {savingAction === `delete-${scenario.id}` ? "Checking…" : "Delete"}
                      </button>
                    </div>
                  </>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

function App() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [demoMode, setDemoMode] = useState(true);
  const [demoSession, setDemoSession] = useState(true);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [datasetProjectId, setDatasetProjectId] = useState<string | null>(null);
  const [materialProjectId, setMaterialProjectId] = useState<string | null>(null);
  const [processProjectId, setProcessProjectId] = useState<string | null>(null);
  const [scientificProjectId, setScientificProjectId] = useState<string | null>(null);
  const [master3ProjectId, setMaster3ProjectId] = useState<string | null>(null);
  const [pilotProjectId, setPilotProjectId] = useState<string | null>(null);
  const [reportsProjectId, setReportsProjectId] = useState<string | null>(null);
  const [activeScenarioByProject, setActiveScenarioByProject] = useState<
    Record<string, string>
  >({});
  const [dirtyInputSources, setDirtyInputSources] = useState<Set<string>>(
    () => new Set(),
  );
  const [authLoading, setAuthLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);
  const [projectLoading, setProjectLoading] = useState(false);
  const [projectError, setProjectError] = useState<string | null>(null);
  const currentPage = navigation.find((item) => item.id === activePage)!;
  const activeProject = projects.find((project) => project.id === activeProjectId) ?? null;
  const dashboardProjectId =
    master3ProjectId ?? activeProjectId ?? processProjectId ?? projects[0]?.id ?? null;
  const hasUnsavedInputs = dirtyInputSources.size > 0;

  const reportUnsavedInputs = useCallback((source: string, dirty: boolean) => {
    setDirtyInputSources((current) => {
      const next = new Set(current);
      if (dirty) next.add(source);
      else next.delete(source);
      return next;
    });
  }, []);

  const selectActiveScenario = useCallback(
    (projectId: string, scenarioId: string | null) => {
      setActiveScenarioByProject((current) => {
        if (scenarioId) return { ...current, [projectId]: scenarioId };
        const next = { ...current };
        delete next[projectId];
        return next;
      });
    },
    [],
  );

  useEffect(
    () =>
      subscribeToSessionExpired(() => {
        setUser(null);
        setDemoSession(true);
        setDemoMode(true);
        setProjects([]);
        setActiveProjectId(null);
        setDatasetProjectId(null);
        setMaterialProjectId(null);
        setProcessProjectId(null);
        setScientificProjectId(null);
        setMaster3ProjectId(null);
        setReportsProjectId(null);
        setActiveScenarioByProject({});
        setDirtyInputSources(new Set());
        setAuthError("Your session has expired. Please sign in again.");
        setAuthLoading(false);
        setProjectError(null);
      }),
    [],
  );

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      try {
        await getCsrfToken();
        const currentUser = await getCurrentUser();
        if (!active) return;
        setUser(currentUser);
        setDemoMode(false);
      } catch (error) {
        if (!active) return;
        if (error instanceof ApiError && error.status === 401) {
          setUser(null);
          setAuthError(null);
        } else {
          setUser(null);
          setAuthError(getApiErrorMessage(error));
        }
        setAuthLoading(false);
        return;
      }

      try {
        setProjectLoading(true);
        const accountProjects = await listProjects();
        if (active) {
          setProjects(accountProjects);
          const masterProject = accountProjects.find((project) =>
            project.description?.includes("CARBONWISE_MASTER_ENGINEERING_DATABASE"),
          );
          if (masterProject) {
            setActiveProjectId(masterProject.id);
            setDatasetProjectId(masterProject.id);
            setMaterialProjectId(masterProject.id);
            setProcessProjectId(masterProject.id);
            setScientificProjectId(masterProject.id);
            setMaster3ProjectId(masterProject.id);
            setReportsProjectId(masterProject.id);
          }
          setProjectError(null);
        }
      } catch (error) {
        if (!active) return;
        if (error instanceof ApiError && error.status === 401) {
          setUser(null);
        } else {
          setProjectError(getApiErrorMessage(error));
        }
      } finally {
        if (active) {
          setProjectLoading(false);
          setAuthLoading(false);
        }
      }
    }

    void restoreSession();
    return () => {
      active = false;
    };
  }, []);

  function navigateTo(page: PageId) {
    const leavingCurrentView = page !== activePage || activeProjectId !== null;
    if (
      leavingCurrentView &&
      hasUnsavedInputs &&
      !window.confirm("You have unsaved inputs. Leave this page and discard them?")
    ) {
      return;
    }
    if (leavingCurrentView && hasUnsavedInputs) {
      setDirtyInputSources(new Set());
    }
    let currentPageProjectId = activeProjectId;
    if (!currentPageProjectId) {
      switch (activePage) {
        case "dataset":
          currentPageProjectId = datasetProjectId;
          break;
        case "materials":
          currentPageProjectId = materialProjectId;
          break;
        case "process":
          currentPageProjectId = processProjectId;
          break;
        case "foundation":
          currentPageProjectId = scientificProjectId;
          break;
        case "reports":
          currentPageProjectId = reportsProjectId;
          break;
        case "impact":
        case "optimizer":
        case "investment":
        case "scenarios":
        case "visualization":
          currentPageProjectId = master3ProjectId;
          break;
      }
    }
    if (page === "dataset") {
      setDatasetProjectId(
        currentPageProjectId ?? datasetProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (page === "materials") {
      setMaterialProjectId(
        currentPageProjectId ?? materialProjectId ?? datasetProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (page === "process") {
      setProcessProjectId(
        currentPageProjectId ?? processProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (page === "foundation") {
      setScientificProjectId(
        currentPageProjectId ?? scientificProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (["impact", "optimizer", "investment", "scenarios", "visualization"].includes(page)) {
      setMaster3ProjectId(
        currentPageProjectId ?? master3ProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (["reports", "scenarios"].includes(page)) {
      setReportsProjectId(
        currentPageProjectId ?? reportsProjectId ?? projects[0]?.id ?? null,
      );
    }
    setActivePage(page);
    setActiveProjectId(null);
    setMobileOpen(false);
  }

  async function handleAuthSubmit(
    email: string,
    password: string,
    registering: boolean,
  ): Promise<boolean> {
    setAuthLoading(true);
    setAuthError(null);
    try {
      if (registering) {
        await registerAccount(email, password);
      }
      const session = await loginAccount(email, password);
      setUser(session.user);
      setDemoMode(false);
      setDemoSession(true);
      setActivePage("overview");
      setActiveProjectId(null);
      setDatasetProjectId(null);
      setMaterialProjectId(null);
      setProcessProjectId(null);
      setScientificProjectId(null);
      setMaster3ProjectId(null);
      setReportsProjectId(null);
      setActiveScenarioByProject({});
      setDirtyInputSources(new Set());
      try {
        setProjectLoading(true);
        const accountProjects = await listProjects();
        setProjects(accountProjects);
        const masterProject = accountProjects.find((project) =>
          project.description?.includes("CARBONWISE_MASTER_ENGINEERING_DATABASE"),
        );
        if (masterProject) {
          setActiveProjectId(masterProject.id);
          setDatasetProjectId(masterProject.id);
          setMaterialProjectId(masterProject.id);
          setProcessProjectId(masterProject.id);
          setScientificProjectId(masterProject.id);
          setMaster3ProjectId(masterProject.id);
          setReportsProjectId(masterProject.id);
        }
        setProjectError(null);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          setUser(null);
          setAuthError("Your session expired. Please sign in again.");
          return false;
        }
        setProjectError(getApiErrorMessage(error));
      } finally {
        setProjectLoading(false);
      }
      return true;
    } catch (error) {
      setAuthError(getApiErrorMessage(error));
      return false;
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleLogout() {
    if (
      hasUnsavedInputs &&
      !window.confirm("You have unsaved inputs. Sign out and discard them?")
    ) {
      return;
    }
    try {
      await logoutAccount();
      setUser(null);
      setDemoSession(true);
      setDemoMode(true);
      setProjects([]);
      setActiveProjectId(null);
      setDatasetProjectId(null);
      setMaterialProjectId(null);
      setProcessProjectId(null);
      setScientificProjectId(null);
      setMaster3ProjectId(null);
      setReportsProjectId(null);
      setActiveScenarioByProject({});
      setDirtyInputSources(new Set());
      setAuthError(null);
      setProjectError(null);
    } catch (error) {
      setProjectError(getApiErrorMessage(error));
    }
  }

  async function handleCreateProject(name: string, description: string): Promise<boolean> {
    setProjectLoading(true);
    setProjectError(null);
    try {
      const project = await createProject(name, description);
      setProjects((current) => [project, ...current]);
      setActivePage("projects");
      setActiveProjectId(project.id);
      return true;
    } catch (error) {
      setProjectError(getApiErrorMessage(error));
      return false;
    } finally {
      setProjectLoading(false);
    }
  }

  function handleOpenProject(projectId: string) {
    if (
      hasUnsavedInputs &&
      !window.confirm("You have unsaved inputs. Open another project and discard them?")
    ) {
      return;
    }
    if (hasUnsavedInputs) setDirtyInputSources(new Set());
    setActiveProjectId(projectId);
  }

  async function handleUpdateProject(
    projectId: string,
    changes: { name?: string; description?: string },
  ): Promise<boolean> {
    setProjectError(null);
    try {
      const updated = await updateProject(projectId, changes);
      setProjects((current) =>
        current.map((project) => (project.id === updated.id ? updated : project)),
      );
      return true;
    } catch (error) {
      setProjectError(getApiErrorMessage(error));
      return false;
    }
  }

  async function handleDeleteProject(projectId: string): Promise<boolean> {
    if (
      hasUnsavedInputs &&
      !window.confirm("You have unsaved inputs. Delete the project and discard them?")
    ) {
      return false;
    }
    setProjectError(null);
    try {
      await deleteProject(projectId);
      setProjects((current) => current.filter((project) => project.id !== projectId));
      setActiveScenarioByProject((current) => {
        const next = { ...current };
        delete next[projectId];
        return next;
      });
      setDatasetProjectId((current) =>
        current === projectId ? null : current,
      );
      setMaterialProjectId((current) =>
        current === projectId ? null : current,
      );
      setProcessProjectId((current) =>
        current === projectId ? null : current,
      );
      setScientificProjectId((current) =>
        current === projectId ? null : current,
      );
      setMaster3ProjectId((current) =>
        current === projectId ? null : current,
      );
      setReportsProjectId((current) =>
        current === projectId ? null : current,
      );
      setActiveProjectId(null);
      return true;
    } catch (error) {
      setProjectError(getApiErrorMessage(error));
      return false;
    }
  }

  if (!user && !demoSession) {
    return (
      <AuthScreen
        loading={authLoading}
        error={authError}
        onSubmit={handleAuthSubmit}
        onRetry={() => window.location.reload()}
      />
    );
  }

  return (
    <div className={`app-shell${collapsed ? " app-shell--collapsed" : ""}`}>
      {mobileOpen && (
        <button
          className="mobile-backdrop"
          type="button"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={`sidebar${collapsed ? " sidebar--collapsed" : ""}${
          mobileOpen ? " sidebar--mobile-open" : ""
        }`}
        aria-label="Main navigation"
      >
        <div className="sidebar__top">
          <button
            className="brand-button"
            type="button"
            onClick={() => navigateTo("overview")}
            aria-label="CARBONWISE overview"
          >
            <Brand compact={collapsed} />
          </button>
          <button
            className="icon-button sidebar__mobile-close"
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <Icon name="close" />
          </button>
        </div>

        <div className="sidebar__section-label">
          {collapsed ? <span className="sidebar__section-dot" /> : "WORKSPACE"}
        </div>
        <nav
          className="nav-list"
          tabIndex={0}
          aria-label="Workspace pages; scroll to see all navigation links"
          onKeyDown={(event) => {
            if (event.target !== event.currentTarget) return;
            const nav = event.currentTarget;
            const pageStep = Math.max(80, nav.clientHeight * 0.8);
            if (event.key === "PageDown") nav.scrollBy({ top: pageStep });
            else if (event.key === "PageUp") nav.scrollBy({ top: -pageStep });
            else if (event.key === "ArrowDown") nav.scrollBy({ top: 45 });
            else if (event.key === "ArrowUp") nav.scrollBy({ top: -45 });
            else if (event.key === "Home") nav.scrollTo({ top: 0 });
            else if (event.key === "End") nav.scrollTo({ top: nav.scrollHeight });
            else return;
            event.preventDefault();
          }}
        >
          {navigation.map((item) => (
            <button
              className={`nav-item${activePage === item.id ? " nav-item--active" : ""}`}
              key={item.id}
              type="button"
              onClick={() => navigateTo(item.id)}
              aria-current={activePage === item.id ? "page" : undefined}
              title={collapsed ? item.label : undefined}
            >
              <span className="nav-item__icon">
                <Icon name={item.icon} />
              </span>
              <span className="nav-item__label">{item.label}</span>
              {activePage === item.id && <span className="nav-item__active-mark" />}
            </button>
          ))}
        </nav>

        <div className="sidebar__bottom">
          <div className="sidebar-note">
            <div className="sidebar-note__icon">
              <Icon name="spark" size={17} />
            </div>
            {!collapsed && (
              <div>
                <p className="sidebar-note__title">Research, with clarity.</p>
                <p className="sidebar-note__copy">Evidence before estimates.</p>
              </div>
            )}
          </div>
          <div className="sidebar__footer">
            {!collapsed &&             <span>PROJECT + DATASET API</span>}
            <span className="status-dot" aria-label="API health is not checked here" />
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="topbar__left">
            <button
              className="icon-button topbar__mobile-menu"
              type="button"
              aria-label="Open navigation"
              onClick={() => setMobileOpen(true)}
            >
              <Icon name="menu" />
            </button>
            <button
              className="icon-button topbar__collapse"
              type="button"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setCollapsed((value) => !value)}
            >
              <Icon name="menu" size={19} />
            </button>
            <div className="topbar__breadcrumb">
              <span>Workspace</span>
              <Icon name="chevron" size={14} />
              <strong>{activeProject?.name ?? currentPage.label}</strong>
            </div>
          </div>
          <div className="topbar__right">
            <span className="workspace-pill">
              <span className="workspace-pill__mark" />
              Research workspace
            </span>
            <span className="topbar__divider" />
            <div className="connection-state">
              <span className="connection-state__dot" />
              <span>{user?.email ?? "Local presentation demo"}</span>
            </div>
            {user ? (
              <button className="button button--quiet topbar__logout" type="button" onClick={() => void handleLogout()}>
                Sign out
              </button>
            ) : (
              <button className="button button--quiet topbar__logout" type="button" onClick={() => { setDemoSession(false); setAuthError(null); }}>
                Sign in
              </button>
            )}
          </div>
        </header>

        <main
          className={
            activePage === "visualization"
              ? "page-content page-content--mof-plant3d"
              : "page-content"
          }
        >
          {activePage !== "visualization" && (
            <div className="page-heading">
              <div>
                <div className="eyebrow">
                  <span className="eyebrow__line" />
                  CARBON CAPTURE INTELLIGENCE
                </div>
                <h1>{activeProject?.name ?? currentPage.label}</h1>
                <p>
                  {activeProject
                      ? "Private project workspace. CSV and XLSX files are managed in Dataset Explorer."
                    : descriptions[activePage]}
                </p>
              </div>
              <div className="page-heading__meta">
                <span className="preview-badge">
                  {demoMode
                    ? "PRESENTATION DEMO"
                    : activePage === "dataset"
                    ? "DATASET API"
                    : activePage === "materials"
                      ? "MATERIAL API"
                      : activePage === "process"
                        ? "PROCESS API"
                        : activePage === "foundation"
                          ? "SCIENTIFIC API"
                      : "PROJECT API"}
                </span>
                <button
                  className="demo-mode-toggle"
                  type="button"
                  aria-pressed={demoMode}
                  onClick={() => {
                    if (demoMode && !user) {
                      setDemoSession(false);
                      setAuthError(null);
                      return;
                    }
                    setDemoMode((current) => !current);
                  }}
                >
                  {demoMode ? (user ? "Open engineering workspace" : "Sign in for engineering workspace") : "Return to demo view"}
                </button>
              </div>
            </div>
          )}
          {projectError && (
            <div className="project-error" role="alert">
                <strong>Project request failed.</strong> {projectError}
            </div>
          )}

          {activePage === "visualization" ? (
            <Suspense fallback={<div className="process-empty-inline">Loading MOF 3D Plant Simulator…</div>}>
              <MofPlant3DWorkspace />
            </Suspense>
          ) : demoMode ? (
            <PresentationDemo
              page={activePage as PresentationPage}
              onNavigate={(page) => navigateTo(page as PageId)}
            />
          ) : activePage === "dataset" ? (
            <DatasetExplorer
              projects={projects}
              selectedProjectId={datasetProjectId}
              onSelectProject={setDatasetProjectId}
              onUnsavedChangesChange={reportUnsavedInputs}
              onNavigateToProjects={() => navigateTo("projects")}
            />
          ) : activePage === "materials" ? (
            <MaterialLab
              projects={projects}
              selectedProjectId={materialProjectId}
              onSelectProject={setMaterialProjectId}
              onUnsavedChangesChange={reportUnsavedInputs}
              onNavigateToProjects={() => navigateTo("projects")}
              isScientificReviewer={user?.is_scientific_reviewer ?? false}
            />
          ) : activePage === "process" ? (
            <ProcessDesigner
              key={processProjectId ?? "unselected"}
              projects={projects}
              selectedProjectId={processProjectId}
              onSelectProject={setProcessProjectId}
              onUnsavedChangesChange={reportUnsavedInputs}
              activeScenarioId={
                processProjectId ? activeScenarioByProject[processProjectId] ?? null : null
              }
              onSelectActiveScenario={selectActiveScenario}
              onNavigateToProjects={() => navigateTo("projects")}
              onNavigateToDataset={() => navigateTo("dataset")}
              onNavigateToMaterials={() => navigateTo("materials")}
              isScientificReviewer={user?.is_scientific_reviewer ?? false}
            />
          ) : activePage === "technology" ? (
            <TechnologyDiscoveryPage
              projects={projects}
              selectedProjectId={master3ProjectId ?? processProjectId ?? projects[0]?.id ?? null}
              onSelectProject={setMaster3ProjectId}
            />
          ) : activePage === "equipment" ? (
            <EquipmentExplorerPage
              projects={projects}
              selectedProjectId={master3ProjectId ?? processProjectId ?? projects[0]?.id ?? null}
              onSelectProject={setMaster3ProjectId}
            />
          ) : activePage === "foundation" ? (
            <ScientificFoundation
              projects={projects}
              selectedProjectId={scientificProjectId}
              onSelectProject={setScientificProjectId}
              activeScenarioId={
                scientificProjectId
                  ? activeScenarioByProject[scientificProjectId] ?? null
                  : null
              }
              onSelectActiveScenario={selectActiveScenario}
              onUnsavedChangesChange={reportUnsavedInputs}
              isScientificReviewer={user?.is_scientific_reviewer ?? false}
            />
          ) : activePage === "pilot" ? (
            <PilotPlantWorkspace
              projects={projects}
              selectedProjectId={pilotProjectId ?? master3ProjectId ?? processProjectId ?? projects[0]?.id ?? null}
              onSelectProject={setPilotProjectId}
            />
          ) : activePage === "impact" ? (
            <Phase3Workspace
              projects={projects}
              selectedProjectId={master3ProjectId}
              onSelectProject={setMaster3ProjectId}
              initialPhase="carbon"
            />
          ) : activePage === "optimizer" ? (
            <MasterPrompt3Studio
              projects={projects}
              selectedProjectId={master3ProjectId}
              onSelectProject={setMaster3ProjectId}
              mode="optimizer"
            />
          ) : activePage === "investment" ? (
            <Phase3Workspace
              projects={projects}
              selectedProjectId={master3ProjectId}
              onSelectProject={setMaster3ProjectId}
              initialPhase="tea"
            />
          ) : activePage === "scenarios" ? (
                    <ScenarioComparison
              projects={projects}
              selectedProjectId={master3ProjectId}
              onSelectProject={setMaster3ProjectId}
              activeScenarioId={
                master3ProjectId
                  ? activeScenarioByProject[master3ProjectId] ?? null
                  : null
              }
            />
                  ) : activePage === "reports" ? (
                    <ReportsCenter
                      projects={projects}
                      selectedProjectId={reportsProjectId}
                      onSelectProject={setReportsProjectId}
                              activeScenarioId={
                                reportsProjectId ? activeScenarioByProject[reportsProjectId] ?? null : null
                              }
                              onSelectActiveScenario={selectActiveScenario}
                    />
          ) : activePage === "overview" ? (
            <EngineeringCommandCenter
              projects={projects}
              selectedProjectId={dashboardProjectId}
              onSelectProject={(projectId) => {
                setMaster3ProjectId(projectId);
                setActiveProjectId(projectId);
              }}
              activeScenarioId={dashboardProjectId ? activeScenarioByProject[dashboardProjectId] ?? null : null}
              onSelectActiveScenario={selectActiveScenario}
              onNavigate={navigateTo}
            />
          ) : activePage === "projects" ? (
            activeProject ? (
              <ProjectWorkspace
                project={activeProject}
                onBack={() => {
                  if (
                    hasUnsavedInputs &&
                    !window.confirm("You have unsaved inputs. Leave this project and discard them?")
                  ) {
                    return;
                  }
                  setDirtyInputSources(new Set());
                  setActiveProjectId(null);
                }}
                onUpdate={handleUpdateProject}
                onDelete={handleDeleteProject}
                activeScenarioId={activeScenarioByProject[activeProject.id] ?? null}
                onSelectActiveScenario={selectActiveScenario}
                onUnsavedChangesChange={reportUnsavedInputs}
                onOpenDatasetExplorer={() => {
                  navigateTo("dataset");
                }}
                onOpenProcessDesigner={() => {
                  navigateTo("process");
                }}
              />
            ) : (
              <ProjectsPage
                projects={projects}
                onCreate={handleCreateProject}
                onOpen={handleOpenProject}
                loading={projectLoading}
                error={projectError}
                onUnsavedChangesChange={reportUnsavedInputs}
              />
            )
          ) : (
            <PlaceholderPage page={activePage} />
          )}

          <footer className="page-footer">
            <span>CARBONWISE</span>
            <span>{demoMode ? "Illustrative demo data · not verified plant measurements." : "Scientific outputs require verified project inputs and calculation runs."}</span>
          </footer>
        </main>
      </div>
    </div>
  );
}

function AuthScreen({
  loading,
  error,
  onSubmit,
  onRetry,
}: {
  loading: boolean;
  error: string | null;
  onSubmit: (email: string, password: string, registering: boolean) => Promise<boolean>;
  onRetry: () => void;
}) {
  const [registering, setRegistering] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    const success = await onSubmit(email, password, registering);
    if (success) setPassword("");
    setSubmitting(false);
  }

  return (
    <main className="auth-page">
      <section className="auth-card surface-card" aria-labelledby="auth-title">
        <Brand />
        <div className="section-kicker">ACCOUNT WORKSPACE</div>
        <h1 id="auth-title">{registering ? "Create your account" : "Welcome back"}</h1>
        <p>
          Sign in to manage private projects and their CSV/XLSX datasets.
          Conventional engineering calculations are used for supported process results.
        </p>

        {loading && (
          <div className="auth-status" role="status">
            Checking the configured API…
          </div>
        )}
        {error && (
          <div className="project-error auth-error" role="alert">
            <strong>
              {error.startsWith("Could not connect")
                ? "API connection failed."
                : "Account request failed."}
            </strong>{" "}
            {error}
          </div>
        )}
        {error && (
          <button className="text-button auth-retry" type="button" onClick={onRetry}>
            Retry API connection
          </button>
        )}

        <form className="auth-form" onSubmit={(event) => void submit(event)}>
          <label className="field-label" htmlFor="account-email">Email address</label>
          <input
            id="account-email"
            autoComplete="email"
            type="email"
            required
            maxLength={320}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <label className="field-label" htmlFor="account-password">Password</label>
          <input
            id="account-password"
            autoComplete={registering ? "new-password" : "current-password"}
            type="password"
            required
            minLength={registering ? 12 : undefined}
            maxLength={128}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <button
            className="button button--primary auth-submit"
            type="submit"
            disabled={loading || submitting}
          >
            {submitting ? "Connecting…" : registering ? "Create account" : "Sign in"}
          </button>
        </form>

        <button
          className="auth-mode-toggle"
          type="button"
          onClick={() => setRegistering((value) => !value)}
        >
          {registering ? "Already have an account? Sign in" : "New to CARBONWISE? Create an account"}
        </button>
        <div className="auth-security-note">
          Passwords are sent only to the configured API over the current connection;
          they are not saved in browser storage.
        </div>
      </section>
    </main>
  );
}

function Overview({ onNavigate }: { onNavigate: (page: PageId) => void }) {
  const modules: {
    icon: IconName;
    title: string;
    description: string;
    page: PageId;
    tone: string;
    state: string;
  }[] = [
    {
      icon: "dataset",
      title: "Dataset Explorer",
      description: "Source records and provenance",
      page: "dataset",
      tone: "blue",
      state: "PROJECT API",
    },
    {
      icon: "beaker",
      title: "Material Lab",
      description: "Enter and compare traceable material properties",
      page: "materials",
      tone: "ice",
      state: "MATERIAL API",
    },
    {
      icon: "process",
      title: "Process Designer",
      description: "Build traceable process scenarios from project inputs",
      page: "process",
      tone: "navy",
      state: "PROCESS API",
    },
    {
      icon: "impact",
      title: "Carbon Impact",
      description: "Environmental assessment",
      page: "impact",
      tone: "silver",
      state: "CALCULATION API",
    },
  ];

  return (
    <div className="overview">
      <section className="welcome-card" aria-labelledby="welcome-title">
        <div className="welcome-card__content">
          <div className="welcome-card__kicker">
            <span className="welcome-card__kicker-icon">
              <Icon name="spark" size={15} />
            </span>
            YOUR SCIENTIFIC WORKSPACE
          </div>
          <h2 id="welcome-title">
            Make room for
            <br />
            better questions.
          </h2>
          <p>
            Bring materials research, process thinking, and verified evidence into
            one considered workspace.
          </p>
          <div className="welcome-card__actions">
            <button
              className="button button--primary"
              type="button"
              onClick={() => onNavigate("projects")}
            >
              View projects
              <Icon name="arrow" size={17} />
            </button>
            <span className="welcome-card__hint">
              <span className="status-dot" />
              Project management is API-backed
            </span>
          </div>
        </div>
        <div className="welcome-card__art" aria-hidden="true">
          <div className="orbit orbit--outer" />
          <div className="orbit orbit--middle" />
          <div className="orbit orbit--inner" />
          <div className="orb orb--large" />
          <div className="orb orb--small orb--one" />
          <div className="orb orb--small orb--two" />
          <div className="art-cross art-cross--one" />
          <div className="art-cross art-cross--two" />
          <div className="art-caption">
            <span>INTERCONNECTED SYSTEMS</span>
            <span className="art-caption__rule" />
          </div>
        </div>
      </section>

      <section className="section-block" aria-labelledby="modules-title">
        <div className="section-heading">
          <div>
            <div className="section-kicker">EXPLORE THE PLATFORM</div>
            <h2 id="modules-title">Research modules</h2>
          </div>
          <span className="section-heading__note">Project data connected · analysis placeholders</span>
        </div>
        <div className="module-grid">
          {modules.map((module, index) => (
            <button
              className="module-card"
              key={module.page}
              type="button"
              onClick={() => onNavigate(module.page)}
              style={{ animationDelay: `${index * 55}ms` }}
            >
              <div className={`module-card__icon module-card__icon--${module.tone}`}>
                <Icon name={module.icon} size={19} />
              </div>
              <div className="module-card__body">
                <span className="module-card__state">{module.state}</span>
                <h3>{module.title}</h3>
                <p>{module.description}</p>
              </div>
              <span className="module-card__arrow" aria-hidden="true">
                <Icon name="arrow" size={17} />
              </span>
            </button>
          ))}
        </div>
      </section>

      <section className="overview-lower">
        <div className="surface-card activity-card">
          <div className="surface-card__heading">
            <div>
              <div className="section-kicker">WORKSPACE</div>
              <h2>Recent activity</h2>
            </div>
            <span className="surface-card__icon">
              <Icon name="clock" size={18} />
            </span>
          </div>
          <div className="empty-state empty-state--compact">
            <div className="empty-state__symbol">
              <Icon name="layers" size={21} />
            </div>
            <div>
              <h3>No activity to show</h3>
              <p>
                Activity history will appear here when workspace services are
                connected.
              </p>
            </div>
          </div>
        </div>

        <div className="surface-card readiness-card">
          <div className="surface-card__heading">
            <div>
              <div className="section-kicker">CONNECTION STATUS</div>
              <h2>Workspace readiness</h2>
            </div>
            <span className="readiness-count">SHELL ONLY</span>
          </div>
          <div className="readiness-list">
            <ReadinessItem label="Interface shell" detail="Available" state="ready" />
            <ReadinessItem label="Private project file storage" detail="Available" state="ready" />
            <ReadinessItem label="Shared research data" detail="Not connected" />
            <ReadinessItem label="Engineering calculations" detail="API-backed" state="ready" />
          </div>
          <div className="readiness-card__note">
            <Icon name="spark" size={15} />
            Placeholder status only — no live health checks are running.
          </div>
        </div>
      </section>

      <section className="notice-banner" aria-label="Data and model notice">
        <div className="notice-banner__icon">
          <Icon name="layers" size={19} />
        </div>
        <div>
          <strong>Evidence first. Outputs only when connected.</strong>
          <p>
            Project-owned CSV/XLSX files can be uploaded and inspected.
            Verified/scenario calculations are shown only from persisted,
            owner-scoped calculation runs. Unsupported process and optimization
            outputs remain unavailable.
          </p>
        </div>
        <span className="notice-banner__label">SHELL ONLY</span>
      </section>
    </div>
  );
}

function ReadinessItem({
  label,
  detail,
  state,
}: {
  label: string;
  detail: string;
  state?: "ready";
}) {
  return (
    <div className="readiness-item">
      <span className={`readiness-item__marker${state ? " readiness-item__marker--ready" : ""}`}>
        {state ? "✓" : ""}
      </span>
      <span className="readiness-item__label">{label}</span>
      <span className={`readiness-item__detail${state ? " readiness-item__detail--ready" : ""}`}>
        {detail}
      </span>
    </div>
  );
}

type ProjectSection =
  | "overview"
  | "datasets"
  | "scenarios"
  | "experiments"
  | "analysis"
  | "reports";

const projectSections: { id: ProjectSection; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "datasets", label: "Datasets" },
  { id: "scenarios", label: "Scenarios" },
  { id: "experiments", label: "Experiments" },
  { id: "analysis", label: "Analysis" },
  { id: "reports", label: "Reports" },
];

const projectDataSections = projectSections.filter(
  (item): item is { id: Exclude<ProjectSection, "overview">; label: string } =>
    item.id !== "overview",
);

function ProjectsPage({
  projects,
  onCreate,
  onOpen,
  loading,
  error,
  onUnsavedChangesChange,
}: {
  projects: Project[];
  onCreate: (name: string, description: string) => Promise<boolean>;
  onOpen: (projectId: string) => void;
  loading: boolean;
  error: string | null;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
}) {
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const hasDraftInputs = Boolean(name.trim() || description.trim());

  useEffect(() => {
    const source = "project-create";
    const dirty =
      creating && Boolean(name.trim() || description.trim());
    onUnsavedChangesChange(source, dirty);
    return () => onUnsavedChangesChange(source, false);
  }, [creating, description, name, onUnsavedChangesChange]);

  async function submitProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (await onCreate(name, description)) {
      setName("");
      setDescription("");
      setCreating(false);
    } else {
      setFormError("Project could not be saved. Review the API error above.");
    }
  }

  return (
    <section className="projects-page">
      <div className="local-storage-notice" role="note">
        <Icon name="layers" size={18} />
        <p>
          <strong>Account-owned metadata only.</strong> Existing browser-local
          projects remain in this browser and are not imported or changed. Datasets
          are stored by the API; experiments, results, and reports are not implemented.
        </p>
      </div>

      <div className="projects-toolbar">
        <div>
          <div className="section-kicker">PROJECT WORKSPACES</div>
          <h2>Your projects</h2>
          <p>Projects are private to the signed-in account.</p>
        </div>
        <button
          className="button button--primary"
          type="button"
          onClick={() => {
            if (creating && hasDraftInputs) {
              if (!window.confirm("Discard the unsaved project details?")) return;
              setName("");
              setDescription("");
            }
            setCreating((value) => !value);
            setFormError(null);
          }}
          disabled={loading}
        >
          <span className="project-plus" aria-hidden="true">+</span>
          Create project
        </button>
      </div>

      {creating && (
        <form className="project-form surface-card" onSubmit={(event) => void submitProject(event)}>
          <div className="project-form__heading">
            <div>
              <div className="section-kicker">NEW WORKSPACE</div>
              <h3>Create a project</h3>
            </div>
            <span className="preview-badge">ACCOUNT API</span>
          </div>
          <label className="field-label" htmlFor="project-name">Project name</label>
          <input
            id="project-name"
            autoFocus
            required
            maxLength={120}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. Sorbent screening"
          />
          <label className="field-label" htmlFor="project-description">
            Description <span>Optional</span>
          </label>
          <textarea
            id="project-description"
            rows={3}
            maxLength={2000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="A short, non-sensitive project note"
          />
          <div className="project-form__footer">
            <p>Metadata only. No scientific data or files are saved.</p>
            <div>
              <button
                className="button button--quiet"
                type="button"
                disabled={loading}
                onClick={() => {
                  setCreating(false);
                  setFormError(null);
                }}
              >
                Cancel
              </button>
              <button className="button button--primary" type="submit" disabled={loading}>
                {loading ? "Saving…" : "Create and open"}
              </button>
            </div>
          </div>
          {formError && <p className="project-error project-error--inline" role="alert">{formError}</p>}
        </form>
      )}

      {loading && projects.length === 0 ? (
        <div className="project-empty surface-card" role="status">
          <h3>Loading projects…</h3>
          <p>Retrieving account-owned project metadata from the API.</p>
        </div>
      ) : error && projects.length === 0 ? (
        <div className="project-empty surface-card" role="status">
          <h3>Projects unavailable</h3>
          <p>Review the API error above before retrying.</p>
        </div>
      ) : projects.length === 0 ? (
        <div className="project-empty surface-card">
          <div className="empty-state__symbol">
            <Icon name="projects" size={22} />
          </div>
          <h3>No projects yet</h3>
          <p>Create an account-owned workspace for future datasets and experiments.</p>
          {!creating && (
            <button
              className="button button--quiet"
              type="button"
              onClick={() => setCreating(true)}
            >
              Create your first project
              <Icon name="arrow" size={16} />
            </button>
          )}
        </div>
      ) : (
        <div className="project-list" aria-label="Project list">
          {projects.map((project) => (
            <button
              className="project-list-card"
              key={project.id}
              type="button"
              onClick={() => onOpen(project.id)}
            >
              <span className="project-list-card__icon">
                <Icon name="projects" size={20} />
              </span>
              <span className="project-list-card__body">
                <strong>{project.name}</strong>
                <span>{project.description || "No description"}</span>
                <small>Created {new Date(project.created_at).toLocaleDateString()}</small>
              </span>
              <span className="project-list-card__tag">ACCOUNT</span>
              <span className="project-list-card__arrow">
                <Icon name="arrow" size={17} />
              </span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

function ProjectWorkspace({
  project,
  onBack,
  onUpdate,
  onDelete,
  activeScenarioId,
  onSelectActiveScenario,
  onUnsavedChangesChange,
  onOpenDatasetExplorer,
  onOpenProcessDesigner,
}: {
  project: Project;
  onBack: () => void;
  onUpdate: (
    projectId: string,
    changes: { name?: string; description?: string },
  ) => Promise<boolean>;
  onDelete: (projectId: string) => Promise<boolean>;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  onOpenDatasetExplorer: () => void;
  onOpenProcessDesigner: () => void;
}) {
  const [section, setSection] = useState<ProjectSection>("overview");
  const [createScenarioRequested, setCreateScenarioRequested] = useState(false);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(project.name);
  const [description, setDescription] = useState(project.description ?? "");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const source = `project-edit:${project.id}`;
    const dirty =
      editing &&
      (name !== project.name || description !== (project.description ?? ""));
    onUnsavedChangesChange(source, dirty);
    return () => onUnsavedChangesChange(source, false);
  }, [
    description,
    editing,
    name,
    onUnsavedChangesChange,
    project.description,
    project.id,
    project.name,
  ]);

  return (
    <section className="project-workspace">
      <div className="project-workspace__toolbar">
        <button className="text-button" type="button" onClick={onBack}>
          <Icon name="chevron" size={15} />
          All projects
        </button>
        <div className="project-actions">
          <span className="preview-badge">ACCOUNT-OWNED PROJECT</span>
          <button
            className="button button--primary"
            type="button"
            onClick={() => {
              setSection("scenarios");
              setCreateScenarioRequested(true);
            }}
          >
            Create Scenario
          </button>
          <button
            className="button button--quiet"
            type="button"
            onClick={() => {
              setName(project.name);
              setDescription(project.description ?? "");
              setEditing((value) => !value);
            }}
          >
            {editing ? "Cancel edit" : "Edit project"}
          </button>
          <button
            className="button button--quiet project-delete"
            type="button"
            onClick={async () => {
              if (window.confirm(`Delete “${project.name}”? This cannot be undone.`)) {
                await onDelete(project.id);
              }
            }}
          >
            Delete
          </button>
        </div>
      </div>

      {editing && (
        <form
          className="project-form surface-card"
          onSubmit={async (event) => {
            event.preventDefault();
            setSaving(true);
            const updated = await onUpdate(project.id, { name, description });
            setSaving(false);
            if (updated) setEditing(false);
          }}
        >
          <div className="project-form__heading">
            <div>
              <div className="section-kicker">PROJECT SETTINGS</div>
              <h3>Edit project metadata</h3>
            </div>
            <span className="preview-badge">ACCOUNT API</span>
          </div>
          <label className="field-label" htmlFor="edit-project-name">Project name</label>
          <input
            id="edit-project-name"
            required
            maxLength={120}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <label className="field-label" htmlFor="edit-project-description">
            Description <span>Optional</span>
          </label>
          <textarea
            id="edit-project-description"
            rows={3}
            maxLength={2000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
          <div className="project-form__footer">
            <p>Only project name and description are editable in this task.</p>
            <div>
              <button
                className="button button--quiet"
                type="button"
                disabled={saving}
                onClick={() => setEditing(false)}
              >
                Cancel
              </button>
              <button className="button button--primary" type="submit" disabled={saving}>
                {saving ? "Saving…" : "Save changes"}
              </button>
            </div>
          </div>
        </form>
      )}

      <div className="project-summary surface-card">
        <div className="project-summary__mark">
          <Icon name="projects" size={22} />
        </div>
        <div className="project-summary__body">
          <div className="section-kicker">PROJECT OVERVIEW</div>
          <h2>{project.name}</h2>
          <p>{project.description || "No project description provided."}</p>
          <div className="project-summary__meta">
            <span>Created {new Date(project.created_at).toLocaleString()}</span>
            <span className="project-summary__id">Project ID: {project.id}</span>
          </div>
        </div>
      </div>

      <div className="project-section-tabs" role="tablist" aria-label="Project sections">
        {projectSections.map((item) => (
          <button
            key={item.id}
            className={`project-section-tab${section === item.id ? " project-section-tab--active" : ""}`}
            type="button"
            role="tab"
            aria-selected={section === item.id}
            onClick={() => setSection(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {section === "overview" ? (
        <div className="project-section-grid">
          {projectDataSections.map((item) => (
            <button
              className="project-area-card"
              type="button"
              key={item.id}
              onClick={() => setSection(item.id)}
            >
              <span className="project-area-card__label">{item.label}</span>
              <span className="project-area-card__empty">
                {item.id === "datasets"
                  ? "Open Dataset Explorer"
                  : item.id === "scenarios"
                    ? "Manage project scenarios"
                    : "No records"}
              </span>
              <span className="project-area-card__hint">
                {projectSectionCopy[item.id].summary}
              </span>
              <Icon name="arrow" size={16} />
            </button>
          ))}
        </div>
      ) : section === "scenarios" ? (
        <ProjectScenarioManager
          projectId={project.id}
          activeScenarioId={activeScenarioId}
          onSelectActiveScenario={onSelectActiveScenario}
          startWithCreateForm={createScenarioRequested}
          onCreateFormVisibilityChange={setCreateScenarioRequested}
          onOpenProcessDesigner={onOpenProcessDesigner}
          onUnsavedChangesChange={onUnsavedChangesChange}
        />
      ) : (
        <ProjectSectionEmpty
          section={section}
          onOpenDatasetExplorer={onOpenDatasetExplorer}
        />
      )}
    </section>
  );
}

const projectSectionCopy: Record<
  Exclude<ProjectSection, "overview">,
  { title: string; detail: string; summary: string }
> = {
  datasets: {
    title: "Project datasets",
    detail:
      "Upload and review project-owned CSV/XLSX files in Dataset Explorer. Structural checks do not verify scientific validity.",
    summary: "Open Dataset Explorer to manage project files.",
  },
  experiments: {
    title: "No experiment records",
    detail:
      "Experimental inputs, conditions, units, and original file references are not captured in this prototype.",
    summary: "Experiment records are not available yet.",
  },
  analysis: {
    title: "No analysis results",
    detail:
      "No engineering calculations have been performed. Result snapshots and reproducibility records are not connected.",
    summary: "Analysis services are not connected.",
  },
  reports: {
    title: "No project reports",
    detail:
      "Project report storage and export are not available in this preview.",
    summary: "Reports are not available yet.",
  },
  scenarios: {
    title: "Project scenarios",
    detail:
      "Create and select draft configurations for this project. A scenario does not validate its engineering basis or calculate performance.",
    summary: "Create and manage project-owned scenario drafts.",
  },
};

function ProjectSectionEmpty({
  section,
  onOpenDatasetExplorer,
}: {
  section: Exclude<ProjectSection, "overview">;
  onOpenDatasetExplorer: () => void;
}) {
  const copy = projectSectionCopy[section];

  return (
    <div className="project-section-empty surface-card">
      <div className="empty-state__symbol">
        <Icon name={section === "datasets" ? "dataset" : section === "experiments" ? "beaker" : section === "analysis" ? "optimizer" : "reports"} size={21} />
      </div>
      <span className="preview-badge">EMPTY STATE</span>
      <h3>{copy.title}</h3>
      <p>{copy.detail}</p>
      {section === "datasets" && (
        <button
          className="button button--primary dataset-section-action"
          type="button"
          onClick={onOpenDatasetExplorer}
        >
          Open Dataset Explorer
        </button>
      )}
    </div>
  );
}

function PlaceholderPage({ page }: { page: PageId }) {
  const detail = placeholderDetails[page];

  return (
    <section className="placeholder-page">
      <div className="placeholder-page__topline">
        <span className="placeholder-page__icon">
          <Icon name={navigation.find((item) => item.id === page)!.icon} size={22} />
        </span>
        <span className="preview-badge">PLACEHOLDER SCREEN</span>
      </div>
      <div className="placeholder-page__body">
        <h2>{detail.title}</h2>
        <p>{detail.detail}</p>
        <div className="placeholder-page__divider" />
        <div className="placeholder-page__callout">
          <span className="placeholder-page__callout-dot" />
          <span>
            This page is part of the interface shell only. Backend integration is
            not complete.
          </span>
        </div>
      </div>
      <div className="placeholder-page__decoration" aria-hidden="true">
        <div />
        <div />
        <div />
      </div>
    </section>
  );
}

export default App;
