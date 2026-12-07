from __future__ import annotations

import csv
import io
import json
import posixpath
import re
import zipfile
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.cell import column_index_from_string
from openpyxl.utils.exceptions import InvalidFileException

from backend.app.services.units import normalize_engineering_value


_NORMALIZE = re.compile(r"[^a-z0-9]+")
_NUMBER = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?")
_UNIT_IN_LABEL = re.compile(r"[\[(]\s*([^\])]+)\s*[\])]\s*$")
_UNIT_SUFFIXES = {
    "vol%", "mol%", "wt%", "ppmv", "ppm", "nm3/h", "nm3/s", "m3/h", "m3/s",
    "kg/m3", "kg/h", "kg/s", "kmol/h", "mol/s", "t/h", "ton/h", "ton/yr",
    "kgco2/h", "mmol/g", "mol/kg", "kpa", "kpa(a)", "mpa", "bar", "bara", "bar(a)",
    "pa(a)", "atm", "atm(a)",
    "pa", "degc", "c", "k", "kw", "mw", "w", "gj/t", "kwh/t", "m/s", "mm",
    "cm", "m", "kg", "t", "usd", "usd/yr",
}
_MISSING_TEXT = {"", "-", "—", "n/a", "na", "none", "null", "unknown", "not available"}
_EXCLUDED_SHEET = re.compile(r"(?:^| )(?:ml|validation|training|research dataset)(?: |$)")
_MAX_EXTRACTION_ROWS = 10_000
_MAX_EXTRACTION_COLUMNS = 128
_MAX_EXTRACTED_PARAMETERS = 20_000
_ALIASES: dict[str, tuple[str, str | None]] = {}
_NUMERIC_WITH_UNIT = {
    "operating_hours_per_year",
    "annual_production",
    "design_production_capacity",
    "annual_co2_emissions",
    "equipment_capex",
    "installed_capex",
    "annual_opex",
    "electricity_price",
    "heat_price",
    "adsorbent_price",
    "project_lifetime",
    "emission_factor",
}


def _label_key(value: Any) -> str:
    text = str(value or "").casefold().replace("\u2082", "2").replace("\u2083", "3")
    return _NORMALIZE.sub("", text)


def _aliases(canonical: str, dimension: str | None, *labels: str) -> None:
    for label in labels:
        _ALIASES[_label_key(label)] = (canonical, dimension)


_aliases("plant_name", None, "plant name", "facility name", "site name")
_aliases("industry", None, "industry", "industry type", "industry sector", "sector", "plant identity industry")
_aliases("stream_name", None, "stream", "stream name", "gas stream", "gas stream name")
_aliases("source_description", None, "emission source and tap location", "emission source", "source location")
_aliases("composition_basis", None, "gas basis", "composition basis", "wet dry basis")
_aliases("composition_complete", None, "composition complete", "complete composition")
_aliases("support_type", None, "support type", "support type and formula")
_aliases("amine_type", None, "amine type", "amine type and structure", "amine species")
_aliases("amine_loading", "mass_fraction", "amine loading", "amine loading wt%")
_aliases("surface_area", None, "raw support bet surface area", "functionalized bet surface area", "bet surface area")
_aliases("pore_volume", None, "raw support pore volume", "functionalized pore volume", "pore volume")
_aliases("pore_diameter", "length", "raw average pore diameter", "average pore diameter")
_aliases("skeletal_density", "density", "skeletal density")
_aliases("crushing_strength", None, "crushing strength", "radial crush strength")
_aliases("attrition_rate", None, "attrition resistance", "attrition rate")
_aliases("nitrogen_content", None, "nitrogen content")
_aliases("amine_efficiency", None, "amine efficiency")
_aliases("thermal_stability_limit", "temperature", "thermal decomposition temp", "thermal decomposition temperature")
_aliases("adsorbent_heat_capacity", None, "adsorbent heat capacity", "adsorbent heat capacity cp")
_aliases("material_cost", None, "formulated material cost", "adsorbent cost")
_aliases("manufacturing_yield", "fraction", "manufacturing yield")
_aliases("adsorption_capacity", "adsorption_capacity", "co2 capacity @ 40c", "co2 capacity @ 60c", "co2 capacity @ 80c", "co2 capacity @ 100c")
_aliases("adsorption_half_time", "duration", "adsorption half time", "adsorption half time t50")
_aliases("saturation_time", "duration", "90% saturation time", "90% saturation time t90")
_aliases("breakthrough_time", "duration", "breakthrough time", "breakthrough time tb")
_aliases("exhaustion_time", "duration", "exhaustion time")
_aliases("mass_transfer_zone_length", "length", "mass transfer zone length")
_aliases("diffusivity", None, "effective intraparticle diffusivity")
_aliases("cycling_retention", "fraction", "cycling stability", "capacity retention")
_aliases("material_selectivity", None, "binary selectivity")
_aliases("contaminant_limits", None, "contaminant limits")
_aliases("reproducibility", "fraction", "experimental reproducibility", "relative standard deviation")
_aliases("gas_flow_rate", "volumetric_flow", "flue gas flow rate", "gas flow rate", "total flue gas flow")
_aliases("normal_gas_flow_rate", "volumetric_flow", "normal gas flow", "total flue gas volume normal", "normal flue gas flow", "flue gas flow normal wet", "flue gas flow normal dry")
_aliases("actual_gas_flow_rate", "volumetric_flow", "actual gas flow", "actual gas flow rate", "flue gas flow actual wet")
_aliases("co2_mass_flow_rate", "mass_flow", "co2 inlet mass flow", "hourly co2 emission rate", "co2 mass flow rate")
_aliases("annual_co2_emissions", "mass", "annual co2 emissions", "annual carbon dioxide emissions")
_aliases("annual_production", "mass", "annual production", "annual clinker production", "actual clinker production", "annual cement production")
_aliases("design_production_capacity", "mass", "design production capacity", "production capacity", "cement production rate daily")
_aliases("operating_hours_per_year", None, "operating hours", "annual operating hours", "operating hours per year")
_aliases("co2_mole_fraction", "volume_fraction", "co2", "co2 concentration", "carbon dioxide concentration", "co2 concentration in flue gas")
_aliases("nitrogen_mole_fraction", "volume_fraction", "n2", "nitrogen", "nitrogen concentration", "n2 concentration")
_aliases("oxygen_mole_fraction", "volume_fraction", "o2", "oxygen", "oxygen concentration", "o2 concentration")
_aliases("water_mole_fraction", "volume_fraction", "h2o", "water", "water concentration", "moisture", "moisture content", "h2o moisture content")
_aliases("argon_mole_fraction", "volume_fraction", "ar", "argon", "argon concentration")
_aliases("co_mole_fraction", "volume_fraction", "co", "carbon monoxide")
_aliases("so2_concentration", "volume_fraction", "so2", "so2 concentration", "sulfur dioxide concentration")
_aliases("sox_concentration", "volume_fraction", "sox", "sox concentration", "sulfur oxides concentration")
_aliases("nox_concentration", "volume_fraction", "nox", "nox concentration", "nitrogen oxides concentration")
_aliases("gas_temperature", "temperature", "gas temperature", "operating temperature", "stack temperature", "flue gas temperature")
_aliases("gas_pressure", "pressure", "gas pressure", "stack pressure", "operating pressure", "flue gas pressure")
_aliases("flow_reference_temperature", "temperature", "flow reference temperature", "normal-volume reference temperature", "normal reference temperature")
_aliases("flow_reference_pressure", "pressure", "flow reference pressure", "normal-volume reference pressure", "normal reference pressure")
_aliases("relative_humidity", "fraction", "relative humidity", "humidity")
_aliases("capture_target", "fraction", "co2 capture target", "capture target", "target capture rate", "co2 capture efficiency target")
_aliases("adsorbent_name", None, "adsorbent", "adsorbent name", "sorbent", "material name")
_aliases("adsorption_capacity", "adsorption_capacity", "working capacity", "net working capacity", "co2 capacity")
_aliases("adsorbent_bulk_density", "density", "bulk density", "adsorbent bulk density", "packing density")
_aliases("particle_diameter", "length", "particle diameter", "pellet diameter", "particle size")
_aliases("bed_void_fraction", "fraction", "bed void fraction", "void fraction", "bed porosity")
_aliases("adsorption_temperature", "temperature", "adsorption temperature")
_aliases("desorption_temperature", "temperature", "desorption temperature", "regeneration temperature")
_aliases("adsorption_pressure", "pressure", "adsorption pressure")
_aliases("desorption_pressure", "pressure", "desorption pressure", "regeneration pressure")
_aliases("cycle_duration", "duration", "cycle duration", "total cycle")
_aliases("process_architecture", None, "process cycle architecture", "process configuration")
_aliases("vessel_dimensions", None, "adsorber vessel dimensions", "vessel dimensions")
_aliases("bed_volume", "volume", "bed volume and vessel count", "bed volume")
_aliases("bed_inventory", "mass", "bed packing and inventory", "adsorbent mass per bed", "adsorbent inventory")
_aliases("superficial_velocity", None, "superficial velocity", "gas velocity")
_aliases("pressure_drop", "pressure", "gas hydraulics and pressure drop", "system pressure drop", "bed pressure drop")
_aliases("cycle_schedule", None, "cycle schedule and timings", "cycle schedule")
_aliases("regeneration_conditions", None, "regeneration thermal conditions", "regenerator heating and purge system")
_aliases("equipment_capacity", "volumetric_flow", "flue gas booster blower", "vacuum blowers pumps")
_aliases("co2_compressor", None, "final co2 export compressor", "co2 conditioning and compression")
_aliases("cooling_requirements", None, "cooling duty and water requirements")
_aliases("annual_capture", "mass", "annual co2 capture volume", "target annual captured quantity")
_aliases("labor_cost", None, "operating and maintenance labor")
_aliases("maintenance_cost", None, "maintenance materials and supplies")
_aliases("capture_cost", None, "levelized cost of capture", "lcoc")
_aliases("net_avoided_fraction", "fraction", "net avoided co2 efficiency", "net avoided fraction")
_aliases("heat_of_adsorption", None, "heat of adsorption", "heat of adsorption delta h ads")
_aliases("flue_gas_heat_capacity", None, "flue gas mixture heat capacity")
_aliases("co2_heat_capacity", None, "pure co2 gas heat capacity")
_aliases("steam_conditions", None, "steam pressure and temperature")
_aliases("steam_requirement", "mass_flow", "steam latent heat and flow rate", "steam flow")
_aliases("regeneration_thermal_duty", "specific_energy", "total regeneration thermal duty", "thermal regeneration duty")
_aliases("cooling_duty", "power", "cooling duty and water requirements", "pre-cooler duty")
_aliases("electrical_power", "power", "electric power", "motor power", "electric power blowers compressors")
_aliases("heat_recovery", "fraction", "heat loss and energy integration", "heat recovery fraction")
_aliases("thermal_duty", "power", "thermal duty", "heating duty", "cooling duty")
_aliases("electrical_power", "power", "electric power", "motor power", "electrical consumption")
_aliases("specific_thermal_energy", "specific_energy", "specific thermal duty", "specific thermal energy")
_aliases("specific_electricity", "specific_energy", "specific electricity", "specific consumption")
_aliases("steam_flow_rate", "mass_flow", "steam flow", "steam flow rate")
_aliases("equipment_capex", None, "equipment cost", "equipment capex", "total equipment cost")
_aliases("installed_capex", None, "installed capex", "total capital expenditure", "total installed capex")
_aliases("annual_opex", None, "annual opex", "total annual opex", "annual operating cost")
_aliases("electricity_price", None, "electricity price", "industrial electricity cost")
_aliases("heat_price", None, "thermal energy price", "steam price", "thermal supply cost")
_aliases("adsorbent_price", None, "adsorbent price", "sorbent price", "formulated material cost")
_aliases("discount_rate", "fraction", "discount rate", "discount rate wacc")
_aliases("project_lifetime", "duration", "project lifetime", "economic lifetime")
_aliases("emission_factor", None, "grid emission factor", "electricity emission factor", "indirect grid emission factor")

