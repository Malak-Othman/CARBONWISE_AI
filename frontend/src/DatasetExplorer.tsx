import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";

import {
  deleteDataset,
  getApiErrorMessage,
  getDatasetPreview,
  listDatasets,
  uploadDataset,
  type Dataset,
  type DatasetPreview,
  type Project,
} from "./api";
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

  return (
    <section className="dataset-explorer" aria-busy={loading || uploading}>
      <div className="dataset-notice" role="note">
        <strong>Structural inspection only.</strong>
        <span>
          Uploads are preserved unchanged. Column types and file structure are not
          scientific verification, cleaning, unit conversion, or model results.
        </span>
      </div>

      <div className="dataset-toolbar surface-card">
        <div className="dataset-toolbar__copy">
          <div className="section-kicker">PROJECT DATA</div>
          <h2>Project datasets</h2>
          <p>Inspect project-owned CSV and Excel files without changing their contents.</p>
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
              accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              onChange={(event) => void handleUpload(event)}
              disabled={!selectedProjectId || uploading}
              aria-label="Upload CSV or XLSX dataset"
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
                <h3>{preview?.sheet_name ? `${preview.sheet_name} worksheet` : "Dataset preview"}</h3>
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
                  <div><span>Columns</span><strong>{preview.column_count}</strong></div>
                  <div><span>Duplicate rows</span><strong>{preview.duplicate_row_count.toLocaleString()}</strong></div>
                  <div><span>Sampled rows</span><strong>{preview.preview_rows.length}</strong></div>
                </div>
                {preview.warnings.map((warning) => (
                  <p className="dataset-warning" key={warning}>{warning}</p>
                ))}
                <div className="dataset-column-list">
                  <h4>Column structure</h4>
                  {preview.columns.map((column, index) => (
                    <div className="dataset-column-row" key={`${index}-${column.name}`}>
                      <span className="dataset-column-row__index">{String(index + 1).padStart(2, "0")}</span>
                      <strong title={column.name}>{column.name || "(blank header)"}</strong>
                      <span>{column.detected_type}</span>
                      <small>{column.missing_count.toLocaleString()} missing</small>
                    </div>
                  ))}
                </div>
                {preview.preview_rows.length > 0 && (
                  <div className="dataset-sample">
                    <h4>Sample rows</h4>
                    <div className="dataset-table-wrap">
                      <table>
                        <thead>
                          <tr>
                            {preview.columns.map((column, index) => (
                              <th key={`${index}-${column.name}`}>{column.name || "(blank)"}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {preview.preview_rows.map((row, rowIndex) => (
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
            ) : null}
            </div>
          </div>
          {selectedProjectId && selectedDataset && preview && !previewLoading && (
            <ScientificDataPipeline
              key={selectedDataset.id}
              projectId={selectedProjectId}
              dataset={selectedDataset}
              preview={preview}
              onUnsavedChangesChange={reportPipelineUnsavedChanges}
            />
          )}
        </>
      )}
    </section>
  );
}
