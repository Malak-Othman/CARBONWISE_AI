from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.engineering import CalculationRun
from backend.app.models.scientific_foundation import EngineeringDesignBasisVersion
from backend.app.models.process_design import ProcessScenario
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.engineering import (
    CalculationRunRead,
    EngineeringCalculationRequest,
    ScenarioComparisonRequest,
)
from backend.app.services.engineering import calculate_engineering


router = APIRouter(tags=["engineering"])


def _owned_scenario(
    session: Session, project_id: UUID, scenario_id: UUID, owner_id: UUID
) -> ProcessScenario:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == owner_id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    return scenario


@router.post(
    "/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
    response_model=CalculationRunRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def run_calculation(
    project_id: UUID,
    scenario_id: UUID,
    payload: EngineeringCalculationRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CalculationRun:
    scenario = _owned_scenario(session, project_id, scenario_id, user.id)
    analysis_snapshot = dict(scenario.input_snapshot)
    if payload.analysis_inputs:
        analysis_snapshot["analysis_inputs"] = payload.analysis_inputs
    if payload.calculation_type in {
        "adsorbent_working_capacity",
        "adsorbent_inventory",
        "adsorption_cycle",
        "regeneration_cycle",
    }:
        basis = session.scalar(
            select(EngineeringDesignBasisVersion)
            .where(
                EngineeringDesignBasisVersion.project_id == project_id,
                EngineeringDesignBasisVersion.owner_id == user.id,
            )
            .order_by(EngineeringDesignBasisVersion.version.desc())
            .limit(1)
        )
        analysis_snapshot["engineering_design_basis"] = (
            {
                "version": basis.version,
                "sections": basis.sections,
            }
            if basis
            else {"version": None, "sections": {}}
        )
    response = calculate_engineering(payload.calculation_type, analysis_snapshot)
    run = CalculationRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=scenario_id,
        calculation_type=payload.calculation_type,
        status=response["status"],
        calculation_version=response["calculation_version"],
        input_hash=response["input_hash"],
        input_snapshot=analysis_snapshot,
        method=response["method"],
        assumptions=response["assumptions"],
        sources=response["sources"],
        warnings=response["warnings"],
        missing_inputs=response["missing_inputs"],
        results=response["results"],
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


@router.get(
    "/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
    response_model=list[CalculationRunRead],
)
def list_calculation_runs(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[CalculationRun]:
    _owned_scenario(session, project_id, scenario_id, user.id)
    return list(
        session.scalars(
            select(CalculationRun)
            .where(
                CalculationRun.project_id == project_id,
                CalculationRun.owner_id == user.id,
                CalculationRun.scenario_id == scenario_id,
            )
            .order_by(CalculationRun.created_at.desc())
        )
    )


@router.get(
    "/process/projects/{project_id}/calculations/{calculation_id}",
    response_model=CalculationRunRead,
)
def get_calculation_run(
    project_id: UUID,
    calculation_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CalculationRun:
    run = session.scalar(
        select(CalculationRun).where(
            CalculationRun.id == calculation_id,
            CalculationRun.project_id == project_id,
            CalculationRun.owner_id == user.id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calculation not found.")
    return run


@router.post("/process/projects/{project_id}/scenarios/compare")
def compare_scenarios(
    project_id: UUID,
    payload: ScenarioComparisonRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    scenarios: list[ProcessScenario] = []
    for scenario_id in payload.scenario_ids:
        scenario = session.scalar(
            select(ProcessScenario).where(
                ProcessScenario.id == scenario_id,
                ProcessScenario.project_id == project_id,
                ProcessScenario.owner_id == user.id,
            )
        )
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
        scenarios.append(scenario)

    rows: list[dict] = []
    incompatible: list[str] = []
    for calculation_type in [
        "process_basis", "mass_balance", "co2_capture",
        "adsorbent_working_capacity", "adsorbent_inventory",
        "adsorption_cycle", "regeneration_cycle", "adsorbent_degradation",
        "process_run",
        "energy_balance", "carbon_accounting", "emissions",
        "economics", "capture_optimization",
    ]:
        versions: set[str] = set()
        values: dict[str, dict] = {}
        for scenario in scenarios:
            run = session.scalar(
                select(CalculationRun)
                .where(
                    CalculationRun.project_id == project_id,
                    CalculationRun.owner_id == user.id,
                    CalculationRun.scenario_id == scenario.id,
                    CalculationRun.calculation_type == calculation_type,
                )
                .order_by(CalculationRun.created_at.desc())
            )
            if run is None:
                values[str(scenario.id)] = {
                    "status": "not_run",
                    "results": {},
                    "missing_inputs": [],
                    "warnings": ["No persisted calculation run exists for this scenario."],
                    "calculation_version": None,
                    "run_id": None,
                }
                continue
            versions.add(run.calculation_version)
            values[str(scenario.id)] = {
                "status": run.status,
                "results": run.results,
                "missing_inputs": run.missing_inputs,
                "warnings": run.warnings,
                "calculation_version": run.calculation_version,
                "run_id": str(run.id),
            }
        if len(versions) > 1:
            incompatible.append(
                f"{calculation_type}: scenarios use {len(versions)} calculation versions"
            )
        rows.append({
            "calculation_type": calculation_type,
            "calculation_versions": sorted(versions),
            "compatibility": "version_mismatch" if len(versions) > 1 else "compatible",
            "scenarios": values,
        })

    return {
        "project": {"id": str(project.id), "name": project.name},
        "scenarios": [
            {
                "id": str(scenario.id),
                "name": scenario.name,
                "industry_code": scenario.industry_code,
                "input_snapshot": scenario.input_snapshot,
                "validation_report": scenario.validation_report,
            }
            for scenario in scenarios
        ],
        "comparison": rows,
        "incompatible": incompatible,
        "ranking": [],
        "limitations": [
            "No optimal or ranking claim is made.",
            "Only persisted calculation-run results are compared.",
            "Missing runs and version mismatches are reported rather than inferred.",
        ],
    }
