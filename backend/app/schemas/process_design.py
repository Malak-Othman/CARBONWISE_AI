import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator, model_validator

from backend.app.schemas.auth import StrictModel

ProcessClassification = Literal[
    "experimental_data",
    "published_experimental_data",
    "literature_data",
    "unverified_benchmark",
    "user_input",
    "engineering_estimate",
    "engineering_assumption",
    "model_prediction",
]

VerificationStatus = Literal[
    "verified",
    "partially_verified",
    "unverified",
    "missing",
    "user_supplied",
    "scenario_assumption",
    "not_applicable",
]

IndustryCode = Literal[
    "steel",
    "cement",
    "natural_gas",
    "coal_power",
    "refinery_petrochemical",
    "chemical_industry",
    "other_custom",
]


def _validate_json_size(value: Any, *, limit: int = 100_000) -> Any:
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("Values must be finite JSON data.") from error
    if len(encoded.encode("utf-8")) > limit:
        raise ValueError(f"Structured input exceeds the {limit}-byte limit.")
    return value


def _clean_required_text(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be blank.")
    return cleaned


class IndustryRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    code: IndustryCode
    name: str
    display_order: int


class CaptureTechnologyCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Technology name")


class CaptureTechnologyRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    description: str | None
    is_builtin: bool


class ProcessSourceCreate(StrictModel):
    industry_code: IndustryCode
    name: str = Field(min_length=1, max_length=160)
    source_category: str = Field(min_length=1, max_length=96)
    location: str | None = Field(default=None, max_length=240)
    operator: str | None = Field(default=None, max_length=240)
    metadata_values: dict[str, Any] = Field(default_factory=dict)
    data_classification: ProcessClassification = "user_input"
    verification_status: VerificationStatus = "user_supplied"
    source_reference: str | None = Field(default=None, max_length=2000)

    @field_validator("name", "source_category")
    @classmethod
    def normalize_required_fields(cls, value: str, info) -> str:
        return _clean_required_text(value, info.field_name.replace("_", " ").title())

    @field_validator("metadata_values")
    @classmethod
    def validate_metadata(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_json_size(value)


class ProcessSourceRead(ProcessSourceCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    created_at: datetime
    updated_at: datetime


class MeasuredValueInput(StrictModel):
    value: str | None = Field(default=None, max_length=120)
    unit: str | None = Field(default=None, max_length=80)
    unit_source: str | None = Field(default=None, max_length=500)
    basis: str | None = Field(default=None, max_length=120)
    data_classification: ProcessClassification = "user_input"
    verification_status: VerificationStatus = "missing"
    source_reference: str | None = Field(default=None, max_length=2000)

    @field_validator("value")
    @classmethod
    def validate_finite_number_text(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            number = Decimal(value.strip())
        except InvalidOperation as error:
            raise ValueError("Measurement values must be finite numeric text.") from error
        if not number.is_finite():
            raise ValueError("Measurement values must be finite numeric text.")
        return value

    @field_validator("unit", "basis")
    @classmethod
    def normalize_optional_unit_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def require_explicit_measurement_metadata(self):
        if self.value is not None and not self.unit:
            raise ValueError("A stated measurement value requires its original unit.")
        if self.value is not None and self.verification_status == "missing":
            raise ValueError("A stated value cannot have Missing verification status.")
        return self


class GasComponentInput(StrictModel):
    component_code: str = Field(min_length=1, max_length=32)
    value: str | None = Field(default=None, max_length=120)
    unit: str | None = Field(default=None, max_length=80)
    unit_source: str | None = Field(default=None, max_length=500)
    data_classification: ProcessClassification = "user_input"
    verification_status: VerificationStatus = "user_supplied"
    source_reference: str | None = Field(default=None, max_length=2000)

    @field_validator("component_code")
    @classmethod
    def normalize_component_code(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", normalized) is None:
            raise ValueError("Component codes may contain letters, numbers, underscores, and hyphens.")
        return normalized

    @field_validator("value")
    @classmethod
    def validate_nonnegative_finite_value(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            number = Decimal(value.strip())
        except InvalidOperation as error:
            raise ValueError("Gas composition values must be finite numeric text.") from error
        if not number.is_finite() or number < 0:
            raise ValueError("Gas composition values must be finite and non-negative.")
        return value

    @model_validator(mode="after")
    def validate_component_metadata(self):
        if self.value is not None and not self.unit:
            raise ValueError("A gas composition value requires its original unit.")
        if self.value is not None and self.verification_status == "missing":
            raise ValueError("A stated gas composition value cannot have Missing status.")
        return self


class GasStreamConditionsInput(StrictModel):
    gas_flow_rate: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    flow_reference_temperature: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    flow_reference_pressure: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    operating_temperature: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    total_pressure: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    co2_partial_pressure: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    humidity: MeasuredValueInput = Field(default_factory=MeasuredValueInput)
    wet_dry_basis: Literal["wet", "dry", "unknown"] = "unknown"


class GasStreamCreate(StrictModel):
    industry_code: IndustryCode
    source_id: UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    composition_basis: Literal["wet", "dry", "unknown"] = "unknown"
    components: list[GasComponentInput] = Field(default_factory=list, max_length=32)
    conditions: GasStreamConditionsInput = Field(default_factory=GasStreamConditionsInput)
    data_classification: ProcessClassification = "user_input"
    verification_status: VerificationStatus = "user_supplied"
    source_reference: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Gas stream name")

    @model_validator(mode="after")
    def validate_components(self):
        codes = [item.component_code for item in self.components]
        if len(codes) != len(set(codes)):
            raise ValueError("Each gas component can appear only once.")
        return self


class GasStreamFromDatasetRequest(StrictModel):
    industry_code: IndustryCode
    source_id: UUID | None = None
    processed_dataset_id: UUID
    source_row_number: int = Field(ge=2)
    name: str = Field(min_length=1, max_length=160)
    composition_basis: Literal["wet", "dry", "unknown"] = "unknown"
    component_columns: dict[str, int] = Field(max_length=32)
    component_units: dict[str, str] = Field(default_factory=dict, max_length=32)
    component_unit_sources: dict[str, str] = Field(default_factory=dict, max_length=32)
    condition_columns: dict[str, int] = Field(default_factory=dict, max_length=16)
    condition_units: dict[str, str] = Field(default_factory=dict, max_length=16)
    condition_unit_sources: dict[str, str] = Field(default_factory=dict, max_length=16)
    source_reference: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Gas stream name")

    @model_validator(mode="after")
    def validate_column_mappings(self):
        allowed_condition_keys = {
            "gas_flow_rate",
            "flow_reference_temperature",
            "flow_reference_pressure",
            "operating_temperature",
            "total_pressure",
            "co2_partial_pressure",
            "humidity",
        }
        if set(self.condition_columns) - allowed_condition_keys:
            raise ValueError("An unsupported gas-stream condition key was provided.")
        indexes = list(self.component_columns.values()) + list(self.condition_columns.values())
        if any(index < 0 for index in indexes):
            raise ValueError("Source column indexes must be zero or greater.")
        if len(indexes) != len(set(indexes)):
            raise ValueError("A source column can be mapped to only one gas stream field.")
        if set(self.component_units) - set(self.component_columns):
            raise ValueError("Units can be supplied only for explicitly mapped components.")
        if set(self.component_unit_sources) - set(self.component_columns):
            raise ValueError("Unit sources can be supplied only for explicitly mapped components.")
        if set(self.condition_units) - set(self.condition_columns):
            raise ValueError("Units can be supplied only for explicitly mapped conditions.")
        if set(self.condition_unit_sources) - set(self.condition_columns):
            raise ValueError("Unit sources can be supplied only for explicitly mapped conditions.")
        return self


class GasStreamRead(StrictModel):
    id: UUID
    project_id: UUID
    industry_code: IndustryCode
    source_id: UUID | None
    name: str
    composition_basis: Literal["wet", "dry", "unknown"]
    components: list[GasComponentInput]
    conditions: GasStreamConditionsInput
    data_classification: ProcessClassification
    verification_status: VerificationStatus
    source_reference: str | None
    source_dataset_id: UUID | None
    processed_dataset_id: UUID | None
    source_row_number: int | None
    source_filename: str | None
    source_sha256: str | None
    created_at: str
    validation_warnings: list[str]


class LiteratureParameterInput(StrictModel):
    parameter_name: str = Field(min_length=1, max_length=160)
    value: str | None = Field(default=None, max_length=2000)
    unit: str | None = Field(default=None, max_length=120)
    unit_source: str | None = Field(default=None, max_length=1000)
    parameter_definition: str | None = Field(default=None, max_length=2000)
    basis: str | None = Field(default=None, max_length=1000)
    source_doi: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    full_citation: str | None = Field(default=None, max_length=4000)
    page: str | None = Field(default=None, max_length=120)
    table: str | None = Field(default=None, max_length=120)
    figure: str | None = Field(default=None, max_length=120)
    experimental_conditions: dict[str, Any] = Field(default_factory=dict)
    data_classification: ProcessClassification = "literature_data"
    verification_status: VerificationStatus = "unverified"
    applicability: str | None = Field(default=None, max_length=2000)
    uncertainty: str | None = Field(default=None, max_length=2000)
    limitations: list[str] = Field(default_factory=list, max_length=40)

    @field_validator("parameter_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Parameter name")

    @field_validator("value")
    @classmethod
    def normalize_empty_value(cls, value: str | None) -> str | None:
        return None if value is not None and not value.strip() else value

    @field_validator("experimental_conditions")
    @classmethod
    def validate_conditions(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_json_size(value, limit=30_000)

    @model_validator(mode="after")
    def require_evidence_for_verified_values(self):
        if self.value is not None and not self.unit:
            raise ValueError("A stated literature value requires its original unit.")
        has_source = bool(self.source_doi or self.source_url)
        has_location = bool(self.page or self.table or self.figure)
        if self.verification_status == "partially_verified":
            if not (has_source and self.full_citation and has_location):
                raise ValueError(
                    "Partially verified values require a DOI/URL, full citation, and "
                    "page/table/figure location."
                )
        elif self.verification_status == "verified":
            if not (
                has_source
                and self.full_citation
                and has_location
                and self.unit_source
                and self.parameter_definition
                and self.basis
                and self.experimental_conditions
            ):
                raise ValueError(
                    "Verified values require a DOI/URL, full citation, page/table/figure, "
                    "parameter definition, basis, and recorded experimental conditions."
                )
        return self


class LiteratureReferenceCaseCreate(StrictModel):
    industry_code: IndustryCode
    source_id: UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    doi: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    full_citation: str | None = Field(default=None, max_length=4000)
    parameters: list[LiteratureParameterInput] = Field(default_factory=list, max_length=100)
    experimental_conditions: dict[str, Any] = Field(default_factory=dict)
    data_classification: ProcessClassification = "literature_data"
    verification_status: VerificationStatus = "unverified"
    applicability: str | None = Field(default=None, max_length=2000)
    uncertainty: str | None = Field(default=None, max_length=2000)
    limitations: list[str] = Field(default_factory=list, max_length=40)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Reference case name")

    @field_validator("experimental_conditions")
    @classmethod
    def validate_conditions(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_json_size(value, limit=30_000)


class LiteratureReferenceCaseRead(LiteratureReferenceCaseCreate):
    id: UUID
    project_id: UUID
    verified_by_user_id: UUID | None
    verified_at: str | None
    verification_note: str | None
    created_at: str
    validation_warnings: list[str]


class LiteratureVerificationRequest(StrictModel):
    parameter_index: int = Field(ge=0, le=99)
    verification_status: Literal["verified", "partially_verified", "unverified"]
    note: str = Field(min_length=1, max_length=2000)

    @field_validator("note")
    @classmethod
    def normalize_note(cls, value: str) -> str:
        return _clean_required_text(value, "Verification note")


class ProcessConfigurationCreate(StrictModel):
    technology_code: str = Field(min_length=1, max_length=96)
    name: str = Field(min_length=1, max_length=160)
    adsorber_type: str | None = Field(default=None, max_length=120)
    cycle_metadata: dict[str, Any] = Field(default_factory=dict)
    operating_conditions: dict[str, MeasuredValueInput] = Field(default_factory=dict)
    data_classification: ProcessClassification = "user_input"

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Process configuration name")

    @field_validator("cycle_metadata")
    @classmethod
    def validate_json_fields(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_json_size(value, limit=50_000)

    @field_validator("operating_conditions")
    @classmethod
    def validate_condition_fields(
        cls, value: dict[str, MeasuredValueInput]
    ) -> dict[str, MeasuredValueInput]:
        _validate_json_size(
            {key: item.model_dump(mode="json") for key, item in value.items()},
            limit=50_000,
        )
        return value


class ProcessConfigurationRead(ProcessConfigurationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    created_at: datetime


class ProcessScenarioCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    industry_code: IndustryCode
    source_id: UUID | None = None
    gas_stream_id: UUID | None = None
    literature_case_id: UUID | None = None
    technology_code: str = Field(min_length=1, max_length=96)
    configuration_id: UUID | None = None
    material_id: UUID | None = None
    operating_overrides: dict[str, MeasuredValueInput] = Field(default_factory=dict)
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Scenario name")

    @field_validator("operating_overrides")
    @classmethod
    def validate_overrides(
        cls, value: dict[str, MeasuredValueInput]
    ) -> dict[str, MeasuredValueInput]:
        _validate_json_size(
            {key: item.model_dump(mode="json") for key, item in value.items()},
            limit=30_000,
        )
        return value

    @model_validator(mode="after")
    def validate_input_source_choice(self):
        if self.gas_stream_id is not None and self.literature_case_id is not None:
            raise ValueError("Select a gas stream or a literature reference case, not both.")
        return self


class AcquisitionTemplateImport(StrictModel):
    template_name: Literal[
        "industrial_source_metadata.csv",
        "flue_gas_composition.csv",
        "sorbent_properties.csv",
        "capture_technologies.csv",
        "process_configurations.csv",
        "operating_conditions.csv",
        "energy_and_emissions.csv",
        "economic_inputs.csv",
    ]
    csv_text: str = Field(min_length=1, max_length=2_000_000)


class AcquisitionTemplateImportRead(StrictModel):
    template_name: str
    validated_row_count: int
    imported_record_count: int
    imported_record_ids: list[str]
    unimported_reason: str | None = None


class ProcessScenarioNameUpdate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    notes: str | None = Field(default=None, max_length=4000)
    operating_overrides: dict[str, MeasuredValueInput] | None = None
    analysis_inputs: dict[str, Any] | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return _clean_required_text(value, "Scenario name")

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("analysis_inputs")
    @classmethod
    def validate_analysis_inputs(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        return _validate_json_size(value, limit=50_000) if value is not None else None


class ScenarioGenerationRequest(StrictModel):
    scenario_id: UUID | None = None


class ProcessScenarioRead(StrictModel):
    id: UUID
    project_id: UUID
    industry_code: IndustryCode
    source_id: UUID | None
    gas_stream_id: UUID | None
    literature_case_id: UUID | None
    technology_code: str
    configuration_id: UUID | None
    material_id: UUID | None
    name: str
    status: Literal["draft"]
    input_snapshot: dict[str, Any]
    validation_report: dict[str, Any]
    created_at: str
    updated_at: str
