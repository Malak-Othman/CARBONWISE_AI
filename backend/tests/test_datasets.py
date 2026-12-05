import hashlib
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.dataset import Dataset
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    GasStream,
    IndustryRegistry,
    ProcessScenario,
)
from backend.app.services.workbook_loader import WORKBOOK_PATH


@pytest.fixture
def dataset_context(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'dataset-tests.sqlite3'}"
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        database_url=database_url,
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        access_token_minutes=15,
        cookie_secure=False,
        cors_origins=["http://testserver"],
        dataset_storage_dir=tmp_path / "private-datasets",
    )
    app = create_app(settings, session_factory)
    yield app, session_factory, settings.dataset_storage_dir
    engine.dispose()


@pytest.fixture
def dataset_client(dataset_context):
    with TestClient(dataset_context[0]) as client:
        yield client


def _csrf(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _register_and_login(client: TestClient, email: str) -> str:
    token = _csrf(client)
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": token},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 201
    token = _csrf(client)
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _create_project(client: TestClient, csrf_token: str, name: str) -> str:
    response = client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _xlsx_bytes() -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Observations"
    worksheet.append(["sample_id", "capacity", "note"])
    worksheet.append([1, 2.5, None])
    worksheet.append([2, 3, "review"])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def _malformed_xlsx_bytes() -> bytes:
    source = BytesIO(_xlsx_bytes())
    output = BytesIO()
    with ZipFile(source) as source_archive, ZipFile(output, "w") as malformed_archive:
        for item in source_archive.infolist():
            contents = source_archive.read(item.filename)
            if item.filename == "xl/workbook.xml":
                contents = b"<workbook"
            malformed_archive.writestr(item, contents)
    return output.getvalue()


def test_csv_upload_preserves_original_and_returns_structural_preview(
    dataset_context,
    dataset_client,
):
    csrf_token = _register_and_login(dataset_client, "csv-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "CSV project")
    content = b"id,capacity,note\n1,12.5,\n2,15,checked\n2,15,checked\n"
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("measurements.csv", content, "text/csv")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["original_filename"] == "measurements.csv"
    assert dataset["file_format"] == "csv"
    assert dataset["file_size"] == len(content)
    assert dataset["content_sha256"] == hashlib.sha256(content).hexdigest()
    assert dataset["row_count"] == 3
    assert dataset["column_count"] == 3
    assert dataset["validation_status"] == "structurally_valid"

    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset["id"])))
        assert record is not None
        stored_path = dataset_context[2] / record.storage_filename
        assert stored_path.read_bytes() == content
        assert "/" not in record.storage_filename
        assert "\\" not in record.storage_filename

    preview_response = dataset_client.get(f"/api/datasets/{dataset['id']}/preview")
    assert preview_response.status_code == 200
    preview = preview_response.json()
    assert preview["duplicate_row_count"] == 1
    assert preview["columns"] == [
        {"name": "id", "detected_type": "integer", "missing_count": 0},
        {"name": "capacity", "detected_type": "number", "missing_count": 0},
        {"name": "note", "detected_type": "string", "missing_count": 1},
    ]
    assert preview["preview_rows"][0] == ["1", "12.5", ""]
    assert dataset_client.get(f"/api/datasets/{dataset['id']}").status_code == 200
    assert len(dataset_client.get(f"/api/projects/{project_id}/datasets").json()) == 1


def test_duplicate_headers_are_flagged_without_rewriting_them(dataset_client):
    csrf_token = _register_and_login(dataset_client, "duplicate-headers@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Header review")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("ambiguous.csv", b"value, Value\n1,2\n", "text/csv")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["validation_status"] == "needs_review"
    preview = dataset_client.get(f"/api/datasets/{dataset['id']}/preview").json()
    assert [column["name"] for column in preview["columns"]] == ["value", " Value"]
    assert preview["warnings"] == ["Column headers are duplicated."]


def test_client_filename_path_components_are_removed(dataset_client, dataset_context):
    csrf_token = _register_and_login(dataset_client, "filename-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Filename safety")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("..\\..\\private.csv", b"x\n1\n", "text/csv")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["original_filename"] == "private.csv"
    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset["id"])))
        assert record is not None
        assert (dataset_context[2] / record.storage_filename).is_file()


def test_xlsx_upload_and_preview_reads_worksheet_structure(dataset_context, dataset_client):
    csrf_token = _register_and_login(dataset_client, "xlsx-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Excel project")
    content = _xlsx_bytes()
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("observations.xlsx", content, "application/octet-stream")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["file_format"] == "xlsx"
    assert dataset["row_count"] == 2
    assert dataset["column_count"] == 3
    preview = dataset_client.get(f"/api/datasets/{dataset['id']}/preview").json()
    assert preview["sheet_name"] == "Observations"
    assert preview["duplicate_row_count"] == 0
    assert preview["columns"][0]["detected_type"] == "integer"
    assert preview["columns"][1]["detected_type"] == "number"
    assert preview["columns"][2]["missing_count"] == 1
    assert [sheet["sheet_name"] for sheet in preview["worksheets"]] == ["Observations"]
    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset["id"])))
        assert record is not None
        assert (dataset_context[2] / record.storage_filename).read_bytes() == content


