import base64
import hashlib
import io
import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from openpyxl import load_workbook
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.dataset import Dataset
from backend.app.models.engineering_reference import EngineeringReferenceRecord
from backend.app.models.engineering import CalculationRun
from backend.app.models.phase3 import MP3CarbonRun, MP3EnergyRun, MP3TEARun
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    IndustryRegistry,
    ProcessScenario,
)
from backend.app.models.technology_screening import TechnologyScreeningRun
from backend.app.models.user import User


INDUSTRIES = [
    ("steel", "Steel", 1),
    ("cement", "Cement", 2),
    ("natural_gas", "Natural Gas", 3),
    ("coal_power", "Coal Power", 4),
    ("refinery_petrochemical", "Refinery/Petrochemical", 5),
    ("chemical_industry", "Chemical Industry", 6),
    ("other_custom", "Other/Custom", 7),
]
BUILTIN_TECHNOLOGY = "amine-impregnated-solid-adsorbents"


@pytest.fixture
def process_context(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'process-tests.sqlite3'}"
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session(engine) as session:
        session.add_all(
            IndustryRegistry(code=code, name=name, display_order=order)
            for code, name, order in INDUSTRIES
        )
        session.add(
            CaptureTechnologyRegistry(
                code=BUILTIN_TECHNOLOGY,
                name="Amine-impregnated solid adsorbents",
                description="Initial software-test registry label.",
                is_builtin=True,
                project_id=None,
                owner_id=None,
            )
        )
        session.commit()
    settings = Settings(
        database_url=database_url,
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        access_token_minutes=15,
        cookie_secure=False,
        cors_origins=["http://testserver"],
        dataset_storage_dir=tmp_path / "private-process-test-files",
    )
    app = create_app(settings, session_factory)
    with TestClient(app) as client:
        yield client, session_factory, settings
    engine.dispose()


def _csrf(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _register(client: TestClient, email: str) -> str:
    csrf_token = _csrf(client)
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf_token},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 201
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _csrf(client)},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _create_project(client: TestClient, csrf: str, name: str) -> str:
    response = client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf},
        json={"name": name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _engineering_field(
    parameter: str,
    raw_value: Any,
    unit: str | None,
    normalized_value: float | None,
    normalized_unit: str | None,
    cell: str,
    *,
    scope: str = "Feed gas",
    status: str = "mapped",
    alternatives: list[dict[str, Any]] | None = None,
    basis: str | None = None,
) -> dict[str, Any]:
    numeric = isinstance(raw_value, (int, float))
    return {
        "parameter": parameter,
        "label": parameter.replace("_", " "),
        "raw_value": raw_value,
        "parsed_value": raw_value if numeric else None,
        "unit": unit,
        "normalized_value": normalized_value,
        "normalized_unit": normalized_unit,
        "classification": "user_input",
        "verification_status": "user_supplied",
        "status": status,
        "alternatives": alternatives or [],
        "confidence": 0.95,
        "extraction_method": "integration-test interpretation fixture",
        "source": {"worksheet": "Feed conditions", "cell": cell},
        "source_reference": f"Feed conditions!{cell}",
        "basis": basis,
        "entity": {"stream_name": scope},
        "assumptions": [],
    }


def _persist_interpreted_dataset(
    session_factory,
    project_id: str,
    owner_id: UUID,
    filename: str,
    fields: list[dict[str, Any]],
) -> Dataset:
    content_hash = hashlib.sha256(
        json.dumps(fields, sort_keys=True).encode("utf-8")
    ).hexdigest()
    dataset = Dataset(
        project_id=UUID(project_id),
        owner_id=owner_id,
        original_filename=filename,
        storage_filename=f"{uuid4().hex}.csv",
        file_format="csv",
        file_size=1,
        content_sha256=content_hash,
        row_count=max(len(fields), 1),
        column_count=1,
        validation_status="structurally_valid",
        structure={
            "engineering_interpretation": {
                "status": "interpreted",
                "worksheet_names": ["Feed conditions"],
                "parameters": fields,
                "missing_required_inputs": [],
                "warnings": [],
            }
        },
    )
    with session_factory() as session:
        session.add(dataset)
        session.commit()
        session.refresh(dataset)
        return dataset


def test_industry_registry_and_source_gas_stream_scenario_workflow(process_context):
    client, _, _ = process_context
    csrf = _register(client, "process-owner@example.com")
    project_id = _create_project(client, csrf, "Process workflow test project")

    industries = client.get("/api/process/industries")
    assert industries.status_code == 200
    assert [item["code"] for item in industries.json()] == [
        "steel",
        "cement",
        "natural_gas",
        "coal_power",
        "refinery_petrochemical",
        "chemical_industry",
        "other_custom",
    ]

    source_response = client.post(
        f"/api/process/projects/{project_id}/sources",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic test source",
            "source_category": "Synthetic test category",
            "location": None,
            "operator": None,
            "metadata_values": {},
            "data_classification": "user_input",
            "verification_status": "user_supplied",
            "source_reference": None,
        },
    )
    assert source_response.status_code == 201, source_response.text
    source_id = source_response.json()["id"]

    stream_response = client.post(
        f"/api/process/projects/{project_id}/gas-streams",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "source_id": source_id,
            "name": "Synthetic test gas stream",
            "composition_basis": "dry",
            "components": [
                {
                    "component_code": "co2",
                    "value": "12.50",
                    "unit": "mol%",
                    "unit_source": "Explicit synthetic test unit",
                    "data_classification": "user_input",
                    "verification_status": "user_supplied",
                }
            ],
            "conditions": {
                "total_pressure": {
                    "value": "2",
                    "unit": "bar",
                    "verification_status": "user_supplied",
                },
                "co2_partial_pressure": {
                    "value": "3",
                    "unit": "bar",
                    "verification_status": "user_supplied",
                },
                "wet_dry_basis": "dry",
            },
            "data_classification": "user_input",
            "verification_status": "user_supplied",
        },
    )
    assert stream_response.status_code == 201, stream_response.text
    stream = stream_response.json()
    assert stream["components"][0]["value"] == "12.50"
    assert stream["components"][0]["unit"] == "mol%"
    assert stream["components"][0]["unit_source"] == "Explicit synthetic test unit"
    assert any("partial pressure exceeds total pressure" in warning for warning in stream["validation_warnings"])
    assert any("Missing gas composition value: N2." in warning for warning in stream["validation_warnings"])

    scenario_response = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Incomplete synthetic test scenario",
            "industry_code": "steel",
            "source_id": source_id,
            "gas_stream_id": stream["id"],
            "technology_code": BUILTIN_TECHNOLOGY,
            "operating_overrides": {},
            "notes": "Synthetic test record only.",
        },
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario = scenario_response.json()
    assert scenario["status"] == "draft"
    assert scenario["validation_report"]["completeness"] == "incomplete"
    assert "process_configuration" in scenario["validation_report"]["missing_inputs"]
    assert "material_record" in scenario["validation_report"]["missing_inputs"]
    assert "No mass/energy balance" in scenario["validation_report"]["warnings"][0]


def test_process_records_and_scenarios_are_project_owner_scoped(process_context):
    client, _, _ = process_context
    owner_csrf = _register(client, "process-owner-a@example.com")
    owner_project = _create_project(client, owner_csrf, "Owner A project")
    source = client.post(
        f"/api/process/projects/{owner_project}/sources",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "industry_code": "cement",
            "name": "Owner A synthetic source",
            "source_category": "Test-only category",
            "metadata_values": {},
        },
    )
    assert source.status_code == 201

    owner_b_csrf = _register(client, "process-owner-b@example.com")
    owner_b_project = _create_project(client, owner_b_csrf, "Owner B project")
    assert client.get(
        f"/api/process/projects/{owner_b_project}/sources"
    ).json() == []
    cross_owner = client.post(
        f"/api/process/projects/{owner_b_project}/scenarios",
        headers={"X-CSRF-Token": owner_b_csrf},
        json={
            "name": "Cross-owner test",
            "industry_code": "cement",
            "source_id": source.json()["id"],
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert cross_owner.status_code == 404


def test_gas_stream_rejects_non_numeric_values_missing_units_and_self_verification(
    process_context,
):
    client, _, _ = process_context
    csrf = _register(client, "process-validation@example.com")
    project_id = _create_project(client, csrf, "Validation test project")
    url = f"/api/process/projects/{project_id}/gas-streams"

    invalid_value = client.post(
        url,
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic invalid test stream",
            "components": [
                {
                    "component_code": "co2",
                    "value": "not-a-number",
                    "unit": "mol%",
                }
            ],
        },
    )
    assert invalid_value.status_code == 422

    missing_unit = client.post(
        url,
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic missing-unit test stream",
            "components": [
                {
                    "component_code": "co2",
                    "value": "0.12",
                    "unit": None,
                }
            ],
        },
    )
    assert missing_unit.status_code == 422

    self_verified = client.post(
        url,
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic unreviewed stream",
            "verification_status": "verified",
        },
    )
    assert self_verified.status_code == 422


