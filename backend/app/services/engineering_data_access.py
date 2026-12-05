from __future__ import annotations

import hashlib
import json
import math
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.dataset import Dataset
from backend.app.models.engineering import CalculationRun
from backend.app.services.units import normalize_engineering_value


_CONCEPTS = {
    "plant_name": "plant_operating_basis",
    "industry": "plant_operating_basis",
    "annual_production": "plant_operating_basis",
    "design_production_capacity": "plant_operating_basis",
    "operating_hours_per_year": "plant_operating_basis",
    "source_description": "process_and_equipment",
    "stream_name": "feed_flue_gas",
    "composition_basis": "gas_composition",
    "gas_flow_rate": "feed_flue_gas",
    "normal_gas_flow_rate": "feed_flue_gas",
    "actual_gas_flow_rate": "feed_flue_gas",
    "co2_mole_fraction": "gas_composition",
    "nitrogen_mole_fraction": "gas_composition",
    "oxygen_mole_fraction": "gas_composition",
    "water_mole_fraction": "gas_composition",
    "so2_concentration": "gas_composition",
    "sox_concentration": "gas_composition",
    "nox_concentration": "gas_composition",
    "co2_mass_flow_rate": "co2_emissions_and_flow",
    "annual_co2_emissions": "co2_emissions_and_flow",
    "capture_target": "co2_emissions_and_flow",
    "gas_temperature": "temperature_and_pressure",
    "flow_reference_temperature": "temperature_and_pressure",
    "adsorption_temperature": "temperature_and_pressure",
    "desorption_temperature": "temperature_and_pressure",
    "gas_pressure": "temperature_and_pressure",
    "flow_reference_pressure": "temperature_and_pressure",
    "adsorption_pressure": "temperature_and_pressure",
    "desorption_pressure": "temperature_and_pressure",
    "relative_humidity": "feed_flue_gas",
    "adsorbent_name": "material_properties",
    "support_type": "material_properties",
    "amine_type": "material_properties",
    "amine_loading": "material_properties",
    "surface_area": "material_properties",
    "pore_volume": "material_properties",
    "pore_diameter": "material_properties",
    "skeletal_density": "material_properties",
    "adsorbent_bulk_density": "material_properties",
    "adsorption_capacity": "material_properties",
    "working_capacity": "material_properties",
    "bed_void_fraction": "material_properties",
    "particle_diameter": "material_properties",
    "adsorbent_heat_capacity": "material_properties",
    "thermal_stability_limit": "material_properties",
    "breakthrough_time": "process_and_equipment",
    "saturation_time": "process_and_equipment",
    "exhaustion_time": "process_and_equipment",
    "adsorption_half_time": "process_and_equipment",
    "mass_transfer_zone_length": "process_and_equipment",
    "equipment_type": "process_and_equipment",
    "equipment_capacity": "process_and_equipment",
    "steam_requirement": "energy_and_utilities",
    "steam_flow_rate": "energy_and_utilities",
    "specific_electricity": "energy_and_utilities",
    "specific_energy": "energy_and_utilities",
    "electricity_consumption": "energy_and_utilities",
    "heating_duty": "energy_and_utilities",
    "cooling_duty": "energy_and_utilities",
    "regeneration_energy": "energy_and_utilities",
    "heat_recovery": "energy_and_utilities",
    "equipment_capex": "economic_inputs",
    "installed_capex": "economic_inputs",
    "annual_opex": "economic_inputs",
    "electricity_price": "economic_inputs",
    "heat_price": "economic_inputs",
    "adsorbent_price": "economic_inputs",
    "project_lifetime": "economic_inputs",
    "discount_rate": "economic_inputs",
    "emission_factor": "economic_inputs",
}

_REFERENCE_CLASSIFICATIONS = {
    "experimental_data",
    "published_experimental_data",
    "literature_data",
    "unverified_benchmark",
}
_ASSUMPTION_CLASSIFICATIONS = {"engineering_assumption", "engineering_estimate"}
_PHASE3_INPUT_CLASSIFICATIONS = {
    "user_input",
    "engineering_assumption",
    "engineering_estimate",
}
_TEXT_PARAMETERS = {
    "plant_name",
    "industry",
    "stream_name",
    "composition_basis",
    "source_description",
    "support_type",
    "amine_type",
    "adsorbent_name",
    "equipment_type",
}
_SCOPE_KEYS = ("stream_name", "material_name", "adsorbent_name", "equipment_name", "source_name")
_COMPONENT_PARAMETERS = {
    "co2_mole_fraction": "co2",
    "nitrogen_mole_fraction": "n2",
    "oxygen_mole_fraction": "o2",
    "water_mole_fraction": "h2o",
    "so2_concentration": "so2",
    "sox_concentration": "sox",
    "nox_concentration": "nox",
}
_CONDITION_PARAMETERS = {
    "gas_flow_rate": "gas_flow_rate",
    "normal_gas_flow_rate": "gas_flow_rate",
    "flow_reference_temperature": "flow_reference_temperature",
    "flow_reference_pressure": "flow_reference_pressure",
    "gas_temperature": "operating_temperature",
    "gas_pressure": "total_pressure",
    "relative_humidity": "humidity",
}


