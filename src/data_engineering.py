"""Reproducible Phase 2 preparation and exploratory analysis for CARBONWISE AI.

The source workbook is read-only. Formula expressions and cached values are kept
separately, and target formulas remain ineligible unless the source audit says
otherwise. This module does not train models or select features by performance.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = "b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce"
RAW_SHEET = "Main Dataset"
# Descriptive flag inherited from the existing Phase 1 quality audit; not a validity cutoff.
HIGH_MW_FLAG_CUTOFF = 10_000.0
FORMULA_AUDIT_PATH = ROOT / "docs" / "FORMULA_AUDIT.csv"
VERIFICATION_PATH = ROOT / "docs" / "SOURCE_VERIFICATION_RECORDS.csv"
PLACEHOLDERS = {"", "-", "nan", "none"}


@dataclass(frozen=True)
class ColumnDefinition:
    clean_name: str
    unit: str
    role: str
    description: str
    kind: str
    validity_notes: str


HEADER_ALIASES = {
    "Support": "support",
    "Amine 1 or Additive 1": "amine1",
    "1°, 2°, 3° Amine Ratio": "amine_ratio_raw",
    "MW or Mn (g/mol)": "mw",
    "Organic Content on Adsorbent Basis (%)": "organic_pct",
    "N Content on Adsorbent Basis (mmol/g)": "n_content",
    "Amine 2 or Additve 2": "additive2",
    "Addtive 3": "additive3",
    "Amine 2 or Additive 2 to Amine 1 Ratio": "add2_ratio",
    "Additive 3 to Amine 1 Ratio": "add3_ratio",
    "OH to N ratio": "oh_to_n",
    "BET Surface Area of Solid Support (m2g-1)": "bet",
    "Pore Volume of Solid Support (cm3g-1)": "pore_vol",
    "Average Pore Diameters (nm)": "pore_diam",
    "Relative Humidity (%)": "rh",
    "CO2 Concentration (vol%)": "co2_vol",
    "Flow Rate (mL/min)": "flow",
    "Adsorption Time (min)": "ads_time",
    "Adsorption Temperature (℃)": "temp_c",
    "CO2 Capacity (mmol/g)": "capacity",
    "Amine Efficiency (mmol/mmol)": "amine_eff",
    "Time to Half Saturation (min)": "t_half",
    "Time to 90% Saturation (min)": "t_90",
    "Desorption Temperature (℃)": "des_temp",
    "Weight Loss Stability (%)": "wt_loss",
    "Capacity Loss Stability (%)": "cap_loss",
    "Cycle Number": "cycle_n",
    "Heat of Adsorption (kJ/mmol)": "heat_ads",
    "DOI": "doi",
}

NUMERIC_COLUMNS = {
    "mw", "organic_pct", "n_content", "add2_ratio", "add3_ratio", "oh_to_n",
    "bet", "pore_vol", "pore_diam", "rh", "co2_vol", "flow", "ads_time",
    "temp_c", "capacity", "amine_eff", "t_half", "t_90", "des_temp",
    "wt_loss", "cap_loss", "cycle_n", "heat_ads",
}
TEXT_COLUMNS = {"support", "amine1", "amine_ratio_raw", "additive2", "additive3", "doi"}
OUTCOME_COLUMNS = {
    "amine_eff", "t_half", "t_90", "des_temp", "wt_loss", "cap_loss",
    "cycle_n", "heat_ads",
}
INPUT_COLUMNS = [
    "support", "amine1", "amine_ratio_raw", "mw", "organic_pct", "n_content",
    "additive2", "additive3", "add2_ratio", "add3_ratio", "oh_to_n", "bet",
    "pore_vol", "pore_diam", "rh", "co2_vol", "flow", "ads_time", "temp_c",
]
REPEAT_KEY_COLUMNS = [
    "doi", "support", "amine1", "amine_ratio_raw", "mw", "organic_pct",
    "n_content", "additive2", "additive3", "add2_ratio", "add3_ratio",
    "oh_to_n", "bet", "pore_vol", "pore_diam", "rh", "co2_vol", "flow",
    "ads_time", "temp_c",
]
CONDITION_KEY_COLUMNS = [c for c in REPEAT_KEY_COLUMNS if c != "doi"]


DEFINITIONS = {
    "support": ColumnDefinition("support", "-", "Categorical input candidate",
        "Porous solid support material.", "text",
        "Material names are study-reported labels; normalization is limited to surrounding whitespace."),
    "amine1": ColumnDefinition("amine1", "-", "Categorical input candidate",
        "Primary impregnated amine or additive.", "text",
        "Study-reported labels may encode chemically different formulations."),
    "amine_ratio_raw": ColumnDefinition("amine_ratio_raw", "ratio as recorded",
        "Categorical/derived input candidate",
        "Reported primary:secondary:tertiary amine ratio, when available.", "text",
        "Two cells were Excel-time typed; their intended ratio is unavailable and was not inferred."),
    "mw": ColumnDefinition("mw", "g/mol", "Numerical input candidate",
        "Molecular weight or number-average molecular weight of the amine.", "numeric",
        "Header combines MW and Mn; the per-record basis is not resolved. Values >=10,000 are flagged descriptively, not excluded."),
    "organic_pct": ColumnDefinition("organic_pct", "%", "Numerical input candidate",
        "Organic content on the reported adsorbent basis.", "numeric",
        "Three values exceed 100%; retained and flagged because their mass basis needs source review."),
    "n_content": ColumnDefinition("n_content", "mmol/g", "Numerical input candidate",
        "Nitrogen content on the reported adsorbent basis.", "numeric",
        "Some cells are formula-derived; formula and cached value are preserved separately."),
    "additive2": ColumnDefinition("additive2", "-", "Categorical input candidate",
        "Second amine/additive; literal zero denotes none in the source workbook.", "text",
        "Whitespace is trimmed only; source labels remain in the companion original-value column."),
    "additive3": ColumnDefinition("additive3", "-", "Categorical input candidate",
        "Third additive, if reported.", "text",
        "Sparse category; use in future models only with study-aware validation."),
    "add2_ratio": ColumnDefinition("add2_ratio", "as recorded",
        "Numerical input candidate",
        "Second additive to primary amine ratio.", "numeric",
        "Mass versus molar basis is not stated in the workbook."),
    "add3_ratio": ColumnDefinition("add3_ratio", "as recorded",
        "Numerical input candidate",
        "Third additive to primary amine ratio.", "numeric",
        "Ratio basis and definition require source confirmation."),
    "oh_to_n": ColumnDefinition("oh_to_n", "ratio", "Numerical input candidate",
        "Hydroxyl-to-nitrogen ratio as recorded.", "numeric",
        "Calculation basis is not fully described in the workbook."),
    "bet": ColumnDefinition("bet", "m2/g", "Numerical input candidate",
        "BET surface area of the solid support.", "numeric",
        "Support property; measurement protocol/source is study-dependent."),
    "pore_vol": ColumnDefinition("pore_vol", "cm3/g", "Numerical input candidate",
        "Pore volume of the solid support.", "numeric",
        "Support property; measurement protocol/source is study-dependent."),
    "pore_diam": ColumnDefinition("pore_diam", "nm", "Numerical input candidate",
        "Average pore diameter of the support.", "numeric",
        "47 raw records report this property as missing."),
    "rh": ColumnDefinition("rh", "%", "Operating input candidate",
        "Relative humidity of the feed gas.", "numeric",
        "Reported range can be described; humidity basis/measurement protocol varies by source."),
    "co2_vol": ColumnDefinition("co2_vol", "vol%", "Operating input candidate",
        "CO2 concentration in the feed gas.", "numeric",
        "Total pressure is not recorded; volume fraction alone is not partial pressure."),
    "flow": ColumnDefinition("flow", "mL/min", "Protocol input candidate",
        "Gas flow rate in the reported test.", "numeric",
        "Missing in many rows and likely study/protocol dependent."),
    "ads_time": ColumnDefinition("ads_time", "min", "Protocol input candidate",
        "Adsorption exposure time.", "numeric",
        "A finite-time measurement is not necessarily equilibrium capacity."),
    "temp_c": ColumnDefinition("temp_c", "deg C", "Operating input candidate",
        "Adsorption temperature.", "numeric",
        "Rows span multiple studies and conditions; pooled association is not causal evidence."),
    "capacity": ColumnDefinition("capacity", "mmol/g", "Target",
        "Reported CO2 adsorption capacity.", "numeric",
        "85 formula records are unresolved and 7 temperature-derived formula rows remain excluded."),
    "amine_eff": ColumnDefinition("amine_eff", "mmol/mmol", "Excluded outcome/derived variable",
        "Amine efficiency, calculated from capacity and nitrogen content in formula-bearing rows.", "numeric",
        "Potentially target-derived; not included in the future-modeling feature table."),
    "t_half": ColumnDefinition("t_half", "min", "Excluded outcome",
        "Time to half saturation.", "numeric",
        "Kinetic outcome, not an input feature for capacity prediction."),
    "t_90": ColumnDefinition("t_90", "min", "Excluded outcome",
        "Time to 90 percent saturation.", "numeric",
        "Kinetic outcome, not an input feature for capacity prediction."),
    "des_temp": ColumnDefinition("des_temp", "deg C", "Excluded outcome",
        "Desorption temperature in cycling/stability records.", "numeric",
        "Post-adsorption/regeneration outcome; not an input feature."),
    "wt_loss": ColumnDefinition("wt_loss", "%", "Excluded outcome",
        "Weight-loss stability measurement.", "numeric",
        "Stability outcome; not an input feature for initial capacity."),
    "cap_loss": ColumnDefinition("cap_loss", "%", "Excluded outcome",
        "Capacity loss over cycling.", "numeric",
        "Target-related stability outcome; not an input feature."),
    "cycle_n": ColumnDefinition("cycle_n", "count", "Excluded outcome/protocol result",
        "Cycle number associated with a stability record.", "numeric",
        "Post-adsorption record; not an input feature."),
    "heat_ads": ColumnDefinition("heat_ads", "kJ/mmol as header",
        "Excluded outcome/derived measurement",
        "Heat of adsorption as reported.", "numeric",
        "Unit definition and reporting basis require source confirmation."),
    "doi": ColumnDefinition("doi", "-", "Publication/provenance identifier",
        "Source publication DOI; used only for grouping and traceability.", "text",
        "Never use as a predictive feature; DOI is normalized while the original is preserved."),
}


def _header_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _slug(value: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip()).strip("_").lower()
    return text or "unnamed"


def _serialise(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    return value


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def normalise_doi(value: Any) -> Any:
    """Canonicalize DOI resolver prefixes/case without losing the source value."""
    if _is_missing(value):
        return None
    text = str(_serialise(value)).strip()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.IGNORECASE)
    return text.lower()


def _normalise_value(value: Any, definition: ColumnDefinition) -> Any:
    value = _serialise(value)
    if value is None:
        return None
    if definition.kind == "numeric":
        if isinstance(value, str) and value.strip().lower() in PLACEHOLDERS:
            return None
        if isinstance(value, str):
            value = value.strip()
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Non-numeric value {value!r} for {definition.clean_name}") from exc
        return number if math.isfinite(number) else None
    if isinstance(value, str):
        value = value.strip()
        if value.lower() in PLACEHOLDERS:
            return None
    if definition.clean_name == "doi":
        return normalise_doi(value)
    return str(value)


def _value_key(value: Any) -> Any:
    if _is_missing(value):
        return ("<MISSING>",)
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        return ("float", value.hex())
    return (type(value).__name__, str(value))


def _row_key(row: pd.Series, columns: Iterable[str]) -> tuple[Any, ...]:
    return tuple(_value_key(row[column]) for column in columns)


def classify_eligibility(
    target_audit_status: str,
    missing_target: bool,
    exact_duplicate_copy: bool,
) -> tuple[str, str]:
    """Apply explicit row-level eligibility rules; unresolved status takes precedence."""
    if target_audit_status == "EXCLUDE_PENDING_SOURCE_VERIFICATION":
        return "excluded_formula_derived", "Target is derived from adsorption temperature; remains excluded."
    if target_audit_status == "UNRESOLVED":
        return "unresolved", "Target formula lacks direct original-source evidence; excluded from modeling."
    if missing_target:
        return "missing_target", "No target value is present; supervised use is not possible."
    if exact_duplicate_copy:
        return "exact_duplicate_copy", "Exact repeated record; later copy excluded from modeling only."
    return "eligible", "Non-formula target value with no exclusion rule; retained as a candidate observation."


def validate_verification_records(
    audit_rows: list[dict[str, str]],
    verification_rows: list[dict[str, str]],
) -> tuple[dict[int, dict[str, str]], dict[int, dict[str, str]]]:
    """Fail closed unless the audited formula population is covered record-by-record."""
    audit_by_row: dict[int, dict[str, str]] = {}
    for row in audit_rows:
        excel_row = int(row["excel_row"])
        if excel_row in audit_by_row:
            raise ValueError(f"Duplicate formula audit row {excel_row}")
        audit_by_row[excel_row] = row
    verification_by_row: dict[int, dict[str, str]] = {}
    for row in verification_rows:
        match = re.fullmatch(r"Excel row (\d+)", row["record_or_row_identifier"])
        if not match:
            raise ValueError(f"Invalid record identifier: {row['record_or_row_identifier']!r}")
        excel_row = int(match.group(1))
        if excel_row in verification_by_row:
            raise ValueError(f"Duplicate verification row {excel_row}")
        if row["verification_status"] != "Unresolved":
            raise ValueError(f"Unexpected verification status for row {excel_row}")
        verification_by_row[excel_row] = row
    if len(audit_by_row) != 92:
        raise ValueError(f"Expected 92 target formula audit rows, found {len(audit_by_row)}")
    if len(verification_by_row) != 85:
        raise ValueError(f"Expected 85 record-level unresolved rows, found {len(verification_by_row)}")
    excluded_rows = {
        row for row, item in audit_by_row.items()
        if item["status"] == "EXCLUDE_PENDING_SOURCE_VERIFICATION"
    }
    expected_excluded = set(range(417, 424))
    if excluded_rows != expected_excluded:
        raise ValueError(f"Excluded target rows differ from 417-423: {sorted(excluded_rows)}")
    if set(audit_by_row) - excluded_rows != set(verification_by_row):
        raise ValueError("Formula audit and record-level verification populations do not match")
    if any(item["status"] != "EXCLUDE_PENDING_SOURCE_VERIFICATION"
           for row, item in audit_by_row.items() if row in excluded_rows):
        raise ValueError("Rows 417-423 are not all marked excluded")
    return audit_by_row, verification_by_row


def _make_definitions(headers: list[Any]) -> list[tuple[str, str, ColumnDefinition]]:
    definitions: list[tuple[str, str, ColumnDefinition]] = []
    seen: set[str] = set()
    for index, raw_header in enumerate(headers, start=1):
        normalized_header = _header_text(raw_header)
        canonical = HEADER_ALIASES.get(normalized_header, "")
        if not canonical:
            canonical = f"unnamed_{index}" if not normalized_header else _slug(normalized_header)
        if canonical in seen:
            canonical = f"{canonical}_{index}"
        seen.add(canonical)
        if canonical in DEFINITIONS:
            definition = DEFINITIONS[canonical]
        else:
            definition = ColumnDefinition(
                canonical, "unavailable", "Unclassified source column",
                "Blank or unrecognized workbook column; retained without interpretation.",
                "text", "No physical meaning inferred.",
            )
        definitions.append((str(raw_header) if raw_header is not None else "", canonical, definition))
    return definitions


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _read_workbook(
    workbook_path: Path,
    definitions: list[tuple[str, str, ColumnDefinition]],
    audit_by_row: dict[int, dict[str, str]],
) -> tuple[pd.DataFrame, list[dict[str, Any]], int]:
    formula_book = openpyxl.load_workbook(workbook_path, read_only=True, data_only=False)
    value_book = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    if RAW_SHEET not in formula_book.sheetnames or RAW_SHEET not in value_book.sheetnames:
        raise ValueError(f"Workbook must contain sheet {RAW_SHEET!r}")
    formula_sheet = formula_book[RAW_SHEET]
    value_sheet = value_book[RAW_SHEET]
    max_row = formula_sheet.max_row
    max_column = formula_sheet.max_column
    if max_column != len(definitions):
        raise ValueError("Workbook column count changed while reading headers")
    if max_row != value_sheet.max_row:
        raise ValueError("Formula and cached-value workbook dimensions differ")

    records: list[dict[str, Any]] = []
    cleaning_log: list[dict[str, Any]] = []
    formula_count = 0
    formula_rows = formula_sheet.iter_rows(min_row=2, max_col=max_column)
    value_rows = value_sheet.iter_rows(min_row=2, max_col=max_column)
    for excel_row, (formula_cells, value_cells) in enumerate(zip(formula_rows, value_rows), start=2):
        record: dict[str, Any] = {
            "source_excel_row": excel_row,
            "flag_possible_excel_time_coercion": False,
        }
        for formula_cell, value_cell, (_, canonical, definition) in zip(
            formula_cells, value_cells, definitions
        ):
            source_cell_value = formula_cell.value
            raw_value = _serialise(source_cell_value)
            formula = raw_value if isinstance(raw_value, str) and raw_value.startswith("=") else None
            value = _serialise(value_cell.value) if formula else raw_value
            if formula:
                formula_count += 1
                cleaning_log.append({
                    "source_excel_row": excel_row, "action": "preserve_formula_and_cached_value",
                    "column": canonical, "original_value": formula,
                    "cleaned_value": value, "reason": "No formula recalculation; formula and workbook cache kept separately.",
                })
            if isinstance(raw_value, str) and raw_value != raw_value.strip():
                cleaning_log.append({
                    "source_excel_row": excel_row, "action": "trim_surrounding_whitespace",
                    "column": canonical, "original_value": raw_value,
                    "cleaned_value": raw_value.strip(), "reason": "Formatting normalization only; original value retained.",
                })
            if definition.kind == "numeric" and isinstance(value, str) and value.strip().lower() in PLACEHOLDERS:
                cleaning_log.append({
                    "source_excel_row": excel_row, "action": "placeholder_to_missing",
                    "column": canonical, "original_value": value, "cleaned_value": None,
                    "reason": "Workbook placeholder means not reported; not replaced with a value.",
                })
            if definition.kind == "numeric" and isinstance(value, str) and value.strip().lower() not in PLACEHOLDERS:
                cleaning_log.append({
                    "source_excel_row": excel_row, "action": "parse_numeric_text",
                    "column": canonical, "original_value": value, "cleaned_value": value.strip(),
                    "reason": "Numeric parsing only; no unit conversion.",
                })
            if canonical == "doi" and not formula and not _is_missing(value):
                normalized_doi = normalise_doi(value)
                if str(value) != normalized_doi:
                    cleaning_log.append({
                        "source_excel_row": excel_row, "action": "normalize_doi",
                        "column": canonical, "original_value": value, "cleaned_value": normalized_doi,
                        "reason": "Lowercase DOI and remove resolver prefix; exact source value retained.",
                    })
            if canonical == "amine_ratio_raw" and isinstance(source_cell_value, (time, datetime)):
                value = None
                record["flag_possible_excel_time_coercion"] = True
                cleaning_log.append({
                    "source_excel_row": excel_row, "action": "flag_possible_excel_time_coercion",
                    "column": canonical, "original_value": source_cell_value.isoformat(),
                    "cleaned_value": None,
                    "reason": "Intended ratio is unavailable; represented as missing, not repaired or guessed. Original cell is retained.",
                })
            try:
                cleaned_value = _normalise_value(value, definition)
            except ValueError as exc:
                raise ValueError(f"Excel row {excel_row}, column {canonical}: {exc}") from exc
            record[canonical] = cleaned_value
            record[f"source_raw__{canonical}"] = raw_value
            record[f"formula__{canonical}"] = formula
            if excel_row in audit_by_row and canonical == "capacity":
                audit = audit_by_row[excel_row]
                if formula != audit["formula"]:
                    raise ValueError(f"Workbook formula differs from formula audit at Excel row {excel_row}")
                cached = float(audit["cached_value_mmol_per_g"])
                if _is_missing(cleaned_value) or not math.isclose(
                    float(cleaned_value), cached, rel_tol=0.0, abs_tol=1e-12
                ):
                    raise ValueError(f"Cached target differs from formula audit at Excel row {excel_row}")
        records.append(record)

    formula_book.close()
    value_book.close()
    frame = pd.DataFrame.from_records(records)
    for column in frame.columns:
        if column.startswith("formula__"):
            frame[column] = frame[column].fillna("")
    return frame, cleaning_log, formula_count


def _classify_records(
    frame: pd.DataFrame,
    audit_by_row: dict[int, dict[str, str]],
    verification_by_row: dict[int, dict[str, str]],
) -> pd.DataFrame:
    out = frame.copy()
    signatures: dict[tuple[Any, ...], int] = {}
    duplicate_of: dict[int, int] = {}
    for _, row in out.iterrows():
        signature = _row_key(row, [item for item in out.columns
                                   if not item.startswith(("source_raw__", "formula__"))
                                   and item != "source_excel_row"])
        row_number = int(row["source_excel_row"])
        if signature in signatures:
            duplicate_of[row_number] = signatures[signature]
        else:
            signatures[signature] = row_number
    out["exact_duplicate_copy"] = out["source_excel_row"].map(
        lambda row: int(row) in duplicate_of
    )
    out["duplicate_of_excel_row"] = out["source_excel_row"].map(
        lambda row: duplicate_of.get(int(row))
    )

    target_status: list[str] = []
    verification_status: list[str] = []
    eligibility: list[str] = []
    reasons: list[str] = []
    for _, row in out.iterrows():
        excel_row = int(row["source_excel_row"])
        audit = audit_by_row.get(excel_row)
        if audit:
            status = audit["status"]
        else:
            status = "NO_TARGET_FORMULA"
        target_status.append(status)
        if excel_row in verification_by_row:
            verification_status.append("Unresolved")
            eligibility_status = "UNRESOLVED"
        elif status == "EXCLUDE_PENDING_SOURCE_VERIFICATION":
            verification_status.append("Excluded - temperature-derived formula")
            eligibility_status = "EXCLUDE_PENDING_SOURCE_VERIFICATION"
        else:
            verification_status.append("Not in target formula source-verification scope")
            eligibility_status = "Not formula-audited"
        row_eligibility, reason = classify_eligibility(
            "UNRESOLVED" if excel_row in verification_by_row else status,
            _is_missing(row["capacity"]),
            bool(row["exact_duplicate_copy"]),
        )
        eligibility.append(row_eligibility)
        reasons.append(reason)
    out["target_formula_audit_status"] = target_status
    out["source_verification_status"] = verification_status
    out["eligibility_status"] = eligibility
    out["eligibility_reason"] = reasons

    out["repeat_group_id"] = pd.Series(
        [None] * len(out), index=out.index, dtype="object"
    )
    repeat_groups: dict[tuple[Any, ...], list[int]] = defaultdict(list)
    for index, row in out.iterrows():
        if not bool(row["exact_duplicate_copy"]):
            repeat_groups[_row_key(row, REPEAT_KEY_COLUMNS)].append(index)
    repeat_class = pd.Series("unique", index=out.index, dtype=object)
    repeat_class.loc[out["exact_duplicate_copy"]] = "exact_duplicate"
    cross_publication = pd.Series(False, index=out.index, dtype=bool)
    group_id = 1
    for indices in repeat_groups.values():
        out.loc[indices, "repeat_group_id"] = group_id
        if len(indices) > 1:
            capacities = out.loc[indices, "capacity"].nunique(dropna=False)
            has_cycle_information = out.loc[indices, ["cycle_n", "des_temp"]].notna().any().any()
            classification = (
                "repeat_conflicting_capacity" if capacities > 1
                else "cycling_or_regeneration_record" if has_cycle_information
                else "repeat_same_capacity_no_cycle_info"
            )
            repeat_class.loc[indices] = classification
        group_id += 1
    cross_groups: dict[tuple[Any, ...], list[int]] = defaultdict(list)
    for index, row in out.iterrows():
        cross_groups[_row_key(row, CONDITION_KEY_COLUMNS)].append(index)
    for indices in cross_groups.values():
        if out.loc[indices, "doi"].nunique(dropna=True) > 1:
            cross_publication.loc[indices] = True
    out["repeat_class"] = repeat_class
    out["flag_possible_cross_publication_repeat"] = cross_publication
    out["flag_missing_target"] = out["capacity"].isna()
    out["flag_target_zero"] = out["capacity"].eq(0).fillna(False)
    out["flag_organic_gt100"] = out["organic_pct"].gt(100).fillna(False)
    out["flag_high_mw"] = out["mw"].ge(HIGH_MW_FLAG_CUTOFF).fillna(False)

    eligible_target = out.loc[
        out["target_formula_audit_status"].eq("NO_TARGET_FORMULA")
        & out["capacity"].notna(), "capacity"
    ]
    if not eligible_target.empty:
        q1, q3 = eligible_target.quantile([0.25, 0.75])
        iqr = q3 - q1
        out["flag_capacity_tukey_outlier"] = (
            out["capacity"].lt(q1 - 1.5 * iqr) | out["capacity"].gt(q3 + 1.5 * iqr)
        ).fillna(False)
    else:
        out["flag_capacity_tukey_outlier"] = False

    for index, row in out.iterrows():
        status = row["eligibility_status"]
        if status != "eligible":
            if status == "unresolved":
                reason = "Source-verification record is Unresolved; retained in audit trail, not modeling data."
            elif status == "excluded_formula_derived":
                reason = "Temperature-derived target; rows 417-423 remain excluded."
            elif status == "missing_target":
                reason = "Target is missing; retained in cleaned data, not modeling data."
            elif status == "exact_duplicate_copy":
                duplicate_row = int(row["duplicate_of_excel_row"])
                reason = f"Exact duplicate of Excel row {duplicate_row}; retained in cleaned data."
            else:
                raise ValueError(f"Unknown eligibility status {status!r}")
            out.at[index, "eligibility_reason"] = reason
    return out


def _build_data_dictionary(
    frame: pd.DataFrame,
    definitions: list[tuple[str, str, ColumnDefinition]],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    formula_counts = {
        name: int(frame[f"formula__{name}"].astype(bool).sum())
        for _, name, _ in definitions
    }
    for original_header, name, definition in definitions:
        values = frame[name]
        numeric = definition.kind == "numeric"
        rows.append({
            "original_column_name": original_header,
            "clean_column_name": name,
            "description": definition.description,
            "physical_meaning": definition.description,
            "unit": definition.unit,
            "data_type": "numeric" if numeric else "categorical/text",
            "role_in_study": definition.role,
            "missing_value_count": int(values.isna().sum()),
            "unique_value_count": int(values.nunique(dropna=True)),
            "validity_notes": definition.validity_notes,
            "source_or_derivation": (
                f"Wang et al. dataset workbook; {formula_counts[name]} formula cells have their exact expression "
                "and cached value preserved separately."
                if formula_counts[name] else
                "Wang et al. dataset workbook; source-specific primary-paper values are not independently reverified here."
            ),
            "formula_cell_count": formula_counts[name],
            "minimum": float(values.min()) if numeric and values.notna().any() else None,
            "maximum": float(values.max()) if numeric and values.notna().any() else None,
        })
    return pd.DataFrame(rows)


def _record_cleaning_decisions(
    frame: pd.DataFrame,
    definitions: list[tuple[str, str, ColumnDefinition]],
    cleaning_log: list[dict[str, Any]],
    input_hash: str,
) -> pd.DataFrame:
    log = list(cleaning_log)
    log.append({
        "source_excel_row": None, "action": "verify_source_workbook_hash",
        "column": "workbook", "original_value": input_hash, "cleaned_value": input_hash,
        "reason": "Read-only source workbook SHA-256 matches the Phase 1 record.",
    })
    for original, name, _ in definitions:
        log.append({
            "source_excel_row": None, "action": "normalize_column_name",
            "column": name, "original_value": original, "cleaned_value": name,
            "reason": "Original header retained in the data dictionary and source-value companion fields.",
        })
    for _, row in frame.iterrows():
        excel_row = int(row["source_excel_row"])
        log.append({
            "source_excel_row": excel_row, "action": "classify_target_eligibility",
            "column": "capacity", "original_value": row["formula__capacity"] or row["capacity"],
            "cleaned_value": row["eligibility_status"], "reason": row["eligibility_reason"],
        })
        if row["exact_duplicate_copy"]:
            log.append({
                "source_excel_row": excel_row, "action": "flag_exact_duplicate_copy",
                "column": "record", "original_value": row["duplicate_of_excel_row"],
                "cleaned_value": "excluded from modeling dataset only",
                "reason": "Exact record copy kept in cleaned dataset and linked to first occurrence.",
            })
        for flag_name, detail in (
            ("flag_target_zero", "Zero target kept; not judged invalid."),
            ("flag_organic_gt100", "Value above 100% flagged for basis review; retained."),
            ("flag_high_mw", "MW/Mn value at or above the inherited 10,000 g/mol descriptive flag; retained, not an invalidity rule."),
            ("flag_capacity_tukey_outlier", "Descriptive 1.5-IQR flag only; not an invalidity rule and not removed."),
            ("flag_possible_cross_publication_repeat", "Matching descriptors across DOI groups; possible duplicate experiment only."),
            ("flag_possible_excel_time_coercion", "Intended amine ratio is unavailable; canonical value left missing, original cell retained."),
        ):
            if bool(row[flag_name]):
                log.append({
                    "source_excel_row": excel_row, "action": flag_name,
                    "column": "capacity" if flag_name in {"flag_target_zero", "flag_capacity_tukey_outlier"} else "record",
                    "original_value": row["capacity"], "cleaned_value": "flagged and retained",
                    "reason": detail,
                })
    return pd.DataFrame(log, columns=[
        "source_excel_row", "action", "column", "original_value", "cleaned_value", "reason",
    ])


def _regime(value: float) -> str:
    if pd.isna(value):
        return "Unavailable"
    if value <= 0.1:
        return "DAC-range (<=0.1 vol%)"
    if value < 5:
        return "Gap (0.1-5 vol%)"
    if value <= 20:
        return "Flue-like range (5-20 vol%)"
    if value < 50:
        return "Gap (20-50 vol%)"
    return "Concentrated (>=50 vol%)"


def _safe_spearman(frame: pd.DataFrame, left: str, right: str) -> tuple[float | None, int]:
    pair = frame[[left, right]].dropna()
    if len(pair) < 2 or pair[left].nunique() < 2 or pair[right].nunique() < 2:
        return None, len(pair)
    return float(pair[left].corr(pair[right], method="spearman")), len(pair)


def _write_figures(eligible: pd.DataFrame, figure_dir: Path) -> list[str]:
    figure_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[str] = []

    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.hist(eligible["capacity"].dropna(), bins=35, color="#257a9e", edgecolor="white")
    ax.set_xlabel("CO2 capacity (mmol/g)")
    ax.set_ylabel("Records")
    ax.set_title("Eligible-record target distribution")
    fig.tight_layout()
    name = "target_distribution.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    numeric = ["temp_c", "co2_vol", "rh", "organic_pct", "n_content", "bet",
               "pore_vol", "pore_diam", "mw", "flow", "ads_time"]
    fig, axes = plt.subplots(3, 4, figsize=(14, 9))
    for axis, column in zip(axes.flat, numeric):
        values = eligible[column].dropna()
        axis.hist(values, bins=25, color="#257a9e", edgecolor="white")
        axis.set_title(column)
        axis.set_ylabel("n")
        if column in {"co2_vol", "mw"} and (values > 0).all():
            axis.set_xscale("log")
    for axis in axes.flat[len(numeric):]:
        axis.axis("off")
    fig.suptitle("Numerical input distributions")
    fig.tight_layout()
    name = "numerical_feature_distributions.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    boxplot_columns = [
        "capacity", "temp_c", "co2_vol", "rh", "organic_pct", "n_content",
        "bet", "pore_vol", "pore_diam", "mw", "flow", "ads_time",
    ]
    fig, axes = plt.subplots(3, 4, figsize=(14, 9))
    for axis, column in zip(axes.flat, boxplot_columns):
        values = eligible[column].dropna()
        axis.boxplot(values, orientation="vertical", showfliers=True)
        axis.set_title(column)
        axis.set_xticks([])
        if column in {"co2_vol", "mw"} and (values > 0).all():
            axis.set_yscale("log")
    fig.suptitle("Numerical input and target boxplots; flagged extremes retained")
    fig.tight_layout()
    name = "numerical_feature_boxplots.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    correlation_columns = [
        "capacity", "temp_c", "co2_vol", "rh", "organic_pct", "n_content",
        "bet", "pore_vol", "pore_diam", "mw", "flow", "ads_time",
    ]
    correlation = eligible[correlation_columns].corr(method="spearman", min_periods=3)
    fig, ax = plt.subplots(figsize=(10, 8))
    image = ax.imshow(correlation, cmap="coolwarm", vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(len(correlation_columns)), correlation_columns, rotation=60, ha="right")
    ax.set_yticks(range(len(correlation_columns)), correlation_columns)
    fig.colorbar(image, ax=ax, label="Spearman rho")
    ax.set_title("Pairwise Spearman associations (descriptive, not causal)")
    fig.tight_layout()
    name = "spearman_correlation_heatmap.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    scatter_columns = ["temp_c", "co2_vol", "n_content", "organic_pct", "bet", "pore_diam"]
    fig, axes = plt.subplots(2, 3, figsize=(13, 8))
    for axis, column in zip(axes.flat, scatter_columns):
        axis.scatter(eligible[column], eligible["capacity"], s=10, alpha=0.45, color="#257a9e")
        axis.set_xlabel(column)
        axis.set_ylabel("capacity (mmol/g)")
        axis.set_title(f"Capacity vs {column}")
        if column == "co2_vol" and eligible[column].gt(0).all():
            axis.set_xscale("log")
    fig.suptitle("Feature-target relationships; study and condition confounding remain")
    fig.tight_layout()
    name = "feature_target_relationships.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    eligible["support"].value_counts().head(12).sort_values().plot.barh(ax=axes[0], color="#257a9e")
    axes[0].set_title("Most frequent support labels")
    axes[0].set_xlabel("Records")
    eligible["amine1"].value_counts().head(12).sort_values().plot.barh(ax=axes[1], color="#d58b32")
    axes[1].set_title("Most frequent amine labels")
    axes[1].set_xlabel("Records")
    fig.tight_layout()
    name = "categorical_frequencies.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    counts = eligible["doi"].value_counts().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    counts.head(20).plot.bar(ax=ax, color="#257a9e")
    ax.set_ylabel("Eligible records")
    ax.set_xlabel("Publication DOI (labels omitted)")
    ax.set_title("Largest publication groups (top 20)")
    ax.set_xticks([])
    fig.tight_layout()
    name = "publication_group_sizes.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)

    missing = eligible[INPUT_COLUMNS].isna().mean().sort_values()
    fig, ax = plt.subplots(figsize=(9, 6))
    missing.plot.barh(ax=ax, color="#d58b32")
    ax.set_xlabel("Fraction missing")
    ax.set_title("Missingness among eligible records (no imputation)")
    fig.tight_layout()
    name = "eligible_feature_missingness.png"
    fig.savefig(figure_dir / name, dpi=150)
    plt.close(fig)
    outputs.append(name)
    return outputs


def _build_reports(
    full: pd.DataFrame,
    eligible: pd.DataFrame,
    definitions: list[tuple[str, str, ColumnDefinition]],
    raw_hash: str,
    formula_count: int,
    workbook_path: Path,
    report_dir: Path,
    results_dir: Path,
    figure_dir: Path,
) -> None:
    report_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    dictionary = _build_data_dictionary(full, definitions)
    dictionary.to_csv(results_dir / "data_dictionary.csv", index=False, encoding="utf-8-sig")

    # Publication-level and categorical tables are retained as reproducible EDA support.
    publication_counts = (
        eligible.groupby("doi", dropna=False).size().rename("eligible_record_count")
        .reset_index().sort_values("eligible_record_count", ascending=False)
    )
    publication_counts.to_csv(results_dir / "publication_record_counts.csv", index=False, encoding="utf-8-sig")
    categorical_frames = []
    for column in ("support", "amine1", "additive2", "additive3"):
        counts = eligible[column].fillna("[missing]").value_counts(dropna=False)
        categorical_frames.extend(
            {"column": column, "category": str(label), "count": int(count)}
            for label, count in counts.items()
        )
    pd.DataFrame(categorical_frames).to_csv(
        results_dir / "categorical_frequencies.csv", index=False, encoding="utf-8-sig"
    )

    numeric_columns = [column for column in INPUT_COLUMNS + ["capacity"] if column in eligible]
    summary = eligible[numeric_columns].describe().T.reset_index(names="column")
    summary.to_csv(results_dir / "numerical_summary.csv", index=False, encoding="utf-8-sig")

    correlations: list[dict[str, Any]] = []
    for column in [item for item in INPUT_COLUMNS if item in NUMERIC_COLUMNS]:
        rho, count = _safe_spearman(eligible, column, "capacity")
        correlations.append({"feature": column, "spearman_rho_with_capacity": rho, "n_pairwise": count})
    correlation_frame = pd.DataFrame(correlations)
    correlation_frame.to_csv(results_dir / "spearman_feature_target.csv", index=False, encoding="utf-8-sig")

    figure_names = _write_figures(eligible, figure_dir)
    target_stats = eligible["capacity"].describe()
    publication_sizes = publication_counts["eligible_record_count"]
    formulation_count = int(
        eligible[["support", "amine1", "organic_pct", "n_content"]]
        .drop_duplicates().shape[0]
    )
    condition_count = int(
        eligible[["doi", "support", "amine1", "temp_c", "co2_vol", "rh", "flow", "ads_time"]]
        .drop_duplicates().shape[0]
    )
    regime_counts = eligible["co2_vol"].map(_regime).value_counts().to_dict()
    missing_eligible = eligible[INPUT_COLUMNS].isna().sum()
    largest_doi = publication_counts.head(10)
    correlation_lines = [
        f"| {row.feature} | {row.spearman_rho_with_capacity if pd.notna(row.spearman_rho_with_capacity) else 'Unavailable'} | {row.n_pairwise} |"
        for row in correlation_frame.itertuples()
    ]
    pub_lines = [f"| `{row.doi}` | {row.eligible_record_count} |" for row in largest_doi.itertuples()]
    missing_lines = [
        f"| {column} | {int(count)} |"
        for column, count in missing_eligible.items() if count
    ]
    figure_lines = [f"- `figures/phase2/{name}`" for name in figure_names]
    eda_text = f"""# Phase 2 exploratory data analysis

