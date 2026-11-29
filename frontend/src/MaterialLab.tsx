import { useEffect, useMemo, useState, type FormEvent } from "react";

import {
  createMaterial,
  createMaterialFromDataset,
  deleteMaterial,
  getApiErrorMessage,
  getModelAvailability,
  listDatasets,
  listMaterials,
  listProcessingVersions,
  updateMaterial,
  type DataClassification,
  type Dataset,
  type Material,
  type MaterialProperty,
  type ModelAvailability,
  type ProcessedDataset,
  type Project,
} from "./api";

interface MaterialLabProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  onNavigateToProjects: () => void;
}

interface PropertyDraft {
  label: string;
  value: string;
  isQuantitative: boolean;
  unit: string;
  unitSource: string;
  classification: DataClassification;
  provenance: string;
}

const classificationLabels: Record<DataClassification, string> = {
  experimental_observation: "Experimental observation",
  literature_value: "Literature-derived value",
  user_input: "User input",
  engineering_estimate: "Engineering estimate",
  assumption: "Assumption",
  unknown: "Unknown / unavailable",
};

function blankProperty(): PropertyDraft {
  return {
    label: "",
    value: "",
    isQuantitative: false,
    unit: "",
    unitSource: "",
    classification: "user_input",
    provenance: "",
  };
}

function toApiProperty(property: PropertyDraft): MaterialProperty {
  return {
    label: property.label.trim(),
    value: property.value,
    is_quantitative: property.isQuantitative,
    unit: property.unit || null,
    unit_source: property.unitSource || null,
    classification: property.classification,
    provenance: property.provenance || null,
  };
}

function toDraftProperty(property: MaterialProperty): PropertyDraft {
  return {
    label: property.label,
    value: property.value,
    isQuantitative: property.is_quantitative,
    unit: property.unit ?? "",
    unitSource: property.unit_source ?? "",
    classification: property.classification,
    provenance: property.provenance ?? "",
  };
}

