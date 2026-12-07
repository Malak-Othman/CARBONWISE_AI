from __future__ import annotations

import math
import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.engineering_reference import EngineeringReferenceRecord
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.pipeline import MaterialPropertyEvidence, MaterialRecord
from backend.app.models.material_selection import (
    MaterialEvidenceSource,
    MaterialSelectionAssessment,
)
from backend.app.models.process_design import CaptureTechnologyRegistry, ProcessConfiguration, ProcessScenario
from backend.app.services.engineering_data_access import build_project_engineering_basis
from backend.app.services.engineering_models import SOURCES, model_registry


MODEL_MATERIALS = {
    "zif-78": {"family": "adsorbent", "modes": ["psa", "vsa"], "source_id": "IECM-PSA-2017"},
    "zeolite 5a": {"family": "adsorbent", "modes": ["psa", "vsa"], "source_id": "IECM-PSA-2017"},
    "su-mac": {"family": "adsorbent", "modes": ["psa", "vsa"], "source_id": "IECM-PSA-2017"},
}

ALIASES = {
    "solvent_concentration_wt_percent": {
        "solvent concentration", "solvent concentration wt", "concentration", "mea concentration",
        "amine concentration", "concentration wt", "concentration wt percent",
    },
    "lean_loading": {"lean loading", "lean co2 loading"},
    "rich_loading": {"rich loading", "rich co2 loading"},
    "adsorption_capacity": {"co2 adsorption capacity", "adsorption capacity", "co2 capacity"},
    "working_capacity": {"working capacity", "co2 working capacity"},
    "co2_n2_selectivity": {"co2/n2 selectivity", "co2-n2 selectivity", "co2/n2 selectivity"},
    "cyclic_stability": {"cyclic stability", "cycle stability", "capacity retention"},
    "co2_permeance": {"co2 permeance", "co2 permeability"},
    "sorbent_decay_rate": {"sorbent decay rate", "decay rate", "deactivation rate"},
    "cyclic_co2_carrying_capacity": {"cyclic co2 carrying capacity", "co2 carrying capacity"},
    "carbonation_conversion": {"carbonation conversion", "carbonation conversion fraction"},
}

PROPERTY_TEMPLATES: dict[str, dict[str, Any]] = {
    "chemical_absorption": {
        "label": "Aqueous chemical solvents",
        "required": [
            "chemical_identity",
            "solvent_concentration_wt_percent",
            "concentration_basis",
            "co2_equilibrium_loading",
        ],
        "model_required": ["solvent_concentration_wt_percent"],
        "properties": [
            ("chemical_identity", "Chemical identity and composition", None),
            ("molecular_weight", "Molecular weight", "g/mol"),
            ("solvent_concentration_wt_percent", "Working-solution concentration", "wt%"),
            ("concentration_basis", "Concentration basis", None),
            ("density", "Working-solution density", "kg/m3"),
            ("specific_heat_capacity", "Specific heat capacity", "kJ/kg/K"),
            ("viscosity", "Working-solution viscosity", "mPa s"),
            ("co2_equilibrium_loading", "CO2 equilibrium/loading data", None),
            ("co2_absorption_capacity", "CO2 absorption capacity", None),
            ("absorption_kinetics", "Absorption kinetics", None),
            ("heat_of_absorption", "Heat of absorption", "kJ/mol CO2"),
            ("regeneration_energy", "Regeneration/desorption energy", "MJ/kg CO2"),
            ("vapor_pressure", "Vapor pressure/volatility", "kPa"),
            ("thermal_degradation", "Thermal degradation", None),
            ("oxidative_degradation", "Oxidative degradation", None),
            ("corrosion_behavior", "Corrosion/inhibitor behavior", None),
            ("contaminant_sensitivity", "SOx/NOx/O2/particulate sensitivity", None),
            ("solvent_loss", "Solvent loss", None),
            ("reclaiming_requirement", "Reclaiming requirement", None),
            ("operating_temperature_range", "Operating temperature range", "degC"),
            ("operating_pressure_range", "Operating pressure range", "bar"),
        ],
    },
    "physical_absorption": {
        "label": "Physical solvents",
        "required": [
            "chemical_identity",
            "solvent_composition",
            "co2_solubility",
            "operating_pressure_range",
            "operating_temperature_range",
        ],
        "model_required": [],
        "properties": [
            ("chemical_identity", "Solvent identity", None),
            ("solvent_composition", "Solvent composition", None),
            ("co2_solubility", "CO2 solubility/equilibrium data", None),
            ("henry_constant", "Henry's law/equilibrium parameter", None),
            ("co2_selectivity", "CO2 selectivity against relevant gases", None),
            ("density", "Density", "kg/m3"),
            ("viscosity", "Viscosity", "mPa s"),
            ("operating_temperature_range", "Applicable temperature range", "degC"),
            ("operating_pressure_range", "Applicable pressure range", "bar"),
            ("water_sensitivity", "Water sensitivity", None),
            ("contaminant_sensitivity", "Contaminant sensitivity", None),
            ("regeneration_energy", "Regeneration requirements/energy", None),
        ],
    },
    "adsorption": {
        "label": "Solid adsorbents",
        "required": [
            "material_identity",
            "material_composition",
            "co2_working_capacity",
            "co2_n2_selectivity",
            "cyclic_capacity_retention",
            "operating_mode",
        ],
        "model_required": ["model_supported_adsorbent_identity"],
        "properties": [
            ("material_identity", "Exact material identity", None),
            ("material_composition", "Composition/support/functionalization", None),
            ("isotherm_parameters", "Adsorption isotherm/model parameters", None),
            ("co2_working_capacity", "CO2 cyclic working capacity", "mol/kg"),
            ("adsorption_temperature", "Adsorption temperature", "degC"),
            ("desorption_temperature", "Desorption temperature", "degC"),
            ("adsorption_pressure", "Adsorption pressure/CO2 partial pressure", "bar"),
            ("desorption_pressure", "Desorption pressure/CO2 partial pressure", "bar"),
            ("co2_n2_selectivity", "CO2/N2 selectivity", None),
            ("co2_o2_selectivity", "CO2/O2 selectivity", None),
            ("co2_h2o_selectivity", "CO2/H2O selectivity", None),
            ("adsorption_kinetics", "Adsorption kinetics", None),
            ("heat_of_adsorption", "Heat of adsorption", "kJ/mol"),
            ("bulk_density", "Bulk density", "kg/m3"),
            ("particle_dimensions", "Particle/pellet dimensions", "mm"),
            ("porosity", "Porosity", None),
            ("surface_area", "Surface area", "m2/g"),
            ("moisture_sensitivity", "Moisture sensitivity", None),
            ("impurity_tolerance", "Impurity tolerance", None),
            ("cyclic_capacity_retention", "Cyclic capacity retention", "%"),
            ("degradation_over_cycles", "Degradation over cycles", None),
            ("regeneration_requirements", "Regeneration requirements", None),
            ("mechanical_stability", "Mechanical stability/attrition", None),
            ("manufacturing_cost", "Manufacturing/replacement cost", None),
        ],
        "modes": {
            "psa": ["adsorption_pressure", "desorption_pressure", "co2_working_capacity"],
            "vsa": ["adsorption_pressure", "desorption_pressure", "co2_working_capacity"],
            "tsa": ["adsorption_temperature", "desorption_temperature", "co2_working_capacity"],
        },
    },
    "membrane": {
        "label": "Membrane materials",
        "required": [
            "material_identity",
            "material_composition",
            "membrane_geometry",
            "co2_permeance",
            "co2_n2_selectivity",
            "gas_mixture_type",
            "measurement_temperature",
            "measurement_pressure",
        ],
        "model_required": [],
        "properties": [
            ("material_identity", "Polymer/material identity", None),
            ("material_composition", "Material composition", None),
            ("membrane_geometry", "Membrane type and geometry", None),
            ("selective_layer", "Selective-layer material/thickness", "um"),
            ("support_layer", "Support-layer material", None),
            ("co2_permeance", "CO2 permeance/pressure-normalized flux", "GPU"),
            ("co2_n2_selectivity", "CO2/N2 selectivity", None),
            ("co2_o2_selectivity", "CO2/O2 selectivity", None),
            ("co2_h2o_selectivity", "CO2/H2O selectivity", None),
            ("gas_mixture_type", "Pure-gas or mixed-gas measurement", None),
            ("feed_composition", "Feed composition", None),
            ("measurement_temperature", "Measurement temperature", "degC"),
            ("measurement_pressure", "Feed/permeate pressure", "bar"),
            ("humidity", "Feed humidity", None),
            ("contaminant_exposure", "Contaminant exposure", None),
            ("pressure_limit", "Pressure limits", "bar"),
            ("aging_degradation", "Aging/degradation", None),
            ("tested_duration", "Tested operating duration", "h"),
            ("module_characteristics", "Module/packing characteristics", None),
            ("manufacturing_cost", "Manufacturing/replacement cost", None),
        ],
    },
    "calcium_looping": {
        "label": "Calcium-looping materials",
        "required": [
            "material_identity",
            "material_composition",
            "cyclic_co2_carrying_capacity",
            "cyclic_carbonation_conversion",
            "sorbent_decay_rate",
            "calcination_conditions",
            "carbonation_conditions",
        ],
        "model_required": [
            "limestone_purity",
            "cyclic_co2_carrying_capacity",
            "cyclic_carbonation_conversion",
            "sorbent_decay_rate",
        ],
        "properties": [
            ("material_identity", "Exact CaO/limestone/dolomite identity", None),
            ("material_composition", "CaO content and composition", None),
            ("initial_carbonation_conversion", "Initial carbonation conversion", "%"),
            ("cyclic_carbonation_conversion", "Conversion versus cycle number", "%"),
            ("cyclic_co2_carrying_capacity", "Cyclic CO2 carrying capacity", "mol/kg"),
            ("calcination_conditions", "Calcination conditions", None),
            ("carbonation_conditions", "Carbonation conditions", None),
            ("particle_dimensions", "Particle size", "mm"),
            ("bulk_density", "Bulk density", "kg/m3"),
            ("attrition_sintering", "Attrition/sintering behavior", None),
            ("sorbent_decay_rate", "Deactivation/decay parameters", None),
            ("calcination_energy", "Regeneration/calcination energy", None),
            ("purity_impurities", "Purity and impurity effects", None),
        ],
    },
}

