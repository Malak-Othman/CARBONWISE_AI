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
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.pipeline import (
    MaterialPropertyEvidence,
    MaterialRecord,
    MaterialRecordVersion,
)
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
                **_master_flow_reference_conditions(snapshot["workbook_name"]),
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


def _normalize_master_properties(
    assumptions: list[dict[str, Any]],
    filename: str,
) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = [
        {
            "label": "Solvent concentration",
            "value": "30",
            "is_quantitative": True,
            "unit": "wt%",
            "unit_source": f"Workbook: {filename}",
            "classification": "engineering_assumption",
            "provenance": f"{filename} / 03_Materials_Solvents",
        }
    ]
    for index, raw in enumerate(assumptions):
        if not isinstance(raw, dict):
            continue
        if "label" in raw and "value" in raw:
            normalized.append(raw)
            continue
        item_id = str(raw.get("Assumption_ID") or f"ASM-{index + 1:03d}").strip()
        desc = str(raw.get("Description") or "").strip()
        label = (f"{item_id} - {desc}" if desc else item_id)[:120]
        raw_val = raw.get("Assumed_Value")
        value_text = "" if raw_val is None else str(raw_val)[:2000]
        raw_unit = raw.get("Unit")
        unit = str(raw_unit).strip()[:80] if raw_unit is not None and str(raw_unit).strip() else None
        prov = "; ".join(
            str(raw[k]).strip()
            for k in ("Reason", "Affected_Modules", "Real_Data_Replacement")
            if raw.get(k)
        )
        normalized.append({
            "label": label,
            "value": value_text,
            "is_quantitative": isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool),
            "unit": unit,
            "unit_source": f"Workbook: {filename}" if unit else None,
            "classification": "engineering_assumption",
            "provenance": (prov or f"Workbook: {filename}")[:1000],
        })
    return normalized


def _master_flow_reference_conditions(filename: str) -> dict[str, dict[str, Any]]:
    return {
        "flow_reference_temperature": {
            "value": "0",
            "unit": "C",
            "unit_source": f"{filename} / PDB-005 normal state declaration",
            "basis": "0 C, 1.01325 bar(a), wet",
            "data_classification": "user_input",
            "verification_status": "user_supplied",
            "source_reference": f"{filename} / PDB-005 / Normal conditions (0 C, 1.01325 bar(a))",
        },
        "flow_reference_pressure": {
            "value": "1.01325",
            "unit": "bar(a)",
            "unit_source": f"{filename} / PDB-005 normal state declaration",
            "basis": "0 C, 1.01325 bar(a), wet",
            "data_classification": "user_input",
            "verification_status": "user_supplied",
            "source_reference": f"{filename} / PDB-005 / Normal conditions (0 C, 1.01325 bar(a))",
        },
    }


def _ensure_mea_technology(session: Session) -> CaptureTechnologyRegistry:
    technology = session.get(CaptureTechnologyRegistry, "chemical-absorption-mea")
    if technology is None:
        technology = CaptureTechnologyRegistry(
            code="chemical-absorption-mea",
            name="Chemical absorption (MEA)",
            description="Aqueous MEA post-combustion chemical absorption capture process.",
            is_builtin=False,
        )
        session.add(technology)
        session.flush()
    return technology


def _ensure_mea_concentration_evidence(
    session: Session,
    material: MaterialRecord,
    filename: str,
) -> None:
    existing = session.scalar(
        select(MaterialPropertyEvidence.id).where(
            MaterialPropertyEvidence.material_id == material.id,
            MaterialPropertyEvidence.property_key == "solvent_concentration_wt_percent",
        ).limit(1)
    )
    if existing is None:
        session.add(
            MaterialPropertyEvidence(
                material_id=material.id,
                property_key="solvent_concentration_wt_percent",
                property_name="Solvent concentration",
                raw_value="30.0",
                raw_unit="wt%",
                normalized_value=30.0,
                normalized_unit="wt%",
                normalization_method="direct",
                conversion_factor=1.0,
                conversion_offset=0.0,
                conversion_validation_status="validated",
                lifecycle_status="ACCEPTED",
                review_status="verified",
                evidence_category="imported_workbook_material",
                data_classification="engineering_assumption",
                source_title=f"{filename} / 03_Materials_Solvents",
                source_location="Master basis MEA 30 wt%",
            )
        )
        session.flush()


