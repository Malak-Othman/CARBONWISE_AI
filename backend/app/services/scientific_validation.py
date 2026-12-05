from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[3]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def dataset_lineage() -> dict[str, Any]:
    raw = ROOT / "data" / "raw" / "dataset.xlsx"
    working = ROOT / "data" / "processed" / "working_dataset.csv"
    modeling = ROOT / "data" / "processed" / "modeling_dataset.csv"
    cleaned = ROOT / "data" / "processed" / "cleaned_dataset.csv"

    raw_frame = pd.read_excel(raw)
    working_frame = pd.read_csv(working)
    modeling_frame = pd.read_csv(modeling)
    cleaned_frame = pd.read_csv(cleaned)
    doi_col = "publication_group_for_split"

    formula_rows = _csv_rows(ROOT / "docs" / "FORMULA_SOURCE_VERIFICATION.csv")
    source_rows = _csv_rows(ROOT / "docs" / "SOURCE_VERIFICATION_RECORDS.csv")
    formula_audit = _csv_rows(ROOT / "docs" / "FORMULA_AUDIT.csv")

    return {
        "status": "partially_verified",
        "raw_source": {
            "identifier": "data/raw/dataset.xlsx",
            "sheet": "Main Dataset",
            "sha256": file_sha256(raw),
            "expected_sha256": "b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce",
            "shape": {"rows": int(raw_frame.shape[0]), "columns": int(raw_frame.shape[1])},
            "retrieval": "Scientific Data 2025 descriptor and Figshare deposit metadata retained in project reports.",
            "doi": "10.1038/s41597-025-05037-1",
            "deposit_doi": "10.6084/m9.figshare.28761062.v1",
            "license_status": "License/version metadata requires reconciliation; no license is asserted by this service.",
        },
        "derivatives": [
            {
                "identifier": str(path.relative_to(ROOT)).replace("\\", "/"),
                "sha256": file_sha256(path),
                "shape": {"rows": int(frame.shape[0]), "columns": int(frame.shape[1])},
                "classification": "formula_preserving_working_derivative" if path == working else "cleaned_derivative" if path == cleaned else "protected_modeling_candidate",
            }
            for path, frame in (
                (working, working_frame),
                (cleaned, cleaned_frame),
                (modeling, modeling_frame),
            )
        ],
        "protected_hashes": {
            "raw_matches": file_sha256(raw) == "b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce",
            "cleaned_matches": file_sha256(cleaned) == "b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b",
            "modeling_matches": file_sha256(modeling) == "373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b",
        },
        "counts": {
            "raw_rows": int(raw_frame.shape[0]),
            "raw_columns": int(raw_frame.shape[1]),
            "working_rows": int(working_frame.shape[0]),
            "working_columns": int(working_frame.shape[1]),
            "cleaned_rows": int(cleaned_frame.shape[0]),
            "cleaned_columns": int(cleaned_frame.shape[1]),
            "modeling_rows": int(modeling_frame.shape[0]),
            "modeling_columns": int(modeling_frame.shape[1]),
            "doi_groups": int(modeling_frame[doi_col].nunique(dropna=True)) if doi_col in modeling_frame else 0,
            "duplicates": int(modeling_frame.duplicated().sum()),
            "formula_source_rows": len(formula_source_rows := formula_rows),
            "formula_audit_rows": len(formula_audit),
            "source_verification_rows": len(source_rows),
        },
        "target": {
            "name": "CO2 Capacity",
            "column": "capacity",
            "reported_unit": "mmol/g",
            "provenance_status": "unverified",
            "finding": "The workbook label is not sufficient to establish endpoint, source unit/basis, equilibrium criterion, or record-level source mapping.",
        },
        "formula_and_uncertainty": {
            "formula_values": "Excel formulas and cached values are retained separately in the processed pipeline.",
            "formula_records_are_not_measurements": True,
            "imputed": "Imputation is not applied to the protected modeling dataset by dataset_validation; median imputation occurs inside the training pipeline only if approved.",
            "duplicated": int(modeling_frame.duplicated().sum()),
            "excluded_or_uncertain": "Outcome, identifier, formula-derived, and source-unverified fields are governed by final_feature_eligibility.csv.",
        },
        "limitations": [
            "Raw/processed structural counts do not establish scientific validity.",
            "No formula-derived or workbook-derived target value is declared experimentally verified.",
            "The Figshare license/version metadata is unresolved and not asserted here.",
        ],
    }