def test_xlsx_upload_reads_all_sheets_and_skips_empty_rows(dataset_client):
    workbook = Workbook()
    plant = workbook.active
    plant.title = "Plant & Flue Gas"
    plant.append([None, None])
    plant.append(["CO2 inlet", "Operating temperature"])
    plant.append([125.5, 140])
    plant.append([None, None])

    energy = workbook.create_sheet("Energy Analysis")
    energy.append(["utility", "demand", "unit"])
    energy.append(["steam", 12.75, "MW"])

    workbook.create_sheet("Scenario Comparison")
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    client_csrf = _register_and_login(dataset_client, "all-sheets@example.com")
    project_id = _create_project(dataset_client, client_csrf, "All worksheets")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": client_csrf},
        files={"file": ("CARBONWISE_Test_Dataset.xlsx", buffer.getvalue(), "application/octet-stream")},
    )

    assert response.status_code == 201
    assert response.json()["row_count"] == 2
    assert response.json()["column_count"] == 5

    preview = dataset_client.get(f"/api/datasets/{response.json()['id']}/preview").json()
    worksheets = preview["worksheets"]
    assert [sheet["sheet_name"] for sheet in worksheets] == [
        "Plant & Flue Gas",
        "Energy Analysis",
        "Scenario Comparison",
    ]
    assert [(sheet["row_count"], sheet["column_count"]) for sheet in worksheets] == [
        (1, 2),
        (1, 3),
        (0, 0),
    ]
    assert worksheets[0]["preview_rows"] == [[125.5, 140]]
    assert worksheets[1]["preview_rows"] == [["steam", 12.75, "MW"]]
    assert "Worksheet is empty" in worksheets[2]["warnings"][0]
    assert preview["warnings"] == [
        "Scenario Comparison: Worksheet is empty; no header or data rows were found."
    ]


def test_uploaded_benchmark_workbook_is_persisted_and_not_promoted_to_plant_data(
    dataset_context,
    dataset_client,
):
    csrf_token = _register_and_login(dataset_client, "benchmark-intake@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Benchmark intake")
    content = WORKBOOK_PATH.read_bytes()
    with dataset_context[1]() as session:
        session.add(IndustryRegistry(code="cement", name="Cement", display_order=1))
        session.commit()

    upload = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": (WORKBOOK_PATH.name, content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["id"]
    preview_response = dataset_client.get(f"/api/datasets/{dataset_id}/preview")
    assert preview_response.status_code == 200
    interpretation = preview_response.json()["engineering_interpretation"]

    assert interpretation["status"] == "completed_with_warnings"
    assert interpretation["content_sha256"] == hashlib.sha256(content).hexdigest()
    assert interpretation["worksheet_names"] == [
        "Cover_&_References",
        "1_Material_Properties",
        "2_Adsorption_&_Kinetics",
        "3_Plant_&_Flue_Gas",
        "4_Process_&_Equipment",
        "5_TEA_&_Financials",
        "6_ML_&_Validation_Data",
        "7_Energy_&_Heat_Balance",
    ]
    assert next(
        sheet for sheet in interpretation["worksheets"]
        if sheet["sheet_name"] == "6_ML_&_Validation_Data"
    )["excluded"] is True
    candidate = interpretation["stream_candidates"][0]
    assert candidate["classification"] == "unverified_benchmark"
    assert candidate["status"] == "review_required"
    assert candidate["project_record_created"] is False

    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset_id)))
        assert record is not None
        assert record.project_id == UUID(project_id)
        assert record.structure["engineering_interpretation"]["content_sha256"] == record.content_sha256
        assert (dataset_context[2] / record.storage_filename).read_bytes() == content
        assert session.scalars(
            select(GasStream).where(GasStream.project_id == UUID(project_id))
        ).all() == []


