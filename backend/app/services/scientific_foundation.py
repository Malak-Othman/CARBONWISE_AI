from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from backend.app.schemas.scientific_foundation import (
    DesignBasisCatalogField,
    DesignBasisCatalogSection,
    DesignBasisFieldInput,
)

_LITERATURE = "experimental_literature"
_INDUSTRIAL = "industrial_measurement"
_EQUIPMENT = "equipment_vendor_specification"
_ASSUMPTION = "engineering_assumption"
_USER = "user_provided"
_CALCULATED = "calculated"

BASIS_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "key": "process_definition",
        "label": "Process definition",
        "fields": (
            ("process_objective", "Process objective", "Define the intended capture service and product boundary.", "qualitative", None, True, "P1", "Required to determine what the process is designed to deliver.", "Document the user-approved process objective and capture boundary.", [_USER, _ASSUMPTION]),
            ("capture_technology", "Capture technology", "Technology selection for the reference design basis.", "qualitative", None, True, "P1", "Defines the applicable process configuration and calculation scope.", "Select a literature-backed technology or record an explicit assumption.", [_LITERATURE, _ASSUMPTION, _USER]),
            ("adsorption_regeneration_concept", "Adsorption/regeneration concept", "Describe the cyclic adsorption and regeneration approach.", "qualitative", None, True, "P1", "Needed to define cycle boundaries and regeneration accounting.", "Document the selected cycle concept from a source or approved design decision.", [_LITERATURE, _EQUIPMENT, _ASSUMPTION, _USER]),
            ("process_boundaries", "Process boundaries", "State the included and excluded process operations.", "qualitative", None, True, "P1", "Required for consistent mass and energy balances.", "Draw and document the process boundary, including utility interfaces.", [_USER, _ASSUMPTION]),
            ("design_capacity", "Design capacity", "Declared capture or feed capacity with its basis.", "numeric", "kg CO2/h", True, "P1", "Required to scale material and energy requirements.", "Obtain from the project owner or approved design brief; retain the stated basis.", [_USER, _ASSUMPTION]),
            ("design_basis_reference", "Design-basis reference", "Literature reference-case or approved project basis identifier.", "qualitative", None, True, "P1", "Makes the selected reference case reproducible.", "Link an existing literature record or approved project document.", [_LITERATURE, _USER]),
        ),
    },
    {
        "key": "feed_gas",
        "label": "Feed gas",
        "fields": (
            ("gas_flow_rate", "Gas flow rate", "Feed-gas flow rate and its stated wet/dry basis.", "numeric", "kg/s", True, "P1", "Sets component feed rates and equipment load.", "Measure at the process boundary or cite the selected reference case.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("gas_temperature", "Feed temperature", "Feed-gas temperature at the process boundary.", "numeric", "degC", True, "P1", "Affects adsorption equilibrium and material/energy balances.", "Measure with a calibrated sensor or cite source conditions.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("gas_pressure", "Feed pressure", "Feed-gas absolute pressure at the process boundary.", "numeric", "kPa", True, "P1", "Defines gas density and operating conditions.", "Measure with a calibrated pressure instrument or cite source conditions.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("co2_concentration", "CO2 concentration", "CO2 feed fraction and whether it is wet or dry basis.", "numeric", "fraction", True, "P1", "Required for CO2 inlet-flow and capture calculations.", "Analyze a representative sample and record analytical method and basis.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("composition_basis", "Composition basis", "State the gas-composition basis and whether composition is wet or dry.", "qualitative", None, True, "P1", "Component fractions cannot be compared or closed without an explicit basis.", "Record wet/dry and mole/volume/mass basis exactly as reported.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("n2_concentration", "N2 concentration", "Nitrogen feed fraction on the stated basis.", "numeric", "fraction", True, "P2", "Required to close feed-gas composition.", "Measure by gas analysis or cite source conditions.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("o2_concentration", "O2 concentration", "Oxygen feed fraction on the stated basis.", "numeric", "fraction", True, "P2", "Required for composition and oxidation/degradation assessment.", "Measure by gas analysis or cite source conditions.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("h2o_concentration", "H2O concentration", "Water-vapor fraction and stated wet/dry basis.", "numeric", "fraction", True, "P1", "Humidity can materially affect adsorption and regeneration.", "Measure dew point/humidity or cite source conditions.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("other_components", "Other components", "Other significant gas components and fractions.", "qualitative", None, False, "P2", "Documents composition beyond the primary species.", "Provide a complete gas analysis and retain detection limits.", [_INDUSTRIAL, _LITERATURE, _USER]),
            ("contaminants_impurities", "Contaminants and impurities", "Relevant contaminants, concentrations, and analytical limits.", "qualitative", None, True, "P1", "Contaminants may affect safety, adsorbent stability, and performance.", "Screen likely contaminants using source records or representative sampling.", [_INDUSTRIAL, _LITERATURE, _USER]),
        ),
    },
    {
        "key": "adsorbent",
        "label": "Adsorbent",
        "fields": (
            ("adsorbent_identity", "Adsorbent identity", "Material identity, grade, and batch where available.", "qualitative", None, True, "P1", "Required to connect measured properties to the actual material.", "Record a material identifier, supplier/batch, or literature material name.", [_INDUSTRIAL, _LITERATURE, _EQUIPMENT, _USER]),
            ("support_material", "Support material", "Porous support and relevant grade/structure.", "qualitative", None, True, "P2", "Support properties affect uptake, pressure drop, and stability.", "Use the material record or directly cited characterization.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("amine_type", "Amine type", "Amine identity and chemical form.", "qualitative", None, True, "P1", "Needed to interpret adsorption chemistry and degradation limits.", "Use a primary source, product specification, or analytical characterization.", [_LITERATURE, _EQUIPMENT, _INDUSTRIAL, _USER]),
            ("amine_loading", "Amine loading", "Amine loading with an explicit mass or molar basis.", "numeric", "wt%", True, "P1", "Required to compare materials and interpret capacity.", "Measure or cite the loading method and denominator basis.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("adsorption_capacity", "Adsorption capacity", "Adsorption capacity at documented conditions.", "numeric", "source-stated unit", True, "P1", "Required for capacity and working-capacity calculations.", "Use a directly supported experimental result with conditions and method.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("regeneration_capacity", "Regeneration capacity", "Residual or regenerated loading on the same basis as adsorption capacity.", "numeric", "same as adsorption capacity", True, "P1", "Required with adsorption loading to calculate working capacity.", "Measure/cite the regenerated loading using a comparable method and basis.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("bulk_density", "Bulk density", "Adsorbent bulk density and packing basis.", "numeric", "kg/m3", True, "P2", "Needed for preliminary inventory and volume estimates.", "Measure a representative packed sample or cite a material specification.", [_INDUSTRIAL, _LITERATURE, _EQUIPMENT, _USER]),
            ("regeneration_constraints", "Regeneration constraints", "Thermal, pressure, atmosphere, and stability constraints.", "qualitative", None, True, "P1", "Prevents unsupported regeneration conditions.", "Document limits from direct material evidence or vendor documentation.", [_LITERATURE, _EQUIPMENT, _INDUSTRIAL, _USER]),
            ("stability_degradation_evidence", "Stability/degradation evidence", "Evidence and limitations for cyclic stability and degradation.", "qualitative", None, True, "P1", "Pilot applicability requires evidence about durability and degradation.", "Summarize cycle-tested evidence and operating conditions from the source.", [_LITERATURE, _INDUSTRIAL, _USER]),
        ),
    },
    {
        "key": "operating_conditions",
        "label": "Operating conditions",
        "fields": (
            ("adsorption_temperature", "Adsorption temperature", "Adsorption temperature at the material/process boundary.", "numeric", "degC", True, "P1", "Needed to interpret capacity and capture performance.", "Use measured or directly sourced experimental conditions.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("adsorption_pressure", "Adsorption pressure", "Adsorption absolute pressure.", "numeric", "kPa", True, "P1", "Defines adsorption thermodynamic conditions.", "Use a calibrated measurement or primary-source value.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("regeneration_temperature", "Regeneration temperature", "Regeneration temperature and measurement location.", "numeric", "degC", True, "P1", "Required for thermal duty and stability assessment.", "Measure/cite the regeneration profile, not only a set point.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("regeneration_pressure", "Regeneration pressure", "Regeneration absolute pressure.", "numeric", "kPa", True, "P1", "Defines the desorption and equipment operating conditions.", "Use a calibrated measurement or primary-source value.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("cycle_time", "Cycle time", "Total cycle duration and its component steps.", "numeric", "s", True, "P2", "Needed to estimate cyclic throughput and inventory.", "Measure/cite a complete cycle schedule and distinguish step times.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("humidity", "Humidity", "Relative humidity or water-vapor basis at relevant process points.", "numeric", "source-stated unit", True, "P1", "Humidity affects adsorption performance, heat duty, and stability.", "Measure or cite humidity at adsorption and regeneration boundaries.", [_LITERATURE, _INDUSTRIAL, _USER]),
            ("working_capacity", "Working capacity", "Difference between loaded and regenerated adsorbent capacity.", "numeric", "source-stated unit", True, "P1", "Required for a defensible adsorbent inventory estimate.", "Calculate from comparable loaded/regenerated measurements and preserve provenance.", [_CALCULATED, _LITERATURE, _INDUSTRIAL]),
            ("mass_transfer_kinetics", "Mass-transfer/kinetics", "Kinetic or mass-transfer evidence and the tested conditions.", "qualitative", None, True, "P2", "Determines whether equilibrium capacity is attainable within the cycle.", "Obtain time-resolved uptake/regeneration data or cite fitted kinetics.", [_LITERATURE, _INDUSTRIAL, _USER]),
        ),
    },
    {
        "key": "equipment",
        "label": "Equipment and process configuration",
        "fields": (
            ("adsorber_configuration", "Adsorber configuration", "Adsorber type, geometry, and flow arrangement.", "qualitative", None, True, "P1", "Required before equipment-specific sizing or pressure-drop claims.", "Use a selected equipment specification or a clearly marked design assumption.", [_EQUIPMENT, _LITERATURE, _ASSUMPTION, _USER]),
            ("regeneration_equipment", "Regeneration equipment", "Regeneration equipment type and configuration.", "qualitative", None, True, "P1", "Defines heat/mass transfer and regeneration boundary conditions.", "Cite a vendor document or approved engineering configuration.", [_EQUIPMENT, _LITERATURE, _ASSUMPTION, _USER]),
            ("heat_integration", "Heat integration", "Heat-recovery approach and integration boundary.", "qualitative", None, True, "P2", "Needed for credible energy-duty estimates.", "Use a documented heat-integration study or mark the design assumption.", [_EQUIPMENT, _LITERATURE, _ASSUMPTION, _USER]),
            ("blowers_compressors", "Blowers/compressors", "Gas-moving equipment and operating duty.", "qualitative", None, True, "P2", "Needed to estimate pressure-drop and electrical duties.", "Obtain vendor curves or document the required duty from process data.", [_EQUIPMENT, _LITERATURE, _ASSUMPTION, _USER]),
            ("pumps_utilities", "Pumps and utilities", "Pumps, thermal utilities, and utility conditions.", "qualitative", None, True, "P2", "Required for overall utility and energy accounting.", "Use equipment specifications and site utility data when available.", [_EQUIPMENT, _INDUSTRIAL, _LITERATURE, _USER]),
            ("instrumentation_control", "Instrumentation/control", "Required measurements, controls, and safety interlocks.", "qualitative", None, True, "P2", "Needed for safe monitoring and reproducible pilot operation.", "Prepare an instrument/control list using process hazards and vendor data.", [_EQUIPMENT, _LITERATURE, _ASSUMPTION, _USER]),
        ),
    },
)

_FIELD_LOOKUP = {
    (section["key"], field[0]): {
        "key": field[0],
        "label": field[1],
        "description": field[2],
        "value_type": field[3],
        "unit_hint": field[4],
        "required": field[5],
        "priority": field[6],
        "why_required": field[7],
        "recommended_method": field[8],
        "acceptable_sources": field[9],
    }
    for section in BASIS_CATALOG
    for field in section["fields"]
}


def catalog_response() -> list[dict[str, Any]]:
    return [
        DesignBasisCatalogSection(
            key=section["key"],
            label=section["label"],
            fields=[
                DesignBasisCatalogField(
                    key=field[0],
                    label=field[1],
                    description=field[2],
                    value_type=field[3],
                    unit_hint=field[4],
                    required=field[5],
                    priority=field[6],
                    why_required=field[7],
                    recommended_method=field[8],
                    acceptable_sources=field[9],
                    validation_rules=_validation_rules(section["key"], field[0], field[3]),
                )
                for field in section["fields"]
            ],
        ).model_dump()
        for section in BASIS_CATALOG
    ]


def empty_sections() -> dict[str, dict[str, dict[str, Any]]]:
    sections: dict[str, dict[str, dict[str, Any]]] = {}
    for section in BASIS_CATALOG:
        sections[section["key"]] = {}
        for item in section["fields"]:
            key = item[0]
            sections[section["key"]][key] = {
                "value": None,
                "unit": None,
                "status": "missing",
                "required": item[5],
                "source_classification": None,
                "source_reference": None,
                "doi": None,
                "document_identifier": None,
                "source_url": None,
                "source_location": None,
                "acquisition_method": None,
                "scientific_parameter_id": None,
                "acquisition_status": "not_started",
                "responsible_party": None,
                "evidence_note": None,
                "notes": None,
            }
    return sections


def _validation_rules(section_key: str, field_key: str, value_type: str) -> list[str]:
    if value_type == "qualitative":
        return ["Preserve the source wording; do not infer missing values."]
    rules = [
        "Must be a finite decimal value.",
        "A unit is required and is stored exactly as stated; no implicit conversion is performed.",
    ]
    if field_key in {
        "co2_concentration",
        "n2_concentration",
        "o2_concentration",
        "h2o_concentration",
    }:
        rules.append("Must be between 0 and 1 when stated as a fraction, or 0 and 100 for percent units.")
    if (section_key, field_key) in {
        ("process_definition", "design_capacity"),
        ("feed_gas", "gas_flow_rate"),
        ("feed_gas", "gas_pressure"),
        ("adsorbent", "bulk_density"),
        ("adsorbent", "adsorption_capacity"),
        ("adsorbent", "amine_loading"),
        ("operating_conditions", "adsorption_pressure"),
        ("operating_conditions", "regeneration_pressure"),
        ("operating_conditions", "cycle_time"),
    }:
        rules.append("Must be greater than zero.")
    if (section_key, field_key) == ("adsorbent", "regeneration_capacity"):
        rules.append("Must be non-negative and no greater than adsorption capacity on the same stated basis.")
    return rules


_POSITIVE_FIELDS = {
    ("process_definition", "design_capacity"),
    ("feed_gas", "gas_flow_rate"),
    ("feed_gas", "gas_pressure"),
    ("adsorbent", "bulk_density"),
    ("adsorbent", "adsorption_capacity"),
    ("adsorbent", "amine_loading"),
    ("operating_conditions", "adsorption_pressure"),
    ("operating_conditions", "regeneration_pressure"),
    ("operating_conditions", "cycle_time"),
}
_COMPOSITION_FIELDS = {
    "co2_concentration",
    "n2_concentration",
    "o2_concentration",
    "h2o_concentration",
}


def normalize_sections(
    incoming: dict[str, dict[str, DesignBasisFieldInput]],
    prior: dict[str, Any] | None = None,
    parameter_lookup: dict[UUID, Any] | None = None,
) -> dict[str, dict[str, dict[str, Any]]]:
    unknown_sections = set(incoming) - {item["key"] for item in BASIS_CATALOG}
    if unknown_sections:
        raise ValueError(f"Unknown design-basis section(s): {', '.join(sorted(unknown_sections))}")

    sections = empty_sections()
    if prior:
        for section_key, fields in prior.items():
            if section_key in sections and isinstance(fields, dict):
                for field_key, field_value in fields.items():
                    if field_key in sections[section_key] and isinstance(field_value, dict):
                        sections[section_key][field_key].update(field_value)

    for section_key, fields in incoming.items():
        for field_key, field_input in fields.items():
            definition = _FIELD_LOOKUP.get((section_key, field_key))
            if definition is None:
                raise ValueError(f"Unknown design-basis field: {section_key}.{field_key}")
            data = field_input.model_dump(mode="json")
            data["required"] = definition["required"]
            if field_input.value is not None and definition["value_type"] == "numeric":
                try:
                    number = Decimal(field_input.value)
                except (InvalidOperation, ValueError):
                    raise ValueError(f"{definition['label']} must be a decimal number.") from None
                if not number.is_finite() or not math.isfinite(float(number)):
                    raise ValueError(f"{definition['label']} must be finite.")
                if not field_input.unit:
                    raise ValueError(f"{definition['label']} requires its stated unit.")
                if field_input.source_classification is None:
                    raise ValueError(f"{definition['label']} requires a source classification.")
                if field_input.source_classification not in definition["acceptable_sources"]:
                    raise ValueError(
                        f"{definition['label']} has an unsupported source classification."
                    )
                if not any(
                    (
                        field_input.source_reference,
                        field_input.doi,
                        field_input.document_identifier,
                        field_input.source_url,
                        field_input.scientific_parameter_id,
                        field_input.evidence_note,
                        field_input.notes,
                    )
                ):
                    raise ValueError(f"{definition['label']} requires a source or evidence note.")
                if (section_key, field_key) in _POSITIVE_FIELDS and number <= 0:
                    raise ValueError(f"{definition['label']} must be greater than zero.")
                if field_key in _COMPOSITION_FIELDS:
                    normalized_unit = field_input.unit.strip().casefold()
                    percentage_units = {"%", "percent", "vol%", "mol%", "wt%"}
                    if normalized_unit in percentage_units:
                        if number < 0 or number > 100:
                            raise ValueError(f"{definition['label']} percent must be between 0 and 100.")
                    elif normalized_unit in {"fraction", "1"}:
                        if number < 0 or number > 1:
                            raise ValueError(f"{definition['label']} fraction must be between 0 and 1.")
                    else:
                        raise ValueError(
                            f"{definition['label']} unit must explicitly identify a fraction or percent."
                        )
            elif field_input.value is not None:
                if field_input.source_classification is None:
                    raise ValueError(f"{definition['label']} requires a source classification.")
                if field_input.source_classification not in definition["acceptable_sources"]:
                    raise ValueError(
                        f"{definition['label']} has an unsupported source classification."
                    )
                if not any(
                    (
                        field_input.source_reference,
                        field_input.doi,
                        field_input.document_identifier,
                        field_input.source_url,
                        field_input.scientific_parameter_id,
                        field_input.evidence_note,
                        field_input.notes,
                    )
                ):
                    raise ValueError(f"{definition['label']} requires a source or evidence note.")
            if field_input.scientific_parameter_id:
                parameter = (parameter_lookup or {}).get(field_input.scientific_parameter_id)
                if parameter is None:
                    raise ValueError(
                        f"Linked scientific parameter not found: {field_input.scientific_parameter_id}"
                    )
                if str(parameter.value) != str(field_input.value) or parameter.unit != field_input.unit:
                    raise ValueError(
                        f"{definition['label']} must match its linked parameter value and unit."
                    )
                data["source_classification"] = parameter.source_classification
                data["source_reference"] = (
                    data.get("source_reference")
                    or parameter.document_identifier
                    or parameter.source_doi
                    or parameter.source_url
                )
                data["doi"] = data.get("doi") or parameter.source_doi
                data["document_identifier"] = (
                    data.get("document_identifier") or parameter.document_identifier
                )
                data["source_url"] = data.get("source_url") or parameter.source_url
                data["source_location"] = data.get("source_location") or parameter.source_location
                data["acquisition_method"] = (
                    data.get("acquisition_method") or parameter.acquisition_method
                )
                if parameter.verification_status == "verified":
                    data["status"] = "verified"
            sections[section_key][field_key] = data
    component_values: list[Decimal] = []
    component_units: set[str] = set()
    for field_key in _COMPOSITION_FIELDS:
        component = sections["feed_gas"][field_key]
        if component["value"] is None:
            continue
        value = Decimal(component["value"])
        unit = str(component["unit"]).strip().casefold()
        component_units.add(unit)
        if unit in {"%", "percent", "vol%", "mol%", "wt%"}:
            value /= Decimal("100")
        component_values.append(value)
    if len(component_units) > 1:
        raise ValueError("Feed-gas component fractions must use a consistent stated unit and basis.")
    if sum(component_values, Decimal("0")) > Decimal("1.000001"):
        raise ValueError("Recorded feed-gas component fractions exceed 1.0.")
    return sections


def count_required_gaps(sections: dict[str, Any]) -> int:
    count = 0
    for section in sections.values():
        for field in section.values():
            if not field.get("required"):
                continue
            if field.get("status") != "verified" or field.get("value") is None:
                count += 1
    return count


def gap_report(sections: dict[str, Any], project_id: Any, version: int | None) -> dict[str, Any]:
    gaps: list[dict[str, Any]] = []
    for section in BASIS_CATALOG:
        section_fields = sections.get(section["key"], {})
        for field in section["fields"]:
            key = field[0]
            value = section_fields.get(key) or {}
            if not field[5]:
                continue
            status = value.get("status", "missing")
            missing_evidence: list[str] = []
            if value.get("value") is None:
                missing_evidence.append("value")
            if status != "verified":
                missing_evidence.append("direct_source_verification")
            if status in {"literature_derived", "measured", "unverified"} and not (
                value.get("doi")
                or value.get("document_identifier")
                or value.get("source_url")
                or value.get("source_reference")
            ):
                missing_evidence.append("source_identifier")
            if status in {"literature_derived", "measured", "unverified"} and not value.get(
                "source_location"
            ):
                missing_evidence.append("source_location")
            if value.get("value") is None or status != "verified" or missing_evidence:
                gaps.append(
                    {
                        "section": section["key"],
                        "field": key,
                        "label": field[1],
                        "priority": field[6],
                        "reason": field[7],
                        "recommended_method": field[8],
                        "acceptable_sources": field[9],
                        "status": status,
                        "acquisition_status": value.get("acquisition_status", "not_started"),
                        "responsible_party": value.get("responsible_party"),
                        "evidence_note": value.get("evidence_note"),
                        "missing_evidence": sorted(set(missing_evidence)),
                    }
                )
    priority_order = {"P1": 1, "P2": 2, "P3": 3}
    gaps.sort(key=lambda item: (priority_order[item["priority"]], item["section"], item["field"]))
    return {
        "project_id": project_id,
        "design_basis_version": version,
        "total_gaps": len(gaps),
        "gaps": gaps,
    }