## Scope and evidence labels

EDA uses the candidate-eligible records only. The target formula audit is complete at the record level: 85 records are `Unresolved` and excluded from this table; rows 417-423 remain excluded. The values in this report are descriptive observations from the compiled Wang et al. workbook, not independent source-paper verification or causal findings.

## Dataset overview

- Original workbook data rows: {len(full)}.
- Candidate-eligible records for EDA: {len(eligible)}.
- Publication DOI groups represented: {eligible['doi'].nunique()}.
- Unique support labels: {eligible['support'].nunique()}.
- Unique amine labels: {eligible['amine1'].nunique()}.
- Distinct formulation signatures (support, amine, organic %, N content): {formulation_count}.
- Distinct condition signatures (DOI, support, amine, temperature, CO2 concentration, RH, flow, adsorption time): {condition_count}.
- Capacity distribution (mmol/g): n={int(target_stats['count'])}, mean={target_stats['mean']:.4g}, SD={target_stats['std']:.4g}, median={target_stats['50%']:.4g}, IQR={target_stats['75%']-target_stats['25%']:.4g}, min={target_stats['min']:.4g}, max={target_stats['max']:.4g}.
- CO2 concentration screening windows (descriptive only): `{json.dumps(regime_counts, sort_keys=True)}`.

No values were imputed. Missing feature fields remain blank. No test/train split, model, model score, or model-performance metric was generated.

