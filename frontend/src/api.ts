export interface User {
  id: string;
  email: string;
  status: "active" | "disabled";
  is_scientific_reviewer: boolean;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description: string | null;
  status: "active" | "archived";
  created_at: string;
  updated_at: string;
}

export interface Dataset {
  id: string;
  project_id: string;
  original_filename: string;
  file_format: "csv" | "xlsx";
  file_size: number;
  content_sha256: string;
  uploaded_at: string;
  row_count: number;
  column_count: number;
  validation_status: "structurally_valid" | "needs_review";
}

export interface DatasetColumnPreview {
  name: string;
  detected_type: string;
  missing_count: number;
}

export interface DatasetWorksheetPreview {
  sheet_name: string;
  row_count: number;
  column_count: number;
  duplicate_row_count: number;
  columns: DatasetColumnPreview[];
  preview_rows: (string | number | boolean | null)[][];
  warnings: string[];
}

export interface DatasetPreview {
  dataset_id: string;
  row_count: number;
  column_count: number;
  duplicate_row_count: number;
  columns: DatasetColumnPreview[];
  preview_rows: (string | number | boolean | null)[][];
  warnings: string[];
  sheet_name: string | null;
  worksheets?: DatasetWorksheetPreview[];
  engineering_interpretation?: EngineeringDataInterpretation | null;
}

export interface EngineeringDataParameter {
  parameter: string | null;
  label: string;
  raw_value: string | number | boolean | null;
  parsed_value: number | null;
  unit: string | null;
  normalized_value: number | null;
  normalized_unit: string | null;
  basis: string | null;
  source_reference: string | null;
  classification: string;
  verification_status: string;
  status: "mapped" | "unmapped" | "ambiguous" | "missing" | "excluded";
  issue: string | null;
  alternatives: { value: number; basis: string }[];
  assumptions: string[];
  confidence: number;
  extraction_method: string;
  item_code: string | number | boolean | null;
  entity: Record<string, unknown>;
  source: {
    file: string;
    worksheet: string;
    row: number;
    column: string;
    cell: string;
    label_cell: string;
    unit_cell: string | null;
    context_cell?: string | null;
    reference_cell?: string | null;
  };
}

export interface EngineeringStreamCandidate {
  name: string;
  worksheet: string;
  industry: string | null;
  industry_code: IndustryCode | null;
  composition_basis: string;
  components: {
    component_code: string;
    value: number | null;
    unit: string | null;
    normalized_value: number | null;
    normalized_unit: string | null;
    source: EngineeringDataParameter["source"];
    classification: string;
  }[];
  flow: {
    value: number | null;
    unit: string | null;
    normalized_value: number | null;
    normalized_unit: string | null;
    source: EngineeringDataParameter["source"];
    classification: string;
  }[];
  conditions: {
    parameter: string;
    value: number | null;
    unit: string | null;
    normalized_value: number | null;
    normalized_unit: string | null;
    source: EngineeringDataParameter["source"];
    classification: string;
  }[];
  composition_sum: number | null;
  absolute_closure_residual: number | null;
  composition_complete: boolean;
  classification: string;
  status: "ready_for_project_record" | "review_required" | "existing_project_record";
  project_record_created: boolean;
  project_record_id?: string;
  reasons: string[];
}

export interface EngineeringDataWorksheet {
  sheet_name: string;
  role: string;
  header_rows: number[];
  header?: string[];
  table_count: number;
  parameter_count: number;
  excluded: boolean;
  merged_ranges: string[];
  warnings: string[];
}

export interface EngineeringDataInterpretation {
  status: "completed" | "completed_with_warnings" | "failed";
  file_name: string;
  content_sha256: string;
  worksheet_names: string[];
  worksheets: EngineeringDataWorksheet[];
  parameters: EngineeringDataParameter[];
  stream_candidates: EngineeringStreamCandidate[];
  contradictions: {
    worksheet: string;
    entity: string | null;
    parameter: string;
    source_cells: string[];
    values: number[];
    issue: string;
  }[];
  unmapped_count: number;
  attention_count: number;
  excluded_research_row_count: number;
  missing_required_inputs: string[];
  warnings: string[];
}

export interface ProjectEngineeringBasisObservation {
  observation_id: string;
  dataset_id: string;
  dataset_filename: string;
  dataset_sha256: string;
  uploaded_at: string;
  parameter: string | null;
  label: string;
  concept: string;
  scope_key: string;
  scope: string;
  raw_value: string | number | boolean | null;
  parsed_value: number | null;
  unit: string | null;
  normalized_value: number | null;
  normalized_unit: string | null;
  classification: string;
  verification_status: string;
  extraction_status: string;
  state: string;
  issue: string | null;
  alternatives: unknown[];
  assumptions: string[];
  confidence: number | null;
  extraction_method: string | null;
  source: Record<string, unknown>;
  source_reference: string | null;
  basis: string | null;
  item_code: unknown;
  entity: Record<string, unknown>;
}

export interface ProjectEngineeringBasisGroup {
  parameter: string;
  concept: string;
  scope_key: string;
  scope: string;
  status: string;
  resolved_value: {
    raw_value: string | number | boolean | null;
    unit: string | null;
    parsed_value: number | null;
    normalized_value: number | null;
    normalized_unit: string | null;
    classification: string;
    verification_status: string;
    assumptions: string[];
    basis: string | null;
    source_references: {
      observation_id: string;
      dataset_id: string;
      source: Record<string, unknown>;
      source_reference: string | null;
      confidence: number | null;
    }[];
  } | null;
  observation_ids: string[];
  reference_observation_ids: string[];
  assumption_observation_ids: string[];
  ambiguity_reason: string | null;
}

export interface ProjectEngineeringBasis {
  project_id: string;
  revision: string;
  datasets: {
    dataset_id: string;
    filename: string;
    sha256: string;
    uploaded_at: string;
    status: string;
    field_count: number;
    worksheet_names?: string[];
  }[];
  observations: ProjectEngineeringBasisObservation[];
  groups: ProjectEngineeringBasisGroup[];
  scope_ambiguities: {
    parameter: string;
    scopes: string[];
    reason: string;
    observation_ids: string[];
  }[];
  missing_reported: { dataset_id: string; filename: string; reason: string }[];
  module_gaps: Record<string, string[]>;
  calculated: {
    run_id: string;
    scenario_id: string;
    calculation_type: string;
    status: string;
    results: Record<string, unknown>;
    missing_inputs: string[];
    input_hash: string;
    created_at: string;
  }[];
  state_counts: Record<string, number>;
  warnings: string[];
}

export interface EngineeringWorkbookImportField {
  row_number: number;
  input_label: string;
  value: unknown;
  mapped_value?: unknown;
  unit: unknown | null;
  data_status: string | null;
  item_code?: string | null;
  source_column?: string | null;
  source_column_index?: number | null;
  source_basis?: unknown | null;
  source_reference?: unknown | null;
  data_classification?: string;
  verification_status?: string;
  module: string;
  target_field: string | null;
  status: "mapped" | "unmapped" | "missing" | "invalid";
  issue: string | null;
  calculation_compatibility: string;
  conversion_note: string | null;
}

export interface EngineeringWorkbookImportWorksheet {
  sheet_name: string;
  module: string;
  module_key: string;
  row_count: number;
  field_count: number;
  fields: EngineeringWorkbookImportField[];
}

export interface EngineeringWorkbookImportPreview {
  dataset_id: string;
  workbook_name: string;
  content_sha256: string;
  worksheet_count: number;
  worksheets_read: number;
  recognized_field_count: number;
  unmapped_field_count: number;
  missing_value_count: number;
  invalid_value_count: number;
  worksheets: EngineeringWorkbookImportWorksheet[];
  warnings: string[];
  calculation_notes: string[];
}

export interface EngineeringWorkbookImportResult {
  dataset_id: string;
  source_id: string;
  gas_stream_id: string;
  configuration_id: string;
  material_id: string;
  scenarios: { id: string; name: string }[];
  already_imported: boolean;
  calculation_notes: string[];
}

export type DataClassification =
  | "experimental_observation"
  | "literature_value"
  | "user_input"
  | "engineering_estimate"
  | "engineering_assumption"
  | "assumption"
  | "unknown";

export type MappedColumnRole =
  | "material_name"
  | "material_property"
  | "condition"
  | "metadata";

export type ExpectedColumnType =
  | "unspecified"
  | "text"
  | "numeric"
  | "integer"
  | "boolean"
  | "date"
  | "datetime";

export interface ColumnMapping {
  source_column_index: number;
  source_column_name: string;
  meaning_label: string;
  role: MappedColumnRole;
  expected_type: ExpectedColumnType;
  data_classification: DataClassification;
  unit: string | null;
  unit_source: string | null;
  source_reference: string | null;
}

export interface ProcessingStep {
  id: string;
  sequence: number;
  operation: string;
  parameters: Record<string, unknown>;
  output_sha256: string;
  created_at: string;
}

export interface ProcessedDataset {
  id: string;
  dataset_id: string;
  project_id: string;
  version: number;
  pipeline_version: string;
  source_filename: string;
  source_sha256: string;
  artifact_sha256: string;
  row_count: number;
  column_count: number;
  status: "completed" | "completed_with_warnings";
  created_at: string;
  mappings: ColumnMapping[];
  steps: ProcessingStep[];
}

export type IndustryCode =
  | "steel"
  | "cement"
  | "natural_gas"
  | "coal_power"
  | "refinery_petrochemical"
  | "chemical_industry"
  | "other_custom";

export interface Industry {
  code: IndustryCode;
  name: string;
  display_order: number;
}

export type ProcessClassification =
  | "experimental_data"
  | "literature_data"
  | "user_input"
  | "engineering_estimate"
  | "engineering_assumption"
  | "model_prediction";

export type VerificationStatus =
  | "verified"
  | "partially_verified"
  | "unverified"
  | "missing"
  | "user_supplied"
  | "scenario_assumption"
  | "not_applicable";