def test_process_configuration_requires_original_units_for_stated_conditions(
    process_context,
):
    client, _, _ = process_context
    csrf = _register(client, "process-configuration@example.com")
    project_id = _create_project(client, csrf, "Configuration validation test")
    url = f"/api/process/projects/{project_id}/configurations"
    payload: dict[str, Any] = {
        "technology_code": BUILTIN_TECHNOLOGY,
        "name": "Synthetic test configuration",
        "cycle_metadata": {"test_only": True},
        "operating_conditions": {
            "cycle_time": {
                "value": "5",
                "verification_status": "user_supplied",
            }
        },
    }
    missing_unit = client.post(
        url,
        headers={"X-CSRF-Token": csrf},
        json=payload,
    )
    assert missing_unit.status_code == 422

    payload["operating_conditions"]["cycle_time"].update(
        {
            "unit": "test-only unit",
            "unit_source": "Synthetic test metadata",
        }
    )
    created = client.post(
        url,
        headers={"X-CSRF-Token": csrf},
        json=payload,
    )
    assert created.status_code == 201, created.text
    assert created.json()["operating_conditions"]["cycle_time"]["unit"] == "test-only unit"
    assert created.json()["operating_conditions"]["cycle_time"]["unit_source"] == "Synthetic test metadata"


def test_dataset_row_import_preserves_original_hash_and_explicit_mapping(process_context):
    client, session_factory, settings = process_context
    csrf = _register(client, "process-import@example.com")
    project_id = _create_project(client, csrf, "Dataset import test project")
    contents = b"co2,n2\n12.50,76.25\n"
    upload = client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("synthetic-gas-test.csv", contents, "text/csv")},
    )
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["id"]

    processing = client.post(
        f"/api/projects/{project_id}/datasets/{dataset_id}/processing-versions",
        headers={"X-CSRF-Token": csrf},
        json={
            "mappings": [
                {
                    "source_column_index": index,
                    "source_column_name": name,
                    "meaning_label": f"Synthetic test mapping for {name}",
                    "role": "condition",
                    "expected_type": "numeric",
                    "data_classification": "user_input",
                    "unit": "mol%",
                    "unit_source": "Explicit synthetic test unit",
                    "source_reference": "Synthetic test file",
                }
                for index, name in enumerate(("co2", "n2"))
            ]
        },
    )
    assert processing.status_code == 201, processing.text
    processed_id = processing.json()["id"]

    imported = client.post(
        f"/api/process/projects/{project_id}/gas-streams/from-dataset",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "processed_dataset_id": processed_id,
            "source_row_number": 2,
            "name": "Synthetic imported stream",
            "composition_basis": "dry",
            "component_columns": {"co2": 0, "n2": 1},
            "component_units": {"co2": "mol%", "n2": "mol%"},
        },
    )
    assert imported.status_code == 201, imported.text
    stream = imported.json()
    assert stream["components"][0]["value"] == "12.50"
    assert stream["components"][1]["value"] == "76.25"
    assert stream["source_dataset_id"] == dataset_id
    assert stream["processed_dataset_id"] == processed_id
    assert stream["source_row_number"] == 2
    assert stream["source_sha256"] == hashlib.sha256(contents).hexdigest()

    with session_factory() as session:
        dataset = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset_id)))
        assert dataset is not None
        original_path = settings.dataset_storage_dir / dataset.storage_filename
        assert original_path.read_bytes() == contents
        user = session.scalar(select(User).where(User.email == "process-import@example.com"))
        assert user is not None
        technology = session.get(CaptureTechnologyRegistry, BUILTIN_TECHNOLOGY)
        assert technology is not None and technology.is_builtin


def test_only_reviewer_can_verify_reference_parameter_with_source_evidence(process_context):
    client, session_factory, _ = process_context
    csrf = _register(client, "process-literature-review@example.com")
    project_id = _create_project(client, csrf, "Literature review test project")
    case = client.post(
        f"/api/process/projects/{project_id}/reference-cases",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic test-only literature case",
            "doi": "10.0000/test-only",
            "full_citation": "Synthetic test-only citation; not a real source.",
            "parameters": [
                {
                    "parameter_name": "Synthetic test parameter",
                    "value": "12.5",
                    "unit": "mol%",
                    "unit_source": "Synthetic test-only source.",
                    "parameter_definition": "Synthetic test-only definition.",
                    "basis": "Synthetic test-only basis.",
                    "page": "1",
                    "experimental_conditions": {"test_only": True},
                    "data_classification": "literature_data",
                    "verification_status": "unverified",
                }
            ],
            "experimental_conditions": {"test_only": True},
        },
    )
    assert case.status_code == 201, case.text
    case_id = case.json()["id"]
    assert case.json()["verification_status"] == "unverified"

    denied = client.post(
        f"/api/process/reference-cases/{case_id}/verification",
        headers={"X-CSRF-Token": csrf},
        json={
            "parameter_index": 0,
            "verification_status": "verified",
            "note": "Test reviewer note.",
        },
    )
    assert denied.status_code == 403

    with session_factory() as session:
        user = session.scalar(
            select(User).where(User.email == "process-literature-review@example.com")
        )
        assert user is not None
        user.is_scientific_reviewer = True
        session.commit()

    reviewed = client.post(
        f"/api/process/reference-cases/{case_id}/verification",
        headers={"X-CSRF-Token": csrf},
        json={
            "parameter_index": 0,
            "verification_status": "verified",
            "note": "Synthetic test-only reviewer action after checking test fixture evidence.",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["verification_status"] == "verified"
    assert reviewed.json()["parameters"][0]["verification_status"] == "verified"

    incomplete = client.post(
        f"/api/process/projects/{project_id}/reference-cases",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic incomplete reference",
            "parameters": [
                {
                    "parameter_name": "Synthetic incomplete parameter",
                    "value": "value",
                    "unit": "unit",
                    "data_classification": "literature_data",
                    "verification_status": "unverified",
                }
            ],
        },
    )
    assert incomplete.status_code == 201
    incomplete_id = incomplete.json()["id"]
    refused = client.post(
        f"/api/process/reference-cases/{incomplete_id}/verification",
        headers={"X-CSRF-Token": csrf},
        json={
            "parameter_index": 0,
            "verification_status": "verified",
            "note": "Synthetic test-only reviewer action.",
        },
    )
    assert refused.status_code == 422


def test_engineering_calculation_run_is_owner_scoped_and_reproducible(process_context):
    client, _, _ = process_context
    owner_csrf = _register(client, "engineering-owner@example.com")
    owner_project = _create_project(client, owner_csrf, "Engineering test project")

    stream_response = client.post(
        f"/api/process/projects/{owner_project}/gas-streams",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "industry_code": "steel",
            "source_id": None,
            "name": "Synthetic mass-balance stream",
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "0.20", "unit": "kg/kg",
                 "data_classification": "user_input", "verification_status": "user_supplied"},
                {"component_code": "n2", "value": "60", "unit": "wt%",
                 "data_classification": "user_input", "verification_status": "user_supplied"},
                {"component_code": "o2", "value": "0.20", "unit": "mass fraction",
                 "data_classification": "user_input", "verification_status": "user_supplied"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "3600", "unit": "kg/h",
                                  "data_classification": "user_input",
                                  "verification_status": "user_supplied"},
                "wet_dry_basis": "dry",
            },
            "data_classification": "user_input",
            "verification_status": "user_supplied",
        },
    )
    assert stream_response.status_code == 201, stream_response.text

    scenario_response = client.post(
        f"/api/process/projects/{owner_project}/scenarios",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "name": "Synthetic mass-balance scenario",
            "industry_code": "steel",
            "source_id": None,
            "gas_stream_id": stream_response.json()["id"],
            "literature_case_id": None,
            "technology_code": BUILTIN_TECHNOLOGY,
            "configuration_id": None,
            "material_id": None,
            "operating_overrides": {},
            "notes": "Software test only.",
        },
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario_id = scenario_response.json()["id"]

    first = client.post(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": owner_csrf},
        json={"calculation_type": "mass_balance"},
    )
    assert first.status_code == 201, first.text
    first_run = first.json()
    assert first_run["status"] == "ready"
    assert first_run["results"]["component_fraction_sum"] == "1"
    assert len(first_run["input_hash"]) == 64

    second = client.post(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": owner_csrf},
        json={"calculation_type": "mass_balance"},
    )
    assert second.status_code == 201
    assert second.json()["input_hash"] == first_run["input_hash"]

    industrial = client.post(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": owner_csrf},
        json={"calculation_type": "industrial_case"},
    )
    assert industrial.status_code == 201, industrial.text
    industrial_run = industrial.json()
    assert industrial_run["status"] == "blocked"
    assert industrial_run["calculation_type"] == "industrial_case"
    assert industrial_run["calculation_version"] == "cement-benchmark-1.0"
    assert industrial_run["results"]["case_id"] == "PROJECT_CEMENT_SCENARIO"
    assert industrial_run["results"]["calculations"] == {}
    assert "imported_workbook_inputs" in industrial_run["missing_inputs"]
    repeated_industrial = client.post(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": owner_csrf},
        json={"calculation_type": "industrial_case"},
    )
    assert repeated_industrial.status_code == 201
    assert repeated_industrial.json()["input_hash"] == industrial_run["input_hash"]

    other_csrf = _register(client, "engineering-other@example.com")
    other_project = _create_project(client, other_csrf, "Other engineering project")
    denied = client.post(
        f"/api/process/projects/{other_project}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": other_csrf},
        json={"calculation_type": "mass_balance"},
    )
    assert denied.status_code == 404