def test_complete_user_streams_are_project_scoped_and_preserve_existing_records(
    dataset_context,
    dataset_client,
):
    csrf_token = _register_and_login(dataset_client, "stream-intake@example.com")
    project_a = _create_project(dataset_client, csrf_token, "Stream project A")
    project_b = _create_project(dataset_client, csrf_token, "Stream project B")
    with dataset_context[1]() as session:
        session.add(IndustryRegistry(code="cement", name="Cement", display_order=1))
        session.flush()
        existing = GasStream(
            project_id=UUID(project_a),
            owner_id=UUID(dataset_client.get("/api/auth/me").json()["id"]),
            industry_code="cement",
            name="Existing project stream",
            composition_basis="dry",
            components=[{"component_code": "co2", "value": "0.12", "unit": "mol/mol"}],
            conditions={},
            data_classification="user_input",
            verification_status="user_supplied",
            source_reference="Pre-existing project record.",
        )
        session.add(existing)
        session.commit()
        existing_id = existing.id

    def upload_stream(project_id: str, stream_name: str, flow: int) -> str:
        content = (
            "Industry,Stream Name,Composition Basis,Composition Complete,"
            "Gas Flow Rate (Nm3/h),CO2 (mol%),N2 (mol%)\n"
            f"Cement,{stream_name},dry,true,{flow},18,82\n"
        ).encode()
        response = dataset_client.post(
            f"/api/projects/{project_id}/datasets",
            headers={"X-CSRF-Token": csrf_token},
            files={"file": (f"{stream_name}.csv", content, "text/csv")},
        )
        assert response.status_code == 201, response.text
        preview = dataset_client.get(f"/api/datasets/{response.json()['id']}/preview")
        candidate = preview.json()["engineering_interpretation"]["stream_candidates"][0]
        assert candidate["status"] == "ready_for_project_record"
        assert candidate["project_record_created"] is True, candidate
        assert candidate["project_record_id"]
        return response.json()["id"]

    dataset_a = upload_stream(project_a, "Project A stack", 3600)
    dataset_b = upload_stream(project_b, "Project B stack", 7200)
    with dataset_context[1]() as session:
        stream_a = session.scalar(
            select(GasStream).where(
                GasStream.project_id == UUID(project_a),
                GasStream.name == "Project A stack",
            )
        )
        stream_b = session.scalar(
            select(GasStream).where(
                GasStream.project_id == UUID(project_b),
                GasStream.name == "Project B stack",
            )
        )
        existing_after = session.get(GasStream, existing_id)
        assert stream_a is not None and stream_a.source_dataset_id == UUID(dataset_a)
        assert stream_b is not None and stream_b.source_dataset_id == UUID(dataset_b)
        assert stream_a.owner_id == stream_b.owner_id == UUID(
            dataset_client.get("/api/auth/me").json()["id"]
        )
        assert stream_a.conditions["gas_flow_rate"]["value"] == "3600.0"
        assert stream_b.conditions["gas_flow_rate"]["value"] == "7200.0"
        assert existing_after is not None
        assert existing_after.components == [{"component_code": "co2", "value": "0.12", "unit": "mol/mol"}]


