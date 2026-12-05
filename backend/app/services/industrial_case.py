import hashlib
import math
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.services.workbook_loader import (
    WORKBOOK_PATH,
    find_parameter,
    first_number,
    load_benchmark_workbook,
    nominal_number,
)


# Compatibility constant for persisted calculation records.
INDUSTRIAL_CASE_PATH = WORKBOOK_PATH
CALCULATION_VERSION = "cement-benchmark-1.0"


def _n(data: dict[str, Any], sheet: str, item: str) -> float | None:
    parameter = find_parameter(data, sheet, item)
    if parameter is None:
        return None
    return nominal_number(parameter.get("scenario_value", parameter["value"]))


def _parameter_text(parameter: dict[str, Any] | None) -> str:
    if parameter is None:
        return ""
    return str(parameter.get("scenario_value", parameter.get("value")) or "")


def _normal_flow_nm3_h(data: dict[str, Any]) -> float | None:
    parameter = find_parameter(data, "3_Plant_&_Flue_Gas", "3.6a")
    if parameter is None:
        return None

    source_value = _parameter_text(parameter)
    source_unit = str(parameter.get("scenario_unit") or parameter.get("unit") or "")
    primary = re.match(r"\s*([\d,]+(?:\.\d+)?)", source_value)
    if primary:
        value = float(primary.group(1).replace(",", ""))
        inline_unit = re.match(r"\s*(Nm[^/]*\/[sh])", source_value[primary.end():], re.IGNORECASE)
        unit = inline_unit.group(1) if inline_unit else source_unit
    else:
        nominal = re.search(
            r"Nominal:\s*([\d,]+(?:\.\d+)?)\s*(Nm[^/]*\/[sh])",
            source_value,
            re.IGNORECASE,
        )
        if nominal is None:
            return None
        value = float(nominal.group(1).replace(",", ""))
        unit = nominal.group(2)

    if re.search(r"/\s*h\b", unit, re.IGNORECASE):
        return value
    if re.search(r"/\s*s\b", unit, re.IGNORECASE):
        return value * 3600.0
    return None


def _number_after(text: Any, label: str) -> float | None:
    if text is None:
        return None
    match = re.search(label + r"\s*[:=]\s*-?\d+(?:,\d{3})*(?:\.\d+)?", str(text), re.IGNORECASE)
    if not match:
        return None
    return float(re.sub(r"[^\d.\-]", "", match.group(0).split(":")[-1].split("=")[-1]))


def _scenario_operating_hours(snapshot: dict[str, Any]) -> float | None:
    configuration = snapshot.get("process_configuration")
    conditions = configuration.get("operating_conditions") if isinstance(configuration, dict) else None
    source = snapshot.get("source")
    source_values = source.get("metadata_values") if isinstance(source, dict) else None
    candidates = [
        conditions.get("operating_hours_per_year") if isinstance(conditions, dict) else None,
        source_values.get("annual_operating_hours") if isinstance(source_values, dict) else None,
    ]
    for measurement in candidates:
        if not isinstance(measurement, dict):
            continue
        unit = str(measurement.get("unit") or "").casefold().replace(" ", "")
        if unit not in {"h/yr", "hour/year", "hours/year", "hour/yr", "hours/yr"}:
            continue
        try:
            value = float(Decimal(str(measurement.get("value"))))
        except (InvalidOperation, ValueError, TypeError):
            continue
        if math.isfinite(value) and 0 < value <= 8784:
            return value
    return None


def _input_value(value: float | None, fallback: float, scenario_mode: bool) -> float:
    if value is not None:
        return value
    if scenario_mode:
        raise ValueError("A required scenario input passed validation without a value.")
    return fallback


def _scenario_workbook_data(imported: dict[str, Any]) -> dict[str, Any]:
    worksheets: dict[str, dict[str, Any]] = {}
    source_worksheets = imported.get("worksheet_values")
    if not isinstance(source_worksheets, list):
        source_worksheets = []
    for worksheet in source_worksheets:
        if not isinstance(worksheet, dict):
            continue
        sheet_name = str(worksheet.get("sheet_name") or "")
        fields = worksheet.get("fields")
        if not sheet_name or not isinstance(fields, list):
            continue
        by_item: dict[str, list[dict[str, Any]]] = {}
        for field in fields:
            if not isinstance(field, dict) or not field.get("source", {}).get("item_code"):
                continue
            by_item.setdefault(str(field["source"]["item_code"]), []).append(field)
        parameters: list[dict[str, Any]] = []
        for item_code, item_fields in by_item.items():
            first = item_fields[0]
            row = {
                "worksheet": sheet_name,
                "item": item_code,
                "parameter": first.get("label"),
                "value": first.get("value"),
                "unit": first.get("unit"),
                "basis": first.get("source_basis"),
                "source_reference": first.get("source_reference"),
                "classification": first.get("classification"),
                "source": first.get("source"),
            }
            if sheet_name == "7_Energy_&_Heat_Balance":
                by_column = {
                    field.get("source", {}).get("column_index"): field
                    for field in item_fields
                }
                lab = by_column.get(3)
                pilot = by_column.get(4)
                full_scale = by_column.get(5)
                row["value"] = lab.get("value") if lab else None
                row["unit"] = pilot.get("value") if pilot else None
                row["basis"] = full_scale.get("value") if full_scale else None
                row["measurement_unit"] = first.get("unit")
                row["source_reference"] = first.get("source_reference")
                row["energy_contexts"] = {
                    "lab": lab.get("value") if lab else None,
                    "pilot": pilot.get("value") if pilot else None,
                    "full_scale": full_scale.get("value") if full_scale else None,
                    "unit": first.get("unit"),
                }
            parameters.append(row)
        worksheets[sheet_name] = {
            "section": "project-scoped workbook import",
            "parameters": parameters,
        }
    return {
        "filename": imported.get("workbook_name"),
        "sha256": imported.get("content_sha256"),
        "worksheet_names": [item.get("sheet_name") for item in source_worksheets],
        "worksheets": worksheets,
    }


