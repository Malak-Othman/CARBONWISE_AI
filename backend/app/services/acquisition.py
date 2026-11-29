import csv
import io
import json
from collections import OrderedDict
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[3]
TEMPLATE_DIRECTORY = PROJECT_ROOT / "templates"

SUPPORTED_TEMPLATES = {
    "industrial_source_metadata.csv",
    "flue_gas_composition.csv",
    "sorbent_properties.csv",
    "capture_technologies.csv",
    "process_configurations.csv",
    "operating_conditions.csv",
    "energy_and_emissions.csv",
    "economic_inputs.csv",
}


def parse_acquisition_csv(template_name: str, csv_text: str) -> tuple[list[str], list[dict[str, str]]]:
    if template_name not in SUPPORTED_TEMPLATES:
        raise ValueError("Unsupported acquisition template.")
    template_path = TEMPLATE_DIRECTORY / template_name
    if not template_path.is_file():
        raise ValueError("Acquisition template is unavailable.")
    with template_path.open("r", encoding="utf-8-sig", newline="") as handle:
        expected_header = next(csv.reader(handle))

    reader = csv.DictReader(io.StringIO(csv_text), restkey="_extra")
    header = reader.fieldnames or []
    if header != expected_header:
        raise ValueError("CSV header does not match the established acquisition template schema.")
    rows = list(reader)
    for row in rows:
        if "_extra" in row:
            raise ValueError("CSV row contains values outside the template schema.")
        if any(str(value or "").strip() for value in row.values()):
            continue
    return header, rows


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _json_object(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError("A *_json column contains invalid JSON.") from error
    if not isinstance(parsed, dict):
        raise ValueError("A *_json column must contain a JSON object.")
    return parsed


def literature_groups(template_name: str, rows: list[dict[str, str]]) -> OrderedDict[str, list[dict[str, str]]]:
    group_column = {
        "flue_gas_composition.csv": "source_name",
        "sorbent_properties.csv": "material_name",
        "operating_conditions.csv": "scenario_name",
        "energy_and_emissions.csv": "scenario_name",
    }.get(template_name)
    if group_column is None:
        return OrderedDict()
    grouped: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
    for row in rows:
        key = _clean(row.get(group_column)) or "Unavailable source name"
        grouped.setdefault(key, []).append(row)
    return grouped


def literature_parameter_from_row(template_name: str, row: dict[str, str]) -> dict[str, Any]:
    if template_name == "flue_gas_composition.csv":
        parameter_name = f"{row['component_code']} composition"
        value = _clean(row.get("value"))
        unit = _clean(row.get("original_unit"))
        basis = _clean(row.get("composition_basis"))
        experimental = {
            "stream_name": _clean(row.get("stream_name")),
            "temperature": {
                "value": _clean(row.get("temperature_value")),
                "unit": _clean(row.get("temperature_unit")),
            },
            "total_pressure": {
                "value": _clean(row.get("total_pressure_value")),
                "unit": _clean(row.get("total_pressure_unit")),
            },
            "co2_partial_pressure": {
                "value": _clean(row.get("co2_partial_pressure_value")),
                "unit": _clean(row.get("co2_partial_pressure_unit")),
            },
        }
        page = table = figure = None
    elif template_name == "sorbent_properties.csv":
        parameter_name = _clean(row.get("parameter_name")) or "Unavailable parameter"
        value = _clean(row.get("value"))
        unit = _clean(row.get("original_unit"))
        basis = _clean(row.get("basis"))
        experimental = _json_object(row.get("experimental_conditions_json"))
        page = _clean(row.get("page"))
        table = _clean(row.get("table"))
        figure = _clean(row.get("figure"))
    elif template_name in {"operating_conditions.csv", "energy_and_emissions.csv"}:
        parameter_name = _clean(row.get("parameter_name")) or "Unavailable parameter"
        value = _clean(row.get("value"))
        unit = _clean(row.get("original_unit"))
        basis = _clean(row.get("basis"))
        if template_name == "operating_conditions.csv":
            experimental = _json_object(row.get("experimental_conditions_json"))
        else:
            experimental = {
                "system_boundary": _clean(row.get("system_boundary")),
                "measurement_or_estimate_method": _clean(row.get("measurement_or_estimate_method")),
            }
        page = _clean(row.get("page")) if template_name == "operating_conditions.csv" else None
        table = _clean(row.get("table")) if template_name == "operating_conditions.csv" else None
        figure = _clean(row.get("figure")) if template_name == "operating_conditions.csv" else None
    else:
        raise ValueError("Template cannot produce literature parameters.")

    return {
        "parameter_name": parameter_name,
        "value": value,
        "unit": unit,
        "unit_source": _clean(row.get("unit_source")) or _clean(row.get("original_unit")),
        "parameter_definition": parameter_name,
        "basis": basis,
        "source_doi": _clean(row.get("source_doi")) or _clean(row.get("doi")),
        "source_url": _clean(row.get("source_url")) or _clean(row.get("source_reference")),
        "full_citation": _clean(row.get("full_citation")),
        "page": page,
        "table": table,
        "figure": figure,
        "experimental_conditions": experimental,
        "data_classification": "literature_data",
        "verification_status": "unverified",
        "applicability": _clean(row.get("applicability")),
        "uncertainty": _clean(row.get("uncertainty")),
        "limitations": [value for value in [_clean(row.get("limitations"))] if value],
    }