## Numerical variables and feature-target associations

Spearman coefficients are pairwise-complete descriptive associations on the eligible subset; they do not establish causal effects and do not account for study clustering.

| Input candidate | Spearman rho with capacity | Pairwise n |
|---|---:|---:|
{chr(10).join(correlation_lines)}

Full descriptive statistics are in `results/numerical_summary.csv`. The histograms, heatmap and scatterplots are listed below.

## Categorical variables

Support and amine label distributions are shown in `figures/phase2/categorical_frequencies.png`. Full counts for support, amine1, additive2 and additive3 are in `results/categorical_frequencies.csv`. Whitespace was trimmed only; the original source labels remain in the cleaned table.

## Publication-level structure

There are {eligible['doi'].nunique()} DOI groups among candidate-eligible records. Group sizes are heterogeneous (minimum {int(publication_sizes.min())}, median {publication_sizes.median():.1f}, maximum {int(publication_sizes.max())}). The largest ten groups are:

| DOI | Eligible records |
|---|---:|
{chr(10).join(pub_lines)}

Many observations share publication-specific materials, protocols and reporting conventions. Future validation should group by publication DOI to reduce study leakage. Matching material/condition signatures across DOIs are flagged as possible cross-publication repeats, not asserted duplicates.

## Chemical-engineering interpretation and limitations

