import { useEffect, useState, type FormEvent } from "react";
import {
  exportScenarioReport,
  getApiErrorMessage,
  listEngineeringCalculations,
  listProcessScenarios,
  type CalculationRun,
  type ProcessScenario,
  type Project,
} from "./api";

export default function ReportsCenter({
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
  const [runs, setRuns] = useState<CalculationRun[]>([]);
  const [format, setFormat] = useState<"pdf" | "xlsx" | "csv">("pdf");
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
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

  async function download(event: FormEvent) {
    event.preventDefault();
    if (!selectedProjectId || !scenarioId) return;
    setDownloading(true);
    setError(null);
    try {
      const report = await exportScenarioReport(
        selectedProjectId,
        scenarioId,
        format,
      );
      const url = URL.createObjectURL(report.blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = report.filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (downloadError) {
      setError(getApiErrorMessage(downloadError));
    } finally {
      setDownloading(false);
    }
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
        <div className="process-empty-inline">Select a project to generate a report.</div>
      ) : loading ? (
        <div className="process-empty-inline">Loading report inputs…</div>
      ) : scenarios.length === 0 ? (
        <div className="process-empty-inline">No scenarios are available. Reports remain incomplete until a scenario exists.</div>
      ) : (
        <form className="master3-form" onSubmit={download}>
          <div>
            <h3>Traceable engineering report</h3>
            <p>
              Export the selected scenario's persisted calculation runs. No report values are recalculated in the browser.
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
      )}

      {error && <div className="process-error" role="alert">{error}</div>}
      {runs.length === 0 && scenarioId && (
        <div className="process-empty-inline">No calculation runs exist yet. A report will contain an explicit incomplete section.</div>
      )}
      {runs.length > 0 && (
        <div className="master3-results">
          <h3>Included calculation history</h3>
          {runs.map((run) => (
            <article className="engineering-run" key={run.id}>
              <div className="engineering-run__heading">
                <strong>{run.calculation_type.replace(/_/g, " ")}</strong>
                <span className={`process-status ${run.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                  {run.status}
                </span>
              </div>
              <p>Version {run.calculation_version} · Run {run.id}</p>
              {run.missing_inputs.length > 0 && <p>Missing: {run.missing_inputs.join(", ")}</p>}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
