from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.mp8 import (
    MP8AdsorbentCandidate,
    MP8DecisionReport,
    MP8OptimizationRun,
    MP8UncertaintyRun,
)
from backend.app.models.project import Project
from backend.app.models.process_design import ProcessScenario
from backend.app.models.user import User
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.phase3 import MP3CarbonRun, MP3EnergyRun, MP3SensitivityRun, MP3TEARun
from backend.app.models.scientific_foundation import EngineeringDesignBasisVersion
from backend.app.schemas.mp8 import (
    AdsorbentCandidateCreate,
    AdsorbentCandidateRead,
    AdsorbentRankingRequest,
    DecisionReportRead,
    DecisionReportRequest,
    OptimizationRead,
    OptimizationRequest,
    UncertaintyRead,
    UncertaintyRequest,
    TEARunRequest,
    TEARunRead,
    CarbonRunRequest,
    CarbonRunRead,
    EnergyRunRequest,
    EnergyRunRead,
    Phase3SensitivityRequest,
    Phase3SensitivityRead,
    Phase3ScenarioComparisonRequest,
    PhaseFinalParetoRequest,
)
from backend.app.services.mp8 import PREDICTIVE_MODEL_STATUS, input_hash, optimize_process, pareto_process_analysis, rank_adsorbents, sensitivity
from backend.app.services.phase3 import (
    calculate_tea,
    calculate_carbon_accounting_phase3,
    calculate_energy_phase3,
    calculate_phase3_sensitivity,
)
from backend.app.services.engineering_data_access import (
    build_project_engineering_basis,
    eligible_imported_phase3_defaults,
    enrich_scenario_snapshot,
)


router = APIRouter(prefix="/mp8", tags=["CCUS optimization and economic assessment"])


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    return value


def _owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(select(Project).where(Project.id == project_id, Project.owner_id == owner_id))
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project


def _phase3_inputs(
    scenario_snapshot: dict[str, Any],
    phase: str,
    supplied: dict[str, Any],
) -> dict[str, Any]:
    imported = scenario_snapshot.get("imported_workbook_inputs")
    imported = imported if isinstance(imported, dict) else {}
    defaults = eligible_imported_phase3_defaults(imported)
    phase_defaults = defaults.get(phase)
    phase_defaults = phase_defaults if isinstance(phase_defaults, dict) else {}
    project_basis = scenario_snapshot.get("project_engineering_basis")
    project_defaults = (
        project_basis.get("phase3_defaults", {}).get(phase, {})
        if isinstance(project_basis, dict)
        else {}
    )
    project_defaults = project_defaults if isinstance(project_defaults, dict) else {}
    return {**phase_defaults, **project_defaults, **supplied}