def _engineering_workbook_bytes() -> bytes:
    workbook = Workbook()
    scenarios = workbook.active
    scenarios.title = "Scenario_Comparison"
    scenarios.append(["Scenario", "Capture target (%)", "Other inputs", "Purpose"])
    scenarios.append(["Conservative", 85, "Same as Base Case", "Lower capture target"])
    scenarios.append(["Base Case", 90, "Same as Base Case", "Reference"])
    scenarios.append(["High Capture", 95, "Same as Base Case", "Higher capture target"])

    plant = workbook.create_sheet("Plant_Flue_Gas")
    plant.append(["Input", "Value", "Unit", "Data status / note"])
    plant.append(["Industry", "Cement", "—", "Selected case"])
    plant.append(["Operating hours", 8000, "hour/year", "Test input"])
    plant.append(["Flue gas flow rate", 100000, "Nm3/hour", "Test input"])
    plant.append(["CO2 concentration", 20, "vol% dry", "Test input"])
    plant.append(["N2 concentration", 74.95, "vol% dry", "Test input"])
    plant.append(["O2 concentration", 5, "vol% dry", "Test input"])
    plant.append(["SO2 concentration", 200, "ppmv dry", "Test input"])
    plant.append(["NOx concentration", 300, "ppmv dry", "Test input"])
    plant.append(["Gas temperature", 40, "°C", "Test input"])
    plant.append(["Gas pressure", 1.05, "bar(a)", "Test input"])
    plant.append(["Gas basis", "Dry", "—", "Input basis"])
    plant.append(["CO2 capture target", 90, "%", "Test reference"])

    technology = workbook.create_sheet("Technology_Adsorbent")
    technology.append(["Input", "Value", "Unit", "Data status / note"])
    technology.append(["Capture technology", "Solid adsorption", "—", "Selected case"])
    technology.append(["Adsorbent", "PEI/SBA-15", "—", "Selected case"])
    technology.append(["Process configuration", "Fixed-bed TSA", "—", "Selected case"])
    technology.append(["Number of beds", 4, "—", "Test configuration"])

    energy = workbook.create_sheet("Energy_Utilities")
    energy.append(["Input", "Value", "Unit", "Data status / note"])
    energy.append(["Thermal regeneration duty", 3.5, "GJ/t CO2 captured", "Illustrative assumption"])
    energy.append(["Electrical consumption", 100, "kWh/t CO2 captured", "Illustrative assumption"])

    equipment = workbook.create_sheet("Equipment_Design")
    equipment.append(["Input", "Value", "Unit", "Data status / note"])
    equipment.append(["Adsorber type", "Fixed-bed vertical vessel", "—", "Test assumption"])
    equipment.append(["Number of adsorbers", 4, "—", "Test configuration"])
    equipment.append(["Particle diameter", 2.0, "mm", "Test assumption"])
    equipment.append(["Bed void fraction", 0.4, "—", "Test assumption"])

    economics = workbook.create_sheet("Economic_Assumptions")
    economics.append(["Input", "Value", "Unit", "Data status / note"])
    economics.append(["Currency", "USD", "—", "Test assumption"])
    economics.append(["Electricity price", 0.1, "USD/kWh", "Illustrative assumption"])
    economics.append(["Thermal energy price", 8, "USD/GJ", "Illustrative assumption"])
    economics.append(["Project lifetime", 20, "year", "Test assumption"])
    economics.append(["Discount rate", 8, "%", "Test assumption"])

    environment = workbook.create_sheet("Environmental_Factors")
    environment.append(["Input", "Value", "Unit", "Data status / note"])
    environment.append(["Grid electricity emission factor", 0.4, "kg CO2e/kWh", "Illustrative assumption"])

    notes = workbook.create_sheet("Data_Notes")
    notes.append(["Item", "Description"])
    notes.append(["Provenance", "Illustrative test inputs; not literature-verified"])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def test_engineering_workbook_import_creates_separate_scenarios_without_overwriting(
    dataset_client,
    dataset_context,
):
    csrf_token = _register_and_login(dataset_client, "engineering-import@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Engineering import")
    with dataset_context[1]() as session:
        session.add(IndustryRegistry(code="cement", name="Cement", display_order=1))
        session.add(
            CaptureTechnologyRegistry(
                code="amine-impregnated-solid-adsorbents",
                name="Amine-impregnated solid adsorbents",
                description="Test registry technology.",
                is_builtin=True,
                project_id=None,
                owner_id=None,
            )
        )
        session.commit()
    content = _engineering_workbook_bytes()
    upload = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("CARBONWISE_Test_Dataset.xlsx", content, "application/octet-stream")},
    )
    assert upload.status_code == 201
    dataset_id = upload.json()["id"]

    preview_response = dataset_client.get(
        f"/api/datasets/{dataset_id}/engineering-import-preview"
    )
    assert preview_response.status_code == 200
    preview = preview_response.json()
    assert preview["worksheet_count"] == 8
    assert preview["worksheets_read"] == 8
    assert preview["unmapped_field_count"] == 0
    assert preview["recognized_field_count"] > 10
    assert preview["invalid_value_count"] == 0
    plant_sheet = next(
        sheet for sheet in preview["worksheets"]
        if sheet["sheet_name"] == "Plant_Flue_Gas"
    )
    plant_capture_reference = next(
        field
        for field in plant_sheet["fields"]
        if field["input_label"] == "CO2 capture target"
    )
    assert plant_capture_reference["target_field"] == (
        "workbook_import.worksheet_values.plant_flue_gas.co2capturetarget"
    )
    assert plant_capture_reference["calculation_compatibility"] == "metadata_only"
    equipment_sheet = next(
        sheet for sheet in preview["worksheets"]
        if sheet["sheet_name"] == "Equipment_Design"
    )
    equipment_fields = equipment_sheet["fields"]
    for label in ("Particle diameter", "Bed void fraction"):
        field = next(item for item in equipment_fields if item["input_label"] == label)
        assert field["calculation_compatibility"] == "metadata_only"
        assert field["target_field"].startswith(
            "workbook_import.worksheet_values.equipment_design."
        )

    import_response = dataset_client.post(
        f"/api/projects/{project_id}/datasets/{dataset_id}/engineering-import",
        headers={"X-CSRF-Token": csrf_token},
        json={"expected_content_sha256": upload.json()["content_sha256"]},
    )
    assert import_response.status_code == 201, import_response.text
    imported = import_response.json()
    assert [scenario["name"] for scenario in imported["scenarios"]] == [
        "Conservative",
        "Base Case",
        "High Capture",
    ]
    assert len(dataset_client.get(f"/api/process/projects/{project_id}/scenarios").json()) == 3



    with dataset_context[1]() as session:
        scenarios = session.scalars(
            select(ProcessScenario).where(ProcessScenario.project_id == UUID(project_id))
        ).all()
        targets = {
            scenario.name: scenario.input_snapshot["operating_overrides"]["co2_capture_fraction"]
            for scenario in scenarios
        }
        for scenario in scenarios:
            imported_inputs = scenario.input_snapshot["imported_workbook_inputs"]
            assert imported_inputs["content_sha256"] == upload.json()["content_sha256"]
            assert imported_inputs["worksheets_read"] == 8
            assert imported_inputs["phase3_defaults"]["energy"]["operating_hours_per_year"] == 8000
            assert imported_inputs["phase3_defaults"]["tea"]["currency"] == "USD"
            assert imported_inputs["phase3_defaults"]["tea"]["plant_lifetime_years"] == 20
            assert imported_inputs["phase3_defaults"]["tea"]["discount_rate_fraction"] == 0.08
            assert imported_inputs["phase3_defaults"]["energy"][
                "specific_thermal_mj_per_tonne_captured"
            ]["unit"] == "GJ/t CO2 captured"
            assert imported_inputs["phase3_defaults"]["energy"][
                "specific_electricity_kwh_per_tonne_captured"
            ]["value"] == 100
            assert imported_inputs["phase3_defaults"]["energy"]["electricity_price"] == {
                "value": 0.1,
                "unit": "USD/kWh",
                "currency": "USD",
                "source": "CARBONWISE_Test_Dataset.xlsx / Economic_Assumptions row 3",
                "source_reference": "CARBONWISE_Test_Dataset.xlsx / Economic_Assumptions row 3",
                "data_classification": "engineering_assumption",
                "data_status": "Illustrative assumption",
            }
            assert imported_inputs["phase3_defaults"]["energy"]["heating_price"]["unit"] == "USD/GJ"
            assert imported_inputs["phase3_defaults"]["carbon"]["capture_fraction"] == (
                int(targets[scenario.name]["value"]) / 100
            )
            energy_sheet = next(
                item for item in imported_inputs["worksheet_values"]
                if item["sheet_name"] == "Energy_Utilities"
            )
            assert any(field["label"] == "Thermal regeneration duty" for field in energy_sheet["fields"])
            scenario_sheet = next(
                item for item in imported_inputs["worksheet_values"]
                if item["sheet_name"] == "Scenario_Comparison"
            )
            assert any(
                field["label"] == "Conservative - Purpose"
                for field in scenario_sheet["fields"]
            )
    assert {
        name: target["value"] for name, target in targets.items()
    } == {"Conservative": "85", "Base Case": "90", "High Capture": "95"}
    assert all(target["unit"] == "%" for target in targets.values())

    scenario_ids = {
        item["name"]: item["id"] for item in imported["scenarios"]
    }
    for scenario_name, scenario_id in scenario_ids.items():
        process_basis = dataset_client.post(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
            headers={"X-CSRF-Token": csrf_token},
            json={"calculation_type": "process_basis"},
        )
        assert process_basis.status_code == 201, process_basis.text
        assert process_basis.json()["status"] == "ready"

        mass_balance = dataset_client.post(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
            headers={"X-CSRF-Token": csrf_token},
            json={"calculation_type": "mass_balance"},
        )
        assert mass_balance.status_code == 201, mass_balance.text
        assert mass_balance.json()["status"] == "blocked"
        assert "conditions.flow_reference_temperature.value/unit" in (
            mass_balance.json()["missing_inputs"]
        )
        assert "analysis_inputs.molar_masses.co2.value/unit" in (
            mass_balance.json()["missing_inputs"]
        )

        saved_basis = dataset_client.patch(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}",
            headers={"X-CSRF-Token": csrf_token},
            json={
                "name": scenario_name,
                "analysis_inputs": {
                    "flow_reference_temperature": {
                        "value": "0",
                        "unit": "°C",
                        "source_reference": "Explicit scenario design-basis selection",
                        "data_classification": "engineering_assumption",
                    },
                    "flow_reference_pressure": {
                        "value": "1.01325",
                        "unit": "bar(a)",
                        "source_reference": "Explicit scenario design-basis selection",
                        "data_classification": "engineering_assumption",
                    },
                },
            },
        )
        assert saved_basis.status_code == 200, saved_basis.text

        molar_balance = dataset_client.post(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
            headers={"X-CSRF-Token": csrf_token},
            json={"calculation_type": "molar_balance"},
        )
        assert molar_balance.status_code == 201, molar_balance.text
        assert molar_balance.json()["status"] == "ready"

        co2_capture = dataset_client.post(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
            headers={"X-CSRF-Token": csrf_token},
            json={"calculation_type": "co2_capture"},
        )
        assert co2_capture.status_code == 201, co2_capture.text
        assert co2_capture.json()["status"] == "ready"

    comparison = dataset_client.post(
        f"/api/process/projects/{project_id}/scenarios/compare",
        headers={"X-CSRF-Token": csrf_token},
        json={"scenario_ids": list(scenario_ids.values())},
    )
    assert comparison.status_code == 200, comparison.text
    process_basis_comparison = next(
        item for item in comparison.json()["comparison"]
        if item["calculation_type"] == "process_basis"
    )
    assert all(
        item["status"] == "ready"
        and item["results"]["component_fractions"][0]["value"] == "0.2"
        for item in process_basis_comparison["scenarios"].values()
    )
    capture_comparison = next(
        item for item in comparison.json()["comparison"]
        if item["calculation_type"] == "co2_capture"
    )
    captured_rates = {
        name: float(capture_comparison["scenarios"][scenario_id]["results"][
            "captured_co2_mass_flow_kg_s"
        ])
        for name, scenario_id in scenario_ids.items()
    }
    assert all(
        capture_comparison["scenarios"][scenario_id]["status"] == "ready"
        for scenario_id in scenario_ids.values()
    )
    assert captured_rates["Conservative"] < captured_rates["Base Case"] < captured_rates["High Capture"]
    assert abs(
        float(capture_comparison["scenarios"][scenario_ids["Conservative"]]["results"]["capture_fraction"])
        - 0.85
    ) < 1e-12
    assert abs(
        float(capture_comparison["scenarios"][scenario_ids["Base Case"]]["results"]["capture_fraction"])
        - 0.90
    ) < 1e-12
    assert abs(
        float(capture_comparison["scenarios"][scenario_ids["High Capture"]]["results"]["capture_fraction"])
        - 0.95
    ) < 1e-12

    base_scenario_id = scenario_ids["Base Case"]
    energy_run = dataset_client.post(
        f"/api/mp8/projects/{project_id}/energy-runs",
        headers={"X-CSRF-Token": csrf_token},
        json={"scenario_id": base_scenario_id, "energy": {}},
    )
    assert energy_run.status_code == 200, energy_run.text
    energy_values = energy_run.json()["input_snapshot"]["analysis_inputs"]["energy"]
    assert energy_run.json()["status"] == "ready"
    assert energy_values["specific_thermal_mj_per_tonne_captured"]["value"] == 3.5
    assert energy_values["specific_electricity_kwh_per_tonne_captured"]["unit"] == (
        "kWh/t CO2 captured"
    )
    assert energy_values["electricity_price"]["value"] == 0.1
    assert energy_run.json()["results"]["specific_electricity_kwh_per_tonne_captured"] == 100
    assert energy_run.json()["results"]["specific_thermal_mj_per_tonne_captured"] == 3500
    assert energy_run.json()["results"]["annual_utility_cost"]["total"] > 0
    assert energy_run.json()["results"]["annual_electricity_emissions_kg_co2"] is None
    assert energy_run.json()["results"]["electricity_emissions_status"] == (
        "missing_source_verified_factor"
    )

    tea_run = dataset_client.post(
        f"/api/mp8/projects/{project_id}/tea-runs",
        headers={"X-CSRF-Token": csrf_token},
        json={"scenario_id": base_scenario_id, "tea": {}},
    )
    assert tea_run.status_code == 200, tea_run.text
    tea_values = tea_run.json()["input_snapshot"]["analysis_inputs"]["tea"]
    assert tea_run.json()["status"] == "blocked"
    assert tea_values["currency"] == "USD"
    assert tea_values["plant_lifetime_years"] == 20
    assert tea_values["discount_rate_fraction"] == 0.08
    assert tea_values["operating_hours_per_year"] == 8000
    assert "tea.currency" not in tea_run.json()["missing_inputs"]
    assert "tea.plant_lifetime_years" not in tea_run.json()["missing_inputs"]

    repeated = dataset_client.post(
        f"/api/projects/{project_id}/datasets/{dataset_id}/engineering-import",
        headers={"X-CSRF-Token": csrf_token},
        json={"expected_content_sha256": upload.json()["content_sha256"]},
    )
    assert repeated.status_code == 201
    assert repeated.json()["already_imported"] is True
    assert len(dataset_client.get(f"/api/process/projects/{project_id}/scenarios").json()) == 3