PROPERTY_KEY_ALIASES = {
    "solvent_concentration_wt_percent": {
        "solvent concentration",
        "concentration",
        "mea concentration",
        "working solution concentration",
        "concentration wt percent",
    },
    "chemical_identity": {"solvent system", "solvent", "material", "material name", "chemical identity"},
    "material_identity": {"adsorbent identity", "material identity", "sorbent", "material"},
    "material_composition": {"composition", "material composition", "chemical composition"},
    "co2_equilibrium_loading": {"co2 equilibrium loading", "cyclic co2 loading", "co2 loading"},
    "co2_working_capacity": {"co2 working capacity", "working capacity", "cyclic co2 capacity"},
    "cyclic_co2_carrying_capacity": {"cyclic co2 carrying capacity", "co2 carrying capacity"},
    "co2_n2_selectivity": {"co2/n2 selectivity", "co2-n2 selectivity"},
    "cyclic_capacity_retention": {"cyclic capacity retention", "capacity retention", "cyclic stability"},
    "co2_permeance": {"co2 permeance", "co2 permeance gpu", "co2 permeability"},
    "n2_permeance": {"n2 permeance", "nitrogen permeance", "n2 permeance gpu"},
    "co2_solubility": {"co2 solubility", "co2 equilibrium data"},
    "cyclic_carbonation_conversion": {"cyclic carbonation conversion", "carbonation conversion vs cycles"},
    "sorbent_decay_rate": {"sorbent decay rate", "decay rate", "deactivation rate"},
    "limestone_purity": {"limestone purity", "cao purity", "calcium oxide purity"},
}

EVIDENCE_REVIEW_CHECKLIST_KEYS = {
    "source_identifiable",
    "material_identity_unambiguous",
    "property_defined",
    "units_and_basis_known",
    "conditions_available",
    "measurement_method_known",
    "family_mode_applicable",
    "validity_range_checked",
    "uncertainty_limitations_recorded",
    "contradictory_evidence_checked",
}


def _norm(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").casefold()).strip()


def canonical_property_key(name: str, family: str | None = None) -> str:
    normalized = _norm(name)
    if normalized in {"solvent concentration", "concentration", "mea concentration"}:
        return "solvent_concentration_wt_percent"
    for property_key, aliases in PROPERTY_KEY_ALIASES.items():
        if normalized in {_norm(alias) for alias in aliases}:
            return property_key
    return re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")[:120] or "unknown_property"


def material_property_templates(family: str, mode: str | None = None) -> dict[str, Any]:
    template = PROPERTY_TEMPLATES.get(family)
    if template is None:
        return {"family": family, "required": [], "model_required": [], "properties": []}
    result = {
        "family": family,
        "label": template["label"],
        "required": list(template["required"]),
        "model_required": list(template["model_required"]),
        "properties": [
            {"property_key": key, "label": label, "canonical_unit": unit}
            for key, label, unit in template["properties"]
        ],
    }
    if family == "adsorption":
        result["mode"] = mode
        result["mode_required"] = list(template["modes"].get(mode or "", []))
    return result


def _normalized_doi(value: str | None) -> str | None:
    if not value:
        return None
    normalized = value.strip().casefold()
    normalized = re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/", "", normalized)
    normalized = re.sub(r"^doi:\s*", "", normalized)
    return normalized.rstrip(" .")


def _normalized_url(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlsplit(value.strip())
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.netloc:
        return None
    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.casefold(), parsed.netloc.casefold(), path, parsed.query, ""))


def evidence_source_identity(source: dict[str, Any]) -> tuple[str, str | None, str | None]:
    doi = _normalized_doi(source.get("doi"))
    url = _normalized_url(source.get("url"))
    stable_id = str(source.get("stable_identifier") or "").strip().casefold() or None
    file_hash = str(source.get("source_file_sha256") or "").strip().casefold() or None
    version = str(source.get("version") or "").strip().casefold()
    if doi:
        return f"doi:{doi}:version:{version}", doi, url
    if stable_id:
        return f"identifier:{stable_id}:version:{version}", None, url
    if file_hash:
        return f"sha256:{file_hash}:version:{version}", None, url
    if url:
        return f"url:{url}:version:{version}", None, url
    raise ValueError("A source DOI, stable identifier, URL, or file hash is required.")


def _unit_token(unit: str | None) -> str:
    normalized = str(unit or "").strip().casefold()
    if normalized == "%":
        return "percent"
    return re.sub(r"[^a-z0-9]+", "", normalized)