def _scenario_snapshot_with_basis(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    basis = build_project_engineering_basis(session, project_id, owner_id)
    snapshot = scenario.input_snapshot if scenario is not None else {}
    return enrich_scenario_snapshot(snapshot, basis), basis


def _trusted_optimization_evidence(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
) -> dict[str, Any]:
    basis = session.scalar(
        select(EngineeringDesignBasisVersion)
        .where(
            EngineeringDesignBasisVersion.project_id == project_id,
            EngineeringDesignBasisVersion.owner_id == owner_id,
        )
        .order_by(EngineeringDesignBasisVersion.version.desc())
        .limit(1)
    )
    if basis is None:
        return {
            "trusted": False,
            "reason": "No approved engineering design-basis version exists.",
        }
    if basis.missing_required_count != 0:
        return {
            "trusted": False,
            "reason": "The latest engineering design basis has unresolved required fields.",
        }
    for section in basis.sections.values():
        if not isinstance(section, dict):
            continue
        for field in section.values():
            if not isinstance(field, dict):
                continue
            if field.get("required") is True and (
                field.get("status") != "verified"
                or field.get("value") is None
            ):
                return {
                    "trusted": False,
                    "reason": "A required design-basis field is not verified.",
                }
    return {
        "trusted": True,
        "reason": "Latest design basis has no unresolved required fields.",
        "basis_version": basis.version,
    }


@router.get("/ml/status")
def ml_status(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return {
        "status": "blocked",
        "approval_gate": PREDICTIVE_MODEL_STATUS,
        "model_training": "disabled",
        "model_serving": "disabled",
        "workflow": {
            "dataset_validation": "implemented",
            "dataset_versioning": "existing",
            "grouped_doi_validation": "implemented_when_approval_is_granted",
            "candidate_algorithms": ["DummyRegressor", "Ridge", "RandomForest", "XGBoost", "SVR", "MLP"],
            "metrics": ["R2", "MAE", "RMSE"],
            "experiment_tracking": "registry_ready",
            "applicability_domain": "registry_ready",
        },
    }


@router.post("/projects/{project_id}/adsorbents", response_model=AdsorbentCandidateRead, dependencies=[Depends(require_csrf)])
def create_adsorbent(
    project_id: UUID,
    payload: AdsorbentCandidateCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP8AdsorbentCandidate:
    _owned_project(session, project_id, user.id)
    row = MP8AdsorbentCandidate(
        project_id=project_id,
        owner_id=user.id,
        name=payload.name.strip(),
        amine=payload.amine,
        support=payload.support,
        properties=payload.properties,
        evidence=payload.evidence,
        ranking_result={"status": "not_ranked"},
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/adsorbents", response_model=list[AdsorbentCandidateRead])
def list_adsorbents(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP8AdsorbentCandidate]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP8AdsorbentCandidate)
        .where(MP8AdsorbentCandidate.project_id == project_id, MP8AdsorbentCandidate.owner_id == user.id)
        .order_by(MP8AdsorbentCandidate.created_at.desc())
    ))


@router.post("/projects/{project_id}/adsorbents/rank")
def rank_project_adsorbents(
    project_id: UUID,
    payload: AdsorbentRankingRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    candidates: list[dict[str, Any]] = []
    for candidate_id in payload.candidate_ids:
        candidate = session.get(MP8AdsorbentCandidate, candidate_id)
        if candidate is None or candidate.project_id != project_id or candidate.owner_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Adsorbent candidate not found.")
        candidates.append({
            "id": str(candidate.id),
            "name": candidate.name,
            "amine": candidate.amine,
            "support": candidate.support,
            "properties": candidate.properties,
            "evidence": candidate.evidence,
        })
    result = rank_adsorbents(candidates, payload.weights)
    for candidate in candidates:
        row = session.get(MP8AdsorbentCandidate, UUID(candidate["id"]))
        if row is not None:
            row.ranking_result = result
    session.commit()
    return result


@router.post("/projects/{project_id}/optimizations", response_model=OptimizationRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def run_optimization(
    project_id: UUID,
    payload: OptimizationRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP8OptimizationRun:
    _owned_project(session, project_id, user.id)
    scenario_snapshot: dict[str, Any] = {}
    if payload.scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == payload.scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
        scenario_snapshot, _basis = _scenario_snapshot_with_basis(
            session, project_id, user.id, scenario
        )
    if payload.scenario_id is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="A project-owned process scenario is required for executable optimization.")
    if not user.is_scientific_reviewer:
        ready_model = session.scalar(
            select(EngineeringModelRun)
            .where(
                EngineeringModelRun.project_id == project_id,
                EngineeringModelRun.owner_id == user.id,
                EngineeringModelRun.scenario_id == payload.scenario_id,
                EngineeringModelRun.status.in_(["ready", "preliminary"]),
                EngineeringModelRun.is_stale.is_(False),
            )
            .order_by(EngineeringModelRun.created_at.desc())
            .limit(1)
        )
        if ready_model is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="A persisted ready or preliminary engineering model run is required for project-scope optimization.",
            )
    trusted_evidence = _trusted_optimization_evidence(session, project_id, user.id)
    response = optimize_process(
        payload.model_dump(),
        scenario_snapshot,
        trusted_evidence=trusted_evidence,
        reviewer_id=user.id if user.is_scientific_reviewer else None,
    )
    row = MP8OptimizationRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=payload.scenario_id,
        objective=payload.objective,
        status=response["status"],
        input_snapshot=_json_safe({
            "request": payload.model_dump(),
            "scenario_snapshot": scenario_snapshot,
        }),
        input_hash=response["input_hash"],
        method=response["method"],
        results=response["results"],
        missing_inputs=response["missing_inputs"],
        warnings=response["warnings"],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/optimizations", response_model=list[OptimizationRead])
def list_optimizations(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP8OptimizationRun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP8OptimizationRun)
        .where(MP8OptimizationRun.project_id == project_id, MP8OptimizationRun.owner_id == user.id)
        .order_by(MP8OptimizationRun.created_at.desc())
    ))