def test_numbered_workbook_import_is_project_scoped_and_drives_scenario_calculations(
    dataset_client,
    dataset_context,
):
    csrf_token = _register_and_login(dataset_client, "numbered-import@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Cement workbook project")
    other_project_id = _create_project(dataset_client, csrf_token, "Isolated project")
    with dataset_context[1]() as session:
        session.add(IndustryRegistry(code="cement", name="Cement", display_order=1))
        session.add(
            CaptureTechnologyRegistry(
                code="amine-impregnated-solid-adsorbents",
                name="Amine-impregnated solid adsorbents",
                description="Test registry technology.",
                is_builtin=True,
                project_id=None,
                owner_id=None,
            )
        )
        session.commit()

    existing_source = dataset_client.post(
        f"/api/process/projects/{project_id}/sources",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "industry_code": "cement",
            "name": "Existing project source",
            "source_category": "industrial_flue_gas",
            "metadata_values": {"preserved": {"value": "unchanged"}},
            "data_classification": "user_input",
            "verification_status": "user_supplied",
            "source_reference": "Pre-existing test record",
        },
    )
    assert existing_source.status_code == 201, existing_source.text

    upload = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={
            "file": (
                WORKBOOK_PATH.name,
                WORKBOOK_PATH.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["id"]
    assert upload.json()["project_id"] == project_id

    request_payload = {"expected_content_sha256": upload.json()["content_sha256"]}
    cross_project = dataset_client.post(
        f"/api/projects/{other_project_id}/datasets/{dataset_id}/engineering-import",
        headers={"X-CSRF-Token": csrf_token},
        json=request_payload,
    )
    assert cross_project.status_code == 404
    assert dataset_client.get(f"/api/projects/{other_project_id}/datasets").json() == []
    assert dataset_client.get(f"/api/process/projects/{other_project_id}/scenarios").json() == []

    imported = dataset_client.post(
        f"/api/projects/{project_id}/datasets/{dataset_id}/engineering-import",
        headers={"X-CSRF-Token": csrf_token},
        json=request_payload,
    )
    assert imported.status_code == 201, imported.text
    result = imported.json()
    assert result["dataset_id"] == dataset_id
    assert len(result["scenarios"]) == 1

    sources = dataset_client.get(f"/api/process/projects/{project_id}/sources").json()
    assert any(
        item["id"] == existing_source.json()["id"]
        and item["metadata_values"]["preserved"]["value"] == "unchanged"
        for item in sources
    )
    imported_source = next(item for item in sources if item["id"] == result["source_id"])
    assert imported_source["project_id"] == project_id
    assert imported_source["metadata_values"]["co2_inlet_mass_flow"]["unit"] == "kg CO2/h"

    streams = dataset_client.get(f"/api/process/projects/{project_id}/gas-streams").json()
    imported_stream = next(item for item in streams if item["id"] == result["gas_stream_id"])
    flow = imported_stream["conditions"]["gas_flow_rate"]
    assert float(flow["value"]) == 340_000
    assert "/h" in flow["unit"]
    assert flow["source_reference"]

    scenario_id = result["scenarios"][0]["id"]
    calculation_url = (
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations"
    )
    base_run = dataset_client.post(
        calculation_url,
        headers={"X-CSRF-Token": csrf_token},
        json={"calculation_type": "industrial_case"},
    )
    assert base_run.status_code == 201, base_run.text
    assert base_run.json()["status"] == "ready", base_run.json()["missing_inputs"]
    base_results = base_run.json()["results"]
    assert base_results["case_id"] == "PROJECT_CEMENT_SCENARIO"
    assert base_results["source_metadata"]["dataset_id"] == dataset_id
    assert base_results["calculations"]["flue_gas"]["normal_flow_Nm3_hour"] == 340_000
    assert base_results["calculations"]["co2"]["captured_annual_tonne_year"] == 891_000

    scenario = dataset_client.get(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}"
    ).json()
    changed = dataset_client.patch(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "name": scenario["name"],
            "operating_overrides": {
                "co2_capture_fraction": {
                    "value": "75",
                    "unit": "%",
                    "data_classification": "engineering_assumption",
                    "verification_status": "scenario_assumption",
                }
            },
        },
    )
    assert changed.status_code == 200, changed.text
    changed_run = dataset_client.post(
        calculation_url,
        headers={"X-CSRF-Token": csrf_token},
        json={"calculation_type": "industrial_case"},
    )
    assert changed_run.status_code == 201, changed_run.text
    assert changed_run.json()["results"]["calculations"]["co2"]["captured_annual_tonne_year"] == 742_500

    duplicated = dataset_client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/duplicate",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert duplicated.status_code == 201, duplicated.text
    duplicate_id = duplicated.json()["id"]
    duplicate_update = dataset_client.patch(
        f"/api/process/projects/{project_id}/scenarios/{duplicate_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "name": "Workbook capture target (90%)",
            "operating_overrides": {
                "co2_capture_fraction": {
                    "value": "90",
                    "unit": "%",
                    "data_classification": "engineering_assumption",
                    "verification_status": "scenario_assumption",
                }
            },
        },
    )
    assert duplicate_update.status_code == 200, duplicate_update.text
    duplicate_run = dataset_client.post(
        f"/api/process/projects/{project_id}/scenarios/{duplicate_id}/calculations",
        headers={"X-CSRF-Token": csrf_token},
        json={"calculation_type": "industrial_case"},
    )
    assert duplicate_run.status_code == 201, duplicate_run.text
    assert duplicate_run.json()["status"] == "ready"
    comparison = dataset_client.post(
        f"/api/process/projects/{project_id}/scenarios/compare",
        headers={"X-CSRF-Token": csrf_token},
        json={"scenario_ids": [scenario_id, duplicate_id]},
    )
    assert comparison.status_code == 200, comparison.text
    comparison_row = next(
        row
        for row in comparison.json()["comparison"]
        if row["calculation_type"] == "industrial_case"
    )
    assert comparison_row["compatibility"] == "compatible"
    compared = comparison_row["scenarios"]
    assert compared[scenario_id]["status"] == "ready"
    assert compared[duplicate_id]["status"] == "ready"
    assert compared[scenario_id]["results"]["calculations"]["co2"]["captured_annual_tonne_year"] == 742_500
    assert compared[duplicate_id]["results"]["calculations"]["co2"]["captured_annual_tonne_year"] == 891_000

