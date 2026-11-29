import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  createCaptureTechnology,
  createGasStream,
  createGasStreamFromDataset,
  createProcessConfiguration,
  createProcessScenario,
  createProcessSource,
  createReferenceCase,
  deleteProcessScenario,
  duplicateProcessScenario,
  runLangmuirIsotherm,
  runFreundlichIsotherm,
  runClausiusClapeyron,
  runDualExponentialKinetics,
  runErgunPressureDrop,
  getApiErrorMessage,
  listCaptureTechnologies,
  listDatasets,
  listGasStreams,
  listIndustries,
  listMaterials,
  listProcessConfigurations,
  listProcessScenarios,
  listProcessSources,
  listProcessingVersions,
  listReferenceCases,
  renameProcessScenario,
  runEngineeringCalculation,
  listEngineeringCalculations,
  uploadDataset,
  verifyReferenceParameter,
  type CaptureTechnology,
  type Dataset,
  type GasComponent,
  type GasStream,
  type GasStreamConditions,
  type Industry,
  type IndustryCode,
  type LiteratureParameter,
  type LiteratureReferenceCase,
  type Material,
  type ProcessClassification,
  type ProcessConfiguration,
  type ProcessMeasurement,
  type ProcessScenario,
  type ProcessSource,
  type ProcessedDataset,
  type Project,
  type CalculationRun,
  type EngineeringCalculationType,
  type VerificationStatus,
} from "./api";

interface ProcessDesignerProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
  onUnsavedChangesChange: (source: string, dirty: boolean) => void;
  activeScenarioId: string | null;
  onSelectActiveScenario: (projectId: string, scenarioId: string | null) => void;
  onNavigateToProjects: () => void;
  onNavigateToDataset: () => void;
  onNavigateToMaterials: () => void;
  isScientificReviewer: boolean;
}

const COMPONENTS = [
  ["co2", "CO2"],
  ["n2", "N2"],
  ["o2", "O2"],
  ["h2o", "H2O"],
  ["sox", "SOx"],
  ["nox", "NOx"],
  ["particulates", "Particulates"],
] as const;

const CONDITION_FIELDS = [
  ["gas_flow_rate", "Gas flow rate"],
  ["flow_reference_temperature", "Flow reference temperature"],
  ["flow_reference_pressure", "Flow reference pressure"],
  ["operating_temperature", "Operating temperature"],
  ["total_pressure", "Total pressure"],
  ["co2_partial_pressure", "CO2 partial pressure"],
  ["humidity", "Humidity"],
] as const;

type ComponentCode = (typeof COMPONENTS)[number][0];
type ConditionKey = (typeof CONDITION_FIELDS)[number][0];
type ValueDraft = { value: string; unit: string; unitSource: string };
type ComponentDraft = Record<ComponentCode, ValueDraft>;
type ConditionDraft = Record<ConditionKey, ValueDraft>;
type ColumnSelections = Record<ComponentCode | ConditionKey, string>;
type ColumnUnits = Record<ComponentCode | ConditionKey, string>;
type ColumnUnitSources = Record<ComponentCode | ConditionKey, string>;

const componentLabels = Object.fromEntries(COMPONENTS) as Record<
  ComponentCode,
  string
>;
const conditionLabels = Object.fromEntries(CONDITION_FIELDS) as Record<
  ConditionKey,
  string
>;

function blankComponentDraft(): ComponentDraft {
  return Object.fromEntries(
    COMPONENTS.map(([code]) => [code, { value: "", unit: "", unitSource: "" }]),
  ) as ComponentDraft;
}

function blankConditionDraft(): ConditionDraft {
  return Object.fromEntries(
    CONDITION_FIELDS.map(([key]) => [key, { value: "", unit: "", unitSource: "" }]),
  ) as ConditionDraft;
}

function blankColumnSelections(): ColumnSelections {
  return Object.fromEntries(
    [...COMPONENTS, ...CONDITION_FIELDS].map(([key]) => [key, ""]),
  ) as ColumnSelections;
}

function blankColumnUnits(): ColumnUnits {
  return Object.fromEntries(
    [...COMPONENTS, ...CONDITION_FIELDS].map(([key]) => [key, ""]),
  ) as ColumnUnits;
}

function blankColumnUnitSources(): ColumnUnitSources {
  return Object.fromEntries(
    [...COMPONENTS, ...CONDITION_FIELDS].map(([key]) => [key, ""]),
  ) as ColumnUnitSources;
}

function toMeasurement(value: string, unit: string, unitSource: string): ProcessMeasurement {
  const present = value.trim().length > 0;
  return {
    value: present ? value : null,
    unit: unit.trim() || null,
    unit_source: unitSource.trim() || null,
    basis: null,
    data_classification: "user_input",
    verification_status: present ? "user_supplied" : "missing",
    source_reference: null,
  };
}

function measurementSet(conditions: ConditionDraft): GasStreamConditions {
  return {
    gas_flow_rate: toMeasurement(
      conditions.gas_flow_rate.value,
      conditions.gas_flow_rate.unit,
      conditions.gas_flow_rate.unitSource,
    ),
    flow_reference_temperature: toMeasurement(
      conditions.flow_reference_temperature.value,
      conditions.flow_reference_temperature.unit,
      conditions.flow_reference_temperature.unitSource,
    ),
    flow_reference_pressure: toMeasurement(
      conditions.flow_reference_pressure.value,
      conditions.flow_reference_pressure.unit,
      conditions.flow_reference_pressure.unitSource,
    ),
    operating_temperature: toMeasurement(
      conditions.operating_temperature.value,
      conditions.operating_temperature.unit,
      conditions.operating_temperature.unitSource,
    ),
    total_pressure: toMeasurement(
      conditions.total_pressure.value,
      conditions.total_pressure.unit,
      conditions.total_pressure.unitSource,
    ),
    co2_partial_pressure: toMeasurement(
      conditions.co2_partial_pressure.value,
      conditions.co2_partial_pressure.unit,
      conditions.co2_partial_pressure.unitSource,
    ),
    humidity: toMeasurement(
      conditions.humidity.value,
      conditions.humidity.unit,
      conditions.humidity.unitSource,
    ),
    wet_dry_basis: "unknown",
  };
}

function warningKey(value: string) {
  return value.toLowerCase().replace(/_/g, " ");
}