def _json_safe(value: Any) -> Any:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def eligible_imported_phase3_defaults(imported: dict[str, Any]) -> dict[str, dict[str, Any]]:
    defaults = imported.get("phase3_defaults")
    if not isinstance(defaults, dict):
        return {}

    fields: list[dict[str, Any]] = []
    worksheet_values = imported.get("worksheet_values")
    if isinstance(worksheet_values, list):
        for worksheet in worksheet_values:
            if isinstance(worksheet, dict) and isinstance(worksheet.get("fields"), list):
                fields.extend(
                    item for item in worksheet["fields"] if isinstance(item, dict)
                )
    worksheets = imported.get("worksheets")
    if isinstance(worksheets, dict):
        for records in worksheets.values():
            if isinstance(records, list):
                fields.extend(item for item in records if isinstance(item, dict))

    aliases = {
        "capture_fraction": {
            "capturefraction",
            "co2capturefraction",
            "capturetarget",
            "conservative",
            "basecase",
            "highcapture",
        },
        "operating_hours_per_year": {
            "operatinghoursperyear",
            "operatinghours",
            "annualoperatinghours",
        },
        "plant_lifetime_years": {"plantlifetimeyears", "projectlifetime"},
        "discount_rate_fraction": {"discountratefraction", "discountrate"},
        "total_installed_capex": {"totalinstalledcapex"},
        "annual_fixed_opex": {"annualfixedopex"},
        "electricity_price": {"electricityprice"},
        "heating_price": {"heatingprice", "thermalenergyprice"},
        "specific_electricity_kwh_per_tonne_captured": {
            "specificelectricitykwhpertonnecaptured",
            "electricalconsumption",
        },
        "specific_thermal_mj_per_tonne_captured": {
            "specificthermalmjpertonnecaptured",
            "thermalregenerationduty",
        },
    }

    def normalized_key(value: Any) -> str:
        return "".join(character for character in str(value or "").casefold() if character.isalnum())

    eligible: dict[str, dict[str, Any]] = {}
    for phase, values in defaults.items():
        if not isinstance(values, dict):
            continue
        phase_values: dict[str, Any] = {}
        for key, value in values.items():
            if isinstance(value, dict):
                classification = str(value.get("data_classification") or "").casefold()
                if (
                    value.get("value") is not None
                    and classification in _PHASE3_INPUT_CLASSIFICATIONS
                ):
                    phase_values[key] = value
                continue

            expected = aliases.get(key, {normalized_key(key)})
            matching_fields = []
            for field in fields:
                target = normalized_key(field.get("target_field"))
                label = normalized_key(field.get("input_label") or field.get("label"))
                item_code = normalized_key(field.get("item_code"))
                if any(
                    target.endswith(alias) or label == alias or item_code == alias
                    for alias in expected
                ):
                    matching_fields.append(field)
            classifications = {
                str(field.get("classification") or "").casefold()
                for field in matching_fields
            }
            if (
                value is not None
                and matching_fields
                and classifications
                and classifications.issubset(_PHASE3_INPUT_CLASSIFICATIONS)
            ):
                phase_values[key] = value
        if phase_values:
            eligible[phase] = phase_values
    return eligible


def _scope_for(field: dict[str, Any]) -> tuple[str, str]:
    entity = field.get("entity")
    if not isinstance(entity, dict):
        return "project", "project"
    for key in _SCOPE_KEYS:
        value = entity.get(key)
        if value is not None and str(value).strip():
            return key, str(value).strip()
    return "project", "project"


def _state_for(field: dict[str, Any]) -> str:
    classification = str(field.get("classification") or "").casefold()
    extraction_status = str(field.get("status") or "").casefold()
    if extraction_status == "missing":
        return "missing"
    if extraction_status == "ambiguous":
        return "ambiguous"
    if extraction_status == "unmapped" or not field.get("parameter"):
        return "unmapped"
    if classification in _ASSUMPTION_CLASSIFICATIONS:
        return "assumed"
    if classification in _REFERENCE_CLASSIFICATIONS:
        return "reference-derived"
    if classification == "calculated_value":
        return "calculated"
    if classification == "user_input" and extraction_status == "mapped":
        return "imported"
    return "invalid"


