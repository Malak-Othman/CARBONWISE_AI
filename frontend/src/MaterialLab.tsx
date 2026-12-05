import { Fragment, useEffect, useMemo, useState, type FormEvent } from "react";

import {
  createMaterial,
  createMaterialFromDataset,
  addMaterialEvidence,
  compareMaterialEvidence,
  deleteMaterial,
  assessMaterialSelection,
  getMaterialSelectionAssessment,
  listMaterialSelectionCandidates,
  listProcessScenarios,
  selectScenarioMaterial,
  reviewMaterialEvidence,
  ApiError,
  getApiErrorMessage,
  getModelAvailability,
  listEngineeringReferenceRecords,
  listDatasets,
  listMaterials,
  listMaterialEvidence,
  listMaterialEvidenceReviews,
  listProcessingVersions,
  updateMaterial,
  type DataClassification,
  type Dataset,
  type EngineeringReferenceRecord,
  type Material,
  type MaterialProperty,
  type MaterialPropertyEvidence,
  type MaterialEvidenceReviewChecklist,
  type MaterialEvidenceReviewEvent,
  type MaterialSelectionAssessment,
  type MaterialSelectionResult,
  type ModelAvailability,
  type ProcessScenario,
  type ProcessedDataset,
  type Project,
} from "./api";

interface MaterialLabProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  onNavigateToProjects: () => void;
  isScientificReviewer: boolean;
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
  engineering_assumption: "Engineering assumption",
  assumption: "Assumption",
  unknown: "Unknown / unavailable",
};

const reviewChecklistLabels: [keyof MaterialEvidenceReviewChecklist, string][] = [
  ["source_identifiable", "Source is identifiable"],
  ["material_identity_unambiguous", "Material identity is unambiguous"],
  ["property_defined", "Property is clearly defined"],
  ["units_and_basis_known", "Units and measurement basis are known"],
  ["conditions_available", "Test conditions are available"],
  ["measurement_method_known", "Measurement method is known"],
  ["family_mode_applicable", "Evidence applies to this family/process mode"],
  ["validity_range_checked", "Model validity range was checked"],
  ["uncertainty_limitations_recorded", "Uncertainty and limitations are recorded"],
  ["contradictory_evidence_checked", "Contradictory evidence was checked"],
];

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