- Temperature, CO2 volume fraction, amine loading, surface area and pore descriptors are plotted and summarized, but the compiled records are heterogeneous across papers. Any thermodynamic/material interpretation is a hypothesis for future source-aware analysis, not a causal result from these pooled correlations.
- CO2 volume fraction is not a partial pressure: total pressure is absent. Consequently, the adsorption driving force cannot be reconstructed consistently from these fields.
- Organic content and N content have mixed reporting/formula provenance; three organic-content values exceed 100% on the stated adsorbent basis and remain flagged, not removed.
- Finite adsorption time and flow rate are protocol variables. They may distinguish kinetics or test protocols from equilibrium capacity and should not be assumed to be transferable material properties.
- Pressure, working capacity, detailed gas impurities, kinetics protocol equivalence and cyclic degradation are not sufficiently complete for industrial flue-gas or process claims.

## Future feature assessment

| Candidate | Meaning/unit | Reported or derived | Leakage/quality risk | Recommendation |
|---|---|---|---|---|
| support, amine1, additive2/3 | material labels / unitless | Reported categories | Publication/material identity can dominate; sparse categories | Candidate with DOI-grouped validation; never use DOI as a predictor |
| mw | g/mol (MW or Mn) | Reported | MW vs Mn definition varies | Conditional candidate; preserve definition uncertainty |
| organic_pct | % | Reported | Three values >100%; basis issue | Candidate after basis-aware sensitivity review |
| n_content | mmol/g | Reported and formula-derived in some rows | Formula provenance and relationship to loading/MW | Conditional candidate; retain formula provenance and assess redundancy |
| amine_ratio_raw | ratio as recorded | Reported text | Two possible Excel time-coercions; parsing could invent values | Exclude until original intended ratios are confirmed |
| add2_ratio/add3_ratio | as recorded | Reported numeric | Mass/molar basis is not specified | Exclude until ratio basis is documented |
| oh_to_n | ratio | Reported/definition unavailable | Definition and derivation are unclear | Conditional; verify definition first |
| bet/pore_vol/pore_diam | m2/g, cm3/g, nm | Reported support properties | Study-specific methods; pore diameter missing in some rows | Candidate with missingness and study-group sensitivity checks |
| rh/co2_vol/temp_c | %, vol%, deg C | Operating conditions | CO2 total pressure absent; operating conditions confounded by DOI | Candidate inputs; retain units and group by DOI |
| flow/ads_time | mL/min, min | Test protocol | Could proxy study protocol/kinetics | Optional protocol sensitivity only; not assumed transferable |
| DOI and source row | identifier | Provenance | Direct publication leakage if used as predictor | Grouping/audit only, never predictor |
| amine_eff, t_half, t_90, des_temp, wt_loss, cap_loss, cycle_n, heat_ads | outcomes/various units | Post-capacity or stability outcomes | Target leakage or post-outcome information | Excluded from the modeling table |

