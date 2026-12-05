import { useEffect, useState, type FormEvent } from "react";
import {
  createScientificParameter,
  downloadScientificParameterExport,
  downloadScientificParameterTemplate,
  getApiErrorMessage,
  getDataGapReport,
  getEngineeringDesignBasis,
  getScientificValidationReport,
  getScientificDataCatalogue,
  getScientificCohortReconciliation,
  importScientificParameters,
  listEngineeringReferenceRecords,
  listEngineeringReferenceWorkbooks,
  listProcessScenarios,
  listReferenceCases,
  listScientificParameterTemplates,
  listScientificParameters,
  reviewScientificParameter,
  runEngineeringCalculation,
  saveEngineeringDesignBasisVersion,
  type DataGapReport,
  type DesignBasisField,
  type DesignBasisResponse,
  type EngineeringCalculationType,
  type EngineeringReferenceRecord,
  type EngineeringReferenceWorkbook,
  type LiteratureReferenceCase,
  type ProcessScenario,
  type Project,
  type ScientificEvidenceStatus,
  type ScientificParameter,
  type ScientificParameterTemplate,
  type ScientificSourceClassification,
} from "./api";

type FoundationTab =
  | "registry"
  | "literature"
  | "reference-library"
  | "basis"
  | "gaps"
  | "calculations"
  | "templates"
  | "validation";

interface ScientificFoundationProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  isScientificReviewer: boolean;
}

interface ParameterDraft {
  parameter_name: string;
  description: string;
  value: string;
  value_type: "numeric" | "qualitative";
  unit: string;
  source_classification: ScientificSourceClassification;
  literature_reference_case_id: string;
  source_doi: string;
  document_identifier: string;
  source_url: string;
  source_location: string;
  acquisition_method: string;
  confidence: "high" | "medium" | "low" | "unassessed";
  calculation_run_id: string;
  context_json: string;
  limitations: string;
  notes: string;
}

const SOURCE_OPTIONS: Array<{
  value: ScientificSourceClassification;
  label: string;
}> = [
  { value: "experimental_literature", label: "Experimental literature" },
  { value: "industrial_measurement", label: "Industrial measurement" },
  { value: "equipment_vendor_specification", label: "Equipment/vendor specification" },
  { value: "engineering_assumption", label: "Engineering assumption" },
  { value: "user_provided", label: "User-provided input" },
  { value: "calculated", label: "Calculated value" },
];

const EMPTY_PARAMETER: ParameterDraft = {
  parameter_name: "",
  description: "",
  value: "",
  value_type: "numeric",
  unit: "",
  source_classification: "user_provided",
  literature_reference_case_id: "",
  source_doi: "",
  document_identifier: "",
  source_url: "",
  source_location: "",
  acquisition_method: "",
  confidence: "unassessed",
  calculation_run_id: "",
  context_json: "{}",
  limitations: "",
  notes: "",
};

const TABS: Array<{ id: FoundationTab; label: string }> = [
  { id: "registry", label: "Scientific Data Registry" },
  { id: "literature", label: "Literature & Evidence" },
  { id: "reference-library", label: "Engineering Reference Library" },
  { id: "basis", label: "Engineering Design Basis" },
  { id: "gaps", label: "Data Gaps" },
  { id: "calculations", label: "Engineering Calculations" },
  { id: "templates", label: "Data Acquisition" },
  { id: "validation", label: "Scientific Validation" },
];

const REFERENCE_PAGE_SIZE = 25;

function emptyField(required: boolean): DesignBasisField {
  return {
    value: null,
    unit: null,
    status: "missing",
    required,
    source_classification: null,
    source_reference: null,
    doi: null,
    document_identifier: null,
    source_url: null,
    source_location: null,
    acquisition_method: null,
    scientific_parameter_id: null,
    acquisition_status: "not_started",
    responsible_party: null,
    evidence_note: null,
    notes: null,
  };
}

function asText(value: string | null | undefined): string {
  return value ?? "";
}

function sourceStatus(source: ScientificSourceClassification): Exclude<
  ScientificEvidenceStatus,
  "verified" | "partially_verified"
> {
  if (source === "experimental_literature") return "literature_derived";
  if (source === "industrial_measurement") return "measured";
  if (source === "equipment_vendor_specification") return "literature_derived";
  if (source === "engineering_assumption") return "assumed";
  if (source === "calculated") return "calculated";
  return "unverified";
}

function statusLabel(status: ScientificEvidenceStatus): string {
  return status.replace(/_/g, " ");
}

function formatDetail(value: unknown): string {
  if (typeof value === "string") return value;
  if (value === null || value === undefined) return "Not recorded";
  return JSON.stringify(value);
}

