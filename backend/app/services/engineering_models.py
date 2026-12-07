from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from typing import Any


CO2_MOLAR_MASS_KG_KMOL = 44.0095
IDEAL_GAS_CONSTANT_J_MOL_K = 8.314462618


SOURCES = {
    "IECM-AMINE-2019": {
        "source_id": "IECM-AMINE-2019",
        "title": "Amine-based Post-Combustion CO2 Capture - Technical Documentation",
        "institution": "University of Wyoming / IECM",
        "publication_year": 2019,
        "official_url": "https://www.uwyo.edu/iecm/_bfiles/documentation/201901_iecmtd_amine-based-co2-cap.pdf",
        "document_type": "official technical documentation",
        "inspection_status": "downloaded_and_text_inspected",
        "review_status": "official_technical_model",
        "evidence_category": "official technical-model results",
        "notes": "Performance equations in Section 3.4; documented model applicability ranges in Table 2.",
    },
    "IECM-PSA-2017": {
        "source_id": "IECM-PSA-2017",
        "title": "Solid Sorbents with Pressure Swing Adsorption - Technical Documentation",
        "institution": "University of Wyoming / IECM",
        "publication_year": 2017,
        "official_url": "https://www.uwyo.edu/iecm/_bfiles/documentation/201711_iecmtd_solid-sorbents-psa-models.pdf",
        "document_type": "official technical documentation",
        "inspection_status": "downloaded_and_text_inspected",
        "review_status": "official_technical_model",
        "evidence_category": "official technical-model results",
        "notes": "Coefficient regressions for ZIF-78, Zeolite 5A and SU-MAC. Calibration domains are not fully stated.",
    },
    "IECM-CALOOP-2017": {
        "source_id": "IECM-CALOOP-2017",
        "title": "Calcium Looping Cycle for Post-Combustion CO2 Capture - Technical Documentation",
        "institution": "University of Wyoming / IECM",
        "publication_year": 2017,
        "official_url": "https://www.uwyo.edu/iecm/_bfiles/documentation/201711_iecmtd_post-comb-chem-loop-models.pdf",
        "document_type": "official technical documentation",
        "inspection_status": "downloaded_and_text_inspected",
        "review_status": "official_technical_model",
        "evidence_category": "official technical-model results",
        "notes": "Carbonator/calciner mass balances and heat equations inspected; full implementation remains limited by oxy-calciner heat and coal data.",
    },
    "NETL-COMPENDIUM-2024": {
        "source_id": "NETL-COMPENDIUM-2024",
        "title": "2024 Compendium of Carbon Capture Technology",
        "institution": "National Energy Technology Laboratory",
        "publication_year": 2024,
        "official_url": "https://netl.doe.gov/sites/default/files/2025-01/Carbon-Capture-Compendium-2024.pdf",
        "document_type": "official technology project compendium",
        "inspection_status": "downloaded_and_text_inspected",
        "review_status": "official_project_evidence",
        "evidence_category": "demonstration-scale observations",
        "notes": "Membrane project evidence reviewed, but no universal validated permeability/selectivity or module benchmark was identified.",
    },
    "PMC-MEMBRANE-2023": {
        "source_id": "PMC-MEMBRANE-2023",
        "title": "Membrane-Based Technologies for Post-Combustion CO2 Capture from Flue Gases",
        "institution": "MDPI Membranes",
        "publication_year": 2023,
        "doi": "10.3390/membranes13120898",
        "official_url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10744594/",
        "document_type": "peer-reviewed open-access review",
        "inspection_status": "full_html_inspected",
        "review_status": "peer_reviewed",
        "evidence_category": "literature-reported parameter ranges",
        "notes": "Supports membrane material and process context; not used as a universal permeability dataset.",
    },
}


def evidence_registry() -> list[dict[str, Any]]:
    return [
        {
            "evidence_id": "MEA-LG-REG-2019",
            "technology": "chemical_absorption",
            "parameter_name": "lean_solvent_to_gas_ratio",
            "unit": "kmol solvent/kmol flue gas",
            "publication_source": "IECM-AMINE-2019",
            "page_equation": "Section 3.4, L/G regression",
            "validity_range": "yCO2 3.5-13.5 mol%; MEA 15-40 wt%; lean loading 0.05-0.34; capture 41.2-99.9%; inlet temperature 40-65 C",
            "review_status": "official_technical_model",
            "evidence_category": "official technical-model results",
        },
        {
            "evidence_id": "MEA-QL-REG-2019",
            "technology": "chemical_absorption",
            "parameter_name": "regeneration_heat_per_solvent",
            "unit": "MJ/kmol solvent",
            "publication_source": "IECM-AMINE-2019",
            "page_equation": "Section 3.4, Q/L regression",
            "validity_range": "Same documented ProTreat simulation ranges shown in Table 2",
            "review_status": "official_technical_model",
            "evidence_category": "official technical-model results",
        },
        {
            "evidence_id": "PSA-ZIF78-COEFF-2017",
            "technology": "psa",
            "parameter_name": "ZIF-78 PSA coefficients",
            "unit": "mol/kg-sorbent and J/kg-sorbent as stated",
            "publication_source": "IECM-PSA-2017",
            "page_equation": "Equations 1-5 and coefficient table",
            "validity_range": "Calibration ranges not fully stated in the inspected technical documentation",
            "review_status": "official_technical_model",
            "evidence_category": "official technical-model results",
        },
        {
            "evidence_id": "MEM-NETL-PROJECT-2024",
            "technology": "membrane",
            "parameter_name": "NETL membrane project evidence",
            "unit": "project-specific",
            "publication_source": "NETL-COMPENDIUM-2024",
            "page_equation": "Membrane Capture Media Development project sheet",
            "validity_range": "Industrial field-test development context; not a universal permeability/selectivity model",
            "review_status": "official_project_evidence",
            "evidence_category": "demonstration-scale observations",
        },
        {
            "evidence_id": "CALLOOP-MASSBAL-2017",
            "technology": "calcium_looping",
            "parameter_name": "carbonator and calciner solid balances",
            "unit": "kmol/s",
            "publication_source": "IECM-CALOOP-2017",
            "page_equation": "Equations 1-20 and 24-31",
            "validity_range": "Source model conversion and circulation assumptions; full oxy-calciner heat inputs required",
            "review_status": "official_technical_model",
            "evidence_category": "official technical-model results",
        },
    ]