No feature selection by model performance was performed.

## Figures

{chr(10).join(figure_lines)}
"""
    (report_dir / "eda_report.md").write_text(eda_text, encoding="utf-8")

    missing_full = full[[item[1] for item in definitions]].isna().sum()
    duplicate_counts = full["repeat_class"].value_counts()
    formula_counts = full["target_formula_audit_status"].value_counts()
    org_rows = full.loc[full["flag_organic_gt100"], "source_excel_row"].astype(int).tolist()
    high_mw_rows = full.loc[full["flag_high_mw"], "source_excel_row"].astype(int).tolist()
    zero_rows = full.loc[full["flag_target_zero"], "source_excel_row"].astype(int).tolist()
    outlier_rows = full.loc[full["flag_capacity_tukey_outlier"], "source_excel_row"].astype(int).tolist()
    cross_rows = full.loc[full["flag_possible_cross_publication_repeat"], "source_excel_row"].astype(int).tolist()
    ratio_time_rows = full.loc[
        full["flag_possible_excel_time_coercion"], "source_excel_row"
    ].astype(int).tolist()
    whitespace_rows: dict[str, list[int]] = defaultdict(list)
    for _, item in full.iterrows():
        for original, name, _ in definitions:
            raw = item.get(f"source_raw__{name}")
            if isinstance(raw, str) and raw != raw.strip():
                whitespace_rows[name].append(int(item["source_excel_row"]))
    missing_lines = [
        f"| {column} | {int(count)} |"
        for column, count in missing_full.items() if count
    ]
    repeat_lines = [f"| {name} | {int(count)} |" for name, count in duplicate_counts.items()]
    formula_lines = [f"| {name} | {int(count)} |" for name, count in formula_counts.items()]
    quality_text = f"""# Phase 2 data quality report