def test_scenario_comparison_keeps_missing_cement_inputs_blocked(
    process_context,
):
    client, _, _ = process_context
    csrf = _register(client, "cement-comparison-owner@example.com")
    project_id = _create_project(client, csrf, "Cement comparison project")
    scenarios = {}
    runs = {}

    for name in ("Cement baseline", "Cement alternative"):
        created = client.post(
            f"/api/process/projects/{project_id}/scenarios",
            headers={"X-CSRF-Token": csrf},
            json={
                "name": name,
                "industry_code": "cement",
                "technology_code": BUILTIN_TECHNOLOGY,
            },
        )
        assert created.status_code == 201, created.text
        scenario_id = created.json()["id"]
        scenarios[name] = scenario_id

        run = client.post(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
            headers={"X-CSRF-Token": csrf},
            json={"calculation_type": "industrial_case"},
        )
        assert run.status_code == 201, run.text
        assert run.json()["status"] == "blocked"
        assert "imported_workbook_inputs" in run.json()["missing_inputs"]
        runs[scenario_id] = run.json()

    response = client.post(
        f"/api/process/projects/{project_id}/scenarios/compare",
        headers={"X-CSRF-Token": csrf},
        json={"scenario_ids": list(scenarios.values())},
    )
    assert response.status_code == 200, response.text
    assert response.json()["recommendation"]["status"] == "unavailable"
    assert response.json()["recommendation"]["required_data"]
    benchmark_row = next(
        row for row in response.json()["comparison"]
        if row["calculation_type"] == "industrial_case"
    )
    assert benchmark_row["compatibility"] == "compatible"
    assert benchmark_row["calculation_versions"] == ["cement-benchmark-1.0"]

    for scenario_id in scenarios.values():
        persisted = benchmark_row["scenarios"][scenario_id]
        assert persisted["status"] == "blocked"
        assert persisted["run_id"] == str(runs[scenario_id]["id"])
        assert persisted["results"] == runs[scenario_id]["results"]
        assert persisted["results"]["case_id"] == "PROJECT_CEMENT_SCENARIO"
        assert persisted["results"]["calculations"] == {}


def test_scenario_reference_state_is_persisted_and_used_by_molar_calculation(process_context):
    client, _, _ = process_context
    csrf = _register(client, "normal-flow-owner@example.com")
    project_id = _create_project(client, csrf, "Normal-flow basis test")
    stream_response = client.post(
        f"/api/process/projects/{project_id}/gas-streams",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "cement",
            "source_id": None,
            "name": "Explicit normal-volume stream",
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "vol%"},
                {"component_code": "n2", "value": "80", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {
                    "value": "100000",
                    "unit": "Nm3/hour",
                    "data_classification": "user_input",
                    "verification_status": "user_supplied",
                },
                "wet_dry_basis": "dry",
            },
            "data_classification": "user_input",
            "verification_status": "user_supplied",
        },
    )
    assert stream_response.status_code == 201, stream_response.text
    scenario_response = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Reference-state scenario",
            "industry_code": "cement",
            "source_id": None,
            "gas_stream_id": stream_response.json()["id"],
            "literature_case_id": None,
            "technology_code": BUILTIN_TECHNOLOGY,
            "configuration_id": None,
            "material_id": None,
            "operating_overrides": {
                "co2_capture_fraction": {
                    "value": "0.9",
                    "unit": "fraction",
                    "data_classification": "user_input",
                    "verification_status": "user_supplied",
                },
            },
        },
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario_id = scenario_response.json()["id"]

    reference_state = {
        "flow_reference_temperature": {
            "value": "0",
            "unit": "°C",
            "source_reference": "Explicit design-basis selection",
            "data_classification": "engineering_assumption",
        },
        "flow_reference_pressure": {
            "value": "1.01325",
            "unit": "bar(a)",
            "source_reference": "Explicit design-basis selection",
            "data_classification": "engineering_assumption",
        },
    }
    saved = client.patch(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Reference-state scenario",
            "analysis_inputs": reference_state,
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["input_snapshot"]["analysis_inputs"] == reference_state

    balance = client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": csrf},
        json={"calculation_type": "molar_balance"},
    )
    assert balance.status_code == 201, balance.text
    assert balance.json()["status"] == "ready"
    assert balance.json()["results"]["normal_volume_conversion"]["reference_state"][
        "flow_reference_pressure"
    ]["converted_value"] == "101325"

    capture = client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": csrf},
        json={"calculation_type": "co2_capture"},
    )
    assert capture.status_code == 201, capture.text
    assert capture.json()["status"] == "ready"
    assert capture.json()["results"]["capture_fraction"] == "0.9"
    assert capture.json()["results"]["flow_basis"] == "molar"
    assert float(capture.json()["results"]["captured_co2_mass_flow_kg_s"]) > 0