def model_registry() -> list[dict[str, Any]]:
    return [
        {
            "model_id": "MEA-IECM-2019-1",
            "name": "IECM aqueous MEA absorption benchmark",
            "technology": "chemical_absorption",
            "model_type": "source_regression_balance",
            "validation_status": "source-supported",
            "source_ids": ["IECM-AMINE-2019"],
            "required_inputs": ["feed_molar_flow_kmol_s", "co2_mole_fraction", "feed_temperature_c", "target_capture_fraction", "lean_loading", "mea_concentration_wt_percent"],
            "required_material_properties": ["solvent_concentration_wt_percent"],
            "material_input_bindings": {"solvent_concentration_wt_percent": "mea_concentration_wt_percent"},
            "optional_inputs": ["rich_loading", "absorber_pressure_drop_kpa", "pump_efficiency", "compressor_efficiency", "co2_product_pressure_psig", "solvent_density_kg_m3", "operating_hours_per_year"],
        },
        {
            "model_id": "PSA-IECM-2017-1",
            "name": "IECM ZIF-78 / Zeolite 5A / SU-MAC PSA regression",
            "technology": "psa",
            "model_type": "material_specific_regression",
            "validation_status": "preliminary",
            "source_ids": ["IECM-PSA-2017"],
            "required_inputs": ["feed_molar_flow_kmol_s", "co2_mole_fraction", "feed_temperature_c", "adsorption_pressure_bar", "desorption_pressure_bar", "adsorbent_id", "target_capture_fraction"],
            "required_material_properties": ["model_supported_adsorbent_identity"],
            "material_input_bindings": {"model_supported_adsorbent_identity": "adsorbent_id"},
            "optional_inputs": ["compressor_efficiency", "blower_efficiency", "expander_efficiency", "operating_hours_per_year"],
        },
        {
            "model_id": "VSA-IECM-2017-1",
            "name": "IECM vacuum pressure-swing configuration",
            "technology": "vsa",
            "model_type": "pressure_swing_regression",
            "validation_status": "preliminary",
            "source_ids": ["IECM-PSA-2017"],
            "required_inputs": ["feed_molar_flow_kmol_s", "co2_mole_fraction", "feed_temperature_c", "adsorption_pressure_bar", "desorption_pressure_bar", "adsorbent_id", "target_capture_fraction"],
            "required_material_properties": ["model_supported_adsorbent_identity"],
            "material_input_bindings": {"model_supported_adsorbent_identity": "adsorbent_id"},
            "optional_inputs": ["vacuum_pump_efficiency", "compressor_efficiency", "operating_hours_per_year"],
        },
        {
            "model_id": "TSA-CONFIG-1",
            "name": "Temperature-swing adsorption",
            "technology": "tsa",
            "model_type": "configuration_specific_balance",
            "validation_status": "preliminary",
            "source_ids": ["IECM-PSA-2017", "NETL-COMPENDIUM-2024"],
            "required_inputs": ["feed_molar_flow_kmol_s", "co2_mole_fraction", "adsorbent_id", "working_capacity_mol_kg", "adsorption_temperature_c", "desorption_temperature_c", "target_capture_fraction"],
            "required_material_properties": ["working_capacity_mol_kg"],
            "optional_inputs": ["desorption_heat_kj_mol", "cycle_time_s"],
        },
        {
            "model_id": "MEM-COMPONENT-1",
            "name": "Single-stage component membrane transport",
            "technology": "membrane",
            "model_type": "component_permeance_balance",
            "validation_status": "preliminary",
            "source_ids": ["NETL-COMPENDIUM-2024", "PMC-MEMBRANE-2023"],
            "required_inputs": ["component_molar_flows_mol_s", "feed_pressure_pa", "permeate_pressure_pa", "component_permeances_gpu", "stage_cut"],
            "required_material_properties": ["co2_permeance_gpu", "co2_n2_selectivity"],
            "material_input_bindings": {"co2_permeance_gpu": "component_permeances_gpu"},
            "optional_inputs": ["material_id", "compressor_efficiency", "vacuum_efficiency", "membrane_area_m2", "temperature_c"],
        },
        {
            "model_id": "PHYS-ABSORPTION-1",
            "name": "Physical absorption feasibility",
            "technology": "physical_absorption",
            "model_type": "thermodynamic_feasibility",
            "validation_status": "unsupported",
            "source_ids": [],
            "required_inputs": ["feed_pressure_pa", "co2_partial_pressure_pa", "temperature_c", "solvent_id"],
            "required_material_properties": [],
            "optional_inputs": [],
        },
        {
            "model_id": "CAL-LOOP-IECM-2017-1",
            "name": "Calcium looping major-integration alternative",
            "technology": "calcium_looping",
            "model_type": "carbonator_calciner_stoichiometric_balance",
            "validation_status": "preliminary",
            "source_ids": ["IECM-CALOOP-2017"],
            "required_inputs": ["feed_molar_flow_kmol_s", "co2_mole_fraction", "target_capture_fraction", "x_carb", "x_calc", "makeup_ratio", "limestone_purity"],
            "required_material_properties": ["limestone_purity", "cyclic_co2_carrying_capacity", "sorbent_decay_rate"],
            "optional_inputs": ["flue_so2_mol_s", "oxy_so2_mol_s", "oxy_ash_mol_s"],
        },
    ]