export interface CaptureTechnology {
  code: string;
  name: string;
  description: string | null;
  is_builtin: boolean;
}

export interface ProcessSource {
  id: string;
  project_id: string;
  industry_code: IndustryCode;
  name: string;
  source_category: string;
  location: string | null;
  operator: string | null;
  metadata_values: Record<string, unknown>;
  data_classification: ProcessClassification;
  verification_status: VerificationStatus;
  source_reference: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProcessMeasurement {
  value: string | null;
  unit: string | null;
  unit_source: string | null;
  basis: string | null;
  data_classification: ProcessClassification;
  verification_status: VerificationStatus;
  source_reference: string | null;
}

export interface GasComponent {
  component_code: string;
  value: string | null;
  unit: string | null;
  unit_source: string | null;
  data_classification: ProcessClassification;
  verification_status: VerificationStatus;
  source_reference: string | null;
}

export interface GasStreamConditions {
  gas_flow_rate: ProcessMeasurement;
  flow_reference_temperature: ProcessMeasurement;
  flow_reference_pressure: ProcessMeasurement;
  operating_temperature: ProcessMeasurement;
  total_pressure: ProcessMeasurement;
  co2_partial_pressure: ProcessMeasurement;
  humidity: ProcessMeasurement;
  wet_dry_basis: "wet" | "dry" | "unknown";
}

export interface GasStream {
  id: string;
  project_id: string;
  industry_code: IndustryCode;
  source_id: string | null;
  name: string;
  composition_basis: "wet" | "dry" | "unknown";
  components: GasComponent[];
  conditions: GasStreamConditions;
  data_classification: ProcessClassification;
  verification_status: VerificationStatus;
  source_reference: string | null;
  source_dataset_id: string | null;
  processed_dataset_id: string | null;
  source_row_number: number | null;
  source_filename: string | null;
  source_sha256: string | null;
  created_at: string;
  validation_warnings: string[];
}

export interface LiteratureParameter {
  parameter_name: string;
  value: string | null;
  unit: string | null;
  unit_source: string | null;
  parameter_definition: string | null;
  basis: string | null;
  source_doi: string | null;
  source_url: string | null;
  full_citation: string | null;
  page: string | null;
  table: string | null;
  figure: string | null;
  experimental_conditions: Record<string, unknown>;
  data_classification: ProcessClassification;
  verification_status: VerificationStatus;
  applicability: string | null;
  uncertainty: string | null;
  limitations: string[];
}

export interface LiteratureReferenceCase {
  id: string;
  project_id: string;
  industry_code: IndustryCode;
  source_id: string | null;
  name: string;
  doi: string | null;
  source_url: string | null;
  full_citation: string | null;
  parameters: LiteratureParameter[];
  experimental_conditions: Record<string, unknown>;
  data_classification: ProcessClassification;
  verification_status: VerificationStatus;
  applicability: string | null;
  uncertainty: string | null;
  limitations: string[];
  verified_by_user_id: string | null;
  verified_at: string | null;
  verification_note: string | null;
  created_at: string;
  validation_warnings: string[];
}

export interface ProcessConfiguration {
  id: string;
  project_id: string;
  technology_code: string;
  name: string;
  adsorber_type: string | null;
  cycle_metadata: Record<string, unknown>;
  operating_conditions: Record<string, unknown>;
  data_classification: ProcessClassification;
  created_at: string;
}

export interface ProcessScenario {
  id: string;
  project_id: string;
  industry_code: IndustryCode;
  source_id: string | null;
  gas_stream_id: string | null;
  literature_case_id: string | null;
  technology_code: string;
  configuration_id: string | null;
  material_id: string | null;
  name: string;
  status: "draft";
  input_snapshot: Record<string, unknown>;
  validation_report: {
    completeness: "incomplete" | "inputs_recorded";
    missing_inputs: string[];
    warnings: string[];
    scientific_verification: "not_assessed";
  };
  created_at: string;
  updated_at: string;
}

export type EngineeringCalculationType =
  | "phase1_integrity_chain"
  | "phase3_preliminary_equipment_sizing"
  | "phase4_engineering_tea"
  | "industrial_case"
  | "process_basis"
  | "mass_balance"
  | "molar_balance"
  | "co2_capture"
  | "adsorbent_working_capacity"
  | "adsorbent_inventory"
  | "adsorption_cycle"
  | "regeneration_cycle"
  | "adsorbent_degradation"
  | "energy_balance"
  | "equipment_sizing"
  | "process_run"
  | "process_chain"
  | "carbon_accounting"
  | "emissions"
  | "capture_optimization"
  | "economics";

export type ScientificSourceClassification =
  | "experimental_literature"
  | "industrial_measurement"
  | "equipment_vendor_specification"
  | "engineering_assumption"
  | "user_provided"
  | "calculated";

export type ScientificEvidenceStatus =
  | "missing"
  | "assumed"
  | "literature_derived"
  | "measured"
  | "calculated"
  | "unverified"
  | "partially_verified"
  | "verified";

export interface ScientificParameter {
  id: string;
  project_id: string;
  literature_reference_case_id: string | null;
  calculation_run_id: string | null;
  parameter_name: string;
  description: string | null;
  value: string | null;
  value_type: "numeric" | "qualitative";
  unit: string | null;
  source_classification: ScientificSourceClassification;
  source_doi: string | null;
  document_identifier: string | null;
  source_url: string | null;
  source_location: string | null;
  acquisition_method: string | null;
  confidence: "high" | "medium" | "low" | "unassessed";
  verification_status: ScientificEvidenceStatus;
  review_status: "pending" | "approved" | "rejected" | "not_required";
  context: Record<string, unknown>;
  limitations: string[];
  notes: string | null;
  reviewer_note: string | null;
  reviewer_user_id: string | null;
  reviewed_at: string | null;
  recorded_at: string;
  created_at: string;
}

export interface EngineeringReferenceWorkbook {
  source_filename: string;
  workbook_sha256: string;
  reference_domain: string;
  worksheet_names: string[];
  worksheet_count: number;
  record_count: number;
}

export interface EngineeringReferenceRecord {
  id: string;
  source_filename: string;
  workbook_sha256: string;
  reference_domain: string;
  worksheet_name: string;
  source_row_number: number;
  column_names: Array<string | null>;
  raw_values: unknown[];
  is_current: boolean;
  review_status: string;
  created_at: string;
}

export interface EngineeringReferenceRecordPage {
  items: EngineeringReferenceRecord[];
  total: number;
  offset: number;
  limit: number;
}

export interface TechnologyScreeningCandidate {
  reference_record_id: string;
  name: string;
  capture_type: string | null;
  feed_scope: string | null;
  comparison_scope:
    | "primary_post_combustion"
    | "major_plant_modification"
    | "outside_primary_retrofit_scope"
    | "unclassified";
  eligibility: "eligible" | "conditionally_eligible" | "unsuitable";
  feasibility_status:
    | "suitable"
    | "conditionally_suitable"
    | "unsuitable"
    | "insufficient_data"
    | "requires_major_plant_modification";
  capture_application: string;
  constraints: {
    criterion: string;
    status: string;
    mandatory: boolean;
    observed: unknown;
    reference: unknown;
    method?: string;
  }[];
  ranking: {
    status: "not_ranked";
    reason: string;
    method: null;
    criteria: unknown[];
  };
  material_selection: {
    status: "not_ranked";
    reason: string;
    method: null;
    recommended_material: null;
  };
  technology_process_model: {
    status: "ready" | "preliminary" | "blocked" | "unsupported" | "out_of_domain" | "invalid_inputs" | "balance_failed";
    model_id: string | null;
    reason: string;
  };
  reason: string[];
  missing_information: string[];
  review_status: string;
  material_reference_candidates: {
    reference_record_id: string;
    name: string;
    review_status: string;
    reference: {
      source_filename: string;
      worksheet_name: string;
      source_row_number: number;
      workbook_sha256: string;
      values: Record<string, unknown>;
    };
  }[];
  reference: {
    source_filename: string;
    worksheet_name: string;
    source_row_number: number;
    workbook_sha256: string;
    values: Record<string, unknown>;
  };
}

export interface ProjectTechnologyScreening {
  screening_run_id: string;
  basis_revision: string;
  input_hash: string;
  stale: boolean;
  stale_reason: string | null;
  created_at: string;
  project_id: string;
  scenario_id: string | null;
  source: Record<string, unknown> | null;
  gas_stream: Record<string, unknown>;
  candidates: TechnologyScreeningCandidate[];
  major_retrofit_alternatives: TechnologyScreeningCandidate[];
  out_of_scope_alternatives: TechnologyScreeningCandidate[];
  ranking: {
    status: "not_ranked";
    reason: string;
    method: null;
    criteria: unknown[];
  };
  limitations: string[];
  missing_information: string[];
}

export interface GeneratedScenarioEvaluation {
  calculation_type: string;
  status: "ready" | "blocked";
  missing_inputs: string[];
}

export interface GeneratedScenarioBatch {
  project_id: string;
  base_scenario_id: string | null;
  created_count: number;
  existing_count: number;
  created: {
    scenario: ProcessScenario;
    evaluations: GeneratedScenarioEvaluation[];
  }[];
  excluded: TechnologyScreeningCandidate[];
  limitations: string[];
}

export interface DesignBasisField {
  value: string | null;
  unit: string | null;
  status: ScientificEvidenceStatus;
  required: boolean;
  source_classification: ScientificSourceClassification | null;
  source_reference: string | null;
  doi: string | null;
  document_identifier: string | null;
  source_url: string | null;
  source_location: string | null;
  acquisition_method: string | null;
  scientific_parameter_id: string | null;
  acquisition_status:
    | "not_started"
    | "planned"
    | "assigned"
    | "in_progress"
    | "acquired"
    | "unavailable";
  responsible_party: string | null;
  evidence_note: string | null;
  notes: string | null;
}

export interface DesignBasisCatalogField {
  key: string;
  label: string;
  description: string;
  value_type: "numeric" | "qualitative";
  unit_hint: string | null;
  required: boolean;
  priority: "P1" | "P2" | "P3";
  why_required: string;
  recommended_method: string;
  acceptable_sources: ScientificSourceClassification[];
  validation_rules: string[];
}

export interface DesignBasisCatalogSection {
  key: string;
  label: string;
  fields: DesignBasisCatalogField[];
}

export interface DesignBasisVersion {
  id: string;
  project_id: string;
  version: number;
  sections: Record<string, Record<string, DesignBasisField>>;
  missing_required_count: number;
  created_by_user_id: string;
  created_at: string;
}

export interface DesignBasisResponse {
  catalog: DesignBasisCatalogSection[];
  latest: DesignBasisVersion | null;
  versions: DesignBasisVersion[];
}

export interface DataGap {
  section: string;
  field: string;
  label: string;
  priority: "P1" | "P2" | "P3";
  reason: string;
  recommended_method: string;
  acceptable_sources: ScientificSourceClassification[];
  status: ScientificEvidenceStatus;
  acquisition_status: string;
  responsible_party: string | null;
  evidence_note: string | null;
  missing_evidence: string[];
}

export interface DataGapReport {
  project_id: string;
  design_basis_version: number | null;
  total_gaps: number;
  gaps: DataGap[];
}

export interface ScientificParameterTemplate {
  name: "adsorption_experiment" | "regeneration_experiment" | "equipment_specification" | "pilot_measurement";
  filename: string;
  download_url: string;
  columns: string[];
}

export interface CalculationRun {
  id: string;
  project_id: string;
  scenario_id: string;
  calculation_type: EngineeringCalculationType;
  status: "ready" | "blocked";
  calculation_version: string;
  input_hash: string;
  input_snapshot: Record<string, unknown>;
  method: Record<string, unknown> & {
    equations?: EngineeringEquationRecord[];
  };
  assumptions: Array<Record<string, unknown>>;
  sources: Array<Record<string, unknown>>;
  warnings: string[];
  missing_inputs: string[];
  results: Record<string, unknown>;
  created_at: string;
}

export interface EngineeringEquationRecord {
  equation_id: string;
  domain: string;
  subdomain: string;
  name: string;
  formula: string;
  formula_notation: string;
  variables: Array<{ symbol: string; definition: string; unit: string }>;
  required_inputs: Array<{ name: string; unit: string }>;
  calculated_outputs: Array<{ name: string; unit: string }>;
  engineering_purpose: string;
  applicable_technology: string[];
  workflow_stages: string[];
  assumptions: string[];
  validity_range: Record<string, string>;
  limitations: string[];
  implementation_path: string;
  implementation_function: string;
  validation_status: string[];
  evidence: Array<Record<string, unknown>>;
  version: string;
  sources: Array<{
    source_id: string;
    title: string;
    authors: string;
    publication_year: number;
    publisher: string;
    doi: string | null;
    url: string;
    license: string | null;
    retrieval_status: string;
    retrieved_and_inspected: boolean;
    source_location: string;
    source_verification_status: string;
    independent_validation_status: string;
    benchmark_reference: Record<string, unknown>;
  }>;
}

export function listEngineeringEquations(): Promise<EngineeringEquationRecord[]> {
  return request("/api/engineering-equations");
}

export interface IndependentScenarioMetric {
  label: string;
  unit: string;
  direction: "min" | "max" | "context";
  value: string | null;
  status: "CALCULATED" | "MISSING_INPUT";
  missing_inputs?: string[];
}

export interface IndependentScenarioComparisonResult {
  project: { id: string; name: string };
  comparison_type: "independent_engineering_scenarios";
  common_basis: {
    valid: boolean;
    invalid: string[];
    warnings: string[];
  };
  scenarios: Array<{
    scenario_id: string;
    name: string;
    basis: Record<string, unknown>;
    status: "ready" | "blocked";
    phase2: {
      status: "ready" | "blocked";
      missing_inputs: string[];
      assumptions: Record<string, unknown>[];
      sources: Record<string, unknown>[];
    };
    phase3: {
      status: "ready" | "blocked";
      missing_inputs: string[];
      assumptions: Record<string, unknown>[];
      sources: Record<string, unknown>[];
    };
    phase4: {
      status: "ready" | "blocked";
      missing_inputs: string[];
      warnings: string[];
      assumptions: Record<string, unknown>[];
      sources: Record<string, unknown>[];
    };
    metrics: Record<string, IndependentScenarioMetric>;
    input_snapshot: Record<string, unknown>;
  }>;
  best_by_metric: Record<string, {
    scenario_id: string;
    name: string;
    value: string;
    unit: string;
    direction: "min" | "max";
  }>;
  limitations: string[];
  persistence?: {
    status: "persisted";
    calculation_types: string[];
  };
}

export interface ScenarioComparisonResult {
  project: { id: string; name: string };
  scenarios: Array<{
    id: string;
    name: string;
    industry_code: string;
    input_snapshot: Record<string, unknown>;
    validation_report: Record<string, unknown>;
  }>;
  comparison: Array<{
    calculation_type: EngineeringCalculationType;
    calculation_versions: string[];
    compatibility: "compatible" | "version_mismatch";
    scenarios: Record<string, {
      status: "ready" | "blocked" | "not_run";
      results: Record<string, unknown>;
      missing_inputs: string[];
      warnings: string[];
      calculation_version: string | null;
      run_id: string | null;
    }>;
  }>;
  incompatible: string[];
  ranking: unknown[];
  recommendation: {
    status: "unavailable";
    summary: string;
    criteria: string[];
    required_data: string[];
  };
  limitations: string[];
}

export interface DatasetValidationReport {
  id: string;
  processed_dataset_id: string;
  report: {
    scientific_status: "not_assessed";
    scientifically_verified: false;
    row_count: number;
    column_count: number;
    duplicate_row_count: number;
    mappings: {
      source_column_index: number;
      source_column_name: string;
      invalid_value_count: number;
      unit: string | null;
      unit_source: string | null;
    }[];
    warnings: string[];
    [key: string]: unknown;
  };
  created_at: string;
}

export interface MaterialProperty {
  label: string;
  value: string;
  is_quantitative: boolean;
  unit: string | null;
  unit_source: string | null;
  classification: DataClassification;
  provenance: string | null;
}

export interface Material {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  properties: MaterialProperty[];
  material_family: "chemical_absorption" | "adsorbent" | "membrane" | "calcium_looping" | "physical_absorption" | "unclassified";
  supported_technologies: string[];
  source_reference: string | null;
  source_dataset_id: string | null;
  processed_dataset_id: string | null;
  source_row_number: number | null;
  source_filename: string | null;
  source_sha256: string | null;
  mapping_approved: boolean;
  mapping_approved_at: string | null;
  version: number;
  created_at: string;
  updated_at: string;
  warnings: string[];
}

export interface MaterialSelectionCandidate {
  candidate_id: string;
  material_id: string | null;
  name: string;
  material_family: string;
  source_type: string;
  source_reference: string | null;
  source_title: string | null;
  source_url: string | null;
  review_status: string;
  evidence_category: string;
  properties: { label: string; value: unknown; unit: string | null }[];
  material_qualification?: {
    status: string;
    family: string;
    mode: string | null;
    required_properties: string[];
    available_accepted_properties: string[];
    missing_properties: string[];
    unvalidated_numeric_properties: string[];
    conflicts: { property_key: string; status: string; evidence_ids: string[]; reason: string }[];
    condition_mismatches: { property_key: string; status: string; evidence_ids: string[]; reasons: string[] }[];
    evidence_counts: Record<string, number>;
  };
  warnings: string[];
  assessment: {
    eligibility: "ELIGIBLE" | "FAIL" | "UNKNOWN";
    constraints: { constraint: string; status: "PASS" | "FAIL" | "UNKNOWN" | "NOT_APPLICABLE"; reason: string; critical: boolean }[];
    required_properties: string[];
    qualification_properties: string[];
    available_required_properties: string[];
    missing_required_properties: string[];
    model_required_properties: string[];
    available_model_properties: string[];
    missing_model_properties: string[];
    model_compatibility: { model_id: string | null; can_execute: boolean; validation_status: string; reason: string };
    ranking_status: string;
    ranking_reason: string;
    score: number | null;
    evidence: Record<string, unknown>[];
  };
}

export interface MaterialSelectionResult {
  project_id: string;
  scenario_id: string;
  technology: { id: string; name: string; family: string; mode: string };
  model: EngineeringModelDescriptor | null;
  project_conditions: { source: string; basis: string; conditions: Record<string, unknown>; missing: string[] };
  physical_absorption_screen: {
    status: string;
    feed_pressure: { value: number; unit: string } | null;
    co2_partial_pressure: { value: number; unit: string } | null;
    reason: string;
    process_model_status: string;
  } | null;
  candidates: MaterialSelectionCandidate[];
  ranking: { status: string; recommended_candidate_id: string | null; reason: string };
  reference_revision: string;
}

export interface MaterialSelectionAssessment extends MaterialSelectionResult {
  assessment_id: string;
  selected_material_id: string | null;
  basis_revision: string;
  input_hash: string;
  is_stale: boolean;
  stale_reason: string | null;
  created_at: string;
}

export interface MaterialPropertyEvidence {
  id: string;
  source_record_id: string | null;
  source: MaterialEvidenceSource | null;
  property_key: string | null;
  property_name: string;
  raw_value: string;
  raw_unit: string | null;
  normalized_value: number | null;
  normalized_unit: string | null;
  normalization_method: string | null;
  conversion_factor: number | null;
  conversion_offset: number | null;
  conversion_validation_status: string;
  derived_value: number | null;
  derived_unit: string | null;
  derivation_equation: string | null;
  derivation_input_evidence_ids: string[] | null;
  derivation_assumptions: string[] | null;
  derivation_applicability: Record<string, unknown> | null;
  derived_at: string | null;
  derivation_version: string | null;
  measurement_method: string | null;
  measurement_temperature: { value: number | null; unit: string | null };
  measurement_pressure: { value: number | null; unit: string | null; basis: string | null };
  gas_composition: Record<string, unknown> | null;
  gas_mixture_type: "pure_gas" | "mixed_gas" | null;
  humidity: { value: number | null; unit: string | null };
  concentration_basis: string | null;
  operating_mode: string | null;
  cycle_number: number | null;
  test_duration: { value: number | null; unit: string | null };
  uncertainty: Record<string, unknown> | null;
  conditions: Record<string, unknown>;
  applicable_technology: string | null;
  validity_range: Record<string, unknown>;
  evidence_category: string;
  lifecycle_status: string;
  review_status: string;
  review_checklist: Record<string, string>;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  review_note: string | null;
  source_title: string | null;
  source_publisher: string | null;
  source_authors: string | null;
  source_doi: string | null;
  source_url: string | null;
  source_location: string | null;
  supporting_excerpt: string | null;
  evidence_version: number;
  superseded_by_id: string | null;
  data_classification: string;
  warnings: string[];
  created_at: string;
}

export interface MaterialEvidenceSource {
  id: string;
  source_title: string;
  authors: string | null;
  organization: string | null;
  publication_year: number | null;
  version: string | null;
  doi: string | null;
  url: string | null;
  stable_identifier: string | null;
  publisher: string | null;
  source_type: string;
  document_access_status: string;
  license_metadata: string | null;
  retrieval_date: string | null;
  source_file_sha256: string | null;
  metadata_values?: Record<string, unknown>;
  created_at: string;
}

export interface MaterialEvidenceReviewEvent {
  id: string;
  reviewer_id: string;
  previous_status: string;
  action: string;
  rationale: string;
  checklist: Record<string, string>;
  created_at: string;
}

export type MaterialEvidenceReviewChecklist = Record<
  | "source_identifiable"
  | "material_identity_unambiguous"
  | "property_defined"
  | "units_and_basis_known"
  | "conditions_available"
  | "measurement_method_known"
  | "family_mode_applicable"
  | "validity_range_checked"
  | "uncertainty_limitations_recorded"
  | "contradictory_evidence_checked",
  "pass" | "fail" | "not_applicable"
>;

export interface ModelAvailability {
  available: boolean;
  status: "unavailable" | "available";
  reason: string;
  model_id: string | null;
  model_version: string | null;
}

export interface ModelRegistryEntry {
  id: string;
  name: string;
  version: string;
  status: "pending_review" | "approved" | "rejected" | "retired";
  framework: string | null;
  artifact_format: string | null;
  artifact_sha256: string | null;
  feature_schema: Record<string, unknown>;
  target_definition: Record<string, unknown>;
  training_configuration: Record<string, unknown>;
  validation_configuration: Record<string, unknown>;
  reproducibility_metadata: Record<string, unknown>;
  evaluation_metrics: Record<string, unknown>;
  applicability_domain: Record<string, unknown>;
  uncertainty_metadata: Record<string, unknown>;
  limitations: string[];
  approval_note: string | null;
  approved_at: string | null;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  csrf_token: string;
}

export class ApiError extends Error {
  readonly status: number | null;
  readonly kind: "network" | "http" | "client";

