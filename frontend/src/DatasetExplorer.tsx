import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";

import {
  deleteDataset,
  getApiErrorMessage,
  getDatasetPreview,
  listDatasets,
  uploadDataset,
  type Dataset,
  type DatasetPreview,
  type DatasetWorksheetPreview,
  type EngineeringDataInterpretation,
  type Project,
} from "./api";
import EngineeringWorkbookImport from "./EngineeringWorkbookImport";
import ScientificDataPipeline from "./ScientificDataPipeline";

const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;

interface DatasetExplorerProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  onNavigateToProjects: () => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function moduleForWorksheet(sheetName: string): string | null {
  const normalized = sheetName.toLowerCase().replace(/[_&-]+/g, " ");
  if (/plant|flue gas/.test(normalized)) return "Plant & Flue Gas";
  if (/technology|adsorbent|sorbent|material/.test(normalized)) return "Technology & Adsorbent";
  if (/energy|heat balance|utility/.test(normalized)) return "Energy Analysis";
  if (/equipment/.test(normalized)) return "Equipment Design";
  if (/economic|financial|tea/.test(normalized)) return "Economic Analysis";
  if (/environment|emission|carbon/.test(normalized)) return "Environmental Analysis";
  if (/scenario|comparison/.test(normalized)) return "Scenario Comparison";
  return null;
}

function worksheetPreviews(preview: DatasetPreview): DatasetWorksheetPreview[] {
  if (preview.worksheets?.length) return preview.worksheets;
  return [{
    sheet_name: preview.sheet_name ?? "CSV data",
    row_count: preview.row_count,
    column_count: preview.column_count,
    duplicate_row_count: preview.duplicate_row_count,
    columns: preview.columns,
    preview_rows: preview.preview_rows,
    warnings: preview.warnings,
  }];
}

function displayEngineeringValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Unavailable";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function EngineeringDataSummary({
  interpretation,
  filename,
  uploadedAt,
}: {
  interpretation: EngineeringDataInterpretation;
  filename: string;
  uploadedAt: string;
}) {
  const mapped = interpretation.parameters.filter((field) => field.status === "mapped");
  const attention = interpretation.parameters.filter(
    (field) => field.status === "ambiguous" || field.status === "missing",
  );
  const unmapped = interpretation.parameters.filter((field) => field.status === "unmapped");

  return (
    <section className="engineering-data-summary surface-card" aria-labelledby="engineering-data-summary-title">
      <div className="section-kicker">AUTOMATIC ENGINEERING DATA INTAKE</div>
      <h3 id="engineering-data-summary-title">Detected project data</h3>
      <p>
        <strong>{filename}</strong> · uploaded {new Date(uploadedAt).toLocaleString()} ·{" "}
        SHA-256 <code>{interpretation.content_sha256}</code>
      </p>
      {interpretation.status === "failed" ? (
        <div className="project-error" role="alert">
          Automatic interpretation failed. The original file is preserved and its structural
          preview remains available.
        </div>
      ) : (
        <p>
          Values are stored with their original cells and units. Normalized values appear only
          where the unit and basis were explicit and supported; benchmark and research values
          are not silently promoted to plant operating data.
        </p>
      )}
      <div className="dataset-preview__metrics">
        <div><span>Worksheets discovered</span><strong>{interpretation.worksheet_names.length}</strong></div>
        <div><span>Mapped fields</span><strong>{mapped.length}</strong></div>
        <div><span>Needs attention</span><strong>{attention.length}</strong></div>
        <div><span>Unmapped fields</span><strong>{interpretation.unmapped_count}</strong></div>
      </div>
      {interpretation.missing_required_inputs.length > 0 && (
        <div className="engineering-data-missing" role="note">
          <strong>Inputs unavailable for downstream calculations</strong>
          <ul>
            {interpretation.missing_required_inputs.map((field) => <li key={field}>{field}</li>)}
          </ul>
        </div>
      )}
      {interpretation.stream_candidates.length > 0 && (
        <div className="engineering-stream-candidates">
          <h4>Detected stream candidates</h4>
          {interpretation.stream_candidates.map((candidate) => (
            <article className="engineering-stream-candidate" key={`${candidate.worksheet}-${candidate.name}`}>
              <div>
                <strong>{candidate.name}</strong>
                <span>
                  {candidate.industry ?? "Industry unavailable"} · {candidate.composition_basis} basis ·{" "}
                  {candidate.classification}
                </span>
                {candidate.project_record_id && (
                  <small>
                    {candidate.project_record_created
                      ? "Saved as a project gas-stream record."
                      : "Matching project gas-stream record already exists."}
                  </small>
                )}
              </div>
              <span className={`workbook-import-status workbook-import-status--${candidate.status === "ready_for_project_record" || candidate.status === "existing_project_record" ? "mapped" : "unmapped"}`}>
                {candidate.project_record_created
                  ? "Saved"
                  : candidate.status === "existing_project_record"
                    ? "Already saved"
                    : candidate.status === "ready_for_project_record"
                      ? "Ready to save"
                      : "Review required"}
              </span>
              <p>
                {candidate.components.length} component value(s);{" "}
                {candidate.flow.length > 0 ? `${candidate.flow.length} flow value(s)` : "no flow value"}.
                {candidate.absolute_closure_residual !== null
                  ? ` Absolute composition closure residual: ${candidate.absolute_closure_residual.toPrecision(4)}.`
                  : " Composition closure is unavailable."}
              </p>
              {candidate.reasons.length > 0 && (
                <ul>{candidate.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
              )}
            </article>
          ))}
        </div>
      )}
      {interpretation.warnings.map((warning) => (
        <p className="dataset-warning" key={warning}>{warning}</p>
      ))}
      <details className="engineering-data-worksheets">
        <summary>Worksheets, detected tables, and exclusions</summary>
        <ul>
          {interpretation.worksheets.map((worksheet) => (
            <li key={worksheet.sheet_name}>
              <strong>{worksheet.sheet_name}</strong> — {worksheet.role};{" "}
              {worksheet.table_count} detected table(s), {worksheet.parameter_count} field(s)
              {worksheet.excluded ? "; excluded from plant inputs" : ""}
              {worksheet.header_rows.length > 0 && `; header row(s) ${worksheet.header_rows.join(", ")}`}
              {worksheet.merged_ranges.length > 0 && `; merged cells: ${worksheet.merged_ranges.join(", ")}`}
              {worksheet.warnings.length > 0 && `; ${worksheet.warnings.join(" ")}`}
            </li>
          ))}
        </ul>
        {interpretation.excluded_research_row_count > 0 && (
          <p>
            {interpretation.excluded_research_row_count} research/validation rows were retained
            in the original file but excluded from engineering inputs.
          </p>
        )}
      </details>
      <details className="engineering-data-parameters" open>
        <summary>
          Mapped and reviewable parameter provenance ({interpretation.parameters.length})
        </summary>
        <div className="workbook-import-table-wrap">
          <table className="workbook-import-table">
            <thead>
              <tr>
                <th>Parameter</th>
                <th>Reported value / unit</th>
                <th>Normalized</th>
                <th>Status / classification</th>
                <th>Source cell</th>
              </tr>
            </thead>
            <tbody>
              {interpretation.parameters.filter((field) => field.status !== "unmapped").map((field, index) => (
                <tr key={`${field.source.worksheet}-${field.source.cell}-${field.parameter ?? "unmapped"}-${index}`}>
                  <td>
                    <strong>{field.parameter ?? field.label}</strong>
                    {field.parameter && field.label !== field.parameter && <small>{field.label}</small>}
                  </td>
                  <td>
                    {displayEngineeringValue(field.raw_value)}
                    {field.unit && <small>{field.unit}</small>}
                  </td>
                  <td>
                    {field.normalized_value === null
                      ? "Unavailable"
                      : `${field.normalized_value} ${field.normalized_unit ?? ""}`}
                    {field.alternatives.length > 0 && (
                      <small>{field.alternatives.map((item) => `${item.value} (${item.basis})`).join("; ")}</small>
                    )}
                  </td>
                  <td>
                    <span className={`workbook-import-status workbook-import-status--${field.status === "mapped" ? "mapped" : "invalid"}`}>
                      {field.status}
                    </span>
                    <small>{field.classification} · confidence {(field.confidence * 100).toFixed(0)}%</small>
                    {field.issue && <small>{field.issue}</small>}
                    {field.assumptions.map((assumption) => <small key={assumption}>Assumption: {assumption}</small>)}
                  </td>
                  <td>
                    <small>{field.source.worksheet}!{field.source.cell}</small>
                    {field.source_reference && <small>Reference: {field.source_reference}</small>}
                    {field.basis && <small>Basis/context: {field.basis}</small>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {unmapped.length > 0 && (
        <details className="engineering-data-unmapped">
          <summary>Unmapped source fields ({unmapped.length})</summary>
          <ul>
            {unmapped.map((field, index) => (
              <li key={`${field.source.worksheet}-${field.source.cell}-${index}`}>
                {field.label}: {displayEngineeringValue(field.raw_value)} — {field.source.worksheet}!{field.source.cell}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

export default function DatasetExplorer({
  projects,
  selectedProjectId,
  onSelectProject,
  onUnsavedChangesChange,
  onNavigateToProjects,
}: DatasetExplorerProps) {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [pipelineDirty, setPipelineDirty] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [preview, setPreview] = useState<DatasetPreview | null>(null);
  const [previewDatasetId, setPreviewDatasetId] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const previewRequestId = useRef(0);

  useEffect(() => {
    if (projects.length === 0) {
      if (selectedProjectId !== null) onSelectProject(null);
      return;
    }
    if (!selectedProjectId || !projects.some((project) => project.id === selectedProjectId)) {
      onSelectProject(projects[0].id);
    }
  }, [onSelectProject, projects, selectedProjectId]);

  useEffect(() => {
    if (!selectedProjectId || !projects.some((project) => project.id === selectedProjectId)) {
      setDatasets([]);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setPreview(null);
    setPreviewDatasetId(null);
    void listDatasets(selectedProjectId)
      .then((result) => {
        if (active) setDatasets(result);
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
  }, [projects, selectedProjectId]);

  async function openPreview(datasetId: string) {
    const requestId = ++previewRequestId.current;
    setPreviewDatasetId(datasetId);
    setPreview(null);
    setPreviewError(null);
    setPreviewLoading(true);
    try {
      const result = await getDatasetPreview(datasetId);
      if (requestId === previewRequestId.current) setPreview(result);
    } catch (requestError) {
      if (requestId === previewRequestId.current) {
        setPreviewError(getApiErrorMessage(requestError));
      }
    } finally {
      if (requestId === previewRequestId.current) setPreviewLoading(false);
    }
  }

  async function handleUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;
    if (!selectedProjectId) {
      setError("Select a project before uploading a dataset.");
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setError("The selected file exceeds the 50 MiB upload limit.");
      return;
    }

    setError(null);
    setUploading(true);
    setUploadProgress(0);
    try {
      const uploaded = await uploadDataset(
        selectedProjectId,
        file,
        setUploadProgress,
      );
      setDatasets((current) => [
        uploaded,
        ...current.filter((dataset) => dataset.id !== uploaded.id),
      ]);
      await openPreview(uploaded.id);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setUploading(false);
      setUploadProgress(null);
    }
  }

  async function handleDelete(dataset: Dataset) {
    if (
      !window.confirm(
        `Delete "${dataset.original_filename}" and its stored file? This cannot be undone.`,
      )
    ) {
      return;
    }
    setError(null);
    setDeletingId(dataset.id);
    try {
      await deleteDataset(dataset.id);
      setDatasets((current) => current.filter((item) => item.id !== dataset.id));
      if (previewDatasetId === dataset.id) {
        previewRequestId.current += 1;
        setPreviewDatasetId(null);
        setPreview(null);
        setPreviewError(null);
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setDeletingId(null);
    }
  }

  function changeProject(projectId: string) {
    const nextProjectId = projectId || null;
    if (
      nextProjectId !== selectedProjectId &&
      pipelineDirty &&
      !window.confirm("You have unsaved dataset inputs. Switch projects and discard them?")
    ) {
      return;
    }
    if (nextProjectId !== selectedProjectId) {
      if (previewDatasetId) {
        onUnsavedChangesChange(`dataset-mapping:${previewDatasetId}`, false);
      }
      setPipelineDirty(false);
    }
    onSelectProject(nextProjectId);
    setPreviewDatasetId(null);
    setPreview(null);
    setPreviewError(null);
  }

  const reportPipelineUnsavedChanges = useCallback(
    (source: string, dirty: boolean) => {
      if (source.startsWith("dataset-mapping:")) setPipelineDirty(dirty);
      onUnsavedChangesChange(source, dirty);
    },
    [onUnsavedChangesChange],
  );

  const selectedProject = projects.find((project) => project.id === selectedProjectId);
  const selectedDataset = datasets.find((dataset) => dataset.id === previewDatasetId) ?? null;
  const sheets = preview ? worksheetPreviews(preview) : [];
  const readSheetCount = sheets.filter((sheet) => sheet.column_count > 0).length;

  return (
    <section className="dataset-explorer" aria-busy={loading || uploading}>
      <div className="dataset-notice" role="note">
        <strong>Automatic intake preserves the original upload.</strong>
        <span>
          CARBONWISE discovers supported engineering fields and records provenance. Extraction is
          not independent scientific verification, and missing or ambiguous values are not filled.
        </span>
      </div>

      <div className="dataset-toolbar surface-card">
          <div className="dataset-toolbar__copy">
          <div className="section-kicker">PROJECT DATA</div>
          <h2>Project datasets</h2>
          <p>Upload a CSV, Excel workbook, or JSON dataset once to discover project data and source provenance.</p>
        </div>
        <div className="dataset-toolbar__controls">
          <label className="dataset-project-select">
            <span>Project</span>
            <select
              aria-label="Select project"
              value={selectedProjectId ?? ""}
              onChange={(event) => changeProject(event.target.value)}
              disabled={projects.length === 0 || uploading}
            >
              {projects.length === 0 && <option value="">No projects available</option>}
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </label>
          <label className={`button button--primary dataset-upload-button${uploading ? " is-disabled" : ""}`}>
            {uploading ? "Uploading…" : "Upload dataset"}
            <input
              type="file"
              accept=".csv,.xlsx,.json,text/csv,application/json,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              onChange={(event) => void handleUpload(event)}
              disabled={!selectedProjectId || uploading}
              aria-label="Upload CSV, XLSX, or JSON dataset"
            />
          </label>
        </div>
        {uploading && (
          <div className="dataset-upload-progress" role="status">
            <span
              className="dataset-upload-progress__bar"
              style={{ width: `${uploadProgress ?? 5}%` }}
            />
            <span>
              {uploadProgress === null ? "Uploading file…" : `Uploading ${uploadProgress}%`}
            </span>
          </div>
        )}
      </div>

      {error && (
        <div className="project-error" role="alert">
          <strong>Dataset request failed.</strong> {error}
        </div>
      )}

      {projects.length === 0 ? (
        <div className="dataset-empty surface-card">
          <span className="dataset-empty__symbol" aria-hidden="true">01</span>
          <h3>Create a project to begin</h3>
          <p>Datasets belong to one of your private projects.</p>
          <button className="button button--quiet" type="button" onClick={onNavigateToProjects}>
            Go to My Projects
          </button>
        </div>
      ) : (
        <>
          <div className="dataset-content">
            <div className="dataset-list-panel surface-card">
            <div className="dataset-list-heading">
              <div>
                <div className="section-kicker">FILES</div>
                <h3>{selectedProject?.name ?? "Selected project"}</h3>
              </div>
              <span className="dataset-count">{datasets.length} {datasets.length === 1 ? "FILE" : "FILES"}</span>
            </div>

            {loading ? (
              <div className="dataset-list-empty" role="status">
                Loading project datasets…
              </div>
            ) : datasets.length === 0 ? (
              <div className="dataset-list-empty">
                <span className="dataset-empty__symbol" aria-hidden="true">CSV</span>
                <h4>No datasets uploaded</h4>
                <p>Choose a CSV or XLSX file to add it to this project.</p>
              </div>
            ) : (
              <div className="dataset-list">
                {datasets.map((dataset) => (
                  <article
                    className={`dataset-card${previewDatasetId === dataset.id ? " dataset-card--active" : ""}`}
                    key={dataset.id}
                  >
                    <button
                      className="dataset-card__open"
                      type="button"
                      onClick={() => void openPreview(dataset.id)}
                      aria-label={`Preview ${dataset.original_filename}`}
                    >
                      <span className="dataset-file-mark">{dataset.file_format.toUpperCase()}</span>
                      <span className="dataset-card__body">
                        <strong title={dataset.original_filename}>{dataset.original_filename}</strong>
                        <span>
                          {dataset.row_count.toLocaleString()} rows · {dataset.column_count} columns
                        </span>
                        <small>{new Date(dataset.uploaded_at).toLocaleString()} · {formatBytes(dataset.file_size)}</small>
                      </span>
                      <span
                        className={`dataset-status${dataset.validation_status === "needs_review" ? " dataset-status--review" : ""}`}
                      >
                        {dataset.validation_status === "needs_review" ? "Review structure" : "Structure parsed"}
                      </span>
                    </button>
                    <button
                      className="dataset-delete"
                      type="button"
                      onClick={() => void handleDelete(dataset)}
                      disabled={deletingId === dataset.id}
                      aria-label={`Delete ${dataset.original_filename}`}
                    >
                      {deletingId === dataset.id ? "Deleting…" : "Delete"}
                    </button>
                  </article>
                ))}
              </div>
            )}
            </div>

            <div className="dataset-preview-panel surface-card">
            <div className="dataset-list-heading">
              <div>
                <div className="section-kicker">STRUCTURE PREVIEW</div>
                <h3>{preview ? `${sheets.length} worksheet${sheets.length === 1 ? "" : "s"} read` : "Dataset preview"}</h3>
              </div>
              {preview && <span className="dataset-count">{preview.row_count.toLocaleString()} ROWS</span>}
            </div>

            {!previewDatasetId ? (
              <div className="dataset-preview-empty">
                <span className="dataset-preview-empty__mark" aria-hidden="true">↗</span>
                <h4>Select a file to inspect</h4>
                <p>Structural details and a small sample appear here. Uploaded content is not changed.</p>
              </div>
            ) : previewLoading ? (
              <div className="dataset-preview-empty" role="status">Loading structural preview…</div>
            ) : previewError ? (
              <div className="project-error" role="alert">{previewError}</div>
            ) : preview ? (
              <div className="dataset-preview">
                <div className="dataset-preview__metrics">
                  <div><span>Worksheets read</span><strong>{readSheetCount} / {sheets.length}</strong></div>
                  <div><span>Rows across workbook</span><strong>{preview.row_count.toLocaleString()}</strong></div>
                  <div><span>Columns across workbook</span><strong>{preview.column_count}</strong></div>
                </div>
                {sheets.map((sheet, sheetIndex) => (
                  <details className="dataset-worksheet" key={sheet.sheet_name} open={sheetIndex === 0}>
                    <summary className="dataset-worksheet__summary">
                      <div>
                        <h4>{sheet.sheet_name}</h4>
                        <small>
                          {moduleForWorksheet(sheet.sheet_name) ?? "General workbook sheet"}
                        </small>
                      </div>
                      <span className="dataset-count">
                        {sheet.row_count.toLocaleString()} ROWS · {sheet.column_count} COLUMNS
                      </span>
                    </summary>
                    <div className="dataset-worksheet__body">
                      {sheet.warnings.map((warning) => (
                        <p className="dataset-warning" key={warning}>{warning}</p>
                      ))}
                      <div className="dataset-column-list">
                        <h5>Column structure</h5>
                        {sheet.columns.map((column, index) => (
                          <div className="dataset-column-row" key={`${index}-${column.name}`}>
                            <span className="dataset-column-row__index">{String(index + 1).padStart(2, "0")}</span>
                            <strong title={column.name}>{column.name || "(blank header)"}</strong>
                            <span>{column.detected_type}</span>
                            <small>{column.missing_count.toLocaleString()} missing</small>
                          </div>
                        ))}
                      </div>
                      {sheet.preview_rows.length > 0 && (
                        <div className="dataset-sample">
                          <h5>Sample rows</h5>
                          <div className="dataset-table-wrap">
                            <table>
                              <thead>
                                <tr>
                                  {sheet.columns.map((column, index) => (
                                    <th key={`${index}-${column.name}`}>{column.name || "(blank)"}</th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody>
                                {sheet.preview_rows.map((row, rowIndex) => (
                                  <tr key={rowIndex}>
                                    {row.map((value, columnIndex) => (
                                      <td key={columnIndex}>{value === null || value === "" ? "—" : String(value)}</td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}
                    </div>
                  </details>
                ))}
              </div>
            ) : null}
            </div>
          </div>
          {preview?.engineering_interpretation && selectedDataset && (
            <EngineeringDataSummary
              interpretation={preview.engineering_interpretation}
              filename={selectedDataset.original_filename}
              uploadedAt={selectedDataset.uploaded_at}
            />
          )}
          {selectedDataset && !preview?.engineering_interpretation && !previewLoading && (
            <p className="dataset-warning">
              This upload predates automatic engineering interpretation. Its original file and
              structural preview are preserved.
            </p>
          )}
          {selectedProjectId && selectedDataset && preview && !previewLoading && (
            <>
              {selectedDataset.file_format === "xlsx" && (
                <EngineeringWorkbookImport
                  key={`engineering-import:${selectedDataset.id}`}
                  projectId={selectedProjectId}
                  dataset={selectedDataset}
                />
              )}
              <details className="dataset-advanced-settings">
                <summary>Advanced Settings (Custom Column Mapping &amp; Pipeline)</summary>
                <ScientificDataPipeline
                  key={selectedDataset.id}
                  projectId={selectedProjectId}
                  dataset={selectedDataset}
                  preview={preview}
                  onUnsavedChangesChange={reportPipelineUnsavedChanges}
                />
              </details>
            </>
          )}
        </>
      )}
    </section>
  );
}