export default function ProcessDesigner({
  projects,
  selectedProjectId,
  onSelectProject,
  onUnsavedChangesChange,
  activeScenarioId,
  onSelectActiveScenario,
  onNavigateToProjects,
  onNavigateToDataset,
  onNavigateToMaterials,
  isScientificReviewer,
}: ProcessDesignerProps) {
  const [industries, setIndustries] = useState<Industry[]>([]);
  const [technologies, setTechnologies] = useState<CaptureTechnology[]>([]);
  const [sources, setSources] = useState<ProcessSource[]>([]);
  const [gasStreams, setGasStreams] = useState<GasStream[]>([]);
  const [referenceCases, setReferenceCases] = useState<LiteratureReferenceCase[]>([]);
  const [configurations, setConfigurations] = useState<ProcessConfiguration[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [processedVersions, setProcessedVersions] = useState<ProcessedDataset[]>([]);
  const [scenarios, setScenarios] = useState<ProcessScenario[]>([]);
  const [calculationRuns, setCalculationRuns] = useState<CalculationRun[]>([]);
  const [runningCalculation, setRunningCalculation] = useState<string | null>(null);
  const [adsorptionModelJson, setAdsorptionModelJson] = useState("{}");
  const [adsorptionModelResult, setAdsorptionModelResult] = useState<Record<string, unknown> | null>(null);
  const [selectedProject, setSelectedProject] = useState("");
  const [industryCode, setIndustryCode] = useState<IndustryCode | "">("");
  const [sourceId, setSourceId] = useState("");
  const [gasStreamId, setGasStreamId] = useState("");
  const [referenceCaseId, setReferenceCaseId] = useState("");
  const [technologyCode, setTechnologyCode] = useState("");
  const [configurationId, setConfigurationId] = useState("");
  const [materialId, setMaterialId] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [sourceCategory, setSourceCategory] = useState("");
  const [sourceLocation, setSourceLocation] = useState("");
  const [sourceOperator, setSourceOperator] = useState("");
  const [streamName, setStreamName] = useState("");
  const [compositionBasis, setCompositionBasis] = useState<"wet" | "dry" | "unknown">("unknown");
  const [componentDraft, setComponentDraft] = useState<ComponentDraft>(blankComponentDraft);
  const [conditionDraft, setConditionDraft] = useState<ConditionDraft>(blankConditionDraft);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [datasetId, setDatasetId] = useState("");
  const [processedDatasetId, setProcessedDatasetId] = useState("");
  const [sourceRow, setSourceRow] = useState("2");
  const [importStreamName, setImportStreamName] = useState("");
  const [columnSelections, setColumnSelections] = useState<ColumnSelections>(blankColumnSelections);
  const [columnUnits, setColumnUnits] = useState<ColumnUnits>(blankColumnUnits);
  const [columnUnitSources, setColumnUnitSources] = useState<ColumnUnitSources>(blankColumnUnitSources);
  const [referenceName, setReferenceName] = useState("");
  const [referenceDoi, setReferenceDoi] = useState("");
  const [referenceUrl, setReferenceUrl] = useState("");
  const [referenceCitation, setReferenceCitation] = useState("");
  const [parameterName, setParameterName] = useState("");
  const [parameterValue, setParameterValue] = useState("");
  const [parameterUnit, setParameterUnit] = useState("");
  const [parameterUnitSource, setParameterUnitSource] = useState("");
  const [parameterDefinition, setParameterDefinition] = useState("");
  const [parameterBasis, setParameterBasis] = useState("");
  const [parameterPage, setParameterPage] = useState("");
  const [parameterTable, setParameterTable] = useState("");
  const [parameterFigure, setParameterFigure] = useState("");
  const [parameterConditions, setParameterConditions] = useState("{}");
  const [technologyName, setTechnologyName] = useState("");
  const [configurationName, setConfigurationName] = useState("");
  const [adsorberType, setAdsorberType] = useState("");
  const [cycleMetadata, setCycleMetadata] = useState("{}");
  const [operatingConditions, setOperatingConditions] = useState("{}");
  const [engineeringAnalysisJson, setEngineeringAnalysisJson] = useState("{}");
  const [scenarioName, setScenarioName] = useState("");
  const [scenarioNotes, setScenarioNotes] = useState("");
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [renameValues, setRenameValues] = useState<Record<string, string>>({});
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [savingAction, setSavingAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const hasUnsavedInputs = useMemo(() => {
    const textDrafts = [
      sourceName,
      sourceCategory,
      sourceLocation,
      sourceOperator,
      streamName,
      importStreamName,
      referenceName,
      referenceDoi,
      referenceUrl,
      referenceCitation,
      parameterName,
      parameterValue,
      parameterUnit,
      parameterUnitSource,
      parameterDefinition,
      parameterBasis,
      parameterPage,
      parameterTable,
      parameterFigure,
      technologyName,
      configurationName,
      adsorberType,
      scenarioName,
      scenarioNotes,
    ];
    const componentInputs = Object.values(componentDraft).some((draft) =>
      [draft.value, draft.unit, draft.unitSource].some((value) => value.trim()),
    );
    const conditionInputs = Object.values(conditionDraft).some((draft) =>
      [draft.value, draft.unit, draft.unitSource].some((value) => value.trim()),
    );
    const importMappings = Object.values(columnSelections).some(Boolean) ||
      Object.values(columnUnits).some(Boolean) ||
      Object.values(columnUnitSources).some(Boolean);
    const uncommittedRename = Object.entries(renameValues).some(
      ([scenarioId, value]) =>
        scenarios.find((scenario) => scenario.id === scenarioId)?.name !== value.trim(),
    );
    return (
      textDrafts.some((value) => value.trim()) ||
      componentInputs ||
      conditionInputs ||
      importMappings ||
      uncommittedRename ||
      Object.values(reviewNotes).some((value) => value.trim()) ||
      (parameterConditions.trim() !== "{}" && parameterConditions.trim() !== "") ||
      (cycleMetadata.trim() !== "{}" && cycleMetadata.trim() !== "") ||
      (operatingConditions.trim() !== "{}" && operatingConditions.trim() !== "")
      || (engineeringAnalysisJson.trim() !== "{}" && engineeringAnalysisJson.trim() !== "")
    );
  }, [
    adsorberType,
    columnSelections,
    columnUnitSources,
    columnUnits,
    componentDraft,
    conditionDraft,
    cycleMetadata,
    engineeringAnalysisJson,
    importStreamName,
    operatingConditions,
    parameterBasis,
    parameterConditions,
    parameterDefinition,
    parameterFigure,
    parameterName,
    parameterPage,
    parameterTable,
    parameterUnit,
    parameterUnitSource,
    parameterValue,
    referenceCitation,
    referenceDoi,
    referenceName,
    referenceUrl,
    renameValues,
    reviewNotes,
    scenarioName,
    scenarioNotes,
    scenarios,
    sourceCategory,
    sourceLocation,
    sourceName,
    sourceOperator,
    streamName,
    technologyName,
    configurationName,
  ]);

  useEffect(() => {
    onUnsavedChangesChange("process-designer", hasUnsavedInputs);
    return () => onUnsavedChangesChange("process-designer", false);
  }, [hasUnsavedInputs, onUnsavedChangesChange]);

  useEffect(() => {
    if (projects.length === 0) {
      if (selectedProjectId !== null) onSelectProject(null);
      setSelectedProject("");
      return;
    }
    if (
      !selectedProjectId ||
      !projects.some((project) => project.id === selectedProjectId)
    ) {
      onSelectProject(projects[0].id);
      setSelectedProject(projects[0].id);
      return;
    }
    setSelectedProject(selectedProjectId);
  }, [onSelectProject, projects, selectedProjectId]);

  useEffect(() => {
    if (!selectedProject) {
      setSources([]);
      setGasStreams([]);
      setReferenceCases([]);
      setConfigurations([]);
      setMaterials([]);
      setDatasets([]);
      setScenarios([]);
      setTechnologies([]);
      setIndustries([]);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    setNotice(null);
    setCompareIds([]);
    Promise.all([
      listIndustries(),
      listCaptureTechnologies(selectedProject),
      listProcessSources(selectedProject),
      listGasStreams(selectedProject),
      listReferenceCases(selectedProject),
      listProcessConfigurations(selectedProject),
      listMaterials(selectedProject),
      listDatasets(selectedProject),
      listProcessScenarios(selectedProject),
    ])
      .then(
        ([
          industryRows,
          technologyRows,
          sourceRows,
          streamRows,
          referenceRows,
          configurationRows,
          materialRows,
          datasetRows,
          scenarioRows,
        ]) => {
          if (!active) return;
          setIndustries(industryRows);
          setTechnologies(technologyRows);
          setSources(sourceRows);
          setGasStreams(streamRows);
          setReferenceCases(referenceRows);
          setConfigurations(configurationRows);
          setMaterials(materialRows);
          setDatasets(datasetRows);
          setScenarios(scenarioRows);
          setTechnologyCode((current) =>
            technologyRows.some((item) => item.code === current) ? current : "",
          );
        },
      )
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedProject]);

  useEffect(() => {
    if (!selectedProject || !datasetId) {
      setProcessedVersions([]);
      setProcessedDatasetId("");
      return;
    }
    let active = true;
    listProcessingVersions(selectedProject, datasetId)
      .then((versions) => {
        if (!active) return;
        setProcessedVersions(versions);
        setProcessedDatasetId((current) =>
          versions.some((version) => version.id === current)
            ? current
            : versions[0]?.id ?? "",
        );
      })
      .catch((loadError: unknown) => {
        if (active) setError(getApiErrorMessage(loadError));
      });
    return () => {
      active = false;
    };
  }, [datasetId, selectedProject]);

  const selectedVersion = useMemo(
    () => processedVersions.find((version) => version.id === processedDatasetId) ?? null,
    [processedDatasetId, processedVersions],
  );
  const comparisonScenarios = useMemo(
    () => scenarios.filter((scenario) => compareIds.includes(scenario.id)),
    [compareIds, scenarios],
  );

  async function reloadProjectData() {
    if (!selectedProject) return;
    const [
      technologyRows,
      sourceRows,
      streamRows,
      referenceRows,
      configurationRows,
      materialRows,
      datasetRows,
      scenarioRows,
    ] = await Promise.all([
      listCaptureTechnologies(selectedProject),
      listProcessSources(selectedProject),
      listGasStreams(selectedProject),
      listReferenceCases(selectedProject),
      listProcessConfigurations(selectedProject),
      listMaterials(selectedProject),
      listDatasets(selectedProject),
      listProcessScenarios(selectedProject),
    ]);
    setTechnologies(technologyRows);
    setSources(sourceRows);
    setGasStreams(streamRows);
    setReferenceCases(referenceRows);
    setConfigurations(configurationRows);
    setMaterials(materialRows);
    setDatasets(datasetRows);
    setScenarios(scenarioRows);
  }

  async function runAction(action: string, operation: () => Promise<void>) {
    setSavingAction(action);
    setError(null);
    setNotice(null);
    try {
      await operation();
      await reloadProjectData();
    } catch (actionError) {
      setError(getApiErrorMessage(actionError));
    } finally {
      setSavingAction(null);
    }
  }

  async function submitSource(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode) return;
    await runAction("source", async () => {
      const source = await createProcessSource(selectedProject, {
        industry_code: industryCode,
        name: sourceName,
        source_category: sourceCategory,
        location: sourceLocation || null,
        operator: sourceOperator || null,
        metadata_values: {},
        data_classification: "user_input",
        verification_status: "user_supplied",
        source_reference: null,
      });
      setSourceId(source.id);
      setSourceName("");
      setSourceCategory("");
      setSourceLocation("");
      setSourceOperator("");
      setNotice("Emission source saved to this project.");
    });
  }

  async function submitGasStream(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode) return;
    const components: GasComponent[] = [];
    for (const [code] of COMPONENTS) {
      const draft = componentDraft[code];
      if (!draft.value.trim()) continue;
      if (!draft.unit.trim()) {
        setError(`Add the original unit for ${componentLabels[code]}.`);
        return;
      }
      components.push({
        component_code: code,
        value: draft.value,
        unit: draft.unit.trim(),
        unit_source: draft.unitSource.trim() || null,
        data_classification: "user_input",
        verification_status: "user_supplied",
        source_reference: null,
      });
    }
    await runAction("gas-stream", async () => {
      const stream = await createGasStream(selectedProject, {
        industry_code: industryCode,
        source_id: sourceId || null,
        name: streamName,
        composition_basis: compositionBasis,
        components,
        conditions: {
          ...measurementSet(conditionDraft),
          wet_dry_basis: compositionBasis,
        },
        data_classification: "user_input",
        verification_status: "user_supplied",
        source_reference: null,
      });
      setGasStreamId(stream.id);
      setStreamName("");
      setComponentDraft(blankComponentDraft());
      setConditionDraft(blankConditionDraft());
      setNotice("Gas stream saved. Missing inputs remain visible in validation.");
    });
  }

  async function uploadGasFile(file: File | undefined) {
    if (!file || !selectedProject) return;
    setUploading(true);
    setUploadProgress(0);
    setError(null);
    setNotice(null);
    try {
      const uploaded = await uploadDataset(
        selectedProject,
        file,
        (percentage) => setUploadProgress(percentage),
      );
      const rows = await listDatasets(selectedProject);
      setDatasets(rows);
      setDatasetId(uploaded.id);
      setImportStreamName(uploaded.original_filename.replace(/\.[^.]+$/, ""));
      setNotice("Original dataset uploaded unchanged. Map its columns in Dataset Explorer before importing a row.");
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError));
    } finally {
      setUploading(false);
    }
  }

  async function importGasStream(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !selectedVersion || !industryCode) return;
    const componentColumns: Record<string, number> = {};
    const conditionColumns: Record<string, number> = {};
    const componentUnits: Record<string, string> = {};
    const componentUnitSources: Record<string, string> = {};
    const conditionUnits: Record<string, string> = {};
    const conditionUnitSources: Record<string, string> = {};
    for (const [code] of COMPONENTS) {
      const index = columnSelections[code];
      if (!index) continue;
      const sourceMapping = selectedVersion.mappings.find(
        (mapping) => mapping.source_column_index === Number(index),
      );
      const unit = columnUnits[code].trim() || sourceMapping?.unit?.trim() || "";
      if (!unit) {
        setError(`Add the original unit for the mapped ${componentLabels[code]} column.`);
        return;
      }
      componentColumns[code] = Number(index);
      componentUnits[code] = unit;
      const unitSource =
        columnUnitSources[code].trim() || sourceMapping?.unit_source?.trim() || "";
      if (unitSource) componentUnitSources[code] = unitSource;
    }
    for (const [key] of CONDITION_FIELDS) {
      const index = columnSelections[key];
      if (!index) continue;
      const sourceMapping = selectedVersion.mappings.find(
        (mapping) => mapping.source_column_index === Number(index),
      );
      const unit = columnUnits[key].trim() || sourceMapping?.unit?.trim() || "";
      if (!unit) {
        setError(`Add the original unit for the mapped ${conditionLabels[key]} column.`);
        return;
      }
      conditionColumns[key] = Number(index);
      conditionUnits[key] = unit;
      const unitSource =
        columnUnitSources[key].trim() || sourceMapping?.unit_source?.trim() || "";
      if (unitSource) conditionUnitSources[key] = unitSource;
    }
    await runAction("dataset-gas-stream", async () => {
      const stream = await createGasStreamFromDataset(selectedProject, {
        industry_code: industryCode,
        source_id: sourceId || null,
        processed_dataset_id: selectedVersion.id,
        source_row_number: Number(sourceRow),
        name: importStreamName,
        composition_basis: compositionBasis,
        component_columns: componentColumns,
        component_units: componentUnits,
        component_unit_sources: componentUnitSources,
        condition_columns: conditionColumns,
        condition_units: conditionUnits,
        condition_unit_sources: conditionUnitSources,
        source_reference: null,
      });
      setGasStreamId(stream.id);
      setColumnSelections(blankColumnSelections());
      setColumnUnits(blankColumnUnits());
      setColumnUnitSources(blankColumnUnitSources());
      setNotice("Gas stream imported with explicit column and unit mappings.");
    });
  }

  async function submitReferenceCase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode) return;
    let conditions: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(parameterConditions);
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        throw new Error("Experimental conditions must be a JSON object.");
      }
      conditions = parsed as Record<string, unknown>;
    } catch (parseError) {
      setError(getApiErrorMessage(parseError));
      return;
    }
    const parameters: LiteratureParameter[] = parameterName.trim()
      ? [
          {
            parameter_name: parameterName.trim(),
            value: parameterValue.trim() || null,
            unit: parameterUnit.trim() || null,
            unit_source: parameterUnitSource.trim() || null,
            parameter_definition: parameterDefinition.trim() || null,
            basis: parameterBasis.trim() || null,
            source_doi: referenceDoi.trim() || null,
            source_url: referenceUrl.trim() || null,
            full_citation: referenceCitation.trim() || null,
            page: parameterPage.trim() || null,
            table: parameterTable.trim() || null,
            figure: parameterFigure.trim() || null,
            experimental_conditions: conditions,
            data_classification: "literature_data",
            verification_status: "unverified",
            applicability: null,
            uncertainty: null,
            limitations: [],
          },
        ]
      : [];
    await runAction("reference-case", async () => {
      const referenceCase = await createReferenceCase(selectedProject, {
        industry_code: industryCode,
        source_id: sourceId || null,
        name: referenceName,
        doi: referenceDoi.trim() || null,
        source_url: referenceUrl.trim() || null,
        full_citation: referenceCitation.trim() || null,
        parameters,
        experimental_conditions: conditions,
        data_classification: "literature_data",
        verification_status: "unverified",
        applicability: null,
        uncertainty: null,
        limitations: [],
      });
      setReferenceCaseId(referenceCase.id);
      setReferenceName("");
      setParameterName("");
      setParameterValue("");
      setParameterUnit("");
      setParameterUnitSource("");
      setParameterDefinition("");
      setParameterBasis("");
      setParameterPage("");
      setParameterTable("");
      setParameterFigure("");
      setNotice("Reference case saved as unverified. Metadata alone does not verify a source.");
    });
  }

  async function submitTechnology(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject) return;
    await runAction("technology", async () => {
      const technology = await createCaptureTechnology(selectedProject, {
        name: technologyName,
        description: null,
      });
      setTechnologyCode(technology.code);
      setTechnologyName("");
      setNotice("Project capture technology added.");
    });
  }

  async function submitConfiguration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !technologyCode) return;
    let cycle: Record<string, unknown>;
    let conditions: Record<string, unknown>;
    try {
      const cycleValue: unknown = JSON.parse(cycleMetadata);
      const conditionsValue: unknown = JSON.parse(operatingConditions);
      if (
        typeof cycleValue !== "object" ||
        cycleValue === null ||
        Array.isArray(cycleValue) ||
        typeof conditionsValue !== "object" ||
        conditionsValue === null ||
        Array.isArray(conditionsValue)
      ) {
        throw new Error("Cycle and operating metadata must be JSON objects.");
      }
      cycle = cycleValue as Record<string, unknown>;
      conditions = conditionsValue as Record<string, unknown>;
    } catch (parseError) {
      setError(getApiErrorMessage(parseError));
      return;
    }
    await runAction("configuration", async () => {
      const configuration = await createProcessConfiguration(selectedProject, {
        technology_code: technologyCode,
        name: configurationName,
        adsorber_type: adsorberType.trim() || null,
        cycle_metadata: cycle,
        operating_conditions: conditions,
        data_classification: "user_input",
      });
      setConfigurationId(configuration.id);
      setConfigurationName("");
      setNotice("Process configuration saved without calculating process performance.");
    });
  }

  async function submitScenario(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject || !industryCode || !technologyCode) return;
    await runAction("scenario", async () => {
      const scenario = await createProcessScenario(selectedProject, {
        name: scenarioName,
        industry_code: industryCode,
        source_id: sourceId || null,
        gas_stream_id: gasStreamId || null,
        literature_case_id: gasStreamId ? null : referenceCaseId || null,
        technology_code: technologyCode,
        configuration_id: configurationId || null,
        material_id: materialId || null,
        operating_overrides: {},
        notes: scenarioNotes.trim() || null,
      });
      setScenarioName("");
      setScenarioNotes("");
      onSelectActiveScenario(selectedProject, scenario.id);
      setNotice(
        scenario.validation_report.missing_inputs.length
          ? `Scenario saved as a draft with ${scenario.validation_report.missing_inputs.length} missing input(s).`
          : "Scenario saved as a draft; scientific verification and process calculations are not assessed.",
      );
    });
  }

  async function changeVerification(
    referenceCase: LiteratureReferenceCase,
    parameterIndex: number,
    note: string,
  ) {
    try {
      setSavingAction(`verify-${referenceCase.id}-${parameterIndex}`);
      setError(null);
      const updated = await verifyReferenceParameter(referenceCase.id, {
        parameter_index: parameterIndex,
        verification_status: "verified",
        note,
      });
      setReferenceCases((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice("Verification status recorded by the assigned reviewer.");
    } catch (reviewError) {
      setError(getApiErrorMessage(reviewError));
    } finally {
      setSavingAction(null);
    }
  }

  async function submitRename(scenario: ProcessScenario) {
    const name = renameValues[scenario.id]?.trim();
    if (!name || name === scenario.name || !selectedProject) return;
    try {
      setSavingAction(`rename-${scenario.id}`);
      setError(null);
      const updated = await renameProcessScenario(
        selectedProject,
        scenario.id,
        name,
      );
      setScenarios((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice("Scenario name updated.");
    } catch (renameError) {
      setError(getApiErrorMessage(renameError));
    } finally {
      setSavingAction(null);
    }
  }

  async function duplicateScenario(scenario: ProcessScenario) {
    if (!selectedProject) return;
    try {
      setSavingAction(`duplicate-${scenario.id}`);
      setError(null);
      const copied = await duplicateProcessScenario(selectedProject, scenario.id);
      setScenarios((current) => [copied, ...current]);
      setNotice("Scenario duplicated.");
    } catch (duplicateError) {
      setError(getApiErrorMessage(duplicateError));
    } finally {
      setSavingAction(null);
    }
  }

  async function removeScenario(scenario: ProcessScenario) {
    if (
      !selectedProject ||
      !window.confirm(
        `Delete "${scenario.name}"? Scenarios with saved calculation runs cannot be deleted.`,
      )
    ) return;
    try {
      setSavingAction(`delete-${scenario.id}`);
      setError(null);
      const runs = await listEngineeringCalculations(selectedProject, scenario.id);
      if (runs.length > 0) {
        throw new Error(
          "This scenario has saved calculation runs and cannot be deleted.",
        );
      }
      await deleteProcessScenario(selectedProject, scenario.id);
      setScenarios((current) =>
        current.filter((item) => item.id !== scenario.id),
      );
      setCompareIds((current) => current.filter((id) => id !== scenario.id));
      if (activeScenarioId === scenario.id) {
        onSelectActiveScenario(selectedProject, null);
      }
      setNotice("Scenario deleted.");
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError));
    } finally {
      setSavingAction(null);
    }
  }

  async function runCalculation(
    scenario: ProcessScenario,
    calculationType: EngineeringCalculationType,
  ) {
    if (!selectedProject) return;
    setRunningCalculation(`${scenario.id}:${calculationType}`);
    setError(null);
    try {
      let analysisInputs: Record<string, unknown>;
      try {
        analysisInputs = JSON.parse(engineeringAnalysisJson);
        if (analysisInputs === null || Array.isArray(analysisInputs) || typeof analysisInputs !== "object") {
          throw new Error("Engineering analysis inputs must be a JSON object.");
        }
      } catch (parseError) {
        throw parseError instanceof Error ? parseError : new Error("Invalid engineering analysis JSON.");
      }
      await runEngineeringCalculation(selectedProject, scenario.id, calculationType, analysisInputs);
      const runs = await listEngineeringCalculations(selectedProject, scenario.id);
      setCalculationRuns((current) => [
        ...runs,
        ...current.filter((item) => item.scenario_id !== scenario.id),
      ]);
      setNotice(
        calculationType === "mass_balance"
          ? "Mass-balance calculation run recorded."
          : "Engineering calculation run recorded; review its readiness and limitations.",
      );
    } catch (calculationError) {
      setError(getApiErrorMessage(calculationError));
    } finally {
      setRunningCalculation(null);
    }
  }

  async function runAdsorptionModel(
    model: "langmuir" | "freundlich" | "clausius" | "dual" | "ergun",
  ) {
    try {
      const payload = JSON.parse(adsorptionModelJson);
      if (payload === null || Array.isArray(payload) || typeof payload !== "object") {
        throw new Error("Adsorption model inputs must be a JSON object.");
      }
      setError(null);
      const response =
        model === "langmuir" ? await runLangmuirIsotherm(payload) :
        model === "freundlich" ? await runFreundlichIsotherm(payload) :
        model === "clausius" ? await runClausiusClapeyron(payload) :
        model === "dual" ? await runDualExponentialKinetics(payload) :
        await runErgunPressureDrop(payload);
      setAdsorptionModelResult(response);
      setNotice("Source-declared adsorption or pressure model evaluated.");
    } catch (modelError) {
      setError(getApiErrorMessage(modelError));
    }
  }

  function toggleCompare(id: string) {
    setCompareIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : current.length < 3
          ? [...current, id]
          : current,
    );
  }

  if (projects.length === 0) {
    return (
      <section className="process-empty">
        <div className="process-empty__eyebrow">PROJECT WORKSPACE REQUIRED</div>
        <h2>Create a project to begin process design</h2>
        <p>Process sources, datasets, and scenarios are kept inside their owning project.</p>
        <button className="button button--primary" type="button" onClick={onNavigateToProjects}>
          Open projects
        </button>
      </section>
    );
  }

  return (
    <div className="process-designer">
      <section className="process-hero">
        <div>
          <div className="process-kicker">PROJECT INPUTS · TRACEABLE SCENARIOS</div>
          <h2>Process Designer</h2>
          <p>
            Organize industrial sources, gas streams, evidence, materials, and
            process configurations. This workspace records inputs; it does not
            calculate capture performance.
          </p>
        </div>
        <label className="process-field engineering-analysis-input">
          <span>Source-declared adsorption science inputs (JSON)</span>
          <textarea
            value={adsorptionModelJson}
            onChange={(event) => setAdsorptionModelJson(event.target.value)}
            aria-label="Adsorption science inputs"
          />
        </label>
        <div className="engineering-actions" aria-label="Adsorption science calculations">
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("langmuir")}>Langmuir isotherm</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("freundlich")}>Freundlich isotherm</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("clausius")}>Clausius-Clapeyron</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("dual")}>Dual-exponential kinetics</button>
          <button className="button button--secondary" type="button" onClick={() => void runAdsorptionModel("ergun")}>Ergun pressure drop</button>
        </div>
        {adsorptionModelResult && (
          <div className="engineering-run">
            <div className="engineering-run__heading">
              <strong>Adsorption science result</strong>
              <span className={`process-status ${adsorptionModelResult.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                {adsorptionModelResult.status === "ready" ? "READY" : "BLOCKED"}
              </span>
            </div>
            <pre>{JSON.stringify(adsorptionModelResult, null, 2)}</pre>
          </div>
        )}
        <div className="process-hero__badge">
          <span aria-hidden="true" />
          INPUTS ONLY
        </div>
      </section>

      <div className="process-toolbar">
        <label className="process-field process-field--project">
          <span>Project</span>
          <select
            aria-label="Process project"
            value={selectedProject}
            onChange={(event) => {
              const nextProject = event.target.value;
              if (
                nextProject !== selectedProject &&
                hasUnsavedInputs &&
                !window.confirm("You have unsaved process inputs. Switch projects and discard them?")
              ) {
                return;
              }
              if (nextProject !== selectedProject) {
                onUnsavedChangesChange("process-designer", false);
              }
              setSelectedProject(nextProject);
              setIndustryCode("");
              setTechnologyCode("");
              setSourceId("");
              setGasStreamId("");
              setReferenceCaseId("");
              setConfigurationId("");
              setMaterialId("");
              setDatasetId("");
              setProcessedDatasetId("");
              onSelectProject(nextProject || null);
            }}
          >
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
        <label className="process-field process-field--industry">
          <span>Industry</span>
          <select
            aria-label="Industry"
            required
            value={industryCode}
            onChange={(event) => {
              const selected = industries.find((industry) => industry.code === event.target.value);
              setIndustryCode(selected?.code ?? "");
            }}
          >
            <option value="">Select an industry</option>
            {industries.map((industry) => (
              <option key={industry.code} value={industry.code}>
                {industry.name}
              </option>
            ))}
          </select>
        </label>
        <div className="process-toolbar__meta">
          <span>{sources.length} sources</span>
          <span>{gasStreams.length} gas streams</span>
          <span>{scenarios.length} scenarios</span>
        </div>
      </div>

      {error && <div className="process-alert process-alert--error" role="alert">{error}</div>}
      {notice && <div className="process-alert process-alert--notice" role="status">{notice}</div>}
      {loading && <div className="process-loading" role="status">Loading project process data…</div>}

      <div className="process-workflow">
        <section className="process-card" aria-labelledby="process-source-heading">
          <div className="process-card__heading">
            <span className="process-step">01</span>
            <div>
              <h3 id="process-source-heading">Emission source</h3>
              <p>Define one or more sources for this industry. No plant defaults are prefilled.</p>
            </div>
          </div>
          <form className="process-form" onSubmit={submitSource}>
            <label className="process-field">
              <span>Source name</span>
              <input required maxLength={160} value={sourceName} onChange={(event) => setSourceName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Source category</span>
              <input required maxLength={96} placeholder="Enter the source type as supplied" value={sourceCategory} onChange={(event) => setSourceCategory(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Location (optional)</span>
              <input maxLength={240} value={sourceLocation} onChange={(event) => setSourceLocation(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Operator (optional)</span>
              <input maxLength={240} value={sourceOperator} onChange={(event) => setSourceOperator(event.target.value)} />
            </label>
            <button className="button button--primary" disabled={!selectedProject || !industryCode || savingAction === "source"} type="submit">
              {savingAction === "source" ? "Saving…" : "Save source"}
            </button>
          </form>
          <label className="process-field process-field--full">
            <span>Selected source</span>
            <select aria-label="Selected emission source" value={sourceId} onChange={(event) => setSourceId(event.target.value)}>
              <option value="">Not selected</option>
              {sources.filter((source) => source.industry_code === industryCode).map((source) => (
                <option key={source.id} value={source.id}>{source.name} · {source.source_category}</option>
              ))}
            </select>
          </label>
        </section>

        <section className="process-card" aria-labelledby="process-gas-heading">
          <div className="process-card__heading">
            <span className="process-step">02</span>
            <div>
              <h3 id="process-gas-heading">Gas stream & conditions</h3>
              <p>Enter supplied values with their original units, or import a row from a processed dataset.</p>
            </div>
          </div>
          <form className="process-form" onSubmit={submitGasStream}>
            <label className="process-field process-field--full">
              <span>Stream name</span>
              <input required maxLength={160} value={streamName} onChange={(event) => setStreamName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Composition basis</span>
              <select value={compositionBasis} onChange={(event) => setCompositionBasis(event.target.value as "wet" | "dry" | "unknown")}>
                <option value="unknown">Unknown / not supplied</option>
                <option value="wet">Wet basis</option>
                <option value="dry">Dry basis</option>
              </select>
            </label>
            <div className="process-subheading process-field--full">Gas composition · preserve source units</div>
            {COMPONENTS.map(([code, label]) => (
              <div className="process-value-pair" key={code}>
                <label className="process-field">
                  <span>{label} value</span>
                  <input inputMode="decimal" aria-label={`${label} value`} value={componentDraft[code].value} onChange={(event) => setComponentDraft((current) => ({ ...current, [code]: { ...current[code], value: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Original unit</span>
                  <input aria-label={`${label} original unit`} placeholder="Not inferred" value={componentDraft[code].unit} onChange={(event) => setComponentDraft((current) => ({ ...current, [code]: { ...current[code], unit: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Unit source (optional)</span>
                  <input aria-label={`${label} unit source`} placeholder="Not supplied" value={componentDraft[code].unitSource} onChange={(event) => setComponentDraft((current) => ({ ...current, [code]: { ...current[code], unitSource: event.target.value } }))} />
                </label>
              </div>
            ))}
            <div className="process-subheading process-field--full">Flow and operating conditions</div>
            {CONDITION_FIELDS.map(([key, label]) => (
              <div className="process-value-pair" key={key}>
                <label className="process-field">
                  <span>{label}</span>
                  <input inputMode="decimal" aria-label={label} value={conditionDraft[key].value} onChange={(event) => setConditionDraft((current) => ({ ...current, [key]: { ...current[key], value: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Original unit</span>
                  <input aria-label={`${label} unit`} placeholder="Not inferred" value={conditionDraft[key].unit} onChange={(event) => setConditionDraft((current) => ({ ...current, [key]: { ...current[key], unit: event.target.value } }))} />
                </label>
                <label className="process-field">
                  <span>Unit source (optional)</span>
                  <input aria-label={`${label} unit source`} placeholder="Not supplied" value={conditionDraft[key].unitSource} onChange={(event) => setConditionDraft((current) => ({ ...current, [key]: { ...current[key], unitSource: event.target.value } }))} />
                </label>
              </div>
            ))}
            <button className="button button--primary" disabled={!selectedProject || !industryCode || savingAction === "gas-stream"} type="submit">
              {savingAction === "gas-stream" ? "Saving…" : "Save manual gas stream"}
            </button>
          </form>

          <div className="process-divider"><span>OR USE AN UPLOADED DATASET</span></div>
          <div className="process-upload">
            <label className="process-file">
              <span>{uploading ? "Uploading original file…" : "Upload CSV or XLSX"}</span>
              <input
                type="file"
                accept=".csv,.xlsx"
                disabled={uploading || !selectedProject}
                onChange={(event) => {
                  void uploadGasFile(event.target.files?.[0]);
                  event.currentTarget.value = "";
                }}
              />
            </label>
            {uploadProgress !== null && (
              <div className="process-progress" aria-live="polite">
                <div><span style={{ width: `${uploadProgress}%` }} /></div>
                <small>{uploadProgress}%</small>
              </div>
            )}
            {datasets.length === 0 ? (
              <p className="process-helper">Uploaded files remain in Dataset Explorer. Map columns there before using a row as a gas stream.</p>
            ) : (
              <div className="process-import">
                <label className="process-field">
                  <span>Uploaded dataset</span>
                  <select value={datasetId} onChange={(event) => setDatasetId(event.target.value)}>
                    <option value="">Choose a dataset</option>
                    {datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.original_filename}</option>)}
                  </select>
                </label>
                <button className="button button--secondary" type="button" onClick={onNavigateToDataset}>
                  Map columns in Dataset Explorer
                </button>
                {processedVersions.length === 0 && datasetId && (
                  <p className="process-helper">Create a processed version with explicit column mappings in Dataset Explorer, then return here.</p>
                )}
                {processedVersions.length > 0 && (
                  <form className="process-form" onSubmit={importGasStream}>
                    <label className="process-field">
                      <span>Processed version</span>
                      <select value={processedDatasetId} onChange={(event) => setProcessedDatasetId(event.target.value)}>
                        {processedVersions.map((version) => <option key={version.id} value={version.id}>Version {version.version} · {version.status}</option>)}
                      </select>
                    </label>
                    <label className="process-field">
                      <span>Source row number</span>
                      <input type="number" min="2" step="1" value={sourceRow} onChange={(event) => setSourceRow(event.target.value)} />
                    </label>
                    <label className="process-field process-field--full">
                      <span>Gas stream name</span>
                      <input required value={importStreamName} onChange={(event) => setImportStreamName(event.target.value)} />
                    </label>
                    <div className="process-subheading process-field--full">Map columns explicitly · select only fields present in the file</div>
                    {[...COMPONENTS, ...CONDITION_FIELDS].map(([key, label]) => {
                      const mappingOptions = selectedVersion?.mappings ?? [];
                      const selectedMapping = mappingOptions.find((mapping) => mapping.source_column_index === Number(columnSelections[key]));
                      return (
                        <div className="process-value-pair" key={key}>
                          <label className="process-field">
                            <span>{label} source column</span>
                            <select
                              value={columnSelections[key]}
                              onChange={(event) => setColumnSelections((current) => ({ ...current, [key]: event.target.value }))}
                            >
                              <option value="">Not mapped</option>
                              {mappingOptions.map((mapping) => (
                                <option key={`${mapping.source_column_index}-${mapping.source_column_name}`} value={mapping.source_column_index}>
                                  {mapping.source_column_name} · {mapping.meaning_label}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="process-field">
                            <span>Original unit</span>
                            <input
                              aria-label={`${label} imported unit`}
                              placeholder={selectedMapping?.unit ?? "Required if mapped"}
                              value={columnUnits[key]}
                              onChange={(event) => setColumnUnits((current) => ({ ...current, [key]: event.target.value }))}
                            />
                          </label>
                          <label className="process-field">
                            <span>Unit source (optional)</span>
                            <input
                              aria-label={`${label} imported unit source`}
                              placeholder={selectedMapping?.unit_source ?? "Not supplied"}
                              value={columnUnitSources[key]}
                              onChange={(event) => setColumnUnitSources((current) => ({ ...current, [key]: event.target.value }))}
                            />
                          </label>
                        </div>
                      );
                    })}
                    <label className="process-field">
                      <span>Composition basis</span>
                      <select value={compositionBasis} onChange={(event) => setCompositionBasis(event.target.value as "wet" | "dry" | "unknown")}>
                        <option value="unknown">Unknown / not supplied</option>
                        <option value="wet">Wet basis</option>
                        <option value="dry">Dry basis</option>
                      </select>
                    </label>
                    <button className="button button--primary" disabled={!selectedVersion || !industryCode || savingAction === "dataset-gas-stream"} type="submit">
                      {savingAction === "dataset-gas-stream" ? "Importing…" : "Create gas stream from row"}
                    </button>
                  </form>
                )}
              </div>
            )}
          </div>

          <label className="process-field process-field--full">
            <span>Selected gas stream</span>
            <select aria-label="Selected gas stream" value={gasStreamId} onChange={(event) => { setGasStreamId(event.target.value); if (event.target.value) setReferenceCaseId(""); }}>
              <option value="">Not selected</option>
              {gasStreams.filter((stream) => stream.industry_code === industryCode).map((stream) => (
                <option key={stream.id} value={stream.id}>{stream.name}{stream.source_filename ? ` · ${stream.source_filename}` : ""}</option>
              ))}
            </select>
          </label>
          <div className="process-record-list">
            {gasStreams.filter((stream) => stream.industry_code === industryCode).map((stream) => (
              <details className="process-record" key={stream.id}>
                <summary>{stream.name}<span>{stream.validation_warnings.length} input warnings</span></summary>
                {stream.source_dataset_id && (
                  <p>Lineage: {stream.source_filename} · row {stream.source_row_number} · SHA-256 {stream.source_sha256}</p>
                )}
                <ul>{stream.validation_warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
              </details>
            ))}
          </div>
        </section>

        <section className="process-card" aria-labelledby="process-literature-heading">
          <div className="process-card__heading">
            <span className="process-step">03</span>
            <div>
              <h3 id="process-literature-heading">Literature reference cases</h3>
              <p>Enter only source evidence you have. New records remain unverified until reviewed against the original source.</p>
            </div>
          </div>
          <form className="process-form" onSubmit={submitReferenceCase}>
            <label className="process-field process-field--full">
              <span>Reference case name</span>
              <input required maxLength={160} value={referenceName} onChange={(event) => setReferenceName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>DOI (optional)</span>
              <input value={referenceDoi} onChange={(event) => setReferenceDoi(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Source URL (optional)</span>
              <input value={referenceUrl} onChange={(event) => setReferenceUrl(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Full citation (optional)</span>
              <textarea rows={2} value={referenceCitation} onChange={(event) => setReferenceCitation(event.target.value)} />
            </label>
            <div className="process-subheading process-field--full">One parameter record (optional)</div>
            <label className="process-field">
              <span>Parameter name</span>
              <input value={parameterName} onChange={(event) => setParameterName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Value (as reported)</span>
              <input value={parameterValue} onChange={(event) => setParameterValue(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Original unit</span>
              <input value={parameterUnit} onChange={(event) => setParameterUnit(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Unit source (optional)</span>
              <input value={parameterUnitSource} onChange={(event) => setParameterUnitSource(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Parameter definition</span>
              <input value={parameterDefinition} onChange={(event) => setParameterDefinition(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Basis</span>
              <input value={parameterBasis} onChange={(event) => setParameterBasis(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Page</span>
              <input value={parameterPage} onChange={(event) => setParameterPage(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Table</span>
              <input value={parameterTable} onChange={(event) => setParameterTable(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Figure</span>
              <input value={parameterFigure} onChange={(event) => setParameterFigure(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Experimental conditions (JSON, optional)</span>
              <textarea rows={2} value={parameterConditions} onChange={(event) => setParameterConditions(event.target.value)} />
            </label>
            <button className="button button--primary" disabled={!selectedProject || !industryCode || savingAction === "reference-case"} type="submit">
              {savingAction === "reference-case" ? "Saving…" : "Save unverified reference case"}
            </button>
          </form>
          <label className="process-field process-field--full">
            <span>Selected literature reference case</span>
            <select aria-label="Selected reference case" value={referenceCaseId} onChange={(event) => { setReferenceCaseId(event.target.value); if (event.target.value) setGasStreamId(""); }}>
              <option value="">Not selected</option>
              {referenceCases.filter((item) => item.industry_code === industryCode).map((item) => (
                <option key={item.id} value={item.id}>{item.name} · {item.verification_status}</option>
              ))}
            </select>
          </label>
          <div className="process-record-list">
            {referenceCases.filter((item) => item.industry_code === industryCode).map((item) => (
              <details className="process-record" key={item.id}>
                <summary>{item.name}<span>{item.verification_status.replace(/_/g, " ")}</span></summary>
                <p>{item.doi || item.source_url || "DOI/URL unavailable"} · {item.full_citation || "Citation unavailable"}</p>
                {item.validation_warnings.length > 0 && <ul>{item.validation_warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>}
                {item.parameters.map((parameter, index) => (
                  <div className="process-evidence" key={`${parameter.parameter_name}-${index}`}>
                    <div>
                      <strong>{parameter.parameter_name}</strong>
                      <span>{parameter.value ?? "Value unavailable"} {parameter.unit ?? "unit unavailable"} · {parameter.verification_status.replace(/_/g, " ")}</span>
                      <span>
                        Source location: {[parameter.page && `p. ${parameter.page}`, parameter.table && `Table ${parameter.table}`, parameter.figure && `Figure ${parameter.figure}`].filter(Boolean).join(" · ") || "Unavailable"}
                      </span>
                      <span>
                        Definition: {parameter.parameter_definition || "Unavailable"} · Basis: {parameter.basis || "Unavailable"}
                      </span>
                      <span>Unit source: {parameter.unit_source || "Unavailable"}</span>
                      {(parameter.source_url || parameter.source_doi || item.source_url || item.doi) && (
                        <a
                          href={
                            parameter.source_url ??
                            item.source_url ??
                            `https://doi.org/${(parameter.source_doi ?? item.doi ?? "").replace(/^https?:\/\/doi\.org\//i, "")}`
                          }
                          target="_blank"
                          rel="noreferrer"
                        >
                          Open primary source
                        </a>
                      )}
                    </div>
                    {isScientificReviewer && parameter.verification_status !== "verified" && (
                      <div className="process-review-action">
                        <label className="process-field">
                          <span>Reviewer note after checking the original source</span>
                          <textarea
                            rows={2}
                            value={reviewNotes[`${item.id}-${index}`] ?? ""}
                            onChange={(event) => setReviewNotes((current) => ({ ...current, [`${item.id}-${index}`]: event.target.value }))}
                          />
                        </label>
                        <button
                          className="button button--secondary"
                          disabled={savingAction === `verify-${item.id}-${index}` || !(reviewNotes[`${item.id}-${index}`] ?? "").trim()}
                          type="button"
                          onClick={() => void changeVerification(item, index, reviewNotes[`${item.id}-${index}`].trim())}
                        >
                          {savingAction === `verify-${item.id}-${index}` ? "Reviewing…" : "Record source verification"}
                        </button>
                      </div>
                    )}
                  </div>
                ))}
                {!isScientificReviewer && <small className="process-helper">Verification status can be changed only by an assigned scientific reviewer.</small>}
              </details>
            ))}
          </div>
        </section>

        <section className="process-card" aria-labelledby="process-technology-heading">
          <div className="process-card__heading">
            <span className="process-step">04</span>
            <div>
              <h3 id="process-technology-heading">Capture technology & configuration</h3>
              <p>The initial registry entry is a scope label, not a validated performance claim.</p>
            </div>
          </div>
          <label className="process-field process-field--full">
            <span>Capture technology</span>
            <select aria-label="Capture technology" value={technologyCode} onChange={(event) => setTechnologyCode(event.target.value)}>
              <option value="">Choose a technology</option>
              {technologies.map((technology) => <option key={technology.code} value={technology.code}>{technology.name}{technology.is_builtin ? " · platform scope" : " · project-defined"}</option>)}
            </select>
          </label>
          <form className="process-form" onSubmit={submitTechnology}>
            <label className="process-field process-field--full">
              <span>Add a project-defined technology</span>
              <input required maxLength={160} value={technologyName} onChange={(event) => setTechnologyName(event.target.value)} />
            </label>
            <button className="button button--secondary" disabled={!selectedProject || savingAction === "technology"} type="submit">
              {savingAction === "technology" ? "Saving…" : "Add technology"}
            </button>
          </form>
          <form className="process-form process-form--configuration" onSubmit={submitConfiguration}>
            <div className="process-subheading process-field--full">Add process configuration</div>
            <label className="process-field">
              <span>Configuration name</span>
              <input required maxLength={160} value={configurationName} onChange={(event) => setConfigurationName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Adsorber type</span>
              <input placeholder="Not prefilled" value={adsorberType} onChange={(event) => setAdsorberType(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Adsorption/desorption cycle metadata (JSON)</span>
              <textarea rows={3} value={cycleMetadata} onChange={(event) => setCycleMetadata(event.target.value)} />
            </label>
            <label className="process-field process-field--full">
              <span>Operating conditions (JSON)</span>
              <textarea rows={3} value={operatingConditions} onChange={(event) => setOperatingConditions(event.target.value)} />
              <small className="process-helper">Use unit-bearing fields: {"{ value, unit, unit_source, basis, data_classification, verification_status }"}.</small>
            </label>
            <button className="button button--primary" disabled={!selectedProject || !technologyCode || savingAction === "configuration"} type="submit">
              {savingAction === "configuration" ? "Saving…" : "Save configuration"}
            </button>
          </form>
          <label className="process-field process-field--full">
            <span>Selected process configuration</span>
            <select aria-label="Process configuration" value={configurationId} onChange={(event) => setConfigurationId(event.target.value)}>
              <option value="">Not selected</option>
              {configurations.filter((configuration) => configuration.technology_code === technologyCode).map((configuration) => (
                <option key={configuration.id} value={configuration.id}>{configuration.name}{configuration.adsorber_type ? ` · ${configuration.adsorber_type}` : ""}</option>
              ))}
            </select>
          </label>
        </section>

        <section className="process-card" aria-labelledby="process-material-heading">
          <div className="process-card__heading">
            <span className="process-step">05</span>
            <div>
              <h3 id="process-material-heading">Material record</h3>
              <p>Reuse project material records and their provenance. No prediction is available.</p>
            </div>
          </div>
          <label className="process-field process-field--full">
            <span>Selected material</span>
            <select aria-label="Material record" value={materialId} onChange={(event) => setMaterialId(event.target.value)}>
              <option value="">Not selected</option>
              {materials.map((material) => <option key={material.id} value={material.id}>{material.name}</option>)}
            </select>
          </label>
          {materialId && (
            <div className="process-material-note">
              {materials.find((material) => material.id === materialId)?.properties.length ?? 0} material properties recorded.
            </div>
          )}
          <button className="button button--secondary" type="button" onClick={onNavigateToMaterials}>
            Add or review materials
          </button>
        </section>

        <section className="process-card process-card--wide" aria-labelledby="process-scenario-heading">
          <div className="process-card__heading">
            <span className="process-step">06</span>
            <div>
              <h3 id="process-scenario-heading">Review and save a scenario</h3>
              <p>Save drafts even when incomplete; missing values stay visible and are never auto-filled.</p>
            </div>
          </div>
          <form className="process-form process-form--scenario" onSubmit={submitScenario}>
            <label className="process-field">
              <span>Scenario name</span>
              <input required maxLength={160} value={scenarioName} onChange={(event) => setScenarioName(event.target.value)} />
            </label>
            <label className="process-field">
              <span>Input source</span>
              <select
                aria-label="Scenario input source"
                value={gasStreamId ? "gas" : referenceCaseId ? "literature" : ""}
                onChange={(event) => {
                  if (event.target.value === "gas") setReferenceCaseId("");
                  if (event.target.value === "literature") setGasStreamId("");
                  if (!event.target.value) {
                    setGasStreamId("");
                    setReferenceCaseId("");
                  }
                }}
              >
                <option value="">Not selected</option>
                <option value="gas">Project gas stream</option>
                <option value="literature">Literature reference case</option>
              </select>
            </label>
            <label className="process-field process-field--full">
              <span>Scenario notes (optional)</span>
              <textarea rows={2} value={scenarioNotes} onChange={(event) => setScenarioNotes(event.target.value)} />
            </label>
            <button className="button button--primary" disabled={!selectedProject || !industryCode || !technologyCode || savingAction === "scenario"} type="submit">
              {savingAction === "scenario" ? "Saving…" : "Save scenario draft"}
            </button>
          </form>
          <div className="process-limit-note">
            <strong>Scientific boundary</strong>
            <p>
              Phase 3 predictive modeling remains not approved pending source
              verification and target definition. This page does not calculate
              capture, energy, emissions, economics, or optimization outputs.
            </p>
          </div>
          <div className="process-scenarios">
            <div className="process-scenarios__heading">
              <div>
                <h4>Saved scenarios</h4>
                <p>Select up to three to compare recorded inputs.</p>
              </div>
              <span>{scenarios.length} saved</span>
            </div>
            {scenarios.length === 0 ? (
              <div className="process-empty-inline">No scenarios saved for this project yet.</div>
            ) : (
              <div className="process-scenario-list">
                {scenarios.map((scenario) => (
                  <article className="process-scenario" key={scenario.id}>
                    <label className="process-compare-check">
                      <input
                        type="checkbox"
                        checked={compareIds.includes(scenario.id)}
                        onChange={() => toggleCompare(scenario.id)}
                        disabled={!compareIds.includes(scenario.id) && compareIds.length >= 3}
                        aria-label={`Compare ${scenario.name}`}
                      />
                      <span>Compare</span>
                    </label>
                    <div className="process-scenario__main">
                      <div className="process-scenario__title">
                        <strong>{scenario.name}</strong>
                        <span className="process-status">{scenario.validation_report.completeness === "incomplete" ? "INPUTS INCOMPLETE" : "INPUTS RECORDED"}</span>
                      </div>
                      <p>{scenario.industry_code.replace(/_/g, " ")} · {scenario.input_snapshot.capture_technology && typeof scenario.input_snapshot.capture_technology === "object" && "name" in scenario.input_snapshot.capture_technology ? String(scenario.input_snapshot.capture_technology.name) : scenario.technology_code}</p>
                      <ul className="process-missing">
                        {scenario.validation_report.missing_inputs.slice(0, 5).map((item) => <li key={item}>{warningKey(item)}</li>)}
                      </ul>
                    </div>
                    <div className="process-scenario__actions">
                      <button
                        className="button button--secondary"
                        type="button"
                        disabled={activeScenarioId === scenario.id}
                        aria-pressed={activeScenarioId === scenario.id}
                        onClick={() => onSelectActiveScenario(selectedProject, scenario.id)}
                      >
                        {activeScenarioId === scenario.id ? "Active" : "Set active"}
                      </button>
                      <input
                        aria-label={`Rename ${scenario.name}`}
                        value={renameValues[scenario.id] ?? scenario.name}
                        onChange={(event) => setRenameValues((current) => ({ ...current, [scenario.id]: event.target.value }))}
                      />
                      <button className="button button--secondary" type="button" disabled={savingAction === `rename-${scenario.id}`} onClick={() => void submitRename(scenario)}>Rename</button>
                      <button className="button button--secondary" type="button" disabled={savingAction === `duplicate-${scenario.id}`} onClick={() => void duplicateScenario(scenario)}>Duplicate</button>
                      <button className="process-delete" type="button" disabled={savingAction === `delete-${scenario.id}`} onClick={() => void removeScenario(scenario)}>Delete</button>
                      <label className="process-field engineering-analysis-input">
                        <span>Traceable engineering analysis inputs (JSON)</span>
                        <textarea
                          value={engineeringAnalysisJson}
                          onChange={(event) => setEngineeringAnalysisJson(event.target.value)}
                          aria-label={`Engineering analysis inputs for ${scenario.name}`}
                        />
                      </label>
                      <div className="engineering-actions" aria-label={`Engineering calculations for ${scenario.name}`}>
                        {(["process_chain", "process_basis", "process_run", "mass_balance", "co2_capture", "adsorption_cycle", "regeneration_cycle", "adsorbent_degradation", "energy_balance", "equipment_sizing"] as EngineeringCalculationType[]).map((calculationType) => (
                          <button
                            className="button button--secondary"
                            type="button"
                            key={calculationType}
                            disabled={runningCalculation === `${scenario.id}:${calculationType}`}
                            onClick={() => void runCalculation(scenario, calculationType)}
                          >
                            {runningCalculation === `${scenario.id}:${calculationType}` ? "Running…" : calculationType.replace(/_/g, " ")}
                          </button>
                        ))}
                      </div>
                    </div>
                    {calculationRuns.filter((run) => run.scenario_id === scenario.id).slice(0, 3).map((run) => (
                      <div className="engineering-run" key={run.id}>
                        <div className="engineering-run__heading">
                          <strong>{run.calculation_type.replace(/_/g, " ")}</strong>
                          <span className={`process-status ${run.status === "ready" ? "process-status--ready" : "process-status--blocked"}`}>
                            {run.status === "ready" ? "READY" : "BLOCKED"}
                          </span>
                        </div>
                        <p><strong>Method:</strong> {String(run.method.equation ?? "No equation recorded")}</p>
                        {run.missing_inputs.length > 0 && (
                          <p><strong>Missing inputs:</strong> {run.missing_inputs.join(", ")}</p>
                        )}
                        {run.warnings.length > 0 && (
                          <p><strong>Warnings:</strong> {run.warnings.join(" ")}</p>
                        )}
                        {Object.keys(run.results).length > 0 && (
                          <pre>{JSON.stringify(run.results, null, 2)}</pre>
                        )}
                        <p className="engineering-run__trace">
                          Version {run.calculation_version} · SHA-256 {run.input_hash.slice(0, 16)}…
                        </p>
                      </div>
                    ))}
                  </article>
                ))}
              </div>
            )}
          </div>
          {comparisonScenarios.length > 0 && (
            <div className="process-comparison" aria-label="Scenario input comparison">
              <h4>Scenario input comparison</h4>
              <div className="process-comparison__table">
                <div className="process-comparison__row process-comparison__row--head">
                  <strong>Recorded field</strong>
                  {comparisonScenarios.map((scenario) => <strong key={scenario.id}>{scenario.name}</strong>)}
                </div>
                {[
                  ["Industry", (scenario: ProcessScenario) => scenario.industry_code],
                  ["Emission source", (scenario: ProcessScenario) => scenario.source_id ?? "Not selected"],
                  ["Gas stream", (scenario: ProcessScenario) => scenario.gas_stream_id ?? "Not selected"],
                  ["Literature case", (scenario: ProcessScenario) => scenario.literature_case_id ?? "Not selected"],
                  ["Capture technology", (scenario: ProcessScenario) => scenario.technology_code],
                  ["Configuration", (scenario: ProcessScenario) => scenario.configuration_id ?? "Not selected"],
                  ["Material", (scenario: ProcessScenario) => scenario.material_id ?? "Not selected"],
                  ["Missing inputs", (scenario: ProcessScenario) => scenario.validation_report.missing_inputs.map(warningKey).join(", ") || "None reported"],
                ].map(([label, getter]) => (
                  <div className="process-comparison__row" key={String(label)}>
                    <span>{String(label)}</span>
                    {comparisonScenarios.map((scenario) => (
                      <span key={scenario.id}>{String((getter as (item: ProcessScenario) => string)(scenario))}</span>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