  constructor(
    message: string,
    status: number | null = null,
    kind: "network" | "http" | "client" =
      status === null ? "client" : "http",
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.kind = kind;
  }
}

const runtimeEnv = (
  import.meta as ImportMeta & {
    env?: { DEV?: boolean; VITE_API_BASE_URL?: string };
  }
).env;
const configuredApiBaseUrl =
  runtimeEnv?.VITE_API_BASE_URL ?? "http://localhost:8000";
const isDevelopment = runtimeEnv?.DEV === true;
const API_BASE_URL = isDevelopment
  ? ""
  : configuredApiBaseUrl.replace(/\/$/, "");

let csrfToken: string | null = null;
const sessionExpiredListeners = new Set<() => void>();

export function subscribeToSessionExpired(listener: () => void): () => void {
  sessionExpiredListeners.add(listener);
  return () => sessionExpiredListeners.delete(listener);
}

function messageFromPayload(payload: unknown, fallback: string): string {
  if (
    typeof payload === "object" &&
    payload !== null &&
    "detail" in payload
  ) {
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
    const detail = JSON.stringify(payload.detail);
    if (detail) {
      return detail;
    }
  }
  if (
    typeof payload === "object" &&
    payload !== null &&
    "reason" in payload &&
    typeof payload.reason === "string"
  ) {
    return payload.reason;
  }
  return fallback;
}

function httpErrorMessage(
  payload: unknown,
  status: number,
  fallback: string,
): string {
  if (status >= 500) {
    return `The API encountered an internal server error (HTTP ${status}). Check the backend logs for details.`;
  }
  if (
    status === 422 &&
    typeof payload === "object" &&
    payload !== null &&
    "detail" in payload &&
    Array.isArray(payload.detail)
  ) {
    const safeDetails = payload.detail.flatMap((item: unknown) => {
      if (typeof item !== "object" || item === null || !("msg" in item)) {
        return [];
      }
      const message = typeof item.msg === "string" ? item.msg : null;
      if (!message) return [];
      const location =
        "loc" in item && Array.isArray(item.loc)
          ? item.loc
              .filter((part): part is string => typeof part === "string" && part !== "body")
              .join(".")
          : "";
      return [location ? `${location}: ${message}` : message];
    });
    return safeDetails.length > 0
      ? `Input validation failed: ${safeDetails.join("; ")}`
      : "Input validation failed (HTTP 422).";
  }
  return messageFromPayload(payload, fallback);
}

function notifySessionExpired(): void {
  csrfToken = null;
  sessionExpiredListeners.forEach((listener) => listener());
}

async function fetchApi(path: string, init: RequestInit = {}): Promise<Response> {
  const method = (init.method ?? "GET").toUpperCase();
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
    });
    if (!response.ok && isDevelopment) {
      console.warn(
        `[CARBONWISE API] ${method} ${path} returned HTTP ${response.status}.`,
      );
    }
    return response;
  } catch (error) {
    if (error instanceof TypeError) {
      if (isDevelopment) {
        console.warn(
          `[CARBONWISE API] ${method} ${path} failed at the network layer (${error.name}).`,
        );
      }
      throw new ApiError(
        `Could not connect to the CARBONWISE API${API_BASE_URL ? ` at ${API_BASE_URL}` : " through the Vite development proxy"}. Check the backend and API URL.`,
        null,
        "network",
      );
    }
    throw error;
  }
}

