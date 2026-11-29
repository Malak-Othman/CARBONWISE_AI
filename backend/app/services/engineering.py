import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.services.units import capacity_to_mol_per_kg


CALCULATION_VERSION = "mass-energy-foundation-1.0"


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def _normalize_unit(unit: str | None) -> str:
    return (unit or "").strip().casefold().replace("_", " ").replace("-", " ")


def _decimal_text(number: Decimal) -> str:
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


FLOW_TO_KG_S = {
    "kg/s": Decimal("1"),
    "kg/min": Decimal("1") / Decimal("60"),
    "kg/h": Decimal("1") / Decimal("3600"),
    "g/s": Decimal("1") / Decimal("1000"),
    "t/h": Decimal("1000") / Decimal("3600"),
}


FRACTION_FACTORS = {
    "fraction": Decimal("1"),
    "kg/kg": Decimal("1"),
    "mass fraction": Decimal("1"),
    "weight fraction": Decimal("1"),
    "wt fraction": Decimal("1"),
    "wt%": Decimal("1") / Decimal("100"),
    "weight%": Decimal("1") / Decimal("100"),
    "mass%": Decimal("1") / Decimal("100"),
    "percent": Decimal("1") / Decimal("100"),
    "%": Decimal("1") / Decimal("100"),
}


def input_hash(snapshot: dict[str, Any]) -> str:
    encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _blocked_response(calculation_type: str, snapshot: dict[str, Any], missing: list[str], warnings: list[str] | None = None) -> dict[str, Any]:
    return {
        "calculation_type": calculation_type,
        "status": "blocked",
        "missing_inputs": missing,
        "warnings": warnings or [],
        "results": {},
        "method": method_for(calculation_type),
        "assumptions": assumptions_for(calculation_type),
        "sources": sources_for(calculation_type),
    }


def _base_sources() -> list[dict[str, str]]:
    return [
        {
            "reference": "Internal project method",
            "source_id": "MP2-MB-1",
            "purpose": "Steady-state component mass accounting",
            "limitations": "No reaction, accumulation, split, or loss term is assumed.",
        },
        {
            "reference": "SI unit definitions",
            "source_id": "MP2-SI-1",
            "purpose": "Exact mass and time unit conversions",
            "limitations": "Applies only to explicitly listed mass/time units.",
        },
    ]


def method_for(calculation_type: str) -> dict[str, Any]:
    if calculation_type in {"process_basis", "mass_balance"}:
        return {
            "equation": "component_mass_flow = total_gas_mass_flow * component_mass_fraction",
            "closure": "sum(component_mass_fraction) compared with 1.000000",
            "output_units": "kg/s and fraction",
            "calculation_version": CALCULATION_VERSION,
        }
    if calculation_type == "co2_capture":
        return {
            "equation": "captured_CO2 = inlet_CO2_mass_flow * capture_fraction; outlet_CO2 = inlet_CO2_mass_flow - captured_CO2",
            "output_units": "kg/s",
            "calculation_version": CALCULATION_VERSION,
        }
    if calculation_type == "adsorbent_working_capacity":
        return {
            "equation": "working_capacity = adsorption_capacity - regeneration_capacity",
            "output_units": "same explicitly stated capacity unit",
            "calculation_version": "mp7-adsorbent-1.0",
        }
    if calculation_type == "adsorbent_inventory":
        return {
            "equation": "preliminary adsorbent inventory = captured_CO2_mass_flow * cycle_time / working_capacity",
            "output_units": "kg adsorbent",
            "calculation_version": "mp7-adsorbent-1.0",
        }
    if calculation_type in {"adsorption_cycle", "regeneration_cycle", "adsorbent_degradation", "process_run"}:
        return {
            "equation": "Explicit steady-state unit-operation sequence",
            "output_units": "SI units as declared",
            "calculation_version": "engineering-core-1.0",
            "scope": "No dynamic or validated digital-twin claim",
        }
    if calculation_type == "carbon_accounting":
        return {
            "equation": "net avoided = baseline - residual direct emissions - indirect energy emissions",
            "allocation": "captured allocation: permanent storage + recovered/utilized <= 1",
            "calculation_version": "mp3-impact-economics-1.0",
        }
    if calculation_type == "emissions":
        return {
            "equation": "indirect emissions = energy consumption (kWh/s) * factor (kg CO2/kWh)",
            "calculation_version": "mp3-impact-economics-1.0",
        }
    if calculation_type == "capture_optimization":
        return {
            "equation": "Blocked: no validated process objective or constraints",
            "output_units": "blocked",
            "calculation_version": "mp3-impact-economics-1.0",
        }
    if calculation_type == "economics":
        return {
            "equation": "NPV = -CAPEX + sum_t annual net cash flow/(1+r)^t",
            "calculation_version": "mp3-impact-economics-1.0",
        }
    if calculation_type == "energy_balance":
        return {
            "equation_structure": (
                "Q_regeneration = Q_adsorbent_sensible + Q_adsorbate_desorption "
                "+ Q_water_vaporization + Q_feed_gas_sensible + Q_losses - Q_recovered"
            ),
            "required_terms": [
                "explicit process boundary and duty basis",
                "adsorbent/feed/adsorbate mass flows",
                "heat capacities or enthalpy changes with reference states",
                "desorption and water-vaporization enthalpy evidence where applicable",
                "heat-loss and heat-recovery measurements or sourced methods",
            ],
            "output_units": "kW only when all term inputs and units are explicit",
            "status": "blocked until required terms are evidenced",
            "calculation_version": CALCULATION_VERSION,
        }
    return {
        "equation": "Not implemented: equipment geometry, sizing basis, design margin, fluid properties, and applicable design method are unavailable.",
        "output_units": "blocked",
        "calculation_version": CALCULATION_VERSION,
    }


def assumptions_for(calculation_type: str) -> list[dict[str, str]]:
    if calculation_type in {"process_basis", "mass_balance", "co2_capture"}:
        return [
            {
                "classification": "engineering_assumption",
                "statement": "Component inputs are mass fractions or explicitly declared weight percentages on the stated composition basis.",
                "limitation": "No mole-mass conversion is inferred.",
            },
            {
                "classification": "engineering_assumption",
                "statement": "A steady-state component-only accounting boundary is used.",
                "limitation": "Reaction, accumulation, phase change, and unreported losses are not represented.",
            },
        ]
    if calculation_type == "energy_balance":
        return [{
            "classification": "engineering_assumption",
            "statement": "Energy calculations remain unavailable until enthalpy or heat-capacity data, reference states, and heat-loss/duty boundaries are explicit.",
            "limitation": "No temperature-only duty or enthalpy estimate is fabricated.",
        }]
    if calculation_type in {"adsorbent_working_capacity", "adsorbent_inventory"}:
        return [{
            "classification": "engineering_assumption",
            "statement": "The result is a preliminary material-accounting calculation using only explicitly supplied adsorbent basis values.",
            "limitation": "No cyclic performance, scale-up, safety factor, degradation, or validated pilot performance is inferred.",
        }]
    if calculation_type in {"adsorption_cycle", "regeneration_cycle", "adsorbent_degradation", "process_run"}:
        return [{
            "classification": "engineering_assumption",
            "statement": "A steady-state engineering-accounting sequence is used with only explicitly supplied values.",
            "limitation": "No kinetics, breakthrough, dynamic behavior, degradation model, or validated digital twin is inferred.",
        }]
    if calculation_type in {"carbon_accounting", "emissions", "capture_optimization", "economics"}:
        return [{
            "classification": "engineering_assumption",
            "statement": "Only explicit, traceable Master Prompt 3 inputs are used.",
            "limitation": "Unvalidated process models and invented factors remain unavailable.",
        }]
    return [{
        "classification": "engineering_assumption",
        "statement": "Preliminary equipment sizing remains unavailable until geometry and an applicable sourced sizing method are explicit.",
        "limitation": "No arbitrary design factor or equipment capacity is used.",
    }]


def sources_for(calculation_type: str) -> list[dict[str, str]]:
    if calculation_type in {"process_basis", "mass_balance", "co2_capture"}:
        return _base_sources()
    if calculation_type in {"carbon_accounting", "emissions", "capture_optimization", "economics"}:
        return [{
            "reference": "Explicit user-supplied or registered MP3 inputs",
            "source_id": "MP3-METHOD-1",
            "purpose": f"{calculation_type} accounting foundation",
            "limitations": "No factor, price, baseline, or optimization model is invented.",
        }]
    if calculation_type in {"adsorbent_working_capacity", "adsorbent_inventory"}:
        return [{
            "reference": "Versioned project engineering design basis",
            "source_id": "MP7-ADB-1",
            "purpose": "Adsorbent working-capacity and preliminary inventory accounting",
            "limitations": "Each input retains its source classification, evidence reference, and verification state.",
        }]
    if calculation_type in {"adsorption_cycle", "regeneration_cycle", "adsorbent_degradation", "process_run"}:
        return [{
            "reference": "Explicit project scenario, design-basis, and analysis inputs",
            "source_id": "EC-PROCESS-1",
            "purpose": "Executable steady-state engineering-core accounting",
            "limitations": "Unverified or missing external scientific inputs remain explicit blockers.",
        }]
    return [{
        "reference": "Deferred method",
        "source_id": "MP2-BLOCKED",
        "purpose": f"Unavailable {calculation_type} method",
        "limitations": "No numerical source or validated applicability range is available in the project.",
    }]


