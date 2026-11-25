import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  ApiError,
  createProject,
  deleteProject,
  getApiErrorMessage,
  getCurrentUser,
  getCsrfToken,
  listProjects,
  loginAccount,
  logoutAccount,
  registerAccount,
  updateProject,
  type Project,
  type User,
} from "./api";
import DatasetExplorer from "./DatasetExplorer";
import MaterialLab from "./MaterialLab";
import ProcessDesigner from "./ProcessDesigner";

type PageId =
  | "overview"
  | "projects"
  | "dataset"
  | "materials"
  | "process"
  | "optimizer"
  | "pilot"
  | "impact"
  | "investment"
  | "scenarios"
  | "reports";

type IconName =
  | "overview"
  | "projects"
  | "dataset"
  | "materials"
  | "process"
  | "optimizer"
  | "pilot"
  | "impact"
  | "investment"
  | "scenarios"
  | "reports"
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
  { id: "materials", label: "AI Material Lab", icon: "materials" },
  { id: "process", label: "Process Designer", icon: "process" },
  { id: "optimizer", label: "Capture Optimizer", icon: "optimizer" },
  { id: "pilot", label: "Pilot Plant", icon: "pilot" },
  { id: "impact", label: "Carbon Impact", icon: "impact" },
  { id: "investment", label: "Investment Center", icon: "investment" },
  { id: "scenarios", label: "Scenario Comparison", icon: "scenarios" },
  { id: "reports", label: "Reports Center", icon: "reports" },
];

const descriptions: Record<PageId, string> = {
  overview: "A considered starting point for your carbon capture research.",
  projects: "Create and organize account-owned project workspaces.",
  dataset: "Upload and inspect project-owned CSV and Excel files.",
  materials: "Enter and compare traceable material properties; predictive models remain unavailable.",
  process: "Shape adsorption process configurations and operating assumptions.",
  optimizer: "Compare operating choices when calculation services are connected.",
  pilot: "Organize pilot-scale plans, inputs, and review milestones.",
  impact: "Assess environmental boundaries and impact assumptions.",
  investment: "Structure economic inputs and investment scenarios.",
  scenarios: "Compare reviewed scenarios side by side.",
  reports: "Find and export project reports when reporting is connected.",
};

