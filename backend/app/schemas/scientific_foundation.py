from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator, model_validator

from backend.app.schemas.auth import StrictModel


SourceClassification = Literal[
    "experimental_literature",
    "industrial_measurement",
    "equipment_vendor_specification",
    "engineering_assumption",
    "user_provided",
    "calculated",
]
EvidenceStatus = Literal[
    "missing",
    "assumed",
    "literature_derived",
    "measured",
    "calculated",
    "unverified",
    "partially_verified",
    "verified",
]
BasisInputStatus = Literal[
    "missing",
    "assumed",
    "literature_derived",
    "measured",
    "calculated",
    "unverified",
]


class ScientificParameterCreate(StrictModel):
    parameter_name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    value_type: Literal["numeric", "qualitative"]
    value: str | None = Field(default=None, max_length=2000)
    unit: str | None = Field(default=None, max_length=120)
    source_classification: SourceClassification
    literature_reference_case_id: UUID | None = None
    calculation_run_id: UUID | None = None
    source_doi: str | None = Field(default=None, max_length=500)
    document_identifier: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    source_location: str | None = Field(default=None, max_length=500)
    acquisition_method: str | None = Field(default=None, max_length=4000)
    confidence: Literal["high", "medium", "low", "unassessed"] = "unassessed"
    context: dict[str, Any] = Field(default_factory=dict, max_length=100)
    limitations: list[str] = Field(default_factory=list, max_length=50)
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("parameter_name")
    @classmethod
    def parameter_name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Parameter name cannot be blank.")
        return value

    @field_validator("value")
    @classmethod
    def validate_numeric_value(cls, value: str | None, info: Any) -> str | None:
        if value is None or info.data.get("value_type") != "numeric":
            return value
        import math
        from decimal import Decimal, InvalidOperation

        try:
            number = Decimal(value)
        except (InvalidOperation, ValueError):
            raise ValueError("Numeric parameter values must be valid decimal numbers.") from None
        if not number.is_finite() or not math.isfinite(float(number)):
            raise ValueError("Numeric parameter values must be finite.")
        return value

    @model_validator(mode="after")
    def validate_value_and_provenance(self) -> "ScientificParameterCreate":
        if self.value is not None and not self.value.strip():
            raise ValueError("Use null for a missing parameter value.")
        if self.value is not None and self.value_type == "numeric" and not self.unit:
            raise ValueError("A numeric value requires its stated unit.")
        if self.source_classification == "calculated" and not self.calculation_run_id:
            raise ValueError("Calculated values must reference a calculation run.")
        if self.source_classification != "calculated" and self.calculation_run_id:
            raise ValueError("Only calculated values may reference a calculation run.")
        if self.source_classification == "experimental_literature" and not (
            self.source_doi or self.document_identifier or self.literature_reference_case_id
        ):
            raise ValueError("Literature-derived values require an identifiable source.")
        if self.value is not None and not any(
            (
                self.source_doi,
                self.document_identifier,
                self.source_url,
                self.literature_reference_case_id,
                self.calculation_run_id,
                self.acquisition_method,
                self.notes,
            )
        ):
            raise ValueError("A stated parameter value requires a source or recorded basis.")
        if (
            self.value is not None
            and self.source_classification == "engineering_assumption"
            and not (self.acquisition_method or self.notes or self.document_identifier)
        ):
            raise ValueError("Engineering assumptions require a recorded basis or limitation.")
        return self