function referenceCell(record: EngineeringReferenceRecord, columnName: string): unknown {
  const index = record.column_names.findIndex(
    (name) => name?.trim().toLocaleLowerCase() === columnName.toLocaleLowerCase(),
  );
  return index < 0 ? null : record.raw_values[index] ?? null;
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
  isScientificReviewer,
}: MaterialLabProps) {
  const [materials, setMaterials] = useState<Material[]>([]);
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState("");
  const [materialSelection, setMaterialSelection] = useState<MaterialSelectionResult | null>(null);
  const [savedAssessment, setSavedAssessment] = useState<MaterialSelectionAssessment | null>(null);
  const [selectionLoading, setSelectionLoading] = useState(false);
  const [assessingSelection, setAssessingSelection] = useState(false);
  const [selectingCandidateId, setSelectingCandidateId] = useState<string | null>(null);
  const [unknownAcknowledgements, setUnknownAcknowledgements] = useState<Record<string, boolean>>({});
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const [referenceMaterials, setReferenceMaterials] = useState<EngineeringReferenceRecord[]>([]);
  const [referenceSearch, setReferenceSearch] = useState("");
  const [selectedReferenceIds, setSelectedReferenceIds] = useState<string[]>([]);
  const [referenceLoading, setReferenceLoading] = useState(false);
  const [referenceError, setReferenceError] = useState<string | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [processingVersions, setProcessingVersions] = useState<ProcessedDataset[]>([]);
  const [availability, setAvailability] = useState<ModelAvailability | null>(null);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [selectedProcessingId, setSelectedProcessingId] = useState("");
  const [materialName, setMaterialName] = useState("");
  const [description, setDescription] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [materialFamily, setMaterialFamily] = useState<Material["material_family"]>("unclassified");
  const [evidencePropertyName, setEvidencePropertyName] = useState("");
  const [evidenceRawValue, setEvidenceRawValue] = useState("");
  const [evidenceRawUnit, setEvidenceRawUnit] = useState("");
  const [evidenceNormalizedValue, setEvidenceNormalizedValue] = useState("");
  const [evidenceNormalizedUnit, setEvidenceNormalizedUnit] = useState("");
  const [evidenceSourceTitle, setEvidenceSourceTitle] = useState("");
  const [evidenceSourcePublisher, setEvidenceSourcePublisher] = useState("");
  const [evidenceSourceAuthors, setEvidenceSourceAuthors] = useState("");
  const [evidenceSourceDoi, setEvidenceSourceDoi] = useState("");
  const [evidenceSourceUrl, setEvidenceSourceUrl] = useState("");
  const [evidenceSourceType, setEvidenceSourceType] = useState("");
  const [evidenceDocumentAccess, setEvidenceDocumentAccess] = useState("not_checked");
  const [evidenceSourceYear, setEvidenceSourceYear] = useState("");
  const [evidenceSourceVersion, setEvidenceSourceVersion] = useState("");
  const [evidenceSourceLicense, setEvidenceSourceLicense] = useState("");
  const [evidenceSourceLocation, setEvidenceSourceLocation] = useState("");
  const [evidenceSupportingExcerpt, setEvidenceSupportingExcerpt] = useState("");
  const [evidenceMeasurementMethod, setEvidenceMeasurementMethod] = useState("");
  const [evidenceGasComposition, setEvidenceGasComposition] = useState("{}");
  const [evidenceUncertainty, setEvidenceUncertainty] = useState("{}");
  const [evidenceMeasurementTemperature, setEvidenceMeasurementTemperature] = useState("");
  const [evidenceMeasurementTemperatureUnit, setEvidenceMeasurementTemperatureUnit] = useState("");
  const [evidenceMeasurementPressure, setEvidenceMeasurementPressure] = useState("");
  const [evidenceMeasurementPressureUnit, setEvidenceMeasurementPressureUnit] = useState("");
  const [evidencePressureBasis, setEvidencePressureBasis] = useState("");
  const [evidenceGasMixtureType, setEvidenceGasMixtureType] = useState("");
  const [evidenceHumidity, setEvidenceHumidity] = useState("");
  const [evidenceHumidityUnit, setEvidenceHumidityUnit] = useState("");
  const [evidenceConcentrationBasis, setEvidenceConcentrationBasis] = useState("");
  const [evidenceOperatingMode, setEvidenceOperatingMode] = useState("");
  const [evidenceCycleNumber, setEvidenceCycleNumber] = useState("");
  const [evidenceTestDuration, setEvidenceTestDuration] = useState("");
  const [evidenceTestDurationUnit, setEvidenceTestDurationUnit] = useState("");
  const [evidenceApplicableTechnology, setEvidenceApplicableTechnology] = useState("");
  const [evidenceConditions, setEvidenceConditions] = useState("{}");
  const [evidenceValidityRange, setEvidenceValidityRange] = useState("{}");
  const [evidenceLoadingMaterialId, setEvidenceLoadingMaterialId] = useState<string | null>(null);
  const [evidenceByMaterialId, setEvidenceByMaterialId] = useState<Record<string, MaterialPropertyEvidence[]>>({});
  const [reviewEventsByEvidenceId, setReviewEventsByEvidenceId] = useState<Record<string, MaterialEvidenceReviewEvent[]>>({});
  const [reviewHistoryLoadingIds, setReviewHistoryLoadingIds] = useState<string[]>([]);
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [reviewCategories, setReviewCategories] = useState<Record<string, string>>({});
  const [reviewChecklists, setReviewChecklists] = useState<
    Record<string, Partial<Record<keyof MaterialEvidenceReviewChecklist, "pass" | "fail" | "not_applicable">>>
  >({});
  const [supersedingEvidenceIds, setSupersedingEvidenceIds] = useState<Record<string, string>>({});
  const [properties, setProperties] = useState<PropertyDraft[]>([blankProperty()]);
  const [editingMaterialId, setEditingMaterialId] = useState<string | null>(null);
  const [selectedForComparison, setSelectedForComparison] = useState<string[]>([]);
  const [selectedEvidenceIds, setSelectedEvidenceIds] = useState<string[]>([]);
  const [evidenceComparisonResult, setEvidenceComparisonResult] = useState<Record<string, unknown> | null>(null);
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
      setScenarios([]);
      setSelectedScenarioId("");
      setMaterialSelection(null);
      setSavedAssessment(null);
      setDatasets([]);
      setReferenceMaterials([]);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setSelectedForComparison([]);
    setSelectedEvidenceIds([]);
    setEvidenceComparisonResult(null);
    setEditingMaterialId(null);
    setProperties([blankProperty()]);
    setMaterialName("");
    setDescription("");
    setSourceReference("");
    setMaterialFamily("unclassified");
    setSelectedDatasetId("");
    setSelectedProcessingId("");
    setProcessingVersions([]);
    void Promise.all([
      listMaterials(selectedProjectId),
      listDatasets(selectedProjectId),
      listProcessScenarios(selectedProjectId),
    ])
      .then(([projectMaterials, projectDatasets, projectScenarios]) => {
        if (!active) return;
        setMaterials(projectMaterials);
        setDatasets(projectDatasets);
        setScenarios(projectScenarios);
        setSelectedScenarioId((current) =>
          current && projectScenarios.some((scenario) => scenario.id === current)
            ? current
            : projectScenarios[0]?.id ?? "",
        );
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
    if (!selectedProjectId || !selectedScenarioId) {
      setMaterialSelection(null);
      setSavedAssessment(null);
      setSelectionError(null);
      setSelectionLoading(false);
      return;
    }
    let active = true;
    setSelectionLoading(true);
    setSelectionError(null);
    setSavedAssessment(null);
    setUnknownAcknowledgements({});
    void Promise.all([
      listMaterialSelectionCandidates(selectedProjectId, selectedScenarioId),
      getMaterialSelectionAssessment(selectedProjectId, selectedScenarioId).catch((requestError: unknown) => {
        if (requestError instanceof ApiError && requestError.status === 404) return null;
        throw requestError;
      }),
    ])
      .then(([candidateResult, assessment]) => {
        if (!active) return;
        setMaterialSelection(candidateResult);
        setSavedAssessment(assessment);
      })
      .catch((requestError: unknown) => {
        if (active) setSelectionError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setSelectionLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId, selectedScenarioId]);

  useEffect(() => {
    if (!selectedProjectId) {
      setReferenceMaterials([]);
      setSelectedReferenceIds([]);
      setReferenceError(null);
      setReferenceLoading(false);
      return;
    }
    let active = true;
    setReferenceLoading(true);
    setReferenceError(null);
    setSelectedReferenceIds([]);
    void listEngineeringReferenceRecords({
      reference_domain: "technology",
      source_filename: "Technology_Reference_Data-v2.xlsx",
      worksheet_name: "Solvent_Properties",
      limit: 250,
    })
      .then((page) => {
        if (active) setReferenceMaterials(page.items);
      })
      .catch((requestError: unknown) => {
        if (active) setReferenceError(getApiErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setReferenceLoading(false);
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
  const filteredReferenceMaterials = useMemo(() => {
    const query = referenceSearch.trim().toLocaleLowerCase();
    return referenceMaterials.filter((record) => {
      const name = String(referenceCell(record, "Solvent System") ?? "");
      const rowText = `${name} ${record.raw_values.map((value) => String(value ?? "")).join(" ")}`;
      return !query || rowText.toLocaleLowerCase().includes(query);
    });
  }, [referenceMaterials, referenceSearch]);
  const selectedReferenceMaterials = useMemo(
    () => referenceMaterials.filter((record) => selectedReferenceIds.includes(record.id)),
    [referenceMaterials, selectedReferenceIds],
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
          materialFamily !== "unclassified" ||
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
      materialFamily,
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
    setMaterialFamily("unclassified");
    setProperties([blankProperty()]);
  }

  function editMaterial(material: Material) {
    setEditingMaterialId(material.id);
    setMaterialName(material.name);
    setDescription(material.description ?? "");
    setSourceReference(material.source_reference ?? "");
    setMaterialFamily(material.material_family);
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
        material_family: materialFamily,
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

  async function saveMaterialAssessment() {
    if (!selectedProjectId || !selectedScenarioId) return;
    setAssessingSelection(true);
    setSelectionError(null);
    try {
      const assessment = await assessMaterialSelection(selectedProjectId, selectedScenarioId);
      setSavedAssessment(assessment);
      setMaterialSelection(assessment);
    } catch (requestError) {
      setSelectionError(getApiErrorMessage(requestError));
    }
    finally {
      setAssessingSelection(false);
    }
  }

  async function chooseMaterial(candidateId: string) {
    if (!selectedProjectId || !selectedScenarioId) return;
    setSelectingCandidateId(candidateId);
    setSelectionError(null);
    try {
      const acknowledged = unknownAcknowledgements[candidateId] ?? false;
      const selection = await selectScenarioMaterial(
        selectedProjectId,
        selectedScenarioId,
        candidateId,
        acknowledged,
      );
      setSavedAssessment(selection.assessment);
      setMaterialSelection(selection.assessment);
      const updatedScenarios = await listProcessScenarios(selectedProjectId);
      setScenarios(updatedScenarios);
      setMaterials(await listMaterials(selectedProjectId));
    } catch (requestError) {
      setSelectionError(getApiErrorMessage(requestError));
    } finally {
      setSelectingCandidateId(null);
    }
  }

  async function submitEvidence(materialId: string) {
    if (!selectedProjectId) return;
    setError(null);
    try {
      const conditions = JSON.parse(evidenceConditions) as Record<string, unknown>;
      const validityRange = JSON.parse(evidenceValidityRange) as Record<string, unknown>;
      const gasComposition = JSON.parse(evidenceGasComposition) as Record<string, unknown>;
      const uncertainty = JSON.parse(evidenceUncertainty) as Record<string, unknown>;
      const normalizedValue = evidenceNormalizedValue.trim() ? Number(evidenceNormalizedValue) : null;
      if (normalizedValue !== null && !Number.isFinite(normalizedValue)) {
        throw new Error("Normalized values must be finite numbers; omit one when not established.");
      }
      const optionalNumber = (value: string, label: string) => {
        if (!value.trim()) return null;
        const number = Number(value);
        if (!Number.isFinite(number)) throw new Error(`${label} must be a finite number or left blank.`);
        return number;
      };
      const sourceYear = optionalNumber(evidenceSourceYear, "Publication year");
      const cycleNumber = optionalNumber(evidenceCycleNumber, "Cycle number");
      if (sourceYear !== null && (!Number.isInteger(sourceYear) || sourceYear < 1600 || sourceYear > 2200)) {
        throw new Error("Publication year must be an integer from 1600 through 2200.");
      }
      if (cycleNumber !== null && (!Number.isInteger(cycleNumber) || cycleNumber < 0)) {
        throw new Error("Cycle number must be a non-negative integer.");
      }
      await addMaterialEvidence(selectedProjectId, materialId, {
        property_name: evidencePropertyName.trim(),
        raw_value: evidenceRawValue,
        raw_unit: evidenceRawUnit || null,
        normalized_value: normalizedValue,
        normalized_unit: evidenceNormalizedUnit || null,
        measurement_method: evidenceMeasurementMethod || null,
        measurement_temperature_value: optionalNumber(evidenceMeasurementTemperature, "Measurement temperature"),
        measurement_temperature_unit: evidenceMeasurementTemperatureUnit || null,
        measurement_pressure_value: optionalNumber(evidenceMeasurementPressure, "Measurement pressure"),
        measurement_pressure_unit: evidenceMeasurementPressureUnit || null,
        pressure_basis: evidencePressureBasis || null,
        gas_composition: Object.keys(gasComposition).length > 0 ? gasComposition : null,
        gas_mixture_type: evidenceGasMixtureType
          ? evidenceGasMixtureType as "pure_gas" | "mixed_gas"
          : null,
        humidity_value: optionalNumber(evidenceHumidity, "Humidity"),
        humidity_unit: evidenceHumidityUnit || null,
        concentration_basis: evidenceConcentrationBasis || null,
        operating_mode: evidenceOperatingMode || null,
        cycle_number: cycleNumber,
        test_duration_value: optionalNumber(evidenceTestDuration, "Test duration"),
        test_duration_unit: evidenceTestDurationUnit || null,
        conditions,
        applicable_technology: evidenceApplicableTechnology || null,
        validity_range: validityRange,
        evidence_category: "unverified_or_incomplete",
        source_type: evidenceSourceType
          ? evidenceSourceType as "peer_reviewed_paper" | "technical_report" | "institutional_dataset" | "workbook" | "manufacturer_data" | "other"
          : null,
        document_access_status: evidenceDocumentAccess as
          | "not_checked"
          | "accessible_document"
          | "metadata_only"
          | "abstract_only"
          | "paywalled"
          | "inaccessible"
          | "available_local_file",
        source_title: evidenceSourceTitle || null,
        source_publisher: evidenceSourcePublisher || null,
        source_authors: evidenceSourceAuthors || null,
        source_doi: evidenceSourceDoi || null,
        source_url: evidenceSourceUrl || null,
        source_location: evidenceSourceLocation || null,
        source_year: sourceYear,
        source_version: evidenceSourceVersion || null,
        source_license: evidenceSourceLicense || null,
        supporting_excerpt: evidenceSupportingExcerpt || null,
        uncertainty: Object.keys(uncertainty).length > 0 ? uncertainty : null,
        data_classification: "unknown",
        warnings: ["Entered through Material Lab; remains unreviewed until an authorized scientific reviewer evaluates the source."],
      });
      setEvidencePropertyName("");
      setEvidenceRawValue("");
      setEvidenceRawUnit("");
      setEvidenceNormalizedValue("");
      setEvidenceNormalizedUnit("");
      setEvidenceSourceTitle("");
      setEvidenceSourcePublisher("");
      setEvidenceSourceAuthors("");
      setEvidenceSourceDoi("");
      setEvidenceSourceUrl("");
      setEvidenceSourceType("");
      setEvidenceDocumentAccess("not_checked");
      setEvidenceSourceYear("");
      setEvidenceSourceVersion("");
      setEvidenceSourceLicense("");
      setEvidenceSourceLocation("");
      setEvidenceSupportingExcerpt("");
      setEvidenceMeasurementMethod("");
      setEvidenceGasComposition("{}");
      setEvidenceUncertainty("{}");
      setEvidenceMeasurementTemperature("");
      setEvidenceMeasurementTemperatureUnit("");
      setEvidenceMeasurementPressure("");
      setEvidenceMeasurementPressureUnit("");
      setEvidencePressureBasis("");
      setEvidenceGasMixtureType("");
      setEvidenceHumidity("");
      setEvidenceHumidityUnit("");
      setEvidenceConcentrationBasis("");
      setEvidenceOperatingMode("");
      setEvidenceCycleNumber("");
      setEvidenceTestDuration("");
      setEvidenceTestDurationUnit("");
      setEvidenceApplicableTechnology("");
      await refreshProjectMaterialEvidence(materialId);
      setMaterials(await listMaterials(selectedProjectId));
      if (selectedScenarioId) {
        setMaterialSelection(await listMaterialSelectionCandidates(selectedProjectId, selectedScenarioId));
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    }
  }

  async function refreshProjectMaterialEvidence(materialId: string) {
    if (!selectedProjectId) return;
    setEvidenceLoadingMaterialId(materialId);
    try {
      const evidence = await listMaterialEvidence(selectedProjectId, materialId);
      setEvidenceByMaterialId((current) => ({ ...current, [materialId]: evidence }));
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setEvidenceLoadingMaterialId(null);
    }
  }

  async function loadEvidenceReviewHistory(materialId: string, evidenceId: string) {
    if (!selectedProjectId) return;
    setReviewHistoryLoadingIds((current) => current.includes(evidenceId) ? current : [...current, evidenceId]);
    try {
      const events = await listMaterialEvidenceReviews(selectedProjectId, materialId, evidenceId);
      setReviewEventsByEvidenceId((current) => ({ ...current, [evidenceId]: events }));
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setReviewHistoryLoadingIds((current) => current.filter((id) => id !== evidenceId));
    }
  }

  async function submitEvidenceReview(
    materialId: string,
    evidenceId: string,
    action: "ACCEPTED" | "REJECTED" | "SUPERSEDED",
  ) {
    if (!selectedProjectId) return;
    const note = reviewNotes[evidenceId]?.trim();
    if (!note) {
      setError("A reviewer rationale is required before changing evidence status.");
      return;
    }
    const checklistValues = reviewChecklists[evidenceId] ?? {};
    if (action === "ACCEPTED" && reviewChecklistLabels.some(([key]) => !checklistValues[key])) {
      setError("Complete each checklist item before accepting evidence.");
      return;
    }
    try {
      await reviewMaterialEvidence(
        selectedProjectId,
        materialId,
        evidenceId,
        action,
        (reviewCategories[evidenceId] ?? "unverified_or_incomplete") as
          | "experimental_measurement"
          | "validated_model_parameter"
          | "official_technical_model_results"
          | "demonstration_scale_observation"
          | "manufacturer_reported_data"
          | "literature_estimate"
          | "unverified_or_incomplete",
        note,
        checklistValues as Partial<MaterialEvidenceReviewChecklist>,
        supersedingEvidenceIds[evidenceId] || null,
      );
      await refreshProjectMaterialEvidence(materialId);
      if (selectedScenarioId) {
        setMaterialSelection(await listMaterialSelectionCandidates(selectedProjectId, selectedScenarioId));
        let assessment: MaterialSelectionAssessment | null = null;
        try {
          assessment = await getMaterialSelectionAssessment(selectedProjectId, selectedScenarioId);
        } catch (requestError) {
          if (!(requestError instanceof ApiError) || requestError.status !== 404) throw requestError;
        }
        setSavedAssessment(assessment);
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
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

  function toggleEvidenceComparison(evidenceId: string) {
    setSelectedEvidenceIds((current) => {
      if (current.includes(evidenceId)) return current.filter((id) => id !== evidenceId);
      if (current.length >= 20) return current;
      return [...current, evidenceId];
    });
  }

  async function compareSelectedEvidence() {
    if (!selectedProjectId || selectedEvidenceIds.length < 2) return;
    const selected = Object.values(evidenceByMaterialId)
      .flat()
      .filter((evidence) => selectedEvidenceIds.includes(evidence.id));
    const propertyKey = selected[0]?.property_key;
    if (!propertyKey) {
      setEvidenceComparisonResult({
        status: "INSUFFICIENT_EVIDENCE",
        reasons: ["Selected evidence has no canonical property key."],
        evidence: [],
      });
      return;
    }
    try {
      setEvidenceComparisonResult(
        await compareMaterialEvidence(selectedProjectId, propertyKey, selectedEvidenceIds),
      );
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    }
  }

  function toggleReferenceComparison(recordId: string) {
    setSelectedReferenceIds((current) => {
      if (current.includes(recordId)) return current.filter((id) => id !== recordId);
      if (current.length >= 4) return current;
      return [...current, recordId];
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
          <section className="material-selection surface-card" aria-labelledby="material-selection-title">
            <div className="surface-card__heading">
              <div>
                <div className="section-kicker">PROJECT + SCENARIO MATERIAL ASSESSMENT</div>
                <h2 id="material-selection-title">Technology-specific material selection</h2>
                <p>Eligibility gates are separate from ranking. Unknown evidence is never treated as a pass.</p>
              </div>
              <button
                className="button button--primary"
                type="button"
                onClick={() => void saveMaterialAssessment()}
                disabled={!selectedScenarioId || selectionLoading || assessingSelection}
              >
                {assessingSelection ? "Saving assessment…" : "Assess and save"}
              </button>
            </div>
            <label className="material-selection__scenario">
              <span>Scenario</span>
              <select
                aria-label="Select material assessment scenario"
                value={selectedScenarioId}
                onChange={(event) => setSelectedScenarioId(event.target.value)}
                disabled={scenarios.length === 0}
              >
                {scenarios.length === 0 && <option value="">No project scenarios available</option>}
                {scenarios.map((scenario) => (
                  <option key={scenario.id} value={scenario.id}>{scenario.name}</option>
                ))}
              </select>
            </label>
            {selectionError && (
              <div className="project-error" role="alert">
                <strong>Material assessment failed.</strong> {selectionError}
              </div>
            )}
            {!selectedScenarioId ? (
              <div className="pipeline-empty">Create a process scenario to assess materials against its selected technology and project basis.</div>
            ) : selectionLoading ? (
              <div className="pipeline-empty" role="status">Loading scenario-specific candidates and saved assessment…</div>
            ) : materialSelection ? (
              <>
                <div className="material-selection__basis">
                  <span><strong>Technology:</strong> {materialSelection.technology.name}</span>
                  <span><strong>Family / mode:</strong> {materialSelection.technology.family.replace(/_/g, " ")} / {materialSelection.technology.mode.replace(/_/g, " ")}</span>
                  <span><strong>Model:</strong> {materialSelection.model?.name ?? "No executable model registered"}</span>
                  <span><strong>Model status:</strong> {materialSelection.model?.validation_status ?? "unsupported"}</span>
                  {materialSelection.project_conditions.missing.map((missing) => (
                    <p className="dataset-warning" key={missing}>{missing}</p>
                  ))}
                </div>
                {materialSelection.physical_absorption_screen && (
                  <div className="material-selection__ranking" role="note">
                    <strong>Physical-solvent pressure screen: {materialSelection.physical_absorption_screen.status.replace(/_/g, " ")}</strong>
                    <span>{materialSelection.physical_absorption_screen.reason}</span>
                  </div>
                )}
                {savedAssessment && (
                  <div className={savedAssessment.is_stale ? "dataset-warning" : "reference-provenance"} role="status">
                    {savedAssessment.is_stale
                      ? `Saved assessment is stale: ${savedAssessment.stale_reason ?? "inputs changed"}. Reassess to refresh it.`
                      : `Persisted assessment ${savedAssessment.assessment_id.slice(0, 8)} · basis ${savedAssessment.basis_revision.slice(0, 12)}…`}
                  </div>
                )}
                <div className="material-selection__ranking" role="note">
                  <strong>{materialSelection.ranking.status.replace(/_/g, " ")}</strong>
                  <span>{materialSelection.ranking.reason}</span>
                  {materialSelection.ranking.recommended_candidate_id && (
                    <span>Recommended candidate: {materialSelection.ranking.recommended_candidate_id}</span>
                  )}
                </div>
                {materialSelection.candidates.length === 0 ? (
                  <div className="material-empty-inline">
                    <h3>No candidates with records in this technology family</h3>
                    <p>No material property or model-backed candidate is currently available. No placeholder properties are shown.</p>
                  </div>
                ) : (
                  <div className="material-selection__candidates">
                    {materialSelection.candidates.map((candidate) => {
                      const chosen = scenarios.find((scenario) => scenario.id === selectedScenarioId)?.material_id === candidate.material_id;
                      const acknowledged = unknownAcknowledgements[candidate.candidate_id] ?? false;
                      const qualification = candidate.material_qualification;
                      const candidateStage = candidate.assessment.model_compatibility.can_execute
                        ? "MODEL_READY_CANDIDATE"
                        : qualification?.status === "QUALIFIED"
                          ? "QUALIFIED_CANDIDATE"
                          : "SCREENING_CANDIDATE";
                      const canChoose = candidate.assessment.eligibility === "ELIGIBLE" ||
                        (candidate.assessment.eligibility === "UNKNOWN" && acknowledged);
                      return (
                        <article className="material-selection__candidate" key={candidate.candidate_id}>
                          <div className="surface-card__heading">
                            <div>
                              <div className="material-record__title">
                                <h3>{candidate.name}</h3>
                                <span className={`dataset-status material-selection__status material-selection__status--${candidate.assessment.eligibility.toLowerCase()}`}>
                                  {candidate.assessment.eligibility}
                                </span>
                                <span className="preview-badge">{candidateStage.replace(/_/g, " ")}</span>
                                {chosen && <span className="preview-badge">SELECTED</span>}
                              </div>
                              <small>{candidate.material_family.replace(/_/g, " ")} · {candidate.evidence_category.replace(/_/g, " ")} · review: {candidate.review_status.replace(/_/g, " ")}</small>
                            </div>
                            <button
                              className="button button--quiet"
                              type="button"
                              onClick={() => void chooseMaterial(candidate.candidate_id)}
                              disabled={!canChoose || candidate.assessment.eligibility === "FAIL" || selectingCandidateId !== null}
                            >
                              {selectingCandidateId === candidate.candidate_id ? "Selecting…" : chosen ? "Selected" : "Select"}
                            </button>
                          </div>
                          <p><strong>Model compatibility:</strong> {candidate.assessment.model_compatibility.validation_status} — {candidate.assessment.model_compatibility.reason}</p>
                          {qualification && (
                            <>
                              <p><strong>Evidence qualification:</strong> {qualification.status.replace(/_/g, " ")}</p>
                              {qualification.missing_properties.length > 0 && (
                                <p><strong>Missing qualification evidence:</strong> {qualification.missing_properties.join(", ")}</p>
                              )}
                              {qualification.unvalidated_numeric_properties.length > 0 && (
                                <p><strong>Unvalidated conversions:</strong> {qualification.unvalidated_numeric_properties.join(", ")}</p>
                              )}
                              {qualification.conflicts.map((conflict) => (
                                <p className="dataset-warning" key={`${conflict.property_key}-${conflict.evidence_ids.join("-")}`}>
                                  Conflicting accepted evidence for {conflict.property_key}: {conflict.reason}
                                </p>
                              ))}
                              {qualification.condition_mismatches.map((mismatch) => (
                                <p className="dataset-warning" key={`${mismatch.property_key}-${mismatch.evidence_ids.join("-")}`}>
                                  {mismatch.status.replace(/_/g, " ")} for {mismatch.property_key}: {mismatch.reasons.join(" ")}
                                </p>
                              ))}
                            </>
                          )}
                          {candidate.assessment.missing_model_properties.length > 0 && (
                            <p><strong>Missing model inputs:</strong> {candidate.assessment.missing_model_properties.join(", ")}</p>
                          )}
                          {candidate.properties.length > 0 && (
                            <div className="material-selection__properties">
                              {candidate.properties.map((property, index) => (
                                <span key={`${property.label}-${index}`}>
                                  <strong>{property.label}:</strong> {property.value === null || property.value === undefined || property.value === "" ? "Not stated" : String(property.value)}
                                  {property.unit ? ` ${property.unit}` : " · unit unavailable"}
                                </span>
                              ))}
                            </div>
                          )}
                          <ul className="material-selection__constraints">
                            {candidate.assessment.constraints.map((constraint) => (
                              <li key={constraint.constraint}>
                                <strong>{constraint.status}</strong> · {constraint.constraint.replace(/_/g, " ")}: {constraint.reason}
                              </li>
                            ))}
                          </ul>
                          <details className="material-selection__evidence">
                            <summary>Source details and assessment evidence</summary>
                            <p>{candidate.source_title ?? "Source title unavailable"}{candidate.source_reference ? ` · ${candidate.source_reference}` : ""}</p>
                            {candidate.source_url && <a href={candidate.source_url} target="_blank" rel="noreferrer">Open source</a>}
                            {candidate.warnings.map((warning) => <p className="dataset-warning" key={warning}>{warning}</p>)}
                            {candidate.assessment.evidence.map((entry, index) => (
                              <p key={`${String(entry.id ?? index)}`}>
                                {String(entry.property_name ?? "Property")}: {String(entry.raw_value ?? "Not stated")} {String(entry.raw_unit ?? "")}
                                {entry.source_title ? ` · ${String(entry.source_title)}` : ""}
                                {entry.source_location ? ` · ${String(entry.source_location)}` : ""}
                                {entry.source_url ? ` · ${String(entry.source_url)}` : ""}
                              </p>
                            ))}
                            {candidate.assessment.eligibility === "UNKNOWN" && (
                              <label className="material-selection__override">
                                <input
                                  type="checkbox"
                                  checked={acknowledged}
                                  onChange={(event) => setUnknownAcknowledgements((current) => ({
                                    ...current,
                                    [candidate.candidate_id]: event.target.checked,
                                  }))}
                                />
                                Advanced Settings: acknowledge unknown critical constraints to attach this material; this does not make it eligible or ranked.
                              </label>
                            )}
                          </details>
                        </article>
                      );
                    })}
                  </div>
                )}
              </>
            ) : null}
          </section>

          <details className="material-advanced-settings">
            <summary>Advanced Settings · manual material properties and dataset imports</summary>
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
              <label className="field-label" htmlFor="material-family">Material family</label>
              <select
                id="material-family"
                value={materialFamily}
                onChange={(event) => setMaterialFamily(event.target.value as Material["material_family"])}
              >
                <option value="unclassified">Unclassified</option>
                <option value="chemical_absorption">Chemical absorption solvent</option>
                <option value="physical_absorption">Physical absorption solvent</option>
                <option value="adsorbent">Solid adsorbent</option>
                <option value="membrane">Membrane material</option>
                <option value="calcium_looping">Calcium-looping sorbent</option>
              </select>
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
          </details>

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
                {[...materials]
                  .sort((left, right) =>
                    left.material_family.localeCompare(right.material_family)
                    || left.name.localeCompare(right.name),
                  )
                  .map((material, index, ordered) => (
                  <Fragment key={material.id}>
                  {(index === 0 || ordered[index - 1]?.material_family !== material.material_family) && (
                    <h3 className="material-family-heading">{material.material_family.replace(/_/g, " ")}</h3>
                  )}
                  <article className="material-record">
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
                        <details
                          className="material-selection__evidence"
                          onToggle={(event) => {
                            if (event.currentTarget.open && evidenceByMaterialId[material.id] === undefined) {
                              void refreshProjectMaterialEvidence(material.id);
                            }
                          }}
                        >
                          <summary>Advanced Settings · source-conditioned property evidence</summary>
                          {evidenceLoadingMaterialId === material.id ? (
                            <p role="status">Loading source evidence…</p>
                          ) : (evidenceByMaterialId[material.id] ?? []).map((evidence) => (
                            <div className="material-evidence-record" key={evidence.id}>
                            <label className="material-record__compare">
                              <input
                                type="checkbox"
                                checked={selectedEvidenceIds.includes(evidence.id)}
                                onChange={() => toggleEvidenceComparison(evidence.id)}
                                disabled={!selectedEvidenceIds.includes(evidence.id) && selectedEvidenceIds.length >= 20}
                              />
                              Compare this evidence ({evidence.property_key ?? "unmapped property"})
                            </label>
                              <p>
                                <strong>{evidence.property_name} · {evidence.lifecycle_status.replace(/_/g, " ")}:</strong> {evidence.raw_value}
                                {evidence.raw_unit ? ` ${evidence.raw_unit}` : ""}
                              </p>
                              <p>
                                Source-reported: {evidence.raw_value}{evidence.raw_unit ? ` ${evidence.raw_unit}` : " · unit unavailable"}
                                {evidence.normalized_value !== null
                                  ? ` · normalized: ${evidence.normalized_value} ${evidence.normalized_unit ?? "unit unavailable"}`
                                  : " · normalized value unavailable"}
                                {evidence.conversion_validation_status !== "not_provided"
                                  ? ` · conversion ${evidence.conversion_validation_status}${evidence.normalization_method ? ` (${evidence.normalization_method})` : ""}`
                                  : ""}
                              </p>
                              {evidence.derived_value !== null && (
                                <p>
                                  Derived: {evidence.derived_value} {evidence.derived_unit ?? "unit unavailable"}
                                  {evidence.derivation_equation ? ` · equation ${evidence.derivation_equation}` : ""}
                                  {evidence.derivation_input_evidence_ids?.length
                                    ? ` · inputs ${evidence.derivation_input_evidence_ids.join(", ")}`
                                    : ""}
                                  {evidence.derivation_assumptions?.length
                                    ? ` · assumptions ${evidence.derivation_assumptions.join("; ")}`
                                    : ""}
                                </p>
                              )}
                              <p>
                                {evidence.source?.source_title ?? evidence.source_title ?? "Source title unavailable"}
                                {evidence.source?.authors ? ` · ${evidence.source.authors}` : evidence.source_authors ? ` · ${evidence.source_authors}` : ""}
                                {evidence.source?.organization ? ` · ${evidence.source.organization}` : ""}
                                {evidence.source?.publication_year ? ` · ${evidence.source.publication_year}` : ""}
                                {evidence.source?.version ? ` · version ${evidence.source.version}` : ""}
                                {evidence.source_location ? ` · ${evidence.source_location}` : ""}
                                {evidence.source_doi ? ` · DOI ${evidence.source_doi}` : ""}
                                {evidence.source_url ? ` · ${evidence.source_url}` : ""}
                                {evidence.source?.document_access_status ? ` · access ${evidence.source.document_access_status.replace(/_/g, " ")}` : ""}
                              </p>
                              <p>
                                Review: {evidence.review_status.replace(/_/g, " ")} · category: {evidence.evidence_category.replace(/_/g, " ")}
                                {evidence.review_note ? ` · ${evidence.review_note}` : ""}
                                {evidence.reviewed_at ? ` · reviewed ${new Date(evidence.reviewed_at).toLocaleString()}` : ""}
                                {evidence.conditions && Object.keys(evidence.conditions).length > 0 ? ` · conditions ${JSON.stringify(evidence.conditions)}` : ""}
                                {evidence.validity_range && Object.keys(evidence.validity_range).length > 0 ? ` · validity ${JSON.stringify(evidence.validity_range)}` : ""}
                                {evidence.measurement_method ? ` · method ${evidence.measurement_method}` : ""}
                                {evidence.measurement_temperature.value !== null ? ` · temperature ${evidence.measurement_temperature.value} ${evidence.measurement_temperature.unit ?? ""}` : ""}
                                {evidence.measurement_pressure.value !== null ? ` · pressure ${evidence.measurement_pressure.value} ${evidence.measurement_pressure.unit ?? ""} ${evidence.measurement_pressure.basis ?? ""}` : ""}
                                {evidence.gas_mixture_type ? ` · ${evidence.gas_mixture_type.replace(/_/g, " ")}` : ""}
                                {evidence.humidity.value !== null ? ` · humidity ${evidence.humidity.value} ${evidence.humidity.unit ?? ""}` : ""}
                                {evidence.concentration_basis ? ` · basis ${evidence.concentration_basis}` : ""}
                                {evidence.operating_mode ? ` · mode ${evidence.operating_mode}` : ""}
                                {evidence.cycle_number !== null ? ` · cycle ${evidence.cycle_number}` : ""}
                              </p>
                              {evidence.supporting_excerpt && <blockquote>{evidence.supporting_excerpt}</blockquote>}
                              {evidence.warnings.map((warning) => <p className="dataset-warning" key={warning}>{warning}</p>)}
                              <details
                                onToggle={(event) => {
                                  if (event.currentTarget.open && reviewEventsByEvidenceId[evidence.id] === undefined) {
                                    void loadEvidenceReviewHistory(material.id, evidence.id);
                                  }
                                }}
                              >
                                <summary>Review audit history</summary>
                                {reviewHistoryLoadingIds.includes(evidence.id) ? (
                                  <p role="status">Loading review history…</p>
                                ) : (reviewEventsByEvidenceId[evidence.id] ?? []).length === 0 ? (
                                  <p>No reviewer actions recorded.</p>
                                ) : (reviewEventsByEvidenceId[evidence.id] ?? []).map((event) => (
                                  <p key={event.id}>
                                    {event.created_at} · {event.action} by reviewer {event.reviewer_id} · {event.rationale}
                                    {Object.keys(event.checklist).length > 0 ? ` · checklist ${JSON.stringify(event.checklist)}` : ""}
                                  </p>
                                ))}
                              </details>
                              {isScientificReviewer && (
                                <div className="material-evidence-review">
                                  <label>
                                    <span>Reviewed evidence category</span>
                                    <select
                                      value={reviewCategories[evidence.id] ?? evidence.evidence_category}
                                      onChange={(event) => setReviewCategories((current) => ({ ...current, [evidence.id]: event.target.value }))}
                                    >
                                      <option value="experimental_measurement">Experimental measurement</option>
                                      <option value="validated_model_parameter">Validated model parameter</option>
                                      <option value="official_technical_model_results">Official technical-model result</option>
                                      <option value="demonstration_scale_observation">Demonstration-scale observation</option>
                                      <option value="manufacturer_reported_data">Manufacturer-reported data</option>
                                      <option value="literature_estimate">Literature estimate</option>
                                      <option value="unverified_or_incomplete">Unverified / incomplete</option>
                                    </select>
                                  </label>
                                  <label>
                                    <span>Reviewer rationale</span>
                                    <input
                                      value={reviewNotes[evidence.id] ?? evidence.review_note ?? ""}
                                      onChange={(event) => setReviewNotes((current) => ({ ...current, [evidence.id]: event.target.value }))}
                                      placeholder="Record the decision and limitations"
                                    />
                                  </label>
                                  <fieldset className="material-evidence-review__checklist">
                                    <legend>Evidence review checklist</legend>
                                    {reviewChecklistLabels.map(([key, label]) => (
                                      <label key={key}>
                                        <span>{label}</span>
                                        <select
                                          value={reviewChecklists[evidence.id]?.[key] ?? ""}
                                          onChange={(event) => {
                                            const selected = event.target.value as
                                              | "pass"
                                              | "fail"
                                              | "not_applicable"
                                              | "";
                                            setReviewChecklists((current) => {
                                              const next = { ...(current[evidence.id] ?? {}) };
                                              if (selected) next[key] = selected;
                                              else delete next[key];
                                              return { ...current, [evidence.id]: next };
                                            });
                                          }}
                                        >
                                          <option value="">Select review result</option>
                                          <option value="pass">Pass</option>
                                          <option value="fail">Fail</option>
                                          <option value="not_applicable">Not applicable</option>
                                        </select>
                                      </label>
                                    ))}
                                  </fieldset>
                                  {evidence.lifecycle_status !== "ACCEPTED" && (
                                    <button
                                      className="button button--quiet"
                                      type="button"
                                      onClick={() => void submitEvidenceReview(material.id, evidence.id, "ACCEPTED")}
                                    >
                                      Accept evidence
                                    </button>
                                  )}
                                  <button
                                    className="button button--quiet"
                                    type="button"
                                    onClick={() => void submitEvidenceReview(material.id, evidence.id, "REJECTED")}
                                  >
                                    Reject evidence
                                  </button>
                                  {evidence.lifecycle_status !== "SUPERSEDED" && (
                                    <label>
                                      <span>Accepted replacement evidence</span>
                                      <select
                                        value={supersedingEvidenceIds[evidence.id] ?? ""}
                                        onChange={(event) => setSupersedingEvidenceIds((current) => ({
                                          ...current,
                                          [evidence.id]: event.target.value,
                                        }))}
                                      >
                                        <option value="">Select matching accepted evidence</option>
                                        {(evidenceByMaterialId[material.id] ?? [])
                                          .filter((other) =>
                                            other.id !== evidence.id
                                            && other.lifecycle_status === "ACCEPTED"
                                            && other.property_key === evidence.property_key,
                                          )
                                          .map((other) => (
                                            <option key={other.id} value={other.id}>
                                              {other.raw_value} {other.raw_unit ?? ""} · {other.source_title ?? other.source?.source_title ?? other.id}
                                            </option>
                                          ))}
                                      </select>
                                      <button
                                        className="button button--quiet"
                                        type="button"
                                        disabled={!supersedingEvidenceIds[evidence.id]}
                                        onClick={() => void submitEvidenceReview(material.id, evidence.id, "SUPERSEDED")}
                                      >
                                        Supersede evidence
                                      </button>
                                    </label>
                                  )}
                                </div>
                              )}
                            </div>
                          ))}
                          <form
                            className="material-evidence-form"
                            onSubmit={(event) => {
                              event.preventDefault();
                              void submitEvidence(material.id);
                            }}
                          >
                            <strong>Add one sourced property observation</strong>
                            <p>Original values are preserved. Conversion is recorded separately and accepted evidence always requires an authorized reviewer. Registering bibliographic details does not retrieve or verify a document.</p>
                            <div className="material-evidence-form__grid">
                              <label><span>Property name</span><input required value={evidencePropertyName} onChange={(event) => setEvidencePropertyName(event.target.value)} /></label>
                              <label><span>Original value</span><input required value={evidenceRawValue} onChange={(event) => setEvidenceRawValue(event.target.value)} /></label>
                              <label><span>Original unit</span><input value={evidenceRawUnit} onChange={(event) => setEvidenceRawUnit(event.target.value)} /></label>
                              <label><span>Normalized value (optional)</span><input type="number" step="any" value={evidenceNormalizedValue} onChange={(event) => setEvidenceNormalizedValue(event.target.value)} /></label>
                              <label><span>Normalized unit</span><input value={evidenceNormalizedUnit} onChange={(event) => setEvidenceNormalizedUnit(event.target.value)} /></label>
                              <label><span>Applicable process mode</span><input value={evidenceApplicableTechnology} onChange={(event) => setEvidenceApplicableTechnology(event.target.value)} placeholder="e.g. psa, vsa, tsa" /></label>
                              <label><span>Source title</span><input required={Boolean(evidenceSourceType || evidenceSourceDoi || evidenceSourceUrl)} value={evidenceSourceTitle} onChange={(event) => setEvidenceSourceTitle(event.target.value)} /></label>
                              <label>
                                <span>Source type</span>
                                <select
                                  required={Boolean(evidenceSourceTitle.trim() || evidenceSourceDoi.trim() || evidenceSourceUrl.trim())}
                                  value={evidenceSourceType}
                                  onChange={(event) => setEvidenceSourceType(event.target.value)}
                                >
                                  <option value="">Select source type</option>
                                  <option value="peer_reviewed_paper">Peer-reviewed paper</option>
                                  <option value="technical_report">Technical report</option>
                                  <option value="institutional_dataset">Institutional dataset</option>
                                  <option value="workbook">Workbook</option>
                                  <option value="manufacturer_data">Manufacturer data</option>
                                  <option value="other">Other</option>
                                </select>
                              </label>
                              <label><span>Publisher</span><input value={evidenceSourcePublisher} onChange={(event) => setEvidenceSourcePublisher(event.target.value)} /></label>
                              <label><span>Authors</span><input value={evidenceSourceAuthors} onChange={(event) => setEvidenceSourceAuthors(event.target.value)} /></label>
                              <label><span>DOI</span><input value={evidenceSourceDoi} onChange={(event) => setEvidenceSourceDoi(event.target.value)} /></label>
                              <label><span>Source URL</span><input type="url" value={evidenceSourceUrl} onChange={(event) => setEvidenceSourceUrl(event.target.value)} /></label>
                              <label><span>Publication year</span><input type="number" min={1600} max={2200} value={evidenceSourceYear} onChange={(event) => setEvidenceSourceYear(event.target.value)} /></label>
                              <label><span>Version / edition</span><input value={evidenceSourceVersion} onChange={(event) => setEvidenceSourceVersion(event.target.value)} /></label>
                              <label><span>Document access status</span>
                                <select value={evidenceDocumentAccess} onChange={(event) => setEvidenceDocumentAccess(event.target.value)}>
                                  <option value="not_checked">Not checked</option>
                                  <option value="accessible_document">Accessible document</option>
                                  <option value="metadata_only">Metadata only</option>
                                  <option value="abstract_only">Abstract only</option>
                                  <option value="paywalled">Paywalled</option>
                                  <option value="inaccessible">Inaccessible</option>
                                  <option value="available_local_file">Available local file</option>
                                </select>
                              </label>
                              <label><span>License / access note</span><input value={evidenceSourceLicense} onChange={(event) => setEvidenceSourceLicense(event.target.value)} /></label>
                              <label><span>Page / table / figure / equation</span><input value={evidenceSourceLocation} onChange={(event) => setEvidenceSourceLocation(event.target.value)} /></label>
                              <label><span>Supporting excerpt (optional)</span><textarea maxLength={5000} value={evidenceSupportingExcerpt} onChange={(event) => setEvidenceSupportingExcerpt(event.target.value)} /></label>
                              <label><span>Measurement method</span><input value={evidenceMeasurementMethod} onChange={(event) => setEvidenceMeasurementMethod(event.target.value)} /></label>
                              <label><span>Measurement temperature</span><input type="number" step="any" value={evidenceMeasurementTemperature} onChange={(event) => setEvidenceMeasurementTemperature(event.target.value)} /></label>
                              <label><span>Temperature unit</span><input value={evidenceMeasurementTemperatureUnit} onChange={(event) => setEvidenceMeasurementTemperatureUnit(event.target.value)} /></label>
                              <label><span>Measurement pressure</span><input type="number" step="any" value={evidenceMeasurementPressure} onChange={(event) => setEvidenceMeasurementPressure(event.target.value)} /></label>
                              <label><span>Pressure unit</span><input value={evidenceMeasurementPressureUnit} onChange={(event) => setEvidenceMeasurementPressureUnit(event.target.value)} /></label>
                              <label><span>Pressure basis</span><input value={evidencePressureBasis} onChange={(event) => setEvidencePressureBasis(event.target.value)} placeholder="e.g. feed, permeate, partial" /></label>
                              <label><span>Gas measurement type</span>
                                <select value={evidenceGasMixtureType} onChange={(event) => setEvidenceGasMixtureType(event.target.value)}>
                                  <option value="">Not stated</option>
                                  <option value="pure_gas">Pure gas</option>
                                  <option value="mixed_gas">Mixed gas</option>
                                </select>
                              </label>
                              <label><span>Feed / gas composition JSON</span><textarea value={evidenceGasComposition} onChange={(event) => setEvidenceGasComposition(event.target.value)} /></label>
                              <label><span>Humidity</span><input type="number" step="any" value={evidenceHumidity} onChange={(event) => setEvidenceHumidity(event.target.value)} /></label>
                              <label><span>Humidity unit</span><input value={evidenceHumidityUnit} onChange={(event) => setEvidenceHumidityUnit(event.target.value)} /></label>
                              <label><span>Concentration basis</span><input value={evidenceConcentrationBasis} onChange={(event) => setEvidenceConcentrationBasis(event.target.value)} placeholder="e.g. wt%, mass fraction, molarity" /></label>
                              <label><span>Operating mode</span><input value={evidenceOperatingMode} onChange={(event) => setEvidenceOperatingMode(event.target.value)} placeholder="e.g. psa, vsa, tsa" /></label>
                              <label><span>Cycle number</span><input type="number" min={0} step={1} value={evidenceCycleNumber} onChange={(event) => setEvidenceCycleNumber(event.target.value)} /></label>
                              <label><span>Test duration</span><input type="number" min={0} step="any" value={evidenceTestDuration} onChange={(event) => setEvidenceTestDuration(event.target.value)} /></label>
                              <label><span>Duration unit</span><input value={evidenceTestDurationUnit} onChange={(event) => setEvidenceTestDurationUnit(event.target.value)} /></label>
                              <label><span>Uncertainty JSON</span><textarea value={evidenceUncertainty} onChange={(event) => setEvidenceUncertainty(event.target.value)} /></label>
                              <label><span>Measurement conditions JSON</span><textarea value={evidenceConditions} onChange={(event) => setEvidenceConditions(event.target.value)} /></label>
                              <label><span>Validity range JSON</span><textarea value={evidenceValidityRange} onChange={(event) => setEvidenceValidityRange(event.target.value)} /></label>
                            </div>
                            <button className="button button--quiet" type="submit">Register source and save unreviewed evidence</button>
                          </form>
                        </details>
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
                  </Fragment>
                ))}
              </div>
            )}
          </section>

          {selectedEvidenceIds.length > 0 && (
           <section className="material-comparison surface-card" aria-labelledby="evidence-comparison-title">
             <div className="surface-card__heading">
               <div>
                 <div className="section-kicker">EVIDENCE COMPARABILITY</div>
                 <h2 id="evidence-comparison-title">Compare reviewed measurements</h2>
                 <p>Matching units alone do not establish comparability. Conditions and measurement basis are checked.</p>
               </div>
               <button
                 className="button button--primary"
                 type="button"
                 onClick={() => void compareSelectedEvidence()}
                 disabled={selectedEvidenceIds.length < 2}
               >
                 Compare evidence ({selectedEvidenceIds.length})
               </button>
             </div>
             {evidenceComparisonResult && (
               <div className="material-selection__ranking" role="status">
                 <strong>{String(evidenceComparisonResult.status ?? "INSUFFICIENT_EVIDENCE").replace(/_/g, " ")}</strong>
                 {Array.isArray(evidenceComparisonResult.reasons) && evidenceComparisonResult.reasons.map((reason) => (
                   <span key={String(reason)}>{String(reason)}</span>
                 ))}
                 {Array.isArray(evidenceComparisonResult.evidence) && evidenceComparisonResult.evidence.map((entry, index) => {
                   const row = entry as Record<string, unknown>;
                   return (
                     <p key={String(row.id ?? index)}>
                       {String(row.raw_value ?? "Not stated")} {String(row.raw_unit ?? "unit unavailable")}
                       {row.normalized_value !== null && row.normalized_value !== undefined
                         ? ` · normalized ${String(row.normalized_value)} ${String(row.normalized_unit ?? "unit unavailable")}`
                         : ""}
                       {row.source_location ? ` · ${String(row.source_location)}` : ""}
                       {row.uncertainty ? ` · uncertainty ${JSON.stringify(row.uncertainty)}` : ""}
                     </p>
                   );
                 })}
               </div>
             )}
           </section>
          )}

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

          <section className="material-records surface-card" aria-labelledby="material-reference-title">
            <div className="surface-card__heading">
              <div>
                <div className="section-kicker">SHARED ENGINEERING REFERENCE · SOLVENT PROPERTIES</div>
                <h2 id="material-reference-title">Reference material candidates</h2>
                <p>
                  These workbook rows are reference data, not project measurements. Values and units
                  remain as recorded, and review status is shown rather than presumed.
                </p>
              </div>
              <span className="preview-badge">{referenceMaterials.length} ROWS</span>
            </div>
            <label className="reference-search">
              <span>Search reference solvents</span>
              <input
                type="search"
                value={referenceSearch}
                onChange={(event) => setReferenceSearch(event.target.value)}
                placeholder="Search solvent name or recorded properties"
              />
            </label>
            {referenceError && (
              <div className="project-error" role="alert">
                <strong>Reference records could not be loaded.</strong> {referenceError}
              </div>
            )}
            {referenceLoading ? (
              <div className="pipeline-empty" role="status">Loading source-reported solvent reference rows…</div>
            ) : filteredReferenceMaterials.length === 0 ? (
              <div className="material-empty-inline">
                <h3>No matching reference solvent rows</h3>
                <p>{referenceMaterials.length === 0 ? "No current solvent-property rows are available in the reference library." : "Adjust the search to find a reference candidate."}</p>
              </div>
            ) : (
              <div className="material-record-list">
                {filteredReferenceMaterials.map((record) => {
                  const name = String(referenceCell(record, "Solvent System") ?? "Unnamed reference material");
                  return (
                    <article className="material-record" key={record.id}>
                      <div className="material-record__main">
                        <label className="material-record__compare">
                          <input
                            type="checkbox"
                            checked={selectedReferenceIds.includes(record.id)}
                            onChange={() => toggleReferenceComparison(record.id)}
                            disabled={!selectedReferenceIds.includes(record.id) && selectedReferenceIds.length >= 4}
                          />
                          Compare
                        </label>
                        <div>
                          <h3>{name}</h3>
                          <div className="material-property-list">
                            {record.column_names.map((columnName, index) => {
                              if (!columnName || columnName === "Solvent System" || columnName === "Exact Reference & URL") return null;
                              const value = record.raw_values[index];
                              return (
                                <span key={columnName}>
                                  <strong>{columnName}:</strong> {value === null || value === undefined || value === "" ? "Not stated" : String(value)}
                                </span>
                              );
                            })}
                          </div>
                          <p className="reference-provenance">
                            {String(referenceCell(record, "Exact Reference & URL") ?? "No source reference stated")}
                          </p>
                          <small className="reference-provenance">
                            {record.source_filename} · {record.worksheet_name} row {record.source_row_number}
                            {" · "}review status: {record.review_status.replace(/_/g, " ")}
                          </small>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          {selectedReferenceMaterials.length > 1 && (
            <section className="material-comparison surface-card" aria-labelledby="reference-material-comparison-title">
              <div className="surface-card__heading">
                <div>
                  <div className="section-kicker">REFERENCE ROWS · AS RECORDED</div>
                  <h2 id="reference-material-comparison-title">Reference candidate comparison</h2>
                </div>
                <span className="preview-badge">NO UNIT CONVERSIONS</span>
              </div>
              <div className="material-comparison__table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Reference field</th>
                      {selectedReferenceMaterials.map((record) => (
                        <th key={record.id} scope="col">
                          {String(referenceCell(record, "Solvent System") ?? "Unnamed")}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(selectedReferenceMaterials[0]?.column_names ?? [])
                      .filter((name): name is string => Boolean(name) && name !== "Solvent System")
                      .map((columnName) => (
                        <tr key={columnName}>
                          <th scope="row">{columnName}</th>
                          {selectedReferenceMaterials.map((record) => {
                            const value = referenceCell(record, columnName);
                            return (
                              <td key={`${record.id}-${columnName}`}>
                                {value === null || value === undefined || value === "" ? "Not stated" : String(value)}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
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