@router.post("/projects/{project_id}/uncertainty", response_model=UncertaintyRead, dependencies=[Depends(require_csrf)])
def run_uncertainty(
    project_id: UUID,
    payload: UncertaintyRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP8UncertaintyRun:
    _owned_project(session, project_id, user.id)
    scenario_snapshot: dict[str, Any] = {}
    if payload.scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == payload.scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
        scenario_snapshot, _basis = _scenario_snapshot_with_basis(
            session, project_id, user.id, scenario
        )
    trusted_evidence = {"trusted": False, "reason": "No trusted scientific-review evidence was supplied."}
    reviewer_id = None
    if payload.run_type == "monte_carlo":
        if not user.is_scientific_reviewer:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Scientific reviewer access is required for Monte Carlo.")
        trusted_evidence = _trusted_optimization_evidence(session, project_id, user.id)
        reviewer_id = user.id
    elif not payload.scenario_id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="A project-owned process scenario is required for OAT sensitivity.")
    response = sensitivity(
        payload.model_dump(),
        scenario_snapshot=scenario_snapshot,
        trusted_evidence=trusted_evidence,
        reviewer_id=reviewer_id,
    )
    row = MP8UncertaintyRun(
        project_id=project_id,
        owner_id=user.id,
        run_type=payload.run_type,
        status=response["status"],
        input_snapshot=_json_safe({
            "request": payload.model_dump(),
            "scenario_snapshot": scenario_snapshot,
        }),
        input_hash=response["input_hash"],
        method=response["method"],
        results=response["results"],
        missing_inputs=response["missing_inputs"],
        warnings=response["warnings"],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/uncertainty", response_model=list[UncertaintyRead])
def list_uncertainty(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP8UncertaintyRun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP8UncertaintyRun)
        .where(MP8UncertaintyRun.project_id == project_id, MP8UncertaintyRun.owner_id == user.id)
        .order_by(MP8UncertaintyRun.created_at.desc())
    ))


@router.post("/projects/{project_id}/tea-runs", response_model=TEARunRead, dependencies=[Depends(require_csrf)])
def run_tea(
    project_id: UUID,
    payload: TEARunRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3TEARun:
    _owned_project(session, project_id, user.id)
    scenario_snapshot: dict[str, Any] = {}
    scenario = None
    if payload.scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == payload.scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    scenario_snapshot, _basis = _scenario_snapshot_with_basis(
        session, project_id, user.id, scenario
    )
    request = {"tea": _phase3_inputs(scenario_snapshot, "tea", payload.tea)}
    response = calculate_tea(request, scenario_snapshot)
    snapshot = {"analysis_inputs": request, "scenario_snapshot": scenario_snapshot}
    row = MP3TEARun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=payload.scenario_id,
        status=response["status"],
        input_snapshot=_json_safe(snapshot),
        input_hash=response["input_hash"],
        method=response["method"],
        results=response["results"],
        missing_inputs=response["missing_inputs"],
        warnings=response["warnings"],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/tea-runs", response_model=list[TEARunRead])
def list_tea(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP3TEARun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP3TEARun)
        .where(MP3TEARun.project_id == project_id, MP3TEARun.owner_id == user.id)
        .order_by(MP3TEARun.created_at.desc())
    ))


