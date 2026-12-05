import { useEffect, useState, type FormEvent } from "react";

import {
  createProcessingVersion,
  getApiErrorMessage,
  getDatasetLineage,
  getDatasetValidationReport,
  type ColumnMapping,
  type DataClassification,
  type Dataset,
  type DatasetPreview,
  type DatasetValidationReport,
  type ExpectedColumnType,
  type MappedColumnRole,
  type ProcessedDataset,
} from "./api";

interface ScientificDataPipelineProps {
  projectId: string;
  dataset: Dataset;
  preview: DatasetPreview;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
}

interface MappingDraft {
  sourceColumnIndex: string;
  meaningLabel: string;
  role: "" | MappedColumnRole;
  expectedType: "" | ExpectedColumnType;
  classification: "" | DataClassification;
  unit: string;
  unitSource: string;
  sourceReference: string;
}

interface DatasetLineage {
  dataset_id: string;
  project_id: string;
  source_filename: string;
  source_sha256: string;
  uploaded_at: string;
  versions: ProcessedDataset[];
}

const classificationLabels: Record<DataClassification, string> = {
  experimental_observation: "Experimental observation",
  literature_value: "Literature-derived value",
  user_input: "User input",
  engineering_estimate: "Engineering estimate",
  engineering_assumption: "Engineering assumption",
  assumption: "Assumption",
  unknown: "Unknown / unavailable",
};

function emptyMapping(): MappingDraft {
  return {
    sourceColumnIndex: "",
    meaningLabel: "",
    role: "",
    expectedType: "",
    classification: "",
    unit: "",
    unitSource: "",
    sourceReference: "",
  };
}

function mapForApi(
  draft: MappingDraft,
  columns: DatasetPreview["columns"],
): ColumnMapping {
  const index = Number(draft.sourceColumnIndex);
  const column = columns[index];
  if (!column || !draft.meaningLabel.trim() || !draft.role || !draft.expectedType || !draft.classification) {
    throw new Error("Complete the source column, meaning, role, expected type, and data classification for each mapping.");
  }
  return {
    source_column_index: index,
    source_column_name: column.name,
    meaning_label: draft.meaningLabel.trim(),
    role: draft.role,
    expected_type: draft.expectedType,
    data_classification: draft.classification,
    unit: draft.unit || null,
    unit_source: draft.unitSource || null,
    source_reference: draft.sourceReference || null,
  };
}