def test_scenario_drafts_support_descriptions_and_reject_unsafe_or_cross_owner_deletion(process_context):
    client, session_factory, _ = process_context
    owner_email = "scenario-owner@example.com"
    owner_csrf = _register(client, owner_email)
    owner_project = _create_project(client, owner_csrf, "Scenario draft project")
    created = client.post(
        f"/api/process/projects/{owner_project}/scenarios",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "name": "Baseline draft",
            "industry_code": "other_custom",
            "technology_code": BUILTIN_TECHNOLOGY,
            "source_id": None,
            "gas_stream_id": None,
            "literature_case_id": None,
            "configuration_id": None,
            "material_id": None,
            "operating_overrides": {},
            "notes": "Initial description",
        },
    )
    assert created.status_code == 201, created.text
    scenario_id = created.json()["id"]
    assert created.json()["validation_report"]["completeness"] == "incomplete"
    assert created.json()["input_snapshot"]["notes"] == "Initial description"
    listed = client.get(f"/api/process/projects/{owner_project}/scenarios")
    assert listed.status_code == 200
    assert [scenario["id"] for scenario in listed.json()] == [scenario_id]

    safe_draft = client.post(
        f"/api/process/projects/{owner_project}/scenarios",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "name": "Safe to delete",
            "industry_code": "other_custom",
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert safe_draft.status_code == 201
    safe_delete = client.delete(
        f"/api/process/projects/{owner_project}/scenarios/{safe_draft.json()['id']}",
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert safe_delete.status_code == 204

    updated = client.patch(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}",
        headers={"X-CSRF-Token": owner_csrf},
        json={"name": "Revised draft", "notes": "Updated description"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Revised draft"
    assert updated.json()["input_snapshot"]["notes"] == "Updated description"

    cleared = client.patch(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}",
        headers={"X-CSRF-Token": owner_csrf},
        json={"name": "Revised draft", "notes": None},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["input_snapshot"]["notes"] is None

    duplicate = client.post(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}/duplicate",
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()["name"] == "Revised draft - Copy"
    assert duplicate.json()["input_snapshot"]["notes"] is None

    owner_id = UUID(client.get("/api/auth/me").json()["id"])
    with session_factory() as session:
        session.add(
            CalculationRun(
                project_id=UUID(owner_project),
                owner_id=owner_id,
                scenario_id=UUID(scenario_id),
                calculation_type="process_basis",
                status="blocked",
                calculation_version="test-v1",
                input_hash="a" * 64,
                input_snapshot={},
                method={},
                assumptions=[],
                sources=[],
                warnings=[],
                missing_inputs=[],
                results={},
            )
        )
        session.commit()

    unsafe_delete = client.delete(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}",
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert unsafe_delete.status_code == 409
    assert client.get(
        f"/api/process/projects/{owner_project}/scenarios/{scenario_id}"
    ).status_code == 200

    other_csrf = _register(client, "scenario-other@example.com")
    other_project = _create_project(client, other_csrf, "Other scenario project")
    foreign_path = (
        f"/api/process/projects/{other_project}/scenarios/{scenario_id}"
    )
    assert client.get(foreign_path).status_code == 404
    assert client.delete(
        foreign_path,
        headers={"X-CSRF-Token": other_csrf},
    ).status_code == 404


def test_master_prompt_3_calculation_runs_remain_owner_scoped_and_blocked_when_insufficient(process_context):
    client, _, _ = process_context
    csrf = _register(client, "master3-owner@example.com")
    project_id = _create_project(client, csrf, "Master Prompt 3 project")
    stream = client.post(
        f"/api/process/projects/{project_id}/gas-streams",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "source_id": None,
            "name": "Synthetic MP3 stream",
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "0.20", "unit": "kg/kg",
                 "data_classification": "user_input", "verification_status": "user_supplied"},
                {"component_code": "n2", "value": "80", "unit": "wt%",
                 "data_classification": "user_input", "verification_status": "user_supplied"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "3600", "unit": "kg/h",
                                  "data_classification": "user_input",
                                  "verification_status": "user_supplied"},
            },
            "data_classification": "user_input",
            "verification_status": "user_supplied",
        },
    )
    assert stream.status_code == 201
    scenario = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Synthetic MP3 scenario",
            "industry_code": "steel",
            "source_id": None,
            "gas_stream_id": stream.json()["id"],
            "literature_case_id": None,
            "technology_code": BUILTIN_TECHNOLOGY,
            "configuration_id": None,
            "material_id": None,
            "operating_overrides": {},
            "notes": "Software test only.",
        },
    )
    assert scenario.status_code == 201
    run = client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario.json()['id']}/calculations",
        headers={"X-CSRF-Token": csrf},
        json={
            "calculation_type": "capture_optimization",
            "analysis_inputs": {"objective": "not validated"},
        },
    )
    assert run.status_code == 201
    assert run.json()["status"] == "blocked"
    assert "optimization.validated_process_model" in run.json()["missing_inputs"]

    comparison = client.post(
        f"/api/process/projects/{project_id}/scenarios/compare",
        headers={"X-CSRF-Token": csrf},
        json={"scenario_ids": [scenario.json()["id"]]},
    )
    assert comparison.status_code == 200
    assert comparison.json()["ranking"] == []
    assert "No optimal" in " ".join(comparison.json()["limitations"])

    for export_format in ("csv", "xlsx", "pdf"):
        exported = client.get(
            f"/api/reports/projects/{project_id}/scenarios/{scenario.json()['id']}/export",
            params={"format": export_format},
        )
        assert exported.status_code == 200, exported.text
        assert len(exported.content) > 100
        if export_format == "pdf":
            assert exported.content.startswith(b"%PDF")


def test_acquisition_template_import_preserves_evidence_and_starts_unverified(process_context):
    client, _, _ = process_context
    csrf = _register(client, "acquisition-import@example.com")
    project_id = _create_project(client, csrf, "Acquisition import test")
    csv_text = (
        Path(__file__).resolve().parents[2]
        / "templates"
        / "sorbent_properties.csv"
    ).read_text(encoding="utf-8-sig")
    response = client.post(
        f"/api/process/projects/{project_id}/acquisition/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "sorbent_properties.csv",
            "csv_text": csv_text,
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["template_name"] == "sorbent_properties.csv"
    assert payload["validated_row_count"] == 5
    assert payload["imported_record_count"] == 3

    cases = client.get(
        f"/api/process/projects/{project_id}/reference-cases",
        headers={"X-CSRF-Token": csrf},
    )
    assert cases.status_code == 200
    assert len(cases.json()) == 3
    for case in cases.json():
        assert case["verification_status"] == "unverified"
        assert case["experimental_conditions"]["acquisition_verification_status"] == "Verified"


def test_acquisition_import_rejects_malformed_csv_and_does_not_import_economic_values(process_context):
    client, _, _ = process_context
    csrf = _register(client, "acquisition-validation@example.com")
    project_id = _create_project(client, csrf, "Acquisition validation project")

    malformed = client.post(
        f"/api/process/projects/{project_id}/acquisition/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "sorbent_properties.csv",
            "csv_text": "wrong,header\nvalue,extra",
        },
    )
    assert malformed.status_code == 422

    economic_csv = (
        Path(__file__).resolve().parents[2]
        / "templates"
        / "economic_inputs.csv"
    ).read_text(encoding="utf-8-sig")
    economics = client.post(
        f"/api/process/projects/{project_id}/acquisition/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "economic_inputs.csv",
            "csv_text": economic_csv,
        },
    )
    assert economics.status_code == 201
    assert economics.json()["imported_record_count"] == 0
    assert "Economic" in economics.json()["unimported_reason"]


