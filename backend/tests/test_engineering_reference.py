from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.api.deps import get_current_user
from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.engineering_reference import EngineeringReferenceRecord
from backend.app.models.user import User
from backend.app.services.engineering_reference_library import (
    import_reference_workbooks,
)
from backend.app.services.engineering_phase1 import get_reference_property


EXPECTED_COUNTS = {
    "Economic_Cost_Correlations-v3-full.xlsx": 16,
    "Energy_Utility_References-v3-full.xlsx": 13,
    "Environmental_Emission_Factors-v3-full.xlsx": 18,
    "Equipment_Design_References-v3-full.xlsx": 12,
    "Process_Design_Correlations-v3-full.xlsx": 14,
    "Technology_Reference_Data-v2.xlsx": 12,
    "Physical_Thermodynamic_Properties-v3-full.xlsx": 15,
}


def test_reference_workbooks_import_preserves_rows_and_is_idempotent():
    engine = make_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            first = import_reference_workbooks(session)
            session.commit()

            assert first["total_workbooks"] == 7
            assert first["total_records"] == 100
            assert {
                row["source_filename"]: row["record_count"]
                for row in first["workbooks"]
            } == EXPECTED_COUNTS
            assert first["inserted_records"] == 100

            rows = list(
                session.scalars(
                    select(EngineeringReferenceRecord).order_by(
                        EngineeringReferenceRecord.source_filename,
                        EngineeringReferenceRecord.worksheet_name,
                        EngineeringReferenceRecord.source_row_number,
                    )
                )
            )
            assert len(rows) == 100
            assert all(row.review_status == "unreviewed" for row in rows)
            assert all(row.source_row_number >= 2 for row in rows)
            assert all(len(row.workbook_sha256) == 64 for row in rows)
            assert any(None in row.raw_values for row in rows)

            second = import_reference_workbooks(session)
            session.commit()
            assert second["inserted_records"] == 0
            assert second["updated_records"] == 0
            assert second["unchanged_records"] == 100
            assert session.scalar(
                select(EngineeringReferenceRecord.id).limit(1)
            ) is not None
            assert len(
                list(session.scalars(select(EngineeringReferenceRecord.id)))
            ) == 100
    finally:
        engine.dispose()


def test_reference_property_lookup_returns_missing_reference_for_unregistered_property():
    engine = make_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            assert get_reference_property(
                session,
                reference_domain="physical_properties",
                search="definitely-not-a-registered-property",
            ) is None
    finally:
        engine.dispose()


def test_reference_import_fails_explicitly_when_a_workbook_is_missing(tmp_path: Path):
    engine = make_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            try:
                import_reference_workbooks(session, tmp_path)
            except FileNotFoundError as error:
                assert "Economic_Cost_Correlations-v3-full.xlsx" in str(error)
            else:
                raise AssertionError("Missing workbook should abort the import.")
    finally:
        engine.dispose()