_COMPONENTS = {
    "co2_mole_fraction": "co2",
    "nitrogen_mole_fraction": "n2",
    "oxygen_mole_fraction": "o2",
    "water_mole_fraction": "h2o",
    "argon_mole_fraction": "ar",
    "co_mole_fraction": "co",
    "so2_concentration": "so2",
    "sox_concentration": "sox",
    "nox_concentration": "nox",
}

_INDUSTRIES = {
    "cement": "cement",
    "steel": "steel",
    "iron and steel": "steel",
    "natural gas": "natural_gas",
    "coal power": "coal_power",
    "coal fired power": "coal_power",
    "refinery": "refinery_petrochemical",
    "petrochemical": "refinery_petrochemical",
    "chemical": "chemical_industry",
    "chemical industry": "chemical_industry",
}


class EngineeringDataExtractionError(ValueError):
    pass


def _json_value(value: Any) -> str | int | float | bool | None:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _clean_unit(unit: Any) -> str | None:
    if unit is None:
        return None
    cleaned = str(unit).strip()
    if not cleaned or cleaned.casefold() in {"n/a", "na"}:
        return None
    return cleaned


def _merged_range_sort_key(cell_range: str) -> tuple[int, int, str]:
    match = re.match(r"([A-Z]+)(\d+)", cell_range)
    if match is None:
        return (0, 0, cell_range)
    column_number = 0
    for character in match.group(1):
        column_number = column_number * 26 + ord(character) - ord("A") + 1
    return int(match.group(2)), column_number, cell_range


