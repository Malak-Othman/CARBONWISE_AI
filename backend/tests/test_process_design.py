import hashlib
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.dataset import Dataset
from backend.app.models.engineering import CalculationRun
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    IndustryRegistry,
)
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

    other_csrf = _register(client, "engineering-other@example.com")
    other_project = _create_project(client, other_csrf, "Other engineering project")
    denied = client.post(
        f"/api/process/projects/{other_project}/scenarios/{scenario_id}/calculations",
        headers={"X-CSRF-Token": other_csrf},
        json={"calculation_type": "mass_balance"},
    )
    assert denied.status_code == 404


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