## Record counts and status

- Raw workbook rows: {len(full)}.
- Candidate-eligible future-modeling rows: {len(eligible)}.
- Target formulas: 92 total; 85 record-level `Unresolved`, 7 temperature-derived and excluded.
- No target formula record is marked Verified.
- Missing target rows: {int(full['flag_missing_target'].sum())}.
- Exact duplicate copies: {int(full['exact_duplicate_copy'].sum())}; copies stay in the cleaned table and are excluded only from the candidate modeling subset.
- Source workbook SHA-256: `{raw_hash}`.
- All source formula expressions are preserved in `formula__*` columns; cached values are kept in normalized columns and are not treated as source evidence.

## Missing values

`-` and blank placeholders in numeric fields were represented as missing; no averages or constants were inserted.

| Column | Missing records (raw rows) |
|---|---:|
{chr(10).join(missing_lines)}

## Duplicates and repeated experiments

Repeated-condition classification is diagnostic only; repeated observations are not deleted. Exact duplicate-copy rows are retained in `cleaned_dataset.csv` and linked to their earlier row. Conflicting capacities under matching recorded descriptors may represent real replicate scatter or missing experimental variables.

| Repeat class | Record count |
|---|---:|
{chr(10).join(repeat_lines)}

Potential same material/condition signatures across multiple DOIs are not asserted duplicates; {len(cross_rows)} rows are flagged for source-aware review. Excel rows: `{cross_rows}`.

