from __future__ import annotations

import re
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any
import zipfile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException


_NORMALIZE = re.compile(r"[^a-z0-9]+")


class WorkbookImportError(ValueError):
    pass
_SHEETS = {
    "plantfluegas": ("Plant & Flue Gas", "plant_flue_gas"),
    "technologyadsorbent": ("Technology & Adsorbent", "technology_adsorbent"),
    "energyutilities": ("Energy Analysis", "energy_analysis"),
    "equipmentdesign": ("Equipment Design", "equipment_design"),
    "economicassumptions": ("Economic Analysis", "economic_analysis"),
    "environmentalfactors": ("Environmental Analysis", "environmental_analysis"),
    "scenariocomparison": ("Scenario Comparison", "scenario_comparison"),
    "datanotes": ("Workbook Notes", "workbook_notes"),
    "1materialproperties": ("Technology & Adsorbent", "technology_adsorbent"),
    "2adsorptionkinetics": ("Technology & Adsorbent", "technology_adsorbent"),
    "3plantfluegas": ("Plant & Flue Gas", "plant_flue_gas"),
    "4processequipment": ("Equipment Design", "equipment_design"),
    "5teafinancials": ("Economic Analysis", "economic_analysis"),
    "6mlvalidationdata": ("Excluded research data", "excluded"),
    "7energyheatbalance": ("Energy Analysis", "energy_analysis"),
}
_MASTER_SHEETS = {
    "index": ("Workbook Notes", "workbook_notes"),
    "assumptionsregister": ("Workbook Notes", "workbook_notes"),
    "completenessmatrix": ("Workbook Notes", "workbook_notes"),
    "moduledatamapping": ("Workbook Notes", "workbook_notes"),
    "01plantbasis": ("Plant & Flue Gas", "plant_flue_gas"),
    "01fluegascomp": ("Plant & Flue Gas", "plant_flue_gas"),
    "01plantemissions": ("Plant & Flue Gas", "plant_flue_gas"),
    "02technologies": ("Technology & Adsorbent", "technology_adsorbent"),
    "02techscreening": ("Technology & Adsorbent", "technology_adsorbent"),
    "03materialssolvents": ("Technology & Adsorbent", "technology_adsorbent"),
    "03materialranking": ("Technology & Adsorbent", "technology_adsorbent"),
    "04processconfigs": ("Equipment Design", "equipment_design"),
    "04massbalance": ("Plant & Flue Gas", "plant_flue_gas"),
    "04energybalance": ("Energy Analysis", "energy_analysis"),
    "05equipmentdesign": ("Equipment Design", "equipment_design"),
    "06utilities": ("Energy Analysis", "energy_analysis"),
    "07capexbreakdown": ("Economic Analysis", "economic_analysis"),
    "07opexbreakdown": ("Economic Analysis", "economic_analysis"),
    "07teasummary": ("Economic Analysis", "economic_analysis"),
    "08lcafactors": ("Environmental Analysis", "environmental_analysis"),
    "08lcaresults": ("Environmental Analysis", "environmental_analysis"),
    "09scenarios": ("Scenario Comparison", "scenario_comparison"),
    "09sensitivityvars": ("Scenario Comparison", "scenario_comparison"),
    "09optimizervars": ("Scenario Comparison", "scenario_comparison"),
    "09optimizeroutcomes": ("Scenario Comparison", "scenario_comparison"),
    "10pilotplant": ("Equipment Design", "equipment_design"),
    "11equations": ("Excluded research data", "excluded"),
    "11testcases": ("Excluded research data", "excluded"),
    "12pfdnodes": ("Equipment Design", "equipment_design"),
    "12pfdstreams": ("Equipment Design", "equipment_design"),
    "12plant3dlayout": ("Equipment Design", "equipment_design"),
    "validationtestresults": ("Excluded research data", "excluded"),
}
_FIELD_TARGETS: dict[str, dict[str, tuple[str, str, str]]] = {
    "plant_flue_gas": {
        "industry": ("process_source.industry_code", "text", "compatible"),
        "annualcementproduction": ("process_source.metadata_values.annual_cement_production", "number", "compatible"),
        "operatinghours": ("process_configuration.operating_conditions.operating_hours_per_year", "number", "compatible"),
        "fluegasflowrate": ("gas_stream.conditions.gas_flow_rate", "number", "basis_mismatch"),
        "co2concentration": ("gas_stream.components.co2", "number", "process_basis_conversion"),
        "n2concentration": ("gas_stream.components.n2", "number", "process_basis_conversion"),
        "o2concentration": ("gas_stream.components.o2", "number", "process_basis_conversion"),
        "so2concentration": ("gas_stream.components.so2", "number", "process_basis_conversion"),
        "noxconcentration": ("gas_stream.components.nox", "number", "process_basis_conversion"),
        "gastemperature": ("gas_stream.conditions.operating_temperature", "number", "compatible"),
        "gaspressure": ("gas_stream.conditions.total_pressure", "number", "compatible"),
        "gasbasis": ("gas_stream.composition_basis", "text", "compatible"),
        "co2capturetarget": ("workbook_import.worksheet_values.plant_flue_gas.base_case_capture_target_reference", "number", "metadata_only"),
    },
    "technology_adsorbent": {
        "capturetechnology": ("process_configuration.technology_code", "text", "compatible"),
        "adsorbent": ("material.name", "text", "compatible"),
        "aminetype": ("material.properties.amine_type", "text", "compatible"),
        "support": ("material.properties.support", "text", "compatible"),
        "processconfiguration": ("process_configuration.name", "text", "compatible"),
        "adsorptiontemperature": ("process_configuration.operating_conditions.adsorption_temperature", "number", "compatible"),
        "adsorptionpressure": ("process_configuration.operating_conditions.adsorption_pressure", "number", "compatible"),
        "desorptiontemperature": ("process_configuration.operating_conditions.desorption_temperature", "number", "compatible"),
        "desorptionpressure": ("process_configuration.operating_conditions.desorption_pressure", "number", "compatible"),
        "workingcapacity": ("material.properties.working_capacity", "number", "compatible"),
        "adsorbentbulkdensity": ("material.properties.bulk_density", "number", "compatible"),
        "particlediameter": ("material.properties.particle_diameter", "number", "compatible"),
        "bedvoidfraction": ("material.properties.bed_void_fraction", "number", "compatible"),
        "numberofbeds": ("process_configuration.cycle_metadata.number_of_beds", "integer", "compatible"),
    },
    "energy_analysis": {
        "thermalregenerationduty": ("phase3.energy.specific_thermal_mj_per_tonne_captured", "number", "phase3_energy"),
        "electricalconsumption": ("phase3.energy.specific_electricity_kwh_per_tonne_captured", "number", "phase3_energy"),
        "heatingutility": ("phase3.energy.heating_utility", "text", "metadata_only"),
        "coolingutility": ("phase3.energy.cooling_utility", "text", "metadata_only"),
        "heatrecoveryfraction": ("phase3.energy.heat_recovery_fraction", "number", "metadata_only"),
        "electricitysource": ("phase3.energy.electricity_source", "text", "metadata_only"),
        "steamsource": ("phase3.energy.steam_source", "text", "metadata_only"),
    },
    "equipment_design": {
        "adsorbertype": ("phase3.equipment.adsorber_type", "text", "metadata_only"),
        "numberofadsorbers": ("phase3.equipment.number_of_adsorbers", "integer", "metadata_only"),
        "vesseldesignpressure": ("phase3.equipment.vessel_design_pressure", "number", "metadata_only"),
        "vesseldesigntemperature": ("phase3.equipment.vessel_design_temperature", "number", "metadata_only"),
        "vesselmaterial": ("phase3.equipment.vessel_material", "text", "metadata_only"),
        "corrosionallowance": ("phase3.equipment.corrosion_allowance", "number", "metadata_only"),
        "particlediameter": ("phase3.equipment.particle_diameter", "number", "metadata_only"),
        "bedvoidfraction": ("phase3.equipment.bed_void_fraction", "number", "metadata_only"),
    },
    "economic_analysis": {
        "currency": ("phase3.tea.currency", "text", "compatible"),
        "totalinstalledcapex": ("phase3.tea.total_installed_capex", "number", "metadata_only"),
        "annualfixedopex": ("phase3.tea.annual_fixed_opex", "number", "metadata_only"),
        "electricityprice": ("phase3.energy.electricity_price", "number", "phase3_energy"),
        "thermalenergyprice": ("phase3.energy.heating_price", "number", "phase3_energy"),
        "adsorbentprice": ("phase3.tea.adsorbent_price", "number", "metadata_only"),
        "adsorbentlifetime": ("phase3.tea.adsorbent_lifetime_years", "number", "metadata_only"),
        "projectlifetime": ("phase3.tea.plant_lifetime_years", "number", "compatible"),
        "discountrate": ("phase3.tea.discount_rate_fraction", "number", "unit_conversion"),
        "annualmaintenance": ("phase3.tea.annual_maintenance_rate", "number", "metadata_only"),
        "co2transportationcost": ("phase3.tea.co2_transportation_cost", "number", "metadata_only"),
        "co2storagecost": ("phase3.tea.co2_storage_cost", "number", "metadata_only"),
    },
    "environmental_analysis": {
        "gridelectricityemissionfactor": ("phase3.energy.electricity_emission_factor", "number", "provenance_missing"),
        "naturalgasheatemissionfactor": ("phase3.environmental.natural_gas_heat_emission_factor", "number", "provenance_missing"),
        "co2transportemissionfactor": ("phase3.environmental.co2_transport_emission_factor", "number", "provenance_missing"),
        "co2storageleakageassumption": ("phase3.environmental.co2_storage_leakage_fraction", "number", "metadata_only"),
        "environmentalassessmentperiod": ("phase3.environmental.assessment_period_years", "number", "metadata_only"),
    },
}
_ITEM_TARGETS: dict[str, dict[str, tuple[str, str, str]]] = {
    "technology_adsorbent": {
        "1.1": ("material.properties.support", "text", "compatible"),
        "1.2": ("material.properties.amine_type", "text", "compatible"),
        "1.3": ("material.properties.amine_loading", "number", "compatible"),
        "1.5a": ("material.properties.particle_diameter", "number", "compatible"),
        "1.5b": ("material.properties.bulk_density", "number", "compatible"),
        "1.5d": ("material.properties.bed_void_fraction", "number", "compatible"),
        "2.1a": ("material.properties.capacity_at_40c", "number", "metadata_only"),
        "2.1b": ("material.properties.capacity_at_60c", "number", "metadata_only"),
        "2.1c": ("material.properties.capacity_at_80c", "number", "metadata_only"),
        "2.1d": ("material.properties.capacity_at_100c", "number", "metadata_only"),
        "2.7": ("material.properties.working_capacity", "number", "compatible"),
    },
    "plant_flue_gas": {
        "3.1": ("process_source.industry_code", "text", "compatible"),
        "3.2a": ("process_source.metadata_values.design_clinker_capacity", "number", "metadata_only"),
        "3.2b": ("process_source.metadata_values.annual_cement_production", "number", "compatible"),
        "3.3": ("process_source.metadata_values.emission_source", "text", "metadata_only"),
        "3.4a": ("process_source.metadata_values.co2_inlet_mass_flow", "number", "compatible"),
        "3.4b": ("process_source.metadata_values.annual_co2_emissions", "number", "compatible"),
        "3.5a": ("gas_stream.components.co2", "number", "process_basis_conversion"),
        "3.5b": ("gas_stream.components.n2", "number", "process_basis_conversion"),
        "3.5c": ("gas_stream.components.o2", "number", "process_basis_conversion"),
        "3.5d": ("gas_stream.components.h2o", "number", "process_basis_conversion"),
        "3.6a": ("gas_stream.conditions.gas_flow_rate", "number", "basis_mismatch"),
        "3.6b": ("gas_stream.conditions.actual_gas_flow_rate", "number", "metadata_only"),
        "3.7a": ("gas_stream.conditions.operating_temperature_range", "text", "metadata_only"),
        "3.7b": ("gas_stream.conditions.stack_base_pressure", "number", "metadata_only"),
        "3.7c": ("gas_stream.conditions.gas_physical_properties", "text", "metadata_only"),
        "3.9a": ("process_scenarios.operating_overrides.co2_capture_fraction", "number", "compatible"),
    },
    "equipment_design": {
        "4.1": ("process_configuration.name", "text", "compatible"),
        "4.2a": ("phase3.equipment.vessel_dimensions", "text", "metadata_only"),
        "4.2b": ("process_configuration.cycle_metadata.bed_volume_and_count", "text", "metadata_only"),
        "4.3": ("material.properties.bed_packing_and_inventory", "text", "metadata_only"),
        "4.4": ("phase3.equipment.hydraulics_reference", "text", "metadata_only"),
        "4.5": ("process_configuration.cycle_metadata.schedule", "text", "metadata_only"),
        "4.6": ("process_configuration.operating_conditions.regeneration", "text", "metadata_only"),
        "4.7a": ("phase3.equipment.pre_cooler_duty", "text", "metadata_only"),
        "4.7b": ("phase3.equipment.heat_recovery_reference", "text", "metadata_only"),
        "4.8a": ("phase3.equipment.blower_reference", "text", "metadata_only"),
        "4.8b": ("phase3.equipment.vacuum_pump_reference", "text", "metadata_only"),
        "4.8c": ("phase3.equipment.compression_reference", "text", "metadata_only"),
    },
    "economic_analysis": {
        "5.1a": ("phase3.carbon.annual_capture_benchmark", "number", "metadata_only"),
        "5.1b": ("phase3.tea.plant_lifetime_years", "number", "compatible"),
        "5.1c": ("phase3.tea.operating_hours_per_year", "text", "compatible"),
        "5.2": ("phase3.tea.equipment_capex", "number", "metadata_only"),
        "5.3a": ("phase3.tea.installation_capex", "number", "metadata_only"),
        "5.3b": ("phase3.tea.total_installed_capex", "number", "metadata_only"),
        "5.4a": ("phase3.tea.initial_adsorbent_cost", "number", "metadata_only"),
        "5.4b": ("phase3.tea.adsorbent_replacement_opex", "number", "metadata_only"),
        "5.5": ("phase3.energy.electricity_cost_reference", "text", "metadata_only"),
        "5.6": ("phase3.energy.thermal_cost_reference", "text", "metadata_only"),
        "5.7c": ("phase3.tea.annual_fixed_opex", "number", "metadata_only"),
        "5.9": ("phase3.tea.discount_rate_fraction", "text", "compatible"),
        "5.10": ("phase3.energy.electricity_emission_factor", "text", "provenance_missing"),
        "5.11": ("phase3.carbon.net_avoided_benchmark", "text", "metadata_only"),
        "5.12": ("phase3.tea.lcoc_benchmark", "text", "metadata_only"),
    },
    "energy_analysis": {
        "7.1": ("phase3.energy.heat_of_adsorption_reference", "text", "metadata_only"),
        "7.2": ("phase3.energy.adsorbent_heat_capacity_reference", "text", "metadata_only"),
        "7.3a": ("phase3.energy.flue_gas_heat_capacity_reference", "text", "metadata_only"),
        "7.3b": ("phase3.energy.co2_heat_capacity_reference", "text", "metadata_only"),
        "7.4": ("phase3.energy.adsorbent_mass_reference", "text", "metadata_only"),
        "7.5": ("phase3.energy.regeneration_conditions_reference", "text", "metadata_only"),
        "7.6a": ("phase3.energy.steam_conditions_reference", "text", "metadata_only"),
        "7.6b": ("phase3.energy.steam_flow_reference", "text", "metadata_only"),
        "7.7": ("phase3.energy.regeneration_duty_reference", "text", "metadata_only"),
        "7.10": ("phase3.energy.full_scale_electricity_reference", "text", "metadata_only"),
    },
}
_SCENARIO_TARGET = "process_scenarios.operating_overrides.co2_capture_fraction"


