import re
from typing import Any

from backend.app.services.engineering_models import model_status_family


def _column_map(record: dict[str, Any]) -> dict[str, Any]:
    names = record.get("column_names")
    values = record.get("raw_values")
    if not isinstance(names, list) or not isinstance(values, list):
        return {}
    return {
        str(name).strip().casefold(): values[index]
        for index, name in enumerate(names)
        if name is not None and index < len(values)
    }


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


_PROJECT_CLASSIFICATIONS = {
    "user_input",
    "engineering_assumption",
    "engineering_estimate",
    "measured",
    "reported",
    "imported_project_data",
}


def _is_project_value(value: dict[str, Any]) -> bool:
    classification = value.get("data_classification") or value.get("classification")
    return bool(classification) and str(classification).casefold() in _PROJECT_CLASSIFICATIONS


def _component_co2(components: list[dict[str, Any]]) -> tuple[float | None, str | None]:
    for component in components:
        if str(component.get("component_code", "")).casefold() != "co2":
            continue
        if not _is_project_value(component):
            return None, _text(component.get("unit")) or None
        try:
            value = float(component.get("value"))
        except (TypeError, ValueError):
            return None, _text(component.get("unit")) or None
        unit = _text(component.get("unit")).casefold().replace(" ", "")
        if unit in {"vol%", "volume%"}:
            return value, unit
        if unit in {"vol/vol", "volume/volume", "mol/mol", "mole fraction"} and 0 <= value <= 1:
            return value * 100, unit
        return None, _text(component.get("unit")) or None
    return None, None


def _absolute_pressure_pa(
    process_conditions: list[dict[str, Any]],
) -> tuple[float | None, str | None]:
    for condition in process_conditions:
        if condition.get("parameter") != "gas_pressure" or not _is_project_value(condition):
            continue
        raw_unit = _text(condition.get("unit")).casefold().replace(" ", "")
        normalized_unit = _text(condition.get("normalized_unit")).casefold().replace(" ", "")
        is_explicitly_absolute = (
            "absolute" in raw_unit
            or raw_unit.endswith("(a)")
            or raw_unit.endswith("bara")
            or condition.get("pressure_basis") == "absolute"
        )
        value = condition.get("normalized_value")
        unit = normalized_unit
        if value is None:
            value = condition.get("value")
            unit = raw_unit
        if not is_explicitly_absolute:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if number <= 0:
            continue
        factors = {
            "pa(a)": 1.0,
            "paabsolute": 1.0,
            "pa": 1.0,
            "kpa(a)": 1_000.0,
            "kpaabsolute": 1_000.0,
            "kpa": 1_000.0,
            "bar(a)": 100_000.0,
            "bara": 100_000.0,
            "barabsolute": 100_000.0,
            "bar": 100_000.0,
            "mpa(a)": 1_000_000.0,
            "mpaabsolute": 1_000_000.0,
            "mpa": 1_000_000.0,
        }
        factor = factors.get(unit)
        if factor is not None:
            return number * factor, raw_unit or unit
    return None, None


def _reported_partial_pressure_pa(
    process_conditions: list[dict[str, Any]],
) -> tuple[float | None, str | None]:
    factors = {
        "pa": 1.0,
        "pa(a)": 1.0,
        "kpa": 1_000.0,
        "kpa(a)": 1_000.0,
        "bar": 100_000.0,
        "bar(a)": 100_000.0,
        "bara": 100_000.0,
        "atm": 101_325.0,
        "atm(a)": 101_325.0,
    }
    for condition in process_conditions:
        if condition.get("parameter") != "co2_partial_pressure" or not _is_project_value(condition):
            continue
        value = condition.get("normalized_value")
        unit = _text(condition.get("normalized_unit") or condition.get("unit")).casefold()
        if value is None:
            value = condition.get("value")
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        factor = factors.get(unit.replace(" ", ""))
        if number >= 0 and factor is not None:
            return number * factor, unit
    return None, None


def _feed_range(text: str) -> tuple[float, float] | None:
    if not re.search(r"(?:vol|volume)\s*%", text, re.IGNORECASE):
        return None
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    lower, upper = float(match.group(1)), float(match.group(2))
    return (lower, upper) if lower <= upper else (upper, lower)