@pytest.mark.parametrize(
    ("filename", "content", "expected_status"),
    [
        ("data.txt", b"a,b\n1,2\n", 415),
        ("data.csv", _xlsx_bytes(), 422),
        ("data.csv", b"a,b\n1\n", 422),
        ("data.csv", b"\xff\xfe", 422),
        ("data.csv", b"", 422),
        ("data.xlsx", b"not an excel workbook", 422),
        ("malformed.xlsx", _malformed_xlsx_bytes(), 422),
    ],
)
def test_rejects_unsupported_or_malformed_uploads(
    dataset_client,
    filename,
    content,
    expected_status,
):
    csrf_token = _register_and_login(dataset_client, f"{uuid4()}@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Validation project")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": (filename, content, "application/octet-stream")},
    )
    assert response.status_code == expected_status
    assert dataset_client.get(f"/api/projects/{project_id}/datasets").json() == []


def test_upload_size_limit_returns_413(dataset_client, monkeypatch):
    from backend.app.api import datasets as datasets_api

    monkeypatch.setattr(datasets_api, "MAX_DATASET_UPLOAD_BYTES", 8)
    csrf_token = _register_and_login(dataset_client, "size-limit@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Upload limit")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("large.csv", b"column\n123456\n", "text/csv")},
    )
    assert response.status_code == 413
    assert dataset_client.get(f"/api/projects/{project_id}/datasets").json() == []