async function readPayload(response: Response): Promise<unknown> {
  if (response.status === 204) {
    return undefined;
  }
  if (response.headers.get("content-type")?.includes("application/json")) {
    return response.json();
  }
  return response.text();
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const token = csrfToken ?? (await getCsrfToken());
    headers.set("X-CSRF-Token", token);
  }

  const response = await fetchApi(path, { ...init, method, headers });
  const payload = await readPayload(response);
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      notifySessionExpired();
    }
    const message = httpErrorMessage(
      payload,
      response.status,
      `API request failed with status ${response.status}.`,
    );
    throw new ApiError(message, response.status, "http");
  }
  return payload as T;
}

export async function exportScenarioReport(
  projectId: string,
  scenarioId: string,
  format: "pdf" | "xlsx" | "csv",
): Promise<{ blob: Blob; filename: string }> {
  const path = `/api/reports/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/export?format=${format}`;
  const response = await fetchApi(path);
  if (!response.ok) {
    const payload = await readPayload(response);
    if (response.status === 401) notifySessionExpired();
    throw new ApiError(
      httpErrorMessage(
        payload,
        response.status,
        `Report export failed (${response.status}).`,
      ),
      response.status,
    );
  }
  const disposition = response.headers.get("content-disposition") ?? "";
  const filename = disposition.match(/filename="([^"]+)"/)?.[1]
    ?? `carbonwise-report.${format}`;
  return { blob: await response.blob(), filename };
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function emailScenarioReport(
  projectId: string,
  scenarioId: string,
  recipientEmail: string,
): Promise<{ message: string }> {
  return request(
    `/api/reports/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/email`,
    {
      method: "POST",
      body: JSON.stringify({ recipient_email: recipientEmail }),
    },
  );
}

export async function getCsrfToken(): Promise<string> {
  const response = await fetchApi("/api/auth/csrf");
  const payload: unknown = await readPayload(response);
  if (!response.ok) {
    throw new ApiError(
      httpErrorMessage(
        payload,
        response.status,
        `Could not initialize API security (HTTP ${response.status}).`,
      ),
      response.status,
    );
  }
  if (
    typeof payload !== "object" ||
    payload === null ||
    !("csrf_token" in payload) ||
    typeof payload.csrf_token !== "string"
  ) {
    throw new ApiError("The API returned an invalid CSRF initialization response.");
  }
  csrfToken = payload.csrf_token;
  return csrfToken;
}