def _composition(snapshot: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    stream = snapshot.get("gas_stream")
    if not isinstance(stream, dict):
        return [], ["gas_stream"], ["No gas stream is selected in the scenario."]
    components = stream.get("components")
    if not isinstance(components, list):
        return [], ["gas_stream.components"], ["Gas-stream component records are unavailable."]

    missing: list[str] = []
    warnings: list[str] = []
    normalized: list[dict[str, Any]] = []
    for component in components:
        code = str(component.get("component_code", "")).strip().casefold()
        value = _decimal(component.get("value"))
        unit = _normalize_unit(component.get("unit"))
        factor = FRACTION_FACTORS.get(unit)
        if not code:
            continue
        if value is None:
            missing.append(f"components.{code}.value")
            continue
        if value < 0:
            missing.append(f"components.{code}.value")
            warnings.append(f"Component {code} value is negative.")
            continue
        if factor is None:
            missing.append(f"components.{code}.unit")
            warnings.append(f"Unsupported or missing mass-fraction unit for component {code}.")
            continue
        fraction = value * factor
        if fraction > 1:
            warnings.append(f"Component {code} mass fraction exceeds 1.000000.")
            missing.append(f"components.{code}.value")
            continue
        normalized.append({"component_code": code, "value": _decimal_text(value), "fraction": _decimal_text(fraction)})
    return normalized, list(dict.fromkeys(missing)), warnings


def calculate_process_basis(snapshot: dict[str, Any]) -> dict[str, Any]:
    _, missing, warnings = _composition(snapshot)
    stream = snapshot.get("gas_stream")
    if not isinstance(stream, dict):
        missing.append("gas_stream")
    elif not stream.get("composition_basis") or stream.get("composition_basis") == "unknown":
        missing.append("gas_stream.composition_basis")
        warnings.append("Composition basis is unknown.")
    return _blocked_response("process_basis", snapshot, list(dict.fromkeys(missing)), warnings) if missing else {
        "calculation_type": "process_basis",
        "status": "ready",
        "missing_inputs": [],
        "warnings": warnings,
        "results": {
            "composition_basis": stream["composition_basis"],
            "preliminary_state": "Component mass-fraction inputs are structurally consistent.",
        },
        "method": method_for("process_basis"),
        "assumptions": assumptions_for("process_basis"),
        "sources": sources_for("process_basis"),
    }


def calculate_mass_balance(snapshot: dict[str, Any]) -> dict[str, Any]:
    components, missing, warnings = _composition(snapshot)
    stream = snapshot.get("gas_stream")
    if not isinstance(stream, dict):
        missing.append("gas_stream")
    else:
        conditions = stream.get("conditions") or {}
        flow = conditions.get("gas_flow_rate") if isinstance(conditions, dict) else None
        if not isinstance(flow, dict):
            missing.append("conditions.gas_flow_rate")
        else:
            flow_value = _decimal(flow.get("value"))
            flow_unit = _normalize_unit(flow.get("unit"))
            flow_factor = FLOW_TO_KG_S.get(flow_unit)
            if flow_value is None or flow_value <= 0:
                missing.append("conditions.gas_flow_rate.value")
                warnings.append("Gas flow rate must be positive.")
            elif flow_factor is None:
                missing.append("conditions.gas_flow_rate.unit")
                warnings.append("Unsupported or missing gas flow unit.")
            else:
                total_kg_s = flow_value * flow_factor
                basis = stream.get("composition_basis")
                if basis not in {"wet", "dry"}:
                    missing.append("gas_stream.composition_basis")
                    warnings.append("Composition basis must be wet or dry.")
                if not missing:
                    fraction_sum = sum(Decimal(item["fraction"]) for item in components)
                    if abs(fraction_sum - Decimal("1")) > Decimal("0.000001"):
                        missing.append("component_mass_fraction_sum")
                        warnings.append(
                            f"Component mass fractions sum to {fraction_sum:.6f}, not 1.000000."
                        )
                    else:
                        component_flows = [
                            {
                                "component_code": item["component_code"],
                                "mass_flow_kg_s": _decimal_text(total_kg_s * Decimal(item["fraction"])),
                            }
                            for item in components
                        ]
                        molar_masses = _analysis(snapshot).get("molar_masses")
                        molar_rows: list[dict[str, str]] = []
                        total_molar_flow: Decimal | None = None
                        if isinstance(molar_masses, dict):
                            molar_values: list[tuple[str, Decimal, Decimal]] = []
                            for item in components:
                                molecular_weight = molar_masses.get(item["component_code"])
                                if not isinstance(molecular_weight, dict):
                                    continue
                                molecular_weight_value = _decimal(molecular_weight.get("value"))
                                molecular_weight_unit = _normalize_unit(molecular_weight.get("unit"))
                                if molecular_weight_value is None or molecular_weight_value <= 0 or molecular_weight_unit not in {"kg/kmol", "g/mol"}:
                                    continue
                                kg_per_mol = molecular_weight_value / Decimal("1000")
                                fraction = Decimal(item["fraction"])
                                molar_fraction_basis = fraction / kg_per_mol
                                molar_values.append((item["component_code"], fraction, molar_fraction_basis))
                            if len(molar_values) == len(components):
                                molar_basis_sum = sum((row[2] for row in molar_values), Decimal("0"))
                                if molar_basis_sum > 0:
                                    total_molar_flow = total_kg_s * molar_basis_sum / Decimal("1000")
                                    for code, _, molar_basis in molar_values:
                                        mole_fraction = molar_basis / molar_basis_sum
                                        molar_rows.append({
                                            "component_code": code,
                                            "mole_fraction": _decimal_text(mole_fraction),
                                            "molar_flow_kmol_s": _decimal_text(total_molar_flow * mole_fraction),
                                        })
                        return {
                            "calculation_type": "mass_balance",
                            "status": "ready",
                            "missing_inputs": [],
                            "warnings": warnings,
                            "results": {
                                "composition_basis": basis,
                                "total_gas_mass_flow_kg_s": _decimal_text(total_kg_s),
                                "component_mass_flows_kg_s": component_flows,
                                "component_molar_data": molar_rows,
                                "total_molar_flow_kmol_s": (
                                    _decimal_text(total_molar_flow)
                                    if total_molar_flow is not None
                                    else None
                                ),
                                "component_fraction_sum": _decimal_text(fraction_sum),
                                "closure_absolute": _decimal_text(abs(fraction_sum - Decimal("1"))),
                                "closure_tolerance": "0.000001",
                            },
                            "method": method_for("mass_balance"),
                            "assumptions": assumptions_for("mass_balance"),
                            "sources": sources_for("mass_balance"),
                        }
    return _blocked_response("mass_balance", snapshot, list(dict.fromkeys(missing)), warnings)


def calculate_co2_capture(snapshot: dict[str, Any]) -> dict[str, Any]:
    mass_result = calculate_mass_balance(snapshot)
    if mass_result["status"] != "ready":
        return _blocked_response(
            "co2_capture",
            snapshot,
            ["co2_mass_flow"] + mass_result["missing_inputs"],
            mass_result["warnings"] + ["CO2 capture requires a closed component mass balance."],
        )
    co2_row = next(
        (
            row
            for row in mass_result["results"]["component_mass_flows_kg_s"]
            if row["component_code"] == "co2"
        ),
        None,
    )
    if co2_row is None:
        return _blocked_response(
            "co2_capture",
            snapshot,
            ["components.co2.value"],
            ["No CO2 component is present."],
        )
    overrides = snapshot.get("operating_overrides") or {}
    capture = overrides.get("co2_capture_fraction")
    if capture is None:
        capture = overrides.get("capture_fraction")
    if not isinstance(capture, dict):
        return _blocked_response(
            "co2_capture",
            snapshot,
            ["operating_overrides.co2_capture_fraction"],
            ["No explicit CO2 capture fraction is supplied."],
        )
    capture_value = _decimal(capture.get("value"))
    capture_unit = _normalize_unit(capture.get("unit"))
    capture_factor = FRACTION_FACTORS.get(capture_unit)
    if capture_value is None or capture_factor is None or capture_value < 0:
        return _blocked_response(
            "co2_capture",
            snapshot,
            ["operating_overrides.co2_capture_fraction.value/unit"],
            ["Capture fraction must be a non-negative fraction or percentage."],
        )
    fraction = capture_value * capture_factor
    if fraction > 1:
        return _blocked_response(
            "co2_capture",
            snapshot,
            ["operating_overrides.co2_capture_fraction.value"],
            ["Capture fraction exceeds 1.000000."],
        )
    inlet = Decimal(co2_row["mass_flow_kg_s"])
    captured = inlet * fraction
    outlet = inlet - captured
    product_flow = captured
    product_override = snapshot.get("operating_overrides", {}).get("co2_product_mass_flow")
    if isinstance(product_override, dict):
        product_value = _decimal(product_override.get("value"))
        product_unit = _normalize_unit(product_override.get("unit"))
        product_factor = {"kg/s": Decimal("1"), "kg/h": Decimal("1") / Decimal("3600"), "t/h": Decimal("1000") / Decimal("3600")}
        if product_value is None or product_unit not in product_factor:
            return _blocked_response("co2_capture", snapshot, ["operating_overrides.co2_product_mass_flow.value/unit"], ["Product flow must use kg/s, kg/h, or t/h."])
        product_flow = product_value * product_factor[product_unit]
        if product_flow < 0 or product_flow > captured:
            return _blocked_response("co2_capture", snapshot, ["operating_overrides.co2_product_mass_flow.value"], ["Product CO2 flow cannot be negative or exceed captured CO2."])
    recovery_fraction = product_flow / inlet if inlet > 0 else Decimal("0")
    product_composition = _analysis(snapshot).get("co2_product_composition")
    product_purity: dict[str, str] | None = None
    if isinstance(product_composition, dict) and "co2" in product_composition:
        co2_product = product_composition.get("co2")
        if isinstance(co2_product, dict):
            purity_value = _decimal(co2_product.get("value"))
            purity_unit = _normalize_unit(co2_product.get("unit"))
            purity_factor = FRACTION_FACTORS.get(purity_unit)
            if purity_value is not None and purity_factor is not None:
                purity_fraction = purity_value * purity_factor
                if Decimal("0") <= purity_fraction <= Decimal("1"):
                    product_purity = {
                        "co2_purity_fraction": _decimal_text(purity_fraction),
                        "co2_purity_percent": _decimal_text(purity_fraction * Decimal("100")),
                    }
    co2_closure_absolute = abs((captured + outlet) - inlet)
    return {
        "calculation_type": "co2_capture",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "This is a single-pass steady-state CO2 mass-accounting result, not a validated process performance claim."
        ],
        "results": {
            "inlet_co2_mass_flow_kg_s": _decimal_text(inlet),
            "capture_fraction": _decimal_text(fraction),
            "captured_co2_mass_flow_kg_s": _decimal_text(captured),
            "outlet_co2_mass_flow_kg_s": _decimal_text(outlet),
            "co2_recovery_fraction": _decimal_text(recovery_fraction),
            "co2_removal_efficiency_percent": _decimal_text(fraction * Decimal("100")),
            "co2_product_flow_kg_s": _decimal_text(product_flow),
            "uncaptured_co2_mass_flow_kg_s": _decimal_text(outlet),
            "co2_balance_closure_kg_s": _decimal_text(co2_closure_absolute),
            "co2_balance_tolerance_kg_s": "0.000001",
            "co2_product_purity": product_purity,
        },
        "method": method_for("co2_capture"),
        "assumptions": assumptions_for("co2_capture"),
        "sources": sources_for("co2_capture"),
    }