def _normalized_observation(field: dict[str, Any]) -> dict[str, Any]:
    parameter = str(field.get("parameter") or "")
    normalized_value = field.get("normalized_value")
    normalized_unit = field.get("normalized_unit")
    parsed_value = field.get("parsed_value")
    unit = field.get("unit")
    assumptions = list(field.get("assumptions") or [])
    if (
        normalized_value is None
        and parameter == "operating_hours_per_year"
        and parsed_value is not None
        and str(unit or "").strip().casefold().replace(" ", "")
        in {"h/yr", "hr/yr", "hour/yr", "hours/yr", "h/year", "hours/year"}
    ):
        normalized_value = parsed_value
        normalized_unit = "h/yr"
    if normalized_value is None and parsed_value is not None and unit:
        dimensions = {
            "equipment_capex": "money",
            "installed_capex": "money",
            "annual_opex": "money",
            "electricity_price": "money",
            "heat_price": "money",
            "adsorbent_price": "money",
            "project_lifetime": "duration",
            "discount_rate": "fraction",
            "emission_factor": "mass_flow",
        }
        dimension = dimensions.get(parameter)
        if dimension:
            converted, converted_unit, conversion_assumptions = normalize_engineering_value(
                parsed_value, str(unit), dimension
            )
            if converted is not None:
                normalized_value = float(converted)
                normalized_unit = converted_unit
                assumptions.extend(conversion_assumptions)
    return {
        "normalized_value": normalized_value,
        "normalized_unit": normalized_unit,
        "normalization_assumptions": assumptions,
    }


def _is_usable_user_input(observation: dict[str, Any]) -> bool:
    if observation["classification"] != "user_input" or observation["extraction_status"] != "mapped":
        return False
    if observation["parameter"] in _TEXT_PARAMETERS:
        return observation.get("raw_value") is not None
    return observation.get("normalized_value") is not None