class ScientificParameterRead(StrictModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    project_id: UUID
    literature_reference_case_id: UUID | None
    calculation_run_id: UUID | None
    parameter_name: str
    description: str | None
    value: str | None
    value_type: Literal["numeric", "qualitative"]
    unit: str | None
    source_classification: SourceClassification
    source_doi: str | None
    document_identifier: str | None
    source_url: str | None
    source_location: str | None
    acquisition_method: str | None
    confidence: Literal["high", "medium", "low", "unassessed"]
    verification_status: EvidenceStatus
    review_status: Literal["pending", "approved", "rejected", "not_required"]
    context: dict[str, Any]
    limitations: list[str]
    notes: str | None
    reviewer_note: str | None
    reviewer_user_id: UUID | None
    reviewed_at: datetime | None
    recorded_at: datetime
    created_at: datetime


class ScientificParameterReview(StrictModel):
    decision: Literal["verified", "rejected"]
    reviewer_note: str = Field(min_length=1, max_length=4000)
    confidence: Literal["high", "medium", "low", "unassessed"] = "unassessed"

    @field_validator("reviewer_note")
    @classmethod
    def reviewer_note_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A non-empty review note is required.")
        return value


class ScientificParameterImportRequest(StrictModel):
    template_name: Literal[
        "adsorption_experiment",
        "regeneration_experiment",
        "equipment_specification",
        "pilot_measurement",
    ]
    csv_content: str = Field(min_length=1, max_length=2_000_000)


class DesignBasisFieldInput(StrictModel):
    value: str | None = Field(default=None, max_length=4000)
    unit: str | None = Field(default=None, max_length=120)
    status: BasisInputStatus = "missing"
    required: bool
    source_classification: SourceClassification | None = None
    source_reference: str | None = Field(default=None, max_length=1000)
    doi: str | None = Field(default=None, max_length=500)
    document_identifier: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    source_location: str | None = Field(default=None, max_length=500)
    acquisition_method: str | None = Field(default=None, max_length=4000)
    scientific_parameter_id: UUID | None = None
    acquisition_status: Literal[
        "not_started", "planned", "assigned", "in_progress", "acquired", "unavailable"
    ] = "not_started"
    responsible_party: str | None = Field(default=None, max_length=240)
    evidence_note: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def validate_field_state(self) -> "DesignBasisFieldInput":
        if self.value is not None and not self.value.strip():
            raise ValueError("Use null for a missing design-basis value.")
        if self.status == "missing" and self.value is not None:
            raise ValueError("A missing design-basis field cannot contain a value.")
        if self.status != "missing" and self.value is None:
            raise ValueError("A non-missing design-basis status requires a value.")
        if self.status in {"literature_derived", "measured"} and not (
            self.source_reference
            or self.doi
            or self.document_identifier
            or self.source_url
            or self.scientific_parameter_id
        ):
            raise ValueError("Source-derived values require a source reference.")
        if self.status == "literature_derived":
            if self.source_classification not in {
                "experimental_literature",
                "equipment_vendor_specification",
            }:
                raise ValueError("Literature-derived status requires a literature or vendor source.")
            if not self.source_location:
                raise ValueError("Literature-derived values require a page, table, figure, or section.")
        if self.status == "measured":
            if self.source_classification != "industrial_measurement":
                raise ValueError("Measured status requires an industrial-measurement source.")
            if not self.source_location or not self.acquisition_method:
                raise ValueError("Measured values require a source location and acquisition method.")
        if self.status == "assumed" and (
            self.source_classification != "engineering_assumption"
            or not (self.source_reference or self.evidence_note or self.notes)
        ):
            raise ValueError("Assumptions require explicit classification and a recorded basis.")
        if self.status == "calculated" and (
            self.source_classification != "calculated" or not self.scientific_parameter_id
        ):
            raise ValueError("Calculated values must link to a calculated registry record.")
        return self


class DesignBasisVersionCreate(StrictModel):
    base_version: int | None = Field(default=None, ge=1)
    sections: dict[str, dict[str, DesignBasisFieldInput]] = Field(
        default_factory=dict, max_length=12
    )


class DesignBasisVersionRead(StrictModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    project_id: UUID
    version: int
    sections: dict[str, Any]
    missing_required_count: int
    created_by_user_id: UUID
    created_at: datetime


class DesignBasisCatalogField(StrictModel):
    key: str
    label: str
    description: str
    value_type: Literal["numeric", "qualitative"]
    unit_hint: str | None
    required: bool
    priority: Literal["P1", "P2", "P3"]
    why_required: str
    recommended_method: str
    acceptable_sources: list[SourceClassification]
    validation_rules: list[str]


class DesignBasisCatalogSection(StrictModel):
    key: str
    label: str
    fields: list[DesignBasisCatalogField]


class DataGapRead(StrictModel):
    section: str
    field: str
    label: str
    priority: Literal["P1", "P2", "P3"]
    reason: str
    recommended_method: str
    acceptable_sources: list[SourceClassification]
    status: BasisInputStatus | Literal["verified"]
    acquisition_status: str
    responsible_party: str | None
    evidence_note: str | None
    missing_evidence: list[str]


class DataGapReportRead(StrictModel):
    project_id: UUID
    design_basis_version: int | None
    total_gaps: int
    gaps: list[DataGapRead]


class ScientificFoundationImportRead(StrictModel):
    imported_count: int
    parameter_records: list[ScientificParameterRead]