def _apply_scenario_snapshot_inputs(
    data: dict[str, Any],
    snapshot: dict[str, Any],
) -> None:
    def replace_value(sheet_name: str, item_code: str, measurement: Any) -> None:
        if not isinstance(measurement, dict) or measurement.get("value") is None:
            return
        parameter = find_parameter(data, sheet_name, item_code)
        if parameter is None:
            return
        parameter["scenario_value"] = measurement["value"]
        if measurement.get("unit"):
            parameter["scenario_unit"] = measurement["unit"]

    source = snapshot.get("source")
    source_values = source.get("metadata_values") if isinstance(source, dict) else None
    if isinstance(source_values, dict):
        replace_value(
            "3_Plant_&_Flue_Gas",
            "3.2b",
            source_values.get("annual_cement_production"),
        )
        replace_value(
            "3_Plant_&_Flue_Gas",
            "3.4a",
            source_values.get("co2_inlet_mass_flow"),
        )
        replace_value(
            "3_Plant_&_Flue_Gas",
            "3.4b",
            source_values.get("annual_co2_emissions"),
        )

    stream = snapshot.get("gas_stream")
    if isinstance(stream, dict):
        component_items = {"co2": "3.5a", "n2": "3.5b", "o2": "3.5c", "h2o": "3.5d"}
        for component in stream.get("components", []):
            if isinstance(component, dict):
                item_code = component_items.get(str(component.get("component_code", "")).casefold())
                if item_code:
                    replace_value(
                        "3_Plant_&_Flue_Gas",
                        item_code,
                        {
                            "value": component.get("value"),
                            "unit": component.get("unit"),
                        },
                    )
        conditions = stream.get("conditions")
        if isinstance(conditions, dict):
            replace_value(
                "3_Plant_&_Flue_Gas",
                "3.6a",
                conditions.get("gas_flow_rate"),
            )

    material = snapshot.get("material")
    material_properties = material.get("properties") if isinstance(material, dict) else None
    material_items = {
        "1.5a": ("1_Material_Properties", "1.5a"),
        "1.5b": ("1_Material_Properties", "1.5b"),
        "1.5d": ("1_Material_Properties", "1.5d"),
        "2.1b": ("2_Adsorption_&_Kinetics", "2.1b"),
        "2.7": ("2_Adsorption_&_Kinetics", "2.7"),
    }
    if isinstance(material_properties, list):
        for property_record in material_properties:
            if not isinstance(property_record, dict):
                continue
            item_code = str(property_record.get("item_code") or "")
            destination = material_items.get(item_code)
            if destination:
                replace_value(
                    destination[0],
                    destination[1],
                    {
                        "value": property_record.get("value"),
                        "unit": property_record.get("unit"),
                    },
                )

    configuration = snapshot.get("process_configuration")
    cycle_metadata = (
        configuration.get("cycle_metadata")
        if isinstance(configuration, dict)
        else None
    )
    configuration_items = cycle_metadata.get("workbook_items") if isinstance(cycle_metadata, dict) else None
    configuration_item_destinations = {
        "4.1": ("4_Process_&_Equipment", "4.1"),
        "4.2a": ("4_Process_&_Equipment", "4.2a"),
        "4.2b": ("4_Process_&_Equipment", "4.2b"),
        "4.3": ("4_Process_&_Equipment", "4.3"),
        "4.4": ("4_Process_&_Equipment", "4.4"),
        "4.5": ("4_Process_&_Equipment", "4.5"),
        "4.8c": ("4_Process_&_Equipment", "4.8c"),
    }
    if isinstance(configuration_items, list):
        for item_record in configuration_items:
            if not isinstance(item_record, dict):
                continue
            item_code = str(item_record.get("item_code") or "")
            destination = configuration_item_destinations.get(item_code)
            if destination:
                replace_value(
                    destination[0],
                    destination[1],
                    {
                        "value": item_record.get("value"),
                        "unit": item_record.get("unit"),
                    },
                )


