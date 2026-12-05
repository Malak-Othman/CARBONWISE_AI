import hashlib
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from openpyxl import load_workbook
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.models.engineering_reference import EngineeringReferenceRecord


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REFERENCE_WORKBOOK_DIR = PROJECT_ROOT / "data" / "reference" / "raw"

REFERENCE_WORKBOOKS = (
    ("Economic_Cost_Correlations-v3-full.xlsx", "economics"),
    ("Energy_Utility_References-v3-full.xlsx", "energy"),
    ("Environmental_Emission_Factors-v3-full.xlsx", "environmental"),
    ("Equipment_Design_References-v3-full.xlsx", "equipment"),
    ("Process_Design_Correlations-v3-full.xlsx", "process"),
    ("Technology_Reference_Data-v2.xlsx", "technology"),
    ("Physical_Thermodynamic_Properties-v3-full.xlsx", "physical_properties"),
)


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _row_search_text(column_names: list[str | None], values: list[Any]) -> str:
    return " ".join(
        f"{column_names[index] or ''} {value if value is not None else ''}"
        for index, value in enumerate(values)
    )


def _workbook_rows(
    workbook_path: Path,
) -> Iterator[tuple[str, int, list[str | None], list[Any]]]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=False)
    try:
        for worksheet in workbook.worksheets:
            header_row = next(
                worksheet.iter_rows(min_row=1, max_row=1, values_only=True),
                (),
            )
            if not header_row:
                continue
            column_names = [
                None if header is None else str(header) for header in header_row
            ]
            for row_number, raw_row in enumerate(
                worksheet.iter_rows(min_row=2, values_only=True),
                start=2,
            ):
                values = [_json_value(value) for value in raw_row]
                if len(values) < len(column_names):
                    values.extend([None] * (len(column_names) - len(values)))
                elif len(values) > len(column_names):
                    column_names.extend([None] * (len(values) - len(column_names)))
                if all(value is None or value == "" for value in values):
                    continue
                yield worksheet.title, row_number, column_names.copy(), values
    finally:
        workbook.close()


def import_reference_workbooks(
    session: Session,
    workbook_dir: Path = DEFAULT_REFERENCE_WORKBOOK_DIR,
) -> dict[str, Any]:
    workbook_paths = [
        (workbook_dir / filename, filename, domain)
        for filename, domain in REFERENCE_WORKBOOKS
    ]
    missing = [str(path) for path, _, _ in workbook_paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Required engineering reference workbook(s) not found: "
            + ", ".join(missing)
        )

    workbook_results: list[dict[str, Any]] = []
    for path, filename, domain in workbook_paths:
        workbook_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        session.execute(
            update(EngineeringReferenceRecord)
            .where(EngineeringReferenceRecord.source_filename == filename)
            .values(is_current=False)
        )
        existing_records = session.scalars(
            select(EngineeringReferenceRecord).where(
                EngineeringReferenceRecord.source_filename == filename,
                EngineeringReferenceRecord.workbook_sha256 == workbook_hash,
            )
        ).all()
        existing_by_source = {
            (record.worksheet_name, record.source_row_number): record
            for record in existing_records
        }

        worksheet_counts: dict[str, int] = {}
        inserted_count = 0
        updated_count = 0
        unchanged_count = 0
        for sheet_name, row_number, column_names, values in _workbook_rows(path):
            key = (sheet_name, row_number)
            worksheet_counts[sheet_name] = worksheet_counts.get(sheet_name, 0) + 1
            search_text = _row_search_text(column_names, values)
            record = existing_by_source.get(key)
            if record is None:
                session.add(
                    EngineeringReferenceRecord(
                        source_filename=filename,
                        workbook_sha256=workbook_hash,
                        reference_domain=domain,
                        worksheet_name=sheet_name,
                        source_row_number=row_number,
                        column_names=column_names,
                        raw_values=values,
                        search_text=search_text,
                        is_current=True,
                        review_status="unreviewed",
                    )
                )
                inserted_count += 1
                continue

            changed = (
                record.reference_domain != domain
                or record.column_names != column_names
                or record.raw_values != values
                or record.search_text != search_text
            )
            record.reference_domain = domain
            record.column_names = column_names
            record.raw_values = values
            record.search_text = search_text
            record.is_current = True
            if changed:
                updated_count += 1
            else:
                unchanged_count += 1

        session.flush()
        workbook_results.append(
            {
                "source_filename": filename,
                "workbook_sha256": workbook_hash,
                "reference_domain": domain,
                "worksheet_count": len(worksheet_counts),
                "record_count": sum(worksheet_counts.values()),
                "worksheets": [
                    {"name": name, "record_count": count}
                    for name, count in sorted(worksheet_counts.items())
                ],
                "inserted_count": inserted_count,
                "updated_count": updated_count,
                "unchanged_count": unchanged_count,
            }
        )

    return {
        "workbooks": workbook_results,
        "total_workbooks": len(workbook_results),
        "total_records": sum(row["record_count"] for row in workbook_results),
        "inserted_records": sum(row["inserted_count"] for row in workbook_results),
        "updated_records": sum(row["updated_count"] for row in workbook_results),
        "unchanged_records": sum(row["unchanged_count"] for row in workbook_results),
    }


def list_reference_records(
    session: Session,
    *,
    reference_domain: str | None = None,
    source_filename: str | None = None,
    worksheet_name: str | None = None,
    search: str | None = None,
    offset: int = 0,
    limit: int = 100,
) -> tuple[list[EngineeringReferenceRecord], int]:
    filters = [EngineeringReferenceRecord.is_current.is_(True)]
    if reference_domain:
        filters.append(EngineeringReferenceRecord.reference_domain == reference_domain)
    if source_filename:
        filters.append(EngineeringReferenceRecord.source_filename == source_filename)
    if worksheet_name:
        filters.append(EngineeringReferenceRecord.worksheet_name == worksheet_name)
    if search and search.strip():
        filters.append(
            EngineeringReferenceRecord.search_text.ilike(f"%{search.strip()}%")
        )

    total = session.query(EngineeringReferenceRecord.id).filter(*filters).count()
    records = list(
        session.scalars(
            select(EngineeringReferenceRecord)
            .where(*filters)
            .order_by(
                EngineeringReferenceRecord.source_filename,
                EngineeringReferenceRecord.worksheet_name,
                EngineeringReferenceRecord.source_row_number,
            )
            .offset(offset)
            .limit(limit)
        )
    )
    return records, total
