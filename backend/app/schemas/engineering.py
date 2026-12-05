from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator

from backend.app.schemas.auth import StrictModel


class EngineeringCalculationRequest(StrictModel):
    calculation_type: Literal[
        "phase1_integrity_chain",
        "phase3_preliminary_equipment_sizing",
        "phase4_engineering_tea",
        "industrial_case",
        "process_basis",
        "mass_balance",
        "molar_balance",
        "co2_capture",
        "adsorbent_working_capacity",
        "adsorbent_inventory",
        "adsorption_cycle",
        "regeneration_cycle",
        "adsorbent_degradation",
        "energy_balance",
        "equipment_sizing",
        "process_run",
        "process_chain",
        "carbon_accounting",
        "emissions",
        "capture_optimization",
        "economics",
    ]
    analysis_inputs: dict = Field(default_factory=dict, max_length=100)

    @field_validator("analysis_inputs")
    @classmethod
    def validate_analysis_inputs(cls, value: dict) -> dict:
        if len(str(value)) > 50_000:
            raise ValueError("Analysis inputs exceed the supported size.")
        return value


class CalculationRunRead(StrictModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    scenario_id: UUID
    calculation_type: str
    status: Literal["ready", "blocked"]
    calculation_version: str
    input_hash: str
    input_snapshot: dict
    method: dict
    assumptions: list[dict]
    sources: list[dict]
    warnings: list[str]
    missing_inputs: list[str] = Field(default_factory=list)
    results: dict
    created_at: datetime


class ScenarioComparisonRequest(StrictModel):
    scenario_ids: list[UUID] = Field(min_length=1, max_length=3)