export function registerAccount(email: string, password: string): Promise<User> {
  return request<User>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function loginAccount(email: string, password: string): Promise<AuthResponse> {
  const result = await request<AuthResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  csrfToken = result.csrf_token;
  return result;
}

export function getCurrentUser(): Promise<User> {
  return request<User>("/api/auth/me");
}

export function listProjects(): Promise<Project[]> {
  return request<Project[]>("/api/projects");
}

export function createProject(
  name: string,
  description: string,
): Promise<Project> {
  return request<Project>("/api/projects", {
    method: "POST",
    body: JSON.stringify({ name, description }),
  });
}

export function updateProject(
  projectId: string,
  changes: { name?: string; description?: string },
): Promise<Project> {
  return request<Project>(`/api/projects/${encodeURIComponent(projectId)}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

export async function deleteProject(projectId: string): Promise<void> {
  await request<void>(`/api/projects/${encodeURIComponent(projectId)}`, {
    method: "DELETE",
  });
}

export function listDatasets(projectId: string): Promise<Dataset[]> {
  return request<Dataset[]>(
    `/api/projects/${encodeURIComponent(projectId)}/datasets`,
  );
}

export function getProjectEngineeringBasis(
  projectId: string,
): Promise<ProjectEngineeringBasis> {
  return request<ProjectEngineeringBasis>(
    `/api/projects/${encodeURIComponent(projectId)}/engineering-basis`,
  );
}

export function getDatasetPreview(datasetId: string): Promise<DatasetPreview> {
  return request<DatasetPreview>(
    `/api/datasets/${encodeURIComponent(datasetId)}/preview`,
  );
}

export function getEngineeringWorkbookImportPreview(
  datasetId: string,
): Promise<EngineeringWorkbookImportPreview> {
  return request<EngineeringWorkbookImportPreview>(
    `/api/datasets/${encodeURIComponent(datasetId)}/engineering-import-preview`,
  );
}

export function applyEngineeringWorkbookImport(
  projectId: string,
  datasetId: string,
  expectedContentSha256: string,
): Promise<EngineeringWorkbookImportResult> {
  return request<EngineeringWorkbookImportResult>(
    `/api/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/engineering-import`,
    {
      method: "POST",
      body: JSON.stringify({ expected_content_sha256: expectedContentSha256 }),
    },
  );
}

export function createProcessingVersion(
  projectId: string,
  datasetId: string,
  mappings: ColumnMapping[],
  sheetName?: string | null,
): Promise<ProcessedDataset> {
  return request<ProcessedDataset>(
    `/api/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/processing-versions`,
    {
      method: "POST",
      body: JSON.stringify({ mappings, sheet_name: sheetName ?? null }),
    },
  );
}

export function listProcessingVersions(
  projectId: string,
  datasetId: string,
): Promise<ProcessedDataset[]> {
  return request<ProcessedDataset[]>(
    `/api/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/processing-versions`,
  );
}

export function getDatasetLineage(datasetId: string): Promise<{
  dataset_id: string;
  project_id: string;
  source_filename: string;
  source_sha256: string;
  uploaded_at: string;
  versions: ProcessedDataset[];
}> {
  return request(
    `/api/datasets/${encodeURIComponent(datasetId)}/lineage`,
  );
}

export function getDatasetValidationReport(
  processedDatasetId: string,
): Promise<DatasetValidationReport> {
  return request(
    `/api/processed-datasets/${encodeURIComponent(processedDatasetId)}/validation-report`,
  );
}

export async function uploadDataset(
  projectId: string,
  file: File,
  onProgress: (percentage: number | null) => void,
): Promise<Dataset> {
  const token = csrfToken ?? (await getCsrfToken());
  const formData = new FormData();
  formData.append("file", file, file.name);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(
      "POST",
      `${API_BASE_URL}/api/projects/${encodeURIComponent(projectId)}/datasets`,
    );
    xhr.withCredentials = true;
    xhr.timeout = 120_000;
    xhr.setRequestHeader("X-CSRF-Token", token);
    xhr.upload.addEventListener("progress", (event) => {
      onProgress(
        event.lengthComputable
          ? Math.round((event.loaded / event.total) * 100)
          : null,
      );
    });
    xhr.addEventListener("load", () => {
      let payload: unknown;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        payload = xhr.responseText;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        if (typeof payload === "object" && payload !== null && "id" in payload) {
          resolve(payload as Dataset);
        } else {
          reject(new ApiError("The API returned invalid dataset metadata.", xhr.status));
        }
        return;
      }
      reject(
        new ApiError(
          httpErrorMessage(
            payload,
            xhr.status,
            `Dataset upload failed with status ${xhr.status}.`,
          ),
          xhr.status,
        ),
      );
    });
    xhr.addEventListener("error", () => {
      reject(
        new ApiError(
          `Could not connect to the CARBONWISE API${API_BASE_URL ? ` at ${API_BASE_URL}` : " through the Vite development proxy"}. Check the backend and API URL.`,
          null,
          "network",
        ),
      );
    });
    xhr.addEventListener("timeout", () => {
      reject(new ApiError("Dataset upload timed out. Check the connection and try again."));
    });
    xhr.send(formData);
  });
}

export async function deleteDataset(datasetId: string): Promise<void> {
  await request<void>(`/api/datasets/${encodeURIComponent(datasetId)}`, {
    method: "DELETE",
  });
}

export function listMaterials(projectId: string): Promise<Material[]> {
  return request(`/api/projects/${encodeURIComponent(projectId)}/materials`);
}

export function createMaterial(
  projectId: string,
  material: {
    name: string;
    description: string | null;
    properties: MaterialProperty[];
    source_reference: string | null;
    material_family?: Material["material_family"];
    supported_technologies?: string[];
  },
): Promise<Material> {
  return request(`/api/projects/${encodeURIComponent(projectId)}/materials`, {
    method: "POST",
    body: JSON.stringify(material),
  });
}

export function createMaterialFromDataset(
  processedDatasetId: string,
  input: {
    source_row_number: number;
    material_name: string;
    mapping_confirmed: true;
    description: string | null;
    source_reference: string | null;
  },
): Promise<Material> {
  return request(
    `/api/processed-datasets/${encodeURIComponent(processedDatasetId)}/materials`,
    {
      method: "POST",
      body: JSON.stringify(input),
    },
  );
}

export function updateMaterial(
  materialId: string,
  changes: {
    name?: string;
    description?: string | null;
    properties?: MaterialProperty[];
    source_reference?: string | null;
    material_family?: Material["material_family"];
    supported_technologies?: string[];
  },
): Promise<Material> {
  return request(`/api/materials/${encodeURIComponent(materialId)}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

export async function deleteMaterial(materialId: string): Promise<void> {
  await request<void>(`/api/materials/${encodeURIComponent(materialId)}`, {
    method: "DELETE",
  });
}

export function listIndustries(): Promise<Industry[]> {
  return request("/api/process/industries");
}

export function listCaptureTechnologies(
  projectId: string,
): Promise<CaptureTechnology[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/technologies`,
  );
}

export function createCaptureTechnology(
  projectId: string,
  input: { name: string; description: string | null },
): Promise<CaptureTechnology> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/technologies`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function listProcessSources(projectId: string): Promise<ProcessSource[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/sources`,
  );
}

export function createProcessSource(
  projectId: string,
  input: {
    industry_code: IndustryCode;
    name: string;
    source_category: string;
    location: string | null;
    operator: string | null;
    metadata_values: Record<string, unknown>;
    data_classification: ProcessClassification;
    verification_status: VerificationStatus;
    source_reference: string | null;
  },
): Promise<ProcessSource> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/sources`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function listGasStreams(projectId: string): Promise<GasStream[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/gas-streams`,
  );
}

export function createGasStream(
  projectId: string,
  input: {
    industry_code: IndustryCode;
    source_id: string | null;
    name: string;
    composition_basis: "wet" | "dry" | "unknown";
    components: GasComponent[];
    conditions: GasStreamConditions;
    data_classification: ProcessClassification;
    verification_status: VerificationStatus;
    source_reference: string | null;
  },
): Promise<GasStream> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/gas-streams`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function createGasStreamFromDataset(
  projectId: string,
  input: {
    industry_code: IndustryCode;
    source_id: string | null;
    processed_dataset_id: string;
    source_row_number: number;
    name: string;
    composition_basis: "wet" | "dry" | "unknown";
    component_columns: Record<string, number>;
    component_units: Record<string, string>;
    component_unit_sources: Record<string, string>;
    condition_columns: Record<string, number>;
    condition_units: Record<string, string>;
    condition_unit_sources: Record<string, string>;
    source_reference: string | null;
  },
): Promise<GasStream> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/gas-streams/from-dataset`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function listReferenceCases(
  projectId: string,
): Promise<LiteratureReferenceCase[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/reference-cases`,
  );
}

export function createReferenceCase(
  projectId: string,
  input: {
    industry_code: IndustryCode;
    source_id: string | null;
    name: string;
    doi: string | null;
    source_url: string | null;
    full_citation: string | null;
    parameters: LiteratureParameter[];
    experimental_conditions: Record<string, unknown>;
    data_classification: ProcessClassification;
    verification_status: VerificationStatus;
    applicability: string | null;
    uncertainty: string | null;
    limitations: string[];
  },
): Promise<LiteratureReferenceCase> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/reference-cases`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function verifyReferenceParameter(
  caseId: string,
  input: {
    parameter_index: number;
    verification_status: "verified" | "partially_verified" | "unverified";
    note: string;
  },
): Promise<LiteratureReferenceCase> {
  return request(
    `/api/process/reference-cases/${encodeURIComponent(caseId)}/verification`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function listProcessConfigurations(
  projectId: string,
): Promise<ProcessConfiguration[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/configurations`,
  );
}

export function createProcessConfiguration(
  projectId: string,
  input: {
    technology_code: string;
    name: string;
    adsorber_type: string | null;
    cycle_metadata: Record<string, unknown>;
    operating_conditions: Record<string, unknown>;
    data_classification: ProcessClassification;
  },
): Promise<ProcessConfiguration> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/configurations`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function listProcessScenarios(
  projectId: string,
): Promise<ProcessScenario[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios`,
  );
}

export function listMaterialSelectionCandidates(
  projectId: string,
  scenarioId: string,
): Promise<MaterialSelectionResult> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/material-selection/candidates`,
  );
}

export function assessMaterialSelection(
  projectId: string,
  scenarioId: string,
): Promise<MaterialSelectionAssessment> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/material-selection/assess`,
    { method: "POST" },
  );
}

export function getMaterialSelectionAssessment(
  projectId: string,
  scenarioId: string,
): Promise<MaterialSelectionAssessment> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/material-selection/assessment`,
  );
}

export function selectScenarioMaterial(
  projectId: string,
  scenarioId: string,
  candidateId: string,
  acknowledgeUnknownConstraints: boolean,
): Promise<{ selected_material_id: string; scenario_id: string; assessment: MaterialSelectionAssessment }> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/material-selection/select`,
    {
      method: "POST",
      body: JSON.stringify({
        candidate_id: candidateId,
        acknowledge_unknown_constraints: acknowledgeUnknownConstraints,
      }),
    },
  );
}

