from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator

from backend.app.schemas.auth import StrictModel


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric.")
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{name} must be finite.")
    return number


class AdsorbentCandidateCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    amine: str | None = Field(default=None, max_length=160)
    support: str | None = Field(default=None, max_length=160)
    properties: dict[str, Any] = Field(default_factory=dict)
    evidence: dict[str, Any] = Field(default_factory=dict)


class AdsorbentCandidateRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    name: str
    amine: str | None
    support: str | None
    properties: dict[str, Any]
    evidence: dict[str, Any]
    ranking_result: dict[str, Any]
    created_at: datetime


class AdsorbentRankingRequest(StrictModel):
    candidate_ids: list[UUID] = Field(min_length=1, max_length=20)
    weights: dict[str, float] = Field(default_factory=lambda: {
        "working_capacity": 0.30,
        "adsorption": 0.25,
        "regeneration": 0.20,
        "evidence": 0.15,
        "completeness": 0.10,
    })

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, value: dict[str, float]) -> dict[str, float]:
        allowed = {"working_capacity", "adsorption", "regeneration", "evidence", "completeness"}
        if set(value) != allowed:
            raise ValueError("Weights must contain exactly the five supported ranking dimensions.")
        numbers = [_finite_number(item, key) for key, item in value.items()]
        if any(item < 0 for item in numbers) or abs(sum(numbers) - 1.0) > 1e-6:
            raise ValueError("Ranking weights must be non-negative and sum to 1.")
        return value


class OptimizationRequest(StrictModel):
    scenario_id: UUID | None = None
    objective: Literal[
        "maximize_co2_capture",
        "maximize_co2_recovery",
        "minimize_energy",
        "minimize_adsorbent",
        "minimize_cost_per_tonne",
        "maximize_net_avoided",
        "balanced_capture_economics",
    ]
    decision_variables: dict[str, dict[str, Any]] = Field(default_factory=dict)
    constraints: list[dict[str, Any]] = Field(default_factory=list)
    scientific_approval: dict[str, Any] = Field(default_factory=dict)


class OptimizationRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    scenario_id: UUID | None
    objective: str
    status: Literal["ready", "blocked"]
    input_snapshot: dict[str, Any]
    input_hash: str
    method: dict[str, Any]
    results: dict[str, Any]
    missing_inputs: list[str]
    warnings: list[str]
    created_at: datetime


class UncertaintyRequest(StrictModel):
    run_type: Literal["one_at_a_time", "monte_carlo"]
    scenario_id: UUID | None = None
    process_model: Literal["co2_capture"] = "co2_capture"
    output_model: Literal["captured_co2_mass_flow_kg_s"] = "captured_co2_mass_flow_kg_s"
    base_inputs: dict[str, float]
    perturbations: dict[str, Any] = Field(default_factory=dict)
    distributions: dict[str, dict[str, Any]] = Field(default_factory=dict)
    model: dict[str, Any] = Field(default_factory=dict)
    samples: int = Field(default=1000, ge=100, le=10000)
    random_seed: int = Field(default=42, ge=0, le=2147483647)


class UncertaintyRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    run_type: str
    status: Literal["ready", "blocked"]
    input_snapshot: dict[str, Any]
    input_hash: str
    method: dict[str, Any]
    results: dict[str, Any]
    missing_inputs: list[str]
    warnings: list[str]
    created_at: datetime


class DecisionReportRequest(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    scenario_ids: list[UUID] = Field(default_factory=list, max_length=20)
    adsorbent_ids: list[UUID] = Field(default_factory=list, max_length=20)
    optimization_ids: list[UUID] = Field(default_factory=list, max_length=20)
    uncertainty_ids: list[UUID] = Field(default_factory=list, max_length=20)
    tea_ids: list[UUID] = Field(default_factory=list, max_length=20)
    carbon_ids: list[UUID] = Field(default_factory=list, max_length=20)
    notes: list[str] = Field(default_factory=list, max_length=100)


class DecisionReportRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    title: str
    report: dict[str, Any]
    export_sha256: str
    created_at: datetime


class TEARunRequest(StrictModel):
    scenario_id: UUID | None = None
    tea: dict[str, Any] = Field(default_factory=dict)


class TEARunRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    scenario_id: UUID | None
    status: Literal["ready", "blocked"]
    input_snapshot: dict[str, Any]
    input_hash: str
    method: dict[str, Any]
    results: dict[str, Any]
    missing_inputs: list[str]
    warnings: list[str]
    created_at: datetime


class CarbonRunRequest(StrictModel):
    scenario_id: UUID | None = None
    carbon_accounting: dict[str, Any] = Field(default_factory=dict)


class CarbonRunRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    scenario_id: UUID | None
    status: Literal["ready", "blocked"]
    input_snapshot: dict[str, Any]
    input_hash: str
    method: dict[str, Any]
    results: dict[str, Any]
    missing_inputs: list[str]
    warnings: list[str]
    created_at: datetime


class EnergyRunRequest(StrictModel):
    scenario_id: UUID | None = None
    energy: dict[str, Any] = Field(default_factory=dict)


class EnergyRunRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    scenario_id: UUID | None
    status: Literal["ready", "blocked"]
    input_snapshot: dict[str, Any]
    input_hash: str
    method: dict[str, Any]
    results: dict[str, Any]
    missing_inputs: list[str]
    warnings: list[str]
    created_at: datetime


class Phase3SensitivityRequest(StrictModel):
    scenario_id: UUID | None = None
    tea: dict[str, Any] = Field(default_factory=dict)
    carbon_accounting: dict[str, Any] = Field(default_factory=dict)
    energy: dict[str, Any] = Field(default_factory=dict)
    perturbations: dict[str, Any] = Field(default_factory=dict)


class Phase3SensitivityRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    scenario_id: UUID | None
    status: Literal["ready", "blocked"]
    input_snapshot: dict[str, Any]
    input_hash: str
    method: dict[str, Any]
    results: dict[str, Any]
    missing_inputs: list[str]
    warnings: list[str]
    created_at: datetime


class Phase3ScenarioComparisonRequest(StrictModel):
    scenario_ids: list[UUID] = Field(min_length=1, max_length=10)


class PhaseFinalParetoRequest(StrictModel):
    scenario_id: UUID
    capture_fraction_low: float = Field(ge=0, le=1)
    capture_fraction_high: float = Field(ge=0, le=1)
    flow_scale_low: float = Field(gt=0)
    flow_scale_high: float = Field(gt=0)
    grid_size: int = Field(default=11, ge=2, le=25)
