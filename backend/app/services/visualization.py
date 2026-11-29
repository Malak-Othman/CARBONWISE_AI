from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.engineering import CalculationRun
from backend.app.models.ml_workflow import MLDatasetApproval, MLTrainingRun
from backend.app.models.mp8 import MP8AdsorbentCandidate, MP8OptimizationRun, MP8UncertaintyRun
from backend.app.models.phase3 import MP3CarbonRun, MP3TEARun
from backend.app.models.process_design import ProcessScenario


def visualization_snapshot(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario_id: UUID,
) -> dict[str, Any]:
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == owner_id,
        )
    )
    if scenario is None:
        return {}

    engineering = list(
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
    adsorbents = list(
        session.scalars(
            select(MP8AdsorbentCandidate)
            .where(
                MP8AdsorbentCandidate.project_id == project_id,
                MP8AdsorbentCandidate.owner_id == owner_id,
            )
            .order_by(MP8AdsorbentCandidate.created_at.desc())
        )
    )
    optimizations = list(
        session.scalars(
            select(MP8OptimizationRun)
            .where(
                MP8OptimizationRun.project_id == project_id,
                MP8OptimizationRun.owner_id == owner_id,
                MP8OptimizationRun.scenario_id == scenario_id,
            )
            .order_by(MP8OptimizationRun.created_at.desc())
        )
    )
    uncertainty = list(
        session.scalars(
            select(MP8UncertaintyRun)
            .where(
                MP8UncertaintyRun.project_id == project_id,
                MP8UncertaintyRun.owner_id == owner_id,
            )
            .order_by(MP8UncertaintyRun.created_at.desc())
        )
    )
    tea = list(
        session.scalars(
            select(MP3TEARun)
            .where(
                MP3TEARun.project_id == project_id,
                MP3TEARun.owner_id == owner_id,
                MP3TEARun.scenario_id == scenario_id,
            )
            .order_by(MP3TEARun.created_at.desc())
        )
    )
    carbon = list(
        session.scalars(
            select(MP3CarbonRun)
            .where(
                MP3CarbonRun.project_id == project_id,
                MP3CarbonRun.owner_id == owner_id,
                MP3CarbonRun.scenario_id == scenario_id,
            )
            .order_by(MP3CarbonRun.created_at.desc())
        )
    )
    ml_runs = list(
        session.scalars(
            select(MLTrainingRun)
            .where(
                MLTrainingRun.project_id == project_id,
                MLTrainingRun.owner_id == owner_id,
            )
            .order_by(MLTrainingRun.created_at.desc())
        )
    )
    approvals = list(
        session.scalars(
            select(MLDatasetApproval)
            .where(
                MLDatasetApproval.project_id == project_id,
                MLDatasetApproval.owner_id == owner_id,
            )
            .order_by(MLDatasetApproval.created_at.desc())
        )
    )

    return {
        "project_id": str(project_id),
        "scenario": {
            "id": str(scenario.id),
            "name": scenario.name,
            "industry_code": scenario.industry_code,
            "input_snapshot": scenario.input_snapshot,
            "validation_report": scenario.validation_report,
        },
        "engineering": [
            {
                "id": str(row.id),
                "calculation_type": row.calculation_type,
                "status": row.status,
                "calculation_version": row.calculation_version,
                "input_hash": row.input_hash,
                "input_snapshot": row.input_snapshot,
                "method": row.method,
                "assumptions": row.assumptions,
                "sources": row.sources,
                "warnings": row.warnings,
                "missing_inputs": row.missing_inputs,
                "results": row.results,
                "created_at": row.created_at.isoformat(),
            }
            for row in engineering
        ],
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
            for row in optimizations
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
            "approvals": [
                {
                    "id": str(row.id),
                    "status": row.status,
                    "dataset_identifier": row.dataset_identifier,
                    "dataset_sha256": row.dataset_sha256,
                    "target_definition": row.target_definition,
                    "feature_manifest": row.feature_manifest,
                    "source_verification": row.source_verification,
                    "unresolved_evidence": row.unresolved_evidence,
                    "review_note": row.review_note,
                    "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
                }
                for row in approvals
            ],
            "training_runs": [
                {
                    "id": str(row.id),
                    "status": row.status,
                    "dataset_identifier": row.dataset_identifier,
                    "dataset_sha256": row.dataset_sha256,
                    "cohort_fingerprint": row.cohort_fingerprint,
                    "feature_manifest": row.feature_manifest,
                    "configuration": row.configuration,
                    "fold_metrics": row.fold_metrics,
                    "summary_metrics": row.summary_metrics,
                    "baseline_comparison": row.baseline_comparison,
                    "explainability": row.explainability,
                    "applicability_domain": row.applicability_domain,
                    "reproducibility": row.reproducibility,
                    "limitations": row.limitations,
                    "input_hash": row.input_hash,
                    "created_at": row.created_at.isoformat(),
                }
                for row in ml_runs
            ],
        },
    }
