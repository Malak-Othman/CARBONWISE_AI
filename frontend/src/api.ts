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

export interface DatasetPreview {
  dataset_id: string;
  row_count: number;
  column_count: number;
  duplicate_row_count: number;
  columns: DatasetColumnPreview[];
  preview_rows: (string | number | boolean | null)[][];
  warnings: string[];
  sheet_name: string | null;
}

export type DataClassification =
  | "experimental_observation"
  | "literature_value"
  | "user_input"
  | "engineering_estimate"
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

  constructor(
    message: string,
    status: number | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const runtimeEnv = (
  import.meta as ImportMeta & { env?: Record<string, string | undefined> }
).env;
const API_BASE_URL = (runtimeEnv?.VITE_API_BASE_URL ?? "http://localhost:8000").replace(
  /\/$/,
  "",
);

let csrfToken: string | null = null;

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

async function fetchApi(path: string, init: RequestInit = {}): Promise<Response> {
  try {
    return await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new ApiError(
        `Could not connect to the CARBONWISE API at ${API_BASE_URL}. Check the backend and API URL.`,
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
    throw new ApiError(
      messageFromPayload(payload, `API request failed with status ${response.status}.`),
      response.status,
    );
  }
  return payload as T;
}

export async function getCsrfToken(): Promise<string> {
  const response = await fetchApi("/api/auth/csrf");
  const payload: unknown = await readPayload(response);
  if (!response.ok) {
    throw new ApiError(
      messageFromPayload(payload, `Could not initialize API security (HTTP ${response.status}).`),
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

export function getDatasetPreview(datasetId: string): Promise<DatasetPreview> {
  return request<DatasetPreview>(
    `/api/datasets/${encodeURIComponent(datasetId)}/preview`,
  );
}

export function createProcessingVersion(
  projectId: string,
  datasetId: string,
  mappings: ColumnMapping[],
): Promise<ProcessedDataset> {
  return request<ProcessedDataset>(
    `/api/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/processing-versions`,
    {
      method: "POST",
      body: JSON.stringify({ mappings }),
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
          messageFromPayload(payload, `Dataset upload failed with status ${xhr.status}.`),
          xhr.status,
        ),
      );
    });
    xhr.addEventListener("error", () => {
      reject(
        new ApiError(
          `Could not connect to the CARBONWISE API at ${API_BASE_URL}. Check the backend and API URL.`,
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
): Promise<ProcessScenario> {
  return request(
    `/api/process/projects/${encodeURIComponent(projectId)}/scenarios/${encodeURIComponent(scenarioId)}`,
    { method: "PATCH", body: JSON.stringify({ name }) },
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

export function listModelRegistry(): Promise<ModelRegistryEntry[]> {
  return request("/api/ml/models");
}

export function requestPrediction(input: {
  project_id: string | null;
  model_id: string | null;
  feature_inputs: Record<string, string | number | null>;
  input_units: Record<string, string | null>;
}): Promise<never> {
  return request("/api/ml/predict", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function logoutAccount(): Promise<void> {
  await request<void>("/api/auth/logout", { method: "POST" });
  csrfToken = null;
}

export function getApiErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The request could not be completed.";
}