def test_reference_library_api_returns_original_row_values_and_source():
    engine = make_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        access_token_minutes=15,
        cookie_secure=False,
        cors_origins=["http://testserver"],
        dataset_storage_dir=Path("reference-test-storage"),
    )
    app = create_app(settings, session_factory)
    app.dependency_overrides[get_current_user] = lambda: User(
        id=uuid4(),
        email="reference-reader@example.com",
        password_hash="test-hash",
    )
    try:
        with Session(engine) as session:
            session.add(
                EngineeringReferenceRecord(
                    source_filename="Energy_Utility_References-v3-full.xlsx",
                    workbook_sha256="a" * 64,
                    reference_domain="energy",
                    worksheet_name="Steam",
                    source_row_number=2,
                    column_names=["Parameter", "Value", "Unit", "Source"],
                    raw_values=["Saturated steam", 2675.5, "kJ/kg", None],
                    search_text="Parameter Saturated steam Value 2675.5 Unit kJ/kg Source",
                    is_current=True,
                    review_status="unreviewed",
                )
            )
            for row_number, values in (
                (3, ["Water", 100.0, "°C", "Test source"]),
                (4, ["Steam", 300.0, "kJ/kg", "Test source"]),
            ):
                session.add(
                    EngineeringReferenceRecord(
                        source_filename="Energy_Utility_References-v3-full.xlsx",
                        workbook_sha256="a" * 64,
                        reference_domain="energy",
                        worksheet_name="Steam",
                        source_row_number=row_number,
                        column_names=["Parameter", "Value", "Unit", "Source"],
                        raw_values=values,
                        search_text=" ".join(str(value) for value in values),
                        is_current=True,
                        review_status="unreviewed",
                    )
                )
            session.commit()

        with TestClient(app) as client:
            workbooks = client.get("/api/reference-library/workbooks")
            assert workbooks.status_code == 200
            assert workbooks.json()[0]["source_filename"] == (
                "Energy_Utility_References-v3-full.xlsx"
            )
            assert workbooks.json()[0]["worksheet_names"] == ["Steam"]
            assert workbooks.json()[0]["record_count"] == 3

            response = client.get(
                "/api/reference-library/records",
                params={
                    "reference_domain": "energy",
                    "source_filename": "Energy_Utility_References-v3-full.xlsx",
                    "worksheet_name": "Steam",
                    "search": "saturated steam",
                },
            )
            assert response.status_code == 200
            payload = response.json()
            assert payload["total"] == 1
            assert payload["items"][0]["source_row_number"] == 2
            assert payload["items"][0]["raw_values"] == [
                "Saturated steam",
                2675.5,
                "kJ/kg",
                None,
            ]
            assert payload["items"][0]["review_status"] == "unreviewed"

            page = client.get(
                "/api/reference-library/records",
                params={
                    "reference_domain": "energy",
                    "source_filename": "Energy_Utility_References-v3-full.xlsx",
                    "worksheet_name": "Steam",
                    "offset": 1,
                    "limit": 1,
                },
            )
            assert page.status_code == 200
            assert page.json()["total"] == 3
            assert page.json()["offset"] == 1
            assert page.json()["limit"] == 1
            assert len(page.json()["items"]) == 1
            assert page.json()["items"][0]["source_row_number"] == 3

            with Session(engine) as session:
                imported = import_reference_workbooks(session)
                session.commit()
            assert imported["total_workbooks"] == 7
            assert imported["total_records"] == 100

            workbook_response = client.get("/api/reference-library/workbooks")
            assert workbook_response.status_code == 200
            workbook_rows = workbook_response.json()
            assert len(workbook_rows) == 7
            assert sum(row["worksheet_count"] for row in workbook_rows) == 18
            assert sum(row["record_count"] for row in workbook_rows) == 100
            assert {row["reference_domain"] for row in workbook_rows} == {
                "economics",
                "energy",
                "environmental",
                "equipment",
                "process",
                "technology",
                "physical_properties",
            }

            all_records = client.get(
                "/api/reference-library/records",
                params={"offset": 0, "limit": 250},
            )
            assert all_records.status_code == 200
            assert all_records.json()["total"] == 100
            assert len(all_records.json()["items"]) == 100
            assert all(
                len(record["column_names"]) == len(record["raw_values"])
                for record in all_records.json()["items"]
            )
            unit_record = next(
                record
                for record in all_records.json()["items"]
                if any(
                    column and "unit" in column.casefold()
                    for column in record["column_names"]
                )
            )
            unit_index = next(
                index
                for index, column in enumerate(unit_record["column_names"])
                if column and "unit" in column.casefold()
            )
            assert unit_record["raw_values"][unit_index] not in (None, "")

            for workbook in workbook_rows:
                filtered = client.get(
                    "/api/reference-library/records",
                    params={
                        "reference_domain": workbook["reference_domain"],
                        "source_filename": workbook["source_filename"],
                        "worksheet_name": workbook["worksheet_names"][0],
                        "offset": 0,
                        "limit": 250,
                    },
                )
                assert filtered.status_code == 200
                assert filtered.json()["items"]
                assert all(
                    row["source_filename"] == workbook["source_filename"]
                    and row["reference_domain"] == workbook["reference_domain"]
                    and row["worksheet_name"] == workbook["worksheet_names"][0]
                    for row in filtered.json()["items"]
                )

            last_record_page = client.get(
                "/api/reference-library/records",
                params={"offset": 99, "limit": 1},
            )
            assert last_record_page.status_code == 200
            assert last_record_page.json()["total"] == 100
            assert len(last_record_page.json()["items"]) == 1
    finally:
        engine.dispose()