def _energy_value(container: dict[str, Any], key: str) -> tuple[Decimal | None, str | None]:
    value = container.get(key)
    if not isinstance(value, dict):
        return None, f"{key}"
    number = _decimal(value.get("value"))
    unit = str(value.get("unit") or "").strip()
    if number is None or not unit:
        return None, f"{key}.value/unit"
    return number, None


def calculate_energy_balance(snapshot: dict[str, Any]) -> dict[str, Any]:
    energy = _analysis(snapshot).get("energy")
    energy = energy if isinstance(energy, dict) else {}
    missing: list[str] = []
    warnings: list[str] = []
    for required in ("boundary", "reference_states", "heat_loss_or_duty_method"):
        if not isinstance(energy.get(required), str) or not energy.get(required, "").strip():
            missing.append(f"analysis_inputs.energy.{required}")

    duty_kw = Decimal("0")
    terms: list[dict[str, str]] = []
    sensible = energy.get("sensible_terms")
    if not isinstance(sensible, list):
        sensible = []
    for index, term in enumerate(sensible):
        if not isinstance(term, dict):
            missing.append(f"analysis_inputs.energy.sensible_terms.{index}")
            continue
        mass_flow = term.get("mass_flow_kg_s")
        specific_heat = term.get("cp_kj_kg_k")
        temperature_change = term.get("delta_t_k")
        mass_value = _decimal(mass_flow.get("value")) if isinstance(mass_flow, dict) else None
        mass_unit = _normalize_unit(mass_flow.get("unit")) if isinstance(mass_flow, dict) else ""
        cp_value = _decimal(specific_heat.get("value")) if isinstance(specific_heat, dict) else None
        cp_unit = _normalize_unit(specific_heat.get("unit")) if isinstance(specific_heat, dict) else ""
        delta_value = _decimal(temperature_change.get("value")) if isinstance(temperature_change, dict) else None
        delta_unit = _normalize_unit(temperature_change.get("unit")) if isinstance(temperature_change, dict) else ""
        if mass_value is None or mass_value < 0 or mass_unit != "kg/s":
            missing.append(f"analysis_inputs.energy.sensible_terms.{index}.mass_flow_kg_s")
        if cp_value is None or cp_value <= 0 or cp_unit not in {"kj/kg k", "kj/kg k", "j/kg k"}:
            missing.append(f"analysis_inputs.energy.sensible_terms.{index}.cp_kj_kg_k")
        if delta_value is None or delta_unit not in {"k", "degc", "c"}:
            missing.append(f"analysis_inputs.energy.sensible_terms.{index}.delta_t_k")
        if mass_value is not None and cp_value is not None and delta_value is not None:
            cp_kj = cp_value if cp_unit.startswith("kj/") else cp_value / Decimal("1000")
            term_duty = mass_value * cp_kj * delta_value
            duty_kw += term_duty
            terms.append({
                "type": "sensible",
                "duty_kw": _decimal_text(term_duty),
                "sign": "heating" if delta_value >= 0 else "cooling",
            })

    if not sensible:
        missing.append("analysis_inputs.energy.sensible_terms")

    capture = calculate_co2_capture(snapshot)
    captured_kg_s = None
    if capture["status"] == "ready":
        captured_kg_s = _decimal(capture["results"]["captured_co2_mass_flow_kg_s"])
    if captured_kg_s is None or captured_kg_s <= 0:
        missing.append("co2_capture.captured_CO2_flow")
    if missing:
        return _blocked_response("energy_balance", snapshot, list(dict.fromkeys(missing)), warnings)

    captured_tonne_h = captured_kg_s * Decimal("3600") / Decimal("1000")
    specific_mj_tonne = duty_kw * Decimal("3600") / (captured_tonne_h * Decimal("1000"))
    return {
        "calculation_type": "energy_balance",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "Only explicitly supplied sensible-duty terms are calculated.",
            "No heat loss or heat recovery is inferred unless represented by an explicit term.",
        ],
        "results": {
            "total_sensible_heat_duty_kw": _decimal_text(duty_kw),
            "captured_co2_tonne_h": _decimal_text(captured_tonne_h),
            "specific_energy_mj_per_tonne_co2": _decimal_text(specific_mj_tonne),
            "terms": terms,
            "scope": "steady-state sensible-duty accounting",
        },
        "method": {
            "equation": "Q(kW) = mass_flow(kg/s) * cp(kJ/kg-K) * deltaT(K)",
            "specific_energy": "MJ/t CO2 = duty(kW)*3600/(captured t/h*1000)",
            "boundary": energy["boundary"],
            "reference_states": energy["reference_states"],
            "calculation_version": "engineering-core-1.0",
        },
        "assumptions": [{
            "classification": "engineering_assumption",
            "statement": "The result is limited to the explicitly supplied sensible heat terms.",
            "limitation": "Desorption, vaporization, heat losses, heat recovery, and equipment inefficiency require separate verified inputs.",
        }],
        "sources": [{
            "reference": "Explicitly supplied process and property inputs",
            "source_id": "EC-ENERGY-1",
            "purpose": "Sensible energy-duty accounting",
            "limitations": "No heat capacity, enthalpy, or boundary is inferred.",
        }],
    }


