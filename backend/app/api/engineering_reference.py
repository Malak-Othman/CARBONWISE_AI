from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.engineering_reference import EngineeringReferenceRecord
from backend.app.models.user import User
from backend.app.schemas.engineering_reference import (
    EngineeringReferenceRecordPage,
    EngineeringReferenceRecordRead,
    EngineeringReferenceWorkbookRead,
)
from backend.app.services.engineering_reference_library import list_reference_records


router = APIRouter(tags=["engineering reference library"])


@router.get(
    "/reference-library/workbooks",
    response_model=list[EngineeringReferenceWorkbookRead],
)
def list_reference_workbooks(
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> list[dict]:
    grouped = session.execute(
        select(
            EngineeringReferenceRecord.source_filename,
            EngineeringReferenceRecord.workbook_sha256,
            EngineeringReferenceRecord.reference_domain,
            func.count(EngineeringReferenceRecord.id),
            func.count(func.distinct(EngineeringReferenceRecord.worksheet_name)),
        )
        .where(EngineeringReferenceRecord.is_current.is_(True))
        .group_by(
            EngineeringReferenceRecord.source_filename,
            EngineeringReferenceRecord.workbook_sha256,
            EngineeringReferenceRecord.reference_domain,
        )
        .order_by(EngineeringReferenceRecord.source_filename)
    ).all()
    sheet_rows = session.execute(
        select(
            EngineeringReferenceRecord.source_filename,
            EngineeringReferenceRecord.worksheet_name,
        )
        .where(EngineeringReferenceRecord.is_current.is_(True))
        .distinct()
        .order_by(
            EngineeringReferenceRecord.source_filename,
            EngineeringReferenceRecord.worksheet_name,
        )
    ).all()
    sheets_by_workbook: dict[str, list[str]] = {}
    for filename, sheet_name in sheet_rows:
        sheets_by_workbook.setdefault(filename, []).append(sheet_name)

    return [
        {
            "source_filename": filename,
            "workbook_sha256": workbook_hash,
            "reference_domain": domain,
            "worksheet_names": sheets_by_workbook.get(filename, []),
            "worksheet_count": worksheet_count,
            "record_count": record_count,
        }
        for filename, workbook_hash, domain, record_count, worksheet_count in grouped
    ]


@router.get(
    "/reference-library/records",
    response_model=EngineeringReferenceRecordPage,
)
def list_engineering_reference_records(
    reference_domain: str | None = None,
    source_filename: str | None = None,
    worksheet_name: str | None = None,
    search: str | None = Query(default=None, max_length=200),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=250),
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict:
    records, total = list_reference_records(
        session,
        reference_domain=reference_domain,
        source_filename=source_filename,
        worksheet_name=worksheet_name,
        search=search,
        offset=offset,
        limit=limit,
    )
    return {
        "items": [
            EngineeringReferenceRecordRead.model_validate(
                record, from_attributes=True
            )
            for record in records
        ],
        "total": total,
        "offset": offset,
        "limit": limit,
    }