export default function ScientificFoundation({
  projects,
  selectedProjectId,
  onSelectProject,
  activeScenarioId,
  onSelectActiveScenario,
  onUnsavedChangesChange,
  isScientificReviewer,
}: ScientificFoundationProps) {
  const [tab, setTab] = useState<FoundationTab>("registry");
  const [basis, setBasis] = useState<DesignBasisResponse | null>(null);
  const [basisDraft, setBasisDraft] = useState<
    Record<string, Record<string, DesignBasisField>>
  >({});
  const [parameters, setParameters] = useState<ScientificParameter[]>([]);
  const [references, setReferences] = useState<LiteratureReferenceCase[]>([]);
  const [referenceWorkbooks, setReferenceWorkbooks] = useState<EngineeringReferenceWorkbook[]>([]);
  const [referenceRecords, setReferenceRecords] = useState<EngineeringReferenceRecord[]>([]);
  const [referenceDomain, setReferenceDomain] = useState("all");
  const [referenceSourceFilename, setReferenceSourceFilename] = useState("");
  const [referenceWorksheetName, setReferenceWorksheetName] = useState("");
  const [referenceSearch, setReferenceSearch] = useState("");
  const [referenceTotal, setReferenceTotal] = useState(0);
  const [referenceOffset, setReferenceOffset] = useState(0);
  const [referenceCatalogLoading, setReferenceCatalogLoading] = useState(true);
  const [referenceRecordsLoading, setReferenceRecordsLoading] = useState(true);
  const [referenceCatalogError, setReferenceCatalogError] = useState<string | null>(null);
  const [referenceRecordsError, setReferenceRecordsError] = useState<string | null>(null);
  const [referenceReload, setReferenceReload] = useState(0);
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [gapReport, setGapReport] = useState<DataGapReport | null>(null);
  const [templates, setTemplates] = useState<ScientificParameterTemplate[]>([]);
  const [draft, setDraft] = useState<ParameterDraft>(EMPTY_PARAMETER);
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [selectedTemplate, setSelectedTemplate] =
    useState<ScientificParameterTemplate["name"]>("adsorption_experiment");
  const [csvContent, setCsvContent] = useState("");
  const [csvFileName, setCsvFileName] = useState("");
  const [validationReport, setValidationReport] = useState<Record<string, unknown> | null>(null);
  const [dataCatalogue, setDataCatalogue] = useState<Record<string, unknown> | null>(null);
  const [cohortReconciliation, setCohortReconciliation] = useState<Record<string, unknown> | null>(null);
  const [selectedScenarioId, setSelectedScenarioId] = useState("");
  const [latestCalculation, setLatestCalculation] = useState<{
    type: EngineeringCalculationType;
    status: "ready" | "blocked";
    missing: string[];
    warnings: string[];
    results: Record<string, unknown>;
  } | null>(null);
  const [basisDirty, setBasisDirty] = useState(false);
  const [parameterDirty, setParameterDirty] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const selectedScenario = scenarios.find(
    (scenario) => scenario.id === selectedScenarioId,
  );
  const isDirty = basisDirty || parameterDirty;

  useEffect(() => {
    let active = true;
    setReferenceCatalogLoading(true);
    setReferenceCatalogError(null);
    void listEngineeringReferenceWorkbooks()
      .then((workbooks) => {
        if (active) setReferenceWorkbooks(workbooks);
      })
      .catch((loadError: unknown) => {
        if (active) setReferenceCatalogError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setReferenceCatalogLoading(false);
      });
    return () => {
      active = false;
    };
  }, [referenceReload]);

  useEffect(() => {
    let active = true;
    setReferenceRecordsLoading(true);
    setReferenceRecordsError(null);
    void listEngineeringReferenceRecords({
      reference_domain: referenceDomain === "all" ? undefined : referenceDomain,
      source_filename: referenceSourceFilename || undefined,
      worksheet_name: referenceWorksheetName || undefined,
      search: referenceSearch.trim() || undefined,
      offset: referenceOffset,
      limit: REFERENCE_PAGE_SIZE,
    })
      .then((page) => {
        if (!active) return;
        setReferenceRecords(page.items);
        setReferenceTotal(page.total);
      })
      .catch((loadError: unknown) => {
        if (!active) return;
        setReferenceRecords([]);
        setReferenceTotal(0);
        setReferenceRecordsError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setReferenceRecordsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [
    referenceDomain,
    referenceOffset,
    referenceReload,
    referenceSearch,
    referenceSourceFilename,
    referenceWorksheetName,
  ]);

  useEffect(() => {
    const source = `scientific-foundation:${selectedProjectId ?? "none"}`;
    onUnsavedChangesChange(source, isDirty);
    return () => onUnsavedChangesChange(source, false);
  }, [isDirty, onUnsavedChangesChange, selectedProjectId]);

  useEffect(() => {
    let active = true;
    if (!selectedProjectId) {
      setBasis(null);
      setBasisDraft({});
      setParameters([]);
      setReferences([]);
      setScenarios([]);
      setGapReport(null);
      setTemplates([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    Promise.all([
      getEngineeringDesignBasis(selectedProjectId),
      listScientificParameters(selectedProjectId),
      listReferenceCases(selectedProjectId),
      listProcessScenarios(selectedProjectId),
      getDataGapReport(selectedProjectId),
      listScientificParameterTemplates(selectedProjectId),
      getScientificValidationReport(),
      getScientificDataCatalogue(),
      getScientificCohortReconciliation(),
    ])
      .then(([basisResponse, parameterRows, referenceRows, scenarioRows, gaps, templateRows, validation, catalogue, reconciliation]) => {
        if (!active) return;
        const sections: Record<string, Record<string, DesignBasisField>> = {};
        for (const section of basisResponse.catalog) {
          sections[section.key] = {};
          for (const field of section.fields) {
            sections[section.key][field.key] =
              basisResponse.latest?.sections[section.key]?.[field.key] ??
              emptyField(field.required);
          }
        }
        setBasis(basisResponse);
        setBasisDraft(sections);
        setParameters(parameterRows);
        setReferences(referenceRows);
        setScenarios(scenarioRows);
        setGapReport(gaps);
        setTemplates(templateRows.templates);
        setValidationReport(validation);
        setDataCatalogue(catalogue);
        setCohortReconciliation(reconciliation);
        setBasisDirty(false);
        setParameterDirty(false);
        const activeScenario = scenarioRows.some(
          (scenario) => scenario.id === activeScenarioId,
        )
          ? activeScenarioId ?? ""
          : scenarioRows[0]?.id ?? "";
        setSelectedScenarioId(activeScenario);
        if (activeScenario !== activeScenarioId) {
          onSelectActiveScenario(selectedProjectId, activeScenario || null);
        }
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
  }, [activeScenarioId, onSelectActiveScenario, selectedProjectId]);

  function updateBasisField(
    section: string,
    field: string,
    changes: Partial<DesignBasisField>,
  ) {
    setBasisDraft((current) => ({
      ...current,
      [section]: {
        ...current[section],
        [field]: { ...current[section]?.[field], ...changes },
      },
    }));
    setBasisDirty(true);
    setError(null);
    setNotice(null);
  }

  async function refreshProjectData(projectId: string) {
    const [basisResponse, parameterRows, gaps] = await Promise.all([
      getEngineeringDesignBasis(projectId),
      listScientificParameters(projectId),
      getDataGapReport(projectId),
    ]);
    setBasis(basisResponse);
    setParameters(parameterRows);
    setGapReport(gaps);
    const sections: Record<string, Record<string, DesignBasisField>> = {};
    for (const section of basisResponse.catalog) {
      sections[section.key] = {};
      for (const field of section.fields) {
        sections[section.key][field.key] =
          basisResponse.latest?.sections[section.key]?.[field.key] ??
          emptyField(field.required);
      }
    }
    setBasisDraft(sections);
    setBasisDirty(false);
    setParameterDirty(false);
  }

  async function submitParameter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProjectId) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      let context: Record<string, unknown>;
      try {
        const parsed: unknown = JSON.parse(draft.context_json || "{}");
        if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
          throw new Error("Context must be a JSON object.");
        }
        context = parsed as Record<string, unknown>;
      } catch {
        throw new Error("Context must be a valid JSON object.");
      }
      await createScientificParameter(selectedProjectId, {
        parameter_name: draft.parameter_name,
        description: draft.description || null,
        value: draft.value || null,
        value_type: draft.value_type,
        unit: draft.unit || null,
        source_classification: draft.source_classification,
        literature_reference_case_id: draft.literature_reference_case_id || null,
        source_doi: draft.source_doi || null,
        document_identifier: draft.document_identifier || null,
        source_url: draft.source_url || null,
        source_location: draft.source_location || null,
        acquisition_method: draft.acquisition_method || null,
        confidence: draft.confidence,
        calculation_run_id: draft.calculation_run_id || null,
        context,
        limitations: draft.limitations
          .split(/\r?\n/)
          .map((item) => item.trim())
          .filter(Boolean),
        notes: draft.notes || null,
      });
      await refreshProjectData(selectedProjectId);
      setDraft(EMPTY_PARAMETER);
      setNotice("Scientific parameter recorded. Source-derived values remain unverified until reviewed.");
    } catch (saveError: unknown) {
      setError(getApiErrorMessage(saveError));
    } finally {
      setSaving(false);
    }
  }

  async function submitBasisVersion() {
    if (!selectedProjectId || !basis) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const sections: Record<string, Record<string, Omit<DesignBasisField, "status"> & {
        status: Exclude<ScientificEvidenceStatus, "verified" | "partially_verified">;
      }>> = {};
      for (const section of basis.catalog) {
        sections[section.key] = {};
        for (const definition of section.fields) {
          const field = basisDraft[section.key]?.[definition.key] ??
            emptyField(definition.required);
          if (field.status === "verified") continue;
          const statusValue =
            field.status === "partially_verified" ? "unverified" : field.status;
          sections[section.key][definition.key] = {
            ...field,
            required: definition.required,
            status: statusValue,
          };
        }
      }
      await saveEngineeringDesignBasisVersion(selectedProjectId, {
        base_version: basis.latest?.version ?? null,
        sections,
      });
      await refreshProjectData(selectedProjectId);
      setNotice("A new immutable design-basis version was saved. Missing inputs remain explicit.");
    } catch (saveError: unknown) {
      setError(getApiErrorMessage(saveError));
    } finally {
      setSaving(false);
    }
  }

  async function reviewParameter(
    parameter: ScientificParameter,
    decision: "verified" | "rejected",
  ) {
    if (!selectedProjectId) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await reviewScientificParameter(selectedProjectId, parameter.id, {
        decision,
        reviewer_note: reviewNotes[parameter.id] ?? "",
        confidence: parameter.confidence,
      });
      await refreshProjectData(selectedProjectId);
      setNotice(
        decision === "verified"
          ? "Evidence verified by the scientific reviewer."
          : "Evidence rejected; the record remains available with its review decision.",
      );
    } catch (reviewError: unknown) {
      setError(getApiErrorMessage(reviewError));
    } finally {
      setSaving(false);
    }
  }

  async function importCsv() {
    if (!selectedProjectId || !csvContent) {
      setError("Choose a populated CSV template before importing.");
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const result = await importScientificParameters(
        selectedProjectId,
        selectedTemplate,
        csvContent,
      );
      await refreshProjectData(selectedProjectId);
      setCsvContent("");
      setCsvFileName("");
      setNotice(`${result.imported_count} scientific parameter record(s) imported. No record was marked verified.`);
    } catch (importError: unknown) {
      setError(getApiErrorMessage(importError));
    } finally {
      setSaving(false);
    }
  }

  async function runCalculation(
    calculationType: "adsorbent_working_capacity" | "adsorbent_inventory",
  ) {
    if (!selectedProjectId || !selectedScenarioId) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const run = await runEngineeringCalculation(
        selectedProjectId,
        selectedScenarioId,
        calculationType,
      );
      setLatestCalculation({
        type: run.calculation_type,
        status: run.status,
        missing: run.missing_inputs,
        warnings: run.warnings,
        results: run.results,
      });
      setNotice(
        run.status === "ready"
          ? "Calculation completed as preliminary accounting; review its input evidence and limitations."
          : "Calculation is blocked because required sourced inputs are missing.",
      );
    } catch (calculationError: unknown) {
      setError(getApiErrorMessage(calculationError));
    } finally {
      setSaving(false);
    }
  }

  const selectedReference = references.find(
    (reference) => reference.id === draft.literature_reference_case_id,
  );
  const referenceDomains = Array.from(
    new Set(referenceWorkbooks.map((workbook) => workbook.reference_domain)),
  );
  const filteredReferenceWorkbooks = referenceWorkbooks.filter(
    (workbook) =>
      referenceDomain === "all" ||
      workbook.reference_domain === referenceDomain,
  );
  const selectedReferenceWorkbook = referenceWorkbooks.find(
    (workbook) => workbook.source_filename === referenceSourceFilename,
  );
  const referencePageCount = Math.max(
    1,
    Math.ceil(referenceTotal / REFERENCE_PAGE_SIZE),
  );
  const referencePage = Math.floor(referenceOffset / REFERENCE_PAGE_SIZE) + 1;

  return (
    <section className="scientific-foundation">
      <div className="scientific-foundation__toolbar surface-card">
        <div>
          <div className="section-kicker">TRACEABLE SCIENTIFIC ENGINEERING</div>
          <h2>Scientific foundation</h2>
          <p>
            Literature and measured values remain distinct from assumptions and calculations.
            No industrial or pilot data are pre-populated.
          </p>
        </div>
        <label className="dataset-project-select">
          <span>Project</span>
          <select
            value={selectedProjectId ?? ""}
            onChange={(event) => {
              if (isDirty && !window.confirm("Discard unsaved scientific inputs?")) return;
              onSelectProject(event.target.value || null);
            }}
          >
            <option value="">Select a project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>{project.name}</option>
            ))}
          </select>
        </label>
      </div>

      {error && <p className="scientific-foundation__message scientific-foundation__message--error" role="alert">{error}</p>}
      {notice && <p className="scientific-foundation__message" role="status">{notice}</p>}

      {!selectedProjectId ? (
        <div className="project-section-empty surface-card">
          <h3>Select a project to work with scientific records</h3>
          <p>Scientific parameters, design-basis versions, and data gaps are owner-scoped.</p>
        </div>
      ) : tab === "validation" ? (
        <div className="scientific-foundation__records">
          <div className="surface-card">
            <div className="section-kicker">PHASE 4 EVIDENCE STATUS</div>
            <h3>{String(validationReport?.scientifically_validated === true ? "Scientifically validated" : "Scientific validation incomplete")}</h3>
            <p>Overall status: {String(validationReport?.status ?? "loading")}. External primary-source evidence and target comparability remain required.</p>
          </div>
          {validationReport && (
            <article className="surface-card">
              <h4>Dataset lineage and ML eligibility</h4>
              <pre>{JSON.stringify(validationReport, null, 2)}</pre>
            </article>
          )}
          {cohortReconciliation && (
            <article className="surface-card">
              <h4>Cohort reconciliation</h4>
              <pre>{JSON.stringify(cohortReconciliation, null, 2)}</pre>
            </article>
          )}
          {dataCatalogue && (
            <article className="surface-card">
              <h4>Scientific data catalogue and equation register</h4>
              <pre>{JSON.stringify(dataCatalogue, null, 2)}</pre>
            </article>
          )}
        </div>
      ) : (
        <>
          <nav className="scientific-foundation__tabs" aria-label="Scientific foundation sections">
            {TABS.map((item) => (
              <button
                className={`button ${tab === item.id ? "button--primary" : "button--secondary"}`}
                key={item.id}
                type="button"
                aria-pressed={tab === item.id}
                onClick={() => setTab(item.id)}
              >
                {item.label}
              </button>
            ))}
          </nav>

          {loading ? (
            <div className="project-section-empty surface-card" role="status">Loading project scientific records…</div>
          ) : tab === "registry" ? (
            <div className="scientific-foundation__layout">
              <form className="surface-card scientific-foundation__form" onSubmit={(event) => void submitParameter(event)}>
                <div>
                  <div className="section-kicker">PROVENANCE RECORD</div>
                  <h3>Add a scientific parameter</h3>
                  <p>Values are stored with their original unit and source details. No unit conversion is performed.</p>
                </div>
                <label className="field-label">Parameter name<input required value={draft.parameter_name} onChange={(event) => { setDraft({ ...draft, parameter_name: event.target.value }); setParameterDirty(true); }} /></label>
                <label className="field-label">Description<textarea rows={2} value={draft.description} onChange={(event) => { setDraft({ ...draft, description: event.target.value }); setParameterDirty(true); }} /></label>
                <div className="scientific-foundation__two-column">
                  <label className="field-label">Value<input inputMode={draft.value_type === "numeric" ? "decimal" : "text"} value={draft.value} onChange={(event) => { setDraft({ ...draft, value: event.target.value }); setParameterDirty(true); }} /></label>
                  <label className="field-label">Value type<select value={draft.value_type} onChange={(event) => { setDraft({ ...draft, value_type: event.target.value as "numeric" | "qualitative" }); setParameterDirty(true); }}><option value="numeric">Numeric</option><option value="qualitative">Qualitative</option></select></label>
                </div>
                <label className="field-label">Unit exactly as recorded<input value={draft.unit} onChange={(event) => { setDraft({ ...draft, unit: event.target.value }); setParameterDirty(true); }} /></label>
                <label className="field-label">Source classification<select value={draft.source_classification} onChange={(event) => { setDraft({ ...draft, source_classification: event.target.value as ScientificSourceClassification }); setParameterDirty(true); }}>{SOURCE_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
                <label className="field-label">Existing literature record<span>Optional link</span><select value={draft.literature_reference_case_id} onChange={(event) => { const reference = references.find((item) => item.id === event.target.value); setDraft({ ...draft, literature_reference_case_id: event.target.value, source_doi: draft.source_doi || reference?.doi || "", source_url: draft.source_url || reference?.source_url || "", document_identifier: draft.document_identifier || reference?.full_citation || "" }); setParameterDirty(true); }}><option value="">No linked record</option>{references.map((reference) => <option key={reference.id} value={reference.id}>{reference.name} ({reference.verification_status})</option>)}</select></label>
                <div className="scientific-foundation__two-column">
                  <label className="field-label">DOI<input value={draft.source_doi} onChange={(event) => { setDraft({ ...draft, source_doi: event.target.value }); setParameterDirty(true); }} /></label>
                  <label className="field-label">Document identifier / citation<input value={draft.document_identifier} onChange={(event) => { setDraft({ ...draft, document_identifier: event.target.value }); setParameterDirty(true); }} /></label>
                </div>
                <label className="field-label">Source URL<input type="url" value={draft.source_url} onChange={(event) => { setDraft({ ...draft, source_url: event.target.value }); setParameterDirty(true); }} /></label>
                <label className="field-label">Page, table, figure, or section<input value={draft.source_location} onChange={(event) => { setDraft({ ...draft, source_location: event.target.value }); setParameterDirty(true); }} /></label>
                <label className="field-label">Data acquisition method<textarea rows={2} value={draft.acquisition_method} onChange={(event) => { setDraft({ ...draft, acquisition_method: event.target.value }); setParameterDirty(true); }} /></label>
                {draft.source_classification === "calculated" && <label className="field-label">Calculation run ID<input required value={draft.calculation_run_id} onChange={(event) => { setDraft({ ...draft, calculation_run_id: event.target.value }); setParameterDirty(true); }} /></label>}
                <div className="scientific-foundation__two-column">
                  <label className="field-label">Confidence<select value={draft.confidence} onChange={(event) => { setDraft({ ...draft, confidence: event.target.value as ParameterDraft["confidence"] }); setParameterDirty(true); }}><option value="unassessed">Unassessed</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
                  <label className="field-label">Context JSON<textarea rows={2} value={draft.context_json} onChange={(event) => { setDraft({ ...draft, context_json: event.target.value }); setParameterDirty(true); }} /></label>
                </div>
                <label className="field-label">Limitations<span>One per line</span><textarea rows={2} value={draft.limitations} onChange={(event) => { setDraft({ ...draft, limitations: event.target.value }); setParameterDirty(true); }} /></label>
                <label className="field-label">Notes<textarea rows={2} value={draft.notes} onChange={(event) => { setDraft({ ...draft, notes: event.target.value }); setParameterDirty(true); }} /></label>
                {selectedReference && <p className="scientific-foundation__hint">Linked literature record: {selectedReference.name}. Its recorded citation/DOI is copied only where the corresponding field was empty.</p>}
                <button className="button button--primary" type="submit" disabled={saving}>{saving ? "Saving…" : "Record parameter"}</button>
              </form>

              <div className="scientific-foundation__records">
                <div className="surface-card">
                  <div className="section-kicker">PROJECT REGISTRY</div>
                  <h3>{parameters.length} scientific parameter{parameters.length === 1 ? "" : "s"}</h3>
                  <p>New literature, measurement, and vendor records start unverified.</p>
                  <button className="button button--secondary" type="button" disabled={saving} onClick={() => {
                    if (!selectedProjectId) return;
                    setSaving(true);
                    void downloadScientificParameterExport(selectedProjectId)
                      .then(() => setNotice("Scientific parameter registry exported."))
                      .catch((exportError: unknown) => setError(getApiErrorMessage(exportError)))
                      .finally(() => setSaving(false));
                  }}>Export registry CSV</button>
                </div>
                {parameters.length === 0 ? (
                  <div className="project-section-empty surface-card">No parameter records have been added to this project.</div>
                ) : parameters.map((parameter) => (
                  <article className="surface-card scientific-foundation__record" key={parameter.id}>
                    <header>
                      <div><h4>{parameter.parameter_name}</h4><span className="preview-badge">{statusLabel(parameter.verification_status)}</span></div>
                      <small>{parameter.source_classification.replace(/_/g, " ")}</small>
                    </header>
                    <p className="scientific-foundation__value">{parameter.value ?? "Value unavailable"}{parameter.unit ? ` ${parameter.unit}` : ""}</p>
                    <dl>
                      <dt>Source</dt><dd>{parameter.source_doi ?? parameter.document_identifier ?? parameter.source_url ?? "Unavailable"}</dd>
                      <dt>Location</dt><dd>{parameter.source_location ?? "Unavailable"}</dd>
                      <dt>Acquisition method</dt><dd>{parameter.acquisition_method ?? "Unavailable"}</dd>
                      <dt>Review</dt><dd>{parameter.review_status}{parameter.reviewer_note ? ` — ${parameter.reviewer_note}` : ""}</dd>
                    </dl>
                    {parameter.limitations.length > 0 && <p>Limitations: {parameter.limitations.join("; ")}</p>}
                    {isScientificReviewer && parameter.verification_status !== "verified" && parameter.value !== null && (
                      <div className="scientific-foundation__review">
                        <label className="field-label">Reviewer evidence note<textarea rows={2} value={reviewNotes[parameter.id] ?? ""} onChange={(event) => setReviewNotes((current) => ({ ...current, [parameter.id]: event.target.value }))} /></label>
                        <div className="scientific-foundation__actions">
                          <button className="button button--primary" type="button" disabled={saving} onClick={() => void reviewParameter(parameter, "verified")}>Verify direct evidence</button>
                          <button className="button button--quiet" type="button" disabled={saving} onClick={() => void reviewParameter(parameter, "rejected")}>Reject evidence</button>
                        </div>
                      </div>
                    )}
                  </article>
                ))}
              </div>
            </div>
          ) : tab === "literature" ? (
            <div className="scientific-foundation__records">
              <div className="surface-card">
                <div className="section-kicker">EXISTING LITERATURE SYSTEM</div>
                <h3>Literature & evidence</h3>
                <p>Existing project literature records are reused. The registry does not invent or upgrade citations or experimental results.</p>
              </div>
              {references.length === 0 ? (
                <div className="project-section-empty surface-card">No literature reference cases are recorded for this project.</div>
              ) : references.map((reference) => (
                <article className="surface-card scientific-foundation__record" key={reference.id}>
                  <header><div><h4>{reference.name}</h4><span className="preview-badge">{reference.verification_status.replace(/_/g, " ")}</span></div><small>{reference.data_classification.replace(/_/g, " ")}</small></header>
                  <p>{reference.full_citation ?? "Full citation unavailable"}</p>
                  <p>{reference.doi ?? reference.source_url ?? "DOI/source URL unavailable"}</p>
                  {reference.applicability && <p>Applicability: {reference.applicability}</p>}
                  {reference.uncertainty && <p>Uncertainty: {reference.uncertainty}</p>}
                  <div className="scientific-foundation__literature-parameters">
                    <h5>Recorded parameters and evidence status</h5>
                    {reference.parameters.length === 0 ? <p>No parameter-level records are available.</p> : reference.parameters.map((item, index) => (
                      <div key={`${item.parameter_name}-${index}`}>
                        <strong>{item.parameter_name}:</strong> {item.value ?? "Unavailable"}{item.unit ? ` ${item.unit}` : ""} · {item.verification_status.replace(/_/g, " ")} · source location {item.page ?? item.table ?? item.figure ?? "unavailable"}
                      </div>
                    ))}
                  </div>
                  {reference.limitations.length > 0 && <p>Limitations: {reference.limitations.join("; ")}</p>}
                </article>
              ))}
            </div>
          ) : tab === "reference-library" ? (
            <div className="scientific-foundation__records">
              <article className="surface-card scientific-foundation__record">
                <div>
                  <div className="section-kicker">SHARED SOURCE DATA</div>
                  <h3>Engineering reference library</h3>
                  <p>
                    Workbook rows are retained with their original worksheet columns, values,
                    source row, and file checksum. Imported records are unreviewed and are not
                    automatically applied to calculations. Check technology, unit, basis,
                    operating conditions, and provenance before entering a value as a
                    project-specific calculation input.
                  </p>
                </div>
                <div className="scientific-foundation__literature-parameters">
                  {referenceCatalogLoading ? (
                    <p role="status">Loading workbook catalog…</p>
                  ) : referenceWorkbooks.length === 0 && !referenceCatalogError ? (
                    <p>No engineering reference workbooks are available.</p>
                  ) : referenceWorkbooks.map((workbook) => (
                    <div key={workbook.source_filename}>
                      <strong>{workbook.source_filename}</strong>
                      <div>
                        {workbook.reference_domain.replace(/_/g, " ")} · {workbook.record_count} records ·{" "}
                        {workbook.worksheet_count} worksheets
                      </div>
                      <div>{workbook.worksheet_names.join(", ")}</div>
                      <small>SHA-256: {workbook.workbook_sha256}</small>
                    </div>
                  ))}
                </div>
              </article>
              {(referenceCatalogError || referenceRecordsError) && (
                <div className="scientific-foundation__message scientific-foundation__message--error" role="alert">
                  <p>
                    {referenceCatalogError && `Workbook catalog: ${referenceCatalogError}`}
                    {referenceCatalogError && referenceRecordsError && " "}
                    {referenceRecordsError && `Reference records: ${referenceRecordsError}`}
                  </p>
                  <button
                    className="button button--secondary"
                    type="button"
                    onClick={() => setReferenceReload((current) => current + 1)}
                  >
                    Retry loading reference library
                  </button>
                </div>
              )}
              <div className="surface-card scientific-foundation__record">
                <div className="scientific-foundation__two-column">
                  <label className="field-label">
                    Reference domain
                    <select
                      value={referenceDomain}
                      disabled={referenceCatalogLoading || Boolean(referenceCatalogError)}
                      onChange={(event) => {
                        setReferenceDomain(event.target.value);
                        setReferenceSourceFilename("");
                        setReferenceWorksheetName("");
                        setReferenceOffset(0);
                      }}
                    >
                      <option value="all">All domains</option>
                      {referenceDomains.map((domain) => (
                        <option key={domain} value={domain}>{domain.replace(/_/g, " ")}</option>
                      ))}
                    </select>
                  </label>
                  <label className="field-label">
                    Workbook
                    <select
                      value={referenceSourceFilename}
                      disabled={referenceCatalogLoading || Boolean(referenceCatalogError)}
                      onChange={(event) => {
                        setReferenceSourceFilename(event.target.value);
                        setReferenceWorksheetName("");
                        setReferenceOffset(0);
                      }}
                    >
                      <option value="">All workbooks</option>
                      {filteredReferenceWorkbooks.map((workbook) => (
                        <option key={workbook.source_filename} value={workbook.source_filename}>
                          {workbook.source_filename}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field-label">
                    Worksheet
                    <select
                      value={referenceWorksheetName}
                      disabled={!selectedReferenceWorkbook}
                      onChange={(event) => {
                        setReferenceWorksheetName(event.target.value);
                        setReferenceOffset(0);
                      }}
                    >
                      <option value="">All worksheets</option>
                      {selectedReferenceWorkbook?.worksheet_names.map((worksheet) => (
                        <option key={worksheet} value={worksheet}>{worksheet}</option>
                      ))}
                    </select>
                  </label>
                  <label className="field-label">
                    Search values and source fields
                    <input
                      type="search"
                      value={referenceSearch}
                      onChange={(event) => {
                        setReferenceSearch(event.target.value);
                        setReferenceOffset(0);
                      }}
                      placeholder="Search worksheets, units, properties, or citations"
                    />
                  </label>
                </div>
                <p role="status">
                  Showing {referenceTotal === 0 ? 0 : referenceOffset + 1}–
                  {Math.min(referenceOffset + referenceRecords.length, referenceTotal)} of {referenceTotal} matching records
                  ({referenceWorkbooks.reduce((total, item) => total + item.record_count, 0)} current records in the library).
                </p>
              </div>
              {referenceRecordsLoading ? (
                <div className="project-section-empty surface-card" role="status">
                  Loading reference records…
                </div>
              ) : referenceRecordsError ? null : referenceTotal === 0 ? (
                <div className="project-section-empty surface-card" role="status">
                  No reference rows match these filters.
                </div>
              ) : (
                <>
                  {referenceRecords.map((record) => (
                    <details
                      className="surface-card scientific-foundation__record"
                      key={record.id}
                    >
                      <summary>
                        <strong>{record.worksheet_name}</strong> · row {record.source_row_number} ·{" "}
                        {record.source_filename} · {record.review_status.replace(/_/g, " ")}
                      </summary>
                      <dl>
                        {record.column_names.map((column, index) => (
                          <div key={`${record.id}-${index}`}>
                            <dt>{column ?? `Column ${index + 1}`}</dt>
                            <dd>{formatDetail(record.raw_values[index])}</dd>
                          </div>
                        ))}
                      </dl>
                      <p>Domain: {record.reference_domain.replace(/_/g, " ")}</p>
                      <p>Workbook SHA-256: {record.workbook_sha256}</p>
                    </details>
                  ))}
                  <nav className="scientific-foundation__actions" aria-label="Reference library pagination">
                    <button
                      className="button button--secondary"
                      type="button"
                      disabled={referenceRecordsLoading || referenceOffset === 0}
                      onClick={() => setReferenceOffset((offset) => Math.max(0, offset - REFERENCE_PAGE_SIZE))}
                    >
                      Previous
                    </button>
                    <span role="status">Page {referencePage} of {referencePageCount}</span>
                    <button
                      className="button button--secondary"
                      type="button"
                      disabled={referenceRecordsLoading || referencePage >= referencePageCount}
                      onClick={() => setReferenceOffset((offset) => offset + REFERENCE_PAGE_SIZE)}
                    >
                      Next
                    </button>
                  </nav>
                </>
              )}
            </div>
          ) : tab === "basis" ? (
            <div className="scientific-foundation__records">
              <div className="surface-card scientific-foundation__basis-intro">
                <div>
                  <div className="section-kicker">VERSIONED PILOT DESIGN BASIS</div>
                  <h3>Hybrid adsorption / regeneration — flue gas</h3>
                  <p>Unselected industrial source and absent pilot data remain missing. Each save creates a new immutable version; verified values are inherited and locked.</p>
                  <p>Latest version: {basis?.latest ? `v${basis.latest.version}` : "not created"} · required fields needing evidence: {basis?.latest?.missing_required_count ?? "not assessed"}</p>
                </div>
                <button className="button button--primary" type="button" disabled={saving || !basis} onClick={() => void submitBasisVersion()}>{saving ? "Saving…" : `Save new version${basis?.latest ? ` from v${basis.latest.version}` : ""}`}</button>
              </div>
              {basis?.catalog.map((section) => (
                <section className="surface-card scientific-foundation__basis-section" key={section.key}>
                  <div><div className="section-kicker">{section.key.replace(/_/g, " ").toUpperCase()}</div><h3>{section.label}</h3></div>
                  <div className="scientific-foundation__basis-grid">
                    {section.fields.map((definition) => {
                      const field = basisDraft[section.key]?.[definition.key] ?? emptyField(definition.required);
                      const linked = Boolean(field.scientific_parameter_id);
                      const locked = field.status === "verified" && linked;
                      return (
                        <article className="scientific-foundation__basis-field" key={definition.key}>
                          <div className="scientific-foundation__field-heading">
                            <h4>{definition.label}</h4>
                            <span className={`scientific-foundation__priority scientific-foundation__priority--${definition.priority.toLowerCase()}`}>{definition.priority}{definition.required ? " · required" : " · optional"}</span>
                          </div>
                          <p>{definition.description}</p>
                          <div className="scientific-foundation__two-column">
                            {definition.value_type === "numeric" ? (
                              <label className="field-label">Value<input inputMode="decimal" value={asText(field.value)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { value: event.target.value || null, status: event.target.value ? (field.status === "missing" ? "unverified" : field.status) : "missing" })} /></label>
                            ) : (
                              <label className="field-label">Value<textarea rows={2} value={asText(field.value)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { value: event.target.value || null, status: event.target.value ? (field.status === "missing" ? "unverified" : field.status) : "missing" })} /></label>
                            )}
                            <label className="field-label">Status<select value={field.status === "verified" ? "verified" : field.status} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { status: event.target.value as ScientificEvidenceStatus, value: event.target.value === "missing" ? null : field.value })}><option value="missing">Missing</option><option value="assumed">Assumed</option><option value="literature_derived">Literature-derived</option><option value="measured">Measured</option><option value="calculated">Calculated</option><option value="unverified">Unverified</option><option value="verified" disabled>Verified (reviewer evidence only)</option></select></label>
                          </div>
                          <div className="scientific-foundation__two-column">
                            <label className="field-label">Unit exactly as stated<input value={asText(field.unit)} disabled={locked} placeholder={definition.unit_hint ?? "No default unit"} onChange={(event) => updateBasisField(section.key, definition.key, { unit: event.target.value || null })} /></label>
                            <label className="field-label">Source classification<select value={field.source_classification ?? ""} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { source_classification: event.target.value as ScientificSourceClassification || null })}><option value="">Unavailable</option>{SOURCE_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
                          </div>
                          <label className="field-label">Link registry parameter<span>Verified records can establish verified basis evidence</span><select value={field.scientific_parameter_id ?? ""} disabled={locked} onChange={(event) => {
                            const record = parameters.find((parameter) => parameter.id === event.target.value);
                            if (!record) {
                              updateBasisField(section.key, definition.key, { scientific_parameter_id: null });
                              return;
                            }
                            updateBasisField(section.key, definition.key, {
                              scientific_parameter_id: record.id,
                              value: record.value,
                              unit: record.unit,
                              source_classification: record.source_classification,
                              source_reference: record.document_identifier ?? record.source_doi ?? record.source_url,
                              doi: record.source_doi,
                              document_identifier: record.document_identifier,
                              source_url: record.source_url,
                              source_location: record.source_location,
                              acquisition_method: record.acquisition_method,
                              status: sourceStatus(record.source_classification),
                            });
                          }}><option value="">Not linked</option>{parameters.map((parameter) => <option key={parameter.id} value={parameter.id}>{parameter.parameter_name} · {statusLabel(parameter.verification_status)}</option>)}</select></label>
                          <div className="scientific-foundation__two-column">
                            <label className="field-label">DOI<input value={asText(field.doi)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { doi: event.target.value || null })} /></label>
                            <label className="field-label">Document identifier<input value={asText(field.document_identifier)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { document_identifier: event.target.value || null })} /></label>
                          </div>
                          <label className="field-label">Source/reference<input value={asText(field.source_reference)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { source_reference: event.target.value || null })} /></label>
                          <div className="scientific-foundation__two-column">
                            <label className="field-label">Source URL<input value={asText(field.source_url)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { source_url: event.target.value || null })} /></label>
                            <label className="field-label">Page/table/figure/section<input value={asText(field.source_location)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { source_location: event.target.value || null })} /></label>
                          </div>
                          <label className="field-label">Acquisition / measurement method<textarea rows={2} value={asText(field.acquisition_method)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { acquisition_method: event.target.value || null })} /></label>
                          <div className="scientific-foundation__two-column">
                            <label className="field-label">Acquisition status<select value={field.acquisition_status} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { acquisition_status: event.target.value as DesignBasisField["acquisition_status"] })}><option value="not_started">Not started</option><option value="planned">Planned</option><option value="assigned">Assigned</option><option value="in_progress">In progress</option><option value="acquired">Acquired</option><option value="unavailable">Unavailable</option></select></label>
                            <label className="field-label">Responsible party<input value={asText(field.responsible_party)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { responsible_party: event.target.value || null })} /></label>
                          </div>
                          <label className="field-label">Evidence note / limitations<textarea rows={2} value={asText(field.evidence_note)} disabled={locked} onChange={(event) => updateBasisField(section.key, definition.key, { evidence_note: event.target.value || null })} /></label>
                          <p className="scientific-foundation__field-guidance"><strong>Why required:</strong> {definition.why_required}<br /><strong>Recommended:</strong> {definition.recommended_method}<br /><strong>Acceptable source types:</strong> {definition.acceptable_sources.map((source) => source.replace(/_/g, " ")).join(", ")}<br /><strong>Validation:</strong> {definition.validation_rules.join(" ")}</p>
                          <span className="preview-badge">{statusLabel(field.status)}</span>
                        </article>
                      );
                    })}
                  </div>
                </section>
              ))}
            </div>
          ) : tab === "gaps" ? (
            <div className="scientific-foundation__records">
              <div className="surface-card">
                <div className="section-kicker">PRIORITIZED ACQUISITION PLAN</div>
                <h3>{gapReport?.total_gaps ?? 0} required data gap{gapReport?.total_gaps === 1 ? "" : "s"}</h3>
                <p>{gapReport?.design_basis_version ? `Derived from design-basis version ${gapReport.design_basis_version}.` : "No basis version exists yet; gaps reflect the declared mandatory design inputs."} Assumed, unverified, or source-incomplete values remain open gaps.</p>
              </div>
              {gapReport?.gaps.map((gap) => (
                <article className="surface-card scientific-foundation__gap" key={`${gap.section}.${gap.field}`}>
                  <header><div><span className={`scientific-foundation__priority scientific-foundation__priority--${gap.priority.toLowerCase()}`}>{gap.priority}</span><h4>{gap.label}</h4></div><span className="preview-badge">{statusLabel(gap.status)}</span></header>
                  <p>{gap.reason}</p>
                  <p><strong>Recommended method:</strong> {gap.recommended_method}</p>
                  <p><strong>Acceptable source types:</strong> {gap.acceptable_sources.map((source) => source.replace(/_/g, " ")).join(", ")}</p>
                  <p><strong>Evidence still needed:</strong> {gap.missing_evidence.join(", ") || "No gap evidence listed"}</p>
                  <p><strong>Acquisition:</strong> {gap.acquisition_status}{gap.responsible_party ? ` · responsible: ${gap.responsible_party}` : " · responsible party not assigned"}</p>
                  {gap.evidence_note && <p>{gap.evidence_note}</p>}
                </article>
              ))}
            </div>
          ) : tab === "calculations" ? (
            <div className="scientific-foundation__records">
              <div className="surface-card">
                <div className="section-kicker">PRELIMINARY ENGINEERING ACCOUNTING</div>
                <h3>Adsorbent calculations</h3>
                <p>Calculations use the selected scenario and latest design-basis snapshot. Unsupported units or missing inputs produce explicit blocked results; ready results are not validated process simulations.</p>
                <label className="field-label">Scenario<select value={selectedScenarioId} onChange={(event) => {
                  setSelectedScenarioId(event.target.value);
                  onSelectActiveScenario(selectedProjectId!, event.target.value || null);
                }}><option value="">Select a scenario</option>{scenarios.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.name}</option>)}</select></label>
                <div className="scientific-foundation__actions">
                  <button className="button button--secondary" type="button" disabled={saving || !selectedScenario} onClick={() => void runCalculation("adsorbent_working_capacity")}>Calculate working capacity</button>
                  <button className="button button--primary" type="button" disabled={saving || !selectedScenario} onClick={() => void runCalculation("adsorbent_inventory")}>Estimate preliminary inventory</button>
                </div>
              </div>
              {latestCalculation && (
                <article className="surface-card scientific-foundation__calculation">
                  <header><h4>{latestCalculation.type.replace(/_/g, " ")}</h4><span className="preview-badge">{latestCalculation.status}</span></header>
                  {latestCalculation.missing.length > 0 && <div><strong>Missing inputs</strong><ul>{latestCalculation.missing.map((item) => <li key={item}>{item}</li>)}</ul></div>}
                  {Object.keys(latestCalculation.results).length > 0 && <dl>{Object.entries(latestCalculation.results).map(([key, value]) => <div key={key}><dt>{key.replace(/_/g, " ")}</dt><dd>{formatDetail(value)}</dd></div>)}</dl>}
                  {latestCalculation.warnings.map((warning) => <p key={warning}>{warning}</p>)}
                </article>
              )}
              {selectedScenario && <p className="scientific-foundation__hint">Selected scenario: {selectedScenario.name}. Inputs are preserved in each immutable calculation run.</p>}
            </div>
          ) : (
            <div className="scientific-foundation__records">
              <div className="surface-card">
                <div className="section-kicker">STRUCTURED IMPORT / EXPORT TEMPLATES</div>
                <h3>Acquisition records</h3>
                <p>Download a header-only template. Import preserves the provided values and context; duplicate parameter keys, inconsistent grouped conditions, invalid units, malformed JSON, and invalid numeric values are rejected.</p>
              </div>
              <div className="scientific-foundation__template-grid">
                {templates.map((template) => (
                  <article className="surface-card" key={template.name}>
                    <h4>{template.name.replace(/_/g, " ")}</h4>
                    <p>{template.columns.join(", ")}</p>
                    <button className="button button--secondary" type="button" disabled={saving} onClick={() => {
                      if (!selectedProjectId) return;
                      setSaving(true);
                      void downloadScientificParameterTemplate(selectedProjectId, template.name)
                        .then(() => setNotice(`${template.filename} downloaded.`))
                        .catch((downloadError: unknown) => setError(getApiErrorMessage(downloadError)))
                        .finally(() => setSaving(false));
                    }}>Download CSV</button>
                  </article>
                ))}
              </div>
              <div className="surface-card scientific-foundation__form">
                <h3>Import a completed template</h3>
                <label className="field-label">Template type<select value={selectedTemplate} onChange={(event) => setSelectedTemplate(event.target.value as ScientificParameterTemplate["name"])}>{templates.map((template) => <option key={template.name} value={template.name}>{template.name.replace(/_/g, " ")}</option>)}</select></label>
                <label className="field-label">CSV file<input type="file" accept=".csv,text/csv" onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (!file) {
                    setCsvContent("");
                    setCsvFileName("");
                    setParameterDirty(false);
                    return;
                  }
                  setCsvFileName(file.name);
                  setParameterDirty(true);
                  void file.text().then(setCsvContent).catch((fileError: unknown) => setError(getApiErrorMessage(fileError)));
                }} /></label>
                {csvFileName && <p>{csvFileName} · {csvContent.length.toLocaleString()} characters</p>}
                <button className="button button--primary" type="button" disabled={saving || !csvContent} onClick={() => void importCsv()}>{saving ? "Importing…" : "Validate and import"}</button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