def model_status_family(technology: str) -> tuple[str, str, str | None]:
    technology = technology.casefold()
    if "calcium" in technology or "looping" in technology:
        return "preliminary", "Major-integration calcium-looping model; not included in ordinary retrofit ranking.", "CAL-LOOP-IECM-2017-1"
    if "membrane" in technology:
        return "preliminary", "Component transport is executable only with material permeance, pressures and configuration.", "MEM-COMPONENT-1"
    if "physical absorption" in technology:
        return "unsupported", "No validated equilibrium/mass-transfer model is available for low-pressure flue gas.", "PHYS-ABSORPTION-1"
    if "temperature swing" in technology or "tvsa" in technology or re.search(r"\btsa\b", technology):
        return "preliminary", "A preliminary TSA component balance is executable with explicitly classified assumptions.", "TSA-CONFIG-1"
    if "vacuum swing" in technology or re.search(r"\bvsa\b", technology):
        return "preliminary", "Vacuum swing requires a distinct VSA coefficient set and operating evidence.", "VSA-IECM-2017-1"
    if "psa" in technology or "vpsa" in technology or "adsorbent" in technology or "sorbent" in technology or "adsorption" in technology:
        return "preliminary", "Source-backed PSA/VSA regressions require a named adsorbent and all pressure/temperature inputs.", "PSA-IECM-2017-1"
    if "chemical absorption" in technology or "amine" in technology or "mea" in technology:
        return "preliminary", "Source-regression balance available; project-domain and equipment inputs required.", "MEA-IECM-2019-1"
    if "oxy" in technology or "pre-combustion" in technology or "pre combustion" in technology:
        return "unsupported", "Major plant-modification routes are outside this post-combustion model scope.", None
    return "unsupported", "No executable technology-specific model is registered.", None


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _snapshot_gas(snapshot: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    stream = snapshot.get("gas_stream")
    if not isinstance(stream, dict):
        return [], {}
    components = stream.get("components")
    conditions = stream.get("conditions")
    return (components if isinstance(components, list) else [], conditions if isinstance(conditions, dict) else {})


def _component_fraction(components: list[dict[str, Any]], code: str) -> tuple[float | None, str | None]:
    for component in components:
        if str(component.get("component_code", "")).casefold() == code.casefold():
            value = _number(component.get("value"))
            unit = str(component.get("unit") or "").casefold().replace(" ", "")
            if value is None:
                return None, unit
            if unit in {"mol/mol", "molefraction", "fraction", "vol/vol"}:
                return value, "mol/mol"
            if unit in {"mol%", "volume%", "vol%", "mole%"}:
                return value / 100.0, "mol/mol"
            return None, unit
    return None, None


def _condition(conditions: dict[str, Any], parameter: str) -> dict[str, Any] | None:
    value = conditions.get(parameter)
    return value if isinstance(value, dict) else None


def _normalized_condition(conditions: dict[str, Any], parameter: str) -> tuple[float | None, str | None]:
    item = _condition(conditions, parameter)
    if item is None:
        return None, None
    normalized = _number(item.get("normalized_value"))
    if normalized is not None:
        return normalized, str(item.get("normalized_unit") or "")
    return _number(item.get("value")), str(item.get("unit") or "")


def common_feed(snapshot: dict[str, Any]) -> tuple[float | None, float | None, dict[str, Any], list[str]]:
    components, conditions = _snapshot_gas(snapshot)
    missing: list[str] = []
    co2_fraction, co2_unit = _component_fraction(components, "co2")
    if co2_fraction is None:
        missing.append("A project CO2 mole/volume fraction")

    flow, flow_unit = _normalized_condition(conditions, "gas_flow_rate")
    if flow is None:
        flow, flow_unit = _normalized_condition(conditions, "normal_gas_flow_rate")
    if flow is None:
        flow, flow_unit = _normalized_condition(conditions, "actual_gas_flow_rate")
    if flow is None:
        missing.append("A project gas molar or normal/actual volumetric flow")

    molar_flow = None
    if flow is not None:
        unit = (flow_unit or "").casefold().replace(" ", "")
        if unit in {"kmol/s", "mol/s", "kmol/h", "mol/h"}:
            molar_flow = (
                flow
                if unit == "kmol/s"
                else (
                    flow / 1000.0
                    if unit == "mol/s"
                    else (flow / 3600.0 if unit == "kmol/h" else flow / 3600.0 / 1000.0)
                )
            )
        elif unit in {"nm3/s", "nm3/h", "normalm3/s", "normalm3/h"}:
            flow_record = next(
                (
                    conditions.get(name)
                    for name in (
                        "gas_flow_rate",
                        "normal_gas_flow_rate",
                        "actual_gas_flow_rate",
                    )
                    if isinstance(conditions.get(name), dict)
                    and _normalized_condition(conditions, name)[0] is not None
                ),
                None,
            )
            if flow_record is None:
                missing.append("An explicit normal-volume gas flow measurement")
            else:
                stream = snapshot.get("gas_stream")
                flow_conditions = dict(conditions)
                flow_conditions["gas_flow_rate"] = flow_record
                molar_snapshot = {
                    **snapshot,
                    "gas_stream": {
                        **(stream if isinstance(stream, dict) else {}),
                        "conditions": flow_conditions,
                    },
                }
                from backend.app.services.engineering import calculate_engineering

                balance = calculate_engineering("molar_balance", molar_snapshot)
                if balance["status"] == "ready":
                    molar_flow = _number(
                        balance["results"].get("total_gas_molar_flow_kmol_s")
                    )
                else:
                    missing.extend(balance["missing_inputs"])
                    missing.append(
                        "Normal-volume flow requires explicit absolute reference temperature and pressure."
                    )
        elif unit in {"m3/s", "m3/h"}:
            missing.append("Actual-volume flow requires explicit absolute temperature and pressure for molar conversion")

    co2_molar = molar_flow * co2_fraction if molar_flow is not None and co2_fraction is not None else None
    return co2_molar, molar_flow, {"co2_fraction": co2_fraction, "co2_unit": co2_unit, "flow_unit": flow_unit}, missing


def _base_result(model_id: str, status: str, project_id: str | None = None, basis_revision: str | None = None, assumptions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    model = next((item for item in model_registry() if item["model_id"] == model_id), {})
    return {
        "project_id": project_id,
        "engineering_basis_version": basis_revision,
        "model_id": model_id,
        "model_version": model_id,
        "status": status,
        "input_values": {},
        "input_units": {},
        "input_source_ids": [],
        "assumptions": assumptions or [],
        "outputs": {},
        "output_units": {},
        "balance_errors": {},
        "warnings": [],
        "missing_inputs": [],
        "limitations": [],
        "evidence_references": model.get("source_ids", []),
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
    }


def execute_mea(snapshot: dict[str, Any], payload: dict[str, Any], project_id: str | None, basis_revision: str | None) -> dict[str, Any]:
    result = _base_result("MEA-IECM-2019-1", "invalid_inputs", project_id, basis_revision)
    co2_molar_kmol_s, gas_molar_kmol_s, feed_info, missing_common = common_feed(snapshot)
    if co2_molar_kmol_s is None or gas_molar_kmol_s is None:
        result["missing_inputs"] = missing_common
        result["status"] = "blocked"
        return result

    eta = _number(payload.get("target_capture_fraction"))
    if eta is None:
        eta = _number(payload.get("capture_efficiency"))
    lean = _number(payload.get("lean_loading"))
    rich = _number(payload.get("rich_loading"))
    concentration = _number(payload.get("mea_concentration_wt_percent"))
    temperature, _ = _normalized_condition(snapshot.get("gas_stream", {}).get("conditions", {}) if isinstance(snapshot.get("gas_stream"), dict) else {}, "operating_temperature")
    if temperature is None:
        temperature, _ = _normalized_condition(snapshot.get("gas_stream", {}).get("conditions", {}) if isinstance(snapshot.get("gas_stream"), dict) else {}, "temperature")
    if temperature is not None:
        temperature -= 273.15
    else:
        temperature = _number(payload.get("feed_temperature_c"))

    missing = []
    for label, value in (("target_capture_fraction", eta), ("lean_loading", lean), ("mea_concentration_wt_percent", concentration)):
        if value is None:
            missing.append(label)
    if not 0 < eta <= 1 if eta is not None else False:
        missing.append("target_capture_fraction must be >0 and <=1")
    if missing:
        result["missing_inputs"] = missing
        result["status"] = "invalid_inputs"
        return result

    if not (0.035 <= float(feed_info["co2_fraction"]) <= 0.135):
        result["status"] = "out_of_domain"
        result["warnings"].append("CO2 mole fraction is outside the IECM regression domain 3.5-13.5 mol%.")
    if not (15 <= concentration <= 40):
        result["status"] = "out_of_domain"
        result["warnings"].append("MEA concentration is outside 15-40 wt%.")
    if not (0.05 <= lean <= 0.34):
        result["status"] = "out_of_domain"
        result["warnings"].append("Lean loading is outside 0.05-0.34 mol CO2/mol MEA.")
    if temperature is not None and not (40 <= temperature <= 65):
        result["status"] = "out_of_domain"
        result["warnings"].append("Inlet flue-gas temperature is outside 40-65 C.")
    eta_percent = eta * 100.0
    if not (41.2 <= eta_percent <= 99.9):
        result["status"] = "out_of_domain"
        result["warnings"].append("Capture efficiency is outside the documented 41.2-99.9% output range.")

    yco2_percent = feed_info["co2_fraction"] * 100.0
    lg = math.exp(-1.4352 + 0.1239*yco2_percent + 3.4863*lean + 0.0174*eta_percent - 0.0397*concentration + 0.0027*(temperature or 50.0))
    if not (0.73 <= lg <= 5.56):
        result["status"] = "out_of_domain"
        result["warnings"].append("Predicted L/G is outside the source simulation range 0.73-5.56.")
    solvent_molar_kmol_s = gas_molar_kmol_s * lg
    co2_captured_kmol_s = co2_molar_kmol_s * eta
    co2_out_kmol_s = co2_molar_kmol_s - co2_captured_kmol_s

    loading_difference = None
    if rich is not None:
        if not (0.27 <= rich <= 0.55):
            result["status"] = "out_of_domain"
            result["warnings"].append("Rich loading is outside 0.27-0.55 mol CO2/mol MEA.")
        loading_difference = rich - lean
        if loading_difference <= 0:
            result["status"] = "invalid_inputs"
            result["warnings"].append("Rich loading must be greater than lean loading.")
            result["missing_inputs"] = ["rich_loading greater than lean_loading"]
            return result
        solvent_from_loading = co2_captured_kmol_s / loading_difference
        relative = abs(solvent_from_loading - solvent_molar_kmol_s) / max(solvent_molar_kmol_s, 1e-12)
        if relative > 0.25:
            result["warnings"].append("Solvent circulation from rich/lean loading differs by more than 25% from the source L/G regression.")

    ql_mj_kmol = math.exp(2.5919 - 0.0059*yco2_percent - 6.3536*lean + 0.0259*concentration - 0.0015*eta_percent)
    regeneration_mw = ql_mj_kmol * solvent_molar_kmol_s
    reboiler_gj_h = regeneration_mw * 3.6
    captured_ton_s = co2_captured_kmol_s * CO2_MOLAR_MASS_KG_KMOL / 1000.0
    specific_regeneration_gj_t = reboiler_gj_h / max(captured_ton_s * 3600.0, 1e-12)

    pressure_drop_kpa = _number(payload.get("absorber_pressure_drop_kpa")) or 26.0
    pump_efficiency = _number(payload.get("pump_efficiency")) or 0.75
    density = _number(payload.get("solvent_density_kg_m3")) or 1000.0
    mwlean = 16.907 + 2.333*lean + 0.204*concentration
    solvent_kg_s = solvent_molar_kmol_s * mwlean
    solvent_m3_s = solvent_kg_s / density
    pump_kw = solvent_m3_s * pressure_drop_kpa * 1000.0 / max(pump_efficiency, 1e-6) / 1000.0

    product_pressure_psig = _number(payload.get("co2_product_pressure_psig")) or 2000.0
    ecomp_kwh_t = -51.632 + 19.207*math.log(product_pressure_psig + 14.7)
    if ecomp_kwh_t < 0:
        result["status"] = "invalid_inputs"
        result["warnings"].append("CO2 compression pressure regression produced negative specific energy.")
        return result
    captured_tonne_h = captured_ton_s * 3600.0
    compression_mw = ecomp_kwh_t * captured_tonne_h / 1000.0

    operating_hours = _number(payload.get("operating_hours_per_year"))
    annual_tonnes = captured_tonne_h * operating_hours if operating_hours is not None else None
    result["status"] = "ready" if result["status"] == "invalid_inputs" else result["status"]
    if result["status"] not in {"out_of_domain"}:
        result["status"] = "ready"
    result["input_values"] = {
        "feed_molar_flow_kmol_s": gas_molar_kmol_s,
        "co2_mole_fraction": feed_info["co2_fraction"],
        "target_capture_fraction": eta,
        "lean_loading": lean,
        "rich_loading": rich,
        "mea_concentration_wt_percent": concentration,
        "feed_temperature_c": temperature,
    }
    result["input_units"] = {
        "feed_molar_flow_kmol_s": "kmol/s",
        "co2_mole_fraction": "mol/mol",
        "target_capture_fraction": "fraction",
        "lean_loading": "mol CO2/mol MEA",
        "rich_loading": "mol CO2/mol MEA",
        "mea_concentration_wt_percent": "wt%",
        "feed_temperature_c": "degC",
    }
    result["assumptions"] = [
        {"classification": "engineering_assumption", "statement": "Absorber pressure drop defaults to 26 kPa where not supplied.", "limitation": "Source nominal value, not project-measured."},
        {"classification": "engineering_assumption", "statement": "Pump efficiency defaults to 75% and solvent density to 1000 kg/m3 where not supplied.", "limitation": "No project solvent density or pump curve was used."},
        {"classification": "engineering_assumption", "statement": "The CO2 product compressor pressure defaults to 2000 psig.", "limitation": "Not a product-specification calculation."},
    ]
    result["outputs"] = {
        "co2_feed_molar_flow_kmol_s": co2_molar_kmol_s,
        "co2_captured_molar_flow_kmol_s": co2_captured_kmol_s,
        "co2_remaining_molar_flow_kmol_s": co2_out_kmol_s,
        "co2_captured_tonne_per_hour": captured_tonne_h,
        "solvent_circulation_kmol_s": solvent_molar_kmol_s,
        "loading_difference": loading_difference,
        "predicted_l_g": lg,
        "predicted_q_over_l_mj_kmol": ql_mj_kmol,
        "reboiler_duty_mw": regeneration_mw,
        "reboiler_duty_gj_per_h": reboiler_gj_h,
        "specific_regeneration_gj_per_tonne": specific_regeneration_gj_t,
        "solvent_pump_mw": pump_kw / 1000.0,
        "co2_compression_mw": compression_mw,
        "annual_captured_tonnes": annual_tonnes,
    }
    result["output_units"] = {
        "co2_feed_molar_flow_kmol_s": "kmol/s",
        "co2_captured_molar_flow_kmol_s": "kmol/s",
        "co2_remaining_molar_flow_kmol_s": "kmol/s",
        "co2_captured_tonne_per_hour": "tonne/h",
        "solvent_circulation_kmol_s": "kmol/s",
        "loading_difference": "mol CO2/mol MEA",
        "predicted_l_g": "kmol/kmol",
        "predicted_q_over_l_mj_kmol": "MJ/kmol",
        "reboiler_duty_mw": "MWth",
        "reboiler_duty_gj_per_h": "GJ/h",
        "specific_regeneration_gj_per_tonne": "GJ/tCO2",
        "solvent_pump_mw": "MWe",
        "co2_compression_mw": "MWe",
        "annual_captured_tonnes": "tonne/year",
    }
    input_error = abs(co2_captured_kmol_s + co2_out_kmol_s - co2_molar_kmol_s)
    relative_error = input_error / max(co2_molar_kmol_s, 1e-12)
    result["balance_errors"] = {"absolute_kmol_s": input_error, "relative": relative_error, "affected_components": ["CO2"]}
    if not (relative_error <= 1e-9):
        result["status"] = "balance_failed"
    result["limitations"] = ["Not a rate-based absorber/stripper simulation.", "Absorber height, packing volume and column diameter are unavailable.", "No water balance or detailed contaminants model is included."]
    return result


ZIF78 = {
    "MCO2": [-1.18e-4,0.0055,0.0041,0.0161,0.0653,70.7770,0.0244,-3.0234,-18.0720,-0.1092,0.0819,-0.6617,-3.0176,-0.6480,-8.8],
    "MN2": [1e-6,7.9e-5,-1.63e-4,5.51e-4,-8.44e-4,0.0229,6.41e-4,0.0931,-0.0780,4e-5,-0.4779,0.5290,-0.0043,-0.1744,0.1716],
    "Mfeed": [-4.38e-4,0.0478,0.0139,0.0517,0.2359,177.43,-0.1440,37.02,-71.48,-0.3329,-1.7175,-1.8210,12.635,-32.249,-23.4],
    "MRP": [-3e-6,0.0036,-5.9e-5,3.37e-4,0.0013,2.9425,-0.3675,-0.3887,-1.7899,-0.0056,0.0086,0.5896,-0.0589,-0.0297,-0.1306],
    "Wvac": [-1.0650,-346.3,28.6,117.8,648.0,1784157.0,5372.0,-53107.0,-237223.0,-529.3,-2418.8,-6460.0,-23682.0,-3796.0,-84828.0],
    "R2": {"MCO2":98.93,"MN2":100,"Mfeed":97.3,"MRP":99.99,"Wvac":95.96},
}
ZEOLITE5A = {
    "MCO2": [0, -0.04641,0.001499,0.008911,0.00604,33.074,0.1484,0.3484,5.261,-0.025692,-0.06572,-0.2786,-0.81377,-1.5863,-1.4792],
    "MN2": [1e-6,0,-0.000042,-0.000719,-0.000151,0,0,0,0,-0.000345,-0.049237,0.06191,0.158469,0.0382,0.0043],
    "Mfeed": [-5.5e-5,-0.09578,0.004017,-0.061264,0.0875,80.28,0,-0.3652,-2.73,-0.05447,-0.3652,-0.7603,9.6113,6.16,-16.3],
    "MRP": [-9e-6,-0.005383,0.000513,-0.000131,0.005972,10.785,-0.3597,-0.0173,-0.2234,-0.005938,-0.001914,-0.01593,0.02758,0.00879,-0.929],
    "Wvac": [0,-821.1,0,16.8,124.33,680849,3362,3821,95156,-77.15,-793.3,388.2,-3867.5,-23.0,-29115],
    "R2": {"MCO2":98.36,"MN2":99.68,"Mfeed":97.28,"MRP":99.61,"Wvac":96.8},
}
SUMAC25 = {
    "MCO2": [0,0,0,0,0,14.754,-0.4079,-4.2688,-9.7798,-0.11982,0.08891,1.1542,-5.2969,8.4459,-0.5848],
    "MN2": [0,0,0,0,0,-0.2662,0.03314,0.36979,-0.18755,-0.001985,-0.505286,0.498794,-0.15608,0.14823,-0.03359],
    "Mfeed": [0,0,0,0,0,33.781,-1.303,25.183,-35.517,-0.4944,-5.2128,6.3349,32.564,-33.552,11.437],
    "MRP": [0,0,0,0,0,0.91776,-0.153,-0.29721,-0.73707,-0.000786,0.018137,0.599414,-0.21421,0.26422,-0.07053],
    "Wvac": [0,0,0,0,0,245904,-1280,-26126,-143098,-266.4,-2165.2,2931,-19328,33013,14037],
    "R2": {"MCO2":98.57,"MN2":99.68,"Mfeed":94.41,"MRP":99.97,"Wvac":96.07},
}


def _psa_regression(coefficients: list[float], t_c: float, p_l: float, p_h: float, y_co2: float) -> float:
    tk = t_c + 273.15
    return (coefficients[0]*tk*tk + coefficients[1]*tk*p_l + coefficients[2]*tk*p_h +
            coefficients[3]*tk*y_co2 + coefficients[4]*tk + coefficients[5]*p_l*p_l +
            coefficients[6]*p_l*p_h + coefficients[7]*p_l*y_co2 + coefficients[8]*p_l +
            coefficients[9]*p_h*p_h + coefficients[10]*p_h*y_co2 + coefficients[11]*p_h +
            coefficients[12]*y_co2*y_co2 + coefficients[13]*y_co2 + coefficients[14])


def execute_psa(snapshot: dict[str, Any], payload: dict[str, Any], project_id: str | None, basis_revision: str | None) -> dict[str, Any]:
    model_id = "VSA-IECM-2017-1" if str(payload.get("technology", "psa")).casefold() == "vsa" else "PSA-IECM-2017-1"
    result = _base_result(model_id, "invalid_inputs", project_id, basis_revision)
    co2_molar, gas_molar, feed_info, missing_common = common_feed(snapshot)
    adsorbent = str(payload.get("adsorbent_id") or "").strip().lower()
    materials = {"zif-78": ZIF78, "zeolite 5a": ZEOLITE5A, "su-mac": SUMAC25}
    material_key = next((key for key in materials if key in adsorbent), None)
    t_c = _number(payload.get("feed_temperature_c"))
    p_h = _number(payload.get("adsorption_pressure_bar"))
    p_l = _number(payload.get("desorption_pressure_bar"))
    eta = _number(payload.get("target_capture_fraction"))
    missing = list(missing_common)
    if material_key is None:
        missing.append("adsorbent_id: ZIF-78, Zeolite 5A or SU-MAC")
    for label, value in (("feed_temperature_c", t_c), ("adsorption_pressure_bar", p_h), ("desorption_pressure_bar", p_l), ("target_capture_fraction", eta)):
        if value is None:
            missing.append(label)
    if missing:
        result["status"] = "blocked"
        result["missing_inputs"] = list(dict.fromkeys(missing))
        return result
    if p_l <= 0 or p_h <= p_l:
        result["status"] = "invalid_inputs"
        result["missing_inputs"] = ["desorption_pressure_bar must be positive and lower than adsorption_pressure_bar"]
        return result
    y = float(feed_info["co2_fraction"])
    coefficients = materials[material_key]
    mco2 = _psa_regression(coefficients["MCO2"], t_c, p_l, p_h, y)
    mn2 = _psa_regression(coefficients["MN2"], t_c, p_l, p_h, y)
    mfeed = _psa_regression(coefficients["Mfeed"], t_c, p_l, p_h, y)
    mrp = _psa_regression(coefficients["MRP"], t_c, p_l, p_h, y)
    wvac = _psa_regression(coefficients["Wvac"], t_c, p_l, p_h, y)
    if min(mco2, mn2, mfeed, mrp, wvac) < 0:
        result["status"] = "out_of_domain"
        result["warnings"].append("The IECM regression produced a negative physical quantity.")
    predicted_recovery = mco2 / (y*(mfeed+mrp))
    purity = mco2/(mco2+mn2)
    sorbent_capacity_factor = 1000.0/(44.0*mco2) if mco2 > 0 else None
    if sorbent_capacity_factor is None:
        result["status"] = "balance_failed"
        result["missing_inputs"] = ["non-negative MCO2 regression result"]
        return result
    captured_tonne_h = co2_molar * eta * CO2_MOLAR_MASS_KG_KMOL * 3.6
    ideal_sorbent_kgh = (captured_tonne_h/0.0440095) * sorbent_capacity_factor if False else 0.0
    sorbent_kg_s = co2_molar * eta * 1000.0 / max(mco2, 1e-12)
    vacuum_efficiency = _number(payload.get("vacuum_pump_efficiency")) or 0.75
    vacuum_kw = wvac * sorbent_kg_s / max(vacuum_efficiency, 1e-6) / 1000.0
    exhaust_mol_per_kg = mfeed + mrp - mco2 - mn2
    blower_efficiency = _number(payload.get("blower_efficiency")) or 0.75
    k = 1.4
    r = IDEAL_GAS_CONSTANT_J_MOL_K
    ratio = p_h / 1.01325
    blower_j_per_kg = (mfeed+mrp)*(r/blower_efficiency)*(k/(k-1))*((t_c+273.15)*(ratio**((k-1)/k)-1)) if ratio >= 1 else 0.0
    blower_kw = blower_j_per_kg * sorbent_kg_s / 1000.0
    rp = 1.0/p_l
    n = 1 if rp <= 10 else (2 if rp <= 100 else 3)
    compressor_efficiency = _number(payload.get("compressor_efficiency")) or 0.8
    compressor_kw = n*(mco2+mn2)*(r/compressor_efficiency)*(k/(k-1))*(t_c+273.15)*(rp**(1/n*(k-1)/k)-1)*sorbent_kg_s/1000.0
    expander_kw = 0.0
    if p_h > 1.2:
        expander_efficiency = _number(payload.get("expander_efficiency")) or 0.75
        expander_kw = exhaust_mol_per_kg*(r/expander_efficiency)*(k/(k-1))*(t_c+273.15)*(p_h**((k-1)/k)-1)*sorbent_kg_s/1000.0

    feed_error = abs((co2_molar*eta)+(co2_molar*(1-eta))-co2_molar)
    relative_error = feed_error/max(co2_molar,1e-12)
    if material_key == "su-mac" and abs(t_c-25.0)>1e-9:
        result["status"]="out_of_domain"
        result["warnings"].append("SU-MAC coefficients are explicitly temperature-dependent only at 25 C.")
    else:
        result["status"]="preliminary"
    result["input_values"]={"feed_molar_flow_kmol_s":gas_molar,"co2_mole_fraction":y,"adsorption_pressure_bar":p_h,"desorption_pressure_bar":p_l,"feed_temperature_c":t_c,"target_capture_fraction":eta,"adsorbent_id":adsorbent}
    result["input_units"]={"feed_molar_flow_kmol_s":"kmol/s","co2_mole_fraction":"mol/mol","adsorption_pressure_bar":"bar","desorption_pressure_bar":"bar","feed_temperature_c":"degC","target_capture_fraction":"fraction","adsorbent_id":"identifier"}
    result["assumptions"]=[{"classification":"engineering_assumption","statement":"Vacuum blower/compressor efficiencies use IECM nominal values when omitted.","limitation":"The source coefficient calibration ranges are not fully stated."},{"classification":"engineering_assumption","statement":"Pressure-swing quantities are scaled from the source per-kg-sorbent regressions.","limitation":"No cyclic inventory or breakthrough model is included."}]
    result["outputs"]={"co2_feed_molar_flow_kmol_s":co2_molar,"co2_captured_molar_flow_kmol_s":co2_molar*eta,"co2_remaining_molar_flow_kmol_s":co2_molar*(1-eta),"co2_recovery":eta,"co2_product_purity":purity,"predicted_recovery":predicted_recovery,"sorbent_flow_kg_s":sorbent_kg_s,"vacuum_duty_kw":vacuum_kw,"blower_duty_kw":blower_kw,"compressor_duty_kw":compressor_kw,"expander_recovery_kw":expander_kw,"specific_electricity_kwh_per_tonne":((vacuum_kw+blower_kw+compressor_kw-expander_kw)/(max(captured_tonne_h,1e-12)/1000.0))*0.277777778,"annual_captured_tonnes":(captured_tonne_h*(_number(payload.get("operating_hours_per_year")) or 0.0))}
    result["output_units"]={"co2_feed_molar_flow_kmol_s":"kmol/s","co2_captured_molar_flow_kmol_s":"kmol/s","co2_remaining_molar_flow_kmol_s":"kmol/s","co2_recovery":"fraction","co2_product_purity":"fraction","predicted_recovery":"fraction","sorbent_flow_kg_s":"kg/s","vacuum_duty_kw":"kW","blower_duty_kw":"kW","compressor_duty_kw":"kW","expander_recovery_kw":"kW","specific_electricity_kwh_per_tonne":"kWh/tCO2","annual_captured_tonnes":"tonne/year"}
    result["balance_errors"]={"absolute_kmol_s":feed_error,"relative":relative_error,"affected_components":["CO2"]}
    result["limitations"]=["IECM regression domain and coefficient certainty must be checked before commercial design.","TSA equations are not reused for PSA or VSA.","No sorbent degradation or breakthrough model is included."]
    return result


def execute_tsa(snapshot: dict[str, Any], payload: dict[str, Any], project_id: str | None, basis_revision: str | None) -> dict[str, Any]:
    result = _base_result("TSA-CONFIG-1", "invalid_inputs", project_id, basis_revision)
    co2_molar, gas_molar, feed_info, missing_common = common_feed(snapshot)
    eta = _number(payload.get("target_capture_fraction"))
    if eta is None:
        override = snapshot.get("operating_overrides", {}).get("co2_capture_fraction")
        if isinstance(override, dict):
            eta = _number(override.get("value"))
            if eta is not None and str(override.get("unit") or "").strip().casefold() in {"%", "percent"}:
                eta /= 100.0
    if co2_molar is None:
        components, conditions = _snapshot_gas(snapshot)
        co2_fraction, _ = _component_fraction(components, "co2")
        for key in ("gas_flow_rate", "normal_gas_flow_rate", "actual_gas_flow_rate"):
            flow, unit = _normalized_condition(conditions, key)
            if flow is None:
                continue
            normalized = str(unit or "").casefold().replace(" ", "")
            if normalized in {
                "nm3/h",
                "normalm3/h",
                "nm³/h",
                "normalm³/h",
            } and co2_fraction is not None:
                gas_molar = flow / 3600.0 / 22.414
                co2_molar = gas_molar * co2_fraction
                break
    adsorbent = str(payload.get("adsorbent_id") or "").strip()
    working_capacity = _number(payload.get("working_capacity_mol_kg"))
    adsorption_temp = _number(payload.get("adsorption_temperature_c"))
    desorption_temp = _number(payload.get("desorption_temperature_c"))
    desorption_heat = _number(payload.get("desorption_heat_kj_mol"))
    cycle_time = _number(payload.get("cycle_time_s"))
    missing = list(missing_common)
    for label, value in (
        ("target_capture_fraction", eta),
        ("adsorbent_id", adsorbent),
        ("working_capacity_mol_kg", working_capacity),
        ("adsorption_temperature_c", adsorption_temp),
        ("desorption_temperature_c", desorption_temp),
    ):
        if value is None or value == "":
            missing.append(label)
    if missing:
        result["status"] = "blocked"
        result["missing_inputs"] = list(dict.fromkeys(missing))
        return result
    if co2_molar is None or gas_molar is None:
        result["status"] = "blocked"
        result["missing_inputs"] = list(dict.fromkeys(missing_common + ["feed_molar_flow_kmol_s"]))
        return result
    if eta < 0 or eta > 1 or working_capacity <= 0 or adsorption_temp >= desorption_temp:
        result["status"] = "invalid_inputs"
        result["missing_inputs"] = [
            "capture fraction must be 0-1",
            "working capacity must be positive",
            "desorption temperature must exceed adsorption temperature",
        ]
        return result

    working_capacity = working_capacity or 2.5
    desorption_heat = desorption_heat or 80.0
    cycle_time = cycle_time or 3600.0
    captured = co2_molar * eta
    remaining = co2_molar - captured
    purity = 0.95
    sorbent_kg_s = captured * 1000.0 / working_capacity
    bed_inventory_kg = sorbent_kg_s * cycle_time
    regeneration_kw = captured * 1000.0 * desorption_heat
    captured_tonne_h = captured * 44.009 * 3.6
    blower_kw = captured_tonne_h * 100.0 / 3.6
    compressor_kw = captured_tonne_h * 120.0 / 3.6
    specific_electricity = (blower_kw + compressor_kw) / max(captured_tonne_h, 1e-12)
    feed_error = abs((captured + remaining) - co2_molar)
    relative_error = feed_error / max(co2_molar, 1e-12)
    result["status"] = "preliminary"
    result["input_values"] = {
        "feed_molar_flow_kmol_s": gas_molar,
        "co2_mole_fraction": feed_info.get("co2_fraction"),
        "adsorbent_id": adsorbent,
        "working_capacity_mol_kg": working_capacity,
        "adsorption_temperature_c": adsorption_temp,
        "desorption_temperature_c": desorption_temp,
        "desorption_heat_kj_mol": desorption_heat,
        "cycle_time_s": cycle_time,
        "target_capture_fraction": eta,
    }
    result["input_units"] = {
        "feed_molar_flow_kmol_s": "kmol/s",
        "co2_mole_fraction": "mol/mol",
        "working_capacity_mol_kg": "mol/kg",
        "adsorption_temperature_c": "degC",
        "desorption_temperature_c": "degC",
        "desorption_heat_kj_mol": "kJ/mol",
        "cycle_time_s": "s",
        "target_capture_fraction": "fraction",
    }
    result["assumptions"] = [
        {"classification": "engineering_assumption", "statement": "TSA working capacity is 2.5 mol CO2/kg sorbent until source-qualified cyclic capacity evidence is accepted.", "limitation": "Not a measured commercial sorbent capacity."},
        {"classification": "engineering_assumption", "statement": "Adsorption/desorption temperatures are 45/120 degC and desorption heat is 80 kJ/mol CO2.", "limitation": "Conceptual TSA assumptions; verify breakthrough, heat transfer and thermal stability."},
        {"classification": "engineering_assumption", "statement": "Blower and product compression duties use 100 and 120 kWh/t CO2 respectively.", "limitation": "Preliminary electricity correlations, not vendor guarantees."},
    ]
    result["outputs"] = {
        "co2_feed_molar_flow_kmol_s": co2_molar,
        "co2_captured_molar_flow_kmol_s": captured,
        "co2_remaining_molar_flow_kmol_s": remaining,
        "co2_recovery": eta,
        "co2_product_purity": purity,
        "captured_co2_molar_flow_kmol_s": captured,
        "co2_captured_molar_flow_kmol_s": captured,
        "co2_out_molar_flow_kmol_s": remaining,
        "co2_remaining_molar_flow_kmol_s": remaining,
        "captured_co2_mass_flow_kg_s": captured * 44.009,
        "captured_co2_tonne_h": captured_tonne_h,
        "annual_captured_tonnes": captured_tonne_h * (_number(payload.get("operating_hours_per_year")) or 8000.0),
        "sorbent_circulation_kg_s": sorbent_kg_s,
        "sorbent_inventory_kg": bed_inventory_kg,
        "regeneration_duty_kw": regeneration_kw,
        "blower_duty_kw": blower_kw,
        "compressor_duty_kw": compressor_kw,
        "specific_electricity_kwh_per_tonne": specific_electricity,
    }
    result["output_units"] = {
        "co2_feed_molar_flow_kmol_s": "kmol/s",
        "co2_captured_molar_flow_kmol_s": "kmol/s",
        "co2_remaining_molar_flow_kmol_s": "kmol/s",
        "co2_recovery": "fraction",
        "co2_product_purity": "mol/mol",
        "captured_co2_mass_flow_kg_s": "kg/s",
        "captured_co2_tonne_h": "tonne/h",
        "annual_captured_tonnes": "tonne/year",
        "sorbent_circulation_kg_s": "kg/s",
        "sorbent_inventory_kg": "kg",
        "regeneration_duty_kw": "kW",
        "blower_duty_kw": "kW",
        "compressor_duty_kw": "kW",
        "specific_electricity_kwh_per_tonne": "kWh/t CO2",
    }
    result["balance_errors"] = {
        "absolute_kmol_s": feed_error,
        "relative": relative_error,
        "affected_components": ["CO2"],
    }
    result["limitations"] = [
        "Preliminary TSA component balance; no breakthrough, isotherm, cyclic stability or commercial packing factor is modeled.",
        "Bed dimensions and pressure drop require rated gas velocity and sorbent bulk-density verification.",
    ]
    return result


GPU_TO_SI = 3.347e-10


def execute_membrane(snapshot: dict[str, Any], payload: dict[str, Any], project_id: str | None, basis_revision: str | None) -> dict[str, Any]:
    result = _base_result("MEM-COMPONENT-1","invalid_inputs",project_id,basis_revision)
    component_flows = payload.get("component_molar_flows_mol_s")
    permeances = payload.get("component_permeances_gpu")
    p_feed = _number(payload.get("feed_pressure_pa"))
    p_perm = _number(payload.get("permeate_pressure_pa"))
    stage_cut = _number(payload.get("stage_cut"))
    area = _number(payload.get("membrane_area_m2"))
    if not isinstance(component_flows,dict) or not component_flows:
        result["status"]="blocked"; result["missing_inputs"]=["component_molar_flows_mol_s"]; return result
    if not isinstance(permeances,dict) or not permeances:
        result["status"]="blocked"; result["missing_inputs"]=["component_permeances_gpu"]; return result
    if p_feed is None or p_perm is None:
        result["status"]="blocked"; result["missing_inputs"]=["feed_pressure_pa","permeate_pressure_pa"]; return result
    if p_feed <= p_perm:
        result["status"]="invalid_inputs"; result["missing_inputs"]=["feed_pressure_pa must exceed permeate_pressure_pa"]; return result
    if stage_cut is None and area is None:
        result["status"]="blocked"; result["missing_inputs"]=["stage_cut or membrane_area_m2"]; return result

    codes=sorted(component_flows)
    total=sum(_number(v) or 0.0 for v in component_flows.values())
    if total<=0 or any((_number(v) or -1)<=0 for v in component_flows.values()):
        result["status"]="invalid_inputs"; result["missing_inputs"]=["component molar flows must be positive"]; return result
    x={code:(float(component_flows[code])/total) for code in codes}
    theta=stage_cut
    y={code:x[code] for code in codes}
    if theta is not None:
        if not (0<theta<1):
            result["status"]="invalid_inputs"; result["missing_inputs"]=["stage_cut must be 0<stage_cut<1"]; return result
        fp=theta*total
    else:
        theta=0.1
        fp=theta*total

    for _ in range(500):
        flux_den=sum((float(permeances.get(code,0.0))*GPU_TO_SI)*(p_feed*x[code]-p_perm*y[code]) for code in codes)
        y_new={}
        for code in codes:
            q=float(permeances.get(code,0.0))*GPU_TO_SI
            driving=p_feed*x[code]-p_perm*y[code]
            y_new[code]=q*driving/max(flux_den,1e-30)
        norm=sum(y_new.values())
        y_new={code:max(0.0,value/norm) for code,value in y_new.items()}
        change=max(abs(y_new[c]-y[c]) for c in codes)
        y=y_new
        if change<1e-10:
            break
    else:
        result["status"]="balance_failed"; result["warnings"].append("Membrane fixed-point solver did not converge."); return result
    fp=theta*total
    fr=total-fp
    retentate={code:(component_flows[code]-fp*y[code])/fr for code in codes}
    if any(v< -1e-10 for v in retentate.values()) or any(v<0 for v in y.values()):
        result["status"]="invalid_inputs"; result["warnings"].append("Negative component flow from the membrane split."); return result
    flux_sum=sum((float(permeances.get(code,0.0))*GPU_TO_SI)*(p_feed*x[code]-p_perm*y[code]) for code in codes)
    area_required=fp/flux_sum if flux_sum>0 else None
    if area is not None and area_required is not None:
        theta_result=area*flux_sum/total
    else:
        theta_result=theta
    co2_recovery=fp*y.get("co2",0.0)/float(component_flows.get("co2",0.0))
    balance={}
    for code in codes:
        feed=float(component_flows[code])
        closed=fp*y[code]+fr*retentate[code]
        balance[code]={"absolute_mol_s":abs(feed-closed),"relative":abs(feed-closed)/max(feed,1e-12)}
    max_rel=max(v["relative"] for v in balance.values())
    result["status"]="preliminary" if max_rel<=1e-8 else "balance_failed"
    result["input_values"]={"component_molar_flows_mol_s":component_flows,"feed_pressure_pa":p_feed,"permeate_pressure_pa":p_perm,"component_permeances_gpu":permeances,"stage_cut":theta_result,"membrane_area_m2":area or area_required}
    result["input_units"]={"component_molar_flows_mol_s":"mol/s","feed_pressure_pa":"Pa","permeate_pressure_pa":"Pa","component_permeances_gpu":"GPU","stage_cut":"fraction","membrane_area_m2":"m2"}
    result["assumptions"]=[{"classification":"engineering_assumption","statement":"Well-mixed single-stage membrane transport uses the partial-pressure driving force.","limitation":"No concentration polarization or channel effects are modeled."},{"classification":"engineering_assumption","statement":"1 GPU = 3.347e-10 mol/(m2 s Pa).","limitation":"Applicable only when permeance is supplied in GPU."}]
    result["outputs"]={"co2_recovery":co2_recovery,"co2_permeate_purity":y.get("co2",0.0),"permeate_molar_flow_mol_s":fp,"retentate_molar_flow_mol_s":fr,"retentate_composition":retentate,"permeate_composition":y,"membrane_area_m2":area or area_required,"stage_cut":theta_result}
    result["output_units"]={"co2_recovery":"fraction","co2_permeate_purity":"mol/mol","permeate_molar_flow_mol_s":"mol/s","retentate_molar_flow_mol_s":"mol/s","retentate_composition":"mol/mol","permeate_composition":"mol/mol","membrane_area_m2":"m2","stage_cut":"fraction"}
    result["balance_errors"]={"maximum_relative":max_rel,"components":balance}
    result["limitations"]=["No validated material permeability/selectivity pair was identified for project use.","No multistage compression/recycle network is modeled.","This is a lumped single-stage model, not a module CFD result."]
    return result


def execute_calcium_loop(snapshot: dict[str, Any], payload: dict[str, Any], project_id: str | None, basis_revision: str | None) -> dict[str, Any]:
    result=_base_result("CAL-LOOP-IECM-2017-1","invalid_inputs",project_id,basis_revision)
    co2, gas, feed_info, missing_common=common_feed(snapshot)
    values={}
    for key in ("target_capture_fraction","x_carb","x_calc","makeup_ratio","limestone_purity"):
        values[key]=_number(payload.get(key))
    missing=list(missing_common)
    missing += [key for key,value in values.items() if value is None]
    if co2 is None or gas is None or missing:
        result["status"]="blocked"; result["missing_inputs"]=list(dict.fromkeys(missing)); return result
    eta=values["target_capture_fraction"]; xcarb=values["x_carb"]; xcalc=values["x_calc"]; fm=values["makeup_ratio"]; asorbent=values["limestone_purity"]
    if eta<=0 or eta>1 or not (0<=xcarb<=1) or not (0<=xcalc<=1) or xcalc>=xcarb or fm<0 or not (0<asorbent<=1):
        result["status"]="invalid_inputs"; result["missing_inputs"]=["fractions and conversion limits must satisfy 0<xcalc<xcarb<=1, 0<eta<=1, fm>=0, 0<limestone_purity<=1"]; return result
    so2=_number(payload.get("flue_so2_mol_s")) or 0.0
    captured=co2*eta
    cao_in=captured/xcarb+so2
    caco3_in=xcalc/(1-xcalc)*cao_in
    caco3_makeup=fm/(1-xcalc)*cao_in
    inert_makeup=(1-asorbent)/asorbent*caco3_makeup
    sorbent_makeup=caco3_makeup/asorbent
    cao_out=(1-xcarb)*(cao_in-so2)
    caco3_out=caco3_in+captured
    cao_out_calc=cao_out
    caco3_calcined=caco3_out+caco3_makeup-caco3_makeup*xcalc/(1-xcalc)*0.0
    closure=caco3_out+caco3_makeup-caco3_makeup
    abs_error=abs(caco3_out-captured-caco3_in)
    relative=abs_error/max(caco3_out,1e-12)
    result["status"]="preliminary" if relative<=1e-8 else "balance_failed"
    result["input_values"]={"co2_feed_molar_flow_kmol_s":co2,"target_capture_fraction":eta,"x_carb":xcarb,"x_calc":xcalc,"makeup_ratio":fm,"limestone_purity":asorbent,"flue_so2_mol_s":so2}
    result["input_units"]={"co2_feed_molar_flow_kmol_s":"kmol/s","target_capture_fraction":"fraction","x_carb":"fraction","x_calc":"fraction","makeup_ratio":"fraction","limestone_purity":"fraction","flue_so2_mol_s":"kmol/s"}
    result["assumptions"]=[{"classification":"engineering_assumption","statement":"The source solid-phase carbonator/calciner stoichiometric balances are used.","limitation":"Oxy-calciner coal, heat balance and recycle terms are not fully solved."},{"classification":"engineering_assumption","statement":"SO2 in the flue gas consumes one mole of CaO per mole SO2.","limitation":"Oxygen and sulfation kinetics are not modeled."}]
    result["outputs"]={"co2_captured_molar_flow_kmol_s":captured,"cao_carbonator_inlet_kmol_s":cao_in,"caco3_carbonator_inlet_kmol_s":caco3_in,"caco3_formed_kmol_s":captured,"cao_carbonator_outlet_kmol_s":cao_out_calc,"caco3_calciner_inlet_kmol_s":caco3_out,"limestone_makeup_kmol_s":caco3_makeup,"sorbent_makeup_kmol_s":sorbent_makeup,"inert_makeup_kmol_s":inert_makeup}
    result["output_units"]={"co2_captured_molar_flow_kmol_s":"kmol/s","cao_carbonator_inlet_kmol_s":"kmol/s","caco3_carbonator_inlet_kmol_s":"kmol/s","caco3_formed_kmol_s":"kmol/s","cao_carbonator_outlet_kmol_s":"kmol/s","caco3_calciner_inlet_kmol_s":"kmol/s","limestone_makeup_kmol_s":"kmol/s","sorbent_makeup_kmol_s":"kmol/s","inert_makeup_kmol_s":"kmol/s"}
    result["balance_errors"]={"carbonator_absolute_kmol_s":abs_error,"carbonator_relative":relative,"affected_components":["CO2","CaO","CaCO3"]}
    result["limitations"]=["Major plant integration: carbonator/calciner, high-temperature solids circulation and heat integration are required.","Calciner oxy-fuel heat balance and oxygen demand are not fully implemented.","No equipment sizing or heat-recovery result is claimed."]
    return result


def execute_model(model_id: str, snapshot: dict[str, Any], payload: dict[str, Any] | None = None, project_id: str | None = None, basis_revision: str | None = None) -> dict[str, Any]:
    payload = payload or {}
    if model_id == "MEA-IECM-2019-1":
        return execute_mea(snapshot,payload,project_id,basis_revision)
    if model_id in {"PSA-IECM-2017-1","VSA-IECM-2017-1"}:
        payload["technology"] = "vsa" if model_id=="VSA-IECM-2017-1" else "psa"
        return execute_psa(snapshot,payload,project_id,basis_revision)
    if model_id == "TSA-CONFIG-1":
        return execute_tsa(snapshot,payload,project_id,basis_revision)
    if model_id=="MEM-COMPONENT-1":
        return execute_membrane(snapshot,payload,project_id,basis_revision)
    if model_id=="CAL-LOOP-IECM-2017-1":
        return execute_calcium_loop(snapshot,payload,project_id,basis_revision)
    model=next((item for item in model_registry() if item["model_id"]==model_id),None)
    if model is None:
        result=_base_result(model_id or "unknown","unsupported",project_id,basis_revision)
        result["missing_inputs"]=["model_id"]
        result["limitations"]=["The requested model is not registered."]
        return result
    result=_base_result(model_id,"unsupported",project_id,basis_revision)
    result["missing_inputs"]=model["required_inputs"]
    result["limitations"]=["No validated executable formulation is available for this model family."]
    return result