def _merged_ranges_by_sheet(content: bytes) -> dict[str, list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            workbook_root = fromstring(archive.read("xl/workbook.xml"))
            relationship_root = fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            relationship_ns = "{http://schemas.openxmlformats.org/package/2006/relationships}"
            spreadsheet_ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
            document_relationship_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
            targets = {
                relationship.get("Id"): relationship.get("Target")
                for relationship in relationship_root.findall(f"{relationship_ns}Relationship")
            }
            merged: dict[str, list[str]] = {}
            for sheet in workbook_root.findall(f"{spreadsheet_ns}sheets/{spreadsheet_ns}sheet"):
                name = sheet.get("name")
                target = targets.get(sheet.get(f"{document_relationship_ns}id"))
                if not name or not target:
                    continue
                path = (
                    target.lstrip("/")
                    if target.startswith("/")
                    else posixpath.normpath(posixpath.join("xl", target))
                )
                sheet_root = fromstring(archive.read(path))
                merged[name] = sorted([
                    cell.get("ref", "")
                    for cell in sheet_root.findall(
                        f"{spreadsheet_ns}mergeCells/{spreadsheet_ns}mergeCell"
                    )
                    if cell.get("ref")
                ], key=_merged_range_sort_key)
            return merged
    except (DefusedXmlException, KeyError, OSError, ParseError, ValueError, zipfile.BadZipFile) as error:
        raise EngineeringDataExtractionError("Merged-cell metadata could not be read safely.") from error


def _expand_merged_header_cells(
    rows: list[tuple[int, list[Any], list[bool]]],
    merged_ranges: list[str],
) -> None:
    by_row: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for cell_range in merged_ranges:
        match = re.fullmatch(r"([A-Z]+)(\d+):([A-Z]+)(\d+)", cell_range)
        if match is None or match.group(2) != match.group(4):
            continue
        row_number = int(match.group(2))
        if row_number > 40:
            continue
        start = column_index_from_string(match.group(1))
        end = column_index_from_string(match.group(3))
        if end > start:
            by_row[row_number].append((start, end))
    for row_number, values, _ in rows:
        if row_number not in by_row:
            continue
        for start, end in by_row[row_number]:
            value = values[start - 1] if start - 1 < len(values) else None
            if value is None:
                continue
            if len(values) < end:
                values.extend([None] * (end - len(values)))
            for index in range(start, end):
                if values[index] is None:
                    values[index] = value


def _split_label_unit(label: Any) -> tuple[str, str | None]:
    text = str(label or "").strip()
    match = _UNIT_IN_LABEL.search(text)
    if match is not None:
        candidate = match.group(1).strip()
        if re.search(r"(?:%|/|kg|mol|bar|pa|w|j|m[23]|mm|deg|°)", candidate, re.IGNORECASE):
            return text[:match.start()].strip(), candidate
    suffix = text.rsplit(maxsplit=1)
    if len(suffix) == 2:
        candidate = suffix[-1].strip(" ,;:")
        unit_key = _label_key(candidate).replace("degc", "c")
        known_units = {_label_key(unit).replace("degc", "c") for unit in _UNIT_SUFFIXES}
        if unit_key in known_units:
            return text[:text.rfind(candidate)].strip(), candidate
    return text, None


def _canonical_parameter(label: Any) -> tuple[str | None, str | None, float]:
    clean_label, _ = _split_label_unit(label)
    key = _label_key(clean_label)
    direct = _ALIASES.get(key)
    if direct:
        return direct[0], direct[1], 0.99
    for alias, result in _ALIASES.items():
        if len(alias) >= 5 and (key.startswith(alias) or key.endswith(alias)):
            return result[0], result[1], 0.9
        if alias in {"co2", "n2", "o2", "h2o", "so2", "nox"} and key.endswith(alias):
            return result[0], result[1], 0.9
    return None, None, 0.0


def _unit_from_header(header: Any) -> str | None:
    _, unit = _split_label_unit(header)
    return unit


def _numeric_value(raw: Any, unit: str | None) -> tuple[Decimal | None, list[dict[str, Any]], str | None]:
    if isinstance(raw, bool) or raw is None:
        return None, [], "Value is missing or is not numeric."
    if isinstance(raw, (int, float, Decimal)):
        try:
            number = Decimal(str(raw))
        except InvalidOperation:
            return None, [], "Value is not a finite number."
        return (number, [], None) if number.is_finite() else (None, [], "Value is not a finite number.")

    text = str(raw).strip()
    if text.casefold() in _MISSING_TEXT:
        return None, [], "Value is blank or marked unavailable."
    normalized_text = text.replace("\u00b3", "3").replace("\u00b2", "2")

    wet_dry = re.search(
        r"([-+]?\d[\d,]*(?:\.\d+)?)\s*[^/]*?\bwet\s+basis\b.*?/"
        r"\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*[^/]*?\bdry\s+basis\b",
        normalized_text,
        re.IGNORECASE,
    )
    if wet_dry:
        alternatives = [
            {"value": float(wet_dry.group(1).replace(",", "")), "basis": "wet"},
            {"value": float(wet_dry.group(2).replace(",", "")), "basis": "dry"},
        ]
        return None, alternatives, "The cell reports separate wet- and dry-basis values; neither was selected."

    nominal = re.search(r"\bnominal\s*:\s*([-+]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?)", normalized_text, re.IGNORECASE)
    if nominal:
        primary = re.match(r"\s*([-+]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?)", normalized_text)
        nominal_tail = normalized_text[nominal.end():]
        inline_unit = re.search(r"\b(?:nm?3|kg|kmol|mol|tonnes?|tons?)\s*/\s*(?:s|sec|min|h|hr|hour|day|yr|year)\b", nominal_tail, re.IGNORECASE)
        stated_denominator = re.search(r"/\s*(s|sec|min|h|hr|hour|day|yr|year)\b", unit or "", re.IGNORECASE)
        if (
            primary
            and inline_unit
            and stated_denominator
            and inline_unit.group(0).rsplit("/", 1)[-1].casefold()
            != stated_denominator.group(1).casefold()
        ):
            return Decimal(primary.group(1).replace(",", "")), [], (
                "Primary value aligned with the stated unit selected; the explicitly different-basis nominal value remains in the raw value."
            )
        return Decimal(nominal.group(1).replace(",", "")), [], "Explicitly labelled nominal value selected; the full reported range remains in the raw value."

    matches = list(_NUMBER.finditer(normalized_text))
    if len(matches) == 1:
        return Decimal(matches[0].group(0).replace(",", "")), [], None
    if len(matches) > 1 and unit and re.match(r"^\s*[-+]?\d[\d,]*(?:\.\d+)?\s*\(", normalized_text):
        first = Decimal(matches[0].group(0).replace(",", ""))
        return first, [], "Primary value aligned with the stated unit selected; additional values remain in the raw value."
    return None, [], "The cell contains multiple or non-numeric values; no single value was selected."


def _classification(
    workbook_context: str,
    sheet_name: str,
    column_context: str,
    note: str,
    reference: str,
) -> tuple[str, str]:
    row_context = " ".join((sheet_name, column_context, note, reference)).casefold()
    context = " ".join((workbook_context, row_context)).casefold()
    sheet_key = _label_key(sheet_name)
    if "validation" in sheet_key or "machinelearning" in sheet_key or sheet_key.startswith("6ml"):
        return "unverified_benchmark", "excluded"
    note_folded = note.casefold()
    if "user_input" in note_folded or "user input" in note_folded:
        return "user_input", "user_supplied"
    if "standard_definition" in note_folded or "source_verified" in note_folded:
        return "published_experimental_data", "user_supplied"
    if any(term in row_context for term in ("calculated_from_assumptions", "synthetic_calculation", "calculated", "derived")) or "scaled" in column_context.casefold():
        return "calculated_value", "unverified"
    if any(term in row_context for term in ("assumed_synthetic", "assumption", "assumed", "illustrative", "estimate")):
        return "engineering_assumption", "scenario_assumption"
    if "measured" in column_context.casefold() and reference.strip():
        return "published_experimental_data", "unverified"
    if any(term in context for term in ("benchmark", "reference dataset", "reference case", "baseline")):
        return "unverified_benchmark", "unverified"
    if any(term in workbook_context.casefold() for term in ("illustrative", "estimate")) and not note_folded.strip():
        return "engineering_assumption", "scenario_assumption"
    return "user_input", "user_supplied"


def _unit_cell_index(headers: list[str]) -> int | None:
    for index, value in enumerate(headers):
        key = _label_key(value)
        if key in {"unit", "units", "unitofmeasure", "uom"} or key.startswith("unitof"):
            return index
    return None


def _header_score(row: list[Any]) -> int:
    labels = [str(value or "").strip() for value in row]
    keys = [_label_key(value) for value in labels]
    known = sum(1 for value in labels if _canonical_parameter(value)[0])
    structural = sum(
        1
        for key in keys
        if key in {
            "input", "parameter", "parametername", "recordid", "item", "itemnumber",
            "itemno", "value", "unit", "units", "stream", "streamname", "industry",
            "component", "sourcetype", "datastatus", "assumptionlevel",
            "operatingconditions", "molefractionwet", "molefractiondry",
        }
    )
    if len(keys) >= 2 and keys[0] in {"input", "parameter"} and keys[1] == "value":
        structural += 4
    if "parametername" in keys and "value" in keys:
        structural += 6
    if "component" in keys and ("molefractionwet" in keys or "molefractiondry" in keys):
        structural += 6
    if len(keys) >= 2 and keys[0] in {"item", "itemnumber", "itemno"} and keys[1]:
        structural += 4
    if not any(value.strip() for value in labels):
        return 0
    return known * 3 + structural


def _find_header(rows: list[tuple[int, list[Any]]]) -> tuple[int, list[str], list[int]] | None:
    candidates = [
        (index, row_number, row)
        for index, (row_number, row) in enumerate(rows)
        if _header_score(row) >= 4
    ]
    if not candidates:
        return None
    index, row_number, row = max(candidates, key=lambda item: ( _header_score(item[2]), -item[1]))
    headers = [str(value or "").strip() for value in row]
    header_rows = [row_number]
    keys = {_label_key(value) for value in headers if str(value).strip()}
    is_single_row_schema = (
        ("parametername" in keys and "value" in keys)
        or ("component" in keys and ("molefractionwet" in keys or "molefractiondry" in keys))
    )
    if index > 0 and not is_single_row_schema:
        previous_number, previous = rows[index - 1]
        distinct_previous = {
            str(value).strip().casefold()
            for value in previous
            if value is not None and str(value).strip()
        }
        if len(distinct_previous) >= 2:
            headers = [
                " ".join(part for part in (str(previous[col]).strip() if previous[col] is not None else "", headers[col]) if part)
                for col in range(max(len(previous), len(headers)))
            ]
            header_rows.insert(0, previous_number)
    if index + 1 < len(rows):
        next_number, next_row = rows[index + 1]
        nonempty_next = [str(value).strip() for value in next_row if value is not None and str(value).strip()]
        unit_tokens = {
            "-", "—", "%", "vol%", "mol%", "wt%", "ppm", "ppmv", "m2/g", "m3/g", "m3/h",
            "nm3/h", "nm3/s", "kg/m3", "kg/h", "kg/s", "t/h", "ton/h", "ton/yr",
            "kgco2/h", "mmol/g", "mol/kg", "kpa", "mpa", "bar", "bar(a)", "pa", "°c",
            "degc", "k", "kw", "mw", "w", "gj/t", "kwh/t", "usd", "usd/yr",
        }
        if (
            len(nonempty_next) >= 2
            and all(_label_key(value).replace("degc", "c") in {_label_key(unit) for unit in unit_tokens} for value in nonempty_next)
        ):
            headers = [
                " ".join(part for part in (headers[col] if col < len(headers) else "", str(next_row[col]).strip() if col < len(next_row) and next_row[col] is not None else "") if part)
                for col in range(max(len(headers), len(next_row)))
            ]
            header_rows.append(next_number)
    return row_number, headers, header_rows


def _context_for_classification(
    workbook_context: str,
    sheet_name: str,
    headers: list[str],
    note: Any,
    reference: Any,
) -> tuple[str, str]:
    note_text = str(note or "")
    ref_text = str(reference or "")
    measured_header = " ".join(headers)
    return _classification(workbook_context, sheet_name, measured_header, note_text, ref_text)


def _extract_parameter(
    *,
    workbook_name: str,
    workbook_context: str,
    sheet_name: str,
    label: Any,
    raw_value: Any,
    unit_value: Any,
    row_number: int,
    value_column: int,
    label_column: int,
    header: list[str],
    extraction_method: str,
    context: Any = None,
    reference: Any = None,
    unit_column: int | None = None,
    context_column: int | None = None,
    reference_column: int | None = None,
    entity: dict[str, Any] | None = None,
    item_code: Any = None,
    formula_without_cached_value: bool = False,
) -> dict[str, Any]:
    label_text = str(label or "").strip()
    base_label, label_unit = _split_label_unit(label_text)
    canonical, dimension, confidence = _canonical_parameter(base_label)
    unit = _clean_unit(unit_value) or _clean_unit(label_unit) or _unit_from_header(
        header[value_column] if value_column < len(header) else ""
    )
    raw_text = "" if raw_value is None else str(raw_value).strip()
    status = "mapped" if canonical else "unmapped"
    issue = None
    parsed_value: Decimal | None = None
    alternatives: list[dict[str, Any]] = []
    normalized_value: Decimal | None = None
    normalized_unit: str | None = None
    assumptions: list[str] = []
    if formula_without_cached_value:
        status = "ambiguous"
        issue = "Formula has no cached result; the value was not calculated."
    elif raw_value is None or raw_text.casefold() in _MISSING_TEXT:
        status = "missing" if canonical else "unmapped"
        issue = "Value is blank and was not treated as zero."
    elif canonical and dimension:
        parsed_value, alternatives, issue = _numeric_value(raw_value, unit)
        if parsed_value is None:
            status = "ambiguous"
        elif not unit:
            status = "ambiguous"
            issue = "A numeric value was found but no explicit unit was supplied."
        else:
            normalized_value, normalized_unit, assumptions = normalize_engineering_value(
                parsed_value, unit, dimension
            )
            if normalized_value is None:
                status = "ambiguous"
                issue = f"Unit {unit!r} is not supported for {dimension}; original value was retained."
    elif canonical and dimension is None:
        parsed_value, alternatives, parse_issue = _numeric_value(raw_value, unit)
        if parse_issue and parsed_value is None and alternatives:
            status = "ambiguous"
            issue = parse_issue
        elif canonical in _NUMERIC_WITH_UNIT and parsed_value is not None and not unit:
            status = "ambiguous"
            issue = "A numeric value was found but no explicit unit was supplied."

    column_context = header[value_column] if value_column < len(header) else ""
    classification, verification = _context_for_classification(
        workbook_context, sheet_name, [str(column_context)], context, reference
    )
    if canonical is None:
        issue = issue or "No supported semantic mapping was found; original cell content is retained."

    column_name = get_column_letter(value_column + 1)
    label_cell = f"{get_column_letter(label_column + 1)}{row_number}"
    value_cell = f"{column_name}{row_number}"
    unit_cell = (
        f"{get_column_letter(unit_column + 1)}{row_number}"
        if unit_column is not None and unit_value is not None
        else None
    )
    context_cell = (
        f"{get_column_letter(context_column + 1)}{row_number}"
        if context_column is not None
        else None
    )
    reference_cell = (
        f"{get_column_letter(reference_column + 1)}{row_number}"
        if reference_column is not None
        else None
    )
    return {
        "parameter": canonical,
        "label": label_text,
        "raw_value": _json_value(raw_value),
        "parsed_value": float(parsed_value) if parsed_value is not None else None,
        "unit": unit,
        "normalized_value": float(normalized_value) if normalized_value is not None else None,
        "normalized_unit": normalized_unit,
        "basis": str(context).strip() if context is not None and str(context).strip() else None,
        "source_reference": str(reference).strip() if reference is not None and str(reference).strip() else None,
        "classification": classification,
        "verification_status": verification,
        "status": status,
        "issue": issue,
        "alternatives": alternatives,
        "assumptions": assumptions,
        "confidence": confidence,
        "extraction_method": extraction_method,
        "item_code": _json_value(item_code),
        "entity": entity or {},
        "source": {
            "file": workbook_name,
            "worksheet": sheet_name,
            "row": row_number,
            "column": column_name,
            "cell": value_cell,
            "label_cell": label_cell,
            "unit_cell": unit_cell,
            "context_cell": context_cell,
            "reference_cell": reference_cell,
        },
    }


def _value_column_indexes(
    headers: list[str],
    label_index: int,
    unit_index: int | None,
    *,
    item_table: bool,
) -> list[int]:
    if item_table:
        end = unit_index if unit_index is not None else len(headers)
        return [
            index
            for index in range(label_index + 1, end)
            if _label_key(headers[index]) not in {"item", "itemnumber", "itemno"}
        ] or [label_index + 1]
    value_columns = [
        index
        for index, value in enumerate(headers)
        if _label_key(value) in {"value", "measurement", "result", "specification", "engineeringvalue"}
    ]
    if value_columns:
        return value_columns[:1]
    return [label_index + 1] if label_index + 1 < len(headers) else []


def _table_fields(
    *,
    workbook_name: str,
    workbook_context: str,
    sheet_name: str,
    rows: list[tuple[int, list[Any], list[bool]]],
    header_row: int,
    headers: list[str],
    header_rows: list[int],
    field_limit: int,
) -> list[dict[str, Any]]:
    keys = [_label_key(value) for value in headers]
    unit_index = _unit_cell_index(headers)
    item_table = len(headers) > 1 and keys[0] in {"item", "itemnumber", "itemno"}
    component_table = "component" in keys and ("molefractionwet" in keys or "molefractiondry" in keys)
    label_index = next(
        (
            index for index, key in enumerate(keys)
            if key in {
                "input", "parameter", "parametername", "label", "name", "description",
                "propertyname", "itemdescription", "plantemissionparameter", "component",
            }
        ),
        1 if item_table else None,
    )

    row_value_index = next(
        (index for index, key in enumerate(keys) if key in {"value", "measurement", "result", "specification", "engineeringvalue"}),
        None,
    )
    key_value = (
        not item_table
        and not component_table
        and label_index in {0, 1}
        and len(headers) > 1
        and (
            row_value_index in {1, 2}
            or (len(keys) > 1 and keys[1] in {"value", "measurement", "result"})
        )
    )
    if key_value:
        value_columns = [row_value_index if row_value_index is not None else 1]
    elif item_table:
        assert label_index is not None
        value_columns = _value_column_indexes(headers, label_index, unit_index, item_table=True)
    elif component_table:
        value_columns = [
            index for index, key in enumerate(keys)
            if key in {"molefractionwet", "molefractiondry"}
        ]
    else:
        value_columns = [
            index
            for index, header in enumerate(headers)
            if index != label_index and _canonical_parameter(header)[0]
        ]

    stream_index = next(
        (
            index for index, key in enumerate(keys)
            if key in {"stream", "streamname", "gasstream", "gasstreamname"}
            or key.endswith(("streamname", "gasstream"))
        ),
        None,
    )
    industry_index = next(
        (
            index for index, key in enumerate(keys)
            if key in {"industry", "industrytype", "sector"} or key.endswith("industry")
        ),
        None,
    )
    basis_index = next(
        (
            index for index, key in enumerate(keys)
            if key in {"gasbasis", "compositionbasis", "wetdrybasis"}
            or key.endswith("compositionbasis")
        ),
        None,
    )
    note_indexes = [
        index for index, key in enumerate(keys)
        if any(term in key for term in ("basis", "condition", "status", "sourcetype", "assumptionlevel", "note", "context"))
        and index not in {label_index, unit_index, basis_index}
    ]
    reference_indexes = [
        index for index, key in enumerate(keys)
        if any(term in key for term in ("reference", "citation", "source"))
        and key != "sourcetype"
        and index not in {label_index, unit_index}
    ]
    output: list[dict[str, Any]] = []
    header_last_row = max(header_rows)
    for row_number, values, formula_flags in rows:
        if len(output) >= field_limit:
            break
        if row_number <= header_last_row:
            continue
        if not any(value is not None and str(value).strip() for value in values):
            continue
        entity: dict[str, Any] = {}
        if stream_index is not None and stream_index < len(values) and values[stream_index] is not None:
            entity["stream_name"] = str(values[stream_index]).strip()
        if industry_index is not None and industry_index < len(values):
            industry_text = str(values[industry_index] or "").strip()
            entity["industry"] = industry_text
            entity["industry_code"] = _INDUSTRIES.get(industry_text.casefold())
        if basis_index is not None and basis_index < len(values):
            entity["composition_basis"] = str(values[basis_index] or "").strip().casefold()

        if component_table:
            comp_index = keys.index("component")
            comp_label = values[comp_index] if comp_index < len(values) else None
            if comp_label is None or str(comp_label).strip().casefold() in {"particulate_matter", "pm", "particulates"}:
                continue
            item_code = values[0] if keys[0] == "recordid" and values else None
            note_text = " | ".join(
                str(values[idx]).strip()
                for idx in note_indexes
                if idx < len(values) and values[idx] is not None and str(values[idx]).strip()
            )
            reference = " | ".join(
                str(values[idx]).strip()
                for idx in reference_indexes
                if idx < len(values) and values[idx] is not None and str(values[idx]).strip()
            )
            for value_index in value_columns:
                basis_name = "wet" if keys[value_index] == "molefractionwet" else "dry"
                value = values[value_index] if value_index < len(values) else None
                formula_without_cached_value = (
                    value_index < len(formula_flags) and formula_flags[value_index] and value is None
                )
                row_entity = {
                    **entity,
                    "stream_name": f"Flue Gas ({basis_name.title()} Basis)",
                    "composition_basis": basis_name,
                }
                output.append(_extract_parameter(
                    workbook_name=workbook_name,
                    workbook_context=workbook_context,
                    sheet_name=sheet_name,
                    label=comp_label,
                    raw_value=value,
                    unit_value="mol/mol",
                    row_number=row_number,
                    value_column=value_index,
                    label_column=comp_index,
                    header=headers,
                    extraction_method="component_table",
                    context=f"{basis_name} basis | {note_text}".strip(" |"),
                    reference=reference,
                    unit_column=None,
                    context_column=note_indexes[0] if note_indexes else None,
                    reference_column=reference_indexes[0] if reference_indexes else None,
                    entity=row_entity,
                    item_code=item_code,
                    formula_without_cached_value=formula_without_cached_value,
                ))
                if len(output) >= field_limit:
                    break
            continue

        if item_table or key_value:
            label = values[label_index] if label_index is not None and label_index < len(values) else None
            item_code = values[0] if (item_table or keys[0] == "recordid") and values else None
            if label is None:
                continue
            for value_index in value_columns:
                value = values[value_index] if value_index < len(values) else None
                unit = values[unit_index] if unit_index is not None and unit_index < len(values) else None
                context_parts = [
                    str(values[index]).strip()
                    for index in note_indexes
                    if index < len(values) and values[index] is not None and str(values[index]).strip()
                ]
                if item_table and value_index < len(headers):
                    context_parts.insert(0, headers[value_index])
                reference = " | ".join(
                    str(values[index]).strip()
                    for index in reference_indexes
                    if index < len(values) and values[index] is not None and str(values[index]).strip()
                )
                context = " | ".join(context_parts)
                formula_without_cached_value = (
                    value_index < len(formula_flags) and formula_flags[value_index] and value is None
                )
                output.append(_extract_parameter(
                    workbook_name=workbook_name,
                    workbook_context=workbook_context,
                    sheet_name=sheet_name,
                    label=label,
                    raw_value=value,
                    unit_value=unit,
                    row_number=row_number,
                    value_column=value_index,
                    label_column=label_index,
                    header=headers,
                    extraction_method="item_table" if item_table else "key_value_table",
                    context=context,
                    reference=reference,
                    unit_column=unit_index,
                    context_column=note_indexes[0] if note_indexes else None,
                    reference_column=reference_indexes[0] if reference_indexes else None,
                    entity=entity,
                    item_code=item_code,
                    formula_without_cached_value=formula_without_cached_value,
                ))
                if len(output) >= field_limit:
                    break
            continue

        for value_index in value_columns:
            value = values[value_index] if value_index < len(values) else None
            header_text = headers[value_index] if value_index < len(headers) else f"Column {value_index + 1}"
            label_text, inline_unit = _split_label_unit(header_text)
            unit = inline_unit or (values[unit_index] if unit_index is not None and unit_index < len(values) else None)
            context_parts = [
                str(values[index]).strip()
                for index in note_indexes
                if index < len(values) and values[index] is not None and str(values[index]).strip()
            ]
            if entity.get("composition_basis"):
                context_parts.append(f"composition basis: {entity['composition_basis']}")
            reference = " | ".join(
                str(values[index]).strip()
                for index in reference_indexes
                if index < len(values) and values[index] is not None and str(values[index]).strip()
            )
            formula_without_cached_value = (
                value_index < len(formula_flags) and formula_flags[value_index] and value is None
            )
            output.append(_extract_parameter(
                workbook_name=workbook_name,
                workbook_context=workbook_context,
                sheet_name=sheet_name,
                label=label_text,
                raw_value=value,
                unit_value=unit,
                row_number=row_number,
                value_column=value_index,
                label_column=value_index,
                header=headers,
                extraction_method="column_table",
                context=" | ".join(context_parts) or None,
                reference=reference,
                unit_column=unit_index,
                context_column=note_indexes[0] if note_indexes else None,
                reference_column=reference_indexes[0] if reference_indexes else None,
                entity=entity,
                formula_without_cached_value=formula_without_cached_value,
            ))
    return output


def _contextual_parameters(parameters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    additions: list[dict[str, Any]] = []
    for item in parameters:
        context = str(item.get("basis") or "")
        source = item["source"]
        hours = re.search(r"([\d,]+(?:\.\d+)?)\s+annual operating hours", context, re.IGNORECASE)
        if hours:
            value = Decimal(hours.group(1).replace(",", ""))
            additions.append({
                **item,
                "parameter": "operating_hours_per_year",
                "label": "Annual operating hours (explicitly stated in source context)",
                "raw_value": hours.group(1),
                "parsed_value": float(value),
                "unit": "h/year",
                "normalized_value": None,
                "normalized_unit": None,
                "status": "mapped",
                "issue": "Value was explicitly extracted from the source-context cell; it remains a reported benchmark input.",
                "extraction_method": "contextual_value",
                "source": {
                    **source,
                    "cell": source.get("context_cell") or source["cell"],
                    "context_cell": source.get("context_cell") or source["cell"],
                },
            })
        flow_basis = re.search(
            r"(?:at\s*)?(-?\d+(?:\.\d+)?)\s*(?:degc|°c|c)\s*[,;]\s*(-?\d+(?:\.\d+)?)\s*bar",
            context,
            re.IGNORECASE,
        )
        if item.get("parameter") in {"gas_flow_rate", "normal_gas_flow_rate", "actual_gas_flow_rate"} and flow_basis:
            for parameter, label, value, unit, dimension in (
                ("flow_reference_temperature", "Flow reference temperature", flow_basis.group(1), "degC", "temperature"),
                ("flow_reference_pressure", "Flow reference pressure", flow_basis.group(2), "bar", "pressure"),
            ):
                normalized, normalized_unit, assumptions = normalize_engineering_value(
                    Decimal(value), unit, dimension
                )
                additions.append({
                    **item,
                    "parameter": parameter,
                    "label": label,
                    "raw_value": value,
                    "parsed_value": float(Decimal(value)),
                    "unit": unit,
                    "normalized_value": float(normalized) if normalized is not None else None,
                    "normalized_unit": normalized_unit,
                    "assumptions": assumptions,
                    "status": "mapped",
                    "issue": "Explicit flow-reference condition extracted from the same source-context cell.",
                    "extraction_method": "contextual_value",
                    "source": {
                        **source,
                        "context_cell": source.get("context_cell") or source["cell"],
                        "cell": source.get("context_cell") or source["cell"],
                    },
                })
    return additions


def _stream_candidates(parameters: list[dict[str, Any]], sheet_summaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    plant_basis_fields: list[dict[str, Any]] = []
    for item in parameters:
        sheet = str(item.get("source", {}).get("worksheet") or "")
        if _label_key(sheet) == "01plantbasis":
            plant_basis_fields.append(item)
        if item.get("parameter") in {
            *_COMPONENTS,
            "gas_flow_rate",
            "normal_gas_flow_rate",
            "actual_gas_flow_rate",
            "composition_basis",
            "composition_complete",
            "industry",
            "stream_name",
            "gas_temperature",
            "gas_pressure",
            "flow_reference_temperature",
            "flow_reference_pressure",
            "relative_humidity",
        }:
            entity = item.get("entity") or {}
            stream_name = str(
                entity.get("stream_name")
                or (item.get("raw_value") if item.get("parameter") == "stream_name" else "")
                or ""
            ).strip()
            if stream_name:
                groups[(sheet, stream_name)].append(item)
            elif re.search(r"plant|fluegas|emission", _label_key(sheet)) and _label_key(sheet) != "01plantbasis":
                groups[(sheet, "detected flue-gas section")].append(item)

    candidates = []
    for (sheet, label), fields in groups.items():
        if plant_basis_fields and _label_key(sheet) == "01fluegascomp":
            target_basis = "wet" if "wet" in label.casefold() else "dry"
            augmented = list(fields)
            for pfield in plant_basis_fields:
                param = pfield.get("parameter")
                raw_label = str(pfield.get("label") or "").casefold()
                if param in {"normal_gas_flow_rate", "actual_gas_flow_rate"}:
                    if target_basis == "wet" and "wet" not in raw_label:
                        continue
                    if target_basis == "dry" and "dry" not in raw_label:
                        continue
                augmented.append(pfield)
            fields = augmented
        by_parameter: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for field in fields:
            by_parameter[field["parameter"]].append(field)
        component_fields = [
            item for parameter, values in by_parameter.items()
            if parameter in _COMPONENTS
            for item in values
        ]
        flow_fields = [
            item
            for parameter in ("gas_flow_rate", "normal_gas_flow_rate", "actual_gas_flow_rate")
            for item in by_parameter.get(parameter, [])
        ]
        industry = next(
            (
                str(item.get("entity", {}).get("industry") or item.get("raw_value") or "").strip()
                for item in by_parameter.get("industry", [])
                if item.get("raw_value") is not None
            ),
            next(
                (
                    str(item.get("entity", {}).get("industry") or "").strip()
                    for item in fields
                    if item.get("entity", {}).get("industry")
                ),
                "",
            ),
        )
        industry_code = next(
            (
                code for label, code in _INDUSTRIES.items()
                if label in industry.casefold()
            ),
            None,
        )
        explicit_bases = {
            str(item.get("entity", {}).get("composition_basis") or "").casefold()
            for item in component_fields
            if item.get("entity", {}).get("composition_basis")
        }
        for item in component_fields:
            basis_match = re.search(r"\b(wet|dry)\s+basis\b", str(item.get("basis") or ""), re.IGNORECASE)
            if basis_match:
                explicit_bases.add(basis_match.group(1).casefold())
        basis = next(iter(explicit_bases)) if len(explicit_bases) == 1 else "unknown"
        fractions = [
            item["normalized_value"]
            for item in component_fields
            if item.get("normalized_value") is not None
        ]
        composition_sum = (
            sum(fractions)
            if fractions and len(fractions) == len(component_fields) and basis in {"wet", "dry"}
            else None
        )
        closure_residual = abs(1.0 - composition_sum) if composition_sum is not None else None
        classifications = {item["classification"] for item in fields}
        classification_priority = (
            "engineering_assumption",
            "unverified_benchmark",
            "calculated_value",
            "published_experimental_data",
            "user_input",
        )
        classification = next(
            (item for item in classification_priority if item in classifications),
            "unknown",
        )
        explicit_stream_name = (
            bool((fields[0].get("entity") or {}).get("stream_name"))
            or bool(by_parameter.get("stream_name"))
        )
        complete_values = [
            str(item.get("raw_value") or "").strip().casefold()
            for item in by_parameter.get("composition_complete", [])
        ]
        reconciled_note = any(
            "reconciled to 1.000000" in str(item.get("basis") or "").casefold()
            for item in component_fields
        )
        composition_complete = reconciled_note or any(
            value in {"true", "yes", "complete", "all components"} for value in complete_values
        )
        reasons = []
        if not industry_code:
            reasons.append("A supported industry could not be identified from the uploaded project data.")
        if not flow_fields or not any(item.get("normalized_value") is not None for item in flow_fields):
            reasons.append("A uniquely interpretable gas flow rate with supported units is missing.")
        if not any(item["parameter"] == "co2_mole_fraction" and item.get("normalized_value") is not None for item in component_fields):
            reasons.append("A single CO2 concentration and basis are not available.")
        if basis == "unknown":
            reasons.append("A common wet/dry composition basis is not explicit for all reported components.")
        if composition_sum is None:
            reasons.append("No component fractions could be normalized for a composition check.")
        elif closure_residual > 0.005:
            reasons.append(f"Detected component fractions do not close to unity (absolute residual {closure_residual:.6g}).")
        else:
            if not composition_complete:
                reasons.append("Composition closure is only apparent; the workbook does not state that all components are included.")
        master_basis_wet = (
            _label_key(sheet) == "01fluegascomp"
            and basis == "wet"
            and any(item.get("classification") == "user_input" for item in flow_fields)
            and reconciled_note
        )
        if classification != "user_input" and not master_basis_wet:
            reasons.append(f"Source classification is {classification}; it is retained as a candidate, not active plant data.")
        if not explicit_stream_name:
            reasons.append("No explicit stream name was supplied; the worksheet section is retained as a candidate only.")
        ready = (
            explicit_stream_name
            and industry_code is not None
            and basis in {"wet", "dry"}
            and (classification == "user_input" or master_basis_wet)
            and bool(flow_fields)
            and any(item["parameter"] == "co2_mole_fraction" and item.get("normalized_value") is not None for item in component_fields)
            and composition_sum is not None
            and closure_residual is not None
            and closure_residual <= 0.005
            and composition_complete
        )
        condition_fields = [
            item
            for parameter in (
                "gas_temperature",
                "gas_pressure",
                "flow_reference_temperature",
                "flow_reference_pressure",
                "relative_humidity",
            )
            for item in by_parameter.get(parameter, [])
        ]
        candidates.append({
            "name": label if explicit_stream_name else f"{sheet}: {label}",
            "worksheet": sheet,
            "industry": industry or None,
            "industry_code": industry_code,
            "composition_basis": basis,
            "components": [
                {
                    "component_code": _COMPONENTS[item["parameter"]],
                    "value": item["parsed_value"],
                    "unit": item["unit"],
                    "normalized_value": item["normalized_value"],
                    "normalized_unit": item["normalized_unit"],
                    "source": item["source"],
                    "classification": item["classification"],
                }
                for item in component_fields
            ],
            "flow": [
                {
                    "value": item["parsed_value"],
                    "unit": item["unit"],
                    "normalized_value": item["normalized_value"],
                    "normalized_unit": item["normalized_unit"],
                    "source": item["source"],
                    "classification": item["classification"],
                }
                for item in flow_fields
            ],
            "conditions": [
                {
                    "parameter": item["parameter"],
                    "value": item["parsed_value"],
                    "unit": item["unit"],
                    "normalized_value": item["normalized_value"],
                    "normalized_unit": item["normalized_unit"],
                    "source": item["source"],
                    "classification": item["classification"],
                }
                for item in condition_fields
            ],
            "composition_sum": composition_sum,
            "absolute_closure_residual": closure_residual,
            "composition_complete": composition_complete,
            "classification": classification,
            "status": "ready_for_project_record" if ready else "review_required",
            "project_record_created": False,
            "reasons": reasons,
        })
    return candidates


def interpret_engineering_data(
    content: bytes,
    filename: str,
    file_format: str,
    content_sha256: str,
) -> dict[str, Any]:
    workbook_context = filename
    worksheet_rows: list[tuple[str, list[tuple[int, list[Any], list[bool]]], list[str]]] = []
    truncated_sheets: set[str] = set()
    if file_format == "csv":
        try:
            text = content.decode("utf-8-sig")
            reader = csv.reader(io.StringIO(text, newline=""), strict=True)
            rows = []
            for row_number, row in enumerate(reader, start=1):
                if row_number > _MAX_EXTRACTION_ROWS:
                    truncated_sheets.add(Path(filename).stem)
                    break
                if len(row) > _MAX_EXTRACTION_COLUMNS:
                    truncated_sheets.add(Path(filename).stem)
                    row = row[:_MAX_EXTRACTION_COLUMNS]
                rows.append((row_number, row, [False] * len(row)))
        except (UnicodeDecodeError, csv.Error) as error:
            raise EngineeringDataExtractionError("CSV extraction requires valid UTF-8 comma-separated data.") from error
        workbook_context += " " + " ".join(str(value) for row in rows[:3] for value in row[1] if value)
        worksheet_rows.append((Path(filename).stem, rows, []))
    elif file_format == "xlsx":
        formula_book = None
        value_book = None
        try:
            formula_book = load_workbook(io.BytesIO(content), data_only=False, read_only=True, keep_links=False)
            value_book = load_workbook(io.BytesIO(content), data_only=True, read_only=True, keep_links=False)
            if not formula_book.worksheets:
                raise EngineeringDataExtractionError("The uploaded workbook contains no worksheets.")
            merged_by_sheet = _merged_ranges_by_sheet(content)
            title_fragments = []
            for sheet in value_book.worksheets:
                first_rows = list(sheet.iter_rows(min_row=1, max_row=min(sheet.max_row or 1, 3), values_only=True))
                title_fragments.extend(str(value) for row in first_rows for value in row if value is not None)
                paired_rows = []
                formula_sheet = formula_book[sheet.title]
                for row_number, (formula_row, value_row) in enumerate(
                    zip(formula_sheet.iter_rows(values_only=False), sheet.iter_rows(values_only=True)),
                    start=1,
                ):
                    if row_number > _MAX_EXTRACTION_ROWS:
                        truncated_sheets.add(sheet.title)
                        break
                    if len(value_row) > _MAX_EXTRACTION_COLUMNS:
                        truncated_sheets.add(sheet.title)
                    paired_rows.append((
                        row_number,
                        list(value_row[:_MAX_EXTRACTION_COLUMNS]),
                        [cell.data_type == "f" for cell in formula_row[:_MAX_EXTRACTION_COLUMNS]],
                    ))
                merged_ranges = merged_by_sheet.get(sheet.title, [])
                _expand_merged_header_cells(paired_rows, merged_ranges)
                worksheet_rows.append((sheet.title, paired_rows, merged_ranges))
            workbook_context += " " + " ".join(title_fragments[:80])
        except EngineeringDataExtractionError:
            raise
        except (InvalidFileException, KeyError, OSError, TypeError, ValueError) as error:
            raise EngineeringDataExtractionError("The uploaded workbook could not be interpreted safely.") from error
        finally:
            if formula_book is not None:
                formula_book.close()
            if value_book is not None:
                value_book.close()
    elif file_format == "json":
        try:
            payload = json.loads(content.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise EngineeringDataExtractionError("JSON extraction requires valid UTF-8 JSON data.") from error
        rows = [[ "Input", "Value", "Unit", "Context" ]]
        def _flatten_json(obj: Any, prefix: str = "") -> None:
            if isinstance(obj, dict):
                for key, val in obj.items():
                    next_key = f"{prefix}.{key}" if prefix else str(key)
                    if isinstance(val, dict):
                        _flatten_json(val, next_key)
                    elif isinstance(val, list):
                        rows.append([str(key), json.dumps(val), None, f"json:{next_key}"])
                    else:
                        inferred_unit = None
                        lk = str(key).casefold()
                        if lk.endswith("_c"): inferred_unit = "°C"
                        elif lk.endswith("_mol_kg"): inferred_unit = "mol/kg"
                        elif lk.endswith("_kj_mol"): inferred_unit = "kJ/mol"
                        elif lk.endswith("_s"): inferred_unit = "s"
                        elif lk.endswith("_m_s"): inferred_unit = "m/s"
                        elif lk.endswith("_m"): inferred_unit = "m"
                        elif lk.endswith("_kwh"): inferred_unit = "USD/kWh" if "price" in lk else "kWh"
                        elif lk.endswith("_gj"): inferred_unit = "USD/GJ" if "price" in lk else "GJ"
                        elif lk.endswith("_usd"): inferred_unit = "USD"
                        elif lk.endswith("_usd_year"): inferred_unit = "USD/year"
                        elif lk.endswith("_years"): inferred_unit = "years"
                        elif lk.endswith("_per_year"): inferred_unit = "h/year"
                        elif lk.endswith("_mol_mol"): inferred_unit = "mol/mol"
                        elif lk.endswith("_fraction"): inferred_unit = "fraction"
                        elif lk.endswith("_tonne_captured"): inferred_unit = "kWh/t CO2 captured" if "electricity" in lk else "MJ/t CO2 captured"
                        rows.append([str(key).replace("_", " "), val, inferred_unit, f"json:{next_key}"])
        if isinstance(payload, dict):
            _flatten_json(payload)
        else:
            rows.append(["records", json.dumps(payload), None, "json:root"])
        paired_rows = [(idx, row, [False] * len(row)) for idx, row in enumerate(rows, start=1)]
        workbook_context += " " + filename
        worksheet_rows.append((Path(filename).stem, paired_rows, []))
    else:
        raise EngineeringDataExtractionError(f"Unsupported engineering data format: {file_format}.")

    workbook_context = workbook_context[:6000]
    parameters: list[dict[str, Any]] = []
    worksheet_summaries = []
    excluded_field_count = 0
    for sheet_name, rows, merged_ranges in worksheet_rows:
        nonempty = [
            (row_number, values, flags)
            for row_number, values, flags in rows
            if any(value is not None and str(value).strip() for value in values)
        ]
        header = _find_header([(row_number, values) for row_number, values, _ in nonempty[:40]])
        excluded = bool(_EXCLUDED_SHEET.search(sheet_name.casefold())) or (
            "validation" in _label_key(sheet_name) or "machinelearning" in _label_key(sheet_name)
        )
        if excluded:
            worksheet_summaries.append({
                "sheet_name": sheet_name,
                "role": "excluded_research_data",
                "header_rows": header[2] if header else [],
                "table_count": 0,
                "parameter_count": 0,
                "excluded": True,
                "merged_ranges": merged_ranges,
                "warnings": ["Research or validation worksheet is preserved but excluded from plant and process inputs."],
            })
            excluded_field_count += len(nonempty)
            continue

        if header is None:
            worksheet_summaries.append({
                "sheet_name": sheet_name,
                "role": "unmapped",
                "header_rows": [],
                "table_count": 0,
                "parameter_count": 0,
                "excluded": False,
                "merged_ranges": merged_ranges,
                "warnings": ["No supported table header was detected; source cells are not interpreted as engineering inputs."],
            })
            continue

        header_row, headers, header_rows = header
        remaining_field_limit = max(_MAX_EXTRACTED_PARAMETERS - len(parameters), 0)
        fields = _table_fields(
            workbook_name=filename,
            workbook_context=workbook_context,
            sheet_name=sheet_name,
            rows=nonempty,
            header_row=header_row,
            headers=headers,
            header_rows=header_rows,
            field_limit=remaining_field_limit,
        )
        if len(fields) >= remaining_field_limit:
            truncated_sheets.add(sheet_name)
        parameters.extend(fields)
        role = (
            "industrial_process"
            if re.search(r"plant|fluegas|process|equipment|energy|economic|tea", _label_key(sheet_name))
            else "unclassified_data"
        )
        warnings = []
        if sheet_name in truncated_sheets:
            warnings.append(
                f"Extraction was limited to {_MAX_EXTRACTION_ROWS:,} rows, {_MAX_EXTRACTION_COLUMNS} columns, or {_MAX_EXTRACTED_PARAMETERS:,} fields; the original upload remains unchanged."
            )
        if not any(field.get("parameter") for field in fields):
            warnings.append("A table was found, but no columns or row labels matched supported engineering fields.")
        worksheet_summaries.append({
            "sheet_name": sheet_name,
            "role": role,
            "header_rows": header_rows,
            "header": headers,
            "table_count": 1,
            "parameter_count": len(fields),
            "excluded": False,
            "merged_ranges": merged_ranges,
            "warnings": warnings,
        })

    parameters.extend(_contextual_parameters(parameters))
    grouped_values: dict[tuple[str, str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in parameters:
        if item.get("parameter") and item.get("normalized_value") is not None:
            entity = item.get("entity") or {}
            key = (
                str(item["source"]["worksheet"]),
                str(entity.get("stream_name") or ""),
                str(item["parameter"]),
                str(item.get("item_code") or ""),
                str(item.get("basis") or ""),
            )
            grouped_values[key].append(item)
    contradictions = []
    for (sheet, entity, parameter, _item_code, _basis), fields in grouped_values.items():
        if len({item["normalized_value"] for item in fields}) > 1:
            contradictions.append({
                "worksheet": sheet,
                "entity": entity or None,
                "parameter": parameter,
                "source_cells": [item["source"]["cell"] for item in fields],
                "values": [item["normalized_value"] for item in fields],
                "issue": "Multiple distinct values map to the same parameter and entity; no value was selected.",
            })
            for item in fields:
                item["status"] = "ambiguous"
                item["issue"] = "Conflicting values were found for this parameter and entity."

    candidates = _stream_candidates(parameters, worksheet_summaries)
    if contradictions:
        contradictory_sheets = {item["worksheet"] for item in contradictions}
        for candidate in candidates:
            if candidate["worksheet"] in contradictory_sheets:
                candidate["status"] = "review_required"
                candidate["reasons"].append("Conflicting values were found elsewhere in the source worksheet.")
    present_parameters = {item["parameter"] for item in parameters if item.get("parameter") and item["status"] == "mapped"}
    required = (
        ("gas flow rate", {"gas_flow_rate", "normal_gas_flow_rate", "actual_gas_flow_rate"}),
        ("CO2 concentration on a single explicit basis", {"co2_mole_fraction"}),
        ("annual operating hours", {"operating_hours_per_year"}),
    )
    missing_inputs = [
        label for label, alternatives in required
        if not present_parameters.intersection(alternatives)
    ]
    unmapped_count = sum(item["status"] == "unmapped" for item in parameters)
    attention_count = sum(item["status"] in {"ambiguous", "missing"} for item in parameters)
    warnings = []
    if contradictions:
        warnings.append(f"{len(contradictions)} contradictory parameter group(s) require review.")
    if excluded_field_count:
        warnings.append(
            f"{excluded_field_count} non-empty rows from research/validation worksheets were excluded from engineering inputs."
        )
    if missing_inputs:
        warnings.append("Some inputs required by downstream calculations are missing or ambiguous.")
    if unmapped_count:
        warnings.append(f"{unmapped_count} extracted field(s) have no supported semantic mapping.")
    if truncated_sheets:
        warnings.append("One or more worksheets exceeded automatic interpretation limits; inspect the original file and Advanced Settings.")
    status = "completed" if not warnings and not attention_count and not unmapped_count else "completed_with_warnings"
    return {
        "status": status,
        "file_name": filename,
        "content_sha256": content_sha256,
        "worksheet_names": [summary["sheet_name"] for summary in worksheet_summaries],
        "worksheets": worksheet_summaries,
        "parameters": parameters,
        "stream_candidates": candidates,
        "contradictions": contradictions,
        "unmapped_count": unmapped_count,
        "attention_count": attention_count,
        "excluded_research_row_count": excluded_field_count,
        "missing_required_inputs": missing_inputs,
        "warnings": warnings,
    }