@router.get("/projects/{project_id}/tea-runs/{run_id}", response_model=TEARunRead)
def get_tea(
    project_id: UUID,
    run_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3TEARun:
    _owned_project(session, project_id, user.id)
    row = session.scalar(select(MP3TEARun).where(
        MP3TEARun.id == run_id,
        MP3TEARun.project_id == project_id,
        MP3TEARun.owner_id == user.id,
    ))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="TEA run not found.")
    return row


@router.post("/projects/{project_id}/carbon-runs", response_model=CarbonRunRead, dependencies=[Depends(require_csrf)])
def run_carbon(
    project_id: UUID,
    payload: CarbonRunRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3CarbonRun:
    _owned_project(session, project_id, user.id)
    scenario_snapshot: dict[str, Any] = {}
    scenario = None
    if payload.scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == payload.scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    scenario_snapshot, _basis = _scenario_snapshot_with_basis(
        session, project_id, user.id, scenario
    )
    request = {
        "carbon_accounting": _phase3_inputs(
            scenario_snapshot, "carbon", payload.carbon_accounting
        )
    }
    response = calculate_carbon_accounting_phase3(request, scenario_snapshot)
    snapshot = {"analysis_inputs": request, "scenario_snapshot": scenario_snapshot}
    row = MP3CarbonRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=payload.scenario_id,
        status=response["status"],
        input_snapshot=_json_safe(snapshot),
        input_hash=response["input_hash"],
        method=response["method"],
        results=response["results"],
        missing_inputs=response["missing_inputs"],
        warnings=response["warnings"],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/carbon-runs", response_model=list[CarbonRunRead])
def list_carbon(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP3CarbonRun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP3CarbonRun)
        .where(MP3CarbonRun.project_id == project_id, MP3CarbonRun.owner_id == user.id)
        .order_by(MP3CarbonRun.created_at.desc())
    ))


@router.get("/projects/{project_id}/carbon-runs/{run_id}", response_model=CarbonRunRead)
def get_carbon(
    project_id: UUID,
    run_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3CarbonRun:
    _owned_project(session, project_id, user.id)
    row = session.scalar(select(MP3CarbonRun).where(
        MP3CarbonRun.id == run_id,
        MP3CarbonRun.project_id == project_id,
        MP3CarbonRun.owner_id == user.id,
    ))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carbon run not found.")
    return row


@router.post("/projects/{project_id}/energy-runs", response_model=EnergyRunRead, dependencies=[Depends(require_csrf)])
def run_energy(
    project_id: UUID,
    payload: EnergyRunRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3EnergyRun:
    _owned_project(session, project_id, user.id)
    scenario_snapshot: dict[str, Any] = {}
    scenario = None
    if payload.scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == payload.scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    scenario_snapshot, _basis = _scenario_snapshot_with_basis(
        session, project_id, user.id, scenario
    )
    request = {"energy": _phase3_inputs(scenario_snapshot, "energy", payload.energy)}
    response = calculate_energy_phase3(request, scenario_snapshot)
    row = MP3EnergyRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=payload.scenario_id,
        status=response["status"],
        input_snapshot=_json_safe({"analysis_inputs": request, "scenario_snapshot": scenario_snapshot}),
        input_hash=response["input_hash"],
        method=response["method"],
        results=response["results"],
        missing_inputs=response["missing_inputs"],
        warnings=response["warnings"],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/energy-runs", response_model=list[EnergyRunRead])
def list_energy(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP3EnergyRun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP3EnergyRun)
        .where(MP3EnergyRun.project_id == project_id, MP3EnergyRun.owner_id == user.id)
        .order_by(MP3EnergyRun.created_at.desc())
    ))