def calculate_adsorption_cycle(snapshot: dict[str, Any]) -> dict[str, Any]:
    inventory = calculate_adsorbent_inventory(snapshot)
    working = calculate_adsorbent_working_capacity(snapshot)
    missing: list[str] = []
    if inventory["status"] != "ready":
        missing.extend(inventory["missing_inputs"])
    if working["status"] != "ready":
        missing.extend(working["missing_inputs"])
    if missing:
        return _blocked_response(
            "adsorption_cycle",
            snapshot,
            list(dict.fromkeys(missing)),
            inventory["warnings"] + working["warnings"],
        )
    cycle_time = _basis_number(snapshot, "operating_conditions", "cycle_time")
    cycle_seconds = Decimal(inventory["results"]["cycle_time_s"])
    inventory_kg = Decimal(inventory["results"]["preliminary_adsorbent_inventory_kg"])
    return {
        "calculation_type": "adsorption_cycle",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "Steady-state adsorption cycle accounting only.",
            "Breakthrough, mass-transfer, bed utilization, and cyclic margin are not modeled.",
        ],
        "results": {
            "cycle_time_s": _decimal_text(cycle_seconds),
            "preliminary_adsorbent_inventory_kg": _decimal_text(inventory_kg),
            "working_capacity": working["results"]["working_capacity"],
            "working_capacity_unit": working["results"]["unit"],
        },
        "method": {
            "equation": "inventory = captured_CO2_mass_flow * cycle_time / working_capacity",
            "calculation_version": "engineering-core-1.0",
        },
        "assumptions": assumptions_for("adsorbent_inventory"),
        "sources": sources_for("adsorbent_inventory"),
    }


def calculate_regeneration_cycle(snapshot: dict[str, Any]) -> dict[str, Any]:
    cycle_time, cycle_field = _basis_number(snapshot, "operating_conditions", "cycle_time")
    if cycle_time is None or cycle_field is None or not cycle_field.get("unit"):
        return _blocked_response(
            "regeneration_cycle",
            snapshot,
            ["engineering_design_basis.operating_conditions.cycle_time.value/unit"],
        )
    energy = calculate_energy_balance(snapshot)
    if energy["status"] != "ready":
        return _blocked_response(
            "regeneration_cycle",
            snapshot,
            energy["missing_inputs"],
            energy["warnings"] + ["Regeneration cycle requires a supported heat-duty result."],
        )
    return {
        "calculation_type": "regeneration_cycle",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "Regeneration duty is limited to the supplied sensible-duty terms.",
            "No desorption kinetics or cyclic breakthrough model is applied.",
        ],
        "results": {
            "cycle_time_s": energy["results"].get("cycle_time_s", cycle_field["value"]),
            "total_sensible_heat_duty_kw": energy["results"]["total_sensible_heat_duty_kw"],
            "specific_energy_mj_per_tonne_co2": energy["results"]["specific_energy_mj_per_tonne_co2"],
        },
        "method": {
            "equation": "Use explicit energy terms for regeneration heat duty",
            "calculation_version": "engineering-core-1.0",
        },
        "assumptions": energy["assumptions"],
        "sources": energy["sources"],
    }


def calculate_adsorbent_degradation(snapshot: dict[str, Any]) -> dict[str, Any]:
    adsorbent = _analysis(snapshot).get("adsorbent")
    adsorbent = adsorbent if isinstance(adsorbent, dict) else {}
    missing: list[str] = []
    initial = _decimal(adsorbent.get("initial_capacity"))
    final = _decimal(adsorbent.get("final_capacity"))
    cycles = _decimal(adsorbent.get("cycles"))
    units = str(adsorbent.get("capacity_unit") or "").strip()
    if initial is None or initial <= 0:
        missing.append("analysis_inputs.adsorbent.initial_capacity")
    if final is None or final < 0:
        missing.append("analysis_inputs.adsorbent.final_capacity")
    if cycles is None or cycles <= 0 or cycles != cycles.to_integral_value():
        missing.append("analysis_inputs.adsorbent.cycles")
    if not units:
        missing.append("analysis_inputs.adsorbent.capacity_unit")
    if final is not None and initial is not None and final > initial:
        missing.append("analysis_inputs.adsorbent.final_capacity_not_greater_than_initial")
    if missing:
        return _blocked_response("adsorbent_degradation", snapshot, list(dict.fromkeys(missing)))
    total_loss = initial - final
    loss_fraction = total_loss / initial
    loss_per_cycle = loss_fraction / cycles
    return {
        "calculation_type": "adsorbent_degradation",
        "status": "ready",
        "missing_inputs": [],
        "warnings": ["A linear cycle-average degradation approximation only."],
        "results": {
            "initial_capacity": _decimal_text(initial),
            "final_capacity": _decimal_text(final),
            "capacity_unit": units,
            "cycles": _decimal_text(cycles),
            "capacity_loss_fraction": _decimal_text(loss_fraction),
            "cycle_average_loss_fraction": _decimal_text(loss_per_cycle),
        },
        "method": {
            "equation": "loss_fraction = (initial_capacity - final_capacity) / initial_capacity",
            "calculation_version": "engineering-core-1.0",
        },
        "assumptions": [{
            "classification": "calculated",
            "statement": "Only explicitly supplied measured capacities and cycle count are used.",
            "limitation": "No nonlinear degradation or replacement policy is modeled.",
        }],
        "sources": [{
            "reference": "Explicitly supplied adsorbent measurements",
            "source_id": "EC-DEGRADATION-1",
            "purpose": "Cycle-average capacity-loss calculation",
            "limitations": "Supporting measured capacities and units are required.",
        }],
    }


def calculate_process_chain(snapshot: dict[str, Any]) -> dict[str, Any]:
    stages = [
        "process_basis",
        "mass_balance",
        "co2_capture",
        "adsorbent_working_capacity",
        "adsorbent_inventory",
        "adsorption_cycle",
        "regeneration_cycle",
        "energy_balance",
        "equipment_sizing",
        "emissions",
        "carbon_accounting",
        "economics",
    ]
    unit_operations: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    warnings: list[str] = []
    for stage in stages:
        result = calculate_engineering(stage, snapshot)
        unit_operations[stage] = result
        missing.extend(f"{stage}.{item}" for item in result["missing_inputs"])
        warnings.extend(result["warnings"])

    core = [
        "process_basis",
        "mass_balance",
        "co2_capture",
        "adsorbent_working_capacity",
        "adsorbent_inventory",
        "adsorption_cycle",
        "regeneration_cycle",
        "energy_balance",
        "equipment_sizing",
    ]
    ready = all(unit_operations[stage]["status"] == "ready" for stage in core)
    optional_ready = all(
        unit_operations[stage]["status"] == "ready"
        for stage in ("emissions", "carbon_accounting", "economics")
    )
    return {
        "calculation_type": "process_chain",
        "status": "ready" if ready and optional_ready else "blocked",
        "missing_inputs": list(dict.fromkeys(missing)),
        "warnings": list(dict.fromkeys(warnings + [
            "The chain is a transparent steady-state engineering sequence.",
            "Ready unit-operation results do not constitute industrial validation.",
            "The exploratory Phase 5 ML model is not used as a validated adsorption correlation.",
        ])),
        "results": {
            "stages": unit_operations,
            "core_ready": ready,
            "optional_impact_and_economics_ready": optional_ready,
        },
        "method": {
            "sequence": stages,
            "dependency_rule": "Each stage consumes the scenario snapshot and previous supported stage outputs.",
            "calculation_version": "phase6-process-chain-1.0",
        },
        "assumptions": [{
            "classification": "engineering_assumption",
            "statement": "The chain uses only existing explicit and supported calculation methods.",
            "limitation": "Unsupported correlations remain blocked and no process-scale certification is claimed.",
        }],
        "sources": [{
            "reference": "Existing Phase 2, Phase 3, and Phase 6 calculation services",
            "source_id": "PHASE6-PROCESS-CHAIN-1",
            "purpose": "Connected process-design sequence",
            "limitations": "External evidence and validated correlations remain required.",
        }],
    }


def calculate_process_run(snapshot: dict[str, Any]) -> dict[str, Any]:
    mass = calculate_mass_balance(snapshot)
    capture = calculate_co2_capture(snapshot)
    unit_operations: dict[str, dict[str, Any]] = {
        "mass_balance": mass,
        "co2_capture": capture,
    }
    missing: list[str] = []
    warnings: list[str] = []
    for name, result in unit_operations.items():
        missing.extend(result["missing_inputs"])
        warnings.extend(result["warnings"])

    if mass["status"] == "ready" and capture["status"] == "ready":
        component_balance = mass["results"]["component_fraction_sum"]
        closure = mass["results"]["closure_absolute"]
        unit_operations["validation"] = {
            "status": "ready",
            "component_fraction_sum": component_balance,
            "closure_absolute": closure,
            "closure_tolerance": "0.000001",
        }
        if abs(Decimal(component_balance) - Decimal("1")) > Decimal("0.000001"):
            missing.append("process_run.component_balance")

    status = "ready" if mass["status"] == "ready" and capture["status"] == "ready" else "blocked"
    return {
        "calculation_type": "process_run",
        "status": status,
        "missing_inputs": list(dict.fromkeys(missing)),
        "warnings": list(dict.fromkeys(warnings + [
            "Steady-state executable process accounting only.",
            "No dynamic simulation or validated digital twin is claimed.",
        ])),
        "results": unit_operations,
        "method": {
            "sequence": ["validate composition", "close mass balance", "calculate inlet/outlet CO2"],
            "calculation_version": "engineering-core-1.0",
            "scope": "steady-state material accounting",
        },
        "assumptions": assumptions_for("process_run"),
        "sources": sources_for("process_run"),
    }