def _matching_materials(
    technology_name: str,
    capture_type: str,
    material_records: list[dict[str, Any]],
    project_process_conditions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if "absorption" not in capture_type.casefold():
        return []
    matched: list[dict[str, Any]] = []
    for record in material_records:
        columns = _column_map(record)
        name = _text(columns.get("solvent system"))
        if not name:
            continue
        token = re.match(r"[A-Za-z0-9]+", name)
        if token is None or re.search(
            rf"\b{re.escape(token.group(0))}\b",
            technology_name,
            re.IGNORECASE,
        ) is None:
            continue
        matched.append(
            {
                "reference_record_id": str(record.get("id", "")),
                "name": name,
                "review_status": _text(record.get("review_status")) or "unreviewed",
                "project_process_conditions": project_process_conditions,
                "reference": {
                    "source_filename": record.get("source_filename"),
                    "worksheet_name": record.get("worksheet_name"),
                    "source_row_number": record.get("source_row_number"),
                    "workbook_sha256": record.get("workbook_sha256"),
                    "values": columns,
                },
            }
        )
    return matched


def screen_technology_options(
    reference_records: list[dict[str, Any]],
    *,
    material_reference_records: list[dict[str, Any]] | None = None,
    industry_code: str,
    source_name: str | None,
    source_category: str | None,
    gas_stream_name: str | None,
    components: list[dict[str, Any]],
    project_process_conditions: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    process_conditions = project_process_conditions or []
    context = " ".join(
        value.casefold()
        for value in (industry_code, source_name or "", source_category or "", gas_stream_name or "")
    )
    has_flue_gas_context = any(term in context for term in ("flue", "post-combustion", "post combustion"))
    has_syngas_context = any(term in context for term in ("syngas", "pre-combustion", "pre combustion", "igcc"))
    has_oxyfuel_context = any(term in context for term in ("oxy-fuel", "oxyfuel", "oxy combustion"))
    co2_percent, co2_unit = _component_co2(components)
    absolute_pressure, pressure_unit = _absolute_pressure_pa(process_conditions)
    reported_partial_pressure, reported_partial_pressure_unit = (
        _reported_partial_pressure_pa(process_conditions)
    )
    calculated_partial_pressure = (
        absolute_pressure * co2_percent / 100
        if absolute_pressure is not None and co2_percent is not None
        else None
    )
    co2_partial_pressure = (
        reported_partial_pressure
        if reported_partial_pressure is not None
        else calculated_partial_pressure
    )
    if has_oxyfuel_context:
        capture_application = "oxy-fuel"
    elif has_syngas_context:
        capture_application = "pre-combustion"
    elif has_flue_gas_context:
        capture_application = "post-combustion"
    elif source_category or source_name:
        capture_application = "other_or_unclassified"
    else:
        capture_application = "insufficient_data"
    screened: list[dict[str, Any]] = []

    for record in reference_records:
        columns = _column_map(record)
        name = _text(columns.get("technology / solvent"))
        if not name:
            continue
        capture_type = _text(columns.get("capture type"))
        feed_scope = _text(columns.get("feed co2 conc. / basis"))
        material_candidates = _matching_materials(
            name,
            capture_type,
            material_reference_records or [],
            process_conditions,
        )
        review_status = _text(record.get("review_status")) or "unreviewed"
        reasons: list[str] = []
        missing: list[str] = []
        constraints: list[dict[str, Any]] = []
        unsuitable = False
        requires_major_modification = False

        technology_text = f"{capture_type} {feed_scope}".casefold()
        if "oxy" in technology_text and any(
            term in technology_text for term in ("oxy-fuel", "oxyfuel", "oxy combustion")
        ):
            comparison_scope = "major_plant_modification"
            requires_major_modification = True
            reasons.append(
                "Oxy-fuel changes the combustion system and is assessed separately "
                "from downstream post-combustion capture."
            )
        elif (
            "pre-combustion" in technology_text
            or "pre combustion" in technology_text
            or "syngas" in feed_scope.casefold()
            or "h2" in feed_scope.casefold()
        ):
            comparison_scope = "outside_primary_retrofit_scope"
            unsuitable = True
            reasons.append(
                "This option is based on pre-combustion syngas/H2 service and is "
                "outside the post-combustion retrofit comparison."
            )
        elif (
            "post-combustion" in technology_text
            or "post combustion" in technology_text
            or "flue gas" in feed_scope.casefold()
            or "cement" in feed_scope.casefold()
        ):
            comparison_scope = "primary_post_combustion"
            if has_flue_gas_context:
                reasons.append("Reference feed description includes flue gas or cement service.")
            else:
                reasons.append(
                    "This is a post-combustion option; compatibility with the selected "
                    "project source remains subject to its reported conditions."
                )
        else:
            comparison_scope = "unclassified"
            reasons.append(
                "The reference does not establish a post-combustion retrofit scope; "
                "it is excluded from the primary comparison pending review."
            )

        if comparison_scope == "primary_post_combustion" and not has_flue_gas_context:
            reasons.append("Post-combustion compatibility cannot be established from the selected source metadata.")
        constraints.append({
            "criterion": "capture_application",
            "status": "incompatible" if unsuitable else "major_modification" if requires_major_modification else "compatible" if has_flue_gas_context or has_syngas_context or has_oxyfuel_context else "unknown",
            "mandatory": True,
            "observed": capture_application,
            "reference": capture_type or None,
        })

        flow_condition = next(
            (
                condition
                for condition in process_conditions
                if condition.get("parameter") in {
                    "gas_flow_rate",
                    "normal_gas_flow_rate",
                    "actual_gas_flow_rate",
                }
                and (
                    condition.get("normalized_value") is not None
                    or (
                        condition.get("value") is not None
                        and condition.get("unit") is not None
                    )
                )
                and _is_project_value(condition)
            ),
            None,
        )
        if flow_condition is None:
            missing.append(
                "Project gas flow and reference processing-capacity data are needed "
                "to assess scale and size a process configuration."
            )
        constraints.append({
            "criterion": "feed_capacity",
            "status": "project_flow_available" if flow_condition else "unavailable",
            "mandatory": True,
            "observed": (
                {
                    "value": (
                        flow_condition.get("normalized_value")
                        if flow_condition.get("normalized_value") is not None
                        else flow_condition.get("value")
                    ),
                    "unit": flow_condition.get("normalized_unit") or flow_condition.get("unit"),
                }
                if flow_condition
                else None
            ),
            "reference": None,
        })

        stated_range = _feed_range(feed_scope)
        if stated_range is not None:
            if co2_percent is None:
                if co2_unit:
                    missing.append(
                        f"CO2 composition must be volume-based for the stated reference range; "
                        f"no conversion from '{co2_unit}' was applied."
                    )
                else:
                    missing.append("A numeric CO2 composition with an explicit volume-based unit.")
                constraints.append({
                    "criterion": "CO2 concentration",
                    "status": "unknown",
                    "mandatory": True,
                    "observed": None,
                    "reference": {"minimum_vol_percent": stated_range[0], "maximum_vol_percent": stated_range[1]},
                })
            elif not stated_range[0] <= co2_percent <= stated_range[1]:
                unsuitable = True
                reasons.append(
                    f"Measured CO2 ({co2_percent:g} {co2_unit}) is outside the stated "
                    f"reference range ({stated_range[0]:g}-{stated_range[1]:g} vol%)."
                )
                constraints.append({
                    "criterion": "CO2 concentration",
                    "status": "outside_reference_range",
                    "mandatory": True,
                    "observed": {"value": co2_percent, "unit": co2_unit},
                    "reference": {"minimum_vol_percent": stated_range[0], "maximum_vol_percent": stated_range[1]},
                })
            else:
                reasons.append("Measured CO2 composition falls within the stated reference range.")
                constraints.append({
                    "criterion": "CO2 concentration",
                    "status": "within_reference_range",
                    "mandatory": True,
                    "observed": {"value": co2_percent, "unit": co2_unit},
                    "reference": {"minimum_vol_percent": stated_range[0], "maximum_vol_percent": stated_range[1]},
                })
        else:
            missing.append("A quantified feed applicability range for this reference option.")
            constraints.append({
                "criterion": "CO2 concentration",
                "status": "reference_range_unavailable",
                "mandatory": True,
                "observed": (
                    {"value": co2_percent, "unit": co2_unit}
                    if co2_percent is not None
                    else None
                ),
                "reference": None,
            })

        if reported_partial_pressure is not None:
            reasons.append("CO2 partial pressure was reported as a project input.")
        elif calculated_partial_pressure is not None:
            reasons.append(
                "CO2 partial pressure was calculated as yCO2 × absolute total pressure "
                "using the ideal-gas mixture relation."
            )
        else:
            missing.append(
                "Absolute total pressure and a compatible project CO2 fraction are required "
                "to calculate CO2 partial pressure."
            )
        constraints.append({
            "criterion": "CO2 partial pressure",
            "status": "calculated" if co2_partial_pressure is not None else "unavailable",
            "mandatory": False,
            "observed": (
                {"value": co2_partial_pressure, "unit": "Pa"}
                if co2_partial_pressure is not None
                else None
            ),
            "reference": None,
            "method": (
                "reported project input"
                if reported_partial_pressure is not None
                else "pCO2 = yCO2 × Pabsolute; ideal-gas mixture assumption"
            ),
            "pressure_source_unit": (
                reported_partial_pressure_unit
                if reported_partial_pressure is not None
                else pressure_unit
            ),
        })

        known_contaminants = [
            component
            for component in components
            if str(component.get("component_code", "")).casefold()
            in {"sox", "so2", "nox", "hcl", "pm", "particulate"}
            and _is_project_value(component)
        ]
        if known_contaminants:
            missing.append(
                "Technology-specific contaminant tolerance or pretreatment limits "
                "are not stated in this reference row."
            )
        constraints.append({
            "criterion": "contaminant_compatibility",
            "status": "not_stated" if known_contaminants else "not_assessed",
            "mandatory": bool(known_contaminants),
            "observed": [
                {
                    "component_code": component.get("component_code"),
                    "value": component.get("value"),
                    "unit": component.get("unit"),
                }
                for component in known_contaminants
            ],
            "reference": None,
        })

        for field in ("capture efficiency (%)", "regeneration / energy penalty"):
            if not _text(columns.get(field)):
                missing.append(f"Reference field '{field}' is not stated.")
        if review_status not in {"verified", "partially_verified"}:
            missing.append(f"Reference row has review status '{review_status}'.")
        if source_category is None and source_name is None:
            missing.append("A classified plant emission source.")
        if "absorption" in capture_type.casefold() and not material_candidates:
            missing.append("No name-matched solvent-property reference row is available.")
        for material in material_candidates:
            if material["review_status"] not in {"verified", "partially_verified"}:
                missing.append(
                    f"Material reference '{material['name']}' has review status "
                    f"'{material['review_status']}'."
                )

        if unsuitable:
            eligibility = "unsuitable"
        elif (
            review_status in {"verified", "partially_verified"}
            and not missing
            and comparison_scope == "primary_post_combustion"
            and has_flue_gas_context
        ):
            eligibility = "eligible"
        else:
            eligibility = "conditionally_eligible"

        if unsuitable:
            feasibility_status = "unsuitable"
        elif requires_major_modification:
            feasibility_status = "requires_major_plant_modification"
        elif (
            review_status not in {"verified", "partially_verified"}
            or co2_percent is None
            or not any(item["status"] == "within_reference_range" for item in constraints)
            or any(
                item["mandatory"]
                and item["status"] in {
                    "unknown",
                    "unavailable",
                    "reference_range_unavailable",
                    "not_stated",
                }
                for item in constraints
            )
        ):
            feasibility_status = "insufficient_data"
        elif eligibility == "eligible":
            feasibility_status = "suitable"
        else:
            feasibility_status = "conditionally_suitable"

        screened.append(
            {
                "reference_record_id": str(record.get("id", "")),
                "name": name,
                "capture_type": capture_type or None,
                "feed_scope": feed_scope or None,
                "comparison_scope": comparison_scope,
                "eligibility": eligibility,
                "feasibility_status": feasibility_status,
                "capture_application": capture_application,
                "constraints": constraints,
                "ranking": {
                    "status": "not_ranked",
                    "reason": (
                        "No comparable, reviewed technology-specific performance and cost "
                        "metrics are available to support an evidence-based ranking."
                    ),
                    "method": None,
                    "criteria": [],
                },
                "reason": reasons,
                "missing_information": missing,
                "review_status": review_status,
                "material_reference_candidates": material_candidates,
                "material_selection": {
                    "status": "not_ranked",
                    "reason": (
                        "Material records are evidence candidates only; their operating "
                        "conditions, review status, and comparable technology-specific "
                        "properties are insufficient for a defensible ranking."
                    )
                    if material_candidates
                    else "No technology-family-specific material reference record was matched.",
                    "method": None,
                    "recommended_material": None,
                },
                "technology_process_model": (
                    (lambda status, reason, model_id: {
                        "status": status,
                        "model_id": model_id,
                        "reason": reason,
                    })(*model_status_family(f"{capture_type} {name}"))
                ),
                "project_process_conditions": process_conditions,
                "project_feed_inputs": {
                    "composition": [
                        {
                            key: component.get(key)
                            for key in (
                                "component_code",
                                "value",
                                "unit",
                                "data_classification",
                                "verification_status",
                                "source_reference",
                                "source_references",
                            )
                            if component.get(key) is not None
                        }
                        for component in components
                        if str(component.get("component_code", "")).casefold()
                        in {"co2", "n2", "o2", "h2o", "sox", "so2", "nox", "hcl", "pm", "particulate"}
                    ],
                    "conditions": process_conditions,
                },
                "reference": {
                    "source_filename": record.get("source_filename"),
                    "worksheet_name": record.get("worksheet_name"),
                    "source_row_number": record.get("source_row_number"),
                    "workbook_sha256": record.get("workbook_sha256"),
                    "values": columns,
                },
            }
        )
    return screened