@router.get("/projects/{project_id}/energy-runs/{run_id}", response_model=EnergyRunRead)
def get_energy(
    project_id: UUID,
    run_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3EnergyRun:
    _owned_project(session, project_id, user.id)
    row = session.scalar(select(MP3EnergyRun).where(
        MP3EnergyRun.id == run_id,
        MP3EnergyRun.project_id == project_id,
        MP3EnergyRun.owner_id == user.id,
    ))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Energy run not found.")
    return row


@router.post("/projects/{project_id}/sensitivity-runs", response_model=Phase3SensitivityRead, dependencies=[Depends(require_csrf)])
def run_phase3_sensitivity(
    project_id: UUID,
    payload: Phase3SensitivityRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3SensitivityRun:
    _owned_project(session, project_id, user.id)
    scenario_snapshot: dict[str, Any] = {}
    scenario = None
    if payload.scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == payload.scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    scenario_snapshot, _basis = _scenario_snapshot_with_basis(
        session, project_id, user.id, scenario
    )
    request = {
        "tea": _phase3_inputs(scenario_snapshot, "tea", payload.tea),
        "carbon_accounting": _phase3_inputs(
            scenario_snapshot, "carbon", payload.carbon_accounting
        ),
        "energy": _phase3_inputs(scenario_snapshot, "energy", payload.energy),
        "perturbations": payload.perturbations,
    }
    response = calculate_phase3_sensitivity(request, scenario_snapshot)
    row = MP3SensitivityRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=payload.scenario_id,
        status=response["status"],
        input_snapshot=_json_safe({"analysis_inputs": request, "scenario_snapshot": scenario_snapshot}),
        input_hash=response["input_hash"],
        method=response["method"],
        results=response["results"],
        missing_inputs=response["missing_inputs"],
        warnings=response["warnings"],
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/sensitivity-runs", response_model=list[Phase3SensitivityRead])
def list_phase3_sensitivity(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP3SensitivityRun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP3SensitivityRun)
        .where(MP3SensitivityRun.project_id == project_id, MP3SensitivityRun.owner_id == user.id)
        .order_by(MP3SensitivityRun.created_at.desc())
    ))


