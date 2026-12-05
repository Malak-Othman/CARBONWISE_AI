from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.engineering_basis import ProjectEngineeringBasisRead
from backend.app.services.engineering_data_access import build_project_engineering_basis


router = APIRouter(tags=["project engineering basis"])


@router.get(
    "/projects/{project_id}/engineering-basis",
    response_model=ProjectEngineeringBasisRead,
)
def read_project_engineering_basis(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProjectEngineeringBasisRead:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return ProjectEngineeringBasisRead.model_validate(
        build_project_engineering_basis(session, project_id, user.id)
    )
