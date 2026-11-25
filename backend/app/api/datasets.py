import hashlib
import re
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.core.config import Settings
from backend.app.db.session import get_session
from backend.app.models.dataset import Dataset
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.dataset import DatasetPreview, DatasetRead
from backend.app.services.datasets import (
    MAX_DATASET_UPLOAD_BYTES,
    DatasetContentError,
    DatasetStorageError,
    inspect_csv,
    inspect_xlsx,
    restore_staged_dataset_file,
    stage_dataset_file_deletion,
    store_dataset_file,
)

router = APIRouter(tags=["datasets"])
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


def get_owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return project


def get_owned_dataset(session: Session, dataset_id: UUID, owner_id: UUID) -> Dataset:
    dataset = session.scalar(
        select(Dataset)
        .join(Project, Project.id == Dataset.project_id)
        .where(
            Dataset.id == dataset_id,
            Dataset.owner_id == owner_id,
            Project.owner_id == owner_id,
        )
    )
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found.",
        )
    return dataset


def _safe_original_filename(filename: str | None) -> str:
    if not filename or _CONTROL_CHARACTERS.search(filename):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A valid filename is required.",
        )
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if basename in {"", ".", ".."} or len(basename) > 255:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The filename is invalid or too long.",
        )
    return basename


def _raise_storage_error(error: OSError | DatasetStorageError) -> None:
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Dataset storage could not be safely accessed.",
    ) from error


@router.post(
    "/projects/{project_id}/datasets",
    response_model=DatasetRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def upload_dataset(
    project_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Dataset:
    project = get_owned_project(session, project_id, user.id)
    original_filename = _safe_original_filename(file.filename)
    file_format = Path(original_filename).suffix.lower().lstrip(".")
    if file_format not in {"csv", "xlsx"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only CSV and XLSX files are supported.",
        )

    content = await file.read(MAX_DATASET_UPLOAD_BYTES + 1)
    await file.close()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The dataset file is empty.",
        )
    if len(content) > MAX_DATASET_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="The dataset file exceeds the 50 MiB upload limit.",
        )

    try:
        structure = inspect_csv(content) if file_format == "csv" else inspect_xlsx(content)
    except DatasetContentError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    settings: Settings = request.app.state.settings
    try:
        storage_filename, stored_path = store_dataset_file(settings, file_format, content)
    except (OSError, DatasetStorageError) as error:
        _raise_storage_error(error)

    dataset = Dataset(
        project_id=project.id,
        owner_id=user.id,
        original_filename=original_filename,
        storage_filename=storage_filename,
        file_format=file_format,
        file_size=len(content),
        content_sha256=hashlib.sha256(content).hexdigest(),
        row_count=structure["row_count"],
        column_count=structure["column_count"],
        validation_status="needs_review" if structure["warnings"] else "structurally_valid",
        structure=structure,
    )
    session.add(dataset)
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        try:
            stored_path.unlink()
        except OSError as cleanup_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Dataset metadata could not be saved and the uploaded file could not be removed.",
            ) from cleanup_error
        raise
    session.refresh(dataset)
    return dataset


@router.get(
    "/projects/{project_id}/datasets",
    response_model=list[DatasetRead],
)
def list_project_datasets(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[Dataset]:
    get_owned_project(session, project_id, user.id)
    return list(
        session.scalars(
            select(Dataset)
            .where(Dataset.project_id == project_id, Dataset.owner_id == user.id)
            .order_by(Dataset.uploaded_at.desc(), Dataset.id)
        )
    )


@router.get("/datasets/{dataset_id}", response_model=DatasetRead)
def read_dataset(
    dataset_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Dataset:
    return get_owned_dataset(session, dataset_id, user.id)


@router.get("/datasets/{dataset_id}/preview", response_model=DatasetPreview)
def preview_dataset(
    dataset_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DatasetPreview:
    dataset = get_owned_dataset(session, dataset_id, user.id)
    return DatasetPreview.model_validate(
        {
            "dataset_id": dataset.id,
            **dataset.structure,
        }
    )


@router.delete(
    "/datasets/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_dataset(
    dataset_id: UUID,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> None:
    dataset = get_owned_dataset(session, dataset_id, user.id)
    settings: Settings = request.app.state.settings
    try:
        staged_path = stage_dataset_file_deletion(settings, dataset.storage_filename)
    except (OSError, DatasetStorageError) as error:
        _raise_storage_error(error)

    storage_filename = dataset.storage_filename
    session.delete(dataset)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        try:
            restore_staged_dataset_file(settings, storage_filename, staged_path)
        except (OSError, DatasetStorageError) as restore_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Dataset deletion failed and the stored file could not be restored.",
            ) from restore_error
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This dataset has processed versions or material records that preserve its "
                "lineage and cannot be deleted."
            ),
        ) from error
    except SQLAlchemyError:
        session.rollback()
        try:
            restore_staged_dataset_file(settings, storage_filename, staged_path)
        except (OSError, DatasetStorageError) as restore_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Dataset deletion failed and the stored file could not be restored.",
            ) from restore_error
        raise

    try:
        staged_path.unlink()
    except OSError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Dataset metadata was deleted, but stored file cleanup failed.",
        ) from error