def _scenario_missing_inputs(data: dict[str, Any]) -> list[str]:
    required = (
        ("3_Plant_&_Flue_Gas", "3.2b"),
        ("3_Plant_&_Flue_Gas", "3.4a"),
        ("3_Plant_&_Flue_Gas", "3.4b"),
        ("3_Plant_&_Flue_Gas", "3.5a"),
        ("3_Plant_&_Flue_Gas", "3.5b"),
        ("3_Plant_&_Flue_Gas", "3.5c"),
        ("3_Plant_&_Flue_Gas", "3.5d"),
        ("3_Plant_&_Flue_Gas", "3.6a"),
        ("3_Plant_&_Flue_Gas", "3.6b"),
        ("3_Plant_&_Flue_Gas", "3.7b"),
        ("3_Plant_&_Flue_Gas", "3.7c"),
        ("3_Plant_&_Flue_Gas", "3.9a"),
        ("1_Material_Properties", "1.5a"),
        ("1_Material_Properties", "1.5b"),
        ("1_Material_Properties", "1.5d"),
        ("2_Adsorption_&_Kinetics", "2.1b"),
        ("2_Adsorption_&_Kinetics", "2.7"),
        ("4_Process_&_Equipment", "4.1"),
        ("4_Process_&_Equipment", "4.2a"),
        ("4_Process_&_Equipment", "4.2b"),
        ("4_Process_&_Equipment", "4.3"),
        ("4_Process_&_Equipment", "4.4"),
        ("4_Process_&_Equipment", "4.5"),
        ("4_Process_&_Equipment", "4.8c"),
        ("5_TEA_&_Financials", "5.2"),
        ("5_TEA_&_Financials", "5.3a"),
        ("5_TEA_&_Financials", "5.3b"),
        ("5_TEA_&_Financials", "5.1b"),
        ("5_TEA_&_Financials", "5.7c"),
        ("5_TEA_&_Financials", "5.5"),
        ("5_TEA_&_Financials", "5.6"),
        ("5_TEA_&_Financials", "5.9"),
        ("5_TEA_&_Financials", "5.10"),
        ("5_TEA_&_Financials", "5.11"),
        ("5_TEA_&_Financials", "5.12"),
        ("7_Energy_&_Heat_Balance", "7.2"),
        ("7_Energy_&_Heat_Balance", "7.4"),
        ("7_Energy_&_Heat_Balance", "7.6b"),
        ("7_Energy_&_Heat_Balance", "7.7"),
        ("7_Energy_&_Heat_Balance", "7.10"),
    )
    missing = [
        f"imported_workbook_inputs.{sheet}.{item}"
        for sheet, item in required
        if find_parameter(data, sheet, item) is None
    ]
    numeric = (
        ("3_Plant_&_Flue_Gas", "3.2b"),
        ("3_Plant_&_Flue_Gas", "3.4a"),
        ("3_Plant_&_Flue_Gas", "3.4b"),
        ("3_Plant_&_Flue_Gas", "3.5a"),
        ("3_Plant_&_Flue_Gas", "3.5b"),
        ("3_Plant_&_Flue_Gas", "3.5c"),
        ("3_Plant_&_Flue_Gas", "3.5d"),
        ("3_Plant_&_Flue_Gas", "3.6b"),
        ("3_Plant_&_Flue_Gas", "3.7b"),
        ("3_Plant_&_Flue_Gas", "3.7c"),
        ("3_Plant_&_Flue_Gas", "3.9a"),
        ("1_Material_Properties", "1.5b"),
        ("1_Material_Properties", "1.5d"),
        ("2_Adsorption_&_Kinetics", "2.1b"),
        ("2_Adsorption_&_Kinetics", "2.7"),
        ("5_TEA_&_Financials", "5.2"),
        ("5_TEA_&_Financials", "5.3a"),
        ("5_TEA_&_Financials", "5.3b"),
        ("5_TEA_&_Financials", "5.1b"),
        ("5_TEA_&_Financials", "5.7c"),
        ("5_TEA_&_Financials", "5.5"),
        ("5_TEA_&_Financials", "5.6"),
        ("5_TEA_&_Financials", "5.10"),
        ("5_TEA_&_Financials", "5.11"),
        ("5_TEA_&_Financials", "5.12"),
        ("7_Energy_&_Heat_Balance", "7.7"),
        ("7_Energy_&_Heat_Balance", "7.6b"),
    )
    missing.extend(
        f"imported_workbook_inputs.{sheet}.{item}.numeric_value"
        for sheet, item in numeric
        if _n(data, sheet, item) is None
    )
    if _normal_flow_nm3_h(data) is None:
        missing.append("imported_workbook_inputs.3_Plant_&_Flue_Gas.3.6a.unit")
    positive = (
        ("3_Plant_&_Flue_Gas", "3.2b"),
        ("3_Plant_&_Flue_Gas", "3.4a"),
        ("3_Plant_&_Flue_Gas", "3.4b"),
        ("3_Plant_&_Flue_Gas", "3.6b"),
        ("3_Plant_&_Flue_Gas", "3.7b"),
        ("1_Material_Properties", "1.5a"),
        ("1_Material_Properties", "1.5b"),
        ("2_Adsorption_&_Kinetics", "2.1b"),
        ("2_Adsorption_&_Kinetics", "2.7"),
        ("4_Process_&_Equipment", "4.2b"),
        ("4_Process_&_Equipment", "4.4"),
    )
    missing.extend(
        f"imported_workbook_inputs.{sheet}.{item}.positive"
        for sheet, item in positive
        if (_n(data, sheet, item) or 0) <= 0
    )
    plant_parameter = find_parameter(data, "3_Plant_&_Flue_Gas", "3.2b")
    hours_basis = str(plant_parameter.get("basis") or "") if plant_parameter else ""
    if not re.search(r"[\d,]+(?:\.\d+)?\s+annual operating hours", hours_basis, re.IGNORECASE):
        missing.append("imported_workbook_inputs.3_Plant_&_Flue_Gas.3.2b.operating_hours")
    co2_parameter = find_parameter(data, "3_Plant_&_Flue_Gas", "3.5a")
    if not re.search(
        r"/\s*[\d,]+(?:\.\d+)?\s*vol%\s*\(Dry basis\)",
        str(co2_parameter.get("value") or "") if co2_parameter else "",
        re.IGNORECASE,
    ):
        missing.append("imported_workbook_inputs.3_Plant_&_Flue_Gas.3.5a.dry_basis")
    bed_parameter = find_parameter(data, "4_Process_&_Equipment", "4.2b")
    if not re.search(
        r"[\d,]+\s+active vessels",
        str(bed_parameter.get("value") or "") if bed_parameter else "",
        re.IGNORECASE,
    ):
        missing.append("imported_workbook_inputs.4_Process_&_Equipment.4.2b.vessel_count")
    cycle_parameter = find_parameter(data, "4_Process_&_Equipment", "4.5")
    cycle_text = _parameter_text(cycle_parameter)
    for label in ("Total Cycle", "Ads", "Evac", "Des", "Cool"):
        if _number_after(cycle_text, label) is None:
            missing.append(
                f"imported_workbook_inputs.4_Process_&_Equipment.4.5.{label.casefold()}"
            )
    regen_parameter = find_parameter(data, "7_Energy_&_Heat_Balance", "7.5")
    regen_source = str(regen_parameter.get("source_reference") or "") if regen_parameter else ""
    if not re.search(
        r"Steam purge\s*[\d.]+\s*kg steam\s*/\s*kg CO2",
        regen_source,
        re.IGNORECASE,
    ):
        missing.append("imported_workbook_inputs.7_Energy_&_Heat_Balance.7.5.steam_ratio")
    gas_properties = find_parameter(data, "3_Plant_&_Flue_Gas", "3.7c")
    gas_properties_text = str(gas_properties.get("value") or "") if gas_properties else ""
    if not re.search(r"Viscosity:\s*[\d.]+\s*x\s*10\^\s*-?\d+", gas_properties_text, re.IGNORECASE):
        missing.append("imported_workbook_inputs.3_Plant_&_Flue_Gas.3.7c.viscosity")
    particle_parameter = find_parameter(data, "1_Material_Properties", "1.5a")
    if not re.search(
        r"Cylindrical extrudates:\s*[\d.]+\s*mm\s*diam",
        str(particle_parameter.get("value") or "") if particle_parameter else "",
        re.IGNORECASE,
    ):
        missing.append("imported_workbook_inputs.1_Material_Properties.1.5a.nominal_diameter")
    vessel_parameter = find_parameter(data, "4_Process_&_Equipment", "4.2a")
    vessel_text = str(vessel_parameter.get("value") or "") if vessel_parameter else ""
    for label in ("Diameter", "Bed H"):
        if _number_after(vessel_text, label) is None:
            missing.append(f"imported_workbook_inputs.4_Process_&_Equipment.4.2a.{label.casefold().replace(' ', '_')}")
    hydraulics_parameter = find_parameter(data, "4_Process_&_Equipment", "4.4")
    hydraulics_text = str(hydraulics_parameter.get("value") or "") if hydraulics_parameter else ""
    for label in ("Superficial vel", "Delta P"):
        if _number_after(hydraulics_text, label) is None:
            missing.append(f"imported_workbook_inputs.4_Process_&_Equipment.4.4.{label.casefold().replace(' ', '_')}")
    terms = find_parameter(data, "5_TEA_&_Financials", "5.9")
    if not re.search(
        r"Discount rate:\s*[\d.]+\s*%",
        str(terms.get("value") or "") if terms else "",
        re.IGNORECASE,
    ):
        missing.append("imported_workbook_inputs.5_TEA_&_Financials.5.9.discount_rate")
    electricity = find_parameter(data, "5_TEA_&_Financials", "5.5")
    if (
        electricity is None
        or _number_after(electricity.get("basis"), "Specific consumption") is None
        or _number_after(str(electricity.get("value") or "").replace("$", ""), "Unit") is None
        or _number_after(str(electricity.get("value") or "").replace("$", ""), "Annual") is None
    ):
        missing.append("imported_workbook_inputs.5_TEA_&_Financials.5.5.electricity_inputs")
    thermal = find_parameter(data, "5_TEA_&_Financials", "5.6")
    if (
        thermal is None
        or _number_after(thermal.get("basis"), "Specific thermal duty") is None
        or _number_after(str(thermal.get("value") or "").replace("$", ""), "Unit") is None
        or _number_after(str(thermal.get("value") or "").replace("$", ""), "Annual") is None
    ):
        missing.append("imported_workbook_inputs.5_TEA_&_Financials.5.6.thermal_inputs")
    sensible = find_parameter(data, "7_Energy_&_Heat_Balance", "7.2")
    sensible_text = str(sensible.get("unit") or "") if sensible else ""
    sensible_mass = find_parameter(data, "7_Energy_&_Heat_Balance", "7.4")
    sensible_mass_basis = str(sensible_mass.get("basis") or "") if sensible_mass else ""
    if not re.search(r"Average over\s*[\d.]+\s*-\s*[\d.]+", sensible_text, re.IGNORECASE):
        missing.append("imported_workbook_inputs.7_Energy_&_Heat_Balance.7.2.temperature_range")
    if not re.search(r"[\d,]+\s*kg/bed", sensible_mass_basis, re.IGNORECASE):
        missing.append("imported_workbook_inputs.7_Energy_&_Heat_Balance.7.4.mass_per_bed")
    if not re.search(r"\([\d,]+\s*kg total\)", sensible_mass_basis, re.IGNORECASE):
        missing.append("imported_workbook_inputs.7_Energy_&_Heat_Balance.7.4.total_mass")
    if sensible is None or first_number(sensible.get("basis")) is None:
        missing.append("imported_workbook_inputs.7_Energy_&_Heat_Balance.7.2.cycle_benchmark")
    equipment_power = find_parameter(data, "4_Process_&_Equipment", "4.8c")
    if equipment_power is None or _number_after(equipment_power.get("value"), "Power") is None:
        missing.append("imported_workbook_inputs.4_Process_&_Equipment.4.8c.compressor_power")
    return list(dict.fromkeys(missing))