def _key(value: Any) -> str:
    return _NORMALIZE.sub("", str(value).strip().casefold())


def _cell_value(value: Any) -> str | int | float | bool | None:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, float) and not Decimal(str(value)).is_finite():
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _classification(note: str) -> str:
    normalized = note.casefold()
    if "assum" in normalized or "illustrative" in normalized:
        return "engineering_assumption"
    return "user_input"


def _valid_value(value: Any, expected: str) -> bool:
    if value is None or isinstance(value, str) and not value.strip():
        return False
    if expected == "text":
        return isinstance(value, str) and bool(value.strip())
    if isinstance(value, bool):
        return False
    try:
        numeric = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return False
    return numeric.is_finite() and (expected != "integer" or numeric == numeric.to_integral_value())


def _layout(row: tuple[Any, ...]) -> str | None:
    cells = [_key(value) for value in row[:4]]
    if len(cells) >= 2 and cells[0] in {"input", "parameter"} and cells[1] == "value":
        return "key_value"
    if len(cells) >= 2 and cells[0] == "item" and cells[1] == "description":
        return "notes"
    if len(cells) >= 2 and cells[0] in {"item", "itemnumber", "itemno"} and cells[1]:
        return "item_table"
    if len(cells) >= 2 and cells[0] == "scenario" and cells[1] in {
        "capturetarget",
        "capturetargetpercent",
    }:
        return "scenarios"
    return None


def _column_name(header: tuple[Any, ...], index: int) -> str:
    if index < len(header) and header[index] is not None:
        return str(header[index]).strip()
    return f"Column {index + 1}"