export default function ScientificDataPipeline({
  projectId,
  dataset,
  preview,
  onUnsavedChangesChange,
}: ScientificDataPipelineProps) {
  const [mappings, setMappings] = useState<MappingDraft[]>([]);
  const [selectedSheetName, setSelectedSheetName] = useState("");
  const [lineage, setLineage] = useState<DatasetLineage | null>(null);
  const [selectedVersionId, setSelectedVersionId] = useState<string | null>(null);
  const [report, setReport] = useState<DatasetValidationReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [reportLoading, setReportLoading] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const hasUnsavedInputs =
    processing ||
    mappings.some((mapping) =>
      [
        mapping.sourceColumnIndex,
        mapping.meaningLabel,
        mapping.role,
        mapping.expectedType,
        mapping.classification,
        mapping.unit,
        mapping.unitSource,
        mapping.sourceReference,
      ].some((value) => Boolean(value.trim())),
    );

  const worksheets = preview.worksheets?.length
    ? preview.worksheets
    : [{
        sheet_name: preview.sheet_name ?? "CSV data",
        row_count: preview.row_count,
        column_count: preview.column_count,
        duplicate_row_count: preview.duplicate_row_count,
        columns: preview.columns,
        preview_rows: preview.preview_rows,
        warnings: preview.warnings,
      }];
  const processableWorksheets = worksheets.filter((worksheet) => worksheet.column_count > 0);
  const selectedWorksheet =
    processableWorksheets.find((worksheet) => worksheet.sheet_name === selectedSheetName) ??
    processableWorksheets[0];
  const selectedColumns = selectedWorksheet?.columns ?? [];

  useEffect(() => {
    setSelectedSheetName((current) =>
      processableWorksheets.some((worksheet) => worksheet.sheet_name === current)
        ? current
        : processableWorksheets[0]?.sheet_name ??
          "",
    );
  }, [dataset.id, preview.sheet_name, preview.worksheets]);

  useEffect(() => {
    onUnsavedChangesChange(`dataset-mapping:${dataset.id}`, hasUnsavedInputs);
    return () => onUnsavedChangesChange(`dataset-mapping:${dataset.id}`, false);
  }, [dataset.id, hasUnsavedInputs, onUnsavedChangesChange]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setReport(null);
    setSelectedVersionId(null);
    setMappings([]);
    void getDatasetLineage(dataset.id)
      .then((result) => {
        if (!active) return;
        setLineage(result);
        const latest = result.versions[result.versions.length - 1];
        setSelectedVersionId(latest?.id ?? null);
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

  useEffect(() => {
    if (!selectedVersionId) {
      setReport(null);
      return;
    }
    let active = true;
    setReportLoading(true);
    void getDatasetValidationReport(selectedVersionId)
      .then((result) => {
        if (active) setReport(result);
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setReportLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedVersionId]);

  function updateMapping(index: number, patch: Partial<MappingDraft>) {
    setMappings((current) =>
      current.map((mapping, mappingIndex) =>
        mappingIndex === index ? { ...mapping, ...patch } : mapping,
      ),
    );
  }

  async function submitProcessing(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setProcessing(true);
    try {
      const payload = mappings.map((mapping) => mapForApi(mapping, selectedColumns));
      if (new Set(payload.map((mapping) => mapping.source_column_index)).size !== payload.length) {
        throw new Error("Each source column can be mapped only once in a processing version.");
      }
      const processed = await createProcessingVersion(
        projectId,
        dataset.id,
        payload,
        dataset.file_format === "xlsx" ? selectedSheetName : null,
      );
      const nextLineage = await getDatasetLineage(dataset.id);
      setLineage(nextLineage);
      setSelectedVersionId(processed.id);
      setMappings([]);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setProcessing(false);
    }
  }

  const versions = lineage?.versions ?? [];
  const selectedVersion = versions.find((version) => version.id === selectedVersionId) ?? null;

  return (
    <section className="scientific-pipeline" aria-labelledby="scientific-pipeline-title">
      <div className="scientific-integrity-notice" role="note">
        <strong>Versioned structural processing only.</strong>
        <span>
          Original upload bytes are preserved. Mappings are user-entered metadata, not approved
          scientific features. No units are inferred, values converted, missing data imputed,
          rows removed, or model trained.
        </span>
      </div>

      <div className="scientific-pipeline__header">
        <div>
          <div className="section-kicker">SCIENTIFIC DATA PIPELINE</div>
          <h3 id="scientific-pipeline-title">Create a processing version</h3>
          <p>
            Choose source columns and state their meaning explicitly. Unmapped columns remain
            traceable in the derived copy.
          </p>
        </div>
        <span className="preview-badge">SOURCE SHA-256 · {dataset.content_sha256.slice(0, 12)}…</span>
      </div>

      {error && (
        <div className="project-error" role="alert">
          <strong>Processing request failed.</strong> {error}
        </div>
      )}

      <form className="pipeline-mapping-form" onSubmit={(event) => void submitProcessing(event)}>
        {dataset.file_format === "xlsx" && processableWorksheets.length > 1 && (
          <label className="dataset-project-select">
            <span>Worksheet to process</span>
            <select
              value={selectedSheetName}
              onChange={(event) => {
                setSelectedSheetName(event.target.value);
                setMappings([]);
              }}
            >
              {processableWorksheets.map((worksheet) => (
                <option key={worksheet.sheet_name} value={worksheet.sheet_name}>
                  {worksheet.sheet_name} · {worksheet.row_count.toLocaleString()} rows
                </option>
              ))}
            </select>
          </label>
        )}
        {mappings.length === 0 ? (
          <p className="pipeline-empty">
            No columns are mapped. You can create a structural-only version without assigning
            scientific meanings.
          </p>
        ) : (
          <div className="pipeline-mapping-list">
            {mappings.map((mapping, index) => (
              <fieldset className="pipeline-mapping" key={index}>
                <legend>Explicit column mapping {index + 1}</legend>
                <div className="pipeline-mapping__grid">
                  <label>
                    <span>Source column</span>
                    <select
                      required
                      value={mapping.sourceColumnIndex}
                      onChange={(event) => updateMapping(index, { sourceColumnIndex: event.target.value })}
                    >
                      <option value="">Select a source column</option>
                      {selectedColumns.map((column, columnIndex) => (
                        <option key={columnIndex} value={columnIndex}>
                          {String(columnIndex + 1).padStart(2, "0")} · {column.name || "(blank header)"}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>User-defined meaning</span>
                    <input
                      required
                      maxLength={120}
                      value={mapping.meaningLabel}
                      onChange={(event) => updateMapping(index, { meaningLabel: event.target.value })}
                      placeholder="Meaning as you understand it"
                    />
                  </label>
                  <label>
                    <span>Column role</span>
                    <select
                      required
                      value={mapping.role}
                      onChange={(event) =>
                        updateMapping(index, { role: event.target.value as MappingDraft["role"] })
                      }
                    >
                      <option value="">Select a role</option>
                      <option value="material_name">Material identifier</option>
                      <option value="material_property">Material property</option>
                      <option value="condition">Experiment condition</option>
                      <option value="metadata">Other metadata</option>
                    </select>
                  </label>
                  <label>
                    <span>Expected type</span>
                    <select
                      required
                      value={mapping.expectedType}
                      onChange={(event) =>
                        updateMapping(index, { expectedType: event.target.value as MappingDraft["expectedType"] })
                      }
                    >
                      <option value="">Select a type</option>
                      <option value="unspecified">Unspecified</option>
                      <option value="text">Text</option>
                      <option value="numeric">Numeric</option>
                      <option value="integer">Integer</option>
                      <option value="boolean">Boolean</option>
                      <option value="date">Date</option>
                      <option value="datetime">Date/time</option>
                    </select>
                  </label>
                  <label>
                    <span>Data classification</span>
                    <select
                      required
                      value={mapping.classification}
                      onChange={(event) =>
                        updateMapping(index, { classification: event.target.value as MappingDraft["classification"] })
                      }
                    >
                      <option value="">Select a classification</option>
                      {(Object.keys(classificationLabels) as DataClassification[]).map((classification) => (
                        <option key={classification} value={classification}>
                          {classificationLabels[classification]}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>Stated unit (optional)</span>
                    <input
                      maxLength={80}
                      value={mapping.unit}
                      onChange={(event) => updateMapping(index, { unit: event.target.value })}
                      placeholder="Leave blank if unavailable"
                    />
                  </label>
                  <label>
                    <span>Unit source (optional)</span>
                    <input
                      maxLength={500}
                      value={mapping.unitSource}
                      onChange={(event) => updateMapping(index, { unitSource: event.target.value })}
                      placeholder="Where the stated unit came from"
                    />
                  </label>
                  <label>
                    <span>Source/provenance note (optional)</span>
                    <input
                      maxLength={1000}
                      value={mapping.sourceReference}
                      onChange={(event) => updateMapping(index, { sourceReference: event.target.value })}
                      placeholder="Source table, user note, or unavailable"
                    />
                  </label>
                </div>
                <button
                  className="text-button pipeline-mapping__remove"
                  type="button"
                  onClick={() => setMappings((current) => current.filter((_, itemIndex) => itemIndex !== index))}
                >
                  Remove this mapping
                </button>
              </fieldset>
            ))}
          </div>
        )}
        <div className="pipeline-form-actions">
          <button
            className="button button--quiet"
            type="button"
            onClick={() => setMappings((current) => [...current, emptyMapping()])}
            disabled={processing || selectedColumns.length === 0}
          >
            Add column mapping
          </button>
          <button
            className="button button--primary"
            type="submit"
            disabled={
              processing ||
              loading ||
              (dataset.file_format === "xlsx" && !selectedSheetName)
            }
          >
            {processing ? "Validating and preserving…" : "Create processing version"}
          </button>
        </div>
      </form>

      <div className="pipeline-history">
        <div className="pipeline-history__heading">
          <div>
            <div className="section-kicker">LINEAGE & VALIDATION</div>
            <h4>Processing history</h4>
          </div>
          {lineage && (
            <span className="pipeline-history__source">
              {lineage.versions.length} version{lineage.versions.length === 1 ? "" : "s"} · original retained
            </span>
          )}
        </div>
        {loading ? (
          <div className="pipeline-empty" role="status">Loading processing history…</div>
        ) : versions.length === 0 ? (
          <div className="pipeline-empty">
            No processing versions yet. The uploaded file remains unchanged.
          </div>
        ) : (
          <div className="pipeline-version-list">
            {versions.map((version) => (
              <button
                className={`pipeline-version${selectedVersionId === version.id ? " pipeline-version--active" : ""}`}
                key={version.id}
                type="button"
                onClick={() => setSelectedVersionId(version.id)}
              >
                <span>v{version.version}</span>
                <span>{version.status === "completed" ? "Validated" : "Review warnings"}</span>
                <small>{new Date(version.created_at).toLocaleString()}</small>
              </button>
            ))}
          </div>
        )}
        {selectedVersion && (
          <div className="pipeline-version-detail">
            <div className="pipeline-version-detail__meta">
              <span>Input SHA-256 <code>{selectedVersion.source_sha256}</code></span>
              <span>Derived SHA-256 <code>{selectedVersion.artifact_sha256}</code></span>
              <span>
                {selectedVersion.row_count.toLocaleString()} rows · {selectedVersion.column_count} columns ·
                pipeline {selectedVersion.pipeline_version}
              </span>
            </div>
            <div className="pipeline-transformations">
              <h5>Recorded transformations</h5>
              {selectedVersion.steps.map((step) => (
                <div className="pipeline-transformation" key={step.id}>
                  <span>{step.sequence}</span>
                  <strong>{step.operation.replace(/_/g, " ")}</strong>
                  <code>{step.output_sha256.slice(0, 16)}…</code>
                </div>
              ))}
            </div>
            {reportLoading ? (
              <p className="pipeline-empty" role="status">Loading validation report…</p>
            ) : report ? (
              <div className="pipeline-report" aria-label="Structural validation report">
                <div className="pipeline-report__summary">
                  <span>{report.report.duplicate_row_count.toLocaleString()} duplicate rows</span>
                  <span>{report.report.mappings.length} explicit mappings</span>
                  <strong>Scientific verification: not performed</strong>
                </div>
                {report.report.mappings.map((mapping) => (
                  <div className="pipeline-report-row" key={mapping.source_column_index}>
                    <span>{mapping.source_column_name || `Column ${mapping.source_column_index + 1}`}</span>
                    <span>{mapping.invalid_value_count} declared-type mismatch(es)</span>
                    {mapping.unit ? <small>{mapping.unit} · unit source {mapping.unit_source || "unavailable"}</small> : <small>Unit unavailable</small>}
                  </div>
                ))}
                {report.report.warnings.map((warning, index) => (
                  <p className="dataset-warning" key={`${index}-${warning}`}>{warning}</p>
                ))}
              </div>
            ) : null}
          </div>
        )}
      </div>
    </section>
  );
}