def _blocked_scenario_case(
    snapshot: dict[str, Any],
    missing: list[str],
    data: dict[str, Any] | None,
) -> dict[str, Any]:
    imported = snapshot.get("imported_workbook_inputs")
    imported = imported if isinstance(imported, dict) else {}
    source_metadata = {
        "source_filename": (
            data.get("filename") if data else imported.get("workbook_name")
        ),
        "source_sha256": (
            data.get("sha256") if data else imported.get("content_sha256")
        ),
        "dataset_id": imported.get("dataset_id"),
        "worksheet_names": (
            data.get("worksheet_names")
            if data
            else [item.get("sheet_name") for item in imported.get("worksheet_values", [])]
        ),
        "source_scope": "active project scenario snapshot",
    }
    source = snapshot.get("source")
    scenario_context = snapshot.get("scenario_context")
    case_name = (
        scenario_context.get("scenario_name")
        if isinstance(scenario_context, dict)
        else None
    ) or (
        source.get("name")
        if isinstance(source, dict)
        else None
    ) or "Project cement scenario"
    response = {
        "calculation_type": "industrial_case",
        "status": "blocked",
        "calculation_version": CALCULATION_VERSION,
        "input_hash": "",
        "method": {
            "equation": "No benchmark defaults are substituted for missing project/scenario inputs.",
            "scope": "Scenario-specific Cement Benchmark engineering calculations",
        },
        "assumptions": [],
        "sources": [{
            "reference": source_metadata["source_filename"] or "Project scenario inputs",
            "source_id": "PROJECT-SCENARIO",
            "purpose": "Project-scoped inputs for the requested calculation",
            "sha256": source_metadata["source_sha256"],
            "limitations": "Unmapped and unverified inputs remain visible and are not inferred.",
        }],
        "warnings": [
            "This calculation uses the selected scenario snapshot. Missing project inputs are not replaced with the fixed benchmark workbook."
        ],
        "missing_inputs": missing,
        "results": {
            "case_id": "PROJECT_CEMENT_SCENARIO",
            "case_name": case_name,
            "source_metadata": source_metadata,
            "calculations": {},
            "benchmark_reference": {
                "status": "unavailable_until_imported",
                "note": "The benchmark remains a separate reference and is not used to fill project calculation inputs.",
            },
        },
    }
    return response