def normalize_material_value(
    property_key: str,
    raw_value: str,
    raw_unit: str | None,
    normalized_value: float | None,
    normalized_unit: str | None,
) -> dict[str, Any]:
    if normalized_value is not None and not math.isfinite(normalized_value):
        raise ValueError("Normalized material values must be finite.")
    if normalized_value is None and not raw_unit:
        return {
            "normalized_value": None,
            "normalized_unit": normalized_unit,
            "normalization_method": None,
            "conversion_factor": None,
            "conversion_offset": None,
            "conversion_validation_status": "not_provided",
        }
    match = re.fullmatch(r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*", raw_value)
    if match is None:
        return {
            "normalized_value": normalized_value,
            "normalized_unit": normalized_unit,
            "normalization_method": None,
            "conversion_factor": None,
            "conversion_offset": None,
            "conversion_validation_status": "unverified" if normalized_value is not None else "not_provided",
        }
    raw_number = float(match.group(1))
    if not math.isfinite(raw_number):
        raise ValueError("Source-reported numeric values must be finite.")
    target_unit = normalized_unit
    if target_unit is None:
        target_unit = {
            "solvent_concentration_wt_percent": "wt%",
            "co2_working_capacity": "mol/kg",
            "cyclic_capacity_retention": "%",
            "co2_permeance": "GPU",
            "measurement_temperature": "degC",
            "adsorption_temperature": "degC",
            "desorption_temperature": "degC",
            "measurement_pressure": "bar",
            "adsorption_pressure": "bar",
            "desorption_pressure": "bar",
            "cyclic_co2_carrying_capacity": "mol/kg",
            "cyclic_carbonation_conversion": "%",
            "sorbent_decay_rate": "1/cycle",
        }.get(property_key)
    source_token = _unit_token(raw_unit)
    target_token = _unit_token(target_unit)
    conversions: dict[tuple[str, str], tuple[float, float, str]] = {
        ("wt", "wt"): (1.0, 0.0, "identity wt%"),
        ("weightpercent", "wt"): (1.0, 0.0, "weight percent to wt%"),
        ("masspercent", "wt"): (1.0, 0.0, "mass percent to wt%"),
        ("massfraction", "wt"): (100.0, 0.0, "mass fraction to wt%"),
        ("wt", "massfraction"): (0.01, 0.0, "wt% to mass fraction"),
        ("weightpercent", "massfraction"): (0.01, 0.0, "weight percent to mass fraction"),
        ("masspercent", "massfraction"): (0.01, 0.0, "mass percent to mass fraction"),
        ("pa", "pa"): (1.0, 0.0, "identity Pa"),
        ("kpa", "pa"): (1000.0, 0.0, "kPa to Pa"),
        ("bar", "pa"): (100000.0, 0.0, "bar to Pa"),
        ("bar", "bar"): (1.0, 0.0, "identity bar"),
        ("gpu", "gpu"): (1.0, 0.0, "identity GPU"),
        ("degc", "degc"): (1.0, 0.0, "identity degC"),
        ("c", "degc"): (1.0, 0.0, "identity degC"),
        ("k", "degc"): (1.0, -273.15, "K to degC"),
        ("molkg", "molkg"): (1.0, 0.0, "identity mol/kg"),
        ("m2g", "m2g"): (1.0, 0.0, "identity m2/g"),
        ("kgm3", "kgm3"): (1.0, 0.0, "identity kg/m3"),
        ("mpas", "mpas"): (1.0, 0.0, "identity mPa s"),
        ("percent", "percent"): (1.0, 0.0, "identity percent"),
        ("percent", "%"): (1.0, 0.0, "identity percent"),
        ("percent", "percent"): (1.0, 0.0, "identity percent"),
        ("", ""): (1.0, 0.0, "identity dimensionless"),
        ("1cycle", "1cycle"): (1.0, 0.0, "identity 1/cycle"),
    }
    conversion = conversions.get((source_token, target_token)) if target_token else None
    if conversion is None:
        status_value = "unverified" if normalized_value is not None else "not_provided"
        return {
            "normalized_value": normalized_value,
            "normalized_unit": normalized_unit,
            "normalization_method": None,
            "conversion_factor": None,
            "conversion_offset": None,
            "conversion_validation_status": status_value,
        }
    factor, offset, method = conversion
    calculated = raw_number * factor + offset
    if normalized_value is not None and not math.isclose(
        normalized_value, calculated, rel_tol=1e-8, abs_tol=1e-10
    ):
        raise ValueError("Submitted normalized value does not match the recorded unit conversion.")
    return {
        "normalized_value": calculated,
        "normalized_unit": target_unit,
        "normalization_method": method,
        "conversion_factor": factor,
        "conversion_offset": offset,
        "conversion_validation_status": "validated",
    }


def register_evidence_source(
    session: Session,
    source_data: dict[str, Any],
    created_by_user_id: UUID,
) -> tuple[MaterialEvidenceSource, bool]:
    try:
        identity_key, normalized_doi, normalized_url = evidence_source_identity(source_data)
    except ValueError as error:
        raise ValueError(str(error)) from error
    existing = session.scalar(
        select(MaterialEvidenceSource).where(MaterialEvidenceSource.identity_key == identity_key)
    )
    if existing is not None:
        incoming_hash = source_data.get("source_file_sha256")
        if (
            incoming_hash
            and existing.source_file_sha256
            and incoming_hash.casefold() != existing.source_file_sha256.casefold()
            and str(source_data.get("version") or "").strip().casefold()
            == str(existing.version or "").strip().casefold()
        ):
            raise ValueError(
                "The source file differs from the registered version; provide an explicit distinct version instead of merging it."
            )
        return existing, False
    source = MaterialEvidenceSource(
        identity_key=identity_key,
        source_title=source_data["source_title"],
        authors=source_data.get("authors"),
        organization=source_data.get("organization"),
        publication_year=source_data.get("publication_year"),
        version=source_data.get("version"),
        doi=source_data.get("doi"),
        normalized_doi=normalized_doi,
        url=source_data.get("url"),
        normalized_url=normalized_url,
        stable_identifier=source_data.get("stable_identifier"),
        publisher=source_data.get("publisher"),
        source_type=source_data["source_type"],
        document_access_status=source_data.get("document_access_status", "not_checked"),
        license_metadata=source_data.get("license_metadata"),
        retrieval_date=source_data.get("retrieval_date"),
        source_file_sha256=source_data.get("source_file_sha256"),
        metadata_values=source_data.get("metadata_values", {}),
        created_by_user_id=created_by_user_id,
    )
    session.add(source)
    session.flush()
    return source, True


def material_evidence_fingerprint(material_id: UUID, evidence_data: dict[str, Any]) -> str:
    stable_data = {
        "material_id": str(material_id),
        "source_record_id": str(evidence_data.get("source_record_id") or ""),
        "property_key": evidence_data.get("property_key"),
        "property_name": evidence_data.get("property_name"),
        "raw_value": evidence_data.get("raw_value"),
        "raw_unit": evidence_data.get("raw_unit"),
        "source_location": evidence_data.get("source_location"),
        "conditions": evidence_data.get("conditions") or {},
        "measurement_method": evidence_data.get("measurement_method"),
        "gas_composition": evidence_data.get("gas_composition"),
        "cycle_number": evidence_data.get("cycle_number"),
        "supporting_excerpt": evidence_data.get("supporting_excerpt"),
    }
    return hashlib.sha256(
        json.dumps(stable_data, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


def _evidence_key(evidence: MaterialPropertyEvidence) -> str:
    return evidence.property_key or canonical_property_key(evidence.property_name)


def _evidence_dimension(evidence: MaterialPropertyEvidence, dimension: str) -> Any:
    conditions = evidence.conditions if isinstance(evidence.conditions, dict) else {}
    if dimension == "temperature":
        value = evidence.measurement_temperature_value
        unit = evidence.measurement_temperature_unit
        if value is not None and unit:
            converted = normalize_material_value(
                "measurement_temperature", str(value), unit, None, "degC"
            )
            if converted["conversion_validation_status"] == "validated":
                return (round(float(converted["normalized_value"]), 8), "degc")
            return (round(float(value), 8), _unit_token(unit))
        value = conditions.get("measurement_temperature", conditions.get("temperature"))
    elif dimension == "pressure":
        value = evidence.measurement_pressure_value
        unit = evidence.measurement_pressure_unit
        if value is not None and unit:
            converted = normalize_material_value(
                "measurement_pressure", str(value), unit, None, "Pa"
            )
            if converted["conversion_validation_status"] == "validated":
                return (
                    round(float(converted["normalized_value"]), 8),
                    "pa",
                    _norm(evidence.pressure_basis),
                )
            return (round(float(value), 8), _unit_token(unit), _norm(evidence.pressure_basis))
        value = conditions.get("measurement_pressure", conditions.get("pressure"))
    elif dimension == "gas_mixture_type":
        value = evidence.gas_mixture_type or conditions.get("gas_mixture_type") or conditions.get("measurement_type")
    elif dimension == "gas_composition":
        value = evidence.gas_composition or conditions.get("gas_composition") or conditions.get("feed_composition")
    elif dimension == "humidity":
        if evidence.humidity_value is not None and evidence.humidity_unit:
            return (round(float(evidence.humidity_value), 8), _unit_token(evidence.humidity_unit))
        value = conditions.get("humidity")
    elif dimension == "operating_mode":
        value = evidence.operating_mode or conditions.get("operating_mode") or conditions.get("process_mode")
    elif dimension == "cycle_number":
        value = evidence.cycle_number
        if value is None:
            value = conditions.get("cycle_number")
    elif dimension == "concentration_basis":
        value = evidence.concentration_basis
        if value is None:
            value = conditions.get("concentration_basis")
    else:
        value = conditions.get(dimension)
    if isinstance(value, dict):
        number = value.get("normalized_value", value.get("value"))
        unit = value.get("normalized_unit", value.get("unit"))
        if number is not None:
            return (round(float(number), 8), _unit_token(str(unit or "")))
    if isinstance(value, list):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return _norm(value) if isinstance(value, str) else value


def compare_evidence_records(
    evidence: list[MaterialPropertyEvidence],
    property_key: str,
) -> dict[str, Any]:
    if len(evidence) < 2:
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "property_key": property_key,
            "reasons": ["At least two evidence records are required for comparison."],
            "evidence": [],
        }
    if any(_evidence_key(item) != property_key for item in evidence):
        return {
            "status": "NOT_COMPARABLE",
            "property_key": property_key,
            "reasons": ["Evidence records do not describe the same canonical property."],
            "evidence": [{"id": str(item.id), "property_key": _evidence_key(item)} for item in evidence],
        }
    if any(item.lifecycle_status != "ACCEPTED" for item in evidence):
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "property_key": property_key,
            "reasons": ["Only explicitly accepted evidence can be compared."],
            "evidence": [{"id": str(item.id), "lifecycle_status": item.lifecycle_status} for item in evidence],
        }
    if any(
        item.normalized_value is None
        or item.normalized_unit is None
        or item.conversion_validation_status != "validated"
        for item in evidence
    ):
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "property_key": property_key,
            "reasons": ["A validated normalized value and canonical unit are required for each record."],
            "evidence": [{"id": str(item.id)} for item in evidence],
        }
    units = {_unit_token(item.normalized_unit) for item in evidence}
    if len(units) != 1:
        return {
            "status": "NOT_COMPARABLE",
            "property_key": property_key,
            "reasons": ["Canonical units differ; no supported conversion is available for this comparison."],
            "evidence": [{"id": str(item.id), "unit": item.normalized_unit} for item in evidence],
        }
    dimensions_by_property = {
        "solvent_concentration_wt_percent": ["concentration_basis"],
        "co2_working_capacity": [
            "temperature",
            "pressure",
            "gas_composition",
            "operating_mode",
            "cycle_number",
        ],
        "cyclic_capacity_retention": ["temperature", "pressure", "operating_mode", "cycle_number"],
        "co2_permeance": [
            "gas_mixture_type",
            "gas_composition",
            "temperature",
            "pressure",
            "humidity",
        ],
        "co2_n2_selectivity": [
            "gas_mixture_type",
            "gas_composition",
            "temperature",
            "pressure",
            "humidity",
        ],
        "cyclic_co2_carrying_capacity": [
            "temperature",
            "pressure",
            "cycle_number",
        ],
        "cyclic_carbonation_conversion": [
            "temperature",
            "pressure",
            "cycle_number",
        ],
    }
    dimensions = dimensions_by_property.get(property_key)
    if dimensions is None:
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "property_key": property_key,
            "reasons": ["No explicit family/property comparability rule is registered."],
            "evidence": [{"id": str(item.id)} for item in evidence],
        }
    mismatch_reasons = []
    missing_reasons = []
    for dimension in dimensions:
        values = [_evidence_dimension(item, dimension) for item in evidence]
        if any(value is None or value == "" for value in values):
            missing_reasons.append(f"Required comparability condition '{dimension}' is missing.")
        elif len({json.dumps(value, sort_keys=True, default=str) for value in values}) > 1:
            mismatch_reasons.append(f"Evidence differs in {dimension}; normalized units alone do not make it comparable.")
    if mismatch_reasons:
        status_value = "NOT_COMPARABLE"
        reasons = mismatch_reasons
    elif missing_reasons:
        status_value = "INSUFFICIENT_EVIDENCE"
        reasons = missing_reasons
    elif len({item.measurement_method for item in evidence}) > 1 or any(
        not item.measurement_method for item in evidence
    ):
        status_value = "CONDITIONALLY_COMPARABLE"
        reasons = [
            "Conditions and units match, but measurement methods are missing or differ; direct comparison requires reviewer qualification."
        ]
    else:
        status_value = "COMPARABLE"
        reasons = ["Accepted evidence has matching property units and required measurement conditions."]
    return {
        "status": status_value,
        "property_key": property_key,
        "reasons": reasons,
        "evidence": [
            {
                "id": str(item.id),
                "material_id": str(item.material_id),
                "raw_value": item.raw_value,
                "raw_unit": item.raw_unit,
                "normalized_value": item.normalized_value,
                "normalized_unit": item.normalized_unit,
                "conditions": item.conditions,
                "measurement_temperature": {
                    "value": item.measurement_temperature_value,
                    "unit": item.measurement_temperature_unit,
                },
                "measurement_pressure": {
                    "value": item.measurement_pressure_value,
                    "unit": item.measurement_pressure_unit,
                    "basis": item.pressure_basis,
                },
                "gas_mixture_type": item.gas_mixture_type,
                "gas_composition": item.gas_composition,
                "humidity": {"value": item.humidity_value, "unit": item.humidity_unit},
                "operating_mode": item.operating_mode,
                "cycle_number": item.cycle_number,
                "uncertainty": item.uncertainty,
                "source_record_id": str(item.source_record_id) if item.source_record_id else None,
                "source_location": item.source_location,
            }
            for item in evidence
        ],
    }


