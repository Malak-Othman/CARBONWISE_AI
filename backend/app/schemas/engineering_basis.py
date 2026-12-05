from typing import Any
from uuid import UUID

from backend.app.schemas.auth import StrictModel


class ProjectEngineeringBasisRead(StrictModel):
    project_id: UUID
    revision: str
    datasets: list[dict[str, Any]]
    observations: list[dict[str, Any]]
    groups: list[dict[str, Any]]
    scope_ambiguities: list[dict[str, Any]]
    missing_reported: list[dict[str, Any]]
    module_gaps: dict[str, list[str]]
    calculated: list[dict[str, Any]]
    state_counts: dict[str, int]
    warnings: list[str]