def _item_numeric_value(item_code: str, raw_value: Any) -> Any:
    if not isinstance(raw_value, str):
        return raw_value
    if item_code == "3.6a":
        primary_flow = re.match(r"\s*([\d,]+(?:\.\d+)?)", raw_value)
        if primary_flow:
            return float(primary_flow.group(1).replace(",", ""))
    if item_code == "3.5a":
        wet = re.search(r"([\d,]+(?:\.\d+)?)\s*vol%\s*\(Wet basis\)", raw_value, re.IGNORECASE)
        if wet:
            return float(wet.group(1).replace(",", ""))
    if item_code == "1.5a":
        nominal_particle = re.search(
            r"Cylindrical extrudates:\s*([\d,]+(?:\.\d+)?)\s*mm",
            raw_value,
            re.IGNORECASE,
        )
        if nominal_particle:
            return float(nominal_particle.group(1).replace(",", ""))
    nominal = re.search(
        r"Nominal:\s*([\d,]+(?:\.\d+)?)",
        raw_value,
        re.IGNORECASE,
    )
    match = nominal or re.match(r"\s*([\d,]+(?:\.\d+)?)", raw_value)
    if match is None:
        return None
    return float(match.group(1).replace(",", ""))


def _item_field_mapping(module_key: str, item_code: str) -> tuple[str, str, str] | None:
    if module_key == "excluded":
        return None
    return _ITEM_TARGETS.get(module_key, {}).get(item_code)


def _master_classification(source_type: Any, data_status: Any, module_key: str) -> tuple[str, str]:
    joined = f"{source_type or ''} {data_status or ''}".casefold()
    if module_key == "excluded":
        return "unverified_benchmark", "excluded"
    if "user_input" in joined:
        return "user_input", "user_supplied"
    if "source_verified" in joined or "standard_definition" in joined:
        return "published_experimental_data", "user_supplied"
    if "calculated" in joined:
        return "calculated_value", "scenario_assumption"
    if "assumed" in joined or "assumption" in joined or "synthetic" in joined:
        return "engineering_assumption", "scenario_assumption"
    return "engineering_assumption", "scenario_assumption"


def _inspect_master_database_workbook(
    formula_book: Any,
    value_book: Any,
    workbook_name: str,
    dataset_id: str,
    content_sha256: str,
) -> dict[str, Any]:
    worksheets: list[dict[str, Any]] = []
    warnings: list[str] = []
    for formula_sheet in formula_book.worksheets:
        value_sheet = value_book[formula_sheet.title]
        sheet_key = _key(formula_sheet.title)
        module, module_key = _MASTER_SHEETS.get(sheet_key, ("Unmapped worksheet", "unmapped"))
        rows = [
            row
            for row in value_sheet.iter_rows(values_only=True)
            if any(value is not None and (not isinstance(value, str) or value.strip()) for value in row)
        ]
        fields: list[dict[str, Any]] = []
        raw_rows: list[dict[str, Any]] = []
        if not rows:
            warnings.append(f"{formula_sheet.title}: worksheet is empty.")
            worksheets.append({
                "sheet_name": formula_sheet.title,
                "module": module,
                "module_key": module_key,
                "row_count": 0,
                "field_count": 0,
                "fields": fields,
                "raw_rows": raw_rows,
            })
            continue
        headers = [str(cell or f"col_{idx}").strip() for idx, cell in enumerate(rows[0], start=1)]
        header_keys = [_key(cell) for cell in headers]
        is_kv = "parametername" in header_keys and "value" in header_keys
        for row_number, row in enumerate(rows[1:], start=2):
            row_dict = {
                headers[idx]: _cell_value(row[idx] if idx < len(row) else None)
                for idx in range(len(headers))
            }
            raw_rows.append({"row_number": row_number, **row_dict})
            if is_kv:
                param_name = str(row_dict.get(headers[header_keys.index("parametername")]) or "").strip()
                raw_val = row_dict.get(headers[header_keys.index("value")])
                unit_val = row_dict.get(headers[header_keys.index("unit")]) if "unit" in header_keys else None
                data_status = row_dict.get(headers[header_keys.index("datastatus")]) if "datastatus" in header_keys else None
                source_type = row_dict.get(headers[header_keys.index("sourcetype")]) if "sourcetype" in header_keys else None
                classification, verification = _master_classification(source_type, data_status, module_key)
                mapped_val = raw_val
                if isinstance(raw_val, str):
                    try:
                        mapped_val = float(raw_val)
                    except ValueError:
                        mapped_val = raw_val
                target_prefix = (
                    "master_database"
                    if module_key != "excluded"
                    else None
                )
                fields.append({
                    "row_number": row_number,
                    "input_label": param_name or f"Row {row_number}",
                    "value": raw_val,
                    "unit": unit_val,
                    "data_status": str(data_status) if data_status is not None else None,
                    "module": module,
                    "worksheet_name": formula_sheet.title,
                    "target_field": f"{target_prefix}.{sheet_key}.{param_name}" if target_prefix and param_name else None,
                    "status": "unmapped" if module_key == "excluded" else ("missing" if raw_val is None else "mapped"),
                    "issue": "Excluded research/test table retained for validation only." if module_key == "excluded" else (None if raw_val is not None else "Missing parameter value."),
                    "calculation_compatibility": "unavailable" if module_key == "excluded" else "compatible",
                    "conversion_note": None,
                    "item_code": str(row_dict.get(headers[0]) or ""),
                    "source_column": "value",
                    "source_column_index": header_keys.index("value"),
                    "source_basis": str(row_dict.get("operating_conditions") or row_dict.get("assumption_level") or ""),
                    "source_reference": str(row_dict.get("notes") or source_type or ""),
                    "mapped_value": mapped_val,
                    "data_classification": classification,
                    "verification_status": verification,
                })
            else:
                label = str(
                    row_dict.get("name")
                    or row_dict.get("component")
                    or row_dict.get("cost_item")
                    or row_dict.get("source")
                    or row_dict.get("Description")
                    or row_dict.get("Module")
                    or row_dict.get("Domain_Folder")
                    or row_dict.get(headers[0])
                    or f"Row {row_number}"
                )
                data_status = row_dict.get("data_status") or row_dict.get("Confidence_Status")
                source_type = row_dict.get("source_type")
                classification, verification = _master_classification(source_type, data_status, module_key)
                fields.append({
                    "row_number": row_number,
                    "input_label": label,
                    "value": row_dict.get("value") if "value" in row_dict else row_dict.get(headers[min(2, len(headers) - 1)]),
                    "unit": row_dict.get("unit") or row_dict.get("mw_unit") or row_dict.get("consumption_unit"),
                    "data_status": str(data_status) if data_status is not None else None,
                    "module": module,
                    "worksheet_name": formula_sheet.title,
                    "target_field": None if module_key == "excluded" else f"master_database.{sheet_key}.{_key(label)}",
                    "status": "unmapped" if module_key == "excluded" else "mapped",
                    "issue": "Excluded test/equation record." if module_key == "excluded" else None,
                    "calculation_compatibility": "unavailable" if module_key == "excluded" else "compatible",
                    "conversion_note": None,
                    "item_code": str(row_dict.get(headers[0]) or ""),
                    "source_column": headers[0],
                    "source_column_index": 0,
                    "source_basis": str(row_dict.get("notes") or row_dict.get("basis") or ""),
                    "source_reference": str(row_dict.get("equation") or row_dict.get("boundary") or ""),
                    "mapped_value": row_dict,
                    "data_classification": classification,
                    "verification_status": verification,
                })
        worksheets.append({
            "sheet_name": formula_sheet.title,
            "module": module,
            "module_key": module_key,
            "row_count": max(len(rows) - 1, 0),
            "field_count": len(fields),
            "fields": fields,
            "raw_rows": raw_rows,
        })

    all_fields = [field for worksheet in worksheets for field in worksheet["fields"]]
    return {
        "dataset_id": dataset_id,
        "workbook_name": workbook_name,
        "content_sha256": content_sha256,
        "workbook_schema": "master_engineering_database",
        "worksheet_count": len(worksheets),
        "worksheets_read": len(worksheets),
        "recognized_field_count": sum(field["target_field"] is not None for field in all_fields),
        "unmapped_field_count": sum(field["status"] == "unmapped" for field in all_fields),
        "missing_value_count": sum(field["status"] == "missing" for field in all_fields),
        "invalid_value_count": sum(field["status"] == "invalid" for field in all_fields),
        "worksheets": worksheets,
        "warnings": warnings,
        "calculation_notes": [
            "Detected CARBONWISE Master Engineering Database multi-sheet schema (01_Plant_Basis, 01_Flue_Gas_Comp, 09_Scenarios, utilities, TEA, LCA, and PFD layout).",
            "User-input plant basis values retain source_type USER_INPUT provenance; synthetic assumptions and calculated benchmarks remain labeled separately.",
        ],
    }