def material_qualification(
    session: Session,
    material: MaterialRecord,
    family: str,
    mode: str | None,
) -> dict[str, Any]:
    rows = list(
        session.scalars(
            select(MaterialPropertyEvidence).where(MaterialPropertyEvidence.material_id == material.id)
        )
    )
    accepted = [item for item in rows if item.lifecycle_status == "ACCEPTED"]
    keys = {_evidence_key(item) for item in accepted}
    template = PROPERTY_TEMPLATES.get(family, {})
    required = list(template.get("required", []))
    if family == "adsorption":
        required = [key for key in required if key != "operating_mode"]
        required.extend(template.get("modes", {}).get(mode or "", []))
        if any(item.operating_mode == mode for item in accepted):
            keys.add("operating_mode")
    missing = [key for key in dict.fromkeys(required) if key not in keys]
    normalized_required = set(template.get("model_required", []))
    if family == "adsorption":
        normalized_required.update({"co2_working_capacity", "cyclic_capacity_retention"})
    unvalidated = [
        _evidence_key(item)
        for item in accepted
        if _evidence_key(item) in normalized_required
        and (item.normalized_value is None or item.conversion_validation_status != "validated")
    ]
    conflicts = []
    condition_mismatches = []
    for property_key in sorted(keys):
        same_property = [item for item in accepted if _evidence_key(item) == property_key]
        if len(same_property) < 2:
            continue
        comparison = compare_evidence_records(same_property, property_key)
        if comparison["status"] != "COMPARABLE":
            condition_mismatches.append(
                {
                    "property_key": property_key,
                    "status": comparison["status"],
                    "evidence_ids": [str(item.id) for item in same_property],
                    "reasons": comparison["reasons"],
                }
            )
        else:
            values = [float(item.normalized_value) for item in same_property if item.normalized_value is not None]
            uncertainty_limits = []
            for item in same_property:
                details = item.uncertainty if isinstance(item.uncertainty, dict) else {}
                uncertainty = details.get("absolute", details.get("plus_minus", details.get("value")))
                try:
                    uncertainty_limits.append(abs(float(uncertainty)))
                except (TypeError, ValueError):
                    uncertainty_limits.append(0.0)
            tolerance = max(uncertainty_limits, default=0.0)
            if values and max(values) - min(values) > tolerance:
                conflicts.append(
                    {
                        "property_key": property_key,
                        "status": "CONFLICTED",
                        "evidence_ids": [str(item.id) for item in same_property],
                        "reason": "Accepted comparable evidence reports differing values; no favorable value is selected.",
                    }
                )
    if conflicts:
        qualification_status = "CONFLICTED"
    elif condition_mismatches:
        qualification_status = "CONDITION_MISMATCH"
    elif not missing and not unvalidated:
        qualification_status = "QUALIFIED"
    elif any(item.lifecycle_status in {"DISCOVERED", "EXTRACTED", "NEEDS_REVIEW"} for item in rows):
        qualification_status = "AWAITING_REVIEW"
    else:
        qualification_status = "INCOMPLETE"
    return {
        "status": qualification_status,
        "family": family,
        "mode": mode,
        "required_properties": list(dict.fromkeys(required)),
        "available_accepted_properties": sorted(keys),
        "missing_properties": missing,
        "unvalidated_numeric_properties": sorted(set(unvalidated)),
        "conflicts": conflicts,
        "condition_mismatches": condition_mismatches,
        "evidence_counts": {
            "total": len(rows),
            "accepted": len(accepted),
            "awaiting_review": sum(
                item.lifecycle_status in {"DISCOVERED", "EXTRACTED", "NEEDS_REVIEW"} for item in rows
            ),
            "rejected": sum(item.lifecycle_status == "REJECTED" for item in rows),
            "superseded": sum(item.lifecycle_status == "SUPERSEDED" for item in rows),
        },
    }


def technology_family(name: str) -> tuple[str, str, str | None]:
    text = _norm(name)
    if "calcium" in text or "looping" in text:
        return "calcium_looping", "major_integration", "CAL-LOOP-IECM-2017-1"
    if "membrane" in text:
        return "membrane", "membrane", "MEM-COMPONENT-1"
    if "physical absorption" in text:
        return "physical_absorption", "physical_absorption", "PHYS-ABSORPTION-1"
    if "temperature swing" in text or re.search(r"\btsa\b", text):
        return "adsorption", "tsa", "TSA-CONFIG-1"
    if "vacuum swing" in text or re.search(r"\bvsa\b", text):
        return "adsorption", "vsa", "VSA-IECM-2017-1"
    if "pressure swing" in text or re.search(r"\bpsa\b", text) or "adsorption" in text or "sorbent" in text:
        return "adsorption", "psa", "PSA-IECM-2017-1"
    if "amine" in text or "chemical absorption" in text or "mea" in text:
        return "chemical_absorption", "chemical_absorption", "MEA-IECM-2019-1"
    if "oxy" in text or "pre combustion" in text:
        return "major_modification", "unsupported", None
    return "unknown", "unknown", None


def _model_entry(model_id: str | None) -> dict[str, Any] | None:
    return next((model for model in model_registry() if model["model_id"] == model_id), None)


def _properties_from_reference(record: EngineeringReferenceRecord) -> list[dict[str, Any]]:
    return [
        {"label": str(label).strip(), "value": str(value), "unit": None}
        for label, value in zip(record.column_names, record.raw_values)
        if label and value is not None and str(value).strip()
    ]


def _reference_material_name(record: EngineeringReferenceRecord) -> str:
    for label, value in zip(record.column_names, record.raw_values):
        if value is not None and _norm(label) in {"solvent system", "solvent", "material", "material name"}:
            return str(value).strip()
    return ""


def classify_material_family(
    name: str,
    *,
    description: str | None = None,
    properties: list[dict[str, Any]] | None = None,
    source_reference: str | None = None,
) -> str:
    explicit_tokens: list[str] = []
    if isinstance(properties, list):
        for prop in properties:
            if not isinstance(prop, dict):
                continue
            label = _norm(str(prop.get("label") or prop.get("property_name") or ""))
            value = str(prop.get("value") or prop.get("raw_value") or "").strip()
            if not value:
                continue
            if label in {"material family", "family", "material type", "category", "type", "technology"}:
                explicit_tokens.append(value)
    text = _norm(" ".join(filter(None, [*explicit_tokens, name, description or "", source_reference or ""])))
    if not text:
        return "unclassified"
    if any(
        token in text
        for token in (
            "zeolite",
            "zif",
            "mof",
            "calf 20",
            "calf20",
            "hkust",
            "uio",
            "mil ",
            "pei",
            "bpei",
            "sba 15",
            "sba15",
            "silica",
            "activated carbon",
            "solid amine",
            "solid sorbent",
            "impregnated",
            "adsorbent",
            "sorbent",
        )
    ):
        return "adsorbent"
    if "selexol" in text or "rectisol" in text or "physical absorption" in text:
        return "physical_absorption"
    if any(token in text for token in ("mea", "dea", "mdea", "pz", "piperazine", "cesar", "chemical absorption", "aqueous solvent", "aqueous amine", "amine")):
        return "chemical_absorption"
    if any(token in text for token in ("membrane", "polymer", "facilitated transport", "hollow fiber")):
        return "membrane"
    if any(token in text for token in ("limestone", "cao", "calcium", "dolomite")):
        return "calcium_looping"
    return "unclassified"


def _family_from_name(name: str) -> str:
    return classify_material_family(name)


def _model_mode_support(candidate_name: str, mode: str) -> bool:
    normalized = _norm(candidate_name)
    return mode in {"psa", "vsa"} and any(_norm(material) in normalized for material in MODEL_MATERIALS)


def _gate(name: str, status: str, reason: str, critical: bool = True) -> dict[str, Any]:
    return {"constraint": name, "status": status, "critical": critical, "reason": reason}