def calculate_cement_benchmark_case(snapshot: dict[str, Any]) -> dict[str, Any]:
    imported = snapshot.get("imported_workbook_inputs")
    if snapshot:
        if not isinstance(imported, dict):
            return _blocked_scenario_case(
                snapshot,
                ["imported_workbook_inputs"],
                None,
            )
        data = _scenario_workbook_data(imported)
        source_sha256 = str(data.get("sha256") or "")
        _apply_scenario_snapshot_inputs(data, snapshot)
        missing_imports = _scenario_missing_inputs(data)
        if missing_imports:
            return _blocked_scenario_case(snapshot, missing_imports, data)
        scenario_mode = True
    else:
        data = load_benchmark_workbook()
        source_sha256 = data["sha256"]
        scenario_mode = False

    annual_clinker = _input_value(
        _n(data, "3_Plant_&_Flue_Gas", "3.2b"),
        1_200_000.0,
        scenario_mode,
    )
    plant_hours = _n(data, "3_Plant_&_Flue_Gas", "3.2b")
    # The worksheet supplies annual clinker and 8,000 hours in the same row context.
    hourly_clinker = _n(data, "3_Plant_&_Flue_Gas", "3.2b")
    hours_basis = str(
        find_parameter(data, "3_Plant_&_Flue_Gas", "3.2b").get("basis") or ""
    )
    hours_match = re.search(
        r"([\d,]+(?:\.\d+)?)\s+annual operating hours",
        hours_basis,
        re.IGNORECASE,
    )
    annual_hours = _scenario_operating_hours(snapshot) if scenario_mode else None
    annual_hours = annual_hours or (
        float(hours_match.group(1).replace(",", ""))
        if hours_match
        else _input_value(None, 8000.0, scenario_mode)
    )
    hourly_clinker = annual_clinker / annual_hours

    co2_hour = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.4a"), 123_750.0, scenario_mode)
    annual_emissions = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.4b"), 990_000.0, scenario_mode)
    capture_target = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.9a"), 90.0, scenario_mode)
    if scenario_mode:
        override = snapshot.get("operating_overrides", {}).get(
            "co2_capture_fraction"
        )
        try:
            override_value = float(Decimal(str(override.get("value")))) if isinstance(override, dict) else None
        except (InvalidOperation, ValueError, TypeError):
            override_value = None
        override_unit = str(override.get("unit") or "").casefold() if isinstance(override, dict) else ""
        if override_value is None or override_unit not in {"%", "percent", "fraction", "kg/kg"}:
            return _blocked_scenario_case(
                snapshot,
                ["operating_overrides.co2_capture_fraction.value/unit"],
                data,
            )
        capture_target = (
            override_value * 100
            if override_unit in {"fraction", "kg/kg"}
            else override_value
        )
        if capture_target <= 0 or capture_target > 100:
            return _blocked_scenario_case(
                snapshot,
                ["operating_overrides.co2_capture_fraction.range"],
                data,
            )
    capture_fraction = capture_target / 100.0
    captured_hour = co2_hour * capture_fraction
    residual_hour = co2_hour - captured_hour
    captured_annual = annual_emissions * capture_fraction
    residual_annual = annual_emissions - captured_annual

    co2_wet = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.5a"), 18.5, scenario_mode)
    co2_parameter = find_parameter(data, "3_Plant_&_Flue_Gas", "3.5a")
    dry_match = re.search(
        r"/\s*([\d,]+(?:\.\d+)?)\s*vol%\s*\(Dry basis\)",
        str(co2_parameter.get("value") or "") if co2_parameter else "",
        re.IGNORECASE,
    )
    co2_dry = (
        float(dry_match.group(1).replace(",", ""))
        if dry_match
        else _input_value(None, 20.8, scenario_mode)
    )
    n2_fraction = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.5b"), 67.2, scenario_mode)
    o2_fraction = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.5c"), 4.8, scenario_mode)
    h2o_fraction = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.5d"), 9.0, scenario_mode)
    composition_sum = co2_wet + n2_fraction + o2_fraction + h2o_fraction

    normal_flow = _input_value(_normal_flow_nm3_h(data), 340_000.0, scenario_mode)
    actual_flow = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.6b"), 514_000.0, scenario_mode)
    stack_basis = str(find_parameter(data, "3_Plant_&_Flue_Gas", "3.6b").get("basis") or "")
    stack_temp_match = re.search(
        r"stack temperature\s*([\d.]+)\s*°?C",
        stack_basis,
        re.IGNORECASE,
    )
    stack_temp = (
        float(stack_temp_match.group(1))
        if stack_temp_match
        else _input_value(None, 140.0, scenario_mode)
    )
    gas_pressure_bar = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.7b"), 1.015, scenario_mode)

    ads_capacity = _input_value(_n(data, "2_Adsorption_&_Kinetics", "2.1b"), 2.55, scenario_mode)
    working_capacity_mmol_g = _input_value(_n(data, "2_Adsorption_&_Kinetics", "2.7"), 2.05, scenario_mode)
    working_capacity_kg_kg = working_capacity_mmol_g * 44.01 / 1000.0
    bed_count_parameter = find_parameter(data, "4_Process_&_Equipment", "4.2b")
    bed_count_match = re.search(
        r"([\d,]+)\s+active vessels",
        _parameter_text(bed_count_parameter),
        re.IGNORECASE,
    )
    bed_count = (
        int(bed_count_match.group(1).replace(",", ""))
        if bed_count_match
        else int(_input_value(None, 4.0, scenario_mode))
    )
    bed_volume = _input_value(_n(data, "4_Process_&_Equipment", "4.2b"), 226.0, scenario_mode)
    total_bed_volume = bed_volume * bed_count
    bulk_density = _n(data, "1_Material_Properties", "1.5b")
    bulk_density = _input_value(bulk_density, 520.0, scenario_mode)
    adsorbent_per_bed = bed_volume * bulk_density / 1000.0
    total_inventory = adsorbent_per_bed * bed_count

    vessel_parameter = find_parameter(data, "4_Process_&_Equipment", "4.2a")
    vessel_text = _parameter_text(vessel_parameter)
    bed_diameter = _input_value(_number_after(vessel_text, "Diameter"), 6.2, scenario_mode)
    bed_height = _input_value(_number_after(vessel_text, "Bed H"), 7.5, scenario_mode)
    hydraulics_parameter = find_parameter(data, "4_Process_&_Equipment", "4.4")
    hydraulics_text = _parameter_text(hydraulics_parameter)
    velocity = _input_value(_number_after(hydraulics_text, "Superficial vel"), 0.45, scenario_mode)
    pressure_drop = _input_value(_number_after(hydraulics_text, "Delta P"), 5.2, scenario_mode)
    particle_parameter = find_parameter(data, "1_Material_Properties", "1.5a")
    nominal_extrudate = re.search(
        r"Cylindrical extrudates:\s*([\d.]+)\s*mm\s*diam",
        _parameter_text(particle_parameter),
        re.IGNORECASE,
    )
    scenario_particle = (
        _n(data, "1_Material_Properties", "1.5a")
        if particle_parameter and "scenario_value" in particle_parameter
        else None
    )
    scenario_particle_unit = (
        str(particle_parameter.get("scenario_unit") or "").casefold().replace(" ", "")
        if particle_parameter
        else ""
    )
    if scenario_particle is not None and scenario_particle_unit in {"mm", "millimeter", "millimeters"}:
        particle_diameter_m = scenario_particle / 1000.0
    elif scenario_particle is not None and scenario_particle_unit in {"m", "meter", "meters"}:
        particle_diameter_m = scenario_particle
    elif scenario_particle is not None:
        particle_diameter_m = _input_value(None, 0.0025, scenario_mode)
    elif nominal_extrudate:
        particle_diameter_m = float(nominal_extrudate.group(1)) / 1000.0
    else:
        particle_diameter_m = _input_value(None, 0.0025, scenario_mode)
    void_fraction = _input_value(_n(data, "1_Material_Properties", "1.5d"), 0.42, scenario_mode)
    gas_density_normal_kg_nm3 = _input_value(_n(data, "3_Plant_&_Flue_Gas", "3.7c"), 1.34, scenario_mode)
    normal_temperature_k = 273.15
    normal_pressure_bar = 1.013
    ergun_temperature_c = 50.0
    ergun_temperature_k = ergun_temperature_c + 273.15
    gas_density = (
        gas_density_normal_kg_nm3
        * (gas_pressure_bar / normal_pressure_bar)
        * (normal_temperature_k / ergun_temperature_k)
    )
    gas_properties_text = _parameter_text(
        find_parameter(data, "3_Plant_&_Flue_Gas", "3.7c")
    )
    viscosity_match = re.search(
        r"Viscosity:\s*([\d.]+)\s*x\s*10\^\s*(-?\d+)",
        gas_properties_text,
        re.IGNORECASE,
    )
    gas_viscosity = (
        float(viscosity_match.group(1)) * (10.0 ** int(viscosity_match.group(2)))
        if viscosity_match
        else _input_value(None, 1.92e-5, scenario_mode)
    )
    ergun_gradient_pa_m = (
        150.0 * gas_viscosity * (1.0 - void_fraction) ** 2 * velocity
        / (particle_diameter_m ** 2 * void_fraction ** 3)
        + 1.75 * gas_density * (1.0 - void_fraction) * velocity ** 2
        / (particle_diameter_m * void_fraction ** 3)
    )
    calculated_pressure_drop_kpa = ergun_gradient_pa_m * bed_height / 1000.0
    cycle_parameter = find_parameter(data, "4_Process_&_Equipment", "4.5")
    cycle_text = str(cycle_parameter.get("value") or "") if cycle_parameter else ""
    cycle_total = _input_value(_number_after(cycle_text, "Total Cycle"), 48.0, scenario_mode)
    adsorption_time = _input_value(_number_after(cycle_text, "Ads"), 12.0, scenario_mode)
    evacuation_time = _input_value(_number_after(cycle_text, "Evac"), 6.0, scenario_mode)
    desorption_time = _input_value(_number_after(cycle_text, "Des"), 18.0, scenario_mode)
    cool_time = _input_value(_number_after(cycle_text, "Cool"), 12.0, scenario_mode)

    heat_adsorption = _input_value(_n(data, "7_Energy_&_Heat_Balance", "7.7"), 2.60, scenario_mode)
    regeneration_duty_mw = _n(data, "7_Energy_&_Heat_Balance", "7.7")
    captured_tonne_h = captured_hour / 1000.0
    regeneration_duty_mw_calc = captured_tonne_h * heat_adsorption / 3.6
    regen_conditions = find_parameter(data, "7_Energy_&_Heat_Balance", "7.5")
    steam_ratio_match = re.search(
        r"Steam purge\s*([\d.]+)\s*kg steam\s*/\s*kg CO2",
        str(regen_conditions.get("source_reference") or "") if regen_conditions else "",
        re.IGNORECASE,
    )
    steam_ratio = (
        float(steam_ratio_match.group(1))
        if steam_ratio_match
        else _input_value(None, 0.48, scenario_mode)
    )
    steam_flow_kg_h = captured_hour * steam_ratio
    latent_heat = _input_value(_n(data, "7_Energy_&_Heat_Balance", "7.6b"), 2201.0, scenario_mode)
    steam_latent_duty_mw_calc = steam_flow_kg_h * latent_heat / 3600.0 / 1000.0
    steam_parameter = find_parameter(data, "7_Energy_&_Heat_Balance", "7.6b")
    workbook_steam_flow_kg_h = (
        _number_after(steam_parameter.get("basis"), "Flow")
        if steam_parameter
        else None
    )

    sensible_capacity_parameter = find_parameter(data, "7_Energy_&_Heat_Balance", "7.2")
    sensible_mass_parameter = find_parameter(data, "7_Energy_&_Heat_Balance", "7.4")
    if sensible_capacity_parameter is None or sensible_mass_parameter is None:
        raise ValueError("Workbook items 7.2 and 7.4 are required for sensible-heat calculation.")

    sensible_capacity_text = str(sensible_capacity_parameter.get("unit") or "")
    cp_adsorbent = first_number(sensible_capacity_text)
    sensible_temperature_range = re.search(
        r"Average over\s*([\d.]+)\s*-\s*([\d.]+)",
        sensible_capacity_text,
        re.IGNORECASE,
    )
    sensible_mass_basis = str(sensible_mass_parameter.get("basis") or "")
    mass_per_bed_match = re.search(r"([\d,]+)\s*kg/bed\b", sensible_mass_basis, re.IGNORECASE)
    total_mass_match = re.search(r"\(([\d,]+)\s*kg total\)", sensible_mass_basis, re.IGNORECASE)
    sensible_benchmark_parameter = find_parameter(data, "7_Energy_&_Heat_Balance", "7.2")
    sensible_benchmark_gj = (
        first_number(sensible_benchmark_parameter.get("basis"))
        if sensible_benchmark_parameter
        else None
    )
    if (
        cp_adsorbent is None
        or sensible_temperature_range is None
        or mass_per_bed_match is None
        or total_mass_match is None
        or sensible_benchmark_gj is None
    ):
        raise ValueError("Workbook sensible-heat inputs in items 7.2 and 7.4 are incomplete.")

    sensible_temperature_start_c = float(sensible_temperature_range.group(1))
    sensible_temperature_end_c = float(sensible_temperature_range.group(2))
    sensible_delta_t_k = sensible_temperature_end_c - sensible_temperature_start_c
    sensible_mass_per_bed_kg = float(mass_per_bed_match.group(1).replace(",", ""))
    sensible_total_mass_kg = float(total_mass_match.group(1).replace(",", ""))
    sensible_per_bed_gj = (
        sensible_mass_per_bed_kg * cp_adsorbent * sensible_delta_t_k / 1_000_000.0
    )
    sensible_four_beds_gj = (
        sensible_total_mass_kg * cp_adsorbent * sensible_delta_t_k / 1_000_000.0
    )

    equipment_cost = _input_value(_n(data, "5_TEA_&_Financials", "5.2"), 52_300_000.0, scenario_mode)
    bop_cost = _input_value(_n(data, "5_TEA_&_Financials", "5.3a"), 86_200_000.0, scenario_mode)
    total_capex = _input_value(_n(data, "5_TEA_&_Financials", "5.3b"), 138_500_000.0, scenario_mode)
    lifetime = _input_value(_n(data, "5_TEA_&_Financials", "5.1b"), 25.0, scenario_mode)
    financial_terms = find_parameter(data, "5_TEA_&_Financials", "5.9")
    discount_match = re.search(
        r"Discount rate:\s*([\d.]+)\s*%",
        str(financial_terms.get("value") or "") if financial_terms else "",
        re.IGNORECASE,
    )
    discount_rate = (
        float(discount_match.group(1)) / 100.0
        if discount_match
        else _input_value(None, 0.08, scenario_mode)
    )
    crf = discount_rate * (1.0 + discount_rate) ** lifetime / (
        (1.0 + discount_rate) ** lifetime - 1.0
    )
    annual_opex = _input_value(_n(data, "5_TEA_&_Financials", "5.7c"), 30_420_000.0, scenario_mode)
    sorbent_replacement = 2_350_000.0
    cost_per_tonne = (total_capex * crf + annual_opex) / captured_annual

    electricity_parameter = find_parameter(data, "5_TEA_&_Financials", "5.5")
    full_scale_energy_parameter = find_parameter(data, "7_Energy_&_Heat_Balance", "7.10")
    thermal_cost_parameter = find_parameter(data, "5_TEA_&_Financials", "5.6")
    lcoc_benchmark = _input_value(_n(data, "5_TEA_&_Financials", "5.12"), 58.20, scenario_mode)
    net_avoided_benchmark_percent = _input_value(_n(data, "5_TEA_&_Financials", "5.11"), 84.5, scenario_mode)
    if (
        electricity_parameter is None
        or full_scale_energy_parameter is None
        or thermal_cost_parameter is None
        or lcoc_benchmark is None
        or net_avoided_benchmark_percent is None
    ):
        raise ValueError("Workbook items 5.5, 5.6, 5.11, 5.12, and 7.10 are required for TEA reporting.")

    electricity_kwh_per_tonne = _number_after(
        electricity_parameter.get("basis"), "Specific consumption"
    )
    electricity_cost_text = str(electricity_parameter.get("value") or "").replace("$", "")
    electricity_price_usd_kwh = _number_after(
        electricity_cost_text, "Unit"
    )
    workbook_annual_electric_cost = _number_after(
        electricity_cost_text, "Annual"
    )
    full_scale_basis = str(full_scale_energy_parameter.get("basis") or "")
    full_scale_power_match = re.search(
        r"([\d,]+)\s*kW total", full_scale_basis, re.IGNORECASE
    )
    full_scale_specific_match = re.search(
        r"\(([\d,.]+)\s*kWh/ton CO2", full_scale_basis, re.IGNORECASE
    )
    full_scale_electric_power_kw = (
        float(full_scale_power_match.group(1).replace(",", ""))
        if full_scale_power_match
        else None
    )
    electricity_kwh_per_tonne_worksheet = (
        float(full_scale_specific_match.group(1).replace(",", ""))
        if full_scale_specific_match
        else None
    )
    tea_thermal_duty_gj_tonne = _number_after(
        thermal_cost_parameter.get("basis"), "Specific thermal duty"
    )
    thermal_cost_text = str(thermal_cost_parameter.get("value") or "").replace("$", "")
    thermal_price_usd_gj = _number_after(
        thermal_cost_text, "Unit"
    )
    workbook_annual_thermal_cost = _number_after(
        thermal_cost_text, "Annual"
    )
    if any(value is None for value in (
        electricity_kwh_per_tonne,
        electricity_price_usd_kwh,
        workbook_annual_electric_cost,
        full_scale_electric_power_kw,
        electricity_kwh_per_tonne_worksheet,
        tea_thermal_duty_gj_tonne,
        thermal_price_usd_gj,
        workbook_annual_thermal_cost,
    )):
        raise ValueError("Workbook electricity and thermal-cost inputs are incomplete.")

    annual_electricity_kwh = captured_annual * electricity_kwh_per_tonne
    annual_electric_cost = annual_electricity_kwh * electricity_price_usd_kwh
    annual_thermal_energy_gj = captured_annual * tea_thermal_duty_gj_tonne
    steam_cost = annual_thermal_energy_gj * thermal_price_usd_gj
    net_avoided_benchmark_fraction = net_avoided_benchmark_percent / 100.0
    grid_factor = _input_value(_n(data, "5_TEA_&_Financials", "5.10"), 0.420, scenario_mode)
    annual_indirect_emissions = captured_annual * electricity_kwh_per_tonne * grid_factor / 1000.0
    net_avoided = captured_annual - annual_indirect_emissions
    net_fraction = net_avoided / annual_emissions
    compressor_parameter = find_parameter(data, "4_Process_&_Equipment", "4.8c")
    compressor_text = _parameter_text(compressor_parameter)
    compression_kw = _input_value(_number_after(compressor_text, "Power"), 11_800.0, scenario_mode)

    warnings = []
    if abs(composition_sum - 100.0) > 0.1:
        warnings.append(
            f"Flue-gas composition sum is {composition_sum:.1f} vol%, not 100.0 vol%; the 0.5 vol% gap is not silently filled."
        )
    annual_calc = co2_hour * annual_hours / 1000.0
    if abs(annual_calc - annual_emissions) > 1.0:
        warnings.append("Hourly and annual CO2 emission values differ; both workbook values are retained.")
    if abs(actual_flow - normal_flow) > 0.0:
        actual_from_normal = normal_flow * (140.0 + 273.15) / 273.15 * 1.01325 / gas_pressure_bar
        if abs(actual_from_normal - actual_flow) / actual_flow > 0.05:
            warnings.append(
                f"Reported stack actual flow {actual_flow:.0f} m3/h differs from ideal-gas normal-to-actual conversion {actual_from_normal:.0f} m3/h."
            )
    if total_inventory != 470.0:
        warnings.append("Calculated bed inventory differs from the workbook total inventory of 470 tonnes.")
    if abs(electricity_kwh_per_tonne - electricity_kwh_per_tonne_worksheet) > 0.1:
        warnings.append(
            f"TEA workbook reports {electricity_kwh_per_tonne:.1f} kWh/t while the energy worksheet reports {electricity_kwh_per_tonne_worksheet:.1f} kWh/t."
        )
    if abs(cost_per_tonne - lcoc_benchmark) > 0.5:
        warnings.append(
            f"Calculated LCOC is ${cost_per_tonne:.2f}/t; workbook benchmark is ${lcoc_benchmark:.2f}/t."
        )
    if abs(net_fraction - net_avoided_benchmark_fraction) > 0.01:
        warnings.append(
            f"Calculated electricity-only net avoided fraction is {net_fraction:.3%}; workbook power/steam benchmark is {net_avoided_benchmark_fraction:.1%}."
        )
    if abs(heat_adsorption - tea_thermal_duty_gj_tonne) > 0.01:
        warnings.append(
            f"Regeneration duty basis is {heat_adsorption:.2f} GJ/t while TEA thermal-cost basis is {tea_thermal_duty_gj_tonne:.2f} GJ/t; both workbook values are retained."
        )
    if abs(calculated_pressure_drop_kpa - pressure_drop) > 0.5:
        warnings.append(
            f"Ergun-estimated bed pressure drop is {calculated_pressure_drop_kpa:.2f} kPa; workbook benchmark is {pressure_drop:.1f} kPa."
        )

    missing_inputs = [
        "particle.diameter for detailed Ergun validation",
        "steam_emissions_factor_kg_CO2_per_GJ for power/steam net-avoided reconciliation",
        "discounted_cash_flow.project_revenue_or_avoided_carbon_credit",
    ]

    parameters = {
        "plant": {
            "annual_clinker_tonne_year": annual_clinker,
            "annual_operating_hours": annual_hours,
            "hourly_clinker_tonne_hour": hourly_clinker,
        },
        "flue_gas": {
            "normal_flow_Nm3_hour": normal_flow,
            "actual_flow_m3_hour": actual_flow,
            "co2_wet_vol_percent": co2_wet,
            "co2_dry_vol_percent": co2_dry,
            "n2_vol_percent": n2_fraction,
            "o2_vol_percent": o2_fraction,
            "h2o_vol_percent": h2o_fraction,
            "composition_sum_vol_percent": composition_sum,
        },
        "co2": {
            "inlet_mass_flow_kg_hour": co2_hour,
            "annual_emissions_tonne_year": annual_emissions,
            "capture_fraction": capture_fraction,
            "captured_mass_flow_kg_hour": captured_hour,
            "residual_mass_flow_kg_hour": residual_hour,
            "captured_annual_tonne_year": captured_annual,
            "residual_annual_tonne_year": residual_annual,
        },
        "adsorbent": {
            "capacity_mmol_g": ads_capacity,
            "working_capacity_mmol_g": working_capacity_mmol_g,
            "working_capacity_kg_kg": working_capacity_kg_kg,
            "bulk_density_kg_m3": bulk_density,
            "bed_count": bed_count,
            "bed_volume_m3": bed_volume,
            "total_bed_volume_m3": total_bed_volume,
            "calculated_adsorbent_inventory_tonne": total_inventory,
        },
        "cycle": {
            "total_cycle_min": cycle_total,
            "adsorption_min": adsorption_time,
            "evacuation_min": evacuation_time,
            "desorption_min": desorption_time,
            "cooling_min": cool_time,
        },
        "energy": {
            "regeneration_specific_duty_gj_tonne": heat_adsorption,
            "calculated_regeneration_duty_MWth": regeneration_duty_mw_calc,
            "steam_ratio_kg_steam_kg_co2": steam_ratio,
            "calculated_steam_flow_kg_hour": steam_flow_kg_h,
            "calculated_steam_latent_duty_MWth": steam_latent_duty_mw_calc,
            "workbook_full_scale_steam_flow_kg_hour": workbook_steam_flow_kg_h,
            "adsorbent_sensible_heat_capacity_kJ_kg_K": cp_adsorbent,
            "adsorbent_sensible_start_temperature_C": sensible_temperature_start_c,
            "adsorbent_sensible_end_temperature_C": sensible_temperature_end_c,
            "adsorbent_sensible_temperature_difference_K": sensible_delta_t_k,
            "adsorbent_sensible_mass_per_bed_kg": sensible_mass_per_bed_kg,
            "adsorbent_sensible_total_mass_four_beds_kg": sensible_total_mass_kg,
            "calculated_adsorbent_sensible_per_bed_GJ": sensible_per_bed_gj,
            "calculated_adsorbent_sensible_total_four_beds_GJ": sensible_four_beds_gj,
            "workbook_adsorbent_sensible_cycle_GJ": sensible_benchmark_gj,
            "tea_electricity_consumption_kWh_tCO2": electricity_kwh_per_tonne,
            "full_scale_reference_electricity_consumption_kWh_tCO2": electricity_kwh_per_tonne_worksheet,
            "full_scale_reference_electric_power_kW": full_scale_electric_power_kw,
            "tea_thermal_cost_specific_duty_GJ_tCO2": tea_thermal_duty_gj_tonne,
            "tea_thermal_price_USD_GJ": thermal_price_usd_gj,
            "calculated_annual_electricity_consumption_kWh": annual_electricity_kwh,
            "calculated_annual_thermal_energy_GJ": annual_thermal_energy_gj,
        },
        "equipment": {
            "bed_diameter_m": bed_diameter,
            "bed_height_m": bed_height,
            "superficial_velocity_m_s": velocity,
            "workbook_benchmark_pressure_drop_kPa": pressure_drop,
            "ergun_calculated_pressure_drop_kPa": calculated_pressure_drop_kpa,
            "particle_diameter_m": particle_diameter_m,
            "void_fraction": void_fraction,
            "gas_density_normal_kg_Nm3": gas_density_normal_kg_nm3,
            "gas_density_kg_m3_at_50C": gas_density,
            "ergun_pressure_bar_abs_provisional": gas_pressure_bar,
            "ergun_temperature_C": ergun_temperature_c,
            "compression_power_kW": compression_kw,
        },
        "economics": {
            "equipment_capex_USD": equipment_cost,
            "bop_capex_USD": bop_cost,
            "installed_capex_USD": total_capex,
            "project_lifetime_years": lifetime,
            "calculated_crf": crf,
            "workbook_crf": 0.09368,
            "annual_opex_USD_year": annual_opex,
            "calculated_annual_electricity_cost_USD_year": annual_electric_cost,
            "workbook_annual_electricity_cost_USD_year": workbook_annual_electric_cost,
            "tea_electricity_price_USD_kWh": electricity_price_usd_kwh,
            "calculated_annual_thermal_cost_USD_year": steam_cost,
            "workbook_annual_thermal_cost_USD_year": workbook_annual_thermal_cost,
            "workbook_lcoc_benchmark_USD_tCO2": lcoc_benchmark,
            "calculated_lcoc_USD_tCO2": cost_per_tonne,
            "cost_of_capture_USD_tonne": cost_per_tonne,
        },
        "carbon": {
            "annual_indirect_emissions_tonne_year": annual_indirect_emissions,
            "net_avoided_CO2_tonne_year": net_avoided,
            "calculated_electricity_only_net_avoided_fraction": net_fraction,
            "workbook_power_steam_net_avoided_benchmark_fraction": net_avoided_benchmark_fraction,
            "net_avoided_electricity_basis_kWh_tCO2": electricity_kwh_per_tonne,
            "steam_emissions_included": False,
            "steam_emission_factor_kg_CO2_per_GJ": None,
            "net_avoided_fraction": net_fraction,
        },
    }

    response = {
        "calculation_type": "industrial_case",
        "status": "ready",
        "calculation_version": CALCULATION_VERSION,
        "input_hash": "",
        "method": {
            "equation": "Annual emissions = hourly CO2 emission x operating hours; capture = inlet x target; inventory = bed volume x bulk density; LCOC = (CAPEX x CRF + OPEX) / annual captured CO2",
            "scope": "Excel cement benchmark; conventional steady-state engineering accounting",
        },
        "assumptions": [{
            "classification": "engineering_assumption",
            "statement": "Workbook benchmark values are used only where an exact sheet parameter is available.",
            "limitation": "Missing empirical coefficients, financial cash flows, and steam lifecycle emissions are explicit inputs or warnings.",
        }, {
            "classification": "engineering_assumption",
            "statement": (
                "Ergun gas density is converted from normal conditions to 50°C "
                "using the ideal-gas relation and a 1.013 bar normal-pressure basis."
            ),
            "limitation": (
                "The 1.015 bar(a) pressure used is provisional: the workbook identifies "
                "it as stack-base pressure, not confirmed bed pressure. The stated gas "
                "viscosity is retained because its temperature basis is unspecified."
            ),
        }, {
            "classification": "engineering_assumption",
            "statement": (
                "Sensible heat is calculated per bed and for the four-bed total "
                "using workbook-listed masses, heat capacity, and temperature range."
            ),
            "limitation": (
                "The 10.1 GJ/cycle benchmark's bed/system scope and heat-recovery "
                "basis are unconfirmed; no heating concurrency or peak thermal power is inferred."
            ),
        }, {
            "classification": "engineering_assumption",
            "statement": (
                "TEA electricity cost uses 135 kWh/tCO2; 142 kWh/tCO2 and 15,850 kW "
                "remain separate full-scale references. TEA thermal cost uses 2.60 GJ/tCO2, "
                "separate from the 2.55 GJ/tCO2 regeneration-duty basis. Calculated utility "
                "costs are reported separately and are not added again to total OPEX."
            ),
            "limitation": (
                "The supplied CAPEX, CRF, OPEX, and captured CO2 yield an LCOC different "
                "from the $58.20/tCO2 benchmark. The stated OPEX components leave about "
                "$2.05M/year unitemized, and inclusion of the initial sorbent charge in CAPEX "
                "is unclear."
            ),
        }, {
            "classification": "engineering_assumption",
            "statement": (
                "Net avoided CO2 is calculated using electricity-related emissions only "
                "and the 135 kWh/tCO2 TEA basis."
            ),
            "limitation": (
                "The workbook's 84.5% benchmark includes power and steam emissions. "
                "The steam-emissions factor and thermal-supply emissions boundary are missing."
            ),
        }],
        "sources": [{
            "reference": data["filename"],
            "source_id": "WORKBOOK-1",
            "purpose": "Single source of cement benchmark reference data",
            "sha256": source_sha256,
            "limitations": "Workbook classifications and source conditions are retained; values are not relabelled as independently verified.",
        }],
        "warnings": warnings,
        "missing_inputs": missing_inputs,
        "results": {
            "case_id": "EXCEL_CEMENT_BENCHMARK",
            "case_name": "Modern dry-process cement TVSA benchmark",
            "source_metadata": {
                "source_filename": data["filename"],
                "source_sha256": source_sha256,
                "worksheet_names": data["worksheet_names"],
            },
            "parameters": parameters,
            "calculations": parameters,
        },
    }
    if scenario_mode:
        benchmark_items = {
            "3.9a",
            "5.1a",
            "5.3b",
            "5.5",
            "5.6",
            "5.7c",
            "5.9",
            "5.10",
            "5.11",
            "5.12",
            "7.2",
            "7.6b",
            "7.7",
            "7.10",
        }
        reference_values = [
            field
            for worksheet in imported.get("worksheet_values", [])
            for field in worksheet.get("fields", [])
            if field.get("source", {}).get("item_code") in benchmark_items
        ]
        context = snapshot.get("scenario_context")
        context = context if isinstance(context, dict) else {}
        source = snapshot.get("source")
        source_name = source.get("name") if isinstance(source, dict) else None
        response["method"]["scope"] = (
            "Scenario-specific conventional engineering calculations from the persisted "
            "project snapshot; workbook benchmark values remain separate references."
        )
        response["results"]["case_id"] = "PROJECT_CEMENT_SCENARIO"
        response["results"]["case_name"] = context.get(
            "scenario_name",
            source_name or "Project cement scenario",
        )
        response["results"]["source_metadata"].update({
            "dataset_id": imported.get("dataset_id"),
            "source_scope": "active project scenario snapshot",
        })
        response["results"]["benchmark_reference"] = {
            "dataset_id": imported.get("dataset_id"),
            "workbook_name": imported.get("workbook_name"),
            "content_sha256": imported.get("content_sha256"),
            "classification": "unverified_benchmark",
            "values": reference_values,
            "note": (
                "These workbook records are retained as references. Scenario calculations "
                "use the persisted scenario inputs and selected capture target."
            ),
        }
        response["warnings"].append(
            "Uploaded workbook benchmark values are used only through the persisted scenario snapshot; "
            "the fixed project-root workbook is not used for this calculation run."
        )
    return response


def calculate_benchmark_cement_case(snapshot: dict[str, Any]) -> dict[str, Any]:
    return calculate_cement_benchmark_case(snapshot)