export function listMaterialEvidence(
  projectId: string,
  materialId: string,
): Promise<MaterialPropertyEvidence[]> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/materials/${encodeURIComponent(materialId)}/evidence`,
  );
}

export function listMaterialEvidenceReviews(
  projectId: string,
  materialId: string,
  evidenceId: string,
): Promise<MaterialEvidenceReviewEvent[]> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/materials/${encodeURIComponent(materialId)}/evidence/${encodeURIComponent(evidenceId)}/reviews`,
  );
}

export function listMaterialEvidenceSources(limit = 200): Promise<MaterialEvidenceSource[]> {
  return request(`/api/materials/evidence-sources?limit=${encodeURIComponent(String(limit))}`);
}

export function registerMaterialEvidenceSource(source: {
  source_title: string;
  authors?: string | null;
  organization?: string | null;
  publication_year?: number | null;
  version?: string | null;
  doi?: string | null;
  url?: string | null;
  stable_identifier?: string | null;
  publisher?: string | null;
  source_type:
    | "peer_reviewed_paper"
    | "technical_report"
    | "institutional_dataset"
    | "workbook"
    | "manufacturer_data"
    | "other";
  document_access_status?:
    | "not_checked"
    | "accessible_document"
    | "metadata_only"
    | "abstract_only"
    | "paywalled"
    | "inaccessible"
    | "available_local_file";
  license_metadata?: string | null;
  retrieval_date?: string | null;
  source_file_sha256?: string | null;
  metadata_values?: Record<string, unknown>;
}): Promise<{ source: MaterialEvidenceSource; created: boolean }> {
  return request("/api/materials/evidence-sources", {
    method: "POST",
    body: JSON.stringify(source),
  });
}

export function addMaterialEvidence(
  projectId: string,
  materialId: string,
  evidence: {
    source_record_id?: string | null;
    property_key?: string | null;
    property_name: string;
    raw_value: string;
    raw_unit: string | null;
    normalized_value: number | null;
    normalized_unit: string | null;
    measurement_method?: string | null;
    measurement_temperature_value?: number | null;
    measurement_temperature_unit?: string | null;
    measurement_pressure_value?: number | null;
    measurement_pressure_unit?: string | null;
    pressure_basis?: string | null;
    gas_composition?: Record<string, unknown> | null;
    gas_mixture_type?: "pure_gas" | "mixed_gas" | null;
    humidity_value?: number | null;
    humidity_unit?: string | null;
    concentration_basis?: string | null;
    operating_mode?: string | null;
    cycle_number?: number | null;
    test_duration_value?: number | null;
    test_duration_unit?: string | null;
    uncertainty?: Record<string, unknown> | null;
    conditions: Record<string, unknown>;
    applicable_technology: string | null;
    validity_range: Record<string, unknown>;
    evidence_category: string;
    lifecycle_status?: "DISCOVERED" | "EXTRACTED" | "NEEDS_REVIEW";
    source_type?: MaterialEvidenceSource["source_type"] | null;
    document_access_status?: MaterialEvidenceSource["document_access_status"] | null;
    source_title: string | null;
    source_publisher: string | null;
    source_authors: string | null;
    source_doi: string | null;
    source_url: string | null;
    source_location: string | null;
    source_year?: number | null;
    source_version?: string | null;
    source_license?: string | null;
    source_file_sha256?: string | null;
    supporting_excerpt?: string | null;
    derived_value?: number | null;
    derived_unit?: string | null;
    derivation_equation?: string | null;
    derivation_input_evidence_ids?: string[] | null;
    derivation_assumptions?: string[] | null;
    derivation_applicability?: Record<string, unknown> | null;
    derivation_version?: string | null;
    data_classification: string;
    warnings: string[];
  },
): Promise<MaterialPropertyEvidence & { created: boolean }> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/materials/${encodeURIComponent(materialId)}/evidence`,
    { method: "POST", body: JSON.stringify(evidence) },
  );
}

export function reviewMaterialEvidence(
  projectId: string,
  materialId: string,
  evidenceId: string,
  action: "ACCEPTED" | "REJECTED" | "SUPERSEDED",
  evidenceCategory:
    | "experimental_measurement"
    | "validated_model_parameter"
    | "official_technical_model_results"
    | "demonstration_scale_observation"
    | "manufacturer_reported_data"
    | "literature_estimate"
    | "unverified_or_incomplete",
  rationale: string,
  checklist: Partial<MaterialEvidenceReviewChecklist> = {},
  supersedingEvidenceId: string | null = null,
): Promise<MaterialPropertyEvidence> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/materials/${encodeURIComponent(materialId)}/evidence/${encodeURIComponent(evidenceId)}/review`,
    {
      method: "POST",
      body: JSON.stringify({
        action,
        evidence_category: evidenceCategory,
        rationale,
        checklist,
        superseding_evidence_id: supersedingEvidenceId,
      }),
    },
  );
}

export function getMaterialQualification(
  projectId: string,
  materialId: string,
  family: string,
  mode?: string,
): Promise<Record<string, unknown>> {
  const query = new URLSearchParams({ family });
  if (mode) query.set("mode", mode);
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/materials/${encodeURIComponent(materialId)}/qualification?${query.toString()}`,
  );
}

export function compareMaterialEvidence(
  projectId: string,
  propertyKey: string,
  evidenceIds: string[],
): Promise<Record<string, unknown>> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/materials/evidence-comparability`,
    { method: "POST", body: JSON.stringify({ property_key: propertyKey, evidence_ids: evidenceIds }) },
  );
}

export function getMaterialPropertyTemplates(
  family: string,
  mode?: string,
): Promise<Record<string, unknown>> {
  const query = new URLSearchParams({ family });
  if (mode) query.set("mode", mode);
  return request(`/api/material-evidence/property-templates?${query.toString()}`);
}

export function getProjectTechnologyScreening(
  projectId: string,
  scenarioId: string | null,
): Promise<ProjectTechnologyScreening> {
  const query = scenarioId ? `?scenario_id=${encodeURIComponent(scenarioId)}` : "";
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/technology-screening${query}`,
  );
}

export function runProjectTechnologyScreening(
  projectId: string,
  scenarioId: string | null,
): Promise<ProjectTechnologyScreening> {
  const query = scenarioId ? `?scenario_id=${encodeURIComponent(scenarioId)}` : "";
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/technology-screening/run${query}`,
    { method: "POST" },
  );
}

export interface EngineeringModelDescriptor {
  model_id: string;
  name: string;
  technology: string;
  model_type: string;
  validation_status: string;
  source_ids: string[];
  required_inputs: string[];
  optional_inputs: string[];
}

export interface EngineeringModelRun {
  run_id: string;
  project_id: string;
  scenario_id: string | null;
  engineering_basis_version: string;
  basis_revision: string;
  model_id: string;
  model_version: string;
  technology_id: string;
  material_id: string | null;
  input_hash: string;
  input_values: Record<string, unknown>;
  input_units: Record<string, unknown>;
  input_source_ids: string[];
  assumptions: Record<string, unknown>[];
  outputs: Record<string, unknown>;
  output_units: Record<string, unknown>;
  balance_errors: Record<string, unknown>;
  warnings: string[];
  missing_inputs: string[];
  limitations: string[];
  evidence_references: string[];
  status: "ready" | "preliminary" | "blocked" | "unsupported" | "out_of_domain" | "invalid_inputs" | "balance_failed";
  is_stale: boolean;
  stale_reason: string | null;
  execution_timestamp: string;
  created_at: string;
}

export interface ProcessSynthesisRun {
  id: string;
  project_id: string;
  scenario_id: string;
  engineering_model_run_id: string | null;
  engineering_basis_version: string;
  basis_revision: string;
  input_hash: string;
  status: "ready" | "completed_with_warnings" | "blocked" | "stale" | "failed";
  unit_operations: Record<string, unknown>[];
  streams: Record<string, unknown>[];
  equipment: Record<string, unknown>[];
  balance_status: Record<string, unknown>;
  warnings: string[];
  limitations: string[];
  missing_inputs: string[];
  is_stale: boolean;
  stale_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface CCUSPilotRun {
  id: string;
  project_id: string;
  scenario_id: string;
  engineering_model_run_id: string | null;
  basis_revision: string;
  input_hash: string;
  status: "ready" | "completed_with_warnings" | "blocked" | "failed";
  input_snapshot: Record<string, unknown>;
  results: Record<string, unknown>;
  assumptions: Record<string, unknown>[];
  warnings: string[];
  missing_inputs: string[];
  created_at: string;
  updated_at: string;
}

export function runPilotAssessment(
  projectId: string,
  scenarioId: string,
): Promise<CCUSPilotRun> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/pilot/run`,
    { method: "POST" },
  );
}

export function getPilotAssessment(
  projectId: string,
  scenarioId: string,
): Promise<CCUSPilotRun> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/pilot`,
  );
}

export interface ProjectWorkflowStatus {
  id?: string;
  project_id: string;
  scenario_id: string | null;
  engineering_basis_version: string;
  basis_revision: string;
  status: "pending" | "running" | "completed" | "completed_with_warnings" | "blocked" | "failed";
  stages: {
    name: string;
    status: string;
    references: string[];
    warnings: string[];
    blocking_reasons: string[];
  }[];
  warnings: string[];
  blocking_reasons: string[];
  started_at?: string;
  completed_at?: string | null;
}

export function listEngineeringModels(): Promise<{ models: EngineeringModelDescriptor[]; sources: Record<string, unknown>[] }> {
  return request("/api/engineering-models");
}