export default function MaterialLab({
  projects,
  selectedProjectId,
  onSelectProject,
  onUnsavedChangesChange,
  onNavigateToProjects,
}: MaterialLabProps) {
  const [materials, setMaterials] = useState<Material[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [processingVersions, setProcessingVersions] = useState<ProcessedDataset[]>([]);
  const [availability, setAvailability] = useState<ModelAvailability | null>(null);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [selectedProcessingId, setSelectedProcessingId] = useState("");
  const [materialName, setMaterialName] = useState("");
  const [description, setDescription] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [properties, setProperties] = useState<PropertyDraft[]>([blankProperty()]);
  const [editingMaterialId, setEditingMaterialId] = useState<string | null>(null);
  const [selectedForComparison, setSelectedForComparison] = useState<string[]>([]);
  const [importName, setImportName] = useState("");
  const [importRow, setImportRow] = useState("");
  const [mappingConfirmed, setMappingConfirmed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingVersions, setLoadingVersions] = useState(false);
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);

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
    if (!selectedProjectId) {
      setMaterials([]);
      setDatasets([]);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setSelectedForComparison([]);
    setEditingMaterialId(null);
    setProperties([blankProperty()]);
    setMaterialName("");
    setDescription("");
    setSourceReference("");
    setSelectedDatasetId("");
    setSelectedProcessingId("");
    setProcessingVersions([]);
    void Promise.all([listMaterials(selectedProjectId), listDatasets(selectedProjectId)])
      .then(([projectMaterials, projectDatasets]) => {
        if (!active) return;
        setMaterials(projectMaterials);
        setDatasets(projectDatasets);
        if (projectDatasets.length > 0) setSelectedDatasetId(projectDatasets[0].id);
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
  }, [selectedProjectId]);

  useEffect(() => {
    let active = true;
    setAvailability(null);
    setModelError(null);
    void getModelAvailability()
      .then((result) => {
        if (active) setAvailability(result);
      })
      .catch((requestError: unknown) => {
        if (active) setModelError(getApiErrorMessage(requestError));
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedProjectId || !selectedDatasetId) {
      setProcessingVersions([]);
      setSelectedProcessingId("");
      return;
    }
    let active = true;
    setLoadingVersions(true);
    setProcessingVersions([]);
    setSelectedProcessingId("");
    void listProcessingVersions(selectedProjectId, selectedDatasetId)
      .then((versions) => {
        if (!active) return;
        setProcessingVersions(versions);
        if (versions.length > 0) setSelectedProcessingId(versions[0].id);
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoadingVersions(false);
      });
    return () => {
      active = false;
    };
  }, [selectedDatasetId, selectedProjectId]);

  const selectedProcessing = processingVersions.find(
    (version) => version.id === selectedProcessingId,
  ) ?? null;
  const selectedMaterials = useMemo(
    () => materials.filter((material) => selectedForComparison.includes(material.id)),
    [materials, selectedForComparison],
  );
  const comparisonLabels = useMemo(
    () => [...new Set(selectedMaterials.flatMap((material) => material.properties.map((item) => item.label)))],
    [selectedMaterials],
  );
  const hasUnsavedInputs = useMemo(
    () =>
      Boolean(
        editingMaterialId ||
          materialName.trim() ||
          description.trim() ||
          sourceReference.trim() ||
          importName.trim() ||
          importRow.trim() ||
          mappingConfirmed ||
          properties.some((property) =>
            [
              property.label,
              property.value,
              property.unit,
              property.unitSource,
              property.provenance,
            ].some((value) => value.trim()),
          ),
      ),
    [
      description,
      editingMaterialId,
      importName,
      importRow,
      mappingConfirmed,
      materialName,
      properties,
      sourceReference,
    ],
  );

  useEffect(() => {
    onUnsavedChangesChange("material-lab", hasUnsavedInputs);
    return () => onUnsavedChangesChange("material-lab", false);
  }, [hasUnsavedInputs, onUnsavedChangesChange]);

  function updateProperty(index: number, patch: Partial<PropertyDraft>) {
    setProperties((current) =>
      current.map((property, propertyIndex) =>
        propertyIndex === index ? { ...property, ...patch } : property,
      ),
    );
  }

  function resetEditor() {
    setEditingMaterialId(null);
    setMaterialName("");
    setDescription("");
    setSourceReference("");
    setProperties([blankProperty()]);
  }

  function editMaterial(material: Material) {
    setEditingMaterialId(material.id);
    setMaterialName(material.name);
    setDescription(material.description ?? "");
    setSourceReference(material.source_reference ?? "");
    setProperties(material.properties.length > 0
      ? material.properties.map(toDraftProperty)
      : [blankProperty()]);
    setError(null);
  }

  async function submitMaterial(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProjectId) return;
    setSaving(true);
    setError(null);
    try {
      const cleanProperties = properties.filter(
        (property) => property.label.trim() !== "" || property.value.trim() !== "",
      );
      if (cleanProperties.some((property) => !property.label.trim())) {
        throw new Error("Every entered property value needs a label.");
      }
      const payload = {
        name: materialName,
        description: description || null,
        properties: cleanProperties.map(toApiProperty),
        source_reference: sourceReference || null,
      };
      const saved = editingMaterialId
        ? await updateMaterial(editingMaterialId, payload)
        : await createMaterial(selectedProjectId, payload);
      setMaterials((current) => editingMaterialId
        ? current.map((material) => material.id === saved.id ? saved : material)
        : [saved, ...current]);
      resetEditor();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  }

  async function submitDatasetImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProcessing || !mappingConfirmed || !selectedProjectId) return;
    const rowNumber = Number(importRow);
    if (!Number.isInteger(rowNumber) || rowNumber < 2) {
      setError("Enter a source row number starting at 2; row 1 is the header.");
      return;
    }
    setImporting(true);
    setError(null);
    try {
      const created = await createMaterialFromDataset(selectedProcessing.id, {
        source_row_number: rowNumber,
        material_name: importName,
        mapping_confirmed: true,
        description: null,
        source_reference: null,
      });
      setMaterials((current) => [created, ...current]);
      setImportName("");
      setImportRow("");
      setMappingConfirmed(false);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setImporting(false);
    }
  }

  async function removeMaterial(material: Material) {
    if (!window.confirm(`Delete "${material.name}" and its saved revisions? This cannot be undone.`)) {
      return;
    }
    setDeletingId(material.id);
    setError(null);
    try {
      await deleteMaterial(material.id);
      setMaterials((current) => current.filter((item) => item.id !== material.id));
      setSelectedForComparison((current) => current.filter((id) => id !== material.id));
      if (editingMaterialId === material.id) resetEditor();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setDeletingId(null);
    }
  }

  function toggleComparison(materialId: string) {
    setSelectedForComparison((current) => {
      if (current.includes(materialId)) return current.filter((id) => id !== materialId);
      if (current.length >= 4) return current;
      return [...current, materialId];
    });
  }

  const selectedProject = projects.find((project) => project.id === selectedProjectId);
  const mappedPropertyCount = selectedProcessing?.mappings.filter(
    (mapping) => mapping.role === "material_property",
  ).length ?? 0;

  return (
    <section className="material-lab" aria-busy={loading || saving || importing}>
      <div className="scientific-integrity-notice" role="note">
        <strong>Material records are not predictions.</strong>
        <span>
          Values retain their stated text, units, classification, and provenance. Missing units
          stay missing. User mappings are not Phase 3 feature approval or source verification.
        </span>
      </div>

      <div className="material-lab__toolbar surface-card">
        <div>
          <div className="section-kicker">PROJECT MATERIALS</div>
          <h2>{selectedProject?.name ?? "Material Lab"}</h2>
          <p>Enter and compare traceable material properties without converting or normalizing values.</p>
        </div>
        <label className="dataset-project-select">
          <span>Project</span>
          <select
            aria-label="Select material project"
            value={selectedProjectId ?? ""}
            onChange={(event) => {
              const nextProjectId = event.target.value || null;
              if (
                nextProjectId !== selectedProjectId &&
                hasUnsavedInputs &&
                !window.confirm("You have unsaved material inputs. Switch projects and discard them?")
              ) {
                return;
              }
              if (nextProjectId !== selectedProjectId) {
                onUnsavedChangesChange("material-lab", false);
              }
              onSelectProject(nextProjectId);
            }}
            disabled={projects.length === 0}
          >
            {projects.length === 0 && <option value="">No projects available</option>}
            {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
      </div>

      {error && <div className="project-error" role="alert"><strong>Material request failed.</strong> {error}</div>}

      {!selectedProjectId || projects.length === 0 ? (
        <div className="material-empty surface-card">
          <h3>Create a project to use the Material Lab</h3>
          <p>Material records and processing versions are isolated inside a project.</p>
          <button className="button button--quiet" type="button" onClick={onNavigateToProjects}>
            Go to My Projects
          </button>
        </div>
      ) : (
        <>
          <div className="model-availability surface-card" role="status" aria-live="polite">
            <div className="model-availability__mark" aria-hidden="true">ML</div>
            <div>
              <div className="section-kicker">MODEL AVAILABILITY</div>
              <h3>{availability?.available ? "Approved model available" : "Predictions unavailable"}</h3>
              <p>{modelError ?? availability?.reason ?? "Checking the authenticated model registry…"}</p>
              <small>
                Phase 3 decision: not approved for predictive modeling pending source verification and target definition.
              </small>
            </div>
          </div>

          <div className="material-lab__grid">
            <form className="material-editor surface-card" onSubmit={(event) => void submitMaterial(event)}>
              <div className="surface-card__heading">
                <div>
                  <div className="section-kicker">{editingMaterialId ? "REVISIONED ENTRY" : "MANUAL ENTRY"}</div>
                  <h2>{editingMaterialId ? "Edit material record" : "Add a material"}</h2>
                </div>
                {editingMaterialId && <span className="preview-badge">REVISION HISTORY KEPT</span>}
              </div>
              <label className="field-label" htmlFor="material-name">Material name</label>
              <input
                id="material-name"
                required
                minLength={1}
                maxLength={160}
                value={materialName}
                onChange={(event) => setMaterialName(event.target.value)}
              />
              <label className="field-label" htmlFor="material-description">Description (optional)</label>
              <textarea
                id="material-description"
                maxLength={2000}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
              <label className="field-label" htmlFor="material-source">Record-level source note (optional)</label>
              <input
                id="material-source"
                maxLength={1000}
                value={sourceReference}
                onChange={(event) => setSourceReference(event.target.value)}
                placeholder="No source is inferred when left blank"
              />

              <div className="material-properties-heading">
                <div>
                  <h3>Properties</h3>
                  <p>Keep source values as entered. Add units only when stated.</p>
                </div>
                <button
                  className="button button--quiet"
                  type="button"
                  onClick={() => setProperties((current) => [...current, blankProperty()])}
                >
                  Add property
                </button>
              </div>
              <div className="material-property-editor-list">
                {properties.map((property, index) => (
                  <fieldset className="material-property-editor" key={index}>
                    <legend>Property {index + 1}</legend>
                    <div className="material-property-editor__grid">
                      <label>
                        <span>Property label</span>
                        <input
                          maxLength={120}
                          value={property.label}
                          onChange={(event) => updateProperty(index, { label: event.target.value })}
                          placeholder="e.g. Surface area"
                        />
                      </label>
                      <label>
                        <span>Value (as recorded)</span>
                        <input
                          maxLength={2000}
                          value={property.value}
                          onChange={(event) => updateProperty(index, { value: event.target.value })}
                          placeholder="No conversion or normalization"
                        />
                      </label>
                      <label>
                        <span>Data classification</span>
                        <select
                          value={property.classification}
                          onChange={(event) => updateProperty(index, { classification: event.target.value as DataClassification })}
                        >
                          {(Object.keys(classificationLabels) as DataClassification[]).map((classification) => (
                            <option key={classification} value={classification}>
                              {classificationLabels[classification]}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="material-property-editor__checkbox">
                        <input
                          type="checkbox"
                          checked={property.isQuantitative}
                          onChange={(event) => updateProperty(index, { isQuantitative: event.target.checked })}
                        />
                        Quantitative property
                      </label>
                      <label>
                        <span>Unit (optional)</span>
                        <input
                          maxLength={80}
                          value={property.unit}
                          onChange={(event) => updateProperty(index, { unit: event.target.value })}
                          placeholder="Leave blank if unknown"
                        />
                      </label>
                      <label>
                        <span>Unit source (optional)</span>
                        <input
                          maxLength={500}
                          value={property.unitSource}
                          onChange={(event) => updateProperty(index, { unitSource: event.target.value })}
                          placeholder="Where the unit was stated"
                        />
                      </label>
                      <label className="material-property-editor__wide">
                        <span>Property provenance (optional)</span>
                        <input
                          maxLength={1000}
                          value={property.provenance}
                          onChange={(event) => updateProperty(index, { provenance: event.target.value })}
                          placeholder="Source, upload, or user note"
                        />
                      </label>
                    </div>
                    {properties.length > 1 && (
                      <button
                        className="text-button"
                        type="button"
                        onClick={() => setProperties((current) => current.filter((_, itemIndex) => itemIndex !== index))}
                      >
                        Remove property
                      </button>
                    )}
                  </fieldset>
                ))}
              </div>
              <div className="material-editor__footer">
                <span>Quantitative properties without units remain flagged; no unit is inferred.</span>
                <div>
                  {editingMaterialId && (
                    <button className="button button--quiet" type="button" onClick={resetEditor}>
                      Cancel edit
                    </button>
                  )}
                  <button className="button button--primary" type="submit" disabled={saving}>
                    {saving ? "Saving…" : editingMaterialId ? "Save new revision" : "Save material"}
                  </button>
                </div>
              </div>
            </form>

            <div className="dataset-material-import surface-card">
              <div className="section-kicker">DATASET-BACKED ENTRY</div>
              <h2>Import an explicitly mapped row</h2>
              <p>
                Imports only mapped material-property columns from a completed processing version.
                Formula-backed cells are not imported as direct measurements.
              </p>
              {datasets.length === 0 ? (
                <div className="pipeline-empty">Upload a project dataset in Dataset Explorer first.</div>
              ) : (
                <form onSubmit={(event) => void submitDatasetImport(event)}>
                  <label>
                    <span>Dataset</span>
                    <select value={selectedDatasetId} onChange={(event) => setSelectedDatasetId(event.target.value)}>
                      {datasets.map((dataset) => (
                        <option key={dataset.id} value={dataset.id}>{dataset.original_filename}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>Processing version</span>
                    <select
                      value={selectedProcessingId}
                      onChange={(event) => setSelectedProcessingId(event.target.value)}
                      disabled={loadingVersions || processingVersions.length === 0}
                    >
                      {processingVersions.length === 0 && <option value="">No processing versions available</option>}
                      {processingVersions.map((version) => (
                        <option key={version.id} value={version.id}>
                          v{version.version} · {version.status.replace(/_/g, " ")}
                        </option>
                      ))}
                    </select>
                  </label>
                  {loadingVersions ? (
                    <div className="pipeline-empty" role="status">Loading dataset processing history…</div>
                  ) : !selectedProcessing ? (
                    <div className="pipeline-empty">Create a processing version with explicit mappings first.</div>
                  ) : mappedPropertyCount === 0 ? (
                    <div className="pipeline-empty">This version has no material-property mappings.</div>
                  ) : (
                    <>
                      <div className="dataset-material-import__mapping">
                        <strong>
                          {mappedPropertyCount} mapped material {mappedPropertyCount === 1 ? "property" : "properties"}
                        </strong>
                        <span>{selectedProcessing.source_filename} · source SHA-256 {selectedProcessing.source_sha256.slice(0, 12)}…</span>
                      </div>
                      <label>
                        <span>Source row number (row 1 is the header)</span>
                        <input
                          type="number"
                          min={2}
                          step={1}
                          required
                          value={importRow}
                          onChange={(event) => setImportRow(event.target.value)}
                        />
                      </label>
                      <label>
                        <span>Material name</span>
                        <input
                          required
                          minLength={1}
                          maxLength={160}
                          value={importName}
                          onChange={(event) => setImportName(event.target.value)}
                        />
                      </label>
                      <label className="material-property-editor__checkbox dataset-material-import__confirm">
                        <input
                          type="checkbox"
                          required
                          checked={mappingConfirmed}
                          onChange={(event) => setMappingConfirmed(event.target.checked)}
                        />
                        I confirm these user-entered mappings for this project. This is not scientific verification or model-feature approval.
                      </label>
                      <button className="button button--primary" type="submit" disabled={importing}>
                        {importing ? "Importing row…" : "Create dataset-backed material"}
                      </button>
                    </>
                  )}
                </form>
              )}
            </div>
          </div>

          <section className="material-records surface-card" aria-labelledby="material-records-title">
            <div className="surface-card__heading">
              <div>
                <div className="section-kicker">PROJECT MATERIAL RECORDS</div>
                <h2 id="material-records-title">Materials and comparison</h2>
              </div>
              <span className="preview-badge">{materials.length} RECORD{materials.length === 1 ? "" : "S"}</span>
            </div>
            {loading ? (
              <div className="pipeline-empty" role="status">Loading project material records…</div>
            ) : materials.length === 0 ? (
              <div className="material-empty-inline">
                <h3>No material records yet</h3>
                <p>Add a manual record or import a row from an explicitly mapped dataset version.</p>
              </div>
            ) : (
              <div className="material-record-list">
                {materials.map((material) => (
                  <article className="material-record" key={material.id}>
                    <div className="material-record__main">
                      <label className="material-record__compare">
                        <input
                          type="checkbox"
                          checked={selectedForComparison.includes(material.id)}
                          onChange={() => toggleComparison(material.id)}
                          disabled={!selectedForComparison.includes(material.id) && selectedForComparison.length >= 4}
                        />
                        Compare
                      </label>
                      <div>
                        <div className="material-record__title">
                          <h3>{material.name}</h3>
                          <span className="preview-badge">v{material.version}</span>
                          {material.mapping_approved && <span className="dataset-status">USER MAPPING CONFIRMED</span>}
                        </div>
                        {material.description && <p>{material.description}</p>}
                        {material.source_dataset_id && (
                          <small>
                            Dataset row {material.source_row_number} · {material.source_filename} · source hash {material.source_sha256?.slice(0, 12)}…
                          </small>
                        )}
                        {material.source_reference && <small>Source note: {material.source_reference}</small>}
                        <div className="material-record__properties">
                          {material.properties.length === 0 ? (
                            <span>No properties recorded.</span>
                          ) : material.properties.map((property, index) => (
                            <span key={`${property.label}-${index}`}>
                              <strong>{property.label}:</strong> {property.value || "Unavailable"}
                              {property.unit ? ` ${property.unit}` : property.is_quantitative ? " · unit unavailable" : ""}
                              <small>{classificationLabels[property.classification]}</small>
                            </span>
                          ))}
                        </div>
                        {material.warnings.map((warning) => (
                          <p className="dataset-warning" key={warning}>{warning}</p>
                        ))}
                      </div>
                    </div>
                    <div className="material-record__actions">
                      <button className="text-button" type="button" onClick={() => editMaterial(material)}>Edit</button>
                      <button
                        className="dataset-delete"
                        type="button"
                        onClick={() => void removeMaterial(material)}
                        disabled={deletingId === material.id}
                      >
                        {deletingId === material.id ? "Deleting…" : "Delete"}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {selectedMaterials.length > 1 && (
            <section className="material-comparison surface-card" aria-labelledby="material-comparison-title">
              <div className="surface-card__heading">
                <div>
                  <div className="section-kicker">SIDE-BY-SIDE · AS RECORDED</div>
                  <h2 id="material-comparison-title">Material comparison</h2>
                </div>
                <span className="preview-badge">NO UNIT CONVERSIONS</span>
              </div>
              <div className="material-comparison__table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Property label</th>
                      {selectedMaterials.map((material) => (
                        <th key={material.id} scope="col">{material.name}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {comparisonLabels.map((label) => {
                      const matched = selectedMaterials.map((material) =>
                        material.properties.find((property) => property.label === label),
                      );
                      const units = new Set(matched.map((property) => property?.unit ?? "unavailable"));
                      return (
                        <tr key={label}>
                          <th scope="row">
                            {label}
                            {units.size > 1 && <small>Unit labels differ; values are not converted.</small>}
                          </th>
                          {matched.map((property, index) => (
                            <td key={`${label}-${selectedMaterials[index].id}`}>
                              {property ? (
                                <>
                                  <strong>{property.value || "Unavailable"}</strong>
                                  <span>{property.unit || (property.is_quantitative ? "Unit unavailable" : "No unit stated")}</span>
                                  <small>{classificationLabels[property.classification]}</small>
                                </>
                              ) : <span>Not recorded</span>}
                            </td>
                          ))}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </section>
  );
}