@router.get("/projects/{project_id}/sensitivity-runs/{run_id}", response_model=Phase3SensitivityRead)
def get_phase3_sensitivity(
    project_id: UUID,
    run_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP3SensitivityRun:
    _owned_project(session, project_id, user.id)
    row = session.scalar(select(MP3SensitivityRun).where(
        MP3SensitivityRun.id == run_id,
        MP3SensitivityRun.project_id == project_id,
        MP3SensitivityRun.owner_id == user.id,
    ))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sensitivity run not found.")
    return row


@router.post("/projects/{project_id}/pareto", dependencies=[Depends(require_csrf)])
def run_phase_final_pareto(
    project_id: UUID,
    payload: PhaseFinalParetoRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    scenario = session.scalar(select(ProcessScenario).where(
        ProcessScenario.id == payload.scenario_id,
        ProcessScenario.project_id == project_id,
        ProcessScenario.owner_id == user.id,
    ))
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    snapshot, _basis = _scenario_snapshot_with_basis(
        session, project_id, user.id, scenario
    )
    return pareto_process_analysis(payload.model_dump(), snapshot)


@router.post("/projects/{project_id}/phase3/scenario-comparison")
def compare_phase3_scenarios(
    project_id: UUID,
    payload: Phase3ScenarioComparisonRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    scenarios: list[dict[str, Any]] = []
    basis = build_project_engineering_basis(session, project_id, user.id)
    for scenario_id in payload.scenario_ids:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
        scenario_snapshot = enrich_scenario_snapshot(scenario.input_snapshot, basis)
        carbon = session.scalar(select(MP3CarbonRun).where(
            MP3CarbonRun.project_id == project_id,
            MP3CarbonRun.owner_id == user.id,
            MP3CarbonRun.scenario_id == scenario_id,
        ).order_by(MP3CarbonRun.created_at.desc()))
        tea = session.scalar(select(MP3TEARun).where(
            MP3TEARun.project_id == project_id,
            MP3TEARun.owner_id == user.id,
            MP3TEARun.scenario_id == scenario_id,
        ).order_by(MP3TEARun.created_at.desc()))
        energy = session.scalar(select(MP3EnergyRun).where(
            MP3EnergyRun.project_id == project_id,
            MP3EnergyRun.owner_id == user.id,
            MP3EnergyRun.scenario_id == scenario_id,
        ).order_by(MP3EnergyRun.created_at.desc()))
        scenarios.append({
            "scenario_id": str(scenario.id),
            "name": scenario.name,
            "project_engineering_basis_revision": basis["revision"],
            "project_engineering_basis": scenario_snapshot["project_engineering_basis"],
            "carbon": None if carbon is None else {"run_id": str(carbon.id), "status": carbon.status, "results": carbon.results},
            "tea": None if tea is None else {"run_id": str(tea.id), "status": tea.status, "results": tea.results},
            "energy": None if energy is None else {"run_id": str(energy.id), "status": energy.status, "results": energy.results},
        })
    return {
        "project_id": str(project_id),
        "scenarios": scenarios,
        "limitations": ["Comparison includes only persisted Phase 3 runs; rerun calculations after changing scenario inputs."],
    }


@router.post("/projects/{project_id}/decision-reports", response_model=DecisionReportRead, dependencies=[Depends(require_csrf)])
def create_decision_report(
    project_id: UUID,
    payload: DecisionReportRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MP8DecisionReport:
    _owned_project(session, project_id, user.id)
    report: dict[str, Any] = {
        "title": payload.title,
        "notes": payload.notes,
        "project_engineering_basis": build_project_engineering_basis(
            session, project_id, user.id
        ),
        "scenarios": [],
        "adsorbents": [],
        "optimizations": [],
        "uncertainty": [],
        "tea": [],
        "carbon": [],
        "limitations": [
            "Recommendations require persisted supporting calculations and source verification.",
            PREDICTIVE_MODEL_STATUS,
        ],
    }
    for row_id in payload.adsorbent_ids:
        row = session.get(MP8AdsorbentCandidate, row_id)
        if row is None or row.project_id != project_id or row.owner_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Adsorbent candidate not found.")
        report["adsorbents"].append({"id": str(row.id), "name": row.name, "ranking_result": row.ranking_result})
    for row_id in payload.optimization_ids:
        row = session.get(MP8OptimizationRun, row_id)
        if row is None or row.project_id != project_id or row.owner_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Optimization run not found.")
        report["optimizations"].append({"id": str(row.id), "objective": row.objective, "status": row.status, "results": row.results, "missing_inputs": row.missing_inputs})
    for row_id in payload.uncertainty_ids:
        row = session.get(MP8UncertaintyRun, row_id)
        if row is None or row.project_id != project_id or row.owner_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uncertainty run not found.")
        report["uncertainty"].append({"id": str(row.id), "run_type": row.run_type, "status": row.status, "results": row.results})
    for row_id in payload.tea_ids:
        row = session.get(MP3TEARun, row_id)
        if row is None or row.project_id != project_id or row.owner_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="TEA run not found.")
        report["tea"].append({"id": str(row.id), "status": row.status, "results": row.results, "missing_inputs": row.missing_inputs})
    for row_id in payload.carbon_ids:
        row = session.get(MP3CarbonRun, row_id)
        if row is None or row.project_id != project_id or row.owner_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carbon run not found.")
        report["carbon"].append({"id": str(row.id), "status": row.status, "results": row.results, "missing_inputs": row.missing_inputs})
    for scenario_id in payload.scenario_ids:
        scenario = session.scalar(select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        ))
        if scenario is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
        basis = report["project_engineering_basis"]
        report["scenarios"].append({
            "id": str(scenario.id),
            "name": scenario.name,
            "input_snapshot": enrich_scenario_snapshot(scenario.input_snapshot, basis),
        })
    encoded = input_hash(report)
    row = MP8DecisionReport(
        project_id=project_id,
        owner_id=user.id,
        title=payload.title.strip(),
        report=report,
        export_sha256=encoded,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/projects/{project_id}/decision-reports", response_model=list[DecisionReportRead])
def list_decision_reports(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MP8DecisionReport]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MP8DecisionReport)
        .where(MP8DecisionReport.project_id == project_id, MP8DecisionReport.owner_id == user.id)
        .order_by(MP8DecisionReport.created_at.desc())
    ))