def calculate_equipment_sizing(snapshot: dict[str, Any]) -> dict[str, Any]:
    equipment = _analysis(snapshot).get("equipment")
    equipment = equipment if isinstance(equipment, dict) else {}
    equipment_type = str(equipment.get("type") or "").strip().casefold()
    missing: list[str] = []
    results: dict[str, Any] = {}
    warnings: list[str] = []

    def mapped(key: str) -> tuple[Decimal | None, str]:
        value = equipment.get(key)
        if not isinstance(value, dict):
            return None, ""
        return _decimal(value.get("value")), str(value.get("unit") or "").strip()

    if equipment_type in {"adsorption_column", "adsorber"}:
        flow, flow_unit = mapped("volumetric_flow")
        velocity, velocity_unit = mapped("superficial_velocity")
        bed_height, height_unit = mapped("bed_height")
        if flow is None or _normalize_unit(flow_unit) not in {"m3/s", "m3/h"}:
            missing.append("equipment.volumetric_flow.value/unit")
        if velocity is None or _normalize_unit(velocity_unit) != "m/s":
            missing.append("equipment.superficial_velocity.value/unit")
        if flow is not None and velocity is not None:
            flow_m3_s = flow if _normalize_unit(flow_unit) == "m3/s" else flow / Decimal("3600")
            if flow_m3_s <= 0 or velocity <= 0:
                missing.append("equipment.adsorption_column.positive_flow_and_velocity")
            else:
                area = flow_m3_s / velocity
                pi = Decimal("3.1415926535897932384626433832795")
                diameter = (Decimal("4") * area / pi).sqrt()
                results["cross_section_area_m2"] = _decimal_text(area)
                results["diameter_m"] = _decimal_text(diameter)
                if bed_height is not None and _normalize_unit(height_unit) == "m":
                    if bed_height <= 0:
                        missing.append("equipment.bed_height.positive")
                    else:
                        results["bed_volume_m3"] = _decimal_text(area * bed_height)
                else:
                    missing.append("equipment.bed_height.value/unit")
    elif equipment_type in {"heat_exchanger", "exchanger"}:
        duty, duty_unit = mapped("duty")
        overall_u, u_unit = mapped("overall_heat_transfer_coefficient")
        delta_t, dt_unit = mapped("log_mean_temperature_difference")
        if duty is None or _normalize_unit(duty_unit) != "kw":
            missing.append("equipment.duty.value/unit")
        if overall_u is None or _normalize_unit(u_unit) not in {"w/m2 k", "kw/m2 k"}:
            missing.append("equipment.overall_heat_transfer_coefficient.value/unit")
        if delta_t is None or _normalize_unit(dt_unit) not in {"k", "degc", "c"}:
            missing.append("equipment.log_mean_temperature_difference.value/unit")
        if not missing:
            if duty <= 0 or overall_u <= 0 or delta_t <= 0:
                missing.append("equipment.heat_exchanger.positive_duty_u_delta_t")
                return _blocked_response("equipment_sizing", snapshot, list(dict.fromkeys(missing)), warnings)
            u_w = overall_u if _normalize_unit(u_unit) == "w/m2 k" else overall_u * Decimal("1000")
            area = duty * Decimal("1000") / (u_w * delta_t)
            results["heat_transfer_area_m2"] = _decimal_text(area)
    elif equipment_type == "compressor":
        flow, flow_unit = mapped("volumetric_flow")
        p_in, p_in_unit = mapped("pressure_in")
        p_out, p_out_unit = mapped("pressure_out")
        efficiency, efficiency_unit = mapped("efficiency")
        if flow is None or _normalize_unit(flow_unit) != "m3/s":
            missing.append("equipment.volumetric_flow.value/unit")
        if p_in is None or p_out is None or _normalize_unit(p_in_unit) != "bar" or _normalize_unit(p_out_unit) != "bar":
            missing.append("equipment.pressure_in_out.value/unit")
        if efficiency is None or _normalize_unit(efficiency_unit) not in {"fraction", "percent", "%"}:
            missing.append("equipment.efficiency.value/unit")
        if not missing:
            eff_fraction = efficiency if _normalize_unit(efficiency_unit) == "fraction" else efficiency / Decimal("100")
            if eff_fraction <= 0 or eff_fraction > 1 or p_out <= p_in or flow <= 0:
                missing.append("equipment.compressor_physical_range")
            else:
                ideal_kw = flow * (p_out - p_in) * Decimal("100000") / Decimal("1000") / eff_fraction
                results["shaft_power_kw_preliminary"] = _decimal_text(ideal_kw)
    elif equipment_type == "pump":
        flow, flow_unit = mapped("volumetric_flow")
        density, density_unit = mapped("density")
        head, head_unit = mapped("head")
        efficiency, efficiency_unit = mapped("efficiency")
        if flow is None or _normalize_unit(flow_unit) != "m3/s":
            missing.append("equipment.volumetric_flow.value/unit")
        if density is None or _normalize_unit(density_unit) != "kg/m3":
            missing.append("equipment.density.value/unit")
        if head is None or _normalize_unit(head_unit) != "m":
            missing.append("equipment.head.value/unit")
        if efficiency is None or _normalize_unit(efficiency_unit) not in {"fraction", "percent", "%"}:
            missing.append("equipment.efficiency.value/unit")
        if not missing:
            eff_fraction = efficiency if _normalize_unit(efficiency_unit) == "fraction" else efficiency / Decimal("100")
            if eff_fraction <= 0 or eff_fraction > 1 or flow < 0 or density <= 0 or head < 0:
                missing.append("equipment.pump_physical_range")
            else:
                power_kw = density * Decimal("9.80665") * head * flow / eff_fraction / Decimal("1000")
                results["hydraulic_power_kw_preliminary"] = _decimal_text(power_kw)
    else:
        missing.append("equipment.type.supported_type")
        warnings.append("Supported preliminary types are adsorption_column, heat_exchanger, compressor, and pump.")

    if missing:
        return _blocked_response("equipment_sizing", snapshot, list(dict.fromkeys(missing)), warnings)
    return {
        "calculation_type": "equipment_sizing",
        "status": "ready",
        "missing_inputs": [],
        "warnings": ["Preliminary sizing only; no final mechanical design, pressure-rating, safety, or vendor design margin is included."],
        "results": {
            **results,
            "validation_status": "preliminary_not_certified",
            "applicable_operating_range": {
                "equipment_type": equipment_type,
                "status": "limited to explicit positive inputs and stated preliminary equations",
                "certified_range": None,
                "missing_design_evidence": [
                    "pressure rating",
                    "materials of construction",
                    "corrosion allowance",
                    "safety factor",
                    "vendor qualification",
                ],
            },
        },
        "method": {
            "equipment_type": equipment_type,
            "calculation_version": "engineering-core-1.0",
            "scope": "steady-state preliminary sizing",
        },
        "assumptions": [{
            "classification": "engineering_assumption",
            "statement": "All geometry and operating inputs are explicitly supplied.",
            "limitation": "This is not a final equipment design or pressure-vessel calculation.",
        }],
        "sources": [{
            "reference": "Explicitly supplied equipment inputs",
            "source_id": "EC-EQUIPMENT-1",
            "purpose": "Preliminary equipment sizing",
            "limitations": "Method validity, corrosion, safety factors, and vendor limits remain external.",
        }],
    }


def _design_basis_field(
    snapshot: dict[str, Any],
    section_name: str,
    field_name: str,
) -> dict[str, Any] | None:
    basis = snapshot.get("engineering_design_basis")
    if not isinstance(basis, dict):
        return None
    sections = basis.get("sections")
    if not isinstance(sections, dict):
        return None
    section = sections.get(section_name)
    if not isinstance(section, dict):
        return None
    field = section.get(field_name)
    return field if isinstance(field, dict) else None


def _basis_number(
    snapshot: dict[str, Any],
    section_name: str,
    field_name: str,
) -> tuple[Decimal | None, dict[str, Any] | None]:
    field = _design_basis_field(snapshot, section_name, field_name)
    if field is None:
        return None, None
    value = _decimal(field.get("value"))
    return value, field


def _basis_provenance_sources(
    snapshot: dict[str, Any],
    input_fields: list[tuple[str, str, str]],
) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    for section, field_name, label in input_fields:
        field = _design_basis_field(snapshot, section, field_name)
        if field is None:
            continue
        sources.append(
            {
                "input": label,
                "value": field.get("value"),
                "unit": field.get("unit"),
                "source_classification": field.get("source_classification"),
                "verification_status": field.get("status"),
                "scientific_parameter_id": field.get("scientific_parameter_id"),
                "source_reference": field.get("source_reference"),
                "doi": field.get("doi"),
                "document_identifier": field.get("document_identifier"),
                "source_url": field.get("source_url"),
                "source_location": field.get("source_location"),
                "acquisition_method": field.get("acquisition_method"),
            }
        )
    return sources