def test_optimization_api_requires_reviewer_and_trusted_basis(process_context):
    client, session_factory, _ = process_context
    csrf = _register(client, "optimization-normal@example.com")
    project_id = _create_project(client, csrf, "Optimization authorization test")
    scenario = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Optimization scenario",
            "industry_code": "cement",
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert scenario.status_code == 201
    request = {
        "scenario_id": scenario.json()["id"],
        "objective": "maximize_co2_capture",
        "decision_variables": {
            "co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25},
        },
        "constraints": [],
        "scientific_approval": {"validated_process_model": True},
    }
    normal = client.post(
        f"/api/mp8/projects/{project_id}/optimizations",
        headers={"X-CSRF-Token": csrf},
        json=request,
    )
    assert normal.status_code == 403

    email = "optimization-reviewer@example.com"
    reviewer_csrf = _register(client, email)
    reviewer_project = _create_project(client, reviewer_csrf, "Reviewer optimization project")
    reviewer_scenario = client.post(
        f"/api/process/projects/{reviewer_project}/scenarios",
        headers={"X-CSRF-Token": reviewer_csrf},
        json={
            "name": "Reviewer optimization scenario",
            "industry_code": "cement",
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert reviewer_scenario.status_code == 201
    owner_id = UUID(client.get("/api/auth/me").json()["id"])
    with session_factory() as session:
        reviewer = session.scalar(select(User).where(User.id == owner_id))
        reviewer.is_scientific_reviewer = True
        session.commit()

    blocked = client.post(
        f"/api/mp8/projects/{reviewer_project}/optimizations",
        headers={"X-CSRF-Token": reviewer_csrf},
        json={
            **request,
            "scenario_id": reviewer_scenario.json()["id"],
        },
    )
    assert blocked.status_code == 201
    assert blocked.json()["status"] == "blocked"
    assert "trusted_scientific_approval" in blocked.json()["missing_inputs"]


def test_visualization_snapshot_is_owned_and_persisted_only(process_context):
    client, _, _ = process_context
    owner_csrf = _register(client, "visualization-owner@example.com")
    project_id = _create_project(client, owner_csrf, "Visualization project")
    scenario = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "name": "Visualization scenario",
            "industry_code": "cement",
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert scenario.status_code == 201
    scenario_id = scenario.json()["id"]

    snapshot = client.get(
        f"/api/visualization/projects/{project_id}/scenarios/{scenario_id}"
    )
    assert snapshot.status_code == 200
    payload = snapshot.json()
    assert payload["project_id"] == project_id
    assert payload["scenario"]["id"] == scenario_id
    assert payload["engineering"] == []
    assert payload["adsorbents"] == []
    assert payload["optimization"] == []
    assert payload["tea"] == []
    assert payload["carbon"] == []
    assert payload["ml"]["training_runs"] == []

    other_csrf = _register(client, "visualization-other@example.com")
    other_project = _create_project(client, other_csrf, "Other visualization project")
    assert client.get(
        f"/api/visualization/projects/{other_project}/scenarios/{scenario_id}"
    ).status_code == 404


def test_email_report_attaches_existing_pdf_and_xlsx_and_enforces_test_mode(
    process_context, monkeypatch
):
    client, _, settings = process_context
    owner_csrf = _register(client, "report-email-owner@example.com")
    project_id = _create_project(client, owner_csrf, "Email report project")
    scenario = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": owner_csrf},
        json={
            "name": "Email report scenario",
            "industry_code": "cement",
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert scenario.status_code == 201, scenario.text
    scenario_id = scenario.json()["id"]
    endpoint = (
        f"/api/reports/projects/{project_id}/scenarios/{scenario_id}/email"
    )
    headers = {"X-CSRF-Token": owner_csrf}

    settings.resend_api_key = None
    unconfigured = client.post(
        endpoint, headers=headers, json={"recipient_email": "delivered@resend.dev"}
    )
    assert unconfigured.status_code == 503

    settings.resend_api_key = SecretStr("test-resend-key")
    sent = []

    def fake_send(**kwargs):
        sent.append(kwargs)
        return "resend-email-id"

    monkeypatch.setattr("backend.app.api.reports.send_report_email", fake_send)
    response = client.post(
        endpoint, headers=headers, json={"recipient_email": "delivered@resend.dev"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["message"] == "Reports sent to delivered@resend.dev."
    assert len(sent) == 1
    assert sent[0]["api_key"] == "test-resend-key"
    assert sent[0]["recipient"] == "delivered@resend.dev"
    assert sent[0]["pdf_content"].startswith(b"%PDF")
    assert sent[0]["xlsx_content"].startswith(b"PK")

    rejected = client.post(
        endpoint, headers=headers, json={"recipient_email": "real@example.com"}
    )
    assert rejected.status_code == 422
    assert len(sent) == 1
    unknown_test_inbox = client.post(
        endpoint, headers=headers, json={"recipient_email": "unknown@resend.dev"}
    )
    assert unknown_test_inbox.status_code == 422
    assert len(sent) == 1

    other_csrf = _register(client, "report-email-other@example.com")
    unauthorized = client.post(
        endpoint,
        headers={"X-CSRF-Token": other_csrf},
        json={"recipient_email": "delivered@resend.dev"},
    )
    assert unauthorized.status_code == 404
    assert len(sent) == 1


def test_resend_email_payload_contains_both_base64_report_attachments(monkeypatch):
    from backend.app.services import report_email

    captured = {}
    response = MagicMock()
    response.__enter__.return_value = response
    response.read.return_value = b'{"id":"resend-email-id"}'

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return response

    monkeypatch.setattr(report_email.urllib.request, "urlopen", fake_urlopen)
    email_id = report_email.send_report_email(
        api_key="test-resend-key",
        recipient="delivered@resend.dev",
        subject="CARBONWISE test report",
        pdf_content=b"%PDF test",
        xlsx_content=b"PK test",
    )

    request = captured["request"]
    payload = json.loads(request.data)
    assert email_id == "resend-email-id"
    assert captured["timeout"] == 20
    assert request.full_url == "https://api.resend.com/emails"
    assert request.get_header("Authorization") == "Bearer test-resend-key"
    assert payload["to"] == ["delivered@resend.dev"]
    assert [item["filename"] for item in payload["attachments"]] == [
        "carbonwise-calculation-report.pdf",
        "carbonwise-calculation-report.xlsx",
    ]
    assert base64.b64decode(payload["attachments"][0]["content"]) == b"%PDF test"
    assert base64.b64decode(payload["attachments"][1]["content"]) == b"PK test"


def test_reference_screening_generates_idempotent_project_scenarios_and_runs(process_context):
    client, session_factory, _ = process_context
    csrf = _register(client, "screening-owner@example.com")
    project_id = _create_project(client, csrf, "Technology screening project")
    source_response = client.post(
        f"/api/process/projects/{project_id}/sources",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "cement",
            "name": "Cement kiln flue gas",
            "source_category": "Post-combustion flue gas",
            "metadata_values": {},
            "data_classification": "user_input",
            "verification_status": "user_supplied",
        },
    )
    assert source_response.status_code == 201, source_response.text
    stream_response = client.post(
        f"/api/process/projects/{project_id}/gas-streams",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "cement",
            "source_id": source_response.json()["id"],
            "name": "Cement kiln flue gas",
            "composition_basis": "dry",
            "components": [
                {
                    "component_code": "co2",
                    "value": "10",
                    "unit": "vol%",
                    "unit_source": "Synthetic regression input",
                    "data_classification": "user_input",
                    "verification_status": "user_supplied",
                }
            ],
            "conditions": {
                "wet_dry_basis": "dry",
                "gas_flow_rate": {
                    "value": "100",
                    "unit": "Nm3/s",
                    "unit_source": "Synthetic integration-test value",
                    "data_classification": "user_input",
                    "verification_status": "user_supplied",
                },
            },
            "data_classification": "user_input",
            "verification_status": "user_supplied",
        },
    )
    assert stream_response.status_code == 201, stream_response.text
    with session_factory() as session:
        owner = session.scalar(
            select(User).where(User.email == "screening-owner@example.com")
        )
        assert owner is not None
        screening_owner_id = owner.id
    project_dataset = _persist_interpreted_dataset(
        session_factory,
        project_id,
        screening_owner_id,
        "screening-plant-inputs.csv",
        [
            _engineering_field(
                "co2_mole_fraction", 10, "vol%", 0.1, "mol/mol", "B2",
                scope="Cement kiln flue gas",
            ),
            _engineering_field(
                "nitrogen_mole_fraction", 90, "vol%", 0.9, "mol/mol", "B3",
                scope="Cement kiln flue gas",
            ),
            _engineering_field(
                "composition_basis", "dry", None, None, None, "B4",
                scope="Cement kiln flue gas",
            ),
        ],
    )
    base_scenario_response = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Imported workbook base case",
            "industry_code": "cement",
            "source_id": source_response.json()["id"],
            "gas_stream_id": stream_response.json()["id"],
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert base_scenario_response.status_code == 201, base_scenario_response.text
    base_scenario_id = base_scenario_response.json()["id"]
    with session_factory() as session:
        base_scenario = session.get(ProcessScenario, UUID(base_scenario_id))
        assert base_scenario is not None
        base_snapshot = dict(base_scenario.input_snapshot)
        base_snapshot["imported_workbook_inputs"] = {
            "content_sha256": "project-workbook-hash",
            "phase3_defaults": {"tea": {"currency": "USD"}},
        }
        base_scenario.input_snapshot = base_snapshot
        session.commit()

    reference_columns = [
        "Technology / Solvent",
        "Capture Type",
        "Feed CO2 Conc. / Basis",
        "Capture Efficiency (%)",
        "CO2 Product Purity (%)",
        "Regeneration / Energy Penalty",
        "Operating Temp (°C)",
        "Operating Pressure (bar)",
        "TRL",
        "Exact Reference & URL",
    ]
    source_rows = [
        (
            2,
            [
                "30 wt% MEA (Monoethanolamine)",
                "Post-Combustion Chemical Absorption",
                "Flue gas (~4 - 14 vol%)",
                90,
                99.5,
                "3.60 GJ_th/tCO2 (reboiler duty)",
                40,
                1.01,
                9,
                "DOE/NETL Cost & Performance Baseline Rev.4a (2022)",
            ],
        ),
        (
            5,
            [
                "Selexol (DEPG)",
                "Pre-Combustion Physical Absorption",
                "Syngas (IGCC)",
                90,
                99,
                None,
                None,
                None,
                9,
                "DOE/NETL IGCC Baseline Rev.4",
            ],
        ),
        (
            8,
            [
                "Polymeric Membranes (Polaris)",
                "Membrane Separation",
                "Flue Gas / Cement",
                None,
                None,
                None,
                None,
                None,
                7,
                "IEAGHG Report 2019-09",
            ],
        ),
        (
            9,
            [
                "Oxy-fuel combustion",
                "Oxy-fuel combustion",
                "Oxy-fuel combustion / process-integrated",
                None,
                None,
                None,
                None,
                None,
                7,
                "NETL oxy-combustion process description",
            ],
        ),
    ]
    with session_factory() as session:
        session.add_all(
            EngineeringReferenceRecord(
                source_filename="Technology_Reference_Data-v2.xlsx",
                workbook_sha256="a" * 64,
                reference_domain="technology",
                worksheet_name="Capture_Technologies",
                source_row_number=row_number,
                column_names=reference_columns,
                raw_values=values,
                search_text=" ".join(str(value) for value in values if value is not None),
                is_current=True,
                review_status="verified" if row_number == 2 else "unreviewed",
            )
            for row_number, values in source_rows
        )
        session.add(
            EngineeringReferenceRecord(
                source_filename="Technology_Reference_Data-v2.xlsx",
                workbook_sha256="a" * 64,
                reference_domain="technology",
                worksheet_name="Solvent_Properties",
                source_row_number=2,
                column_names=[
                    "Solvent System",
                    "Concentration (wt%)",
                    "Cyclic CO2 Loading (mol CO2/mol amine)",
                    "Heat of Absorption ΔH_abs (kJ/mol CO2)",
                    "Specific Heat Cp (kJ/kg·K)",
                    "Density at 40°C (kg/m3)",
                    "Viscosity at 40°C (mPa·s)",
                    "Max Reboiler Temp (°C)",
                    "Exact Reference & URL",
                ],
                raw_values=[
                    "MEA (Aqueous)",
                    30,
                    None,
                    -84.3,
                    None,
                    None,
                    None,
                    120,
                    "NIST WebBook / Kohl & Nielsen Gas Purification (5th Ed.)",
                ],
                search_text="MEA aqueous",
                is_current=True,
                review_status="verified",
            )
        )
        session.commit()

    screening = client.post(
        f"/api/process/projects/{project_id}/technology-screening/run?scenario_id={base_scenario_id}",
        headers={"X-CSRF-Token": csrf},
    )
    assert screening.status_code == 200, screening.text
    screening_run_id = screening.json()["screening_run_id"]
    assert screening.json()["scenario_id"] == base_scenario_id
    screened = {item["name"]: item for item in screening.json()["candidates"]}
    assert screened["30 wt% MEA (Monoethanolamine)"]["eligibility"] == "conditionally_eligible"
    assert screened["30 wt% MEA (Monoethanolamine)"]["feasibility_status"] == "conditionally_suitable"
    assert screened["30 wt% MEA (Monoethanolamine)"]["ranking"]["status"] == "not_ranked"
    assert screened["30 wt% MEA (Monoethanolamine)"]["material_selection"][
        "recommended_material"
    ] is None
    assert "Measured CO2 composition falls within the stated reference range." in screened[
        "30 wt% MEA (Monoethanolamine)"
    ]["reason"]
    out_of_scope = {
        item["name"]: item
        for item in screening.json()["out_of_scope_alternatives"]
    }
    assert "Selexol (DEPG)" not in screened
    assert out_of_scope["Selexol (DEPG)"]["comparison_scope"] == "outside_primary_retrofit_scope"
    assert out_of_scope["Selexol (DEPG)"]["eligibility"] == "unsuitable"
    assert screened["Polymeric Membranes (Polaris)"]["review_status"] == "unreviewed"
    assert screened["Polymeric Membranes (Polaris)"]["missing_information"]
    assert screened["30 wt% MEA (Monoethanolamine)"]["material_reference_candidates"][0]["name"] == "MEA (Aqueous)"
    assert len(screening.json()["major_retrofit_alternatives"]) == 1
    assert screening.json()["major_retrofit_alternatives"][0]["name"] == "Oxy-fuel combustion"

    persisted_screening = client.get(
        f"/api/process/projects/{project_id}/technology-screening?scenario_id={base_scenario_id}"
    )
    assert persisted_screening.status_code == 200
    assert persisted_screening.json()["screening_run_id"] == screening_run_id
    repeated_screening = client.post(
        f"/api/process/projects/{project_id}/technology-screening/run?scenario_id={base_scenario_id}",
        headers={"X-CSRF-Token": csrf},
    )
    assert repeated_screening.status_code == 200
    assert repeated_screening.json()["screening_run_id"] == screening_run_id

    endpoint = f"/api/process/projects/{project_id}/scenarios/generate"
    first = client.post(
        endpoint,
        headers={"X-CSRF-Token": csrf},
        json={"scenario_id": base_scenario_id},
    )
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["project_engineering_basis_revision"] == (
        first_body["created"][0]["scenario"]["input_snapshot"][
            "project_engineering_basis"
        ]["revision"]
    )
    assert first_body["created_count"] == 1
    assert first_body["existing_count"] == 0
    assert len(first_body["excluded"]) == 3
    assert all(
        entry["scenario"]["input_snapshot"]["automatic_assessment"]["reference_candidate"]["review_status"]
        == "verified"
        for entry in first_body["created"]
    )
    assert all(
        entry["scenario"]["input_snapshot"]["automatic_assessment"][
            "calculation_readiness"
        ]["status"] == "unsupported_model"
        for entry in first_body["created"]
    )
    assert any(
        entry["scenario"]["input_snapshot"]["automatic_assessment"]["material_reference_candidate"]
        is not None
        for entry in first_body["created"]
    )
    assert all(
        entry["scenario"]["input_snapshot"]["automatic_assessment"]
        ["project_workbook_provenance"]["content_sha256"] == "project-workbook-hash"
        for entry in first_body["created"]
    )
    assert all(
        "imported_workbook_inputs" not in entry["scenario"]["input_snapshot"]
        for entry in first_body["created"]
    )
    assert all(len(entry["evaluations"]) == 10 for entry in first_body["created"])
    for generated_entry in first_body["created"]:
        evaluation_by_type = {
            entry["calculation_type"]: entry
            for entry in generated_entry["evaluations"]
        }
        assert evaluation_by_type["co2_capture"]["status"] == "blocked"
        assert evaluation_by_type["phase3_tea"]["status"] == "blocked"

    scenarios = client.get(f"/api/process/projects/{project_id}/scenarios")
    assert scenarios.status_code == 200
    all_scenarios = scenarios.json()
    assert len(all_scenarios) == 2
    generated = [
        scenario
        for scenario in all_scenarios
        if "automatic_assessment" in scenario["input_snapshot"]
    ]
    assert len(generated) == 1
    for scenario in generated:
        calculation_runs = client.get(
            f"/api/process/projects/{project_id}/scenarios/{scenario['id']}/calculations"
        )
        assert calculation_runs.status_code == 200
        assert len(calculation_runs.json()) == 7
        assert all(run["input_snapshot"]["gas_stream"]["id"] == stream_response.json()["id"] for run in calculation_runs.json())
        capture_run = next(
            run for run in calculation_runs.json()
            if run["calculation_type"] == "co2_capture"
        )
        assert capture_run["input_snapshot"]["project_engineering_basis"]["datasets"][0][
            "dataset_id"
        ] == str(project_dataset.id)
        assert capture_run["input_snapshot"]["project_engineering_basis"][
            "resolved_inputs"
        ]
        assert capture_run["status"] == "blocked"
        assert capture_run["results"] == {}

    second = client.post(
        endpoint,
        headers={"X-CSRF-Token": csrf},
        json={"scenario_id": base_scenario_id},
    )
    assert second.status_code == 200, second.text
    assert second.json()["created_count"] == 0
    assert second.json()["existing_count"] == 1
    with session_factory() as session:
        assert len(session.scalars(select(ProcessScenario)).all()) == 2
        assert len(session.scalars(select(CalculationRun)).all()) == 7
        assert len(session.scalars(select(MP3EnergyRun)).all()) == 1
        assert len(session.scalars(select(MP3TEARun)).all()) == 1
        assert len(session.scalars(select(MP3CarbonRun)).all()) == 1

    unrelated_project_id = _create_project(client, csrf, "Unrelated project")
    unrelated_screening_run = client.post(
        f"/api/process/projects/{unrelated_project_id}/technology-screening/run",
        headers={"X-CSRF-Token": csrf},
    )
    assert unrelated_screening_run.status_code == 200
    unrelated_screening = client.get(
        f"/api/process/projects/{unrelated_project_id}/technology-screening"
    )
    assert unrelated_screening.status_code == 200
    assert unrelated_screening.json()["status"] == "partial"
    assert unrelated_screening.json()["gas_stream"] is None
    assert unrelated_screening.json()["project_engineering_basis"]["datasets"] == []
    assert unrelated_screening.json()["screening_run_id"] != screening_run_id
    with session_factory() as session:
        stored_screening = session.get(TechnologyScreeningRun, UUID(screening_run_id))
        assert stored_screening is not None
        assert stored_screening.project_id == UUID(project_id)
        assert not stored_screening.is_stale

        dataset = session.get(Dataset, project_dataset.id)
        assert dataset is not None
        structure = dict(dataset.structure)
        interpretation = dict(structure["engineering_interpretation"])
        fields = [dict(field) for field in interpretation["parameters"]]
        co2_field = next(field for field in fields if field["parameter"] == "co2_mole_fraction")
        co2_field["raw_value"] = 11
        co2_field["parsed_value"] = 11
        co2_field["normalized_value"] = 0.11
        interpretation["parameters"] = fields
        structure["engineering_interpretation"] = interpretation
        dataset.structure = structure
        dataset.content_sha256 = hashlib.sha256(
            json.dumps(fields, sort_keys=True).encode("utf-8")
        ).hexdigest()
        session.commit()

    updated_screening = client.post(
        f"/api/process/projects/{project_id}/technology-screening/run?scenario_id={base_scenario_id}",
        headers={"X-CSRF-Token": csrf},
    )
    assert updated_screening.status_code == 200
    assert updated_screening.json()["input_hash"] != screening.json()["input_hash"]
    with session_factory() as session:
        stale_screening = session.get(TechnologyScreeningRun, UUID(screening_run_id))
        assert stale_screening is not None
        assert stale_screening.is_stale
        assert stale_screening.stale_reason == "The project's engineering basis revision changed."
    unrelated_scenarios = client.get(
        f"/api/process/projects/{unrelated_project_id}/scenarios"
    )
    assert unrelated_scenarios.status_code == 200
    assert unrelated_scenarios.json() == []


def test_project_engineering_basis_drives_isolated_persisted_calculations(process_context):
    client, session_factory, _ = process_context
    csrf = _register(client, "basis-integration@example.com")
    project_id = _create_project(client, csrf, "Basis integration project")
    other_project_id = _create_project(client, csrf, "Isolated project")
    with session_factory() as session:
        owner = session.scalar(
            select(User).where(User.email == "basis-integration@example.com")
        )
        assert owner is not None
        owner_id = owner.id

    fields = [
        _engineering_field("co2_mole_fraction", 10, "mol%", 0.1, "mol/mol", "B2"),
        _engineering_field("nitrogen_mole_fraction", 90, "mol%", 0.9, "mol/mol", "B3"),
        _engineering_field(
            "gas_flow_rate", 10000, "Nm3/h", 10000 / 3600, "Nm3/s", "B4"
        ),
        _engineering_field(
            "flow_reference_temperature", 0, "°C", 273.15, "K", "B5"
        ),
        _engineering_field(
            "flow_reference_pressure",
            1.01325,
            "bar(a)",
            101325,
            "Pa",
            "B6",
            basis="absolute",
        ),
        _engineering_field("composition_basis", "dry", None, None, None, "B7"),
        _engineering_field(
            "operating_hours_per_year", 8000, "h/yr", 8000, "h/yr", "B8"
        ),
        _engineering_field("capture_target", 90, "%", 0.9, "fraction", "B9"),
        _engineering_field(
            "gas_temperature",
            None,
            "°C",
            None,
            None,
            "B10",
            status="ambiguous",
            alternatives=[
                {"value": 35, "unit": "°C"},
                {"value": 40, "unit": "°C"},
            ],
        ),
        _engineering_field(
            "annual_production", None, "t/yr", None, None, "B11", status="missing"
        ),
    ]
    dataset = _persist_interpreted_dataset(
        session_factory,
        project_id,
        owner_id,
        "plant-inputs.csv",
        fields,
    )

    stream_response = client.post(
        f"/api/process/projects/{project_id}/gas-streams",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "cement",
            "source_id": None,
            "name": "Feed gas",
            "composition_basis": "unknown",
            "components": [],
            "conditions": {},
        },
    )
    assert stream_response.status_code == 201, stream_response.text
    scenario_response = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Basis-driven scenario",
            "industry_code": "cement",
            "gas_stream_id": stream_response.json()["id"],
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario_id = scenario_response.json()["id"]

    basis_response = client.get(
        f"/api/projects/{project_id}/engineering-basis"
    )
    assert basis_response.status_code == 200, basis_response.text
    basis = basis_response.json()
    assert basis["project_id"] == project_id
    assert [item["dataset_id"] for item in basis["datasets"]] == [str(dataset.id)]
    assert next(
        group for group in basis["groups"] if group["parameter"] == "gas_temperature"
    )["status"] == "ambiguous"
    assert next(
        group for group in basis["groups"] if group["parameter"] == "annual_production"
    )["status"] == "missing"

    first_run_response = client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": csrf},
        json={"calculation_type": "molar_balance"},
    )
    assert first_run_response.status_code == 201, first_run_response.text
    first_run = first_run_response.json()
    assert first_run["status"] == "ready", first_run["missing_inputs"]
    first_co2_flow = next(
        row["molar_flow_kmol_s"]
        for row in first_run["results"]["component_molar_flows"]
        if row["component_code"] == "co2"
    )
    assert first_run["input_snapshot"]["gas_stream"]["conditions"][
        "gas_flow_rate"
    ]["value"] == str(10000 / 3600)
    first_snapshot_basis = first_run["input_snapshot"]["project_engineering_basis"]
    assert first_snapshot_basis["project_id"] == project_id
    assert any(
        reference["dataset_id"] == str(dataset.id)
        and reference["source_reference"] == "Feed conditions!B2"
        for item in first_snapshot_basis["resolved_inputs"]
        if item["parameter"] == "co2_mole_fraction"
        for reference in item["source_references"]
    )
    assert first_run["input_snapshot"]["gas_stream"]["conditions"][
        "operating_temperature"
    ]["value"] is None

    with session_factory() as session:
        stored_scenario = session.get(ProcessScenario, UUID(scenario_id))
        assert stored_scenario is not None
        stored_scenario.input_snapshot = {
            **stored_scenario.input_snapshot,
            "imported_workbook_inputs": {
                "phase3_defaults": {
                    "energy": {
                        "operating_hours_per_year": 4000,
                        "specific_electricity_kwh_per_tonne_captured": {
                            "value": 100,
                            "unit": "kWh/t CO2 captured",
                            "data_classification": "unverified_benchmark",
                            "source_reference": "benchmark-only test value",
                        },
                    }
                }
            },
        }
        session.commit()

    energy_response = client.post(
        f"/api/mp8/projects/{project_id}/energy-runs",
        headers={"X-CSRF-Token": csrf},
        json={"scenario_id": scenario_id, "energy": {}},
    )
    assert energy_response.status_code == 200, energy_response.text
    energy_run = energy_response.json()
    assert energy_run["input_snapshot"]["analysis_inputs"]["energy"][
        "operating_hours_per_year"
    ] == 8000
    assert "specific_electricity_kwh_per_tonne_captured" not in energy_run[
        "input_snapshot"
    ]["analysis_inputs"]["energy"]
    assert energy_run["input_snapshot"]["scenario_snapshot"][
        "project_engineering_basis"
    ]["revision"] == basis["revision"]

    updated_fields = [dict(field) for field in fields]
    for field in updated_fields:
        if field["parameter"] == "co2_mole_fraction":
            field.update(raw_value=20, parsed_value=20, normalized_value=0.2)
        elif field["parameter"] == "nitrogen_mole_fraction":
            field.update(raw_value=80, parsed_value=80, normalized_value=0.8)
    with session_factory() as session:
        stored_dataset = session.get(Dataset, dataset.id)
        assert stored_dataset is not None
        updated_hash = hashlib.sha256(
            json.dumps(updated_fields, sort_keys=True).encode("utf-8")
        ).hexdigest()
        stored_dataset.content_sha256 = updated_hash
        stored_dataset.structure = {
            **stored_dataset.structure,
            "engineering_interpretation": {
                **stored_dataset.structure["engineering_interpretation"],
                "parameters": updated_fields,
            },
        }
        session.commit()

    second_run_response = client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": csrf},
        json={"calculation_type": "molar_balance"},
    )
    assert second_run_response.status_code == 201, second_run_response.text
    second_run = second_run_response.json()
    assert second_run["input_snapshot"]["project_engineering_basis"]["revision"] != (
        first_snapshot_basis["revision"]
    )
    assert next(
        item["normalized_value"]
        for item in second_run["input_snapshot"]["project_engineering_basis"]["resolved_inputs"]
        if item["parameter"] == "co2_mole_fraction"
    ) == 0.2
    assert {
        item["component_code"]: item["value"]
        for item in second_run["input_snapshot"]["gas_stream"]["components"]
    }["co2"] == "0.2"
    second_co2_flow = next(
        row["molar_flow_kmol_s"]
        for row in second_run["results"]["component_molar_flows"]
        if row["component_code"] == "co2"
    )
    assert second_co2_flow != first_co2_flow
    assert float(second_co2_flow) == pytest.approx(
        2 * float(first_co2_flow), rel=1e-12
    )
    assert (
        second_run["input_snapshot"]["project_engineering_basis"]["revision"]
        != basis["revision"]
    )

    report_response = client.get(
        f"/api/reports/projects/{project_id}/scenarios/{scenario_id}/export?format=xlsx"
    )
    assert report_response.status_code == 200, report_response.text
    report_workbook = load_workbook(io.BytesIO(report_response.content), read_only=True)
    assert "Engineering Basis" in report_workbook.sheetnames
    report_rows = list(report_workbook["Engineering Basis"].values)
    assert any(
        row[0] == "co2_mole_fraction"
        and row[8] == 0.95
        and row[9] == "plant-inputs.csv"
        and row[10] == "Feed conditions"
        and row[11] == "B2"
        for row in report_rows[1:]
    )

    other_basis_response = client.get(
        f"/api/projects/{other_project_id}/engineering-basis"
    )
    assert other_basis_response.status_code == 200
    assert other_basis_response.json()["observations"] == []
    assert other_basis_response.json()["groups"] == []

    other_scenario_response = client.post(
        f"/api/process/projects/{other_project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "No inherited inputs",
            "industry_code": "cement",
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert other_scenario_response.status_code == 201, other_scenario_response.text
    other_run_response = client.post(
        f"/api/process/projects/{other_project_id}/scenarios/"
        f"{other_scenario_response.json()['id']}/calculations",
        headers={"X-CSRF-Token": csrf},
        json={"calculation_type": "molar_balance"},
    )
    assert other_run_response.status_code == 201, other_run_response.text
    other_run = other_run_response.json()
    assert other_run["status"] == "blocked"
    assert other_run["input_snapshot"]["project_engineering_basis"]["datasets"] == []


def test_material_assessment_selection_and_model_run_are_project_scoped(process_context):
    client, session_factory, _ = process_context
    csrf = _register(client, "material-selection-owner@example.com")
    project_id = _create_project(client, csrf, "Material selection project")
    source = client.post(
        f"/api/process/projects/{project_id}/sources",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "name": "Synthetic material-selection source",
            "source_category": "Integration test",
            "metadata_values": {},
        },
    )
    assert source.status_code == 201, source.text
    stream = client.post(
        f"/api/process/projects/{project_id}/gas-streams",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry_code": "steel",
            "source_id": source.json()["id"],
            "name": "Synthetic measured feed",
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "10", "unit": "mol%", "data_classification": "user_input", "verification_status": "user_supplied"},
                {"component_code": "n2", "value": "90", "unit": "mol%", "data_classification": "user_input", "verification_status": "user_supplied"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "100", "unit": "kmol/s", "verification_status": "user_supplied"},
                "operating_temperature": {"value": "40", "unit": "degC", "verification_status": "user_supplied"},
                "total_pressure": {"value": "1", "unit": "bar", "verification_status": "user_supplied"},
            },
        },
    )
    assert stream.status_code == 201, stream.text
    scenario_response = client.post(
        f"/api/process/projects/{project_id}/scenarios",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "PSA material selection",
            "industry_code": "steel",
            "source_id": source.json()["id"],
            "gas_stream_id": stream.json()["id"],
            "technology_code": BUILTIN_TECHNOLOGY,
        },
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario_id = scenario_response.json()["id"]
    route = f"/api/projects/{project_id}/scenarios/{scenario_id}/material-selection"

    candidates = client.get(f"{route}/candidates")
    assert candidates.status_code == 200, candidates.text
    assert candidates.json()["project_conditions"]["source"] == "project_gas_stream"
    zif = next(item for item in candidates.json()["candidates"] if item["candidate_id"] == "model-material:ZIF-78")
    assert zif["assessment"]["eligibility"] == "UNKNOWN"
    assert zif["assessment"]["ranking_status"] == "NOT_RANKED"

    first = client.post(f"{route}/assess", headers={"X-CSRF-Token": csrf})
    second = client.post(f"{route}/assess", headers={"X-CSRF-Token": csrf})
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["assessment_id"] == second.json()["assessment_id"]

    denied = client.post(
        f"{route}/select",
        headers={"X-CSRF-Token": csrf},
        json={"candidate_id": "model-material:ZIF-78"},
    )
    assert denied.status_code == 409
    selected = client.post(
        f"{route}/select",
        headers={"X-CSRF-Token": csrf},
        json={"candidate_id": "model-material:ZIF-78", "acknowledge_unknown_constraints": True},
    )
    assert selected.status_code == 200, selected.text
    material_id = selected.json()["selected_material_id"]
    with session_factory() as session:
        from sqlalchemy import select
        from backend.app.models.user import User

        reviewer = session.scalar(select(User).where(User.email == "material-selection-owner@example.com"))
        assert reviewer is not None
        reviewer.is_scientific_reviewer = True
        session.commit()
    evidence_response = client.get(
        f"/api/projects/{project_id}/materials/{material_id}/evidence"
    )
    assert evidence_response.status_code == 200, evidence_response.text
    identity_evidence = next(
        row for row in evidence_response.json()
        if row["property_key"] == "model_supported_adsorbent_identity"
    )
    assert identity_evidence["lifecycle_status"] == "NEEDS_REVIEW"
    assert identity_evidence["source_record_id"] is not None
    review = client.post(
        f"/api/projects/{project_id}/materials/{material_id}/evidence/{identity_evidence['id']}/review",
        headers={"X-CSRF-Token": csrf},
        json={
            "action": "ACCEPTED",
            "evidence_category": "official_technical_model_results",
            "rationale": "Synthetic integration fixture confirms the named model calibration association only.",
            "checklist": {
                "source_identifiable": "pass",
                "material_identity_unambiguous": "pass",
                "property_defined": "pass",
                "units_and_basis_known": "not_applicable",
                "conditions_available": "pass",
                "measurement_method_known": "not_applicable",
                "family_mode_applicable": "pass",
                "validity_range_checked": "not_applicable",
                "uncertainty_limitations_recorded": "pass",
                "contradictory_evidence_checked": "pass",
            },
        },
    )
    assert review.status_code == 200, review.text
    assert review.json()["lifecycle_status"] == "ACCEPTED"
    review_events = client.get(
        f"/api/projects/{project_id}/materials/{material_id}/evidence/{identity_evidence['id']}/reviews"
    )
    assert review_events.status_code == 200, review_events.text
    assert len(review_events.json()) == 1
    assert review_events.json()[0]["action"] == "ACCEPTED"

    run = client.post(
        f"/api/process/projects/{project_id}/scenarios/{scenario_id}/engineering-models/PSA-IECM-2017-1/run",
        headers={"X-CSRF-Token": csrf},
        json={
            "feed_temperature_c": 40,
            "adsorption_pressure_bar": 2,
            "desorption_pressure_bar": 0.5,
            "target_capture_fraction": 0.9,
        },
    )
    assert run.status_code == 200, run.text
    run_data = run.json()
    assert run_data["material_id"] == material_id
    assert run_data["input_values"]["selected_material_id"] == material_id
    assert any(value.startswith("material-evidence:") for value in run_data["input_source_ids"])
    assert any(value.startswith("material-evidence-source:") for value in run_data["input_source_ids"])

    update = client.patch(
        f"/api/materials/{material_id}",
        headers={"X-CSRF-Token": csrf},
        json={"description": "Updated in isolated integration test"},
    )
    assert update.status_code == 200, update.text
    saved_assessment = client.get(f"{route}/assessment")
    assert saved_assessment.status_code == 200, saved_assessment.text
    assert saved_assessment.json()["is_stale"] is True
    runs = client.get(f"/api/process/projects/{project_id}/engineering-model-runs?scenario_id={scenario_id}")
    assert runs.status_code == 200, runs.text
    assert runs.json()[0]["is_stale"] is True

    other_csrf = _register(client, "material-selection-other@example.com")
    other_project = _create_project(client, other_csrf, "Other owner's project")
    cross_project = client.get(
        f"/api/projects/{other_project}/scenarios/{scenario_id}/material-selection/candidates"
    )
    assert cross_project.status_code == 404

    with session_factory() as session:
        from sqlalchemy import select
        from backend.app.models.material_selection import MaterialSelectionAssessment

        saved = list(session.scalars(select(MaterialSelectionAssessment).where(
            MaterialSelectionAssessment.project_id == UUID(project_id),
            MaterialSelectionAssessment.scenario_id == UUID(scenario_id),
        )))
        assert len(saved) == 2


def test_material_evidence_source_registration_deduplicates_doi_without_claiming_retrieval(process_context):
    client, _, _ = process_context
    csrf = _register(client, "material-evidence-sources@example.com")
    first = client.post(
        "/api/materials/evidence-sources",
        headers={"X-CSRF-Token": csrf},
        json={
            "source_title": "Synthetic report metadata",
            "authors": "Test author",
            "publication_year": 2024,
            "version": "2024 edition",
            "doi": "https://doi.org/10.1000/Example",
            "url": "https://example.test/report/",
            "source_type": "technical_report",
            "document_access_status": "metadata_only",
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["created"] is True
    duplicate = client.post(
        "/api/materials/evidence-sources",
        headers={"X-CSRF-Token": csrf},
        json={
            "source_title": "Different submitted title",
            "version": "2024 edition",
            "doi": "doi:10.1000/example",
            "url": "https://example.test/alternate",
            "source_type": "technical_report",
            "document_access_status": "metadata_only",
        },
    )
    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()["created"] is False
    assert duplicate.json()["source"]["id"] == first.json()["source"]["id"]
    assert duplicate.json()["source"]["document_access_status"] == "metadata_only"
