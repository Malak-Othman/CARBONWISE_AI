from __future__ import annotations

import hashlib
import json
import math
from typing import Any


ALLOWED_CLASSIFICATIONS = {
    "ASSUMED_SYNTHETIC",
    "CALCULATED_FROM_ASSUMPTIONS",
    "USER_INPUT",
    "LITERATURE",
    "EXPERIMENTAL",
}

DOMAINS = {
    "plant",
    "flue_gas",
    "technology",
    "material",
    "operating_conditions",
    "mass_energy_balance",
    "correlations",
    "equipment",
    "utilities",
    "environment",
    "economics",
    "scenarios",
    "optimization",
    "pilot",
}


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def validate_synthetic_dataset(payload: dict[str, Any]) -> dict[str, Any]:
    rejected: list[dict[str, Any]] = []
    unmapped: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    warnings: list[str] = []

    if not isinstance(payload, dict):
        return {
            "status": "blocked",
            "dataset_version": None,
            "dataset_hash": None,
            "accepted": [],
            "rejected": [{"domain": "root", "reason": "Dataset payload must be a JSON object."}],
            "unmapped": [],
            "warnings": [],
        }

    dataset_version = str(payload.get("dataset_version") or "").strip()
    if not dataset_version:
        rejected.append({"domain": "metadata", "record": "dataset_version", "reason": "dataset_version is required."})

    data_classification = payload.get("data_classification")
    if data_classification not in ALLOWED_CLASSIFICATIONS:
        rejected.append({
            "domain": "metadata",
            "record": "data_classification",
            "reason": "Classification must be one of the approved classification values.",
        })

    for domain, records in payload.items():
        if domain in {"dataset_version", "data_classification", "provenance"}:
            continue
        if domain not in DOMAINS:
            unmapped.append({
                "domain": domain,
                "reason": "Domain is not registered in the CARBONWISE synthetic import contract.",
            })
            continue
        if not isinstance(records, list):
            rejected.append({
                "domain": domain,
                "reason": f"{domain} must be a list of parameter records.",
            })
            continue
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                rejected.append({
                    "domain": domain,
                    "record_index": index,
                    "reason": "Record must be a JSON object.",
                })
                continue
            parameter = str(record.get("parameter") or "").strip()
            unit = str(record.get("unit") or "").strip()
            classification = str(record.get("data_classification") or data_classification or "").strip()
            if not parameter:
                rejected.append({
                    "domain": domain,
                    "record_index": index,
                    "reason": "parameter is required.",
                })
                continue
            if not unit:
                rejected.append({
                    "domain": domain,
                    "record": parameter,
                    "reason": "unit is required.",
                })
                continue
            if classification not in ALLOWED_CLASSIFICATIONS:
                rejected.append({
                    "domain": domain,
                    "record": parameter,
                    "reason": "data_classification is not an approved classification.",
                })
                continue
            if "value" not in record:
                rejected.append({
                    "domain": domain,
                    "record": parameter,
                    "reason": "value is required.",
                })
                continue
            value = record["value"]
            if isinstance(value, (dict, list)):
                rejected.append({
                    "domain": domain,
                    "record": parameter,
                    "reason": "Scalar parameter value is required; structured values are not accepted by this import contract.",
                })
                continue
            number = _finite_number(value)
            if number is None:
                rejected.append({
                    "domain": domain,
                    "record": parameter,
                    "reason": "value must be finite and numeric.",
                })
                continue
            if number < 0 and parameter not in {
                "temperature_c",
                "operating_temperature_c",
                "pressure_bar",
                "pressure_pa",
                "discount_rate_fraction",
            }:
                if "co2" not in parameter.lower() and "capture" not in parameter.lower():
                    rejected.append({
                        "domain": domain,
                        "record": parameter,
                        "reason": "Negative value is outside the generic non-negative import rule.",
                    })
                    continue
            accepted.append({
                "domain": domain,
                "parameter": parameter,
                "value": number,
                "unit": unit,
                "data_classification": classification,
                "conditions": record.get("conditions") if isinstance(record.get("conditions"), dict) else {},
                "source": record.get("source"),
                "assumption_rationale": record.get("assumption_rationale"),
                "applicable_model": record.get("applicable_model"),
                "confidence": record.get("confidence") or "LOW",
            })

    if not accepted and not rejected and not unmapped:
        warnings.append("The dataset contains no recognized parameter records.")

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    status = "blocked" if rejected else ("completed_with_warnings" if unmapped or warnings else "ready")
    return {
        "status": status,
        "dataset_version": dataset_version or None,
        "dataset_hash": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "accepted": accepted,
        "rejected": rejected,
        "unmapped": unmapped,
        "warnings": warnings,
    }