def _scenario_provenance_sources(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    gas_stream = snapshot.get("gas_stream")
    if isinstance(gas_stream, dict):
        components = gas_stream.get("components")
        if isinstance(components, list):
            for component in components:
                if isinstance(component, dict):
                    sources.append(
                        {
                            "input": f"gas_stream.components.{component.get('component_code', 'unknown')}",
                            "value": component.get("value"),
                            "unit": component.get("unit"),
                            "unit_source": component.get("unit_source"),
                            "source_classification": component.get("data_classification"),
                            "verification_status": component.get("verification_status"),
                            "source_reference": component.get("source_reference")
                            or gas_stream.get("source_reference"),
                            "dataset_lineage": gas_stream.get("dataset_lineage"),
                        }
                    )
        conditions = gas_stream.get("conditions")
        if isinstance(conditions, dict):
            for name, value in conditions.items():
                if isinstance(value, dict) and value.get("value") is not None:
                    sources.append(
                        {
                            "input": f"gas_stream.conditions.{name}",
                            "value": value.get("value"),
                            "unit": value.get("unit"),
                            "unit_source": value.get("unit_source"),
                            "source_classification": value.get("data_classification"),
                            "verification_status": value.get("verification_status"),
                            "source_reference": value.get("source_reference")
                            or gas_stream.get("source_reference"),
                        }
                    )
    overrides = snapshot.get("operating_overrides")
    if isinstance(overrides, dict):
        for name, value in overrides.items():
            if isinstance(value, dict):
                sources.append(
                    {
                        "input": f"operating_overrides.{name}",
                        "value": value.get("value"),
                        "unit": value.get("unit"),
                        "unit_source": value.get("unit_source"),
                        "source_classification": value.get("data_classification"),
                        "verification_status": value.get("verification_status"),
                        "source_reference": value.get("source_reference"),
                    }
                )
    return sources


def calculate_adsorbent_working_capacity(snapshot: dict[str, Any]) -> dict[str, Any]:
    adsorption, adsorption_field = _basis_number(
        snapshot, "adsorbent", "adsorption_capacity"
    )
    regeneration, regeneration_field = _basis_number(
        snapshot, "adsorbent", "regeneration_capacity"
    )
    missing: list[str] = []
    if adsorption is None:
        missing.append("engineering_design_basis.adsorbent.adsorption_capacity.value")
    if regeneration is None:
        missing.append("engineering_design_basis.adsorbent.regeneration_capacity.value")
    warnings: list[str] = []
    if adsorption_field is None or not str(adsorption_field.get("unit") or "").strip():
        missing.append("engineering_design_basis.adsorbent.adsorption_capacity.unit")
    if regeneration_field is None or not str(regeneration_field.get("unit") or "").strip():
        missing.append("engineering_design_basis.adsorbent.regeneration_capacity.unit")
    if missing:
        return _blocked_response(
            "adsorbent_working_capacity",
            snapshot,
            list(dict.fromkeys(missing)),
        )
    if (
        adsorption is None
        or regeneration is None
        or adsorption_field is None
        or regeneration_field is None
    ):
        return _blocked_response(
            "adsorbent_working_capacity",
            snapshot,
            ["adsorbent_capacity_inputs"],
        )
    adsorption_unit = str(adsorption_field["unit"]).strip()
    regeneration_unit = str(regeneration_field["unit"]).strip()
    adsorption_canonical, adsorption_error = capacity_to_mol_per_kg(adsorption, adsorption_unit)
    regeneration_canonical, regeneration_error = capacity_to_mol_per_kg(regeneration, regeneration_unit)
    if adsorption_error or regeneration_error:
        return _blocked_response(
            "adsorbent_working_capacity",
            snapshot,
            [f"adsorbent_capacity_unit:{adsorption_error or regeneration_error}"],
            ["Only supported capacity units can be compared; unknown or ambiguous units are blocked."],
        )
    if adsorption_canonical <= 0 or regeneration_canonical < 0:
        return _blocked_response(
            "adsorbent_working_capacity",
            snapshot,
            ["adsorbent_capacity_physical_range"],
            ["Adsorption capacity must be positive and regeneration capacity non-negative."],
        )
    if regeneration_canonical > adsorption_canonical:
        return _blocked_response(
            "adsorbent_working_capacity",
            snapshot,
            ["regeneration_capacity_not_greater_than_adsorption_capacity"],
            ["Regenerated loading exceeds adsorption loading on the same stated basis."],
        )
    working_capacity = adsorption_canonical - regeneration_canonical
    if working_capacity == 0:
        return _blocked_response(
            "adsorbent_working_capacity",
            snapshot,
            ["positive_working_capacity"],
            ["Adsorption and regeneration capacities produce zero working capacity."],
        )
    input_fields = [adsorption_field, regeneration_field]
    for field in input_fields:
        if field.get("status") != "verified":
            warnings.append(
                "At least one capacity input is not directly source-verified; this result is preliminary."
            )
            break
    return {
        "calculation_type": "adsorbent_working_capacity",
        "status": "ready",
        "missing_inputs": [],
        "warnings": warnings
        + ["Working capacity is a subtraction only and does not establish cyclic pilot performance."],
        "results": {
            "adsorption_capacity": _decimal_text(adsorption_canonical),
            "regeneration_capacity": _decimal_text(regeneration_canonical),
            "working_capacity": _decimal_text(working_capacity),
            "unit": "mol/kg",
            "original_adsorption_capacity": _decimal_text(adsorption),
            "original_regeneration_capacity": _decimal_text(regeneration),
            "original_adsorption_unit": adsorption_unit,
            "original_regeneration_unit": regeneration_unit,
            "evidence_statuses": [
                adsorption_field.get("status", "missing"),
                regeneration_field.get("status", "missing"),
            ],
        },
        "method": method_for("adsorbent_working_capacity"),
        "assumptions": assumptions_for("adsorbent_working_capacity"),
        "sources": sources_for("adsorbent_working_capacity")
        + _basis_provenance_sources(
            snapshot,
            [
                ("adsorbent", "adsorption_capacity", "adsorption_capacity"),
                ("adsorbent", "regeneration_capacity", "regeneration_capacity"),
            ],
        ),
    }


def calculate_adsorbent_inventory(snapshot: dict[str, Any]) -> dict[str, Any]:
    capacity = calculate_adsorbent_working_capacity(snapshot)
    if capacity["status"] != "ready":
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            capacity["missing_inputs"],
            capacity["warnings"],
        )
    unit = _normalize_unit(capacity["results"]["unit"])
    if unit != "mol/kg":
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            ["engineering_design_basis.adsorbent.working_capacity.canonical_unit"],
            capacity["warnings"] + ["Inventory requires an explicitly converted mol/kg working capacity."],
        )
    cycle_time_value, cycle_time_field = _basis_number(
        snapshot, "operating_conditions", "cycle_time"
    )
    if cycle_time_value is None:
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            ["engineering_design_basis.operating_conditions.cycle_time.value"],
        )
    if cycle_time_field is None or not cycle_time_field.get("unit"):
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            ["engineering_design_basis.operating_conditions.cycle_time.unit"],
        )
    cycle_unit = _normalize_unit(str(cycle_time_field["unit"]))
    cycle_factors = {
        "s": Decimal("1"),
        "sec": Decimal("1"),
        "second": Decimal("1"),
        "seconds": Decimal("1"),
        "min": Decimal("60"),
        "minute": Decimal("60"),
        "minutes": Decimal("60"),
        "h": Decimal("3600"),
        "hr": Decimal("3600"),
        "hour": Decimal("3600"),
        "hours": Decimal("3600"),
    }
    if cycle_time_value <= 0 or cycle_unit not in cycle_factors:
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            ["engineering_design_basis.operating_conditions.cycle_time.valid_positive_time"],
            ["Cycle time must be positive and use a supported time unit."],
        )
    capture = calculate_co2_capture(snapshot)
    if capture["status"] != "ready":
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            capture["missing_inputs"],
            capture["warnings"] + ["Inventory requires an explicit CO2 capture mass flow."],
        )
    working_capacity_mol_per_kg = Decimal(capacity["results"]["working_capacity"])
    working_capacity_kg_per_kg = working_capacity_mol_per_kg * Decimal("44.01") / Decimal("1000")
    if working_capacity_kg_per_kg <= 0:
        return _blocked_response(
            "adsorbent_inventory",
            snapshot,
            ["engineering_design_basis.adsorbent.working_capacity.positive"],
        )
    cycle_seconds = cycle_time_value * cycle_factors[cycle_unit]
    captured_mass = Decimal(capture["results"]["captured_co2_mass_flow_kg_s"])
    inventory = captured_mass * cycle_seconds / working_capacity_kg_per_kg
    warnings = list(capacity["warnings"])
    warnings.extend(capture["warnings"])
    warnings.append(
        "Preliminary inventory estimate excludes working margins, losses, degradation, hydrodynamics, and equipment constraints."
    )
    if cycle_time_field.get("status") != "verified":
        warnings.append("Cycle-time input is not directly source-verified.")
    return {
        "calculation_type": "adsorbent_inventory",
        "status": "ready",
        "missing_inputs": [],
        "warnings": list(dict.fromkeys(warnings)),
        "results": {
            "captured_co2_mass_flow_kg_s": capture["results"][
                "captured_co2_mass_flow_kg_s"
            ],
            "cycle_time_s": _decimal_text(cycle_seconds),
            "working_capacity_mol_per_kg": capacity["results"]["working_capacity"],
            "working_capacity_kg_co2_per_kg_adsorbent": _decimal_text(working_capacity_kg_per_kg),
            "preliminary_adsorbent_inventory_kg": _decimal_text(inventory),
        },
        "method": method_for("adsorbent_inventory"),
        "assumptions": assumptions_for("adsorbent_inventory"),
        "sources": sources_for("adsorbent_inventory")
        + _basis_provenance_sources(
            snapshot,
            [
                ("adsorbent", "adsorption_capacity", "adsorption_capacity"),
                ("adsorbent", "regeneration_capacity", "regeneration_capacity"),
                ("operating_conditions", "cycle_time", "cycle_time"),
            ],
        )
        + _scenario_provenance_sources(snapshot),
    }