def _numeric(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(str(value).replace(",", "").split()[0])
    except (ValueError, TypeError, IndexError):
        return None


def _project_measurement(
    project_conditions: dict[str, Any],
    aliases: tuple[str, ...],
) -> tuple[float | None, str | None]:
    condition_data = project_conditions.get("conditions", {})
    operating = condition_data.get("operating", {}) if isinstance(condition_data, dict) else {}
    if isinstance(operating, dict):
        for alias in aliases:
            item = operating.get(alias)
            if isinstance(item, dict):
                value = _numeric(item.get("normalized_value"))
                unit = item.get("normalized_unit")
                if value is None:
                    value, unit = _numeric(item.get("value")), item.get("unit")
                if value is not None:
                    return value, str(unit or "")
    components = condition_data.get("components", []) if isinstance(condition_data, dict) else []
    for component in components if isinstance(components, list) else []:
        if _norm(component.get("component_code")) not in {_norm(alias) for alias in aliases}:
            continue
        value = _numeric(component.get("normalized_value"))
        unit = component.get("normalized_unit")
        if value is None:
            value, unit = _numeric(component.get("value")), component.get("unit")
        if value is not None:
            return value, str(unit or "")
    return None, None


def _to_expected_unit(value: float, source_unit: str | None, expected_unit: str) -> float | None:
    if str(source_unit or "").strip().casefold() in {"mol%", "mole%", "vol%", "volume%"} and _norm(expected_unit) == "fraction":
        return value / 100.0
    source = _norm(source_unit)
    expected = _norm(expected_unit)
    if not source or source == expected:
        return value
    conversions = {
        ("k", "degc"): lambda v: v - 273.15,
        ("k", "c"): lambda v: v - 273.15,
        ("degc", "k"): lambda v: v + 273.15,
        ("c", "k"): lambda v: v + 273.15,
        ("pa", "bar"): lambda v: v / 100000.0,
        ("kpa", "bar"): lambda v: v / 100.0,
        ("mpa", "bar"): lambda v: v * 10.0,
        ("bar", "pa"): lambda v: v * 100000.0,
        ("bar", "kpa"): lambda v: v * 100.0,
        ("molpercent", "fraction"): lambda v: v / 100.0,
        ("%", "fraction"): lambda v: v / 100.0,
    }
    convert = conversions.get((source, expected))
    return convert(value) if convert else None


def _range_for(validity: dict[str, Any], family: str) -> tuple[float | None, float | None, str | None]:
    keys = {
        "temperature": ("temperature_c", "temperature", "operating_temperature", "feed_temperature_c"),
        "pressure": ("pressure_bar", "pressure", "operating_pressure", "total_pressure_bar"),
    }[family]
    for key in keys:
        item = validity.get(key)
        if isinstance(item, dict):
            low = _numeric(item.get("minimum", item.get("min", item.get("lower"))))
            high = _numeric(item.get("maximum", item.get("max", item.get("upper"))))
            unit = item.get("unit") or ("degC" if "c" in key else "bar" if "bar" in key else "")
            if low is not None or high is not None:
                return low, high, str(unit)
    bound_keys = {
        "temperature": (
            ("temperature_min_c", "min_temperature_c", "minimum_temperature_c"),
            ("temperature_max_c", "max_temperature_c", "maximum_temperature_c"),
            "degC",
        ),
        "pressure": (
            ("pressure_min_bar", "min_pressure_bar", "minimum_pressure_bar"),
            ("pressure_max_bar", "max_pressure_bar", "maximum_pressure_bar"),
            "bar",
        ),
    }[family]
    low = next((_numeric(validity[key]) for key in bound_keys[0] if key in validity), None)
    high = next((_numeric(validity[key]) for key in bound_keys[1] if key in validity), None)
    return (low, high, bound_keys[2]) if low is not None or high is not None else (None, None, None)


def _range_gate(
    candidate: dict[str, Any],
    project_conditions: dict[str, Any],
    family: str,
) -> dict[str, Any]:
    validity = candidate.get("validity_conditions") or {}
    low, high, expected_unit = _range_for(validity, family)
    name = "operating_temperature" if family == "temperature" else "operating_pressure"
    if low is None and high is None:
        return _gate(name, "UNKNOWN", f"No documented candidate {family} operating range is available.")
    aliases = ("operating_temperature", "temperature", "gas_temperature") if family == "temperature" else ("total_pressure", "gas_pressure", "pressure")
    value, unit = _project_measurement(project_conditions, aliases)
    comparable = _to_expected_unit(value, unit, expected_unit or "") if value is not None else None
    if comparable is None:
        return _gate(name, "UNKNOWN", f"The project {family} condition is missing or its unit cannot be compared with the candidate's stated range.")
    if (low is not None and comparable < low) or (high is not None and comparable > high):
        return _gate(name, "FAIL", f"Project {family} {comparable:g} {expected_unit} is outside the documented candidate range [{low}, {high}] {expected_unit}.")
    return _gate(name, "PASS", f"Project {family} {comparable:g} {expected_unit} is within the documented candidate range.")


def _gas_compatibility_gate(
    candidate: dict[str, Any],
    project_conditions: dict[str, Any],
) -> dict[str, Any]:
    validity = candidate.get("validity_conditions") or {}
    component_limits = {
        "co2": ("co2", "co2_mole_fraction"),
        "so2": ("so2", "sox"),
        "nox": ("nox",),
        "h2o": ("h2o", "water"),
    }
    checked: list[str] = []
    for component, aliases in component_limits.items():
        value, unit = _project_measurement(project_conditions, aliases)
        if component == "h2o" and value is None:
            value, unit = _project_measurement(project_conditions, ("relative_humidity", "humidity"))
        for bound in ("min", "max"):
            for suffix in ("fraction", "mole_fraction", "ppm", "mol_percent", "mol_percent"):
                key = f"{bound}_{component}_{suffix}"
                if key not in validity:
                    continue
                limit = _numeric(validity[key])
                if limit is None:
                    continue
                expected_unit = "ppm" if suffix == "ppm" else "fraction" if suffix in {"fraction", "mole_fraction"} else "mol%"
                actual = value
                normalized_source = _norm(unit)
                if actual is not None and expected_unit == "ppm":
                    if normalized_source in {"fraction", "molmol"}:
                        actual *= 1_000_000.0
                    elif normalized_source in {"molpercent", "percent"}:
                        actual *= 10_000.0
                    elif normalized_source not in {"ppm", ""}:
                        actual = None
                else:
                    actual = _to_expected_unit(actual, unit, expected_unit) if actual is not None else None
                if actual is None:
                    return _gate(
                        "gas_composition_compatibility",
                        "UNKNOWN",
                        f"Candidate validity states {key}={limit:g} {expected_unit}, but the corresponding project gas condition is missing or not unit-comparable.",
                    )
                failed = actual < limit if bound == "min" else actual > limit
                checked.append(key)
                if failed:
                    return _gate(
                        "gas_composition_compatibility",
                        "FAIL",
                        f"Project {component.upper()} condition {actual:g} {expected_unit} violates the documented {key}={limit:g} {expected_unit} limit.",
                    )
    if checked:
        return _gate("gas_composition_compatibility", "PASS", f"Project gas composition satisfies documented limits: {', '.join(checked)}.")
    return _gate(
        "gas_composition_compatibility",
        "UNKNOWN",
        "No source-supported candidate limits for CO2, moisture, or contaminants are available.",
    )


def _condition_measurement(
    conditions: dict[str, Any],
    aliases: tuple[str, ...],
    default_unit: str,
) -> tuple[float | None, str | None]:
    for key, item in conditions.items():
        if _norm(key) not in {_norm(alias) for alias in aliases}:
            continue
        if isinstance(item, dict):
            value = _numeric(item.get("normalized_value"))
            unit = item.get("normalized_unit")
            if value is None:
                value, unit = _numeric(item.get("value")), item.get("unit")
        else:
            value, unit = _numeric(item), None
        if value is not None:
            return value, str(unit or default_unit)
    return None, None


def membrane_measurement_conditions_gate(
    candidate: dict[str, Any],
    project_conditions: dict[str, Any],
) -> dict[str, Any]:
    aliases_by_property = {
        "co2 permeance": {"co2 permeance", "co2 permeability", "co2 permeance gpu"},
        "co2 n2 selectivity": ALIASES["co2_n2_selectivity"],
    }
    relevant = []
    for item in candidate.get("source_properties", []):
        if any(
            _norm(item.get("label")) in {_norm(alias) for alias in aliases}
            for aliases in aliases_by_property.values()
        ):
            relevant.append(item)
    if len(relevant) < 2:
        return _gate(
            "measurement_conditions",
            "UNKNOWN",
            "Reviewed CO2 permeance and CO2/N2 selectivity evidence with compatible measurement conditions is required.",
        )
    gas_measurement_types = {
        item.get("gas_mixture_type")
        or (item.get("conditions") or {}).get("gas_mixture_type")
        for item in relevant
    }
    if gas_measurement_types != {"mixed_gas"}:
        return _gate(
            "measurement_conditions",
            "UNKNOWN",
            "Mixed-gas CO2 permeance and selectivity evidence is required for a flue-gas material-specific run; pure-gas results are not treated as equivalent.",
        )

    project_temperature, project_temperature_unit = _project_measurement(
        project_conditions, ("operating_temperature", "temperature", "gas_temperature")
    )
    project_pressure, project_pressure_unit = _project_measurement(
        project_conditions, ("total_pressure", "gas_pressure", "pressure")
    )
    if project_temperature is None or project_pressure is None:
        return _gate(
            "measurement_conditions",
            "UNKNOWN",
            "Project temperature and pressure are required to establish membrane-property applicability.",
        )

    expected_conditions = (
        (
            "temperature",
            ("temperature", "temperature_c", "operating_temperature", "measurement_temperature"),
            project_temperature,
            project_temperature_unit,
            "degC",
        ),
        (
            "pressure",
            ("pressure", "pressure_bar", "feed_pressure", "total_pressure", "measurement_pressure"),
            project_pressure,
            project_pressure_unit,
            "bar",
        ),
    )
    for prop in relevant:
        conditions = prop.get("conditions")
        if not isinstance(conditions, dict):
            return _gate(
                "measurement_conditions",
                "UNKNOWN",
                f"Measurement conditions are missing for source property '{prop.get('label')}'.",
            )
        for condition_name, aliases, project_value, project_unit, expected_unit in expected_conditions:
            source_value, source_unit = _condition_measurement(
                conditions, aliases, expected_unit
            )
            source_value = (
                _to_expected_unit(source_value, source_unit, expected_unit)
                if source_value is not None
                else None
            )
            project_value = _to_expected_unit(
                project_value, project_unit, expected_unit
            )
            if source_value is None or project_value is None:
                return _gate(
                    "measurement_conditions",
                    "UNKNOWN",
                    f"Source and project {condition_name} conditions cannot be compared for '{prop.get('label')}'.",
                )
            if abs(source_value - project_value) > max(1e-6, abs(project_value) * 1e-4):
                return _gate(
                    "measurement_conditions",
                    "FAIL",
                    f"'{prop.get('label')}' was measured at {source_value:g} {expected_unit}, which does not match the project {condition_name} of {project_value:g} {expected_unit}.",
                )
    return _gate(
        "measurement_conditions",
        "PASS",
        "Reviewed membrane transport properties were measured at the project's temperature and pressure.",
    )


def _project_conditions(scenario: ProcessScenario, technology: CaptureTechnologyRegistry) -> dict[str, Any]:
    snapshot = scenario.input_snapshot if isinstance(scenario.input_snapshot, dict) else {}
    stream = snapshot.get("gas_stream") if scenario.gas_stream_id else None
    if not isinstance(stream, dict):
        return {
            "source": "project_basis_missing",
            "basis": "project",
            "conditions": {},
            "missing": ["Project-specific measured gas-stream conditions; reference-case inputs are not treated as plant data."],
        }
    components = stream.get("components") if isinstance(stream.get("components"), list) else []
    conditions = stream.get("conditions") if isinstance(stream.get("conditions"), dict) else {}
    return {
        "source": "project_gas_stream",
        "basis": "project",
        "conditions": {
            "components": components,
            "operating": conditions,
            "composition_basis": stream.get("composition_basis"),
        },
        "missing": [],
    }


def physical_absorption_screen(project_conditions: dict[str, Any]) -> dict[str, Any]:
    if project_conditions.get("source") != "project_gas_stream":
        return {
            "status": "inputs_missing",
            "feed_pressure": None,
            "co2_partial_pressure": None,
            "reason": "Project gas pressure and CO2 partial pressure are unavailable; literature-case conditions are not substituted.",
            "process_model_status": "unsupported",
        }
    feed_pressure, pressure_unit = _project_measurement(
        project_conditions, ("total_pressure", "gas_pressure", "pressure")
    )
    partial_pressure, partial_unit = _project_measurement(
        project_conditions, ("co2_partial_pressure",)
    )
    source = "project_measured"
    if partial_pressure is None and feed_pressure is not None:
        co2_fraction, co2_unit = _project_measurement(project_conditions, ("co2",))
        if co2_fraction is not None:
            co2_fraction = _to_expected_unit(co2_fraction, co2_unit, "fraction")
            if co2_fraction is not None:
                partial_pressure = feed_pressure * co2_fraction
                partial_unit = pressure_unit
                source = "calculated_from_project_co2_fraction_and_total_pressure"
    if feed_pressure is None or partial_pressure is None:
        return {
            "status": "inputs_missing",
            "feed_pressure": {"value": feed_pressure, "unit": pressure_unit} if feed_pressure is not None else None,
            "co2_partial_pressure": {"value": partial_pressure, "unit": partial_unit} if partial_pressure is not None else None,
            "reason": "Both total pressure and CO2 partial pressure (measured or calculable from project composition) are required for pressure-dependent physical-solvent screening.",
            "process_model_status": "unsupported",
        }
    return {
        "status": "thermodynamic_inputs_available",
        "feed_pressure": {"value": feed_pressure, "unit": pressure_unit},
        "co2_partial_pressure": {"value": partial_pressure, "unit": partial_unit},
        "partial_pressure_source": source,
        "reason": "Pressure inputs are available, but no validated solvent equilibrium/process model or source-supported competitiveness threshold is registered. No feasibility or ranking claim is made.",
        "process_model_status": "unsupported",
    }


def _reference_candidates(session: Session, family: str) -> list[dict[str, Any]]:
    records = list(
        session.scalars(
            select(EngineeringReferenceRecord)
            .where(
                EngineeringReferenceRecord.is_current.is_(True),
                EngineeringReferenceRecord.source_filename == "Technology_Reference_Data-v2.xlsx",
                EngineeringReferenceRecord.worksheet_name == "Solvent_Properties",
            )
            .order_by(EngineeringReferenceRecord.source_row_number)
        )
    )
    candidates = []
    for record in records:
        name = _reference_material_name(record)
        if not name:
            continue
        candidate_family = _family_from_name(name)
        if candidate_family != family:
            continue
        source_url = None
        source_note = None
        for label, value in zip(record.column_names, record.raw_values):
            normalized_header = _norm(label)
            if value is not None and ("url" in normalized_header or "doi" in normalized_header):
                source_url = str(value) if "url" in normalized_header else source_url
            if value is not None and ("reference" in normalized_header or "citation" in normalized_header):
                source_note = str(value)
        candidates.append(
            {
                "candidate_id": f"reference:{record.id}",
                "material_id": None,
                "name": name,
                "material_family": candidate_family,
                "source_type": "engineering_reference_workbook",
                "source_reference": source_note or f"{record.source_filename} / {record.worksheet_name} / row {record.source_row_number}",
                "source_id": str(record.id),
                "source_title": record.source_filename,
                "source_url": source_url,
                "review_status": record.review_status,
                "evidence_category": "unverified_or_incomplete",
                "properties": _properties_from_reference(record),
                "source_properties": (
                    [
                        {**item, "conditions": {}}
                        for item in _properties_from_reference(record)
                    ]
                    if record.review_status in {"verified", "partially_verified"}
                    else []
                ),
                "source_property_names": (
                    [item["label"] for item in _properties_from_reference(record)]
                    if record.review_status in {"verified", "partially_verified"}
                    else []
                ),
                "validity_conditions": {},
                "warnings": ["Workbook reference record is unreviewed or not independently validated; missing conditions and source citations are not inferred."],
            }
        )
    return candidates


def _model_candidates(mode: str) -> list[dict[str, Any]]:
    if mode not in {"psa", "vsa"}:
        return []
    source = SOURCES["IECM-PSA-2017"]
    return [
        {
            "candidate_id": f"model-material:{name}",
            "material_id": None,
            "name": name,
            "material_family": "adsorbent",
            "source_type": "official_model_regression",
            "source_reference": "IECM solid-sorbent model coefficient set",
            "source_id": "PSA-ZIF78-COEFF-2017" if name == "ZIF-78" else "IECM-PSA-2017",
            "source_title": source["title"],
            "source_url": source["official_url"],
            "review_status": "unreviewed",
            "evidence_category": "official_technical_model_results",
            "properties": [
                {"label": "Model coefficient set", "value": "Available in source-backed IECM PSA regression", "unit": None}
            ],
            "source_properties": [],
            "validity_conditions": {"process_modes": ["psa", "vsa"], "calibration_domain": "Not fully specified in inspected documentation"},
            "warnings": ["This model-calibration identity is not independently measured material performance. It remains unreviewed and does not establish working capacity, selectivity, cyclic stability, or product qualification."],
        }
        for name in ("ZIF-78", "Zeolite 5A", "SU-MAC")
    ]


def build_candidates(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario,
    technology: CaptureTechnologyRegistry,
) -> dict[str, Any]:
    family, mode, model_id = technology_family(mode_from_scenario(session, scenario, technology))
    basis = build_project_engineering_basis(session, project_id, owner_id)
    conditions = _project_conditions(scenario, technology)
    records = list(
        session.scalars(
            select(MaterialRecord).where(
                MaterialRecord.project_id == project_id,
                MaterialRecord.owner_id == owner_id,
            ).order_by(MaterialRecord.name, MaterialRecord.id)
        )
    )
    candidates: list[dict[str, Any]] = []
    for material in records:
        material_evidence = list(
            session.scalars(
                select(MaterialPropertyEvidence).where(
                    MaterialPropertyEvidence.material_id == material.id
                )
            )
        )
        reviewed_evidence = [
            row for row in material_evidence if row.lifecycle_status == "ACCEPTED"
        ]
        verified_modes = sorted({
            row.applicable_technology
            for row in reviewed_evidence
            if row.applicable_technology
        })
        validity_ranges = [
            row.validity_range for row in material_evidence
            if row.validity_range
        ]
        validity = (
            validity_ranges[0]
            if validity_ranges and all(item == validity_ranges[0] for item in validity_ranges)
            else {}
        )
        material_properties = [
            {"label": item.get("label"), "value": item.get("value"), "unit": item.get("unit")}
            for item in material.properties
        ]
        existing_labels = {_norm(item.get("label")) for item in material_properties}
        material_properties.extend(
            {
                "label": row.property_name,
                "value": row.raw_value,
                "unit": row.raw_unit,
            }
            for row in material_evidence
            if _norm(row.property_name) not in existing_labels
        )
        candidates.append(
            {
                "candidate_id": str(material.id),
                "material_id": str(material.id),
                "name": material.name,
                "material_family": material.material_family or "unclassified",
                "supported_technologies": material.supported_technologies or [],
                "verified_technologies": verified_modes,
                "source_property_names": [
                    row.property_name for row in reviewed_evidence
                ],
                "source_property_keys": [_evidence_key(row) for row in reviewed_evidence],
                "source_properties": [
                    {
                        "label": row.property_name,
                        "property_key": _evidence_key(row),
                        "raw_value": row.raw_value,
                        "raw_unit": row.raw_unit,
                        "normalized_value": row.normalized_value,
                        "normalized_unit": row.normalized_unit,
                        "value": row.normalized_value if row.normalized_value is not None else row.raw_value,
                        "unit": row.normalized_unit or row.raw_unit,
                        "conversion_validation_status": row.conversion_validation_status,
                        "conditions": {
                            **(row.conditions if isinstance(row.conditions, dict) else {}),
                            "measurement_temperature": {
                                "value": row.measurement_temperature_value,
                                "unit": row.measurement_temperature_unit,
                            } if row.measurement_temperature_value is not None else None,
                            "measurement_pressure": {
                                "value": row.measurement_pressure_value,
                                "unit": row.measurement_pressure_unit,
                                "basis": row.pressure_basis,
                            } if row.measurement_pressure_value is not None else None,
                            "gas_mixture_type": row.gas_mixture_type,
                            "gas_composition": row.gas_composition,
                            "humidity": {
                                "value": row.humidity_value,
                                "unit": row.humidity_unit,
                            } if row.humidity_value is not None else None,
                        },
                        "measurement_method": row.measurement_method,
                        "measurement_temperature": {
                            "value": row.measurement_temperature_value,
                            "unit": row.measurement_temperature_unit,
                        },
                        "measurement_pressure": {
                            "value": row.measurement_pressure_value,
                            "unit": row.measurement_pressure_unit,
                            "basis": row.pressure_basis,
                        },
                        "gas_mixture_type": row.gas_mixture_type,
                        "gas_composition": row.gas_composition,
                        "humidity": {"value": row.humidity_value, "unit": row.humidity_unit},
                        "operating_mode": row.operating_mode,
                        "cycle_number": row.cycle_number,
                        "uncertainty": row.uncertainty,
                        "source_record_id": str(row.source_record_id) if row.source_record_id else None,
                        "source_location": row.source_location,
                        "lifecycle_status": row.lifecycle_status,
                    }
                    for row in reviewed_evidence
                ],
                "source_type": "project_material_record",
                "source_reference": material.source_reference,
                "source_id": str(material.id),
                "source_title": material.source_filename,
                "source_url": material.source_reference,
                "review_status": (
                    "verified" if material_evidence and len(reviewed_evidence) == len(material_evidence)
                    else "partially_verified" if reviewed_evidence
                    else "unreviewed"
                ),
                "evidence_category": reviewed_evidence[0].evidence_category if reviewed_evidence else "project_record",
                "properties": material_properties,
                "validity_conditions": validity,
                "warnings": ["Project material properties are user-entered unless accompanied by reviewed source evidence."],
                "version": material.version,
                "material_qualification": material_qualification(
                    session, material, family, mode
                ),
            }
        )

    if family in {"chemical_absorption", "physical_absorption"}:
        candidates.extend(_reference_candidates(session, family))
    if family == "adsorption":
        candidates.extend(_model_candidates(mode))

    for candidate in candidates:
        candidate["assessment"] = assess_candidate(
            session, candidate, family, mode, conditions, model_id
        )

    ref_rows = [
        (candidate["candidate_id"], candidate.get("review_status"), candidate.get("properties"))
        for candidate in candidates
        if candidate["source_type"] == "engineering_reference_workbook"
    ]
    project_revision = [
        (
            candidate["candidate_id"],
            candidate.get("version"),
            candidate.get("material_family"),
            candidate.get("properties"),
            candidate.get("assessment", {}).get("evidence"),
        )
        for candidate in candidates
        if candidate["source_type"] == "project_material_record"
    ]
    reference_revision = hashlib.sha256(
        json.dumps(
            {
                "reference_rows": ref_rows,
                "project_materials": project_revision,
                "engineering_model_versions": [(item["model_id"], item["validation_status"]) for item in model_registry()],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    return {
        "project_id": str(project_id),
        "scenario_id": str(scenario.id),
        "technology": {"id": technology.code, "name": technology.name, "family": family, "mode": mode},
        "model": _model_entry(model_id),
        "project_conditions": conditions,
        "engineering_basis_revision": basis["revision"],
        "physical_absorption_screen": (
            physical_absorption_screen(conditions)
            if family == "physical_absorption"
            else None
        ),
        "candidates": candidates,
        "ranking": {"status": "NOT_RANKED", "recommended_candidate_id": None, "reason": "No family currently has multiple candidates with reviewed, comparable, condition-compatible performance evidence."},
        "reference_revision": reference_revision,
    }


def assess_candidate(
    session: Session,
    candidate: dict[str, Any],
    family: str,
    mode: str,
    project_conditions: dict[str, Any],
    model_id: str | None,
) -> dict[str, Any]:
    candidate_family = candidate["material_family"]
    properties = candidate.get("properties", [])
    property_names = {_norm(item.get("label")) for item in properties if item.get("label")}
    source_property_names = {
        _norm(item) for item in candidate.get("source_property_names", [])
    }
    gates: list[dict[str, Any]] = []

    matches_family = (
        candidate_family == family
        or (family == "adsorption" and candidate_family == "adsorbent")
    )
    gates.append(_gate(
        "technology_family",
        "PASS" if matches_family else ("FAIL" if candidate_family != "unclassified" else "UNKNOWN"),
        f"Candidate family '{candidate_family}' compared with selected family '{family}'.",
    ))
    if candidate.get("verified_technologies"):
        compatible = mode in candidate["verified_technologies"] or family in candidate["verified_technologies"]
        gates.append(_gate("process_mode", "PASS" if compatible else "FAIL", f"Reviewed evidence supports: {candidate['verified_technologies']}."))
    elif candidate["source_type"] == "official_model_regression" and _model_mode_support(candidate["name"], mode):
        gates.append(_gate("process_mode", "PASS", f"The named IECM regression is available for {mode.upper()} coefficient execution."))
    else:
        gates.append(_gate("process_mode", "UNKNOWN", "No material-specific process-mode applicability is documented."))

    if project_conditions["source"] != "project_gas_stream":
        gates.append(_gate("project_gas_conditions", "UNKNOWN", project_conditions["missing"][0]))
    else:
        gates.append(_gas_compatibility_gate(candidate, project_conditions))
    if family == "membrane":
        gates.append(
            membrane_measurement_conditions_gate(candidate, project_conditions)
        )

    gates.extend([
        _range_gate(candidate, project_conditions, "temperature"),
        _range_gate(candidate, project_conditions, "pressure"),
    ])

    qualification_requirements = material_property_templates(family, mode).get("required", [])
    if family == "adsorption":
        qualification_requirements = [
            item for item in qualification_requirements if item != "operating_mode"
        ] + material_property_templates(family, mode).get("mode_required", [])
    missing = []
    available = []
    for required_name in qualification_requirements:
        aliases = ALIASES.get(required_name, {required_name.replace("_", " ")})
        if (
            required_name in candidate.get("source_property_keys", [])
            or source_property_names.intersection({_norm(alias) for alias in aliases})
        ):
            available.append(required_name)
        else:
            missing.append(required_name)
    registry_model = _model_entry(model_id)
    registry_required = (
        registry_model.get("required_material_properties", [])
        if registry_model
        else []
    )
    required = list(
        dict.fromkeys(
            registry_required
            + material_property_templates(family, mode).get("model_required", [])
        )
    )
    model_missing = []
    model_available = []

    def source_property_matches(aliases: set[str]) -> list[dict[str, Any]]:
        normalized_aliases = {_norm(alias) for alias in aliases}
        return [
            item
            for item in candidate.get("source_properties", [])
            if _norm(item.get("label")) in normalized_aliases
            or item.get("property_key") in aliases
        ]

    for required_name in required:
        if required_name == "model_supported_adsorbent_identity":
            supported = _model_mode_support(candidate["name"], mode) and bool(
                source_property_matches({"model_supported_adsorbent_identity"})
            )
            (model_available if supported else model_missing).append(required_name)
        elif required_name == "solvent_concentration_wt_percent":
            concentration = source_property_matches(ALIASES.get(required_name, set()))
            usable = any(
                item.get("conversion_validation_status") == "validated"
                and _unit_token(item.get("unit")) == "wt"
                and item.get("normalized_value") is not None
                for item in concentration
            )
            (model_available if usable else model_missing).append(required_name)
        elif required_name in {"co2_permeance_gpu", "co2_permeance"}:
            permeances = source_property_matches(
                {"co2 permeance", "co2 permeability", "co2 permeance gpu"}
            )
            has_permeance = any(
                _unit_token(item.get("unit")) == "gpu"
                and item.get("conversion_validation_status") == "validated"
                and item.get("normalized_value") is not None
                for item in permeances
            )
            (model_available if has_permeance else model_missing).append(required_name)
        elif required_name == "co2_n2_selectivity":
            aliases = ALIASES["co2_n2_selectivity"]
            selectivity = source_property_matches(aliases)
            has_selectivity = any(
                item.get("normalized_value") is not None
                and item.get("conversion_validation_status") == "validated"
                for item in selectivity
            )
            (model_available if has_selectivity else model_missing).append(required_name)
        elif required_name in {
            "co2_working_capacity",
            "cyclic_capacity_retention",
            "cyclic_carbonation_conversion",
            "cyclic_co2_carrying_capacity",
            "sorbent_decay_rate",
            "limestone_purity",
        }:
            matches = source_property_matches(
                PROPERTY_KEY_ALIASES.get(required_name, {required_name.replace("_", " ")})
            )
            usable = any(
                item.get("normalized_value") is not None
                and item.get("conversion_validation_status") == "validated"
                for item in matches
            )
            (model_available if usable else model_missing).append(required_name)
        else:
            aliases = {_norm(alias) for alias in ALIASES.get(required_name, {required_name.replace("_", " ")})}
            found = required_name in candidate.get("source_property_keys", []) or bool(
                source_property_names.intersection(aliases)
            )
            (model_available if found else model_missing).append(required_name)

    model_ready = not model_missing and bool(required)
    material_qualification_result = candidate.get("material_qualification") or {}
    conflicted_keys = {
        item.get("property_key")
        for item in material_qualification_result.get("conflicts", [])
    }
    incompatible_keys = {
        item.get("property_key")
        for item in material_qualification_result.get("condition_mismatches", [])
    }
    relevant_model_keys = {
        "co2_permeance" if item == "co2_permeance_gpu" else item
        for item in required
    }
    if conflicted_keys.intersection(relevant_model_keys) or incompatible_keys.intersection(relevant_model_keys):
        model_ready = False
        model_missing.append("conflicted_or_incomparable_model_input_evidence")
    if family == "membrane":
        condition_gate = next(
            gate for gate in gates if gate["constraint"] == "measurement_conditions"
        )
        if condition_gate["status"] != "PASS":
            model_ready = False
            model_missing.append("compatible_membrane_measurement_conditions")
    registry_model = _model_entry(model_id)
    supported_model = bool(
        registry_model and registry_model.get("validation_status") != "unsupported"
    )
    if not supported_model:
        model_ready = False
    model_status = "blocked" if supported_model else "unsupported"
    model_reason = "Required source-supported material properties, units, or conditions are missing."
    if family == "adsorption" and model_ready:
        model_ready = True
        model_status = "preliminary"
        model_reason = "Named IECM regression coefficients can be executed, but other material properties and calibration domain remain unverified."
    elif family == "membrane":
        model_ready = supported_model and not model_missing
        model_status = "preliminary" if model_ready else "blocked"
        model_reason = "Requires actual source-supported CO2 permeance and CO2/N2 selectivity at compatible conditions."
    elif family == "chemical_absorption":
        model_ready = supported_model and not model_missing
        model_status = "preliminary" if model_ready else "blocked"
        model_reason = "The executable MEA regression needs material-specific concentration; lean/rich loading and degradation/corrosion evidence remain process or qualification inputs."
    elif family == "calcium_looping":
        model_ready = False
        model_status = "blocked"
        model_reason = "The registered balance does not propagate cyclic material capacity/deactivation into the calculation and retains incomplete calciner heat/oxygen balances; no material-specific readiness claim is supported."

    gates.append(_gate(
        "required_material_properties",
        "PASS" if model_ready else "UNKNOWN",
        model_reason if model_ready else f"Missing material properties, units, or conditions: {', '.join(model_missing or missing) or 'no usable reviewed material-specific model inputs'}."
    ))
    if material_qualification_result.get("conflicts") or material_qualification_result.get("condition_mismatches"):
        gates.append(
            _gate(
                "material_evidence_comparability",
                "UNKNOWN",
                "Conflicting or condition-incomparable accepted evidence exists; resolve the evidence history before using it as a model input.",
            )
        )
    critical_states = [item["status"] for item in gates if item["critical"]]
    eligibility = "FAIL" if "FAIL" in critical_states else ("ELIGIBLE" if all(state in {"PASS", "NOT_APPLICABLE"} for state in critical_states) else "UNKNOWN")
    if candidate.get("review_status") not in {"verified", "partially_verified"}:
        gates.append(_gate("evidence_quality", "UNKNOWN", f"Evidence review status is '{candidate.get('review_status')}' and cannot establish verified material evidence."))
        eligibility = "UNKNOWN" if eligibility != "FAIL" else "FAIL"
    if candidate["source_type"] == "official_model_regression":
        ranking_status = "NOT_RANKED"
        ranking_reason = "Model coefficients are not comparable experimental material-property measurements."
    else:
        ranking_status = "NOT_RANKED"
        ranking_reason = "Insufficient reviewed, condition-compatible measurements for a defensible technology-specific comparison."

    evidence = []
    if candidate.get("material_id"):
        evidence = [
            {
                "id": str(row.id),
                "property_name": row.property_name,
                "raw_value": row.raw_value,
                "raw_unit": row.raw_unit,
                "normalized_value": row.normalized_value,
                "normalized_unit": row.normalized_unit,
                "property_key": row.property_key,
                "conversion_validation_status": row.conversion_validation_status,
                "lifecycle_status": row.lifecycle_status,
                "source_record_id": str(row.source_record_id) if row.source_record_id else None,
                "conditions": row.conditions,
                "validity_range": row.validity_range,
                "evidence_category": row.evidence_category,
                "review_status": row.review_status,
                "reviewed_by_user_id": str(row.reviewed_by_user_id) if row.reviewed_by_user_id else None,
                "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
                "review_note": row.review_note,
                "source_title": row.source_title,
                "source_publisher": row.source_publisher,
                "source_authors": row.source_authors,
                "source_url": row.source_url,
                "source_doi": row.source_doi,
                "source_location": row.source_location,
                "data_classification": row.data_classification,
                "warnings": row.warnings,
            }
            for row in session.scalars(
                select(MaterialPropertyEvidence).where(
                    MaterialPropertyEvidence.material_id == UUID(candidate["material_id"])
                )
            )
        ]
    return {
        "eligibility": eligibility,
        "constraints": gates,
        "required_properties": required,
        "qualification_properties": qualification_requirements,
        "available_required_properties": available,
        "missing_required_properties": missing,
        "model_required_properties": required,
        "available_model_properties": model_available,
        "missing_model_properties": model_missing,
        "model_compatibility": {
            "model_id": model_id,
            "can_execute": model_ready,
            "validation_status": "unsupported" if model_id == "TSA-CONFIG-1" and not model_ready else model_status,
            "reason": model_reason,
        },
        "evidence_quality": candidate.get("evidence_category"),
        "ranking_status": ranking_status,
        "ranking_reason": ranking_reason,
        "score": None,
        "evidence": evidence,
    }


def basis_hash(scenario: ProcessScenario, technology: CaptureTechnologyRegistry, material: MaterialRecord | None) -> str:
    source = {
        "scenario_id": str(scenario.id),
        "scenario_input_snapshot": scenario.input_snapshot,
        "technology_id": technology.code,
        "technology_name": technology.name,
        "configuration_id": str(scenario.configuration_id) if scenario.configuration_id else None,
        "technology_code": scenario.technology_code,
        "material_id": str(material.id) if material else None,
        "material_version": material.version if material else None,
    }
    return hashlib.sha256(
        json.dumps(source, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str).encode()
    ).hexdigest()


def mode_from_scenario(session: Session, scenario: ProcessScenario, technology: CaptureTechnologyRegistry) -> str:
    if scenario.configuration_id:
        configuration = session.get(ProcessConfiguration, scenario.configuration_id)
        if configuration:
            mode = _norm(f"{configuration.adsorber_type or ''} {configuration.name or ''}")
            if "temperature" in mode or "tsa" in mode or "tvsa" in mode:
                return "Temperature Swing Adsorption"
            if "vacuum" in mode or "vsa" in mode:
                return "Vacuum Swing Adsorption"
            if "pressure" in mode or "psa" in mode:
                return "Pressure Swing Adsorption"
            if (
                any(token in mode for token in ("chemical absorption", "absorber", "desorber", "amine", "mea"))
                and not any(token in mode for token in ("solid", "adsorbent", "fixed bed"))
            ):
                return "Chemical absorption (MEA)"
    return technology.name


def reference_record_for_candidate(session: Session, candidate_id: str) -> EngineeringReferenceRecord | None:
    if not candidate_id.startswith("reference:"):
        return None
    try:
        record_id = UUID(candidate_id.split(":", 1)[1])
    except ValueError:
        return None
    return session.scalar(
        select(EngineeringReferenceRecord).where(
            EngineeringReferenceRecord.id == record_id,
            EngineeringReferenceRecord.is_current.is_(True),
        )
    )


def evidence_source_snapshot(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "candidate_id": candidate["candidate_id"],
        "material_name": candidate["name"],
        "material_family": candidate["material_family"],
        "source_type": candidate["source_type"],
        "source_id": candidate.get("source_id"),
        "source_title": candidate.get("source_title"),
        "source_url": candidate.get("source_url"),
        "source_reference": candidate.get("source_reference"),
        "evidence_category": candidate.get("evidence_category"),
        "review_status": candidate.get("review_status"),
        "properties": candidate.get("properties", []),
        "assessment": candidate.get("assessment"),
    }


def invalidate_material_dependents(
    session: Session,
    *,
    project_id: UUID,
    material_id: UUID,
    reason: str,
) -> None:
    for assessment in session.scalars(
        select(MaterialSelectionAssessment).where(
            MaterialSelectionAssessment.project_id == project_id,
            MaterialSelectionAssessment.is_stale.is_(False),
        )
    ):
        assessment.is_stale = True
        assessment.stale_reason = reason
    for run in session.scalars(
        select(EngineeringModelRun).where(
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.material_id == material_id,
            EngineeringModelRun.is_stale.is_(False),
        )
    ):
        run.is_stale = True
        run.stale_reason = reason


def invalidate_scenario_dependents(
    session: Session,
    *,
    project_id: UUID,
    scenario_id: UUID,
    reason: str,
) -> None:
    for assessment in session.scalars(
        select(MaterialSelectionAssessment).where(
            MaterialSelectionAssessment.project_id == project_id,
            MaterialSelectionAssessment.scenario_id == scenario_id,
            MaterialSelectionAssessment.is_stale.is_(False),
        )
    ):
        assessment.is_stale = True
        assessment.stale_reason = reason
    for run in session.scalars(
        select(EngineeringModelRun).where(
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.scenario_id == scenario_id,
            EngineeringModelRun.is_stale.is_(False),
        )
    ):
        run.is_stale = True
        run.stale_reason = reason
