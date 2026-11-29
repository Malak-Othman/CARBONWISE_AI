from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.project import Project
from backend.app.models.process_design import ProcessScenario
from backend.app.models.user import User
from backend.app.services.visualization import visualization_snapshot


router = APIRouter(prefix="/visualization", tags=["scientific-visualization"])


@router.get("/projects/{project_id}/scenarios/{scenario_id}")
def get_visualization_snapshot(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    return visualization_snapshot(session, project_id, user.id, scenario_id)