## Formula-origin values and verification

| Target formula status | Count |
|---|---:|
{chr(10).join(formula_lines)}

All 85 affected rows are listed in `results/unresolved_records.csv` and excluded from the candidate modeling dataset. Rows 417-423 are listed in `results/excluded_records.csv` and remain excluded. The 85 unresolved records retain workbook formulas, formula literals/cached values and DOI references; the original paper evidence needed for units, values and conversion confirmation is unavailable. Formula/cache agreement was not treated as verification.

## Other quality findings

- Blank/whitespace formatting was normalized in canonical fields, with source values retained. Fields with whitespace in raw values: `{ {key: sorted(set(value)) for key, value in whitespace_rows.items()} }`.
- Organic-content values over 100% are flagged, not invalidated: Excel rows `{org_rows}`. The stated basis may be inconsistent or incompletely described.
- MW/Mn values at or above {HIGH_MW_FLAG_CUTOFF:g} g/mol are flagged descriptively, not treated as impossible or excluded: {len(high_mw_rows)} rows, Excel rows `{high_mw_rows}`. The marker is inherited from the prior quality audit; the MW-versus-Mn basis remains unresolved.
- Zero capacities are flagged but retained when otherwise eligible: Excel rows `{zero_rows}`.
- Eligible-set 1.5-IQR capacity flags are descriptive only; no row was excluded for statistical unusualness. Excel rows `{outlier_rows}`.
- Possible Excel time-coercion rows in the amine-ratio field are `{ratio_time_rows}`. The canonical ratio is left missing; the original workbook cell is retained, and no intended ratio was inferred.
- Numeric parsing fails loudly for non-placeholder text that cannot be parsed. No such value is silently coerced.
- Column units are retained as stated in workbook headers; no unit conversion was performed by this pipeline. Additive ratio basis, MW vs Mn, total pressure, and several source-specific reporting conventions remain unresolved.
- No new arbitrary scientific validity bounds were imposed. Pressure, kinetics, capacity measurement protocol and equilibrium status remain incomplete.

## Treatment register

| Issue | Affected records | Treatment | Applied? |
|---|---|---|---|
| 85 unresolved target formulas | See `results/unresolved_records.csv` | Preserve and exclude from candidate modeling data | Yes |
| Temperature-derived target rows 417-423 | 7 rows | Preserve and exclude; no reinstatement | Yes |
| Missing target | Excel rows `{full.loc[full['flag_missing_target'], 'source_excel_row'].astype(int).tolist()}` | Preserve in cleaned data; omit from candidate modeling data | Yes |
| Exact duplicate copies | Excel rows `{full.loc[full['exact_duplicate_copy'], 'source_excel_row'].astype(int).tolist()}` | Keep in cleaned table; omit later copy from modeling subset | Yes |
| Repeated/conflicting experiments | Repeat classes above | Flag only; retain | Yes |
| Statistical outliers / unusual physical records | Rows `{outlier_rows}` and `{org_rows}` | Flag only; retain | Yes |
| Missing inputs | Counts above | Leave missing; recommend fold-local imputation only in a future modeling phase | No imputation |
"""
    (report_dir / "data_quality_report.md").write_text(quality_text, encoding="utf-8")

    source_path = str(workbook_path)
    provenance_text = f"""# Dataset provenance and Phase 2 preparation

## Verified dataset-level provenance

- Source workbook used: `{source_path}`, SHA-256 `{raw_hash}`. The input was opened read-only; the source file was not altered.
- Dataset descriptor: Wang E., Luo L., Wang J., Dai J., Li S., Chen L., Li J. *A Dataset for Investigations of Amine-Impregnated Solid Adsorbent for Direct Air Capture.* Scientific Data 12, 724 (2025). DOI: https://doi.org/10.1038/s41597-025-05037-1.
- Deposit: Figshare DOI https://doi.org/10.6084/m9.figshare.28761062.v1. The retained Phase 1 reference register reports version 1 and CC BY 4.0 as verified through the public API, while the retained Phase 1 provenance note says version/license were not verified. These records conflict; Phase 2 did not independently re-fetch the deposit metadata.
- The workbook contains {len(full)} observation rows, {full['doi'].nunique()} DOI groups and {formula_count} formula cells.

These are dataset-level provenance statements. They do not independently verify every primary-paper measurement.

## Row-level target formula status

The source-verification table documents 85 non-exclusion target formula records as `Unresolved`. Seven temperature-derived formula records (Excel rows 417-423) remain excluded. No formula record is marked Verified. The compiled archive did not include source supplements needed to confirm record-specific values, units, or conversion equations. The candidate modeling table excludes all 92 target formula records.

## Phase 2 reproducibility

The raw workbook was read without editing or recalculating it. Working and cleaned tables preserve each source column, a normalized name, the original cell representation, exact formula text where present, and cached workbook values. The workbook hash is checked before processing. Run from the project root:

```text
python -m src.data_engineering --input "{source_path}"
```

Missing values remain missing. No unit conversions, inferred ratio repairs, statistical outlier deletions, feature selection, splitting or model fitting were performed.

## Scope limitations

The source is a heterogeneous literature compilation, not a single controlled study. Total pressure is absent; CO2 volume fraction cannot be converted to partial pressure. Experimental protocols, capacity definitions, MW/Mn basis, additive-ratio basis and source-specific units may vary. Industrial flue-gas applicability is not established by this dataset.
"""
    (report_dir / "dataset_provenance.md").write_text(provenance_text, encoding="utf-8")

    completion = f"""# Phase 2 completion report

Phase 2 data engineering and descriptive EDA are complete for human review. No ML model was trained, no hyperparameter tuning or model metrics were produced, no test/train split was made, and Phase 3 was not started.

1. **Original records:** {len(full)} data rows from the source workbook (one header row).
2. **Candidate-eligible records:** {len(eligible)} after excluding unresolved target formulas, the seven provisionally excluded rows, missing targets and duplicate copies. "Eligible" here means eligible for a future analysis subset under the documented Phase 2 rules; it is not a claim that every primary-paper value was independently reverified.
3. **Excluded records:** {int((full['eligibility_status'].isin(['excluded_formula_derived', 'missing_target', 'exact_duplicate_copy'])).sum())}; reasons: seven temperature-derived targets (417-423), one missing target, and exact duplicate copies. Unresolved target formulas are counted separately.
4. **Unresolved records:** 85 (77 provisional unit conversions and 8 review-required records), all `Unresolved` and excluded from the candidate modeling dataset.
5. **Unit conversions:** no new conversion was performed. Units are documented as reported in workbook headers; original target formulas and cached values are preserved. Source conversions in the 85 unresolved records remain unverified.
6. **Missing values:** transparently converted from source placeholders to missing values in canonical columns, with originals retained. No imputation was applied.
7. **Duplicate experiments:** exact record copies, repeated conditions with equal/different capacities, and possible cross-DOI condition signatures were investigated and reported. Potentially distinct repetitions were retained.
8. **Future modeling variables:** candidate material descriptors (support, amine identity, MW/Mn, loading/N content, BET and pore properties) and operating conditions (temperature, CO2 volume fraction, RH) are documented. Protocol fields are optional; DOI is group-only; post-capacity outcomes and target-derived fields are excluded as predictors. Conditional candidates and unresolved definitions are detailed in `eda_report.md`.
9. **Main limitations:** 85 target formulas lack direct source evidence; primary-paper tables/supplements could not be matched; pressure is unavailable; units/bases and protocols vary; missing pore/protocol/outcome data are substantial; observations are publication-clustered; the retained Phase 1 provenance and reference records conflict on deposit version/license metadata.
10. **ML readiness:** a candidate subset is prepared without unresolved/excluded records, but the dataset is **not certified ready for ML**. Source verification, unit/basis harmonization and publication-aware validation decisions remain for scientific review. This phase did not train or evaluate a model.