def inspect_engineering_workbook(
    content: bytes,
    workbook_name: str,
    dataset_id: str,
    content_sha256: str,
) -> dict[str, Any]:
    formula_book = None
    try:
        formula_book = load_workbook(
            BytesIO(content), data_only=False, read_only=True, keep_links=False
        )
        value_book = load_workbook(
            BytesIO(content), data_only=True, read_only=True, keep_links=False
        )
    except (
        InvalidFileException,
        KeyError,
        OSError,
        ParseError,
        TypeError,
        ValueError,
        zipfile.BadZipFile,
    ) as error:
        if formula_book is not None:
            formula_book.close()
        raise WorkbookImportError("The stored XLSX workbook could not be read safely.") from error
    sheet_keys = {_key(ws.title) for ws in formula_book.worksheets}
    if "01plantbasis" in sheet_keys and "01fluegascomp" in sheet_keys:
        try:
            return _inspect_master_database_workbook(
                formula_book,
                value_book,
                workbook_name,
                dataset_id,
                content_sha256,
            )
        finally:
            formula_book.close()
            value_book.close()
    worksheets: list[dict[str, Any]] = []
    warnings: list[str] = []
    try:
        for formula_sheet in formula_book.worksheets:
            value_sheet = value_book[formula_sheet.title]
            module, module_key = _SHEETS.get(
                _key(formula_sheet.title),
                ("Unmapped worksheet", "unmapped"),
            )
            fields: list[dict[str, Any]] = []
            row_iterator = enumerate(
                zip(
                    formula_sheet.iter_rows(values_only=False),
                    value_sheet.iter_rows(values_only=True),
                ),
                start=1,
            )
            header_row: tuple[Any, ...] | None = None
            header_row_number = 0
            data_row_count = 0
            preamble: list[tuple[int, tuple[Any, ...]]] = []
            layout = None
            for row_number, (_, values) in row_iterator:
                nonempty = any(
                    value is not None and (not isinstance(value, str) or value.strip())
                    for value in values
                )
                if not nonempty:
                    continue
                candidate = _layout(values)
                if candidate is not None:
                    header_row = values
                    header_row_number = row_number
                    layout = candidate
                    break
                preamble.append((row_number, values))
            if header_row is None:
                if not preamble:
                    warnings.append(f"{formula_sheet.title}: worksheet is empty.")
                else:
                    warnings.append(
                        f"{formula_sheet.title}: worksheet layout was not recognized; values are preserved as unmapped."
                    )

                def preserve_unknown(row_number: int, values: tuple[Any, ...]) -> None:
                    nonlocal data_row_count
                    if not any(value is not None for value in values):
                        return
                    data_row_count += 1
                    fields.append({
                        "row_number": row_number,
                        "input_label": f"Row {row_number}",
                        "value": [_cell_value(value) for value in values],
                        "unit": None,
                        "data_status": None,
                        "module": module,
                        "target_field": None,
                        "status": "unmapped",
                        "issue": "No supported field header was found; review this row manually.",
                        "calculation_compatibility": "unavailable",
                        "conversion_note": None,
                        "item_code": None,
                        "source_column": None,
                        "source_column_index": None,
                        "source_basis": None,
                        "source_reference": None,
                        "mapped_value": None,
                        "data_classification": "unverified_benchmark",
                        "verification_status": "unverified",
                    })

                for row_number, values in preamble:
                    preserve_unknown(row_number, values)
                for row_number, (_, values) in row_iterator:
                    preserve_unknown(row_number, values)
            else:
                for row_number, (formula_row, row) in row_iterator:
                    if not any(value is not None and (not isinstance(value, str) or value.strip()) for value in row):
                        continue
                    data_row_count += 1
                    if layout == "item_table":
                        item_code = str(row[0]).strip() if row and row[0] is not None else ""
                        label = row[1] if len(row) > 1 else None
                        mapping = _item_field_mapping(module_key, item_code)
                        if module_key == "energy_analysis":
                            value_columns = (2, 3, 4)
                            unit = row[5] if len(row) > 5 else None
                            source_basis = None
                            source_reference = row[6] if len(row) > 6 else None
                            contexts = [
                                (index, row[index] if index < len(row) else None)
                                for index in value_columns
                            ]
                        else:
                            value_columns = (2,)
                            unit = row[3] if len(row) > 3 else None
                            source_basis = row[4] if len(row) > 4 else None
                            source_reference = row[5] if len(row) > 5 else None
                            contexts = [(2, row[2] if len(row) > 2 else None)]
                        for value_index, raw_value in contexts:
                            if raw_value is None or (
                                isinstance(raw_value, str) and not raw_value.strip()
                            ):
                                continue
                            expected = mapping[1] if mapping else "text"
                            mapped_value = (
                                _item_numeric_value(item_code, raw_value)
                                if expected in {"number", "integer"}
                                else raw_value
                            )
                            if module_key == "energy_analysis":
                                context = _column_name(header_row, value_index)
                                field_label = f"{label} — {context}"
                                target = (
                                    f"workbook_import.worksheet_values.energy_analysis."
                                    f"{_key(item_code)}.{_key(context)}"
                                )
                                compatibility = "metadata_only"
                                status = "mapped"
                                issue = "Preserved as a distinct lab, pilot, or full-scale reference; not merged into project operating data."
                            elif module_key == "excluded":
                                field_label = str(label or item_code)
                                target = None
                                compatibility = "unavailable"
                                status = "unmapped"
                                issue = "Research/validation dataset content is retained but excluded from engineering inputs."
                            elif mapping is None:
                                field_label = str(label or item_code)
                                target = None
                                compatibility = "unavailable"
                                status = "unmapped"
                                issue = "No confident existing CARBONWISE field mapping exists for this workbook item."
                            else:
                                target, expected, compatibility = mapping
                                field_label = str(label or item_code)
                                if expected in {"number", "integer"} and mapped_value is None:
                                    status, issue = "invalid", f"Could not select a single {expected} value without an unsupported assumption."
                                elif not _valid_value(mapped_value, expected):
                                    status, issue = "invalid", f"Expected a {expected} value."
                                else:
                                    status, issue = "mapped", None
                                if compatibility == "metadata_only":
                                    target = (
                                        f"workbook_import.worksheet_values.{module_key}."
                                        f"{_key(item_code)}"
                                    )
                                if item_code == "3.6a":
                                    issue = "The primary 340,000 Nm³/h value is retained; the nominal 94.4 Nm³/s alternative is not substituted."
                                elif item_code == "3.7b":
                                    issue = "Stack-base pressure is retained as metadata; bed operating pressure is not confirmed."
                                elif item_code == "3.7a":
                                    issue = "Temperature range is retained; no midpoint is selected as an operating measurement."
                            note = source_basis
                            if module_key == "energy_analysis":
                                note = _column_name(header_row, value_index)
                            if mapping and mapping[1] in {"number", "integer"} and (
                                _key(item_code) in {"3.4a", "3.4b", "3.5a", "3.5b", "3.5c", "3.5d", "3.6a", "3.6b", "3.9a"}
                            ):
                                field_classification = "unverified_benchmark"
                                verification_status = "unverified"
                            elif (
                                module_key == "economic_analysis"
                                and str(item_code or "") in {
                                    "5.1b", "5.1c", "5.2", "5.3a", "5.3b", "5.4a", "5.4b",
                                    "5.5", "5.6", "5.7a", "5.7b", "5.7c", "5.8", "5.9", "5.10",
                                }
                            ) or any(term in str(source_basis or "").casefold() for term in ("assum", "illustrative")):
                                field_classification = "engineering_assumption"
                                verification_status = "scenario_assumption"
                            elif (
                                module_key == "energy_analysis"
                                and value_index in {2, 3}
                                and source_reference
                            ):
                                field_classification = "published_experimental_data"
                                verification_status = "unverified"
                            else:
                                field_classification = "unverified_benchmark"
                                verification_status = "unverified"
                            fields.append({
                                "row_number": row_number,
                                "worksheet_name": formula_sheet.title,
                                "input_label": field_label,
                                "value": _cell_value(raw_value),
                                "mapped_value": _cell_value(mapped_value),
                                "unit": _cell_value(unit),
                                "data_status": _cell_value(note),
                                "module": module,
                                "target_field": target,
                                "status": status,
                                "issue": issue,
                                "calculation_compatibility": compatibility,
                                "conversion_note": None,
                                "item_code": item_code,
                                "source_column": _column_name(header_row, value_index),
                                "source_column_index": value_index + 1,
                                "source_basis": _cell_value(source_basis),
                                "source_reference": _cell_value(source_reference),
                                "data_classification": field_classification,
                                "verification_status": verification_status,
                            })
                        continue
                    if layout == "scenarios":
                        label = row[0] if row else None
                        value = row[1] if len(row) > 1 else None
                        unit = "%"
                        note = ""
                        mapping = (_SCENARIO_TARGET, "number", "compatible")
                    elif layout == "notes":
                        label = row[0] if row else None
                        value = row[1] if len(row) > 1 else None
                        unit = None
                        note = ""
                        mapping = ("workbook_import.notes", "text", "metadata_only")
                    else:
                        label = row[0] if row else None
                        value = row[1] if len(row) > 1 else None
                        unit = row[2] if layout == "key_value" and len(row) > 2 else None
                        note = str(row[3]) if layout == "key_value" and len(row) > 3 and row[3] is not None else ""
                        mapping = _FIELD_TARGETS.get(module_key, {}).get(_key(label))

                    source_cell = formula_row[1] if len(formula_row) > 1 else None
                    if source_cell is not None and source_cell.data_type == "f" and value is None:
                        status, issue = "invalid", "Formula has no cached value; it was not evaluated."
                    elif value is None or isinstance(value, str) and not value.strip():
                        status, issue = "missing", "Value is blank and was not imported."
                    elif mapping is None:
                        status, issue = "unmapped", "No confident existing CARBONWISE field mapping exists for this label."
                    else:
                        target, expected, compatibility = mapping
                        if not _valid_value(value, expected):
                            status, issue = "invalid", f"Expected a {expected} value."
                        elif target == _SCENARIO_TARGET and not (0 <= Decimal(str(value)) <= 100):
                            status, issue = "invalid", "Capture target must be between 0 and 100 percent."
                        else:
                            status, issue = "mapped", None
                    target_field = mapping[0] if mapping else None
                    compatibility = mapping[2] if mapping else "unavailable"
                    if compatibility in {"metadata_only", "provenance_missing"}:
                        target_field = (
                            f"workbook_import.worksheet_values.{module_key}.{_key(label)}"
                        )
                    conversion_note = None
                    if status == "mapped" and compatibility == "unit_conversion" and _key(label) == "discountrate":
                        conversion_note = "The original percentage is preserved; the Phase 3 TEA default uses the equivalent decimal fraction."
                    if status == "mapped" and compatibility == "basis_mismatch":
                        issue = "Stored with its stated unit; the existing calculator requires a different basis and will not convert it automatically."
                    elif status == "mapped" and compatibility == "process_basis_conversion":
                        issue = "The original dry volume/ppmv value and unit are preserved; Process Basis converts this gas-mixture composition to mole fraction."
                    elif status == "mapped" and compatibility == "phase3_energy":
                        issue = "Passed to Phase 3 with its original unit and workbook provenance. Results remain blocked until the scenario's captured CO2 rate is calculable."
                    elif status == "mapped" and _key(label) == "co2capturetarget":
                        issue = "Preserved as a base-case reference only; the Scenario Comparison worksheet defines the scenario-specific targets used in calculations."
                    elif status == "mapped" and compatibility == "metadata_only":
                        issue = "Preserved as module input metadata; no matching calculation field accepts this quantity."
                    elif status == "mapped" and compatibility == "provenance_missing":
                        issue = "Preserved, but the calculator requires source, geography, and reference year metadata that this workbook does not supply."
                    fields.append({
                        "row_number": row_number,
                        "worksheet_name": formula_sheet.title,
                        "input_label": "" if label is None else str(label),
                        "value": _cell_value(value),
                        "unit": _cell_value(unit),
                        "data_status": note or None,
                        "module": module,
                        "target_field": target_field,
                        "status": status,
                        "issue": issue,
                        "calculation_compatibility": compatibility,
                        "conversion_note": conversion_note,
                        "item_code": None,
                        "source_column": _column_name(header_row or (), 1),
                        "source_column_index": 2,
                        "source_basis": note or None,
                        "source_reference": None,
                        "mapped_value": _cell_value(value) if status == "mapped" else None,
                        "data_classification": _classification(note or ""),
                        "verification_status": (
                            "scenario_assumption"
                            if _classification(note or "") == "engineering_assumption"
                            else "user_supplied"
                        ),
                    })
                    if layout == "scenarios":
                        for column_index in range(2, len(header_row or ())):
                            column_name = str((header_row or ())[column_index] or f"Column {column_index + 1}")
                            column_value = row[column_index] if column_index < len(row) else None
                            has_value = (
                                column_value is not None
                                and (not isinstance(column_value, str) or column_value.strip())
                            )
                            fields.append({
                                "row_number": row_number,
                                "input_label": f"{label} - {column_name}",
                                "value": _cell_value(column_value),
                                "unit": None,
                                "data_status": None,
                                "module": module,
                                "target_field": (
                                    f"workbook_import.worksheet_values.{module_key}."
                                    f"{_key(label)}.{_key(column_name)}"
                                ),
                                "status": "mapped" if has_value else "missing",
                                "issue": (
                                    "Preserved as scenario-specific workbook metadata; not passed to calculations."
                                    if has_value
                                    else "No scenario-specific value was supplied."
                                ),
                                "calculation_compatibility": "metadata_only",
                                "conversion_note": None,
                            })
            worksheets.append({
                "sheet_name": formula_sheet.title,
                "module": module,
                "module_key": module_key,
                "row_count": data_row_count,
                "field_count": len(fields),
                "fields": fields,
            })
    finally:
        formula_book.close()
        value_book.close()

    fields = [field for worksheet in worksheets for field in worksheet["fields"]]
    calculation_notes = [
        "Volume-based gas composition can be validated as mole fractions. Converting Nm3/hour to kg/s requires an explicit normal reference temperature, absolute pressure, and molecular weight for every component; this workbook does not supply the normal reference state or those molecular weights.",
        "Specific thermal and electrical energy values, plus compatible utility prices, are passed to the existing Phase 3 energy calculation with their workbook provenance. That calculation requires a calculable captured-CO2 rate, which depends on the missing gas-flow conversion inputs above.",
        "Economic aggregate costs lack the itemized basis, base year, and source traceability required by the TEA calculator.",
        "Environmental factors lack sufficient source/geography/year metadata or use a different emissions basis from the current calculator.",
        "Equipment values explicitly marked illustrative are preserved as assumptions and are not mechanical design results.",
    ]
    plant_capture_target = next(
        (
            field
            for worksheet in worksheets
            if worksheet["module_key"] == "plant_flue_gas"
            for field in worksheet["fields"]
            if _key(field["input_label"]) == "co2capturetarget"
            and field["status"] == "mapped"
        ),
        None,
    )
    base_case_target = next(
        (
            field
            for worksheet in worksheets
            if worksheet["module_key"] == "scenario_comparison"
            for field in worksheet["fields"]
            if _key(field["input_label"]) == "basecase"
            and field["status"] == "mapped"
        ),
        None,
    )
    if plant_capture_target is not None and base_case_target is not None:
        try:
            if Decimal(str(plant_capture_target["value"])) != Decimal(str(base_case_target["value"])):
                calculation_notes.append(
                    "The Plant & Flue Gas capture target differs from the Scenario Comparison Base Case target. "
                    "Scenario-specific values were taken from Scenario Comparison; the plant-sheet value is retained as a reference only."
                )
        except (InvalidOperation, ValueError, TypeError):
            calculation_notes.append(
                "The Plant & Flue Gas capture target could not be compared with the Scenario Comparison Base Case target; "
                "scenario-specific values were taken from Scenario Comparison."
            )

    return {
        "dataset_id": dataset_id,
        "workbook_name": workbook_name,
        "content_sha256": content_sha256,
        "worksheet_count": len(worksheets),
        "worksheets_read": len(worksheets),
        "recognized_field_count": sum(field["target_field"] is not None for field in fields),
        "unmapped_field_count": sum(field["status"] == "unmapped" for field in fields),
        "missing_value_count": sum(field["status"] == "missing" for field in fields),
        "invalid_value_count": sum(field["status"] == "invalid" for field in fields),
        "worksheets": worksheets,
        "warnings": warnings,
        "calculation_notes": calculation_notes,
    }


