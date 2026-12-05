from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.engineering import CalculationRun
from backend.app.models.engineering_equation import EngineeringEquationRecord
from backend.app.services.engineering_equation_catalog import equation_records_for_ids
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
from backend.app.services.engineering_phase1 import get_reference_property
from backend.app.services.engineering_data_access import (
    build_project_engineering_basis,
    enrich_scenario_snapshot,
)
from backend.app.services.scenario_comparison import compare_engineering_scenarios


router = APIRouter(tags=["engineering"])


@router.post("/demo/engineering-evaluate")
def evaluate_presentation_demo(payload: dict):
    snapshot = payload.get("snapshot")
    snapshots = payload.get("scenarios")
    snapshot = snapshot if isinstance(snapshot, dict) else {}

    phase1 = calculate_engineering("phase1_integrity_chain", snapshot)
    phase3 = calculate_engineering("equipment_sizing", snapshot)
    phase4 = calculate_engineering("phase4_engineering_tea", snapshot)

    scenario_rows: list[dict[str, Any]] = []
    if isinstance(snapshots, list):
        for index, scenario in enumerate(snapshots):
            if not isinstance(scenario, dict):
                continue
            scenario_id = str(scenario.get("id") or f"demo-{index + 1}")
            scenario_name = str(scenario.get("name") or f"Demo Scenario {index + 1}")
            scenario_snapshot = scenario.get("snapshot")
            if not isinstance(scenario_snapshot, dict):
                continue
            scenario_rows.append({
                "id": scenario_id,
                "name": scenario_name,
                "snapshot": scenario_snapshot,
            })

    from backend.app.services.scenario_comparison import (
        compare_engineering_scenarios,
    )

    comparison = (
        compare_engineering_scenarios(scenario_rows)
        if scenario_rows
        else None
    )

    return {
        "mode": "live_engineering",
        "phase1_phase2": phase1,
        "phase3": phase3,
        "phase4": phase4,
        "scenarios": comparison,
    }


@router.get("/engineering-equations")
def list_engineering_equations(
    session: Session = Depends(get_session),
) -> list[dict]:
    equation_ids = list(
        session.scalars(
            select(EngineeringEquationRecord.equation_id).order_by(
                EngineeringEquationRecord.domain,
                EngineeringEquationRecord.name,
            )
        )
    )
    return equation_records_for_ids(session, equation_ids)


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
    basis = build_project_engineering_basis(session, project_id, user.id)
    analysis_snapshot = enrich_scenario_snapshot(scenario.input_snapshot, basis)
    if payload.analysis_inputs:
        analysis_snapshot["analysis_inputs"] = payload.analysis_inputs
    if payload.calculation_type in {
        "adsorbent_working_capacity",
        "adsorbent_inventory",
        "adsorption_cycle",
        "regeneration_cycle",
        "process_chain",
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
    response = calculate_engineering(
        payload.calculation_type,
        analysis_snapshot,
        reference_property_resolver=(
            lambda **kwargs: get_reference_property(session, **kwargs)
            if payload.calculation_type == "phase1_integrity_chain"
            else None
        ),
    )
    equation_ids = response["method"].get("equation_ids", [])
    if equation_ids:
        response["method"]["equations"] = equation_records_for_ids(
            session, equation_ids
        )
        registered_ids = {
            record["equation_id"] for record in response["method"]["equations"]
        }
        missing_equation_ids = sorted(set(equation_ids) - registered_ids)
        if missing_equation_ids:
            response["warnings"].append(
                "Equation catalog records are not registered: "
                + ", ".join(missing_equation_ids)
            )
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


@router.post("/process/projects/{project_id}/scenarios/engineering-compare")
def compare_independent_engineering_scenarios(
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

    basis = build_project_engineering_basis(session, project_id, user.id)
    scenario_inputs: list[dict[str, Any]] = []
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
        snapshot = enrich_scenario_snapshot(scenario.input_snapshot, basis)
        scenario_inputs.append({
            "id": str(scenario.id),
            "name": scenario.name,
            "snapshot": snapshot,
        })

    comparison = compare_engineering_scenarios(scenario_inputs)
    for scenario_input in scenario_inputs:
        for calculation_type in (
            "phase1_integrity_chain",
            "equipment_sizing",
            "phase4_engineering_tea",
        ):
            response = calculate_engineering(
                calculation_type,
                scenario_input["snapshot"],
            )
            session.add(CalculationRun(
                project_id=project_id,
                owner_id=user.id,
                scenario_id=UUID(scenario_input["id"]),
                calculation_type=calculation_type,
                status=response["status"],
                calculation_version=response.get("calculation_version", "phase6-independent-comparison-1.0"),
                input_hash=response.get("input_hash") or "",
                input_snapshot=scenario_input["snapshot"],
                method=response.get("method", {}),
                assumptions=response.get("assumptions", []),
                sources=response.get("sources", []),
                warnings=response.get("warnings", []),
                missing_inputs=response.get("missing_inputs", []),
                results=response.get("results", {}),
            ))
    session.commit()

    return {
        "project": {"id": str(project.id), "name": project.name},
        **comparison,
        "persistence": {
            "status": "persisted",
            "calculation_types": [
                "phase1_integrity_chain",
                "equipment_sizing",
                "phase4_engineering_tea",
            ],
        },
    }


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

    basis = build_project_engineering_basis(session, project_id, user.id)
    scenario_snapshots = {
        str(scenario.id): enrich_scenario_snapshot(scenario.input_snapshot, basis)
        for scenario in scenarios
    }
    rows: list[dict] = []
    incompatible: list[str] = []
    for calculation_type in [
        "industrial_case",
        "process_basis", "mass_balance", "molar_balance", "co2_capture",
        "adsorbent_working_capacity", "adsorbent_inventory",
        "adsorption_cycle", "regeneration_cycle", "adsorbent_degradation",
        "process_run", "process_chain",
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
                    "project_engineering_basis_revision": basis["revision"],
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
                "project_engineering_basis_revision": (
                    run.input_snapshot.get("project_engineering_basis", {}).get("revision")
                    if isinstance(run.input_snapshot.get("project_engineering_basis"), dict)
                    else None
                ),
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
                "input_snapshot": scenario_snapshots[str(scenario.id)],
                "validation_report": scenario.validation_report,
            }
            for scenario in scenarios
        ],
        "comparison": rows,
        "incompatible": incompatible,
        "ranking": [],
        "recommendation": {
            "status": "unavailable",
            "summary": (
                "No technology recommendation is supported by the persisted runs. "
                "The generated technology-reference rows are unreviewed and do not "
                "provide scenario-specific validated performance."
            ),
            "criteria": [
                "Comparable ready captured-CO2 rate and specific energy from validated methods.",
                "Source-reviewed technology applicability for the selected plant conditions.",
                "Source-backed CAPEX/OPEX and net avoided-emissions results.",
            ],
            "required_data": [
                "Reviewed, applicable technology performance parameters or validated process models.",
                "Explicit scenario-specific capture fraction, energy and utility inputs.",
                "Provenance-complete cost inputs and a defined carbon-accounting boundary.",
            ],
        },
        "limitations": [
            "No optimal or ranking claim is made.",
            "Only persisted calculation-run results are compared.",
            "Missing runs and version mismatches are reported rather than inferred.",
        ],
    }