def _same_value(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_unit = left.get("normalized_unit")
    right_unit = right.get("normalized_unit")
    left_value = left.get("normalized_value")
    right_value = right.get("normalized_value")
    if left_unit and left_unit == right_unit and left_value is not None and right_value is not None:
        try:
            a, b = Decimal(str(left_value)), Decimal(str(right_value))
        except InvalidOperation:
            return False
        return abs(a - b) <= max(abs(a), abs(b), Decimal("1")) * Decimal("1e-9")
    return (
        left.get("raw_value") == right.get("raw_value")
        and left.get("unit") == right.get("unit")
    )


def _group_observations(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for observation in observations:
        key = (
            str(observation.get("parameter") or ""),
            observation["scope_key"],
            observation["scope"].casefold(),
        )
        grouped.setdefault(key, []).append(observation)

    groups: list[dict[str, Any]] = []
    for (parameter, _scope_key, _scope_folded), records in sorted(grouped.items()):
        input_records = [item for item in records if _is_usable_user_input(item)]
        ambiguous_records = [
            item for item in records
            if item["state"] == "ambiguous" and item["classification"] == "user_input"
        ]
        reference_records = [
            item for item in records if item["state"] == "reference-derived"
        ]
        assumed_records = [item for item in records if item["state"] == "assumed"]
        missing_records = [item for item in records if item["state"] == "missing"]
        resolved = None
        status = "unmapped"
        reason = None

        if ambiguous_records:
            status = "ambiguous"
            reason = "An uploaded user-input field contains unresolved alternatives or lacks a supported conversion."
        elif input_records:
            first = input_records[0]
            if all(_same_value(first, item) for item in input_records[1:]):
                resolved = {
                    "raw_value": first.get("raw_value"),
                    "unit": first.get("unit"),
                    "parsed_value": first.get("parsed_value"),
                    "normalized_value": first.get("normalized_value"),
                    "normalized_unit": first.get("normalized_unit"),
                    "classification": "user_input",
                    "verification_status": first.get("verification_status"),
                    "assumptions": first.get("assumptions", []),
                    "basis": first.get("basis"),
                    "source_references": [
                        {
                            "observation_id": item["observation_id"],
                            "dataset_id": item["dataset_id"],
                            "dataset_filename": item["dataset_filename"],
                            "source": item["source"],
                            "source_reference": item.get("source_reference"),
                            "confidence": item.get("confidence"),
                        }
                        for item in input_records
                    ],
                }
                status = "imported"
            else:
                status = "ambiguous"
                reason = "Conflicting user-input values were found; no value was selected."
        elif reference_records:
            status = "reference-derived"
            reason = "Reference observations are not active plant inputs."
        elif assumed_records:
            status = "assumed"
            reason = "An explicit engineering assumption is not treated as an imported plant measurement."
        elif missing_records:
            status = "missing"
            reason = "The source contains a mapped field with no reported value."

        groups.append({
            "parameter": parameter,
            "concept": _CONCEPTS.get(parameter, "unmapped"),
            "scope_key": records[0]["scope_key"],
            "scope": records[0]["scope"],
            "status": status,
            "resolved_value": resolved,
            "observation_ids": [item["observation_id"] for item in records],
            "reference_observation_ids": [
                item["observation_id"] for item in reference_records
            ],
            "assumption_observation_ids": [
                item["observation_id"] for item in assumed_records
            ],
            "ambiguity_reason": reason,
        })
    return groups


def _missing_for_groups(groups: list[dict[str, Any]]) -> dict[str, list[str]]:
    resolved = {
        group["parameter"]
        for group in groups
        if group["status"] == "imported"
    }
    normal_flow_resolved = any(
        group["parameter"] in {"gas_flow_rate", "normal_gas_flow_rate"}
        and group["status"] == "imported"
        and isinstance(group.get("resolved_value"), dict)
        and group["resolved_value"].get("normalized_unit") == "Nm3/s"
        for group in groups
    )
    if not normal_flow_resolved:
        resolved.discard("gas_flow_rate")
        resolved.discard("normal_gas_flow_rate")
        resolved.discard("actual_gas_flow_rate")
    requirements = {
        "technology_screening": ("industry", "co2_mole_fraction", "composition_basis"),
        "mass_balance": ("gas_flow_rate", "composition_basis"),
        "co2_capture": ("co2_mole_fraction", "capture_target"),
        "energy_assessment": ("operating_hours_per_year", "specific_electricity"),
        "economic_assessment": ("installed_capex", "annual_opex", "project_lifetime", "discount_rate"),
    }
    return {
        module: [parameter for parameter in required if parameter not in resolved]
        for module, required in requirements.items()
    }


def _project_scope_ambiguities(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    imported_by_parameter: dict[str, list[dict[str, Any]]] = {}
    for group in groups:
        if group["status"] == "imported":
            imported_by_parameter.setdefault(group["parameter"], []).append(group)

    ambiguities: list[dict[str, Any]] = []
    for parameter, candidates in imported_by_parameter.items():
        project_values = [item for item in candidates if item["scope"] == "project"]
        scoped_values = [item for item in candidates if item["scope"] != "project"]
        if not project_values:
            continue
        project_value = project_values[0]["resolved_value"]
        conflicts = [
            item for item in scoped_values
            if not _same_value(project_value, item["resolved_value"])
        ]
        if conflicts:
            ambiguities.append({
                "parameter": parameter,
                "scopes": ["project", *[item["scope"] for item in conflicts]],
                "reason": (
                    "The project-wide value conflicts with one or more "
                    "entity-scoped values; no default was applied to those entities."
                ),
                "observation_ids": [
                    observation_id
                    for item in [*project_values, *conflicts]
                    for observation_id in item["observation_ids"]
                ],
            })
    return ambiguities


def _calculation_summaries(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    limit: int = 100,
) -> list[dict[str, Any]]:
    runs = session.scalars(
        select(CalculationRun)
        .where(
            CalculationRun.project_id == project_id,
            CalculationRun.owner_id == owner_id,
        )
        .order_by(CalculationRun.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "run_id": str(run.id),
            "scenario_id": str(run.scenario_id),
            "calculation_type": run.calculation_type,
            "status": run.status,
            "results": _json_safe(run.results),
            "missing_inputs": list(run.missing_inputs),
            "input_hash": run.input_hash,
            "created_at": run.created_at.isoformat(),
        }
        for run in runs
    ]


def build_project_engineering_basis(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
) -> dict[str, Any]:
    datasets = list(session.scalars(
        select(Dataset)
        .where(Dataset.project_id == project_id, Dataset.owner_id == owner_id)
        .order_by(Dataset.uploaded_at, Dataset.id)
    ))
    observations: list[dict[str, Any]] = []
    dataset_summaries: list[dict[str, Any]] = []
    missing_reported: list[dict[str, Any]] = []
    warnings: list[str] = []

    for dataset in datasets:
        structure = dataset.structure if isinstance(dataset.structure, dict) else {}
        interpretation = structure.get("engineering_interpretation")
        if not isinstance(interpretation, dict):
            dataset_summaries.append({
                "dataset_id": str(dataset.id),
                "filename": dataset.original_filename,
                "sha256": dataset.content_sha256,
                "uploaded_at": dataset.uploaded_at.isoformat(),
                "status": "not_interpreted",
                "field_count": 0,
            })
            warnings.append(
                f"{dataset.original_filename}: no automatic engineering interpretation is stored."
            )
            continue

        parameters = interpretation.get("parameters")
        parameters = parameters if isinstance(parameters, list) else []
        dataset_summaries.append({
            "dataset_id": str(dataset.id),
            "filename": dataset.original_filename,
            "sha256": dataset.content_sha256,
            "uploaded_at": dataset.uploaded_at.isoformat(),
            "status": interpretation.get("status", "unknown"),
            "field_count": len(parameters),
            "worksheet_names": list(interpretation.get("worksheet_names") or []),
        })
        for index, field in enumerate(parameters):
            if not isinstance(field, dict):
                continue
            normalized = _normalized_observation(field)
            scope_key, scope = _scope_for(field)
            observation_id = (
                f"{dataset.id}:{field.get('source', {}).get('worksheet', '')}:"
                f"{field.get('source', {}).get('cell', '')}:{field.get('parameter') or 'unmapped'}:{index}"
            )
            observation = {
                "observation_id": observation_id,
                "dataset_id": str(dataset.id),
                "dataset_filename": dataset.original_filename,
                "dataset_sha256": dataset.content_sha256,
                "uploaded_at": dataset.uploaded_at.isoformat(),
                "parameter": field.get("parameter"),
                "label": field.get("label"),
                "concept": _CONCEPTS.get(str(field.get("parameter") or ""), "unmapped"),
                "scope_key": scope_key,
                "scope": scope,
                "raw_value": _json_safe(field.get("raw_value")),
                "parsed_value": field.get("parsed_value"),
                "unit": field.get("unit"),
                "normalized_value": normalized["normalized_value"],
                "normalized_unit": normalized["normalized_unit"],
                "classification": field.get("classification", "unknown"),
                "verification_status": field.get("verification_status", "unverified"),
                "extraction_status": field.get("status", "unknown"),
                "state": _state_for(field),
                "issue": field.get("issue"),
                "alternatives": _json_safe(field.get("alternatives") or []),
                "assumptions": _json_safe(
                    list(field.get("assumptions") or [])
                    + normalized["normalization_assumptions"]
                ),
                "confidence": field.get("confidence"),
                "extraction_method": field.get("extraction_method"),
                "source": _json_safe(field.get("source") or {}),
                "source_reference": field.get("source_reference"),
                "basis": field.get("basis"),
                "item_code": field.get("item_code"),
                "entity": _json_safe(field.get("entity") or {}),
            }
            observations.append(observation)
        for missing in interpretation.get("missing_required_inputs") or []:
            missing_reported.append({
                "dataset_id": str(dataset.id),
                "filename": dataset.original_filename,
                "reason": missing,
            })
        warnings.extend(str(item) for item in interpretation.get("warnings") or [])

    groups = _group_observations(observations)
    revisions = [
        {
            "dataset_id": item["dataset_id"],
            "sha256": item["sha256"],
            "status": item["status"],
        }
        for item in dataset_summaries
    ]
    revision = hashlib.sha256(
        json.dumps(revisions, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    calculated = _calculation_summaries(session, project_id, owner_id)
    state_counts: dict[str, int] = {
        "imported": 0,
        "normalized": 0,
        "reference-derived": 0,
        "calculated": 0,
        "assumed": 0,
        "missing": 0,
        "ambiguous": 0,
        "unmapped": 0,
        "invalid": 0,
    }
    for observation in observations:
        state = observation["state"]
        state_counts[state] = state_counts.get(state, 0) + 1
        if observation.get("normalized_value") is not None:
            state_counts["normalized"] += 1
    state_counts["calculated"] = sum(
        len(run["results"]) for run in calculated if run["status"] == "ready"
    )

    return {
        "project_id": str(project_id),
        "revision": revision,
        "datasets": dataset_summaries,
        "observations": observations,
        "groups": groups,
        "scope_ambiguities": _project_scope_ambiguities(groups),
        "missing_reported": missing_reported,
        "module_gaps": _missing_for_groups(groups),
        "calculated": calculated,
        "state_counts": state_counts,
        "warnings": list(dict.fromkeys(warnings)),
    }


def project_engineering_snapshot(basis: dict[str, Any]) -> dict[str, Any]:
    resolved_inputs = [
        {
            "parameter": group["parameter"],
            "concept": group["concept"],
            "scope_key": group["scope_key"],
            "scope": group["scope"],
            **group["resolved_value"],
        }
        for group in basis["groups"]
        if group["status"] == "imported" and group["resolved_value"] is not None
    ]
    operating_hours = next(
        (
            item["normalized_value"]
            for item in resolved_inputs
            if item["parameter"] == "operating_hours_per_year"
            and item["normalized_value"] is not None
        ),
        None,
    )
    capture_target = next(
        (
            item["normalized_value"]
            for item in resolved_inputs
            if item["parameter"] == "capture_target"
            and item["normalized_value"] is not None
        ),
        None,
    )
    phase3_defaults: dict[str, dict[str, Any]] = {}
    if operating_hours is not None:
        phase3_defaults["energy"] = {
            "operating_hours_per_year": operating_hours,
        }
        phase3_defaults["tea"] = {
            "operating_hours_per_year": operating_hours,
        }
    if capture_target is not None and 0 <= capture_target <= 1:
        phase3_defaults["carbon"] = {"capture_fraction": capture_target}

    return {
        "project_id": basis["project_id"],
        "revision": basis["revision"],
        "datasets": [
            {
                "dataset_id": item["dataset_id"],
                "filename": item["filename"],
                "sha256": item["sha256"],
            }
            for item in basis["datasets"]
        ],
        "resolved_inputs": resolved_inputs,
        "ambiguous_inputs": [
            {
                "parameter": group["parameter"],
                "scope_key": group["scope_key"],
                "scope": group["scope"],
                "reason": group["ambiguity_reason"],
                "observation_ids": group["observation_ids"],
            }
            for group in basis["groups"]
            if group["status"] == "ambiguous"
        ],
        "scope_ambiguities": basis.get("scope_ambiguities", []),
        "reference_only_inputs": [
            {
                "parameter": group["parameter"],
                "concept": group["concept"],
                "scope_key": group["scope_key"],
                "scope": group["scope"],
                "observation_ids": group["reference_observation_ids"],
            }
            for group in basis["groups"]
            if group["status"] == "reference-derived"
        ],
        "missing_reported": basis["missing_reported"],
        "module_gaps": basis["module_gaps"],
        "phase3_defaults": phase3_defaults,
    }


def _source_reference(measurement: dict[str, Any]) -> str:
    references = measurement.get("source_references") or []
    if not references:
        return "Project Engineering Basis"
    first = references[0]
    source = first.get("source") or {}
    filename = first.get("dataset_filename") or first.get("dataset_id") or ""
    cell = source.get("cell")
    worksheet = source.get("worksheet")
    dataset_name = first.get("source_reference")
    if dataset_name:
        return str(dataset_name)
    if worksheet and cell:
        return f"{filename} · {worksheet}!{cell}"
    return str(filename) or "Project Engineering Basis"


def _selected_for_scope(
    resolved: list[dict[str, Any]],
    parameter: str,
    scope_name: str | None,
) -> dict[str, Any] | None:
    matches = [
        item for item in resolved
        if item["parameter"] == parameter
        and (
            item["scope"] == "project"
            or (scope_name is not None and item["scope"].casefold() == scope_name.casefold())
        )
    ]
    if not matches:
        return None
    scoped = [
        item for item in matches
        if scope_name is not None and item["scope"].casefold() == scope_name.casefold()
    ]
    preferred = scoped or matches
    if len(preferred) > 1 and not all(_same_value(preferred[0], item) for item in preferred[1:]):
        return None
    if scoped and matches != scoped:
        project_values = [item for item in matches if item["scope"] == "project"]
        if project_values and not all(
            _same_value(scoped[0], item) for item in project_values
        ):
            return None
    return preferred[0]


def _selected_flow(
    resolved: list[dict[str, Any]],
    scope_name: str | None,
) -> dict[str, Any] | None:
    candidates = [
        item for item in resolved
        if item["parameter"] in {"gas_flow_rate", "normal_gas_flow_rate"}
        and item.get("normalized_unit") == "Nm3/s"
        and (
            item["scope"] == "project"
            or (scope_name is not None and item["scope"].casefold() == scope_name.casefold())
        )
    ]
    if not candidates:
        return None
    first = candidates[0]
    if len(candidates) > 1 and not all(_same_value(first, item) for item in candidates[1:]):
        return None
    return first


def enrich_scenario_snapshot(
    snapshot: dict[str, Any],
    basis: dict[str, Any],
) -> dict[str, Any]:
    """Attach the project's current imported basis without replacing scenario values."""
    result = deepcopy(snapshot)
    project_snapshot = project_engineering_snapshot(basis)
    result["project_engineering_basis"] = project_snapshot
    resolved = project_snapshot["resolved_inputs"]
    source_name = None
    source = result.get("source")
    if isinstance(source, dict):
        source_name = source.get("name")
    stream = result.get("gas_stream")
    stream_name = stream.get("name") if isinstance(stream, dict) else None
    selected_scope = str(stream_name or source_name or "") or None
    resolved_by_parameter: dict[str, list[dict[str, Any]]] = {}
    for measurement in resolved:
        resolved_by_parameter.setdefault(measurement["parameter"], []).append(measurement)
    scope_ambiguities = []
    for parameter, candidates in resolved_by_parameter.items():
        applicable = [
            item for item in candidates
            if item["scope"] == "project"
            or (
                selected_scope is not None
                and item["scope"].casefold() == selected_scope.casefold()
            )
        ]
        if len(applicable) > 1 and not all(
            _same_value(applicable[0], item) for item in applicable[1:]
        ):
            scope_ambiguities.append({
                "parameter": parameter,
                "scopes": [item["scope"] for item in applicable],
                "reason": (
                    "Conflicting project-wide and scenario-scoped values exist; "
                    "neither was applied to the scenario."
                ),
                "source_references": [
                    reference
                    for item in applicable
                    for reference in item.get("source_references", [])
                ],
            })
    project_snapshot["scope_ambiguities"] = scope_ambiguities
    result["project_engineering_basis"] = project_snapshot

    metadata_mapping = {
        "annual_production": "annual_production",
        "operating_hours_per_year": "annual_operating_hours",
        "annual_co2_emissions": "annual_co2_emissions",
        "co2_mass_flow_rate": "co2_inlet_mass_flow",
    }
    metadata: dict[str, Any] = {}
    for parameter, key in metadata_mapping.items():
        measurement = _selected_for_scope(resolved, parameter, selected_scope)
        if measurement is not None:
            metadata_value = (
                measurement.get("normalized_value")
                if measurement.get("normalized_value") is not None
                else measurement.get("parsed_value")
            )
            source_reference = _source_reference(measurement)
            metadata[key] = {
                "value": metadata_value,
                "unit": measurement.get("normalized_unit") or measurement.get("unit"),
                "raw_value": measurement.get("raw_value"),
                "raw_unit": measurement.get("unit"),
                "data_classification": measurement.get("classification"),
                "verification_status": measurement.get("verification_status"),
                "source_reference": source_reference,
                "provenance": measurement["source_references"],
                "project_basis_revision": project_snapshot["revision"],
            }
    if metadata or isinstance(source, dict):
        if not isinstance(source, dict):
            source = {"metadata_values": {}, "data_classification": "user_input"}
            result["source"] = source
        source_metadata = source.get("metadata_values")
        source_metadata = dict(source_metadata) if isinstance(source_metadata, dict) else {}
        for key in metadata_mapping.values():
            existing = source_metadata.get(key)
            if (
                key not in metadata
                and isinstance(existing, dict)
                and existing.get("project_basis_revision") is not None
            ):
                source_metadata.pop(key)
        for key, value in metadata.items():
            existing = source_metadata.get(key)
            if (
                isinstance(existing, dict)
                and existing.get("project_basis_revision") is not None
            ):
                source_metadata[key] = value
            else:
                source_metadata.setdefault(key, value)
        source["metadata_values"] = source_metadata

    component_measurements: dict[str, dict[str, Any]] = {}
    for parameter, component_code in _COMPONENT_PARAMETERS.items():
        measurement = _selected_for_scope(resolved, parameter, selected_scope)
        if measurement is None:
            continue
        component_measurements[component_code] = {
            "component_code": component_code,
            "value": str(measurement.get("normalized_value")),
            "unit": measurement.get("normalized_unit"),
            "unit_source": "Normalized from the explicitly reported dataset unit.",
            "data_classification": measurement["classification"],
            "verification_status": measurement["verification_status"],
            "source_reference": _source_reference(measurement),
            "raw_value": measurement.get("raw_value"),
            "raw_unit": measurement.get("unit"),
            "assumptions": measurement.get("assumptions", []),
            "provenance": measurement.get("source_references", []),
            "project_basis_revision": project_snapshot["revision"],
        }

    conditions: dict[str, Any] = {}
    for parameter, condition_name in _CONDITION_PARAMETERS.items():
        measurement = (
            _selected_flow(resolved, selected_scope)
            if parameter in {"gas_flow_rate", "normal_gas_flow_rate", "actual_gas_flow_rate"}
            else _selected_for_scope(resolved, parameter, selected_scope)
        )
        if measurement is None:
            continue
        if condition_name in conditions:
            continue
        unit = measurement.get("normalized_unit") or measurement.get("unit")
        value = measurement.get("normalized_value")
        if value is None:
            value = measurement.get("parsed_value")
        if value is None or unit is None:
            continue
        if condition_name in {"flow_reference_pressure", "total_pressure"}:
            original_unit = str(measurement.get("unit") or "").casefold().replace(" ", "")
            basis_text = str(measurement.get("basis") or "").casefold()
            is_absolute = (
                original_unit in {"pa(a)", "kpa(a)", "bar(a)", "bara", "atm", "atm(a)"}
                or "absolute" in basis_text
            )
            if not is_absolute:
                continue
            if unit == "Pa":
                unit = "Pa(a)"
        conditions[condition_name] = {
            "value": str(value),
            "unit": unit,
            "unit_source": "Normalized from the explicitly reported dataset unit.",
            "basis": measurement.get("scope"),
            "data_classification": measurement["classification"],
            "verification_status": measurement["verification_status"],
            "source_reference": _source_reference(measurement),
            "provenance": measurement.get("source_references", []),
            "project_basis_revision": project_snapshot["revision"],
        }

    capture_target = _selected_for_scope(resolved, "capture_target", selected_scope)
    overrides = result.get("operating_overrides")
    overrides = dict(overrides) if isinstance(overrides, dict) else {}
    existing_capture = overrides.get("co2_capture_fraction")
    if (
        (capture_target is None or capture_target.get("normalized_value") is None)
        and isinstance(existing_capture, dict)
        and existing_capture.get("project_basis_revision") is not None
    ):
        overrides.pop("co2_capture_fraction")
    elif capture_target is not None and capture_target.get("normalized_value") is not None:
        capture_measurement = {
            "value": str(capture_target["normalized_value"]),
            "unit": "fraction",
            "data_classification": "user_input",
            "verification_status": capture_target["verification_status"],
            "source_reference": _source_reference(capture_target),
            "provenance": capture_target.get("source_references", []),
            "project_basis_revision": project_snapshot["revision"],
        }
        if (
            isinstance(existing_capture, dict)
            and existing_capture.get("project_basis_revision") is not None
        ):
            overrides["co2_capture_fraction"] = capture_measurement
        else:
            overrides.setdefault("co2_capture_fraction", capture_measurement)
    if overrides:
        result["operating_overrides"] = overrides
    elif "operating_overrides" in result:
        result["operating_overrides"] = {}

    composition = _selected_for_scope(resolved, "composition_basis", selected_scope)
    composition_basis = (
        str(composition.get("raw_value") or "").casefold()
        if composition is not None
        else None
    )
    if composition_basis not in {"wet", "dry"}:
        composition_basis = None

    if isinstance(stream, dict):
        existing_components = stream.get("components")
        existing_components = existing_components if isinstance(existing_components, list) else []
        existing_by_code = {
            str(item.get("component_code", "")).casefold(): item
            for item in existing_components
            if isinstance(item, dict)
            and (
                item.get("project_basis_revision") is None
                or str(item.get("component_code", "")).casefold()
                in component_measurements
            )
        }
        for code, item in component_measurements.items():
            existing_by_code.setdefault(code, item)
        stream["components"] = list(existing_by_code.values())
        stream_conditions = stream.get("conditions")
        stream_conditions = dict(stream_conditions) if isinstance(stream_conditions, dict) else {}
        for key, value in conditions.items():
            if not isinstance(stream_conditions.get(key), dict) or stream_conditions[key].get("value") is None:
                stream_conditions[key] = value
        for key, existing in list(stream_conditions.items()):
            if (
                isinstance(existing, dict)
                and existing.get("project_basis_revision") is not None
                and key not in conditions
            ):
                stream_conditions.pop(key)
        if composition_basis and (
            stream.get("composition_basis") in {None, "unknown"}
            or stream.get("composition_basis_project_revision") is not None
        ):
            stream["composition_basis"] = composition_basis
            stream["composition_basis_project_revision"] = project_snapshot["revision"]
        elif (
            composition_basis is None
            and stream.get("composition_basis_project_revision") is not None
        ):
            stream["composition_basis"] = "unknown"
            stream.pop("composition_basis_project_revision", None)
        stream["conditions"] = stream_conditions

        for code, item in component_measurements.items():
            existing = existing_by_code.get(code)
            if isinstance(existing, dict) and existing.get("project_basis_revision") is not None:
                existing_by_code[code] = item
        for key, value in conditions.items():
            existing = stream_conditions.get(key)
            if isinstance(existing, dict) and existing.get("project_basis_revision") is not None:
                stream_conditions[key] = value
        stream["conditions"] = stream_conditions
        stream["components"] = list(existing_by_code.values())
    elif component_measurements or conditions:
        result["gas_stream"] = {
            "id": None,
            "name": selected_scope or "Uploaded project feed",
            "industry_code": None,
            "source_id": None,
            "composition_basis": composition_basis or "unknown",
            "composition_basis_project_revision": (
                project_snapshot["revision"] if composition_basis else None
            ),
            "components": list(component_measurements.values()),
            "conditions": conditions,
            "data_classification": "user_input",
            "verification_status": "user_supplied",
            "source_reference": "Values are linked to project Engineering Basis observations.",
            "dataset_lineage": [
                {
                    "dataset_id": dataset["dataset_id"],
                    "filename": dataset["filename"],
                    "sha256": dataset["sha256"],
                }
                for dataset in project_snapshot["datasets"]
            ],
        }
    return result