def imported_workbook_snapshot(preview: dict[str, Any]) -> dict[str, Any]:
    modules: dict[str, list[dict[str, Any]]] = {}
    unmapped: list[dict[str, Any]] = []
    review_fields: list[dict[str, Any]] = []
    worksheet_values: list[dict[str, Any]] = []
    phase3_defaults: dict[str, dict[str, Any]] = {
        "carbon": {},
        "energy": {},
        "tea": {},
    }
    workbook_currency = next(
        (
            field["value"]
            for worksheet in preview["worksheets"]
            if worksheet["module_key"] == "economic_analysis"
            for field in worksheet["fields"]
            if _key(field["input_label"]) == "currency"
            and field["status"] == "mapped"
        ),
        None,
    )
    for worksheet in preview["worksheets"]:
        module = worksheet["module"]
        module_key = worksheet["module_key"]
        worksheet_fields: list[dict[str, Any]] = []
        for field in worksheet["fields"]:
            record = {
                "label": field["input_label"],
                "value": field["value"],
                "unit": field["unit"],
                "data_status": field["data_status"],
                "source": {
                    "workbook": preview["workbook_name"],
                    "worksheet": field.get("worksheet_name", worksheet["sheet_name"]),
                    "row": field["row_number"],
                    "column": field.get("source_column"),
                    "column_index": field.get("source_column_index"),
                    "item_code": field.get("item_code"),
                },
                "source_basis": field.get("source_basis"),
                "source_reference": field.get("source_reference"),
                "mapped_value": field.get("mapped_value"),
                "classification": field.get(
                    "data_classification",
                    _classification(field["data_status"] or ""),
                ),
                "verification_status": field.get(
                    "verification_status",
                    "scenario_assumption"
                    if _classification(field["data_status"] or "") == "engineering_assumption"
                    else "user_supplied",
                ),
                "target_field": field["target_field"],
                "calculation_compatibility": field["calculation_compatibility"],
                "status": field["status"],
                "issue": field["issue"],
            }
            worksheet_fields.append(record)
            if field["status"] != "mapped":
                review_fields.append(record)
            if field["status"] == "unmapped":
                unmapped.append(record)
            elif field["status"] == "mapped":
                modules.setdefault(module_key, []).append(record)
                label_key = _key(field["input_label"])
                if module_key == "plant_flue_gas" and label_key == "operatinghours":
                    phase3_defaults["energy"]["operating_hours_per_year"] = field["value"]
                    phase3_defaults["tea"]["operating_hours_per_year"] = field["value"]
                elif module_key == "economic_analysis":
                    if label_key == "currency":
                        phase3_defaults["tea"]["currency"] = field["value"]
                    elif label_key == "projectlifetime":
                        phase3_defaults["tea"]["plant_lifetime_years"] = field["value"]
                    elif label_key == "discountrate":
                        try:
                            phase3_defaults["tea"]["discount_rate_fraction"] = float(Decimal(str(field["value"])) / Decimal("100"))
                        except (InvalidOperation, ValueError, TypeError):
                            pass
                    elif label_key in {"totalinstalledcapex", "annualfixedopex"}:
                        target = (
                            "total_installed_capex"
                            if label_key == "totalinstalledcapex"
                            else "annual_fixed_opex"
                        )
                        source = (
                            f"{preview['workbook_name']} / {worksheet['sheet_name']} "
                            f"row {field['row_number']}"
                        )
                        phase3_defaults["tea"][target] = {
                            "value": field["value"],
                            "unit": field["unit"],
                            "currency": workbook_currency,
                            "basis": (
                                "total installed CAPEX as reported"
                                if label_key == "totalinstalledcapex"
                                else "annual fixed OPEX as reported"
                            ),
                            "base_year": None,
                            "source": source,
                            "source_reference": source,
                            "data_classification": record["classification"],
                            "data_status": field["data_status"],
                        }
                    elif label_key in {"electricityprice", "thermalenergyprice"}:
                        target = (
                            "electricity_price"
                            if label_key == "electricityprice"
                            else "heating_price"
                        )
                        source = (
                            f"{preview['workbook_name']} / {worksheet['sheet_name']} "
                            f"row {field['row_number']}"
                        )
                        phase3_defaults["energy"][target] = {
                            "value": field["value"],
                            "unit": field["unit"],
                            "currency": (
                                str(field["unit"]).split("/", 1)[0].strip()
                                if field["unit"] is not None and "/" in str(field["unit"])
                                else None
                            ),
                            "source": source,
                            "source_reference": source,
                            "data_classification": record["classification"],
                            "data_status": field["data_status"],
                        }
                elif module_key == "energy_analysis":
                    target = (
                        "specific_thermal_mj_per_tonne_captured"
                        if label_key == "thermalregenerationduty"
                        else "specific_electricity_kwh_per_tonne_captured"
                        if label_key == "electricalconsumption"
                        else None
                    )
                    if target is not None:
                        source = (
                            f"{preview['workbook_name']} / {worksheet['sheet_name']} "
                            f"row {field['row_number']}"
                        )
                        phase3_defaults["energy"][target] = {
                            "value": field["value"],
                            "unit": field["unit"],
                            "source": source,
                            "source_reference": source,
                            "data_classification": record["classification"],
                            "data_status": field["data_status"],
                        }
                elif module_key == "environmental_analysis":
                    source = (
                        f"{preview['workbook_name']} / {worksheet['sheet_name']} "
                        f"row {field['row_number']}"
                    )
                    environmental_input = {
                        "value": field["value"],
                        "unit": field["unit"],
                        "source": source,
                        "source_reference": source,
                        "data_classification": record["classification"],
                        "data_status": field["data_status"],
                        "geography": None,
                        "reference_year": None,
                        "source_title": None,
                    }
                    if label_key == "gridelectricityemissionfactor":
                        phase3_defaults["energy"]["electricity_emission_factor"] = (
                            environmental_input
                        )
                    elif label_key == "naturalgasheatemissionfactor":
                        phase3_defaults["energy"]["natural_gas_heat_emission_factor"] = (
                            environmental_input
                        )
                    elif label_key == "co2transportemissionfactor":
                        phase3_defaults["carbon"]["co2_transport_emission_factor"] = (
                            environmental_input
                        )
                elif module_key == "scenario_comparison" and label_key in {"conservative", "basecase", "highcapture"}:
                    try:
                        phase3_defaults["carbon"]["capture_fraction"] = float(Decimal(str(field["value"])) / Decimal("100"))
                    except (InvalidOperation, ValueError, TypeError):
                        pass
        worksheet_values.append({
            "sheet_name": worksheet["sheet_name"],
            "module": module,
            "fields": worksheet_fields,
        })

    fields_by_item = {
        str(field.get("item_code")): field
        for worksheet in preview["worksheets"]
        for field in worksheet["fields"]
        if field.get("item_code")
    }

    def item_measurement(item_code: str, *, value: Any | None = None, unit: str | None = None) -> dict[str, Any] | None:
        field = fields_by_item.get(item_code)
        if field is None:
            return None
        return {
            "value": field.get("mapped_value") if value is None else value,
            "raw_value": field.get("value"),
            "unit": unit if unit is not None else field.get("unit"),
            "source": {
                "workbook": preview["workbook_name"],
                "worksheet": field.get("worksheet_name"),
                "row": field["row_number"],
                "column": field.get("source_column"),
                "column_index": field.get("source_column_index"),
                "item_code": item_code,
                "basis": field.get("source_basis"),
                "reference": field.get("source_reference"),
            },
            "classification": field.get("data_classification", "unverified_benchmark"),
            "verification_status": field.get("verification_status", "unverified"),
        }

    project_inputs: dict[str, Any] = {}
    if "3.4a" in fields_by_item or "3.4b" in fields_by_item:
        plant: dict[str, Any] = {}
        for key, item_code in (
            ("annual_clinker_production", "3.2b"),
            ("co2_inlet_mass_flow", "3.4a"),
            ("annual_co2_emissions", "3.4b"),
            ("capture_target", "3.9a"),
            ("normal_gas_flow", "3.6a"),
        ):
            measurement = item_measurement(item_code)
            if measurement is not None:
                plant[key] = measurement
        operating_hours_field = fields_by_item.get("3.2b")
        hours_match = (
            re.search(
                r"([\d,]+(?:\.\d+)?)\s+annual operating hours",
                str(operating_hours_field.get("source_basis") or ""),
                re.IGNORECASE,
            )
            if operating_hours_field
            else None
        )
        if operating_hours_field and hours_match:
            plant["annual_operating_hours"] = item_measurement(
                "3.2b",
                value=float(hours_match.group(1).replace(",", "")),
                unit="h/yr",
            )
        gas: dict[str, Any] = {}
        for key, item_code in (
            ("co2_wet", "3.5a"),
            ("n2_wet", "3.5b"),
            ("o2_wet", "3.5c"),
            ("h2o_wet", "3.5d"),
        ):
            measurement = item_measurement(item_code)
            if measurement is not None:
                gas[key] = measurement
        co2_field = fields_by_item.get("3.5a")
        dry_co2_match = (
            re.search(
                r"/\s*([\d,]+(?:\.\d+)?)\s*vol%\s*\(Dry basis\)",
                str(co2_field.get("value") or ""),
                re.IGNORECASE,
            )
            if co2_field
            else None
        )
        if dry_co2_match:
            gas["co2_dry"] = item_measurement(
                "3.5a",
                value=float(dry_co2_match.group(1).replace(",", "")),
                unit="vol% (dry)",
            )
        project_inputs = {"plant": plant, "gas_composition": gas}
        operating_hours = plant.get("annual_operating_hours")
        if operating_hours:
            phase3_defaults["energy"]["operating_hours_per_year"] = operating_hours["value"]
            phase3_defaults["tea"]["operating_hours_per_year"] = operating_hours["value"]
        capture_target = plant.get("capture_target")
        if capture_target and capture_target.get("value") is not None:
            try:
                phase3_defaults["carbon"]["capture_fraction"] = (
                    float(Decimal(str(capture_target["value"])) / Decimal("100"))
                )
            except (InvalidOperation, ValueError, TypeError):
                pass

    def phase3_record(
        item_code: str,
        value: Any,
        unit: str,
        basis: str,
        *,
        data_classification: str | None = None,
        base_year: str | None = None,
    ) -> dict[str, Any]:
        measurement = item_measurement(item_code)
        field = fields_by_item[item_code]
        source = measurement["source"] if measurement else {}
        source_text = (
            f"{preview['workbook_name']} / {source.get('worksheet')} row "
            f"{source.get('row')} column {source.get('column')}"
        )
        classification = data_classification or field.get("data_classification", "unverified_benchmark")
        payload = {
            "value": value,
            "unit": unit,
            "source": source_text,
            "source_reference": field.get("source_reference") or source_text,
            "data_classification": classification,
            "verification_status": (
                "scenario_assumption"
                if classification == "engineering_assumption"
                else field.get("verification_status", "unverified")
            ),
            "data_status": field.get("source_basis"),
            "basis": basis,
        }
        if base_year is not None:
            payload["base_year"] = base_year
        return payload

    def amount_from_item(
        item_code: str,
        pattern: str,
        source_field: str = "value",
    ) -> float | None:
        field = fields_by_item.get(item_code)
        if field is None:
            return None
        match = re.search(
            pattern,
            str(field.get(source_field) or ""),
            re.IGNORECASE,
        )
        return float(match.group(1).replace(",", "")) if match else None

    if "5.3b" in fields_by_item:
        capex = item_measurement("5.3b")
        opex = item_measurement("5.7c")
        lifetime = item_measurement("5.1b")
        terms = fields_by_item.get("5.9")
        discount_rate = amount_from_item("5.9", r"Discount rate:\s*([\d.]+)\s*%")
        base_year_num = amount_from_item("5.9", r"Base\s*Year:\s*(\d{4})")
        base_year = str(int(base_year_num)) if base_year_num is not None else "2024"
        phase3_defaults["tea"]["currency"] = "USD"
        phase3_defaults["tea"]["base_year"] = base_year
        target_ws = next(
            (ws for ws in worksheet_values if ws.get("sheet_name") == "5_TEA_&_Financials"),
            None,
        )
        for derived_key, derived_val in (("currency", "USD"), ("base_year", base_year)):
            derived_rec = {
                "label": derived_key,
                "value": derived_val,
                "unit": None,
                "data_status": "Financial basis",
                "source": {"workbook": preview["workbook_name"], "worksheet": "5_TEA_&_Financials", "row": 19},
                "classification": "engineering_assumption",
                "target_field": f"phase3.tea.{derived_key}",
                "status": "mapped",
            }
            if target_ws is not None:
                target_ws["fields"].append(derived_rec)
            modules.setdefault("economic_analysis", []).append(derived_rec)
        if capex:
            capex_unit = str(capex.get("unit") or "USD").replace("($)", "").strip() or "USD"
            phase3_defaults["tea"]["total_installed_capex"] = {
                **phase3_record(
                    "5.3b",
                    capex["value"],
                    capex_unit,
                    "Total capital expenditure as reported in the workbook.",
                    data_classification="engineering_assumption",
                    base_year=base_year,
                ),
                "currency": "USD",
            }
        annual_elec_cost = amount_from_item("5.5", r"Annual:\s*\$?\s*([\d,]+(?:\.\d+)?)")
        annual_steam_cost = amount_from_item("5.6", r"Annual:\s*\$?\s*([\d,]+(?:\.\d+)?)")
        if opex:
            opex_unit = str(opex.get("unit") or "USD/yr").replace("($)", "").strip() or "USD/yr"
            raw_opex_val = float(opex["value"]) if opex.get("value") is not None else None
            fixed_opex_val = (
                raw_opex_val - (annual_elec_cost or 0.0) - (annual_steam_cost or 0.0)
                if raw_opex_val is not None and (annual_elec_cost or annual_steam_cost)
                else raw_opex_val
            )
            opex_basis = (
                "Annual OPEX excluding electricity (5.5) and steam (5.6) as reported in the workbook."
                if (annual_elec_cost or annual_steam_cost)
                else "Annual OPEX as reported in the workbook."
            )
            phase3_defaults["tea"]["annual_fixed_opex"] = {
                **phase3_record(
                    "5.7c",
                    fixed_opex_val,
                    opex_unit,
                    opex_basis,
                    data_classification="engineering_assumption",
                    base_year=base_year,
                ),
                "currency": "USD",
            }
        if lifetime:
            phase3_defaults["tea"]["plant_lifetime_years"] = lifetime["value"]
        if discount_rate is not None and terms is not None:
            phase3_defaults["tea"]["discount_rate_fraction"] = discount_rate / 100
        electricity_price = amount_from_item("5.5", r"Unit:\s*\$?\s*([\d.]+)\s*/\s*kWh")
        electricity_specific = amount_from_item(
            "5.5",
            r"Specific consumption:\s*([\d,.]+)\s*kWh",
            "source_basis",
        )
        if electricity_price is not None:
            phase3_defaults["energy"]["electricity_price"] = {
                **phase3_record(
                    "5.5",
                    electricity_price,
                    "USD/kWh",
                    "Workbook annual electricity-cost reference.",
                    data_classification="engineering_assumption",
                ),
                "currency": "USD",
            }
        if electricity_specific is not None:
            phase3_defaults["energy"]["specific_electricity_kwh_per_tonne_captured"] = phase3_record(
                "5.5",
                electricity_specific,
                "kWh/t CO2 captured",
                "TEA electricity basis from workbook.",
                data_classification="engineering_assumption",
            )
        thermal_price = amount_from_item("5.6", r"Unit:\s*\$?\s*([\d.]+)\s*/\s*GJ")
        thermal_specific = amount_from_item(
            "5.6",
            r"Specific thermal duty:\s*([\d,.]+)\s*GJ",
            "source_basis",
        )
        if thermal_price is not None:
            phase3_defaults["energy"]["heating_price"] = {
                **phase3_record(
                    "5.6",
                    thermal_price,
                    "USD/GJ",
                    "Workbook annual thermal-cost reference.",
                    data_classification="engineering_assumption",
                ),
                "currency": "USD",
            }
        if thermal_specific is not None:
            phase3_defaults["energy"]["specific_thermal_mj_per_tonne_captured"] = phase3_record(
                "5.6",
                thermal_specific,
                "GJ/t CO2 captured",
                "TEA thermal-cost basis from workbook.",
                data_classification="engineering_assumption",
            )
        grid_factor = amount_from_item("5.10", r"([\d.]+)\s*kg CO2\s*/\s*kWh")
        if grid_factor is not None:
            factor_field = fields_by_item["5.10"]
            phase3_defaults["energy"]["electricity_emission_factor"] = {
                **phase3_record(
                    "5.10",
                    grid_factor,
                    "kg CO2/kWh",
                    "Workbook grid emission-factor reference.",
                    data_classification="engineering_assumption",
                ),
                "geography": str(factor_field.get("source_basis") or "Industrial grid mix"),
                "reference_year": base_year,
                "source_title": str(factor_field.get("source_reference") or "Benchmark workbook 5.10"),
            }
        project_inputs["reference_values"] = {
            "workbook_lcoc_usd_per_tco2": item_measurement("5.12"),
            "net_avoided_fraction": item_measurement("5.11"),
            "full_scale_steam_flow": item_measurement("7.6b"),
            "sensible_heat_cycle": item_measurement("7.2"),
        }

    if preview.get("workbook_schema") == "master_engineering_database":
        raw_by_sheet = {
            _key(ws["sheet_name"]): ws.get("raw_rows", [])
            for ws in preview["worksheets"]
        }
        def _kv_map(sheet_key: str) -> dict[str, dict[str, Any]]:
            result: dict[str, dict[str, Any]] = {}
            for row in raw_by_sheet.get(sheet_key, []):
                name = str(row.get("parameter_name") or "").strip()
                if name:
                    result[name] = row
            return result

        plant_basis = _kv_map("01plantbasis")
        plant_emissions = _kv_map("01plantemissions")
        tea_summary = _kv_map("07teasummary")
        lca_results = _kv_map("08lcaresults")
        pilot_plant = _kv_map("10pilotplant")
        assumptions_rows = raw_by_sheet.get("assumptionsregister", [])
        utility_rows = raw_by_sheet.get("06utilities", [])
        lca_factor_rows = raw_by_sheet.get("08lcafactors", [])
        scenario_rows = raw_by_sheet.get("09scenarios", [])
        project_inputs["master_database"] = {
            "plant_basis": plant_basis,
            "plant_emissions": plant_emissions,
            "flue_gas_comp": raw_by_sheet.get("01fluegascomp", []),
            "technologies": raw_by_sheet.get("02technologies", []),
            "tech_screening": raw_by_sheet.get("02techscreening", []),
            "materials": raw_by_sheet.get("03materialssolvents", []),
            "material_ranking": raw_by_sheet.get("03materialranking", []),
            "process_configs": raw_by_sheet.get("04processconfigs", []),
            "mass_balance": _kv_map("04massbalance"),
            "energy_balance": _kv_map("04energybalance"),
            "equipment_design": raw_by_sheet.get("05equipmentdesign", []),
            "utilities": utility_rows,
            "capex_breakdown": raw_by_sheet.get("07capexbreakdown", []),
            "opex_breakdown": raw_by_sheet.get("07opexbreakdown", []),
            "tea_summary": tea_summary,
            "lca_factors": lca_factor_rows,
            "lca_results": lca_results,
            "scenarios": scenario_rows,
            "sensitivity_vars": raw_by_sheet.get("09sensitivityvars", []),
            "optimizer_vars": raw_by_sheet.get("09optimizervars", []),
            "optimizer_outcomes": raw_by_sheet.get("09optimizeroutcomes", []),
            "pilot_plant": pilot_plant,
            "pfd_nodes": raw_by_sheet.get("12pfdnodes", []),
            "pfd_streams": raw_by_sheet.get("12pfdstreams", []),
            "plant_3d_layout": raw_by_sheet.get("12plant3dlayout", []),
            "assumptions": assumptions_rows,
        }

        op_hours_row = plant_basis.get("annual_operating_hours", {})
        try:
            op_hours_val = float(op_hours_row.get("value"))
        except (TypeError, ValueError):
            op_hours_val = 8000.0
        phase3_defaults["energy"]["operating_hours_per_year"] = op_hours_val
        phase3_defaults["tea"]["operating_hours_per_year"] = op_hours_val
        phase3_defaults["tea"]["currency"] = "USD"
        phase3_defaults["tea"]["base_year"] = "2026"
        phase3_defaults["tea"]["plant_lifetime_years"] = 20
        phase3_defaults["tea"]["discount_rate_fraction"] = 0.08
        for asm in assumptions_rows:
            if str(asm.get("Assumption_ID")) == "ASM-006":
                try:
                    phase3_defaults["tea"]["discount_rate_fraction"] = float(asm.get("Assumed_Value", 8)) / 100.0
                except (TypeError, ValueError):
                    pass
                life_match = re.search(r"(\d+)\s*-?\s*year", str(asm.get("Description") or ""), re.IGNORECASE)
                if life_match:
                    phase3_defaults["tea"]["plant_lifetime_years"] = int(life_match.group(1))
        capex_row = tea_summary.get("total_capex_installed", {})
        if capex_row.get("value") is not None:
            try:
                capex_usd = float(capex_row["value"]) * (1_000_000.0 if str(capex_row.get("unit")).upper() == "MUSD" else 1.0)
                phase3_defaults["tea"]["total_installed_capex"] = {
                    "value": capex_usd,
                    "unit": "USD",
                    "currency": "USD",
                    "base_year": phase3_defaults["tea"]["base_year"],
                    "basis": "Total installed CAPEX from Master Engineering Database 07_TEA_Summary",
                    "source": f"{preview['workbook_name']} / 07_TEA_Summary row {capex_row.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 07_TEA_Summary row {capex_row.get('row_number')}",
                    "data_classification": "engineering_assumption",
                    "data_status": str(capex_row.get("data_status") or "CALCULATED_FROM_ASSUMPTIONS"),
                }
            except (TypeError, ValueError):
                pass
        fixed_opex_row = tea_summary.get("annual_fixed_opex", {})
        if fixed_opex_row.get("value") is not None:
            try:
                fopex_usd = float(fixed_opex_row["value"]) * (1_000_000.0 if "MUSD" in str(fixed_opex_row.get("unit")).upper() else 1.0)
                phase3_defaults["tea"]["annual_fixed_opex"] = {
                    "value": fopex_usd,
                    "unit": "USD/year",
                    "currency": "USD",
                    "base_year": phase3_defaults["tea"]["base_year"],
                    "basis": "Annual fixed OPEX from Master Engineering Database 07_TEA_Summary",
                    "source": f"{preview['workbook_name']} / 07_TEA_Summary row {fixed_opex_row.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 07_TEA_Summary row {fixed_opex_row.get('row_number')}",
                    "data_classification": "engineering_assumption",
                    "data_status": str(fixed_opex_row.get("data_status") or "CALCULATED_FROM_ASSUMPTIONS"),
                }
            except (TypeError, ValueError):
                pass
        for utl in utility_rows:
            uid = str(utl.get("utility_id") or "")
            if uid == "UTL-ELEC" and utl.get("price") is not None:
                price_unit = str(utl.get("price_unit") or "USD/MWh")
                price_val = float(utl["price"])
                if price_unit.upper() == "USD/MWH":
                    price_val = price_val / 1000.0
                    price_unit = "USD/kWh"
                phase3_defaults["energy"]["electricity_price"] = {
                    "value": price_val,
                    "unit": price_unit,
                    "currency": "USD",
                    "source": f"{preview['workbook_name']} / 06_Utilities row {utl.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 06_Utilities row {utl.get('row_number')}",
                    "data_classification": "engineering_assumption",
                }
            elif uid == "UTL-STM-LP" and utl.get("price") is not None:
                price_usd_t = float(utl["price"])
                latent_kj_kg = float(utl.get("latent_heat_kj_kg") or 2148.0)
                gj_per_t = latent_kj_kg / 1000.0
                phase3_defaults["energy"]["heating_price"] = {
                    "value": round(price_usd_t / gj_per_t, 4),
                    "unit": "USD/GJ",
                    "currency": "USD",
                    "source": f"{preview['workbook_name']} / 06_Utilities row {utl.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 06_Utilities row {utl.get('row_number')}",
                    "data_classification": "engineering_assumption",
                }
        for ef in lca_factor_rows:
            if str(ef.get("record_id")) == "EF-001" and ef.get("ef_value") is not None:
                val = float(ef["ef_value"])
                unit = str(ef.get("unit") or "kg CO2/kWh")
                if "tco2e/mwh" in unit.casefold() or "tco2/mwh" in unit.casefold():
                    unit = "kg CO2/kWh"
                phase3_defaults["energy"]["electricity_emission_factor"] = {
                    "value": val,
                    "unit": unit,
                    "source": f"{preview['workbook_name']} / 08_LCA_Factors row {ef.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 08_LCA_Factors row {ef.get('row_number')}",
                    "geography": str(ef.get("geography") or "Industrial Grid Mix"),
                    "reference_year": "2026",
                    "source_title": f"{preview['workbook_name']} / 08_LCA_Factors",
                    "data_classification": "engineering_assumption",
                }
        base_scen = next((s for s in scenario_rows if str(s.get("scenario_id")) == "SCEN_BASE"), scenario_rows[0] if scenario_rows else None)
        if isinstance(base_scen, dict):
            if base_scen.get("capture_rate_pct") is not None:
                phase3_defaults["carbon"]["capture_fraction"] = float(base_scen["capture_rate_pct"]) / 100.0
            if base_scen.get("spec_elec_kwh_t") is not None:
                phase3_defaults["energy"]["specific_electricity_kwh_per_tonne_captured"] = {
                    "value": float(base_scen["spec_elec_kwh_t"]),
                    "unit": "kWh/t CO2 captured",
                    "source": f"{preview['workbook_name']} / 09_Scenarios row {base_scen.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 09_Scenarios row {base_scen.get('row_number')}",
                    "data_classification": "engineering_assumption",
                }
            if base_scen.get("spec_regen_duty_gj_t") is not None:
                phase3_defaults["energy"]["specific_thermal_mj_per_tonne_captured"] = {
                    "value": float(base_scen["spec_regen_duty_gj_t"]),
                    "unit": "GJ/t CO2 captured",
                    "source": f"{preview['workbook_name']} / 09_Scenarios row {base_scen.get('row_number')}",
                    "source_reference": f"{preview['workbook_name']} / 09_Scenarios row {base_scen.get('row_number')}",
                    "data_classification": "engineering_assumption",
                }

    return {
        "workbook_name": preview["workbook_name"],
        "dataset_id": preview["dataset_id"],
        "content_sha256": preview["content_sha256"],
        "worksheets_read": preview["worksheets_read"],
        "worksheet_values": worksheet_values,
        "worksheets": modules,
        "unmapped_fields": unmapped,
        "review_fields": review_fields,
        "phase3_defaults": phase3_defaults,
        "project_inputs": project_inputs,
        "calculation_notes": preview["calculation_notes"],
    }