export function runEngineeringModel(
  projectId: string,
  scenarioId: string,
  modelId: string,
  payload: Record<string, unknown>,
): Promise<EngineeringModelRun> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/engineering-models/${encodeURIComponent(modelId)}/run`,
    { method: "POST", body: JSON.stringify(payload) },
  );
}

export function listEngineeringModelRuns(
  projectId: string,
  scenarioId: string | null = null,
): Promise<EngineeringModelRun[]> {
  const query = scenarioId ? `?scenario_id=${encodeURIComponent(scenarioId)}` : "";
  return request(`/api/process/projects/${encodeURIComponent(projectId)}/engineering-model-runs${query}`);
}

export function generateProcessSynthesis(
  projectId: string,
  scenarioId: string,
): Promise<ProcessSynthesisRun> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/process-synthesis`,
    { method: "POST" },
  );
}

export function getProcessSynthesis(
  projectId: string,
  scenarioId: string,
): Promise<ProcessSynthesisRun> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/process-synthesis`,
  );
}

export function getProjectWorkflow(
  projectId: string,
  scenarioId: string | null = null,
): Promise<ProjectWorkflowStatus> {
  const query = scenarioId ? `?scenario_id=${encodeURIComponent(scenarioId)}` : "";
  return request(`/api/process/projects/${encodeURIComponent(projectId)}/workflow${query}`);
}

export function runProjectWorkflow(
  projectId: string,
  scenarioId: string | null = null,
): Promise<ProjectWorkflowStatus> {
  const query = scenarioId ? `?scenario_id=${encodeURIComponent(scenarioId)}` : "";
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/workflow/run${query}`,
    { method: "POST" },
  );
}

export function generateProjectScenarios(
  projectId: string,
  scenarioId: string | null,
): Promise<GeneratedScenarioBatch> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/generate`,
    {
      method: "POST",
      body: JSON.stringify({ scenario_id: scenarioId }),
    },
  );
}

export function createProcessScenario(
  projectId: string,
  input: {
    name: string;
    industry_code: IndustryCode;
    source_id: string | null;
    gas_stream_id: string | null;
    literature_case_id: string | null;
    technology_code: string;
    configuration_id: string | null;
    material_id: string | null;
    operating_overrides: Record<string, ProcessMeasurement>;
    notes: string | null;
  },
): Promise<ProcessScenario> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function renameProcessScenario(
  projectId: string,
  scenarioId: string,
  name: string,
  notes?: string | null,
): Promise<ProcessScenario> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(notes === undefined ? { name } : { name, notes }),
    },
  );
}

export function saveProcessScenarioAnalysisInputs(
  projectId: string,
  scenarioId: string,
  scenarioName: string,
  analysisInputs: Record<string, unknown>,
): Promise<ProcessScenario> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({
        name: scenarioName,
        analysis_inputs: analysisInputs,
      }),
    },
  );
}

export function duplicateProcessScenario(
  projectId: string,
  scenarioId: string,
): Promise<ProcessScenario> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/duplicate`,
    { method: "POST" },
  );
}

export async function deleteProcessScenario(
  projectId: string,
  scenarioId: string,
): Promise<void> {
  await request<void>(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}`,
    { method: "DELETE" },
  );
}

export function runEngineeringCalculation(
  projectId: string,
  scenarioId: string,
  calculationType: EngineeringCalculationType,
  analysisInputs: Record<string, unknown> = {},
): Promise<CalculationRun> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/calculations`,
    {
      method: "POST",
      body: JSON.stringify({
        calculation_type: calculationType,
        analysis_inputs: analysisInputs,
      }),
    },
  );
}

export function listEngineeringCalculations(
  projectId: string,
  scenarioId: string,
): Promise<CalculationRun[]> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}/calculations`,
  );
}

export function compareProcessScenarios(
  projectId: string,
  scenarioIds: string[],
): Promise<ScenarioComparisonResult> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/compare`,
    {
      method: "POST",
      body: JSON.stringify({ scenario_ids: scenarioIds }),
    },
  );
}

export function compareIndependentEngineeringScenarios(
  projectId: string,
  scenarioIds: string[],
): Promise<IndependentScenarioComparisonResult> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/engineering-compare`,
    {
      method: "POST",
      body: JSON.stringify({ scenario_ids: scenarioIds }),
    },
  );
}

export interface PresentationEngineeringEvaluation {
  mode: "live_engineering";
  phase1_phase2: Record<string, unknown>;
  phase3: Record<string, unknown>;
  phase4: Record<string, unknown>;
  scenarios: unknown;
}

export async function evaluatePresentationEngineering(
  snapshot: Record<string, unknown>,
  scenarios: Array<Record<string, unknown>>,
): Promise<PresentationEngineeringEvaluation> {
  const response = await fetch(`${API_BASE_URL}/api/demo/engineering-evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ snapshot, scenarios }),
  });
  if (!response.ok) {
    throw new ApiError(
      `Presentation engineering evaluation failed with status ${response.status}.`,
      response.status,
      "http",
    );
  }
  return await response.json() as PresentationEngineeringEvaluation;
}

export function getMaterialVersions(materialId: string): Promise<{
  version: number;
  snapshot: Record<string, unknown>;
  changed_by_user_id: string;
  created_at: string;
}[]> {
  return request(`/api/materials/${encodeURIComponent(materialId)}/versions`);
}

export function getModelAvailability(): Promise<ModelAvailability> {
  return request("/api/ml/availability");
}

export function listScientificParameters(projectId: string): Promise<ScientificParameter[]> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scientific-parameters`,
  );
}

export function listEngineeringReferenceWorkbooks(): Promise<EngineeringReferenceWorkbook[]> {
  return request("/api/reference-library/workbooks");
}

export function listEngineeringReferenceRecords(
  filters: {
    reference_domain?: string;
    source_filename?: string;
    worksheet_name?: string;
    search?: string;
    offset?: number;
    limit?: number;
  } = {},
): Promise<EngineeringReferenceRecordPage> {
  const query = new URLSearchParams();
  for (const key of [
    "reference_domain",
    "source_filename",
    "worksheet_name",
    "search",
    "offset",
    "limit",
  ] as const) {
    const value = filters[key];
    if (value !== undefined && value !== "") query.set(key, String(value));
  }
  if (!query.has("limit")) query.set("limit", "250");
  return request(`/api/reference-library/records?${query.toString()}`);
}

export function createScientificParameter(
  projectId: string,
  input: {
    parameter_name: string;
    description: string | null;
    value: string | null;
    value_type: "numeric" | "qualitative";
    unit: string | null;
    source_classification: ScientificSourceClassification;
    literature_reference_case_id: string | null;
    source_doi: string | null;
    document_identifier: string | null;
    source_url: string | null;
    source_location: string | null;
    acquisition_method: string | null;
    confidence: "high" | "medium" | "low" | "unassessed";
    calculation_run_id: string | null;
    context: Record<string, unknown>;
    limitations: string[];
    notes: string | null;
  },
): Promise<ScientificParameter> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scientific-parameters`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function reviewScientificParameter(
  projectId: string,
  parameterId: string,
  input: {
    decision: "verified" | "rejected";
    reviewer_note: string;
    confidence: "high" | "medium" | "low" | "unassessed";
  },
): Promise<ScientificParameter> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scientific-parameters/${encodeURIComponent(parameterId)}/review`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function getEngineeringDesignBasis(
  projectId: string,
): Promise<DesignBasisResponse> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/engineering-design-basis`,
  );
}

export function saveEngineeringDesignBasisVersion(
  projectId: string,
  input: {
    base_version: number | null;
    sections: Record<string, Record<string, Omit<DesignBasisField, "status"> & {
      status: Exclude<ScientificEvidenceStatus, "verified" | "partially_verified">;
    }>>;
  },
): Promise<DesignBasisVersion> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/engineering-design-basis/versions`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function getDataGapReport(projectId: string): Promise<DataGapReport> {
  return request(`/api/projects/${encodeURIComponent(projectId)}/data-gaps`);
}

export function getScientificValidationReport(): Promise<Record<string, unknown>> {
  return request("/api/scientific-validation/report");
}

export function getScientificParameterRegistry(): Promise<Record<string, unknown>> {
  return request("/api/scientific-validation/parameter-registry");
}

export function getScientificDataCatalogue(): Promise<Record<string, unknown>> {
  return request("/api/scientific-validation/catalogue");
}

export function getScientificCohortReconciliation(): Promise<Record<string, unknown>> {
  return request("/api/scientific-validation/cohort-reconciliation");
}

export function getScientificLiteratureValidation(): Promise<Record<string, unknown>> {
  return request("/api/scientific-validation/literature");
}

export function listScientificParameterTemplates(
  projectId: string,
): Promise<{ templates: ScientificParameterTemplate[] }> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scientific-foundation/templates`,
  );
}