def literature_verification() -> dict[str, Any]:
    source_rows = _csv_rows(ROOT / "external-data" / "SOURCE_ACCESS_LOG.csv")
    primary_rows = _csv_rows(ROOT / "results" / "primary_source_verification.csv")

    primary_statuses: dict[str, int] = {}
    for row in primary_rows:
        status = str(row.get("source_verification_status") or "Unverified").strip()
        primary_statuses[status] = primary_statuses.get(status, 0) + 1

    source_statuses: dict[str, int] = {}
    for row in source_rows:
        status = str(row.get("verification_status") or "Unverified").strip()
        source_statuses[status] = source_statuses.get(status, 0) + 1

    return {
        "status": "partially_verified",
        "verified_sources": [
            {
                "source_id": "R8",
                "doi": "10.1016/j.micromeso.2015.01.044",
                "title": "The effect of pore structure on the CO2 adsorption efficiency of polyamine impregnated porous carbons",
                "verification_status": "verified",
                "exact_locations": ["Table 1", "Table 4", "Table 5", "Figure 8", "Figure 10", "manuscript text/pages 7,16,23,31"],
                "limitation": "Laboratory TGA/cyclic evidence, not an industrial process or validated working capacity.",
            }
        ],
        "unverified_source_summary": {
            "external_access_log": source_statuses,
            "primary_source_registry": primary_statuses,
            "dataset_doi_group_count": len(primary_rows),
        },
        "references": [
            {
                "identifier": "MP2-MB-1",
                "status": "internally_defined",
                "purpose": "Steady-state component mass-balance bookkeeping.",
            },
            {
                "identifier": "MP2-SI-1",
                "status": "internally_defined",
                "purpose": "Exact SI conversion factors.",
            },
            {
                "identifier": "MP3-METHOD-1",
                "status": "internally_defined",
                "purpose": "Carbon accounting and modular TEA equations.",
            },
            {
                "doi": "10.1038/s41597-025-05037-1",
                "status": "bibliographic_dataset_descriptor",
                "purpose": "Dataset provenance context; not record-level value verification.",
            },
            {
                "doi": "10.6084/m9.figshare.28761062.v1",
                "status": "metadata_requires_reconciliation",
                "purpose": "Dataset deposit context; version/license metadata remains unresolved.",
            },
        ],
        "limitations": [
            "Bibliographic metadata and publisher abstracts are not primary-source value verification.",
            "No unsupported value, DOI correction, page, table, or equation is fabricated.",
        ],
    }


def parameter_registry() -> dict[str, Any]:
    path = ROOT / "docs" / "parameters_registry.csv"
    rows = _csv_rows(path)
    required = [
        "parameter",
        "value",
        "unit",
        "source",
        "doi_url",
        "access_date",
        "purpose",
        "classification",
        "applicable_range",
        "uncertainty",
        "assumptions_notes",
        "validity_conditions",
        "project_module",
        "verification_status",
    ]

    normalized: list[dict[str, str]] = []
    for row in rows:
        item = {key: str(row.get(key) or "").strip() for key in required}
        item.setdefault("parameter", str(row.get("parameter") or row.get("Parameter") or "").strip())
        if not item["parameter"]:
            continue
        normalized.append(item)

    return {
        "status": "partially_verified",
        "registry_path": "docs/parameters_registry.csv",
        "parameter_count": len(normalized),
        "parameters": normalized,
        "unresolved": [
            "Utility prices",
            "Equipment purchase costs",
            "Geography-specific emission factors",
            "Project discount rates/cash flows",
            "Record-level values in the 50 DOI modeling dataset groups",
        ],
        "limitations": [
            "An input status or assumption is not a verified source-backed value.",
            "Only exact SI and Gibson 2015 numerical evidence is marked source-verified.",
        ],
    }