def _analysis(snapshot: dict[str, Any]) -> dict[str, Any]:
    value = snapshot.get("analysis_inputs")
    return value if isinstance(value, dict) else {}


def _rate(value: Any, unit: str | None, factors: dict[str, Decimal]) -> Decimal | None:
    number = _decimal(value)
    normalized = _normalize_unit(unit)
    factor = factors.get(normalized)
    if number is None or factor is None:
        return None
    return number * factor


def _validated_fraction(container: dict[str, Any], key: str) -> tuple[Decimal | None, str | None]:
    value = container.get(key)
    if not isinstance(value, dict):
        return None, f"analysis_inputs.carbon_accounting.{key}"
    number = _decimal(value.get("value"))
    unit = _normalize_unit(value.get("unit"))
    if number is None or unit not in FRACTION_FACTORS:
        return None, f"analysis_inputs.{key}.value/unit"
    fraction = number * FRACTION_FACTORS[unit]
    if fraction < 0 or fraction > 1:
        return None, f"analysis_inputs.carbon_accounting.{key}.value"
    if not str(value.get("source", "")).strip() and not str(value.get("source_reference", "")).strip():
        return None, f"analysis_inputs.carbon_accounting.{key}.source"
    return fraction, None


def calculate_carbon_accounting(snapshot: dict[str, Any]) -> dict[str, Any]:
    capture = calculate_co2_capture(snapshot)
    analysis = _analysis(snapshot)
    carbon = analysis.get("carbon_accounting")
    carbon = carbon if isinstance(carbon, dict) else {}
    missing: list[str] = []
    warnings: list[str] = []

    if capture["status"] != "ready":
        missing.extend(capture["missing_inputs"])
        warnings.append("CO2 capture accounting is not ready.")

    stored, stored_missing = _validated_fraction(carbon, "permanent_storage_fraction")
    recovered, recovered_missing = _validated_fraction(carbon, "recovered_utilized_fraction")
    baseline_input = carbon.get("baseline_reference_kg_co2_s")
    baseline = _decimal(baseline_input.get("value")) if isinstance(baseline_input, dict) else None
    if stored_missing:
        missing.append(stored_missing)
    if recovered_missing:
        missing.append(recovered_missing)
    if baseline is None or baseline < 0:
        missing.append("analysis_inputs.carbon_accounting.baseline_reference_kg_co2_s.value")
    elif _normalize_unit(baseline_input.get("unit")) != "kg co2/s":
        missing.append("analysis_inputs.carbon_accounting.baseline_reference_kg_co2_s.unit")
    elif not str(baseline_input.get("source", "")).strip() and not str(baseline_input.get("source_reference", "")).strip():
        missing.append("analysis_inputs.carbon_accounting.baseline_reference_kg_co2_s.source")
    if stored is not None and recovered is not None and stored + recovered > 1:
        missing.append("analysis_inputs.carbon_accounting.permanent_storage_fraction/recovered_utilized_fraction")
        warnings.append("Permanent storage and recovered/utilized fractions are mutually exclusive and cannot sum above 1.")

    emissions = calculate_emissions(snapshot)
    if emissions["status"] != "ready":
        missing.extend([f"carbon_accounting.indirect_emissions:{item}" for item in emissions["missing_inputs"]])
        warnings.append("Indirect emissions are unavailable until energy and emission-factor inputs are supplied.")
    if missing:
        return _blocked_response("carbon_accounting", snapshot, list(dict.fromkeys(missing)), warnings)

    captured = Decimal(capture["results"]["captured_co2_mass_flow_kg_s"])
    residual = Decimal(capture["results"]["outlet_co2_mass_flow_kg_s"])
    permanently_stored = captured * stored
    recovered_utilized = captured * recovered
    indirect = Decimal(emissions["results"]["indirect_emissions_kg_co2_s"])
    net_avoided = baseline - residual - indirect

    return {
        "calculation_type": "carbon_accounting",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "Captured CO2 is not assumed stored or avoided.",
            "Net avoided CO2 uses an explicitly supplied baseline reference and indirect-emissions result.",
        ],
        "results": {
            "co2_entering_kg_s": capture["results"]["inlet_co2_mass_flow_kg_s"],
            "co2_captured_kg_s": capture["results"]["captured_co2_mass_flow_kg_s"],
            "co2_recovered_or_utilized_kg_s": _decimal_text(recovered_utilized),
            "co2_permanently_stored_kg_s": _decimal_text(permanently_stored),
            "residual_direct_emissions_kg_co2_s": _decimal_text(residual),
            "indirect_emissions_kg_co2_s": _decimal_text(indirect),
            "net_avoided_co2_kg_s": _decimal_text(net_avoided),
            "double_counting_prevented": bool(stored + recovered <= 1),
        },
        "method": {
            "equation": "net avoided CO2 = baseline reference - residual direct emissions - indirect energy emissions",
            "allocation": "permanent storage fraction + recovered/utilized fraction <= 1 of captured CO2",
            "calculation_version": CALCULATION_VERSION,
        },
        "assumptions": [{
            "classification": "user_input",
            "statement": "The baseline reference, destination fractions, and emissions factor are explicit user/registered inputs.",
            "limitation": "Lifecycle boundaries and utilization permanence are not inferred.",
        }],
        "sources": [{
            "reference": "Deferred to explicitly supplied source metadata",
            "source_id": "MP3-CA-1",
            "purpose": "Carbon-accounting boundary",
            "limitations": "No emissions factor or baseline is invented.",
        }],
    }


def calculate_emissions(snapshot: dict[str, Any]) -> dict[str, Any]:
    analysis = _analysis(snapshot)
    emissions = analysis.get("emissions")
    emissions = emissions if isinstance(emissions, dict) else {}
    energy = emissions.get("energy_consumption")
    factor = emissions.get("emission_factor_kg_co2_per_kwh")
    missing: list[str] = []
    warnings: list[str] = []

    energy_kwh_s: Decimal | None = None
    if isinstance(energy, dict):
        energy_value = _decimal(energy.get("value"))
        energy_unit = _normalize_unit(energy.get("unit"))
        energy_factors = {
            "kwh/s": Decimal("1"),
            "kwh/h": Decimal("1") / Decimal("3600"),
        }
        energy_kwh_s = _rate(energy_value, energy_unit, energy_factors)
        if energy_kwh_s is None:
            missing.append("analysis_inputs.emissions.energy_consumption.value/unit")
        elif energy_kwh_s < 0:
            missing.append("analysis_inputs.emissions.energy_consumption.value")
        elif not str(energy.get("source", "")).strip() and not str(energy.get("source_reference", "")).strip():
            missing.append("analysis_inputs.emissions.energy_consumption.source")
    else:
        missing.append("analysis_inputs.emissions.energy_consumption")

    factor_value = _decimal(factor.get("value")) if isinstance(factor, dict) else None
    if factor_value is None or factor_value < 0:
        missing.append("analysis_inputs.emissions.emission_factor_kg_co2_per_kwh.value")
    elif _normalize_unit(factor.get("unit")) != "kg co2/kwh":
        missing.append("analysis_inputs.emissions.emission_factor_kg_co2_per_kwh.unit")
    elif not str(factor.get("source", "")).strip() and not str(factor.get("source_reference", "")).strip():
        missing.append("analysis_inputs.emissions.emission_factor_kg_co2_per_kwh.source")

    if missing:
        return _blocked_response("emissions", snapshot, missing, ["Indirect emissions require an explicit energy consumption and emission factor."])

    indirect = energy_kwh_s * factor_value
    return {
        "calculation_type": "emissions",
        "status": "ready",
        "missing_inputs": [],
        "warnings": ["Indirect emissions are reported only for the stated energy boundary."],
        "results": {
            "energy_consumption_kwh_s": _decimal_text(energy_kwh_s),
            "emission_factor_kg_co2_per_kwh": _decimal_text(factor_value),
            "indirect_emissions_kg_co2_s": _decimal_text(indirect),
        },
        "method": {
            "equation": "indirect emissions = energy consumption (kWh/s) * emission factor (kg CO2/kWh)",
            "calculation_version": CALCULATION_VERSION,
        },
        "assumptions": [{
            "classification": "user_input",
            "statement": "Energy and factor share the user-declared system boundary.",
            "limitation": "No lifecycle database or factor provenance is inferred.",
        }],
        "sources": [{
            "reference": "Explicit user/registered emission factor",
            "source_id": "MP3-EM-1",
            "purpose": "Indirect energy emissions",
            "limitations": "Factor applicability, date, and boundary must be supplied by the user.",
        }],
    }


