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
