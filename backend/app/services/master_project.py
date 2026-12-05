from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.dataset import Dataset
from backend.app.models.engineering import CalculationRun
from backend.app.models.pipeline import MaterialRecord, MaterialRecordVersion
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    GasStream,
    IndustryRegistry,
    ProcessConfiguration,
    ProcessScenario,
    ProcessSource,
)
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.services.datasets import store_dataset_file
from backend.app.services.engineering import calculate_engineering


MASTER_MARKER = "CARBONWISE_MASTER_ENGINEERING_DATABASE"
MASTER_WORKBOOK_PATH = (
    Path(__file__).resolve().parents[3]
    / "industrial_data"
    / "CARBONWISE_MASTER_ENGINEERING_DATABASE.xlsx"
)


def _number(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip().replace(",", ""))
        except ValueError:
            return None
    return None


def _sheet_records(workbook: Any, sheet_name: str) -> list[dict[str, Any]]:
    sheet = workbook[sheet_name]
    headers = [str(cell.value).strip() if cell.value is not None else "" for cell in sheet[1]]
    records: list[dict[str, Any]] = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        if not any(value is not None for value in row):
            continue
        records.append({
            headers[index]: value
            for index, value in enumerate(row)
            if index < len(headers) and headers[index]
        })
    return records


