import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.dataset import Dataset
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.material_selection import MaterialSelectionAssessment
from backend.app.models.phase3 import MP3CarbonRun, MP3EnergyRun, MP3TEARun
from backend.app.models.process_design import (
    CCUSPilotRun,
    CCUSProcessSynthesisRun,
    CCUSWorkflowRun,
    ProcessScenario,
)
from backend.app.models.project import Project
from backend.app.models.technology_screening import TechnologyScreeningRun
from backend.app.models.user import User
from backend.app.services.engineering_data_access import build_project_engineering_basis
from backend.app.services.process_synthesis import synthesize_project_process


router = APIRouter(tags=["ccus-workflow"])


def _owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def _owned_scenario(
    session: Session,
    project_id: UUID,
    scenario_id: UUID,
    owner_id: UUID,
) -> ProcessScenario:
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == owner_id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    return scenario


def _synthesis_read(run: CCUSProcessSynthesisRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "project_id": str(run.project_id),
        "scenario_id": str(run.scenario_id),
        "engineering_model_run_id": str(run.engineering_model_run_id) if run.engineering_model_run_id else None,
        "engineering_basis_version": run.engineering_basis_version,
        "basis_revision": run.basis_revision,
        "input_hash": run.input_hash,
        "status": run.status,
        "unit_operations": run.unit_operations,
        "streams": run.streams,
        "equipment": run.equipment,
        "balance_status": run.balance_status,
        "warnings": run.warnings,
        "limitations": run.limitations,
        "missing_inputs": run.missing_inputs,
        "is_stale": run.is_stale,
        "stale_reason": run.stale_reason,
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
    }