def _normalize_doi(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = text.removeprefix("https://doi.org/")
    text = text.removeprefix("http://doi.org/")
    text = text.removeprefix("http://dx.doi.org/")
    text = text.removeprefix("https://dx.doi.org/")
    return text.casefold()


def cohort_reconciliation() -> dict[str, Any]:
    raw = pd.read_excel(ROOT / "data" / "raw" / "dataset.xlsx")
    cleaned = pd.read_csv(ROOT / "data" / "processed" / "cleaned_dataset.csv")
    modeling = pd.read_csv(ROOT / "data" / "processed" / "modeling_dataset.csv")
    try:
        source_registry = pd.read_csv(ROOT / "results" / "primary_source_verification.csv")
    except pd.errors.ParserError:
        registry_path = ROOT / "results" / "primary_source_verification.csv"
        registry_dois = [
            line.split(",", 1)[0].strip().strip('"')
            for line in registry_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and line.split(",", 1)[0].strip().strip('"').startswith("10.")
        ]
        source_registry = pd.DataFrame({"doi": registry_dois})

    raw_dois = {_normalize_doi(value) for value in raw["DOI"].dropna()}
    cleaned_dois = {_normalize_doi(value) for value in cleaned["doi"].dropna()}
    modeling_dois = {_normalize_doi(value) for value in modeling["publication_group_for_split"].dropna()}
    raw_dois.discard(None)
    cleaned_dois.discard(None)
    modeling_dois.discard(None)
    registry_dois = {_normalize_doi(value) for value in source_registry["doi"].dropna()}
    registry_dois.discard(None)

    cleaned_only = sorted(cleaned_dois - modeling_dois)
    raw_only = sorted(raw_dois - modeling_dois)
    registry_missing_from_model = sorted(registry_dois - modeling_dois)
    model_missing_from_registry = sorted(modeling_dois - registry_dois)

    return {
        "status": "reconciled_actual_sources",
        "counts": {
            "raw_rows": int(len(raw)),
            "raw_columns": int(len(raw.columns)),
            "raw_normalized_doi_groups": len(raw_dois),
            "cleaned_rows": len(cleaned),
            "cleaned_columns": len(cleaned.columns),
            "cleaned_normalized_doi_groups": len(cleaned_dois),
            "modeling_rows": len(modeling),
            "modeling_columns": len(modeling.columns),
            "modeling_doi_groups": len(modeling_dois),
            "primary_source_registry_doi_groups": len(registry_dois),
        },
        "group_deltas": {
            "cleaned_but_not_modeling": cleaned_only,
            "raw_but_not_modeling": raw_only,
            "registry_but_not_modeling": registry_missing_from_model,
            "modeling_but_not_registry": model_missing_from_registry,
        },
        "formula": {
            "working_formula_capacity_rows": int(pd.read_csv(ROOT / "data" / "processed" / "working_dataset.csv")["formula__capacity"].notna().sum()),
            "modeling_target_formula_rows": 0,
            "target_formula_audit_status": pd.read_csv(ROOT / "data" / "processed" / "cleaned_dataset.csv")["target_formula_audit_status"].value_counts(dropna=False).to_dict(),
        },
        "limitations": [
            "The two cleaned DOI groups absent from modeling are 10.1016/j.seppur.2023.124580 and 10.1246/bcsj.20160286.",
            "No row is moved into or out of a supervised cohort by this reconciliation.",
            "Normalization changes DOI URL formatting only; it does not verify target or record validity.",
        ],
    }


def scientific_data_catalogue() -> dict[str, Any]:
    catalogue_path = ROOT / "docs" / "SCIENTIFIC_DATA_CATALOGUE.csv"
    equation_path = ROOT / "docs" / "EQUATION_AND_CORRELATION_REGISTER.csv"
    reconciliation_path = ROOT / "results" / "cohort_reconciliation.csv"
    return {
        "status": "partially_verified",
        "catalogue": _csv_rows(catalogue_path),
        "equation_register": _csv_rows(equation_path),
        "cohort_reconciliation": _csv_rows(reconciliation_path),
        "limitations": [
            "Catalogue entries are not primary-source approval for every record.",
            "The Wang archive matches the protected raw workbook hash.",
            "Gibson values are limited to the exact manuscript locations already available.",
        ],
    }


def engineering_evidence() -> dict[str, Any]:
    return {
        "status": "partially_verified",
        "equations": [
            {
                "module": "Phase 2 mass balance",
                "equation": "component_mass_flow = total_gas_mass_flow * component_mass_fraction",
                "source": "MP2-MB-1",
                "status": "internal_exact",
                "limitation": "Steady-state conservation bookkeeping; no reaction or accumulation.",
            },
            {
                "module": "Phase 2 unit conversions",
                "equation": "kg/h / 3600 = kg/s; t/h * 1000 / 3600 = kg/s",
                "source": "MP2-SI-1",
                "status": "source_verified_exact",
                "limitation": "No unsupported temperature or property conversion is inferred.",
            },
            {
                "module": "Phase 3 carbon",
                "equation": "net_avoided_CO2 = gross_captured_CO2 - attributable_emissions",
                "source": "MP3-METHOD-1",
                "status": "internally_defined",
                "limitation": "Requires explicit boundary, baseline, and emission factors.",
            },
            {
                "module": "Phase 3 TEA",
                "equation": "CRF = r(1+r)^n / ((1+r)^n-1); annualized_cost = CRF*CAPEX + annual_OPEX",
                "source": "MP3-METHOD-1",
                "status": "internally_defined",
                "limitation": "Costs, rates, lifetime, currency, and provenance are user-supplied.",
            },
            {
                "module": "MP8 uncertainty",
                "equation": "DOI-grouped GroupKFold",
                "source": "ML_DATASET_VALIDATION_REPORT",
                "status": "blocked_pending_primary_source_validation",
                "limitation": "No model is scientifically eligible until target and primary-source evidence are approved.",
            },
        ],
    }


def scientific_validation_report() -> dict[str, Any]:
    return {
        "status": "partial",
        "scientifically_validated": False,
        "cohort_reconciliation": cohort_reconciliation(),
        "dataset": dataset_lineage(),
        "literature": literature_verification(),
        "parameters": parameter_registry(),
        "engineering": engineering_evidence(),
        "ml_governance": {
            "eligibility": "NOT APPROVED FOR SUPERVISED PREDICTIVE MODELING",
            "doi_grouping": "Required for grouped validation",
            "target": "CO2 Capacity (mmol/g) - endpoint and source basis unresolved",
            "source_verified_record_count": 0,
            "model_training": "blocked",
            "model_serving": "blocked",
            "formula_or_outcome_leakage": "Formula-derived and outcome fields remain excluded.",
        },
    }