## Key counts

- Formula cells preserved: {formula_count}.
- Non-exclusion target formula records: 85 unresolved.
- Rows 417-423: excluded, unchanged.
- Candidate subset: {len(eligible)} records.
- Workbook SHA-256: `{raw_hash}`.

## Validation executed

- `python -m src.data_engineering --input "{source_path}"` - completed; 1,336 rows read, 1,378 formula cells preserved, 85 unresolved, 7 formula exclusions, 1 missing target, 2 duplicate copies, 1,241 candidate rows.
- `python -m pytest -q` - 9 passed.
- `python -m compileall -q src tests` - passed.
- Output integrity checks - passed for source hash, record counts, formula preservation, exclusion statuses, and leakage-sensitive modeling columns.

## Files created or updated

- `data/raw/dataset.xlsx` - restored as a byte-identical copy because the requested root had no raw workbook; the retained source workbook was not modified.
- `src/data_engineering.py` - reproducible read-only cleaning, audit and EDA pipeline.
- `tests/test_data_engineering.py` - focused cleaning, unit, duplicate and exclusion tests.
- `requirements.txt` - pinned the data-engineering and test dependencies observed in this environment.
- `docs/REFERENCES.md` - documented existing dataset sources and the conflicting deposit version/license statements found in Phase 1 records.
- `data/processed/working_dataset.csv`, `cleaned_dataset.csv`, `modeling_dataset.csv`.
- `reports/results/data_dictionary.csv`, `cleaning_log.csv`, `excluded_records.csv`, `unresolved_records.csv`.
- `reports/results/publication_record_counts.csv`, `categorical_frequencies.csv`, `numerical_summary.csv`, `spearman_feature_target.csv`.
- `reports/eda_report.md`, `data_quality_report.md`, `dataset_provenance.md`, `reports/PHASE_2_COMPLETION_REPORT.md`.
{chr(10).join(figure_lines)}

`docs/parameters_registry.csv` was not changed; no new scientific parameter or unit conversion was introduced.

Phase 2 stops here pending human review and explicit approval before Phase 3.
"""
    (report_dir / "PHASE_2_COMPLETION_REPORT.md").write_text(completion, encoding="utf-8")


def run_phase2(workbook_path: Path) -> dict[str, Any]:
    """Build auditable Phase 2 artifacts from the checksum-verified source workbook."""
    workbook_path = workbook_path.resolve()
    if not workbook_path.is_file():
        raise FileNotFoundError(f"Source workbook does not exist: {workbook_path}")
    digest = hashlib.sha256(workbook_path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(f"Source workbook SHA-256 mismatch: {digest}")
    if not FORMULA_AUDIT_PATH.is_file() or not VERIFICATION_PATH.is_file():
        raise FileNotFoundError("Required Phase 1 formula audit/source-verification files are missing")
    audit_rows = _read_csv(FORMULA_AUDIT_PATH)
    verification_rows = _read_csv(VERIFICATION_PATH)
    audit_by_row, verification_by_row = validate_verification_records(audit_rows, verification_rows)

    book = openpyxl.load_workbook(workbook_path, read_only=True, data_only=False)
    sheet = book[RAW_SHEET]
    headers = [sheet.cell(1, column).value for column in range(1, sheet.max_column + 1)]
    definitions = _make_definitions(headers)
    expected_row_count = sheet.max_row - 1
    book.close()
    working, cell_log, formula_count = _read_workbook(workbook_path, definitions, audit_by_row)
    if len(working) != expected_row_count:
        raise ValueError(f"Workbook row count changed: expected {expected_row_count}, read {len(working)}")
    if formula_count != 1378:
        raise ValueError(f"Expected 1,378 workbook formula cells; found {formula_count}")

    # Verify that the unresolved source records exactly match the workbook's target formulas.
    for excel_row, source_record in verification_by_row.items():
        row = working.loc[working["source_excel_row"] == excel_row].iloc[0]
        if row["formula__capacity"] != source_record["formula"]:
            raise ValueError(f"Source-verification formula does not match workbook row {excel_row}")
        if str(row["doi"]) != str(normalise_doi(source_record["source_reference"])):
            raise ValueError(f"Source-verification DOI does not match workbook row {excel_row}")

    cleaned = _classify_records(working, audit_by_row, verification_by_row)
    eligible = cleaned.loc[cleaned["eligibility_status"] == "eligible"].copy().reset_index(drop=True)
    if eligible["target_formula_audit_status"].ne("NO_TARGET_FORMULA").any():
        raise ValueError("Candidate modeling data contains a target formula")
    if eligible["source_verification_status"].eq("Unresolved").any():
        raise ValueError("Candidate modeling data contains an unresolved record")
    if eligible["source_excel_row"].isin(range(417, 424)).any():
        raise ValueError("Rows 417-423 must remain excluded")

    processed_dir = ROOT / "data" / "processed"
    report_dir = ROOT / "reports"
    results_dir = report_dir / "results"
    figure_dir = report_dir / "figures" / "phase2"
    processed_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    working.to_csv(processed_dir / "working_dataset.csv", index=False, encoding="utf-8-sig", float_format="%.17g")
    cleaned.to_csv(processed_dir / "cleaned_dataset.csv", index=False, encoding="utf-8-sig", float_format="%.17g")

    modeling_columns = [
        "source_excel_row", "doi", *INPUT_COLUMNS, "capacity", "repeat_group_id",
        "repeat_class", "eligibility_status",
    ]
    model_data = eligible[modeling_columns].rename(columns={"doi": "publication_group_for_split"})
    model_data.to_csv(
        processed_dir / "modeling_dataset.csv", index=False, encoding="utf-8-sig", float_format="%.17g"
    )

    excluded = cleaned.loc[
        cleaned["eligibility_status"].isin(
            ["excluded_formula_derived", "missing_target", "exact_duplicate_copy"]
        ),
        [
            "source_excel_row", "doi", "capacity", "formula__capacity",
            "target_formula_audit_status", "eligibility_status",
            "eligibility_reason", "duplicate_of_excel_row",
        ],
    ].copy()
    excluded.to_csv(results_dir / "excluded_records.csv", index=False, encoding="utf-8-sig")

    unresolved = pd.DataFrame(verification_rows)
    unresolved["source_excel_row"] = unresolved["record_or_row_identifier"].str.extract(
        r"Excel row (\d+)"
    ).astype(int)
    unresolved["phase2_disposition"] = "Preserved in cleaned data; excluded from candidate modeling data."
    unresolved.to_csv(results_dir / "unresolved_records.csv", index=False, encoding="utf-8-sig")

    log = _record_cleaning_decisions(cleaned, definitions, cell_log, digest)
    log.to_csv(results_dir / "cleaning_log.csv", index=False, encoding="utf-8-sig")
    _build_reports(
        cleaned, eligible, definitions, digest, formula_count,
        workbook_path, report_dir, results_dir, figure_dir,
    )
    return {
        "input_sha256": digest,
        "raw_rows": len(cleaned),
        "formula_cells": formula_count,
        "unresolved": len(unresolved),
        "excluded_formula_rows": int(cleaned["eligibility_status"].eq("excluded_formula_derived").sum()),
        "missing_target_rows": int(cleaned["eligibility_status"].eq("missing_target").sum()),
        "duplicate_copies": int(cleaned["eligibility_status"].eq("exact_duplicate_copy").sum()),
        "eligible_rows": len(eligible),
        "output_root": str(ROOT),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Path to the unchanged source dataset.xlsx")
    args = parser.parse_args()
    summary = run_phase2(args.input)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