def calculate_capture_optimization(snapshot: dict[str, Any]) -> dict[str, Any]:
    return _blocked_response(
        "capture_optimization",
        snapshot,
        [
            "optimization.validated_process_model",
            "optimization.objective_function",
            "optimization.decision_variable_bounds",
            "optimization.constraints",
            "optimization.validation_domain",
        ],
        ["Capture optimization is blocked because no validated process model or sourced performance correlation is available."],
    )


def _monetary(value: Any, name: str) -> tuple[Decimal | None, str | None, str | None, str | None, str | None]:
    if not isinstance(value, dict):
        return None, name, None, None, None
    number = _decimal(value.get("value"))
    currency = str(value.get("currency", "")).strip().upper()
    basis = str(value.get("basis", "")).strip()
    date = str(value.get("date", "")).strip()
    source = str(value.get("source", "")).strip()
    if number is None or number < 0:
        return None, f"{name}.value", currency or None, basis or None, date or None
    if not currency or not basis or not date or not source:
        return None, f"{name}.currency/basis/date/source", currency or None, basis or None, date or None
    return number, None, currency, basis, date


def calculate_economics(snapshot: dict[str, Any]) -> dict[str, Any]:
    economics = _analysis(snapshot).get("economics")
    economics = economics if isinstance(economics, dict) else {}
    missing: list[str] = []

    capex, capex_missing, capex_currency, _, _ = _monetary(economics.get("capex"), "analysis_inputs.economics.capex")
    cash_flow, cash_missing, cash_currency, _, _ = _monetary(
        economics.get("annual_net_cash_flow"),
        "analysis_inputs.economics.annual_net_cash_flow",
    )
    lifetime = _decimal(economics.get("project_lifetime_years"))
    discount = _decimal(economics.get("discount_rate_fraction"))
    if capex_missing:
        missing.append(capex_missing)
    if cash_missing:
        missing.append(cash_missing)
    if lifetime is None or lifetime <= 0 or lifetime != lifetime.to_integral_value():
        missing.append("analysis_inputs.economics.project_lifetime_years")
    if discount is None or discount < 0 or discount >= 1:
        missing.append("analysis_inputs.economics.discount_rate_fraction")
    if capex_currency and cash_currency and capex_currency != cash_currency:
        missing.append("analysis_inputs.economics.currency_consistency")

    required_opex_categories = [
        "annual_opex",
        "energy_utility_cost",
        "adsorbent_replacement",
        "maintenance",
        "labor",
    ]
    optional_categories = [
        "co2_transport",
        "co2_utilization",
        "co2_storage",
        "revenue",
        "incentives",
        "carbon_price",
    ]
    for category in required_opex_categories:
        if category in economics:
            _, category_missing, category_currency, _, _ = _monetary(
                economics.get(category),
                f"analysis_inputs.economics.{category}",
            )
            if category_missing:
                missing.append(category_missing)
            elif capex_currency and category_currency != capex_currency:
                missing.append(f"analysis_inputs.economics.{category}.currency")
        else:
            missing.append(f"analysis_inputs.economics.{category}")
    for category in optional_categories:
        if category in economics:
            _, category_missing, category_currency, _, _ = _monetary(
                economics.get(category),
                f"analysis_inputs.economics.{category}",
            )
            if category_missing:
                missing.append(category_missing)
            elif capex_currency and category_currency != capex_currency:
                missing.append(f"analysis_inputs.economics.{category}.currency")

    if missing:
        return _blocked_response("economics", snapshot, list(dict.fromkeys(missing)), [
            "Economics remain blocked until complete, currency-consistent user inputs are supplied.",
        ])

    years = int(lifetime)
    npv = -capex
    cumulative = -capex
    payback_years: Decimal | None = None
    for year in range(1, years + 1):
        discounted = cash_flow / ((Decimal("1") + discount) ** year)
        npv += discounted
        prior = cumulative
        cumulative += cash_flow
        if payback_years is None and cumulative >= 0:
            if cash_flow > 0:
                payback_years = Decimal(year - 1) + (-prior) / cash_flow
            else:
                payback_years = Decimal(year)

    return {
        "calculation_type": "economics",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "Simple constant annual cash-flow NPV/payback screening only.",
            "No equipment-cost correlation or financing correlation was used.",
        ],
        "results": {
            "currency": capex_currency,
            "project_lifetime_years": str(years),
            "discount_rate_fraction": _decimal_text(discount),
            "npv": _decimal_text(npv),
            "payback_years": _decimal_text(payback_years) if payback_years is not None else None,
            "payback_status": "achieved" if payback_years is not None else "not achieved within project lifetime",
        },
        "method": {
            "equation": "NPV = -CAPEX + sum_t[annual net cash flow / (1 + discount rate)^t]",
            "payback": "First year when cumulative annual net cash flow recovers the initial CAPEX",
            "assumption": "Constant annual net cash flow and end-of-year cash flows",
            "calculation_version": CALCULATION_VERSION,
        },
        "assumptions": [{
            "classification": "user_input",
            "statement": "All values and metadata are explicit user inputs.",
            "limitation": "Tax, depreciation, inflation, financing, and escalation are not modeled.",
        }],
        "sources": [{
            "reference": "Explicit user-supplied economic inputs",
            "source_id": "MP3-EC-1",
            "purpose": "Preliminary NPV/payback screening",
            "limitations": "No market price or equipment cost is invented.",
        }],
    }


def calculate_engineering(calculation_type: str, snapshot: dict[str, Any]) -> dict[str, Any]:
    if calculation_type == "process_basis":
        response = calculate_process_basis(snapshot)
    elif calculation_type == "mass_balance":
        response = calculate_mass_balance(snapshot)
    elif calculation_type == "co2_capture":
        response = calculate_co2_capture(snapshot)
    elif calculation_type == "adsorbent_working_capacity":
        response = calculate_adsorbent_working_capacity(snapshot)
    elif calculation_type == "adsorbent_inventory":
        response = calculate_adsorbent_inventory(snapshot)
    elif calculation_type == "adsorption_cycle":
        response = calculate_adsorption_cycle(snapshot)
    elif calculation_type == "regeneration_cycle":
        response = calculate_regeneration_cycle(snapshot)
    elif calculation_type == "adsorbent_degradation":
        response = calculate_adsorbent_degradation(snapshot)
    elif calculation_type == "energy_balance":
        response = calculate_energy_balance(snapshot)
    elif calculation_type == "equipment_sizing":
        response = calculate_equipment_sizing(snapshot)
    elif calculation_type == "process_run":
        response = calculate_process_run(snapshot)
    elif calculation_type == "process_chain":
        response = calculate_process_chain(snapshot)
    elif calculation_type == "carbon_accounting":
        response = calculate_carbon_accounting(snapshot)
    elif calculation_type == "emissions":
        response = calculate_emissions(snapshot)
    elif calculation_type == "capture_optimization":
        response = calculate_capture_optimization(snapshot)
    elif calculation_type == "economics":
        response = calculate_economics(snapshot)
    else:
        raise ValueError("Unsupported calculation type.")
    response["input_hash"] = input_hash(snapshot)
    if calculation_type in {"adsorbent_working_capacity", "adsorbent_inventory"}:
        response["calculation_version"] = "mp7-adsorbent-1.0"
    elif calculation_type == "process_chain":
        response["calculation_version"] = "phase6-process-chain-1.0"
    elif calculation_type in {"carbon_accounting", "emissions", "capture_optimization", "economics"}:
        response["calculation_version"] = "mp3-impact-economics-1.0"
    else:
        response["calculation_version"] = CALCULATION_VERSION
    return response