def _heal_existing_master_project(
    session: Session,
    project: Project,
    user: User,
    scenario: ProcessScenario,
    snapshot: dict[str, Any],
) -> None:
    filename = snapshot["workbook_name"]
    changed = False

    material = (
        session.get(MaterialRecord, scenario.material_id)
        if scenario.material_id is not None
        else None
    )
    if material is not None and "mea" in material.name.casefold():
        if material.material_family != "chemical_absorption":
            material.material_family = "chemical_absorption"
            changed = True
        if not material.supported_technologies:
            material.supported_technologies = ["chemical_absorption", "mea"]
            changed = True
        if isinstance(material.properties, list) and any(
            isinstance(item, dict) and "label" not in item for item in material.properties
        ):
            material.properties = _normalize_master_properties(snapshot["assumptions"], filename)
            changed = True
        _ensure_mea_concentration_evidence(session, material, filename)

    if scenario.technology_code == "amine-impregnated-solid-adsorbents" and (
        material is not None and material.material_family == "chemical_absorption"
    ):
        mea_tech = _ensure_mea_technology(session)
        scenario.technology_code = mea_tech.code
        if scenario.configuration_id is not None:
            cfg = session.get(ProcessConfiguration, scenario.configuration_id)
            if cfg is not None:
                cfg.technology_code = mea_tech.code
        changed = True

    stream = (
        session.get(GasStream, scenario.gas_stream_id)
        if scenario.gas_stream_id is not None
        else None
    )
    if stream is not None and isinstance(stream.conditions, dict):
        conds = dict(stream.conditions)
        ref_conds = _master_flow_reference_conditions(filename)
        if "flow_reference_temperature" not in conds or "flow_reference_pressure" not in conds:
            conds.setdefault("flow_reference_temperature", ref_conds["flow_reference_temperature"])
            conds.setdefault("flow_reference_pressure", ref_conds["flow_reference_pressure"])
            stream.conditions = conds
            changed = True

    snap_dict = dict(scenario.input_snapshot) if isinstance(scenario.input_snapshot, dict) else {}
    if stream is not None and not isinstance(snap_dict.get("gas_stream"), dict):
        snap_dict["gas_stream"] = {
            "id": str(stream.id),
            "name": stream.name,
            "industry_code": stream.industry_code,
            "source_id": str(stream.source_id) if stream.source_id else None,
            "composition_basis": stream.composition_basis,
            "components": stream.components,
            "conditions": stream.conditions,
            "data_classification": stream.data_classification,
            "verification_status": stream.verification_status,
            "source_reference": stream.source_reference,
        }
        changed = True
    if material is not None and not isinstance(snap_dict.get("material"), dict):
        snap_dict["material"] = {
            "id": str(material.id),
            "name": material.name,
            "material_family": material.material_family,
            "supported_technologies": material.supported_technologies or [],
            "properties": material.properties,
            "source_reference": material.source_reference,
        }
        changed = True
    if changed:
        scenario.input_snapshot = snap_dict
        for blocked_model in session.scalars(
            select(EngineeringModelRun).where(
                EngineeringModelRun.project_id == project.id,
                EngineeringModelRun.owner_id == user.id,
                EngineeringModelRun.scenario_id == scenario.id,
                EngineeringModelRun.status == "blocked",
            )
        ):
            blocked_model.is_stale = True
            blocked_model.stale_reason = "Master project basis repaired to compatible MEA configuration."
        for blocked_calc in session.scalars(
            select(CalculationRun).where(
                CalculationRun.project_id == project.id,
                CalculationRun.owner_id == user.id,
                CalculationRun.scenario_id == scenario.id,
                CalculationRun.status == "blocked",
            )
        ):
            session.delete(blocked_calc)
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
            master_snap = load_master_snapshot()
            _heal_existing_master_project(session, master, user, scenario, master_snap)
            _ensure_master_calculations(
                session,
                master,
                user,
                scenario,
                master_snap,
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

    technology = _ensure_mea_technology(session)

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
            **_master_flow_reference_conditions(filename),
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

    normalized_material_props = _normalize_master_properties(snapshot["assumptions"], filename)
    material = MaterialRecord(
        project_id=project.id,
        owner_id=user.id,
        name="MEA / 30 wt% aqueous solvent - master basis",
        description="Master database process solvent reference.",
        properties=normalized_material_props,
        material_family="chemical_absorption",
        supported_technologies=["chemical_absorption", "mea"],
        source_reference=f"Workbook: {filename}",
        source_dataset_id=dataset.id,
        source_filename=filename,
        source_sha256=snapshot["workbook_sha256"],
        version=1,
    )
    session.add(material)
    session.flush()
    _ensure_mea_concentration_evidence(session, material, filename)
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
            "source": {
                "id": str(source.id),
                "industry_code": source.industry_code,
                "name": source.name,
                "source_category": source.source_category,
                "metadata_values": source_metadata,
                "data_classification": source.data_classification,
                "verification_status": source.verification_status,
                "source_reference": source.source_reference,
            },
            "gas_stream": {
                "id": str(stream.id),
                "name": stream.name,
                "industry_code": stream.industry_code,
                "source_id": str(source.id),
                "composition_basis": stream.composition_basis,
                "components": stream.components,
                "conditions": stream.conditions,
                "data_classification": stream.data_classification,
                "verification_status": stream.verification_status,
                "source_reference": stream.source_reference,
            },
            "capture_technology": {
                "code": technology.code,
                "name": technology.name,
                "description": technology.description,
                "is_builtin": technology.is_builtin,
            },
            "process_configuration": {
                "id": str(configuration.id),
                "technology_code": configuration.technology_code,
                "name": configuration.name,
                "adsorber_type": configuration.adsorber_type,
                "cycle_metadata": configuration.cycle_metadata,
                "operating_conditions": configuration.operating_conditions,
                "data_classification": configuration.data_classification,
            },
            "material": {
                "id": str(material.id),
                "name": material.name,
                "material_family": material.material_family,
                "supported_technologies": material.supported_technologies,
                "properties": material.properties,
                "source_reference": material.source_reference,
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