@router.post(
    "/process/projects/{project_id}/scenarios/{scenario_id}/process-synthesis",
    dependencies=[Depends(require_csrf)],
)
def generate_process_synthesis(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    scenario = _owned_scenario(session, project_id, scenario_id, user.id)
    return _synthesis_read(synthesize_project_process(session, project_id, user.id, scenario))


@router.get("/process/projects/{project_id}/scenarios/{scenario_id}/process-synthesis")
def get_process_synthesis(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    _owned_scenario(session, project_id, scenario_id, user.id)
    run = session.scalar(
        select(CCUSProcessSynthesisRun)
        .where(
            CCUSProcessSynthesisRun.project_id == project_id,
            CCUSProcessSynthesisRun.owner_id == user.id,
            CCUSProcessSynthesisRun.scenario_id == scenario_id,
        )
        .order_by(CCUSProcessSynthesisRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Process synthesis run not found.")
    return _synthesis_read(run)


def _workflow_stage(
    name: str,
    status_value: str,
    references: list[str] | None = None,
    warnings: list[str] | None = None,
    blocking_reasons: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "status": status_value,
        "references": references or [],
        "warnings": warnings or [],
        "blocking_reasons": blocking_reasons or [],
    }


def _workflow_project_status(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario_id: UUID | None,
) -> tuple[list[dict[str, Any]], list[str], list[str], str]:
    basis = build_project_engineering_basis(session, project_id, owner_id)
    stages: list[dict[str, Any]] = []
    warnings: list[str] = []
    blockers: list[str] = []

    datasets = list(session.scalars(select(Dataset).where(Dataset.project_id == project_id)))
    stages.append(_workflow_stage(
        "industrial_data_ingestion",
        "completed" if datasets else "blocked",
        [str(item.id) for item in datasets],
        blocking_reasons=[] if datasets else ["No project dataset has been uploaded."],
    ))
    stages.append(_workflow_stage(
        "project_engineering_basis",
        "completed_with_warnings" if basis.get("missing_required_inputs") else "completed",
        [basis["revision"]],
        warnings=basis.get("missing_required_inputs", []),
    ))

    screening_query = select(TechnologyScreeningRun).where(
        TechnologyScreeningRun.project_id == project_id,
        TechnologyScreeningRun.owner_id == owner_id,
    )
    if scenario_id is not None:
        screening_query = screening_query.where(TechnologyScreeningRun.scenario_id == scenario_id)
    screening = list(session.scalars(screening_query.order_by(TechnologyScreeningRun.created_at.desc()).limit(1)))
    stages.append(_workflow_stage(
        "technology_screening",
        "completed" if screening else "pending",
        [str(item.id) for item in screening],
        blocking_reasons=[] if screening else ["No technology screening run exists."],
    ))

    material = None
    if scenario_id is not None:
        scenario = session.scalar(select(ProcessScenario).where(ProcessScenario.id == scenario_id))
        if scenario is not None:
            material = session.scalar(
                select(MaterialSelectionAssessment).where(
                    MaterialSelectionAssessment.project_id == project_id,
                    MaterialSelectionAssessment.owner_id == owner_id,
                    MaterialSelectionAssessment.scenario_id == scenario_id,
                ).order_by(MaterialSelectionAssessment.created_at.desc()).limit(1)
            )
    stages.append(_workflow_stage(
        "material_qualification",
        "completed" if material else "pending",
        [str(material.id)] if material else [],
        blocking_reasons=[] if material else ["No material qualification assessment exists."],
    ))

    model_query = select(EngineeringModelRun).where(
        EngineeringModelRun.project_id == project_id,
        EngineeringModelRun.owner_id == owner_id,
    )
    if scenario_id is not None:
        model_query = model_query.where(EngineeringModelRun.scenario_id == scenario_id)
    model_runs = list(session.scalars(model_query.order_by(EngineeringModelRun.created_at.desc()).limit(3)))
    usable_models = [item for item in model_runs if item.status in {"ready", "preliminary", "out_of_domain"} and not item.is_stale]
    has_out_of_domain = any(item.status == "out_of_domain" for item in usable_models)
    has_preliminary = any(item.status == "preliminary" for item in usable_models)
    model_warnings = (
        ["Latest model run was computed outside its calibrated regression domain; treat outputs as screening guidance."]
        if has_out_of_domain
        else []
    )
    stages.append(_workflow_stage(
        "engineering_simulation",
        "completed_with_warnings" if usable_models and (has_preliminary or has_out_of_domain) else ("completed" if usable_models else "pending"),
        [str(item.id) for item in usable_models],
        warnings=model_warnings,
        blocking_reasons=[] if usable_models else ["No current supported engineering model run exists."],
    ))

    synthesis_status = "pending"
    synthesis_refs: list[str] = []
    synthesis = None
    if scenario_id is not None:
        synthesis = session.scalar(
            select(CCUSProcessSynthesisRun).where(
                CCUSProcessSynthesisRun.project_id == project_id,
                CCUSProcessSynthesisRun.owner_id == owner_id,
                CCUSProcessSynthesisRun.scenario_id == scenario_id,
            ).order_by(CCUSProcessSynthesisRun.created_at.desc()).limit(1)
        )
        if synthesis is not None:
            synthesis_refs = [str(synthesis.id)]
            synthesis_status = synthesis.status if synthesis.status in {"ready", "completed_with_warnings", "blocked", "failed"} else "pending"
    stages.append(_workflow_stage(
        "process_synthesis",
        synthesis_status,
        synthesis_refs,
        warnings=synthesis.warnings if synthesis else [],
        blocking_reasons=synthesis.missing_inputs if synthesis and synthesis.status == "blocked" else [],
    ))

    def latest_stage(
        model,
        name: str,
        extra_status_check=None,
    ) -> dict[str, Any]:
        query = select(model).where(
            model.project_id == project_id,
            model.owner_id == owner_id,
        )
        if scenario_id is not None:
            query = query.where(model.scenario_id == scenario_id)
        row = session.scalar(query.order_by(model.created_at.desc()).limit(1))
        if row is None:
            return _workflow_stage(
                name,
                "pending",
                blocking_reasons=[f"No {name} run exists."],
            )
        row_status = str(row.status)
        stage_status = (
            "completed"
            if row_status == "ready"
            else "blocked"
            if row_status == "blocked"
            else "completed_with_warnings"
        )
        if extra_status_check is not None:
            stage_status = extra_status_check(row, stage_status)
        return _workflow_stage(
            name,
            stage_status,
            [str(row.id)],
            warnings=list(row.warnings or []),
            blocking_reasons=list(row.missing_inputs or []),
        )

    stages.append(latest_stage(MP3EnergyRun, "energy_utilities"))
    stages.append(latest_stage(MP3TEARun, "investment_tea"))
    stages.append(latest_stage(MP3CarbonRun, "carbon_impact"))

    comparable_scenarios = sorted({
        str(sid)
        for sid in session.scalars(
            select(EngineeringModelRun.scenario_id).where(
                EngineeringModelRun.project_id == project_id,
                EngineeringModelRun.owner_id == owner_id,
                EngineeringModelRun.is_stale.is_(False),
                EngineeringModelRun.status.in_(["ready", "preliminary", "out_of_domain"]),
            )
        )
        if sid is not None
    })
    stages.append(_workflow_stage(
        "scenario_comparison",
        "completed" if len(comparable_scenarios) >= 2 else "pending",
        comparable_scenarios,
        warnings=[] if len(comparable_scenarios) >= 2 else ["Scenario comparison requires at least two current comparable run sets."],
        blocking_reasons=[],
    ))

    report_ready = bool(usable_models and synthesis is not None and synthesis_status != "blocked")
    stages.append(_workflow_stage(
        "engineering_reports",
        "completed_with_warnings" if report_ready and has_preliminary else ("completed" if report_ready else "pending"),
        [str(scenario_id)] if report_ready and scenario_id else [],
        blocking_reasons=[] if report_ready else ["Report completeness depends on persisted current runs and process synthesis."],
    ))

    all_blockers = [
        reason
        for stage in stages
        for reason in stage["blocking_reasons"]
        if reason
    ]
    all_warnings = [
        warning
        for stage in stages
        for warning in stage["warnings"]
        if warning
    ]
    if all_blockers:
        overall = "blocked"
    elif all(
        stage["status"] in {"completed", "completed_with_warnings"}
        or (stage["name"] == "scenario_comparison" and stage["status"] == "pending" and not stage["blocking_reasons"])
        for stage in stages
    ):
        overall = "completed"
    else:
        overall = "pending"
    if all_warnings and overall == "completed":
        overall = "completed_with_warnings"
    return stages, all_warnings, all_blockers, overall


def _pilot_read(run: CCUSPilotRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "project_id": str(run.project_id),
        "scenario_id": str(run.scenario_id),
        "engineering_model_run_id": str(run.engineering_model_run_id) if run.engineering_model_run_id else None,
        "basis_revision": run.basis_revision,
        "input_hash": run.input_hash,
        "status": run.status,
        "input_snapshot": run.input_snapshot,
        "results": run.results,
        "assumptions": run.assumptions,
        "warnings": run.warnings,
        "missing_inputs": run.missing_inputs,
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
    }


@router.post(
    "/process/projects/{project_id}/scenarios/{scenario_id}/pilot/run",
    dependencies=[Depends(require_csrf)],
)
def run_pilot_assessment(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    scenario = _owned_scenario(session, project_id, scenario_id, user.id)
    basis = build_project_engineering_basis(session, project_id, user.id)
    model_run = session.scalar(
        select(EngineeringModelRun)
        .where(
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.owner_id == user.id,
            EngineeringModelRun.scenario_id == scenario_id,
            EngineeringModelRun.is_stale.is_(False),
        )
        .order_by(EngineeringModelRun.created_at.desc())
        .limit(1)
    )
    missing: list[str] = []
    if model_run is None:
        missing.append("No current engineering model run exists.")
    elif model_run.status not in {"ready", "preliminary", "out_of_domain"}:
        missing.extend(model_run.missing_inputs or ["Engineering model is not suitable for pilot scaling."])
    captured_tonne_h = None
    if model_run is not None:
        outputs = model_run.output_values or {}
        for key in ("captured_co2_tonne_h", "co2_captured_tonne_per_hour", "co2_captured_tonne_h"):
            if outputs.get(key) is not None:
                captured_tonne_h = float(outputs[key])
                break
        if captured_tonne_h is None:
            for key, value in outputs.items():
                if "captured_co2_tonne_h" in key.lower() or "captured_tonne_per_hour" in key.lower():
                    captured_tonne_h = float(value)
                    break
        if captured_tonne_h is None and outputs.get("captured_co2_mass_flow_kg_s") is not None:
            captured_tonne_h = float(outputs["captured_co2_mass_flow_kg_s"]) * 3.6
        if captured_tonne_h is None and outputs.get("co2_captured_molar_flow_kmol_s") is not None:
            captured_tonne_h = float(outputs["co2_captured_molar_flow_kmol_s"]) * 44.0095 * 3.6
    if captured_tonne_h is None:
        missing.append("captured_co2_tonne_h")

    industrial_scale = captured_tonne_h if captured_tonne_h is not None else 0.0
    pilot_scale_tonne_h = industrial_scale / 100.0
    pilot_scale_factor = 0.01
    assumptions = [
        {
            "name": "pilot_scale_factor",
            "value": 0.01,
            "unit": "fraction of industrial captured capacity",
            "classification": "engineering_assumption",
            "rationale": "Preliminary 1:100 conceptual scale-down for preliminary pilot planning.",
        },
        {
            "name": "capture_fraction_assumption",
            "value": float(scenario.input_snapshot.get("operating_overrides", {}).get("co2_capture_fraction", {}).get("value", 90)) if isinstance(scenario.input_snapshot, dict) else 90,
            "unit": "%",
            "classification": "scenario_assumption",
            "rationale": "Preserves the selected scenario capture target for pilot comparison.",
        },
    ]
    input_snapshot = {
        "industrial_captured_tonne_h": industrial_scale,
        "pilot_scale_fraction": pilot_scale_factor,
        "scale_method": "geometric_capacity_scale",
        "basis_revision": basis["revision"],
    }
    input_hash = hashlib.sha256(
        json.dumps(input_snapshot, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    status_value = "blocked" if missing else "completed_with_warnings"
    results = {} if missing else {
        "pilot_captured_co2_tonne_h": pilot_scale_tonne_h,
        "pilot_feed_scale_fraction": pilot_scale_factor,
        "industrial_captured_co2_tonne_h": industrial_scale,
        "scaleup_factor": 100.0,
        "uncertainty_range": {
            "low_scale_fraction": 0.005,
            "base_scale_fraction": 0.01,
            "high_scale_fraction": 0.02,
        },
        "comparison_basis": "Same capture fraction and preliminary model assumptions; pilot kinetics, pressure drop, breakthrough and equipment efficiency remain unverified.",
    }
    existing = session.scalar(
        select(CCUSPilotRun).where(
            CCUSPilotRun.project_id == project_id,
            CCUSPilotRun.owner_id == user.id,
            CCUSPilotRun.scenario_id == scenario_id,
            CCUSPilotRun.input_hash == input_hash,
        )
    )
    if existing is not None:
        existing.status = status_value
        existing.results = results
        existing.assumptions = assumptions
        existing.warnings = [
            "Pilot scale-down is conceptual; no pilot performance data or validated scale-up correlation is claimed.",
        ]
        existing.missing_inputs = list(dict.fromkeys(missing))
        existing.engineering_model_run_id = model_run.id if model_run else None
        session.commit()
        session.refresh(existing)
        return _pilot_read(existing)
    run = CCUSPilotRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=scenario_id,
        engineering_model_run_id=model_run.id if model_run else None,
        basis_revision=basis["revision"],
        input_hash=input_hash,
        status=status_value,
        input_snapshot=input_snapshot,
        results=results,
        assumptions=assumptions,
        warnings=["Pilot scale-down is conceptual; no pilot performance data or validated scale-up correlation is claimed."],
        missing_inputs=list(dict.fromkeys(missing)),
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return _pilot_read(run)


@router.get("/process/projects/{project_id}/scenarios/{scenario_id}/pilot")
def get_pilot_assessment(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    _owned_scenario(session, project_id, scenario_id, user.id)
    run = session.scalar(
        select(CCUSPilotRun)
        .where(
            CCUSPilotRun.project_id == project_id,
            CCUSPilotRun.owner_id == user.id,
            CCUSPilotRun.scenario_id == scenario_id,
        )
        .order_by(CCUSPilotRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Pilot assessment not found.")
    return _pilot_read(run)


@router.get("/process/projects/{project_id}/workflow")
def get_project_workflow(
    project_id: UUID,
    scenario_id: UUID | None = None,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    if scenario_id is not None:
        _owned_scenario(session, project_id, scenario_id, user.id)
    basis = build_project_engineering_basis(session, project_id, user.id)
    stages, warnings, blockers, overall = _workflow_project_status(
        session, project_id, user.id, scenario_id
    )
    return {
        "project_id": str(project_id),
        "scenario_id": str(scenario_id) if scenario_id else None,
        "engineering_basis_version": basis["revision"],
        "basis_revision": basis["revision"],
        "status": overall,
        "stages": stages,
        "warnings": warnings,
        "blocking_reasons": blockers,
    }


@router.post(
    "/process/projects/{project_id}/workflow/run",
    dependencies=[Depends(require_csrf)],
)
def run_project_workflow(
    project_id: UUID,
    scenario_id: UUID | None = None,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    from backend.app.services.workflow_orchestrator import execute_full_project_workflow

    _owned_project(session, project_id, user.id)
    if scenario_id is not None:
        _owned_scenario(session, project_id, scenario_id, user.id)

    execution = execute_full_project_workflow(
        session=session,
        project_id=project_id,
        owner_id=user.id,
        user=user,
        scenario_id=scenario_id,
    )
    basis = build_project_engineering_basis(session, project_id, user.id)
    effective_scenario_id = scenario_id or (
        UUID(execution["scenarios_executed"][0]["scenario_id"])
        if execution.get("scenarios_executed")
        else None
    )
    stages, warnings, blockers, overall = _workflow_project_status(
        session, project_id, user.id, effective_scenario_id
    )

    workflow = CCUSWorkflowRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=effective_scenario_id,
        engineering_basis_version=basis["revision"],
        basis_revision=basis["revision"],
        status=overall,
        stages=stages,
        warnings=list(dict.fromkeys(warnings)),
        blocking_reasons=list(dict.fromkeys(blockers)),
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    session.add(workflow)
    session.commit()
    session.refresh(workflow)
    return {
        "id": str(workflow.id),
        "project_id": str(workflow.project_id),
        "scenario_id": str(workflow.scenario_id) if workflow.scenario_id else None,
        "engineering_basis_version": workflow.engineering_basis_version,
        "basis_revision": workflow.basis_revision,
        "status": workflow.status,
        "stages": workflow.stages,
        "warnings": workflow.warnings,
        "blocking_reasons": workflow.blocking_reasons,
        "scenarios_executed": execution.get("scenarios_executed", []),
        "started_at": workflow.started_at.isoformat(),
        "completed_at": workflow.completed_at.isoformat() if workflow.completed_at else None,
    }
