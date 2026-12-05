import json
import re
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, FiniteFloat, field_validator, model_validator

from backend.app.schemas.auth import StrictModel

DataClassification = Literal[
    "experimental_observation",
    "literature_value",
    "user_input",
    "engineering_estimate",
    "engineering_assumption",
    "assumption",
    "unknown",
]


class ColumnMapping(StrictModel):
    source_column_index: int = Field(ge=0, le=4095)
    source_column_name: str = Field(max_length=255)
    meaning_label: str = Field(min_length=1, max_length=120)
    role: Literal["material_name", "material_property", "condition", "metadata"]
    expected_type: Literal[
        "unspecified", "text", "numeric", "integer", "boolean", "date", "datetime"
    ] = "unspecified"
    data_classification: DataClassification = "unknown"
    unit: str | None = Field(default=None, max_length=80)
    unit_source: str | None = Field(default=None, max_length=500)
    source_reference: str | None = Field(default=None, max_length=1000)

    @field_validator("meaning_label")
    @classmethod
    def validate_meaning_label(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A mapping meaning is required.")
        return normalized

    @field_validator("source_column_name")
    @classmethod
    def validate_source_column_name(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Column names cannot contain null characters.")
        return value


class ProcessDatasetRequest(StrictModel):
    mappings: list[ColumnMapping] = Field(default_factory=list, max_length=4096)
    sheet_name: str | None = Field(default=None, max_length=31)

    @model_validator(mode="after")
    def validate_unique_source_columns(self):
        indexes = [mapping.source_column_index for mapping in self.mappings]
        if len(indexes) != len(set(indexes)):
            raise ValueError("A source column can be mapped only once per processing version.")
        return self


class ProcessingStepRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence: int
    operation: str
    parameters: dict[str, Any]
    output_sha256: str
    created_at: datetime


class ProcessedDatasetRead(StrictModel):
    id: UUID
    dataset_id: UUID
    project_id: UUID
    version: int
    pipeline_version: str
    source_filename: str
    source_sha256: str
    artifact_sha256: str
    row_count: int
    column_count: int
    status: Literal["completed", "completed_with_warnings"]
    created_at: datetime
    mappings: list[ColumnMapping]
    steps: list[ProcessingStepRead] = Field(default_factory=list)


class DatasetValidationReportRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    processed_dataset_id: UUID
    report: dict[str, Any]
    created_at: datetime


class DatasetLineageRead(StrictModel):
    dataset_id: UUID
    project_id: UUID
    source_filename: str
    source_sha256: str
    uploaded_at: datetime
    versions: list[ProcessedDatasetRead]


class MaterialPropertyInput(StrictModel):
    label: str = Field(min_length=1, max_length=120)
    value: str = Field(max_length=2000)
    is_quantitative: bool = False
    unit: str | None = Field(default=None, max_length=80)
    unit_source: str | None = Field(default=None, max_length=500)
    classification: DataClassification = "user_input"
    provenance: str | None = Field(default=None, max_length=1000)

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Property labels must not be blank.")
        return normalized

    @field_validator("value")
    @classmethod
    def preserve_nonblank_value(cls, value: str) -> str:
        if not value.strip():
            return ""
        return value

    @model_validator(mode="after")
    def validate_unit_provenance(self):
        if self.unit is not None and not self.unit.strip():
            self.unit = None
        if self.unit_source is not None and not self.unit_source.strip():
            self.unit_source = None
        if self.provenance is not None and not self.provenance.strip():
            self.provenance = None
        return self


class MaterialCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    properties: list[MaterialPropertyInput] = Field(default_factory=list, max_length=64)
    source_reference: str | None = Field(default=None, max_length=1000)
    material_family: Literal[
        "chemical_absorption", "adsorbent", "membrane", "calcium_looping", "physical_absorption", "unclassified"
    ] = "unclassified"
    supported_technologies: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Material name must not be blank.")
        return normalized

    @field_validator("description", "source_reference")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class MaterialUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    properties: list[MaterialPropertyInput] | None = Field(default=None, max_length=64)
    source_reference: str | None = Field(default=None, max_length=1000)
    material_family: Literal[
        "chemical_absorption", "adsorbent", "membrane", "calcium_looping", "physical_absorption", "unclassified"
    ] | None = None
    supported_technologies: list[str] | None = Field(default=None, max_length=8)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Material name must not be blank.")
        return normalized

    @field_validator("description", "source_reference")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("At least one material field must be provided.")
        if any(
            getattr(self, field) is None
            for field in self.model_fields_set
            if field in {"name", "properties"}
        ):
            raise ValueError("Material name and properties cannot be null.")
        return self


class MaterialFromDatasetRequest(StrictModel):
    source_row_number: int = Field(ge=2)
    material_name: str = Field(min_length=1, max_length=160)
    mapping_confirmed: Literal[True]
    description: str | None = Field(default=None, max_length=2000)
    source_reference: str | None = Field(default=None, max_length=1000)

    @field_validator("material_name")
    @classmethod
    def validate_material_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Material name must not be blank.")
        return normalized


class MaterialRead(StrictModel):
    id: UUID
    project_id: UUID
    name: str
    description: str | None
    properties: list[MaterialPropertyInput]
    material_family: str = "unclassified"
    supported_technologies: list[str] = Field(default_factory=list)
    source_reference: str | None
    source_dataset_id: UUID | None
    processed_dataset_id: UUID | None
    source_row_number: int | None
    source_filename: str | None
    source_sha256: str | None
    mapping_approved: bool
    mapping_approved_at: datetime | None
    version: int
    created_at: datetime
    updated_at: datetime
    warnings: list[str] = Field(default_factory=list)


class MaterialEvidenceSourceCreate(StrictModel):
    source_title: str = Field(min_length=1, max_length=500)
    authors: str | None = Field(default=None, max_length=4000)
    organization: str | None = Field(default=None, max_length=500)
    publication_year: int | None = Field(default=None, ge=1600, le=2200)
    version: str | None = Field(default=None, max_length=160)
    doi: str | None = Field(default=None, max_length=500)
    url: str | None = Field(default=None, max_length=2000)
    stable_identifier: str | None = Field(default=None, max_length=500)
    publisher: str | None = Field(default=None, max_length=500)
    source_type: Literal[
        "peer_reviewed_paper",
        "technical_report",
        "institutional_dataset",
        "workbook",
        "manufacturer_data",
        "other",
    ]
    document_access_status: Literal[
        "not_checked",
        "accessible_document",
        "metadata_only",
        "abstract_only",
        "paywalled",
        "inaccessible",
        "available_local_file",
    ] = "not_checked"
    license_metadata: str | None = Field(default=None, max_length=500)
    retrieval_date: datetime | None = None
    source_file_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    metadata_values: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_title")
    @classmethod
    def normalize_source_title(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A source title is required.")
        return normalized

    @field_validator("doi", "url", "stable_identifier", "source_file_sha256")
    @classmethod
    def normalize_source_identifiers(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def require_source_identity(self):
        if not any((self.doi, self.url, self.stable_identifier, self.source_file_sha256)):
            raise ValueError("Register a source with a DOI, URL, stable identifier, or file hash.")
        if self.source_file_sha256 is not None and re.fullmatch(r"[0-9a-fA-F]{64}", self.source_file_sha256) is None:
            raise ValueError("Source file SHA-256 must contain exactly 64 hexadecimal characters.")
        return self


class MaterialEvidenceSourceRead(StrictModel):
    id: UUID
    source_title: str
    authors: str | None
    organization: str | None
    publication_year: int | None
    version: str | None
    doi: str | None
    url: str | None
    stable_identifier: str | None
    publisher: str | None
    source_type: str
    document_access_status: str
    license_metadata: str | None
    retrieval_date: datetime | None
    source_file_sha256: str | None
    created_at: datetime


class MaterialPropertyEvidenceCreate(StrictModel):
    source_record_id: UUID | None = None
    property_key: str | None = Field(default=None, max_length=120)
    property_name: str = Field(min_length=1, max_length=120)
    raw_value: str = Field(min_length=1, max_length=2000)
    raw_unit: str | None = Field(default=None, max_length=80)
    normalized_value: FiniteFloat | None = None
    normalized_unit: str | None = Field(default=None, max_length=80)
    normalization_method: str | None = Field(default=None, max_length=160)
    measurement_method: str | None = Field(default=None, max_length=500)
    measurement_temperature_value: FiniteFloat | None = None
    measurement_temperature_unit: str | None = Field(default=None, max_length=32)
    measurement_pressure_value: FiniteFloat | None = None
    measurement_pressure_unit: str | None = Field(default=None, max_length=32)
    pressure_basis: str | None = Field(default=None, max_length=48)
    gas_composition: dict[str, Any] | None = None
    gas_mixture_type: Literal["pure_gas", "mixed_gas"] | None = None
    humidity_value: FiniteFloat | None = None
    humidity_unit: str | None = Field(default=None, max_length=32)
    concentration_basis: str | None = Field(default=None, max_length=80)
    operating_mode: str | None = Field(default=None, max_length=48)
    cycle_number: int | None = Field(default=None, ge=0)
    test_duration_value: FiniteFloat | None = None
    test_duration_unit: str | None = Field(default=None, max_length=32)
    uncertainty: dict[str, Any] | None = None
    conditions: dict[str, Any] = Field(default_factory=dict)
    applicable_technology: str | None = Field(default=None, max_length=48)
    validity_range: dict[str, Any] = Field(default_factory=dict)
    evidence_category: str = Field(default="unverified_or_incomplete", max_length=48)
    review_status: Literal["unreviewed"] = "unreviewed"
    lifecycle_status: Literal["DISCOVERED", "EXTRACTED", "NEEDS_REVIEW"] = "NEEDS_REVIEW"
    supporting_excerpt: str | None = Field(default=None, max_length=5000)
    source_title: str | None = Field(default=None, max_length=500)
    source_publisher: str | None = Field(default=None, max_length=255)
    source_authors: str | None = Field(default=None, max_length=500)
    source_doi: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    source_location: str | None = Field(default=None, max_length=255)
    source_year: int | None = Field(default=None, ge=1600, le=2200)
    source_version: str | None = Field(default=None, max_length=160)
    source_type: Literal[
        "peer_reviewed_paper",
        "technical_report",
        "institutional_dataset",
        "workbook",
        "manufacturer_data",
        "other",
    ] | None = None
    document_access_status: Literal[
        "not_checked",
        "accessible_document",
        "metadata_only",
        "abstract_only",
        "paywalled",
        "inaccessible",
        "available_local_file",
    ] | None = None
    source_license: str | None = Field(default=None, max_length=500)
    source_file_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    derived_value: FiniteFloat | None = None
    derived_unit: str | None = Field(default=None, max_length=80)
    derivation_equation: str | None = Field(default=None, max_length=2000)
    derivation_input_evidence_ids: list[UUID] | None = Field(default=None, max_length=32)
    derivation_assumptions: list[str] | None = Field(default=None, max_length=32)
    derivation_applicability: dict[str, Any] | None = None
    derivation_version: str | None = Field(default=None, max_length=80)
    data_classification: str = Field(default="unknown", max_length=40)
    warnings: list[str] = Field(default_factory=list, max_length=32)

    @model_validator(mode="after")
    def validate_derived_value_provenance(self):
        if self.derived_value is not None:
            if not self.derived_unit or not self.derivation_equation or not self.derivation_input_evidence_ids:
                raise ValueError("Derived values require a unit, equation, and input evidence references.")
        elif any(
            value is not None
            for value in (
                self.derived_unit,
                self.derivation_equation,
                self.derivation_input_evidence_ids,
                self.derivation_assumptions,
                self.derivation_applicability,
                self.derivation_version,
            )
        ):
            raise ValueError("Derivation metadata requires a derived value.")
        return self


class MaterialPropertyEvidenceReview(StrictModel):
    action: Literal["ACCEPTED", "REJECTED", "SUPERSEDED"]
    evidence_category: Literal[
        "experimental_measurement",
        "validated_model_parameter",
        "official_technical_model_results",
        "demonstration_scale_observation",
        "manufacturer_reported_data",
        "literature_estimate",
        "unverified_or_incomplete",
    ]
    rationale: str = Field(min_length=1, max_length=2000)
    superseding_evidence_id: UUID | None = None
    checklist: dict[
        Literal[
            "source_identifiable",
            "material_identity_unambiguous",
            "property_defined",
            "units_and_basis_known",
            "conditions_available",
            "measurement_method_known",
            "family_mode_applicable",
            "validity_range_checked",
            "uncertainty_limitations_recorded",
            "contradictory_evidence_checked",
        ],
        Literal["pass", "fail", "not_applicable"],
    ] = Field(default_factory=dict)

    @field_validator("rationale")
    @classmethod
    def require_rationale(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A reviewer rationale is required.")
        return normalized


class MaterialEvidenceComparabilityRequest(StrictModel):
    property_key: str = Field(min_length=1, max_length=120)
    evidence_ids: list[UUID] = Field(min_length=2, max_length=20)

    @model_validator(mode="after")
    def require_distinct_evidence(self):
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Evidence IDs must be distinct.")
        return self


class MaterialSelectionChoice(StrictModel):
    candidate_id: str = Field(min_length=1, max_length=160)
    acknowledge_unknown_constraints: bool = False


class MaterialRecordVersionRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    snapshot: dict[str, Any]
    changed_by_user_id: UUID
    created_at: datetime


class ModelRegistryCreate(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    version: str = Field(min_length=1, max_length=80)
    framework: str | None = Field(default=None, max_length=80)
    artifact_format: str | None = Field(default=None, max_length=80)
    artifact_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    feature_schema: dict[str, Any]
    target_definition: dict[str, Any]
    training_configuration: dict[str, Any]
    validation_configuration: dict[str, Any]
    reproducibility_metadata: dict[str, Any]
    evaluation_metrics: dict[str, Any]
    applicability_domain: dict[str, Any]
    uncertainty_metadata: dict[str, Any]
    limitations: list[str] = Field(max_length=100)

    @field_validator("name", "version")
    @classmethod
    def normalize_identifiers(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Model name and version must not be blank.")
        return normalized

    @field_validator("artifact_sha256")
    @classmethod
    def validate_artifact_digest(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
            raise ValueError("Artifact SHA-256 must contain exactly 64 hexadecimal characters.")
        return value.lower() if value is not None else None

    @model_validator(mode="after")
    def validate_registry_metadata(self):
        forbidden_keys = {"path", "file_path", "storage_path", "artifact_path", "local_path"}

        def validate_tree(value: Any) -> None:
            if isinstance(value, dict):
                for key, nested in value.items():
                    normalized_key = str(key).casefold()
                    if normalized_key in forbidden_keys or normalized_key.endswith("_path"):
                        raise ValueError("Model metadata must not contain local file paths.")
                    validate_tree(nested)
            elif isinstance(value, list):
                for nested in value:
                    validate_tree(nested)
            elif isinstance(value, str):
                if re.match(r"^(?:[A-Za-z]:[\\/]|\\\\|/)", value):
                    raise ValueError("Model metadata must not contain local file paths.")

        metadata = {
            "feature_schema": self.feature_schema,
            "target_definition": self.target_definition,
            "training_configuration": self.training_configuration,
            "validation_configuration": self.validation_configuration,
            "reproducibility_metadata": self.reproducibility_metadata,
            "evaluation_metrics": self.evaluation_metrics,
            "applicability_domain": self.applicability_domain,
            "uncertainty_metadata": self.uncertainty_metadata,
            "limitations": self.limitations,
        }
        try:
            encoded = json.dumps(metadata, allow_nan=False, ensure_ascii=False)
        except (TypeError, ValueError) as error:
            raise ValueError("Model metadata must be finite JSON data.") from error
        if len(encoded.encode("utf-8")) > 500_000:
            raise ValueError("Model metadata exceeds the 500 KB limit.")
        validate_tree(metadata)
        validation = self.validation_configuration
        if not isinstance(validation.get("strategy"), str) or not validation["strategy"].strip():
            raise ValueError("A validation strategy is required in model metadata.")
        if not isinstance(validation.get("group_key"), str) or not validation["group_key"].strip():
            raise ValueError("Model validation metadata must declare its group key.")
        return self


class ModelReviewRequest(StrictModel):
    decision: Literal["approve", "reject"]
    note: str = Field(min_length=1, max_length=2000)

    @field_validator("note")
    @classmethod
    def validate_note(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A review note is required.")
        return normalized


class ModelRegistryRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    version: str
    status: Literal["pending_review", "approved", "rejected", "retired"]
    framework: str | None
    artifact_format: str | None
    artifact_sha256: str | None
    feature_schema: dict[str, Any]
    target_definition: dict[str, Any]
    training_configuration: dict[str, Any]
    validation_configuration: dict[str, Any]
    reproducibility_metadata: dict[str, Any]
    evaluation_metrics: dict[str, Any]
    applicability_domain: dict[str, Any]
    uncertainty_metadata: dict[str, Any]
    limitations: list[str]
    approval_note: str | None
    approved_at: datetime | None
    created_at: datetime


class ModelAvailabilityRead(StrictModel):
    available: bool
    status: Literal["unavailable", "available"]
    reason: str
    model_id: UUID | None = None
    model_version: str | None = None


class ModelComparisonRead(StrictModel):
    id: UUID
    name: str
    evaluation_ids: list[str]
    comparison_configuration: dict[str, Any]
    results: dict[str, Any]
    limitations: list[str]
    created_at: datetime


class PredictionRequest(StrictModel):
    project_id: UUID | None = None
    model_id: UUID | None = None
    feature_inputs: dict[str, str | int | FiniteFloat | None] = Field(max_length=200)
    input_units: dict[str, str | None] = Field(default_factory=dict, max_length=200)


class PredictionUnavailableRead(StrictModel):
    status: Literal["unavailable"]
    reason: str


class PredictionAvailableRead(StrictModel):
    status: Literal["available"]
    model_status: Literal["exploratory"]
    model_name: str
    model_version: str
    predicted_co2_capacity_mmol_g: float
    output_unit: Literal["mmol/g"]
    applicability: dict[str, Any]
    limitations: list[str]


class MLDatasetApprovalRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    dataset_identifier: str
    dataset_sha256: str
    status: Literal["not_requested", "pending_review", "approved", "rejected"]
    target_definition: dict[str, Any]
    feature_manifest: dict[str, Any]
    source_verification: dict[str, Any]
    unresolved_evidence: list[str]
    review_note: str | None
    reviewer_user_id: UUID | None
    reviewed_at: datetime | None
    created_at: datetime


class MLDatasetApprovalRequest(StrictModel):
    dataset_sha256: str = Field(min_length=64, max_length=64)
    target_definition: dict[str, Any]
    feature_manifest: dict[str, Any]
    source_verification: dict[str, Any]
    unresolved_evidence: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("dataset_sha256")
    @classmethod
    def validate_sha256(cls, value: str) -> str:
        if re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
            raise ValueError("Dataset SHA-256 must contain exactly 64 hexadecimal characters.")
        return value.lower()


class MLDatasetReviewRequest(StrictModel):
    decision: Literal["approve", "reject"]
    note: str = Field(min_length=1, max_length=2000)


class MLTrainingRunRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    dataset_identifier: str
    dataset_sha256: str
    status: Literal["blocked", "completed", "failed"]
    approval_gate: str
    cohort_fingerprint: str
    feature_manifest: dict[str, Any]
    configuration: dict[str, Any]
    fold_metrics: dict[str, Any]
    summary_metrics: dict[str, Any]
    baseline_comparison: dict[str, Any]
    explainability: dict[str, Any]
    applicability_domain: dict[str, Any]
    reproducibility: dict[str, Any]
    limitations: list[str]
    input_hash: str
    created_at: datetime


class MLTrainingRequest(StrictModel):
    dataset_identifier: Literal["data/processed/modeling_dataset.csv"]
    dataset_sha256: str = Field(min_length=64, max_length=64)
    features: list[str] = Field(default_factory=list, max_length=100)
    random_seed: int = Field(default=42, ge=0, le=2147483647)
    folds: int | None = Field(default=None, ge=2, le=10)

    @field_validator("dataset_sha256")
    @classmethod
    def validate_training_sha256(cls, value: str) -> str:
        if re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
            raise ValueError("Dataset SHA-256 must contain exactly 64 hexadecimal characters.")
        return value.lower()