const placeholderDetails: Record<PageId, { title: string; detail: string }> = {
  overview: { title: "", detail: "" },
  projects: { title: "", detail: "" },
  dataset: {
    title: "Dataset Explorer",
    detail:
      "Upload and inspect project-owned CSV and Excel files. No scientific verification or calculations are performed.",
  },
  materials: {
    title: "AI Material Lab is a placeholder",
    detail:
      "No model service or material prediction workflow is connected. No predictions are shown.",
  },
  process: {
    title: "Process Designer",
    detail:
      "Manage project-owned process inputs and compare scenario snapshots. Process calculations are not enabled.",
  },
  optimizer: {
    title: "Capture Optimizer is a placeholder",
    detail:
      "Optimization calculations and recommendations are not connected to this interface.",
  },
  pilot: {
    title: "Pilot Plant is a placeholder",
    detail:
      "Pilot planning tools and operational data are not available in this interface.",
  },
  impact: {
    title: "Carbon Impact is a placeholder",
    detail:
      "No lifecycle boundaries, emissions factors, or impact calculations are connected.",
  },
  investment: {
    title: "Investment Center is a placeholder",
    detail:
      "No costs, financial assumptions, or investment results are displayed.",
  },
  scenarios: {
    title: "Scenario Comparison is a placeholder",
    detail:
      "Scenario storage and comparison are not implemented. No results are fabricated.",
  },
  reports: {
    title: "Reports Center is a placeholder",
    detail:
      "Report indexing and export are not connected to this interface.",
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
    optimizer: (
      <>
        <path d="M4 19V5M4 19h16" />
        <path d="m7 15 4-4 3 2 5-6" />
        <path d="M16 7h3v3" />
      </>
    ),
    pilot: (
      <>
        <path d="M5 21V8l7-5 7 5v13" />
        <path d="M9 21v-6h6v6M9 9h.01M15 9h.01M12 9h.01" />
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
        <span className="brand__ai">AI</span>
        {!compact && <span className="brand__descriptor">RESEARCH WORKSPACE</span>}
      </div>
    </div>
  );
}

function App() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [datasetProjectId, setDatasetProjectId] = useState<string | null>(null);
  const [materialProjectId, setMaterialProjectId] = useState<string | null>(null);
  const [processProjectId, setProcessProjectId] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);
  const [projectLoading, setProjectLoading] = useState(false);
  const [projectError, setProjectError] = useState<string | null>(null);
  const currentPage = navigation.find((item) => item.id === activePage)!;
  const activeProject = projects.find((project) => project.id === activeProjectId) ?? null;

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      try {
        await getCsrfToken();
        const currentUser = await getCurrentUser();
        if (!active) return;
        setUser(currentUser);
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
    if (page === "dataset") {
      setDatasetProjectId(
        activeProjectId ?? datasetProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (page === "materials") {
      setMaterialProjectId(
        activeProjectId ?? datasetProjectId ?? materialProjectId ?? projects[0]?.id ?? null,
      );
    }
    if (page === "process") {
      setProcessProjectId(
        activeProjectId ?? processProjectId ?? projects[0]?.id ?? null,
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
      setActivePage("overview");
      setActiveProjectId(null);
      try {
        setProjectLoading(true);
        setProjects(await listProjects());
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
    try {
      await logoutAccount();
      setUser(null);
      setProjects([]);
      setActiveProjectId(null);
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
    setProjectError(null);
    try {
      await deleteProject(projectId);
      setProjects((current) => current.filter((project) => project.id !== projectId));
      setActiveProjectId(null);
      return true;
    } catch (error) {
      setProjectError(getApiErrorMessage(error));
      return false;
    }
  }

  if (!user) {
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
            aria-label="CARBONWISE AI overview"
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
        <nav className="nav-list">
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
              <span>{user.email}</span>
            </div>
            <button className="button button--quiet topbar__logout" type="button" onClick={() => void handleLogout()}>
              Sign out
            </button>
          </div>
        </header>

        <main className="page-content">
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
                {activePage === "dataset"
                  ? "DATASET API"
                  : activePage === "materials"
                    ? "MATERIAL API"
                    : activePage === "process"
                      ? "PROCESS API"
                    : "PROJECT API"}
              </span>
            </div>
          </div>
          {projectError && (
            <div className="project-error" role="alert">
                <strong>Project request failed.</strong> {projectError}
            </div>
          )}

          {activePage === "dataset" ? (
            <DatasetExplorer
              projects={projects}
              selectedProjectId={datasetProjectId}
              onSelectProject={setDatasetProjectId}
              onNavigateToProjects={() => navigateTo("projects")}
            />
          ) : activePage === "materials" ? (
            <MaterialLab
              projects={projects}
              selectedProjectId={materialProjectId}
              onSelectProject={setMaterialProjectId}
              onNavigateToProjects={() => navigateTo("projects")}
            />
          ) : activePage === "process" ? (
            <ProcessDesigner
              projects={projects}
              selectedProjectId={processProjectId}
              onSelectProject={setProcessProjectId}
              onNavigateToProjects={() => navigateTo("projects")}
              onNavigateToDataset={() => {
                setDatasetProjectId(processProjectId);
                navigateTo("dataset");
              }}
              onNavigateToMaterials={() => {
                setMaterialProjectId(processProjectId);
                navigateTo("materials");
              }}
              isScientificReviewer={user.is_scientific_reviewer}
            />
          ) : activePage === "overview" ? (
            <Overview onNavigate={navigateTo} />
          ) : activePage === "projects" ? (
            activeProject ? (
              <ProjectWorkspace
                project={activeProject}
                onBack={() => setActiveProjectId(null)}
                onUpdate={handleUpdateProject}
                onDelete={handleDeleteProject}
                onOpenDatasetExplorer={() => {
                  setDatasetProjectId(activeProject.id);
                  navigateTo("dataset");
                }}
              />
            ) : (
              <ProjectsPage
                projects={projects}
                onCreate={handleCreateProject}
                onOpen={setActiveProjectId}
                loading={projectLoading}
                error={projectError}
              />
            )
          ) : (
            <PlaceholderPage page={activePage} />
          )}

          <footer className="page-footer">
            <span>CARBONWISE AI</span>
            <span>Scientific outputs will appear only when verified services are connected.</span>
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
          Scientific analysis and model workflows are not connected.
        </p>

        {loading && (
          <div className="auth-status" role="status">
            Checking the configured API…
          </div>
        )}
        {error && (
          <div className="project-error auth-error" role="alert">
            <strong>API connection or account request failed.</strong> {error}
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
      title: "AI Material Lab",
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
      state: "NOT CONNECTED",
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
            <ReadinessItem label="Validated model services" detail="Not connected" />
            <ReadinessItem label="Engineering calculations" detail="Not connected" />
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
            Project-owned CSV/XLSX files can be uploaded and structurally inspected.
            No scientific verification, calculations, model predictions, or
            financial analyses are performed.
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

type ProjectSection = "overview" | "datasets" | "experiments" | "analysis" | "reports";

const projectSections: { id: ProjectSection; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "datasets", label: "Datasets" },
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
}: {
  projects: Project[];
  onCreate: (name: string, description: string) => Promise<boolean>;
  onOpen: (projectId: string) => void;
  loading: boolean;
  error: string | null;
}) {
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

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
  onOpenDatasetExplorer,
}: {
  project: Project;
  onBack: () => void;
  onUpdate: (
    projectId: string,
    changes: { name?: string; description?: string },
  ) => Promise<boolean>;
  onDelete: (projectId: string) => Promise<boolean>;
  onOpenDatasetExplorer: () => void;
}) {
  const [section, setSection] = useState<ProjectSection>("overview");
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(project.name);
  const [description, setDescription] = useState(project.description ?? "");
  const [saving, setSaving] = useState(false);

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
                {item.id === "datasets" ? "Open Dataset Explorer" : "No records"}
              </span>
              <span className="project-area-card__hint">
                {projectSectionCopy[item.id].summary}
              </span>
              <Icon name="arrow" size={16} />
            </button>
          ))}
        </div>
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
      "No calculations or model runs have been performed. Result snapshots and reproducibility records are not connected.",
    summary: "Analysis services are not connected.",
  },
  reports: {
    title: "No project reports",
    detail:
      "Project report storage and export are not available in this preview.",
    summary: "Reports are not available yet.",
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
