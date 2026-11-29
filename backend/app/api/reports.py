from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.engineering import CalculationRun
from backend.app.models.process_design import ProcessScenario
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.models.mp8 import (
    MP8AdsorbentCandidate,
    MP8DecisionReport,
    MP8OptimizationRun,
    MP8UncertaintyRun,
)
from backend.app.models.phase3 import MP3CarbonRun, MP3TEARun
from backend.app.models.ml_workflow import MLDatasetApproval, MLTrainingRun
from backend.app.services.reports import export_csv, export_pdf, export_xlsx


router = APIRouter(tags=["reports"])


def _owned_report_context(
    session: Session,
    project_id: UUID,
    scenario_id: UUID,
    owner_id: UUID,
) -> tuple[Project, ProcessScenario, list[CalculationRun]]:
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
    runs = list(
        session.scalars(
            select(CalculationRun)
            .where(
                CalculationRun.project_id == project_id,
                CalculationRun.owner_id == owner_id,
                CalculationRun.scenario_id == scenario_id,
            )
            .order_by(CalculationRun.created_at.desc())
        )
    )
    return project, scenario, runs


def _extended_report_context(
    session: Session,
    project_id: UUID,
    scenario_id: UUID,
    owner_id: UUID,
) -> dict:
    adsorbents = list(
        session.scalars(
            select(MP8AdsorbentCandidate).where(
                MP8AdsorbentCandidate.project_id == project_id,
                MP8AdsorbentCandidate.owner_id == owner_id,
            )
        )
    )
    optimization = list(
        session.scalars(
            select(MP8OptimizationRun).where(
                MP8OptimizationRun.project_id == project_id,
                MP8OptimizationRun.owner_id == owner_id,
                MP8OptimizationRun.scenario_id == scenario_id,
            )
        )
    )
    uncertainty = list(
        session.scalars(
            select(MP8UncertaintyRun).where(
                MP8UncertaintyRun.project_id == project_id,
                MP8UncertaintyRun.owner_id == owner_id,
            )
        )
    )
    tea = list(
        session.scalars(
            select(MP3TEARun).where(
                MP3TEARun.project_id == project_id,
                MP3TEARun.owner_id == owner_id,
                MP3TEARun.scenario_id == scenario_id,
            )
        )
    )
    carbon = list(
        session.scalars(
            select(MP3CarbonRun).where(
                MP3CarbonRun.project_id == project_id,
                MP3CarbonRun.owner_id == owner_id,
                MP3CarbonRun.scenario_id == scenario_id,
            )
        )
    )
    ml_approvals = list(
        session.scalars(
            select(MLDatasetApproval).where(
                MLDatasetApproval.project_id == project_id,
                MLDatasetApproval.owner_id == owner_id,
            )
        )
    )
    ml_runs = list(
        session.scalars(
            select(MLTrainingRun).where(
                MLTrainingRun.project_id == project_id,
                MLTrainingRun.owner_id == owner_id,
            )
        )
    )
    decision_reports = list(
        session.scalars(
            select(MP8DecisionReport).where(
                MP8DecisionReport.project_id == project_id,
                MP8DecisionReport.owner_id == owner_id,
            )
        )
    )
    return {
        "adsorbents": [
            {
                "id": str(row.id),
                "name": row.name,
                "amine": row.amine,
                "support": row.support,
                "properties": row.properties,
                "evidence": row.evidence,
                "ranking_result": row.ranking_result,
                "created_at": row.created_at.isoformat(),
            }
            for row in adsorbents
        ],
        "optimization": [
            {
                "id": str(row.id),
                "objective": row.objective,
                "status": row.status,
                "input_hash": row.input_hash,
                "method": row.method,
                "results": row.results,
                "missing_inputs": row.missing_inputs,
                "warnings": row.warnings,
                "created_at": row.created_at.isoformat(),
            }
            for row in optimization
        ],
        "uncertainty": [
            {
                "id": str(row.id),
                "run_type": row.run_type,
                "status": row.status,
                "input_hash": row.input_hash,
                "method": row.method,
                "results": row.results,
                "missing_inputs": row.missing_inputs,
                "warnings": row.warnings,
                "created_at": row.created_at.isoformat(),
            }
            for row in uncertainty
        ],
        "tea": [
            {
                "id": str(row.id),
                "status": row.status,
                "input_hash": row.input_hash,
                "method": row.method,
                "results": row.results,
                "missing_inputs": row.missing_inputs,
                "warnings": row.warnings,
                "created_at": row.created_at.isoformat(),
            }
            for row in tea
        ],
        "carbon": [
            {
                "id": str(row.id),
                "status": row.status,
                "input_hash": row.input_hash,
                "method": row.method,
                "results": row.results,
                "missing_inputs": row.missing_inputs,
                "warnings": row.warnings,
                "created_at": row.created_at.isoformat(),
            }
            for row in carbon
        ],
        "ml": {
            "dataset_approvals": [
                {
                    "id": str(row.id),
                    "status": row.status,
                    "dataset_identifier": row.dataset_identifier,
                    "dataset_sha256": row.dataset_sha256,
                    "target_definition": row.target_definition,
                    "source_verification": row.source_verification,
                    "unresolved_evidence": row.unresolved_evidence,
                    "review_note": row.review_note,
                    "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
                }
                for row in ml_approvals
            ],
            "training_runs": [
                {
                    "id": str(row.id),
                    "status": row.status,
                    "cohort_fingerprint": row.cohort_fingerprint,
                    "summary_metrics": row.summary_metrics,
                    "baseline_comparison": row.baseline_comparison,
                    "limitations": row.limitations,
                    "input_hash": row.input_hash,
                    "created_at": row.created_at.isoformat(),
                }
                for row in ml_runs
            ],
        },
        "decision_reports": [
            {
                "id": str(row.id),
                "title": row.title,
                "report": row.report,
                "export_sha256": row.export_sha256,
                "created_at": row.created_at.isoformat(),
            }
            for row in decision_reports
        ],
    }


@router.get(
    "/reports/projects/{project_id}/scenarios/{scenario_id}/export",
)
def export_report(
    project_id: UUID,
    scenario_id: UUID,
    format: str = Query(pattern="^(csv|xlsx|pdf)$"),
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    project, scenario, runs = _owned_report_context(
        session, project_id, scenario_id, user.id
    )
    extended = _extended_report_context(
        session, project_id, scenario_id, user.id
    )
    if format == "csv":
        content = export_csv(project, scenario, runs, extended=extended)
        media_type = "text/csv"
        filename = "carbonwise-calculation-report.csv"
    elif format == "xlsx":
        content = export_xlsx(project, scenario, runs, extended=extended)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = "carbonwise-calculation-report.xlsx"
    else:
        content = export_pdf(project, scenario, runs, extended=extended)
        media_type = "application/pdf"
        filename = "carbonwise-calculation-report.pdf"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
