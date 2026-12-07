import { useEffect, useState, type FormEvent } from "react";
import {
  emailScenarioReport,
  triggerBlobDownload,
  exportScenarioReport,
  getApiErrorMessage,
  listEngineeringCalculations,
  listProcessScenarios,
  runProjectWorkflow,
  type CalculationRun,
  type ProcessScenario,
  type Project,
} from "./api";
import FinalProjectPresentation from "./FinalProjectPresentation";

export default function ReportsCenter({
  projects,
  selectedProjectId,
  onSelectProject,
  activeScenarioId,
  onSelectActiveScenario,
}: {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
}) {
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [scenarioId, setScenarioId] = useState("");
  const [runs, setRuns] = useState<CalculationRun[]>([]);
  const [format, setFormat] = useState<"pdf" | "xlsx" | "csv">("pdf");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [emailing, setEmailing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [presenting, setPresenting] = useState(false);
  const [runningPipeline, setRunningPipeline] = useState(false);

  useEffect(() => {
    if (!selectedProjectId) {
      setScenarios([]);
      setScenarioId("");
      setRuns([]);
      setSuccess(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    listProcessScenarios(selectedProjectId)
      .then((rows) => {
        if (!active) return;
        setScenarios(rows);
        setScenarioId((current) =>
          rows.some((row) => row.id === current) ? current : rows[0]?.id ?? "",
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
    if (!selectedProjectId || !activeScenarioId) return;
    if (scenarios.some((scenario) => scenario.id === activeScenarioId)) {
      setScenarioId(activeScenarioId);
    }
  }, [activeScenarioId, scenarios, selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId || !scenarioId) {
      setRuns([]);
      return;
    }
    let active = true;
    setRuns([]);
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

  async function download(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !scenarioId) return;
    setDownloading(true);
    setError(null);
    setSuccess(null);
    try {
      const report = await exportScenarioReport(
        selectedProjectId,
        scenarioId,
        format,
      );
      triggerBlobDownload(report.blob, report.filename);
    } catch (downloadError) {
      setError(getApiErrorMessage(downloadError));
    } finally {
      setDownloading(false);
    }
  }

  async function emailReport(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !scenarioId) return;
    setEmailing(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await emailScenarioReport(
        selectedProjectId,
        scenarioId,
        recipientEmail,
      );
      setSuccess(result.message);
    } catch (emailError) {
      setError(getApiErrorMessage(emailError));
    } finally {
      setEmailing(false);
    }
  }

  async function runPipelineForReports() {
    if (!selectedProjectId || !scenarioId) return;
    setRunningPipeline(true);
    setError(null);
    setSuccess(null);
    try {
      await runProjectWorkflow(selectedProjectId, scenarioId);
      setRuns(await listEngineeringCalculations(selectedProjectId, scenarioId));
      setSuccess("Engineering calculation pipeline completed and persisted for this scenario.");
    } catch (pipelineError) {
      setError(getApiErrorMessage(pipelineError));
    } finally {
      setRunningPipeline(false);
    }
  }

  async function downloadPdfReport() {
    if (!selectedProjectId || !scenarioId) return;
    setDownloading(true);
    setError(null);
    setSuccess(null);
    try {
      const report = await exportScenarioReport(selectedProjectId, scenarioId, "pdf");
      triggerBlobDownload(report.blob, report.filename);
    } catch (downloadError) {
      setError(getApiErrorMessage(downloadError));
    } finally {
      setDownloading(false);
    }
  }

  const selectedProject = projects.find((project) => project.id === selectedProjectId);
  const selectedScenario = scenarios.find((scenario) => scenario.id === scenarioId);
  if (presenting && selectedProject && selectedScenario) {
    return (
      <FinalProjectPresentation
        project={selectedProject}
        scenario={selectedScenario}
        scenarios={scenarios}
        calculationRuns={runs}
        onClose={() => setPresenting(false)}
      />
    );
  }

  const readyCount = runs.filter((run) => run.status === "ready" && run.missing_inputs.length === 0).length;
  const warningCount = runs.filter((run) => {
    const statusText = String(run.status);
    return statusText === "preliminary" || statusText === "out_of_domain" || (run.status === "ready" && run.missing_inputs.length > 0);
  }).length;
  const blockedCount = runs.filter((run) => run.status === "blocked").length;

  return (
    <section className="master3-page cw-reports-page">
      <div className="master3-toolbar cw-reports-toolbar">
        <label className="process-field">
          <span>Project</span>
          <select value={selectedProjectId ?? ""} onChange={(event) => onSelectProject(event.target.value || null)}>
            <option value="">Select project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>{project.name}</option>
            ))}
          </select>
        </label>
        <label className="process-field">
          <span>Scenario</span>
          <select
            value={scenarioId}
            onChange={(event) => {
              const nextScenarioId = event.target.value;
              setScenarioId(nextScenarioId);
              if (selectedProjectId) {
                onSelectActiveScenario(selectedProjectId, nextScenarioId || null);
              }
            }}
          >
            <option value="">Select scenario</option>
            {scenarios.map((scenario) => (
              <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
            ))}
          </select>
        </label>
      </div>

      {selectedProject && selectedScenario && (
        <div className="demo-hero cw-reports-hero" aria-label="Final project deliverables">
          <div>
            <div className="demo-hero__kicker">
              EXECUTIVE DELIVERABLES · {selectedProject.name.toUpperCase()}
            </div>
            <h2>{selectedScenario.name} — Engineering Report &amp; Presentation</h2>
            <p>
              Export verified calculation runs into traceable PDF, Excel, and CSV deliverables, or launch the interactive board-ready project presentation.
            </p>
            <div className="cw-hero-actions">
              <button
                className="demo-button"
                type="button"
                onClick={() => setPresenting(true)}
              >
                Present Project →
              </button>
              <button
                className="demo-button demo-button--secondary"
                type="button"
                onClick={() => void downloadPdfReport()}
                disabled={downloading}
              >
                {downloading ? "Generating PDF…" : "Download PDF Report"}
              </button>
            </div>
          </div>
          <div className="cw-reports-readiness">
            <article className="cw-readiness-stat">
              <span>INCLUDED RUNS</span>
              <strong>{loading ? "…" : runs.length}</strong>
              <small>Persisted modules</small>
            </article>
            <article className="cw-readiness-stat cw-readiness-stat--ok">
              <span>READY</span>
              <strong>{loading ? "…" : readyCount}</strong>
              <small>Verified outputs</small>
            </article>
            <article className="cw-readiness-stat cw-readiness-stat--warn">
              <span>SCREENING / DOMAIN</span>
              <strong>{loading ? "…" : warningCount}</strong>
              <small>Advisory flags</small>
            </article>
            <article className="cw-readiness-stat cw-readiness-stat--muted">
              <span>MISSING INPUTS</span>
              <strong>{loading ? "…" : blockedCount}</strong>
              <small>Disclosed gaps</small>
            </article>
          </div>
        </div>
      )}

      {!selectedProjectId ? (
        <div className="process-empty-inline">Select a project to generate a report.</div>
      ) : loading ? (
        <div className="process-empty-inline">Loading report inputs…</div>
      ) : scenarios.length === 0 ? (
        <div className="process-empty-inline">No scenarios are available. Reports remain incomplete until a scenario exists.</div>
      ) : (
        <div className="demo-grid demo-grid--two cw-reports-actions-grid">
          <form className="master3-form cw-report-card" onSubmit={download}>
            <div>
              <div className="section-kicker">EXPORT PACKAGE</div>
              <h3>Traceable engineering report</h3>
              <p>
                Export the selected scenario&apos;s persisted calculation runs. No report values are recalculated in the browser.
              </p>
              <label className="process-field">
                <span>Export format</span>
                <select value={format} onChange={(event) => setFormat(event.target.value as "pdf" | "xlsx" | "csv")}>
                  <option value="pdf">PDF</option>
                  <option value="xlsx">Excel workbook</option>
                  <option value="csv">CSV</option>
                </select>
              </label>
            </div>
            <button className="button button--primary" type="submit" disabled={!scenarioId || downloading}>
              {downloading ? "Generating…" : `Export ${format.toUpperCase()}`}
            </button>
          </form>
          <form className="master3-form cw-report-card" onSubmit={emailReport}>
            <div>
              <div className="section-kicker">SHARE DELIVERABLE</div>
              <h3>Email report</h3>
              <p>Send the selected scenario&apos;s PDF and Excel reports using Resend Test Mode. Use a documented test inbox, such as delivered@resend.dev.</p>
              <label className="process-field">
                <span>Recipient email</span>
                <input
                  type="email"
                  value={recipientEmail}
                  onChange={(event) => setRecipientEmail(event.target.value)}
                  placeholder="delivered@resend.dev"
                  required
                />
              </label>
            </div>
            <button className="button button--primary" type="submit" disabled={!scenarioId || emailing}>
              {emailing ? "Sending…" : "Email Report"}
            </button>
          </form>
        </div>
      )}

      {error && <div className="process-error" role="alert">{error}</div>}
      {success && <div className="process-alert process-alert--notice" role="status">{success}</div>}
      {runs.length === 0 && scenarioId && !loading && (
        <div className="process-empty-inline">
          <span>No calculation runs exist yet. Execute the pipeline so persisted runs populate the report.</span>
          <button
            className="button button--primary"
            type="button"
            disabled={runningPipeline}
            onClick={() => void runPipelineForReports()}
            style={{ marginLeft: "0.75rem" }}
          >
            {runningPipeline ? "Calculating…" : "Run Engineering Pipeline"}
          </button>
        </div>
      )}
      {runs.length > 0 && (
        <section className="demo-section cw-reports-preview">
          <div className="demo-section__heading">
            <div>
              <h2>Included calculation history &amp; audit trail</h2>
              <p>Persisted module runs bundled into the PDF, Excel workbook, and presentation deliverables.</p>
            </div>
            <span className="dataset-count">{runs.length} PERSISTED RUNS</span>
          </div>
          <div className="demo-table-wrap">
            <table className="demo-table">
              <thead>
                <tr>
                  <th>Engineering module</th>
                  <th>Status</th>
                  <th>Version</th>
                  <th>Missing inputs / Notes</th>
                  <th>Run identifier</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id}>
                    <td><strong>{run.calculation_type.replace(/_/g, " ")}</strong></td>
                    <td>
                      <span className={`process-status ${run.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                        {run.status.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td>{run.calculation_version}</td>
                    <td>{run.missing_inputs.length > 0 ? run.missing_inputs.join(", ") : "Complete input basis"}</td>
                    <td><code>{run.id.slice(0, 12)}…</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </section>
  );
}
