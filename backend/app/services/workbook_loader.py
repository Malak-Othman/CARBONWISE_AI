import hashlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[3]
WORKBOOK_PATH = (
    PROJECT_ROOT
    / "industrial_data"
    / "CO2_Capture_Verified_Benchmark_Data (1).xlsx"
)

SHEET_SECTIONS = {
    "Cover_&_References": "reference metadata",
    "1_Material_Properties": "adsorbent and material properties",
    "2_Adsorption_&_Kinetics": "adsorption and desorption cycles",
    "3_Plant_&_Flue_Gas": "industrial plant and flue gas",
    "4_Process_&_Equipment": "process and equipment design",
    "5_TEA_&_Financials": "techno-economic and carbon analysis",
    "6_ML_&_Validation_Data": "excluded legacy ML/validation data",
    "7_Energy_&_Heat_Balance": "thermodynamics and energy requirements",
}


def _classification(worksheet: str, source_text: str) -> str:
    if worksheet == "7_Energy_&_Heat_Balance" and "DOI:" in source_text:
        return "published experimental data"
    if worksheet == "5_TEA_&_Financials":
        return "engineering assumption"
    if worksheet == "6_ML_&_Validation_Data":
        return "unverified benchmark"
    if worksheet == "Cover_&_References":
        return "unverified benchmark"
    if "Measured" in source_text or "Dataset" in source_text or "Pilot" in source_text:
        return "unverified benchmark"
    if worksheet in {"1_Material_Properties", "2_Adsorption_&_Kinetics"}:
        return "unverified benchmark"
    return "engineering assumption"


@lru_cache(maxsize=2)
def load_benchmark_workbook(path_string: str | None = None) -> dict[str, Any]:
    path = WORKBOOK_PATH if path_string is None else Path(path_string)
    if not path.is_file():
        raise FileNotFoundError(f"Cement benchmark workbook not found: {path}")

    raw = path.read_bytes()
    workbook = load_workbook(path, data_only=True)
    worksheets: dict[str, Any] = {}

    for sheet in workbook.worksheets:
        rows = []
        header = None
        for row in sheet.iter_rows(values_only=True):
            values = [value for value in row]
            if not any(value is not None for value in values):
                continue
            if header is None:
                first = str(values[0]).strip() if values and values[0] is not None else ""
                if first and (
                    "Item #" in first
                    or "Category / Domain" in first
                    or "Parameter" in first
                ):
                    header = values
                    continue
                continue

            if len(values) >= 6:
                item = values[0]
                name = values[1]
                value = values[2]
                unit = values[3]
                basis = values[4]
                reference = values[5] if len(values) > 5 else None
            elif len(values) >= 5:
                item = values[0]
                name = values[1]
                value = values[2]
                unit = values[3]
                basis = values[4]
                reference = None
            else:
                item = name = value = unit = basis = reference = None

            if name is None and item is not None:
                name = str(item)

            if name is None:
                continue
            source_text = " ".join(
                str(part) for part in (basis, reference) if part is not None
            )
            rows.append({
                "worksheet": sheet.title,
                "item": str(item) if item is not None else None,
                "parameter": str(name),
                "value": value,
                "unit": None if unit is None or str(unit).strip() == "" else str(unit),
                "basis": None if basis is None else str(basis),
                "source_reference": None if reference is None else str(reference),
                "classification": _classification(sheet.title, source_text),
            })

        worksheets[sheet.title] = {
            "section": SHEET_SECTIONS.get(sheet.title, "unmapped"),
            "parameters": rows,
        }

    return {
        "path": str(path),
        "filename": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "worksheet_names": workbook.sheetnames,
        "worksheets": worksheets,
    }


def find_parameter(
    data: dict[str, Any],
    worksheet: str,
    item_prefix: str,
) -> dict[str, Any] | None:
    for parameter in data["worksheets"][worksheet]["parameters"]:
        item = parameter.get("item")
        if item is not None and str(item).startswith(item_prefix):
            return parameter
    return None


def first_number(text: Any) -> float | None:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    match = re.search(r"-?\d+(?:,\d{3})*(?:\.\d+)?", str(text).replace("�", ""))
    if not match:
        return None
    return float(match.group(0).replace(",", ""))


def nominal_number(text: Any) -> float | None:
    if text is None:
        return None
    nominal = re.search(r"Nominal:\s*-?\d+(?:\.\d+)?", str(text))
    if nominal:
        return first_number(nominal.group(0))
    return first_number(text)