export async function downloadScientificParameterTemplate(
  projectId: string,
  templateName: ScientificParameterTemplate["name"],
): Promise<void> {
  const path = `/api/projects/${encodeURIComponent(projectId)}/scientific-parameter-templates/${encodeURIComponent(templateName)}`;
  const response = await fetchApi(path);
  if (!response.ok) {
    const payload = await readPayload(response);
    if (response.status === 401) notifySessionExpired();
    throw new ApiError(
      httpErrorMessage(payload, response.status, "Template download failed."),
      response.status,
    );
  }
  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = `${templateName}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export async function downloadScientificParameterExport(projectId: string): Promise<void> {
  const path = `/api/projects/${encodeURIComponent(projectId)}/scientific-parameters/export`;
  const response = await fetchApi(path);
  if (!response.ok) {
    const payload = await readPayload(response);
    if (response.status === 401) notifySessionExpired();
    throw new ApiError(
      httpErrorMessage(payload, response.status, "Scientific registry export failed."),
      response.status,
    );
  }
  const objectUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = "scientific_parameter_registry.csv";
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export function importScientificParameters(
  projectId: string,
  templateName: ScientificParameterTemplate["name"],
  csvContent: string,
): Promise<{ imported_count: number; parameter_records: ScientificParameter[] }> {
  return request(
    `/api/projects/${encodeURIComponent(projectId)}/scientific-parameters/import`,
    {
      method: "POST",
      body: JSON.stringify({ template_name: templateName, csv_content: csvContent }),
    },
  );
}

export function listModelRegistry(): Promise<ModelRegistryEntry[]> {
  return request("/api/ml/models");
}

export function requestPrediction(input: {
  project_id: string | null;
  model_id: string | null;
  feature_inputs: Record<string, string | number | null>;
  input_units: Record<string, string | null>;
}): Promise<Record<string, unknown>> {
  return request("/api/ml/predict", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export interface MP8AdsorbentCandidate {
  id: string;
  project_id: string;
  name: string;
  amine: string | null;
  support: string | null;
  properties: Record<string, unknown>;
  evidence: Record<string, unknown>;
  ranking_result: Record<string, unknown>;
  created_at: string;
}

export interface MP8OptimizationRun {
  id: string;
  project_id: string;
  scenario_id: string | null;
  objective: string;
  status: "ready" | "blocked";
  input_snapshot: Record<string, unknown>;
  input_hash: string;
  method: Record<string, unknown>;
  results: Record<string, unknown>;
  missing_inputs: string[];
  warnings: string[];
  created_at: string;
}

export interface MP8UncertaintyRun {
  id: string;
  project_id: string;
  run_type: "one_at_a_time" | "monte_carlo";
  status: "ready" | "blocked";
  input_snapshot: Record<string, unknown>;
  input_hash: string;
  method: Record<string, unknown>;
  results: Record<string, unknown>;
  missing_inputs: string[];
  warnings: string[];
  created_at: string;
}

export interface MP8DecisionReport {
  id: string;
  project_id: string;
  title: string;
  report: Record<string, unknown>;
  export_sha256: string;
  created_at: string;
}

export function getMP8MlStatus(): Promise<Record<string, unknown>> {
  return request("/api/mp8/ml/status");
}

export function listMP8Adsorbents(projectId: string): Promise<MP8AdsorbentCandidate[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/adsorbents`);
}

export function createMP8Adsorbent(projectId: string, payload: {
  name: string;
  amine: string | null;
  support: string | null;
  properties: Record<string, unknown>;
  evidence: Record<string, unknown>;
}): Promise<MP8AdsorbentCandidate> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/adsorbents`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function rankMP8Adsorbents(projectId: string, candidateIds: string[], weights: Record<string, number>): Promise<Record<string, unknown>> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/adsorbents/rank`, {
    method: "POST",
    body: JSON.stringify({ candidate_ids: candidateIds, weights }),
  });
}

export function runMP8Optimization(projectId: string, payload: Record<string, unknown>): Promise<MP8OptimizationRun> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/optimizations`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP8Optimizations(projectId: string): Promise<MP8OptimizationRun[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/optimizations`);
}

export function runMP8Uncertainty(projectId: string, payload: Record<string, unknown>): Promise<MP8UncertaintyRun> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/uncertainty`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP8Uncertainty(projectId: string): Promise<MP8UncertaintyRun[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/uncertainty`);
}

export function createMP8DecisionReport(projectId: string, payload: Record<string, unknown>): Promise<MP8DecisionReport> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/decision-reports`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP8DecisionReports(projectId: string): Promise<MP8DecisionReport[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/decision-reports`);
}

export interface MP3TEARun {
  id: string;
  project_id: string;
  scenario_id: string | null;
  status: "ready" | "blocked";
  input_snapshot: Record<string, unknown>;
  input_hash: string;
  method: Record<string, unknown>;
  results: Record<string, unknown>;
  missing_inputs: string[];
  warnings: string[];
  created_at: string;
}

export interface MP3CarbonRun {
  id: string;
  project_id: string;
  scenario_id: string | null;
  status: "ready" | "blocked";
  input_snapshot: Record<string, unknown>;
  input_hash: string;
  method: Record<string, unknown>;
  results: Record<string, unknown>;
  missing_inputs: string[];
  warnings: string[];
  created_at: string;
}

export function runMP3TEA(projectId: string, payload: Record<string, unknown>): Promise<MP3TEARun> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/tea-runs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP3TEA(projectId: string): Promise<MP3TEARun[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/tea-runs`);
}

export function runMP3Carbon(projectId: string, payload: Record<string, unknown>): Promise<MP3CarbonRun> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/carbon-runs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP3Carbon(projectId: string): Promise<MP3CarbonRun[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/carbon-runs`);
}

export interface MP3EnergyRun extends MP3CarbonRun {}

export function runMP3Energy(projectId: string, payload: Record<string, unknown>): Promise<MP3EnergyRun> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/energy-runs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP3Energy(projectId: string): Promise<MP3EnergyRun[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/energy-runs`);
}

export interface MP3SensitivityRun extends MP3CarbonRun {}

export function runMP3Sensitivity(projectId: string, payload: Record<string, unknown>): Promise<MP3SensitivityRun> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/sensitivity-runs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMP3Sensitivity(projectId: string): Promise<MP3SensitivityRun[]> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/sensitivity-runs`);
}

export function comparePhase3Scenarios(projectId: string, scenarioIds: string[]): Promise<Record<string, unknown>> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/phase3/scenario-comparison`, {
    method: "POST",
    body: JSON.stringify({ scenario_ids: scenarioIds }),
  });
}

export function runPareto(
  projectId: string,
  payload: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  return request(`/api/mp8/projects/${encodeURIComponent(projectId)}/pareto`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runLangmuirIsotherm(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return request("/api/adsorption/langmuir", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runFreundlichIsotherm(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return request("/api/adsorption/freundlich", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runClausiusClapeyron(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return request("/api/adsorption/clausius-clapeyron", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runDualExponentialKinetics(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return request("/api/adsorption/dual-exponential", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runErgunPressureDrop(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
  return request("/api/adsorption/ergun-pressure-drop", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface VisualizationRun {
  id: string;
  calculation_type?: string;
  objective?: string;
  run_type?: string;
  status: "ready" | "blocked";
  calculation_version?: string;
  input_hash: string;
  input_snapshot?: Record<string, unknown>;
  method: Record<string, unknown>;
  assumptions?: Array<Record<string, unknown>>;
  sources?: Array<Record<string, unknown>>;
  warnings: string[];
  missing_inputs: string[];
  results: Record<string, unknown>;
  created_at: string;
}

export interface VisualizationSnapshot {
  project_id: string;
  scenario: {
    id: string;
    name: string;
    industry_code: string;
    input_snapshot: Record<string, unknown>;
    validation_report: Record<string, unknown>;
  };
  engineering: VisualizationRun[];
  adsorbents: Array<Record<string, unknown>>;
  optimization: VisualizationRun[];
  uncertainty: VisualizationRun[];
  tea: VisualizationRun[];
  carbon: VisualizationRun[];
  ml: {
    approvals: Array<Record<string, unknown>>;
    training_runs: Array<Record<string, unknown>>;
  };
}

export function getVisualizationSnapshot(projectId: string, scenarioId: string): Promise<VisualizationSnapshot> {
  return request(
    `/api/visualization/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}`,
  );
}

export interface MLDatasetValidation {
  dataset_identifier: string;
  dataset_sha256: string;
  protected_dataset_hash_matches: boolean;
  dimensions: { rows: number; columns: number };
  target: Record<string, unknown>;
  doi_group_count: number;
  missing_values: Record<string, number>;
  duplicate_row_count: number;
  core_feature_manifest: Array<Record<string, unknown>>;
  excluded_target_leakage_features: string[];
  doi_feature_usage: string;
  approval_status: "rejected";
  approval_gate: string;
  unresolved_evidence: string[];
}

export interface MLDatasetApproval {
  id: string;
  project_id: string;
  dataset_identifier: string;
  dataset_sha256: string;
  status: "not_requested" | "pending_review" | "approved" | "rejected";
  target_definition: Record<string, unknown>;
  feature_manifest: Record<string, unknown>;
  source_verification: Record<string, unknown>;
  unresolved_evidence: string[];
  review_note: string | null;
  reviewer_user_id: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface MLTrainingRun {
  id: string;
  project_id: string;
  dataset_identifier: string;
  dataset_sha256: string;
  status: "blocked" | "completed" | "failed";
  approval_gate: string;
  cohort_fingerprint: string;
  feature_manifest: Record<string, unknown>;
  configuration: Record<string, unknown>;
  fold_metrics: Record<string, unknown>;
  summary_metrics: Record<string, unknown>;
  baseline_comparison: Record<string, unknown>;
  explainability: Record<string, unknown>;
  applicability_domain: Record<string, unknown>;
  reproducibility: Record<string, unknown>;
  limitations: string[];
  input_hash: string;
  created_at: string;
}

export function getMLDatasetValidation(): Promise<MLDatasetValidation> {
  return request("/api/ml/dataset-validation");
}

export function getPhase5MlStatus(): Promise<Record<string, unknown>> {
  return request("/api/ml/phase5/status");
}

export function listMLDatasetApprovals(projectId: string): Promise<MLDatasetApproval[]> {
  return request(`/api/ml/projects/${encodeURIComponent(projectId)}/dataset-approvals`);
}

export function requestMLDatasetApproval(projectId: string, payload: Record<string, unknown>): Promise<MLDatasetApproval> {
  return request(`/api/ml/projects/${encodeURIComponent(projectId)}/dataset-approvals`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listMLTrainingRuns(projectId: string): Promise<MLTrainingRun[]> {
  return request(`/api/ml/projects/${encodeURIComponent(projectId)}/training-runs`);
}

export function runMLTraining(projectId: string, payload: Record<string, unknown>): Promise<MLTrainingRun> {
  return request(`/api/ml/projects/${encodeURIComponent(projectId)}/training-runs`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logoutAccount(): Promise<void> {
  await request<void>("/api/auth/logout", { method: "POST" });
  csrfToken = null;
}

export function getApiErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The request could not be completed.";
}