def test_dataset_endpoints_enforce_project_owner_and_delete_file_safely(
    dataset_context,
):
    app = dataset_context[0]
    with TestClient(app) as owner, TestClient(app) as other_user:
        owner_csrf = _register_and_login(owner, "dataset-owner@example.com")
        other_csrf = _register_and_login(other_user, "other-owner@example.com")
        project_id = _create_project(owner, owner_csrf, "Private dataset project")
        content = b"reading,value\none,1\ntwo,2\n"
        uploaded = owner.post(
            f"/api/projects/{project_id}/datasets",
            headers={"X-CSRF-Token": owner_csrf},
            files={"file": ("private.csv", content, "text/csv")},
        )
        assert uploaded.status_code == 201
        dataset_id = uploaded.json()["id"]

        assert other_user.get(f"/api/projects/{project_id}/datasets").status_code == 404
        assert other_user.get(f"/api/datasets/{dataset_id}").status_code == 404
        assert other_user.get(f"/api/datasets/{dataset_id}/preview").status_code == 404
        assert (
            other_user.delete(
                f"/api/datasets/{dataset_id}",
                headers={"X-CSRF-Token": other_csrf},
            ).status_code
            == 404
        )
        assert owner.get(f"/api/datasets/{dataset_id}").status_code == 200

        with dataset_context[1]() as session:
            record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset_id)))
            assert record is not None
            stored_path = dataset_context[2] / record.storage_filename
            assert stored_path.is_file()
        deletion = owner.delete(
            f"/api/datasets/{dataset_id}",
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert deletion.status_code == 204
        assert not stored_path.exists()
        assert owner.get(f"/api/datasets/{dataset_id}").status_code == 404


def test_project_cannot_be_deleted_until_its_datasets_are_removed(dataset_client):
    csrf_token = _register_and_login(dataset_client, "retention-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Dataset retention")
    uploaded = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("retained.csv", b"a\n1\n", "text/csv")},
    )
    assert uploaded.status_code == 201
    response = dataset_client.delete(
        f"/api/projects/{project_id}",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert response.status_code == 409
    assert dataset_client.get(f"/api/projects/{project_id}").status_code == 200