def _parameter_map(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for record in records:
        name = record.get("parameter_name")
        if name:
            result[str(name)] = record
    return result


def load_master_snapshot() -> dict[str, Any]:
    if not MASTER_WORKBOOK_PATH.is_file():
        raise FileNotFoundError(
            f"Default master workbook not found: {MASTER_WORKBOOK_PATH}"
        )

    workbook = load_workbook(MASTER_WORKBOOK_PATH, data_only=True)
    basis = _parameter_map(_sheet_records(workbook, "01_Plant_Basis"))
    composition = _sheet_records(workbook, "01_Flue_Gas_Comp")
    mass_balance = _parameter_map(_sheet_records(workbook, "04_Mass_Balance"))
    equipment = _sheet_records(workbook, "05_Equipment_Design")
    utilities = _parameter_map(_sheet_records(workbook, "06_Utilities"))
    tea = _parameter_map(_sheet_records(workbook, "07_TEA_Summary"))
    lca = _parameter_map(_sheet_records(workbook, "08_LCA_Results"))
    scenarios = _sheet_records(workbook, "09_Scenarios")
    pilot = _sheet_records(workbook, "10_Pilot_Plant")
    pfd_nodes = _sheet_records(workbook, "12_PFD_Nodes")
    pfd_streams = _sheet_records(workbook, "12_PFD_Streams")
    plant_layout = _sheet_records(workbook, "12_Plant_3D_Layout")
    assumptions = _sheet_records(workbook, "Assumptions_Register")
    completeness = _sheet_records(workbook, "Completeness_Matrix")

    worksheet_names = workbook.sheetnames
    workbook.close()
    raw = MASTER_WORKBOOK_PATH.read_bytes()
    return {
        "marker": MASTER_MARKER,
        "workbook_name": MASTER_WORKBOOK_PATH.name,
        "workbook_sha256": hashlib.sha256(raw).hexdigest(),
        "worksheet_names": worksheet_names,
        "basis": basis,
        "composition": composition,
        "mass_balance": mass_balance,
        "equipment": equipment,
        "utilities": utilities,
        "tea": tea,
        "lca": lca,
        "scenarios": scenarios,
        "pilot": pilot,
        "pfd_nodes": pfd_nodes,
        "pfd_streams": pfd_streams,
        "plant_layout": plant_layout,
        "assumptions": assumptions,
        "completeness": completeness,
    }


def _classified(record: dict[str, Any], filename: str) -> dict[str, Any]:
    status = str(record.get("data_status") or record.get("source_type") or "").upper()
    classification = (
        "engineering_assumption"
        if "ASSUM" in status or "CALCULATED" in status
        else "user_input"
    )
    verification = (
        "scenario_assumption"
        if classification == "engineering_assumption"
        else "user_supplied"
    )
    return {
        "value": None if record.get("value") is None else str(record["value"]),
        "unit": None if record.get("unit") is None else str(record["unit"]),
        "basis": record.get("operating_conditions"),
        "data_classification": classification,
        "verification_status": verification,
        "source_reference": (
            f"{filename} / {record.get('record_id', 'master workbook')} / "
            f"{record.get('notes') or record.get('source_type') or 'master basis'}"
        ),
    }


def _ensure_master_calculations(
    session: Session,
    project: Project,
    user: User,
    scenario: ProcessScenario,
    snapshot: dict[str, Any],
) -> None:
    existing = session.scalar(
        select(CalculationRun.id)
        .where(
            CalculationRun.project_id == project.id,
            CalculationRun.owner_id == user.id,
            CalculationRun.scenario_id == scenario.id,
        )
        .limit(1)
    )
    if existing is not None:
        return

    basis = snapshot["basis"]
    composition = snapshot["composition"]
    capture_fraction = _number(basis.get("target_capture_efficiency", {}).get("value")) or 90.0
    capture_fraction /= 100.0
    wet_flow = _number(basis.get("flue_gas_flow_normal_wet", {}).get("value"))
    operating_temperature = _number(basis.get("flue_gas_temperature", {}).get("value"))
    operating_pressure = _number(basis.get("flue_gas_pressure", {}).get("value"))

    components: list[dict[str, Any]] = []
    for row in composition:
        component = row.get("component")
        wet_fraction = _number(row.get("mole_fraction_wet"))
        if component and wet_fraction is not None:
            components.append({
                "component_code": str(component).lower(),
                "value": str(wet_fraction),
                "unit": "mol/mol",
            })

    analysis_snapshot = {
        "scenario_context": {
            "project_id": str(project.id),
            "scenario_name": scenario.name,
        },
        "gas_stream": {
            "composition_basis": "wet",
            "components": components,
            "conditions": {
                "gas_flow_rate": {
                    "value": str(wet_flow) if wet_flow is not None else None,
                    "unit": "Nm3/h",
                },
                "operating_temperature": {
                    "value": str(operating_temperature) if operating_temperature is not None else None,
                    "unit": "C",
                },
                "total_pressure": {
                    "value": str(operating_pressure) if operating_pressure is not None else None,
                    "unit": "bar(a)",
                },
            },
        },
        "operating_overrides": {
            "co2_capture_fraction": {
                "value": str(capture_fraction),
                "unit": "fraction",
            }
        },
        "analysis_inputs": {
            "tea": {
                "currency": "USD",
                "project_lifetime_years": _number(basis.get("project_lifetime", {}).get("value")),
                "discount_rate_fraction": 0.08,
                "total_installed_capex": {
                    "value": _number(snapshot["tea"].get("total_capex_installed", {}).get("value")) * 1_000_000
                    if snapshot["tea"].get("total_capex_installed", {}).get("value") is not None
                    else None,
                    "unit": "USD",
                    "data_classification": "engineering_assumption",
                },
            },
            "energy": {
                "operating_hours_per_year": _number(basis.get("annual_operating_hours", {}).get("value")),
            },
            "carbon": {
                "capture_fraction": capture_fraction,
            },
        },
        "master_engineering_database": snapshot,
    }

    calculation_types = (
        "process_basis",
        "mass_balance",
        "co2_capture",
        "energy_balance",
        "equipment_sizing",
        "economics",
        "process_chain",
    )
    for calculation_type in calculation_types:
        response = calculate_engineering(calculation_type, analysis_snapshot)
        session.add(CalculationRun(
            project_id=project.id,
            owner_id=user.id,
            scenario_id=scenario.id,
            calculation_type=calculation_type,
            status=response["status"],
            calculation_version=response["calculation_version"],
            input_hash=response["input_hash"],
            input_snapshot=analysis_snapshot,
            method=response["method"],
            assumptions=response["assumptions"],
            sources=response["sources"],
            warnings=response["warnings"],
            missing_inputs=response["missing_inputs"],
            results=response["results"],
        ))
    session.flush()


def ensure_master_project(session: Session, user: User) -> Project:
    master = session.scalar(
        select(Project).where(
            Project.owner_id == user.id,
            Project.description.like("%" + MASTER_MARKER + "%"),
        )
    )
    if master is not None:
        scenario = session.scalar(
            select(ProcessScenario).where(
                ProcessScenario.project_id == master.id,
                ProcessScenario.owner_id == user.id,
                ProcessScenario.name == "Master Base Case",
            )
            .order_by(ProcessScenario.updated_at.desc())
            .limit(1)
        )
        if scenario is not None:
            _ensure_master_calculations(
                session,
                master,
                user,
                scenario,
                load_master_snapshot(),
            )
            session.commit()
        return master

    snapshot = load_master_snapshot()
    project = Project(
        owner_id=user.id,
        name="CARBONWISE Master Engineering Database",
        description=f"{MASTER_MARKER}: {snapshot['workbook_name']}",
        status="active",
    )
    session.add(project)
    session.flush()

    raw = MASTER_WORKBOOK_PATH.read_bytes()
    settings = get_settings()
    storage_filename, stored_path = store_dataset_file(settings, "xlsx", raw)
    dataset = Dataset(
        project_id=project.id,
        owner_id=user.id,
        original_filename=MASTER_WORKBOOK_PATH.name,
        storage_filename=storage_filename,
        file_format="xlsx",
        file_size=len(raw),
        content_sha256=snapshot["workbook_sha256"],
        row_count=sum(
            1
            for sheet_name in snapshot["worksheet_names"]
            if False
        ),
        column_count=1,
        validation_status="structurally_valid",
        structure={
            "workbook_name": snapshot["workbook_name"],
            "worksheet_names": snapshot["worksheet_names"],
            "master_engineering_database": snapshot,
        },
    )
    session.add(dataset)
    session.flush()

    industry = session.get(IndustryRegistry, "cement")
    if industry is None:
        industry = IndustryRegistry(
            code="cement",
            name="Cement",
            display_order=1,
        )
        session.add(industry)
        session.flush()

    technology = session.get(CaptureTechnologyRegistry, "amine-impregnated-solid-adsorbents")
    if technology is None:
        technology = CaptureTechnologyRegistry(
            code="amine-impregnated-solid-adsorbents",
            name="Amine-impregnated solid adsorbents",
            description="Amine-based solid adsorption capture process.",
            is_builtin=True,
        )
        session.add(technology)
        session.flush()

    filename = snapshot["workbook_name"]
    basis = snapshot["basis"]
    source_metadata = {
        name: _classified(record, filename)
        for name, record in basis.items()
    }
    source = ProcessSource(
        project_id=project.id,
        owner_id=user.id,
        industry_code="cement",
        name="SYNTHETIC_CEMENT_PLANT_001",
        source_category="synthetic_master_engineering_database",
        metadata_values=source_metadata,
        data_classification="engineering_assumption",
        verification_status="scenario_assumption",
        source_reference=f"Workbook: {filename}",
    )
    session.add(source)
    session.flush()

    components: list[dict[str, Any]] = []
    for row in snapshot["composition"]:
        component = row.get("component")
        fraction = row.get("mole_fraction_wet")
        if component is not None and fraction is not None:
            components.append({
                "component_code": str(component).lower(),
                "value": str(fraction),
                "unit": "mol/mol",
                "data_classification": (
                    "engineering_assumption"
                    if str(row.get("data_status", "")).upper().find("ASSUM") >= 0
                    else "user_input"
                ),
                "verification_status": "scenario_assumption",
                "source_reference": f"{filename} / {row.get('record_id')}",
            })

    conditions = {
        name: _classified(record, filename)
        for name, record in basis.items()
        if name in {
            "flue_gas_flow_normal_wet",
            "flue_gas_temperature",
            "flue_gas_pressure",
        }
    }
    stream = GasStream(
        project_id=project.id,
        owner_id=user.id,
        industry_code="cement",
        source_id=source.id,
        name="Master cement flue gas",
        composition_basis="wet",
        components=components,
        conditions={
            "gas_flow_rate": conditions.get("flue_gas_flow_normal_wet"),
            "operating_temperature": conditions.get("flue_gas_temperature"),
            "total_pressure": conditions.get("flue_gas_pressure"),
            "wet_dry_basis": "wet",
        },
        data_classification="engineering_assumption",
        verification_status="scenario_assumption",
        source_reference=f"Workbook: {filename}",
        source_dataset_id=dataset.id,
        source_filename=filename,
        source_sha256=snapshot["workbook_sha256"],
    )
    session.add(stream)
    session.flush()

    material = MaterialRecord(
        project_id=project.id,
        owner_id=user.id,
        name="MEA / 30 wt% aqueous solvent - master basis",
        description="Master database process solvent reference.",
        properties=snapshot["assumptions"],
        source_reference=f"Workbook: {filename}",
        source_dataset_id=dataset.id,
        source_filename=filename,
        source_sha256=snapshot["workbook_sha256"],
        version=1,
    )
    session.add(material)
    session.flush()
    session.add(MaterialRecordVersion(
        material_id=material.id,
        version=1,
        snapshot={
            "name": material.name,
            "description": material.description,
            "properties": material.properties,
            "source_reference": material.source_reference,
            "source_dataset_id": str(dataset.id),
            "source_filename": filename,
            "source_sha256": snapshot["workbook_sha256"],
            "version": 1,
        },
        changed_by_user_id=user.id,
    ))

    capture_fraction = (
        _number(basis.get("target_capture_efficiency", {}).get("value")) or 90.0
    ) / 100.0
    configuration = ProcessConfiguration(
        project_id=project.id,
        owner_id=user.id,
        technology_code=technology.code,
        name="Base Case Amine Capture",
        adsorber_type="Absorber / Desorber",
        cycle_metadata={
            "master_database": True,
            "capture_fraction": capture_fraction,
            "equipment": snapshot["equipment"],
        },
        operating_conditions={
            "flue_gas_temperature": _number(basis.get("flue_gas_temperature", {}).get("value")),
            "flue_gas_pressure": _number(basis.get("flue_gas_pressure", {}).get("value")),
            "capture_fraction": capture_fraction,
        },
        data_classification="engineering_assumption",
    )
    session.add(configuration)
    session.flush()

    scenario = ProcessScenario(
        project_id=project.id,
        owner_id=user.id,
        industry_code="cement",
        source_id=source.id,
        gas_stream_id=stream.id,
        technology_code=technology.code,
        configuration_id=configuration.id,
        material_id=material.id,
        name="Master Base Case",
        status="draft",
        input_snapshot={
            "scenario_context": {
                "project_id": str(project.id),
                "scenario_name": "Master Base Case",
            },
            "imported_workbook_inputs": snapshot,
            "operating_overrides": {
                "co2_capture_fraction": {
                    "value": capture_fraction,
                    "unit": "fraction",
                    "data_classification": "user_input",
                    "verification_status": "user_supplied",
                }
            },
            "process_source": {
                "metadata_values": source_metadata,
                "data_classification": "engineering_assumption",
            },
            "pfd": {
                "nodes": snapshot["pfd_nodes"],
                "streams": snapshot["pfd_streams"],
            },
            "plant_3d_layout": snapshot["plant_layout"],
        },
        validation_report={
            "status": "master_initialized",
            "source": filename,
            "assumption_register": snapshot["assumptions"],
            "completeness_matrix": snapshot["completeness"],
        },
    )
    session.add(scenario)
    session.flush()

    _ensure_master_calculations(
        session, project, user, scenario, snapshot
    )
    session.commit()
    session.refresh(project)
    return project
