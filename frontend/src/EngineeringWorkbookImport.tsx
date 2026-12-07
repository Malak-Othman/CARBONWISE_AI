import { useEffect, useState } from "react";

import {
  applyEngineeringWorkbookImport,
  getApiErrorMessage,
  getEngineeringWorkbookImportPreview,
  runProjectWorkflow,
  type Dataset,
  type EngineeringWorkbookImportPreview,
  type EngineeringWorkbookImportResult,
  type ProjectWorkflowStatus,
} from "./api";

function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Unavailable";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function statusLabel(status: EngineeringWorkbookImportPreview["worksheets"][number]["fields"][number]["status"]): string {
  if (status === "mapped") return "Mapped";
  if (status === "unmapped") return "Unmapped";
  if (status === "missing") return "Missing";
  return "Invalid";
}

export default function EngineeringWorkbookImport({
  projectId,
  dataset,
}: {
  projectId: string;
  dataset: Dataset;
}) {
  const [preview, setPreview] = useState<EngineeringWorkbookImportPreview | null>(null);
  const [result, setResult] = useState<EngineeringWorkbookImportResult | null>(null);
  const [workflowStatus, setWorkflowStatus] = useState<ProjectWorkflowStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState(false);
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setPreview(null);
    setResult(null);
    setWorkflowStatus(null);
    setConfirmed(false);
    setError(null);
    void getEngineeringWorkbookImportPreview(dataset.id)
      .then((response) => {
        if (active) setPreview(response);
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [dataset.id]);

  async function applyImport() {
    if (!preview || !confirmed || applying) return;
    setApplying(true);
    setError(null);
    try {
      const imported = await applyEngineeringWorkbookImport(
        projectId,
        dataset.id,
        preview.content_sha256,
      );
      setResult(imported);
      setRunningPipeline(true);
      try {
        const wf = await runProjectWorkflow(projectId, imported.scenarios[0]?.id ?? null);
        setWorkflowStatus(wf);
      } finally {
        setRunningPipeline(false);
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setApplying(false);
    }
  }

  async function rerunPipeline() {
    if (!result || runningPipeline) return;
    setRunningPipeline(true);
    setError(null);
    try {
      const wf = await runProjectWorkflow(projectId, result.scenarios[0]?.id ?? null);
      setWorkflowStatus(wf);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setRunningPipeline(false);
    }
  }

  const mappedFieldCount = preview?.worksheets.reduce(
    (total, worksheet) =>
      total + worksheet.fields.filter((field) => field.status === "mapped").length,
    0,
  ) ?? 0;

  return (
    <section className="workbook-import-panel surface-card" aria-labelledby="workbook-import-title">
      <div className="section-kicker">ENGINEERING INPUT IMPORT</div>
      <h3 id="workbook-import-title">Review module mapping before import</h3>
      {loading ? (
        <p role="status">Reading all worksheets and checking field mappings…</p>
      ) : error && !preview ? (
        <div className="project-error" role="alert">{error}</div>
      ) : preview ? (
        <>
          <p>
            <strong>{preview.workbook_name}</strong> · {preview.worksheets_read} of{" "}
            {preview.worksheet_count} worksheets read. Import creates new draft records and
            never replaces existing project inputs.
          </p>
          <div className="dataset-preview__metrics workbook-import-metrics">
            <div><span>Recognized fields</span><strong>{preview.recognized_field_count}</strong></div>
            <div><span>Unmapped fields</span><strong>{preview.unmapped_field_count}</strong></div>
            <div><span>Missing values</span><strong>{preview.missing_value_count}</strong></div>
            <div><span>Invalid values</span><strong>{preview.invalid_value_count}</strong></div>
          </div>
          {preview.warnings.map((warning) => (
            <p className="dataset-warning" key={warning}>{warning}</p>
          ))}
          {preview.calculation_notes.map((note) => (
            <p className="dataset-warning" key={note}>{note}</p>
          ))}
          <div className="workbook-import-worksheets">
            {preview.worksheets.map((worksheet) => (
              <details className="workbook-import-sheet" key={worksheet.sheet_name} open>
                <summary>
                  <strong>{worksheet.sheet_name}</strong>
                  <span>{worksheet.module} · {worksheet.row_count} rows · {worksheet.field_count} fields</span>
                </summary>
                {worksheet.fields.length === 0 ? (
                  <p className="pipeline-empty">No data rows were found.</p>
                ) : (
                  <div className="workbook-import-table-wrap">
                    <table className="workbook-import-table">
                      <thead>
                        <tr>
                          <th>Field</th>
                          <th>Imported value</th>
                          <th>Unit</th>
                          <th>Destination / status</th>
                          <th>Source and classification</th>
                        </tr>
                      </thead>
                      <tbody>
                        {worksheet.fields.map((field) => (
                          <tr key={`${worksheet.sheet_name}-${field.row_number}-${field.input_label}`}>
                            <td>
                              <strong>{field.input_label || `Row ${field.row_number}`}</strong>
                              {field.data_status && <small>{field.data_status}</small>}
                            </td>
                            <td>{displayValue(field.value)}</td>
                            <td>{displayValue(field.unit)}</td>
                            <td>
                              <span className={`workbook-import-status workbook-import-status--${field.status}`}>
                                {statusLabel(field.status)}
                              </span>
                              {field.target_field && <code>{field.target_field}</code>}
                              {field.conversion_note && <small>{field.conversion_note}</small>}
                              {field.issue && <small>{field.issue}</small>}
                            </td>
                            <td>
                              <small>
                                {worksheet.sheet_name}, row {field.row_number}
                                {field.source_column ? `, ${field.source_column}` : ""}
                              </small>
                              {field.source_basis !== null && field.source_basis !== undefined && field.source_basis !== "" && (
                                <small>Basis: {displayValue(field.source_basis)}</small>
                              )}
                              {field.source_reference !== null && field.source_reference !== undefined && field.source_reference !== "" && (
                                <small>Reference: {displayValue(field.source_reference)}</small>
                              )}
                              <small>
                                {field.data_classification ?? "unverified_benchmark"} ·{" "}
                                {field.verification_status ?? "unverified"}
                              </small>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </details>
            ))}
          </div>
          <div className="workbook-import-notes">
            <strong>Calculation compatibility</strong>
            <ul>
              <li>Flue-gas flow and volume composition cannot be converted to the calculator’s mass basis without the workbook’s missing normal-volume reference conditions.</li>
              <li>Specific energy values per tonne captured are retained, but are not substituted for the hourly energy duties required by the existing calculator.</li>
              <li>Aggregate economic values and environmental factors remain visible with their source units; missing cost breakdowns and provenance are not inferred.</li>
              <li>Illustrative and assumed values remain explicitly classified as assumptions, not validated engineering results.</li>
            </ul>
          </div>
          {error && <div className="project-error" role="alert">{error}</div>}
          {result ? (
            <div className="workbook-import-success" role="status">
              <strong>{result.already_imported ? "This workbook was already imported." : "Workbook imported."}</strong>
              <span>
                Created or found {result.scenarios.length} separate draft scenarios:{" "}
                {result.scenarios.map((scenario) => scenario.name).join(", ")}.
              </span>
              <small>
                Project data summary: {mappedFieldCount} fields mapped and{" "}
                {preview.unmapped_field_count + preview.missing_value_count + preview.invalid_value_count}{" "}
                fields need attention. {preview.recognized_field_count} fields were recognized;
                values, units, source columns, references, and classifications are listed above.
              </small>
              <small>
                Required information is validated when a calculation runs. Missing or unsupported
                inputs are reported by that run and are not filled from benchmark values.
              </small>
              <small>Open Overview, Process Designer, Carbon Impact, Investment Center, or Reports Center to inspect the calculated results.</small>
              {workflowStatus && (
                <div className="workbook-import-notes">
                  <strong>
                    Pipeline status: {workflowStatus.status.replace(/_/g, " ")}
                  </strong>
                  <span>
                    Stages completed:{" "}
                    {workflowStatus.stages.filter((s) => s.status.startsWith("completed") || s.status === "ready").length}
                    {" / "}
                    {workflowStatus.stages.length}
                  </span>
                  {workflowStatus.blocking_reasons.length > 0 && (
                    <small>Blocked: {workflowStatus.blocking_reasons.join(" · ")}</small>
                  )}
                </div>
              )}
              <button
                className="button button--secondary"
                type="button"
                disabled={runningPipeline}
                onClick={() => void rerunPipeline()}
              >
                {runningPipeline ? "Running pipeline…" : "Re-run Engineering Pipeline"}
              </button>
              {result.calculation_notes.map((note) => <small key={note}>{note}</small>)}
            </div>
          ) : (
            <div className="workbook-import-confirm">
              <label>
                <input
                  type="checkbox"
                  checked={confirmed}
                  onChange={(event) => setConfirmed(event.target.checked)}
                  disabled={applying}
                />
                <span>
                  I reviewed the mapping. Imported values retain their workbook units and
                  assumptions; unsupported calculation inputs will remain unavailable.
                </span>
              </label>
              <button
                className="button button--primary"
                type="button"
                disabled={!confirmed || applying || runningPipeline || preview.worksheet_count === 0}
                onClick={() => void applyImport()}
              >
                {applying || runningPipeline ? "Importing & calculating…" : "Import & Run Engineering Pipeline"}
              </button>
            </div>
          )}
        </>
      ) : null}
    </section>
  );
}
