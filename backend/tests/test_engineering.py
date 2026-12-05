from backend.app.services.engineering import calculate_engineering
import io
from types import SimpleNamespace
from openpyxl import load_workbook

from backend.app.services.reports import export_csv, export_pdf, export_xlsx
from backend.app.services.engineering_phase1 import create_engineering_input


def _snapshot(*, capture_fraction: str | None = None) -> dict:
    overrides = {}
    if capture_fraction is not None:
        overrides["co2_capture_fraction"] = {
            "value": capture_fraction,
            "unit": "fraction",
            "unit_source": "Synthetic test assumption",
            "data_classification": "engineering_assumption",
            "verification_status": "scenario_assumption",
            "source_reference": "Software test fixture",
        }
    return {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "0.20", "unit": "mass fraction"},
                {"component_code": "n2", "value": "60", "unit": "wt%"},
                {"component_code": "o2", "value": "0.20", "unit": "kg/kg"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "3600", "unit": "kg/h"}
            },
        },
        "operating_overrides": overrides,
    }


def _phase1_test_snapshot(capture_fraction: str = "0.90") -> dict:
    return {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "22", "unit": "vol%"},
                {"component_code": "n2", "value": "78", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {
                    "value": "400000",
                    "unit": "Nm3/h",
                    "source_classification": "ASSUMED",
                    "source_reference": "Phase 1 illustrative test case",
                },
                "flow_reference_temperature": {
                    "value": "0",
                    "unit": "°C",
                    "source_classification": "ASSUMED",
                    "source_reference": "Phase 1 normal-reference-state definition",
                },
                "flow_reference_pressure": {
                    "value": "1.01325",
                    "unit": "bar(a)",
                    "source_classification": "ASSUMED",
                    "source_reference": "Phase 1 normal-reference-state definition",
                },
            },
        },
        "operating_overrides": {
            "co2_capture_fraction": {
                "value": capture_fraction,
                "unit": "fraction",
                "source_classification": "ASSUMED",
                "source_reference": "Phase 1 illustrative test case",
            },
            "specific_regeneration_duty_gj_per_tonne": {
                "value": "3.6",
                "unit": "GJ/t",
                "source_classification": "ASSUMED",
                "source_reference": "Phase 1 illustrative test case",
            },
            "operating_hours_per_year": {
                "value": "8000",
                "unit": "h/year",
                "source_classification": "ASSUMED",
                "source_reference": "Phase 1 illustrative test case",
            },
        },
    }


def test_phase1_input_provenance_schema():
    input_record = create_engineering_input(
        "input.flue-gas-flow",
        "Flue gas flow",
        "Normal flue-gas volumetric flow",
        "400000",
        "Nm3/h",
        source_classification="ASSUMED",
        source_reference="Phase 1 illustrative test case",
        temperature_range={"minimum": "0", "maximum": "0", "unit": "°C"},
        pressure_range={"minimum": "1.01325", "maximum": "1.01325", "unit": "bar(a)"},
        composition_basis="dry",
        uncertainty={"percent": "Not stated"},
        validation_status="ASSUMED_INPUT",
    )
    assert input_record["input_id"] == "input.flue-gas-flow"
    assert input_record["source_classification"] == "ASSUMED"
    assert input_record["composition_basis"] == "dry"

    try:
        create_engineering_input(
            "input.bad",
            "Bad",
            "Reference with no source",
            "1",
            "kg/s",
            source_classification="REFERENCE_DATA",
        )
    except ValueError as error:
        assert "source/reference" in str(error)
    else:
        raise AssertionError("REFERENCE_DATA input requires source provenance.")


def test_phase1_integrity_chain_calculates_dependent_outputs():
    result = calculate_engineering("phase1_integrity_chain", _phase1_test_snapshot())
    assert result["status"] == "ready"

    co2_feed = float(result["results"]["co2_feed_mass_flow_kg_s"])
    captured = float(result["results"]["captured_co2_kg_s"])
    captured_tonne_h = float(result["results"]["captured_co2_tonne_h"])
    residual = float(result["results"]["residual_co2_kg_s"])
    reboiler = float(result["results"]["reboiler_duty_gj_h"])
    thermal = float(result["results"]["thermal_power_mw"])
    annual = float(result["results"]["annual_gross_capture_tonnes"])

    assert abs(captured - co2_feed * 0.90) < 1e-9
    assert abs(residual - co2_feed * 0.10) < 1e-9
    assert abs(reboiler - captured_tonne_h * 3.6) < 1e-6
    assert abs(thermal - reboiler / 3.6) < 1e-9
    assert abs(annual - captured_tonne_h * 8000) < 1e-6
    assert result["dependency_trace"]["thermal_power"]
    assert result["output_classifications"]["captured_co2_tonne_h"] == "CALCULATED"
    assert result["output_classifications"]["specific_regeneration_duty_gj_per_tonne"] == "ASSUMED_INPUT"


def test_phase1_integrity_chain_changes_when_capture_input_changes():
    base = calculate_engineering("phase1_integrity_chain", _phase1_test_snapshot("0.90"))
    changed = calculate_engineering("phase1_integrity_chain", _phase1_test_snapshot("0.95"))
    assert float(changed["results"]["captured_co2_kg_s"]) > float(base["results"]["captured_co2_kg_s"])
    assert float(changed["results"]["annual_gross_capture_tonnes"]) > float(base["results"]["annual_gross_capture_tonnes"])


def test_phase2_flow_concentration_and_hours_change_independent_outputs():
    base = calculate_engineering("phase1_integrity_chain", _phase1_test_snapshot())

    higher_flow = _phase1_test_snapshot()
    higher_flow["gas_stream"]["conditions"]["gas_flow_rate"]["value"] = "800000"
    higher_flow_result = calculate_engineering("phase1_integrity_chain", higher_flow)

    higher_co2 = _phase1_test_snapshot()
    higher_co2["gas_stream"]["components"][0]["value"] = "30"
    higher_co2["gas_stream"]["components"][1]["value"] = "70"
    higher_co2_result = calculate_engineering("phase1_integrity_chain", higher_co2)

    fewer_hours = _phase1_test_snapshot()
    fewer_hours["operating_overrides"]["operating_hours_per_year"]["value"] = "6000"
    fewer_hours_result = calculate_engineering("phase1_integrity_chain", fewer_hours)

    for result in (higher_flow_result, higher_co2_result):
        assert result["status"] == "ready"

    assert float(higher_flow_result["results"]["co2_feed_mass_flow_kg_s"]) > float(base["results"]["co2_feed_mass_flow_kg_s"])
    assert float(higher_co2_result["results"]["captured_co2_tonne_h"]) > float(base["results"]["captured_co2_tonne_h"])
    assert float(fewer_hours_result["results"]["annual_gross_capture_tonnes"]) < float(base["results"]["annual_gross_capture_tonnes"])
    assert float(fewer_hours_result["results"]["annual_residual_co2_tonnes"]) < float(base["results"]["annual_residual_co2_tonnes"])


def test_phase3_absorber_diameter_sensitivity_and_no_hardcoded_dimension():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "absorber",
            "volumetric_flow": {"value": "111.111", "unit": "m3/s"},
            "superficial_gas_velocity": {"value": "2.0", "unit": "m/s"},
            "flooding_velocity": {"value": "2.5", "unit": "m/s"},
            "flooding_fraction": {"value": "80", "unit": "percent"},
            "packing_height": {"value": "12", "unit": "m"},
        }
    }
    base = calculate_engineering("phase3_preliminary_equipment_sizing", snapshot)
    absorber = base["results"]["equipment"]["absorber"] if "equipment" in base["results"] else base
    if "equipment" in base["results"]:
        absorber = base["results"]["equipment"]["absorber"]
    diameter = float(absorber["results"]["diameter_m_preliminary"])
    assert diameter > 0

    snapshot["analysis_inputs"]["equipment"]["volumetric_flow"]["value"] = "222.222"
    changed = calculate_engineering("phase3_preliminary_equipment_sizing", snapshot)
    changed_absorber = (
        changed["results"]["equipment"]["absorber"]
        if "equipment" in changed["results"]
        else changed
    )
    changed_diameter = float(changed_absorber["results"]["diameter_m_preliminary"])
    assert changed_diameter > diameter


def test_phase3_absorber_parallel_units_split_total_flow():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "scope": "core_amine_capture",
            "items": {
                "absorber": {
                    "num_units": "2",
                    "volumetric_flow": {"value": "111.111", "unit": "m3/s"},
                    "superficial_gas_velocity": {"value": "2", "unit": "m/s"},
                    "packing_height": {"value": "12", "unit": "m"},
                }
            },
        }
    }
    result = calculate_engineering("phase3_preliminary_equipment_sizing", snapshot)
    absorber = result["results"]["equipment"]["absorber"]
    assert absorber["status"] == "ready"
    assert float(absorber["results"]["number_of_units"]) == 2
    assert abs(float(absorber["results"]["flow_per_unit_m3_s"]) - 55.5555) < 1e-4
    assert abs(
        float(absorber["results"]["total_process_flow_m3_s"]) - 111.111
    ) < 1e-6
    diameter = float(absorber["results"]["diameter_m_preliminary"])
    assert abs(diameter - 5.950) < 0.05


def test_phase3_absorber_velocity_sensitivity():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "absorber",
            "volumetric_flow": {"value": "100", "unit": "m3/s"},
            "superficial_gas_velocity": {"value": "1.0", "unit": "m/s"},
            "packing_height": {"value": "10", "unit": "m"},
        }
    }
    low = calculate_engineering("equipment_sizing", snapshot)
    snapshot["analysis_inputs"]["equipment"]["superficial_gas_velocity"]["value"] = "2.0"
    high = calculate_engineering("equipment_sizing", snapshot)
    low_diameter = float(low["results"]["diameter_m_preliminary"])
    high_diameter = float(high["results"]["diameter_m_preliminary"])
    assert high_diameter < low_diameter


def test_phase3_blower_power_dimensional_consistency():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "blower",
            "actual_volumetric_flow": {"value": "125", "unit": "m3/s"},
            "pressure_rise": {"value": "18", "unit": "kPa"},
            "efficiency": {"value": "80", "unit": "percent"},
            "gas_density": {"value": "1.12", "unit": "kg/m3"},
        }
    }
    result = calculate_engineering("equipment_sizing", snapshot)
    assert result["status"] == "ready"
    expected = 125 * 18000 / 0.80 / 1000
    assert abs(float(result["results"]["shaft_power_kw_preliminary"]) - expected) < 1e-9
    assert result["result_units"]["shaft_power_kw_preliminary"] == "kW"


def test_phase3_condenser_missing_inputs_and_explicit_duty():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "condenser",
            "duty": {"value": "50000", "unit": "kW"},
            "overall_heat_transfer_coefficient": {"value": "800", "unit": "W/m2 K"},
            "hot_in_temperature": {"value": "120", "unit": "C"},
            "hot_out_temperature": {"value": "40", "unit": "C"},
            "cooling_in_temperature": {"value": "25", "unit": "C"},
            "cooling_out_temperature": {"value": "35", "unit": "C"},
        }
    }
    result = calculate_engineering("equipment_sizing", snapshot)
    assert result["status"] == "ready"
    assert float(result["results"]["lmtd_k"]) > 0
    assert float(result["results"]["heat_transfer_area_m2"]) > 0

    del snapshot["analysis_inputs"]["equipment"]["overall_heat_transfer_coefficient"]
    blocked = calculate_engineering("equipment_sizing", snapshot)
    assert blocked["status"] == "blocked"
    assert "equipment.overall_heat_transfer_coefficient.value/unit" in blocked["missing_inputs"]


def test_phase3_heat_exchanger_area_lmtd():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "heat_exchanger",
            "duty": {"value": "19550", "unit": "kW"},
            "overall_heat_transfer_coefficient": {"value": "1100", "unit": "W/m2 K"},
            "hot_in_temperature": {"value": "120", "unit": "C"},
            "hot_out_temperature": {"value": "82", "unit": "C"},
            "cold_in_temperature": {"value": "40", "unit": "C"},
            "cold_out_temperature": {"value": "110", "unit": "C"},
        }
    }
    result = calculate_engineering("equipment_sizing", snapshot)
    assert result["status"] == "ready"
    lmtd = float(result["results"]["lmtd_k"])
    area = float(result["results"]["heat_transfer_area_m2"])
    assert lmtd > 0
    assert abs(area - 19550 * 1000 / (1100 * lmtd)) < 1e-6


def test_phase3_reboiler_links_phase2_duty():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "reboiler",
            "overall_heat_transfer_coefficient": {"value": "1000", "unit": "W/m2 K"},
            "steam_temperature": {"value": "138.9", "unit": "C"},
            "process_temperature": {"value": "120", "unit": "C"},
        }
    }
    result = calculate_engineering("equipment_sizing", snapshot)
    assert result["status"] == "ready"
    phase2 = calculate_engineering("phase1_integrity_chain", snapshot)
    assert abs(float(result["results"]["duty_gj_h"]) - float(phase2["results"]["reboiler_duty_gj_h"])) < 1e-9
    assert float(result["results"]["heat_transfer_area_m2"]) > 0


def test_phase3_missing_properties_and_out_of_range_are_blockers():
    snapshot = _phase1_test_snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "blower",
            "actual_volumetric_flow": {"value": "125", "unit": "m3/s"},
            "pressure_rise": {"value": "18", "unit": "kPa"},
            "efficiency": {"value": "80", "unit": "percent"},
        }
    }
    missing = calculate_engineering("equipment_sizing", snapshot)
    assert missing["status"] == "blocked"
    assert "equipment.gas_density.value/unit" in missing["missing_inputs"]

    snapshot["analysis_inputs"]["equipment"] = {
        "type": "heat_exchanger",
        "duty": {"value": "100", "unit": "kW"},
        "overall_heat_transfer_coefficient": {"value": "1000", "unit": "W/m2 K"},
        "hot_in_temperature": {"value": "40", "unit": "C"},
        "hot_out_temperature": {"value": "35", "unit": "C"},
        "cold_in_temperature": {"value": "30", "unit": "C"},
        "cold_out_temperature": {"value": "50", "unit": "C"},
    }
    out_of_range = calculate_engineering("equipment_sizing", snapshot)
    assert out_of_range["status"] == "blocked"
    assert any("temperature" in item for item in out_of_range["missing_inputs"])


def test_phase2_duty_and_thermal_power_are_dimensionally_consistent():
    snapshot = _phase1_test_snapshot()
    result = calculate_engineering("phase1_integrity_chain", snapshot)
    results = result["results"]

    captured_tonne_h = float(results["captured_co2_tonne_h"])
    specific_duty = float(results["specific_regeneration_duty_gj_per_tonne"])
    reboiler_gj_h = float(results["reboiler_duty_gj_h"])
    thermal_mw = float(results["thermal_power_mw"])

    assert abs(reboiler_gj_h - captured_tonne_h * specific_duty) < 1e-9
    assert abs(thermal_mw - reboiler_gj_h / 3.6) < 1e-9

    higher_duty = _phase1_test_snapshot()
    higher_duty["operating_overrides"]["specific_regeneration_duty_gj_per_tonne"]["value"] = "4.0"
    higher_duty_result = calculate_engineering("phase1_integrity_chain", higher_duty)
    assert float(higher_duty_result["results"]["reboiler_duty_gj_h"]) > reboiler_gj_h
    assert float(higher_duty_result["results"]["thermal_power_mw"]) > thermal_mw


def test_phase2_missing_duty_or_hours_blocks_only_the_affected_chain():
    missing_duty = _phase1_test_snapshot()
    del missing_duty["operating_overrides"]["specific_regeneration_duty_gj_per_tonne"]
    duty_result = calculate_engineering("phase1_integrity_chain", missing_duty)
    assert duty_result["status"] == "blocked"
    assert "operating_overrides.specific_regeneration_duty_gj_per_tonne" in duty_result["missing_inputs"]
    assert duty_result["results"]["reboiler_duty_gj_h"] is None
    assert duty_result["results"]["thermal_power_mw"] is None

    missing_hours = _phase1_test_snapshot()
    del missing_hours["operating_overrides"]["operating_hours_per_year"]
    hours_result = calculate_engineering("phase1_integrity_chain", missing_hours)
    assert hours_result["status"] == "blocked"
    assert "operating_overrides.operating_hours_per_year" in hours_result["missing_inputs"]
    assert hours_result["results"]["annual_gross_capture_tonnes"] is None


def test_phase2_keeps_gross_residual_and_net_avoided_separate():
    result = calculate_engineering("phase1_integrity_chain", _phase1_test_snapshot())
    gross = float(result["results"]["annual_gross_capture_tonnes"])
    residual = float(result["results"]["annual_residual_co2_tonnes"])
    assert gross > 0
    assert residual > 0
    assert result["results"]["annual_net_avoided_co2_tonnes"] is None
    assert result["output_classifications"]["annual_net_avoided_co2_tonnes"] == "MISSING_INPUT"


def test_phase1_integrity_chain_rejects_gauge_pressure_and_wet_dry_mismatch():
    gauge = _phase1_test_snapshot()
    gauge["gas_stream"]["conditions"]["flow_reference_pressure"]["unit"] = "bar"
    gauge_result = calculate_engineering("phase1_integrity_chain", gauge)
    assert gauge_result["status"] == "blocked"
    assert any("flow_reference_pressure" in item for item in gauge_result["missing_inputs"])

    mismatched = _phase1_test_snapshot()
    mismatched["gas_stream"]["components"][0]["unit"] = "vol% wet"
    mismatched_result = calculate_engineering("phase1_integrity_chain", mismatched)
    assert mismatched_result["status"] == "blocked"
    assert mismatched_result["missing_inputs"]


def test_mass_balance_closes_and_returns_component_flows():
    response = calculate_engineering("mass_balance", _snapshot())
    assert response["status"] == "ready"
    assert response["results"]["total_gas_mass_flow_kg_s"] == "1"
    assert response["results"]["component_fraction_sum"] == "1"
    flows = {
        row["component_code"]: row["mass_flow_kg_s"]
        for row in response["results"]["component_mass_flows_kg_s"]
    }
    assert flows["co2"] == "0.2"
    assert flows["n2"] == "0.6"
    assert flows["o2"] == "0.2"


def test_component_and_co2_capture_balance_reject_negative_and_missing_inputs():
    negative = _snapshot()
    negative["gas_stream"]["components"][0]["value"] = "-0.20"
    response = calculate_engineering("co2_capture", negative)
    assert response["status"] == "blocked"
    assert "components.co2.value" in response["missing_inputs"]

    missing_capture = calculate_engineering("co2_capture", _snapshot())
    assert missing_capture["status"] == "blocked"
    assert "operating_overrides.co2_capture_fraction" in missing_capture["missing_inputs"]


def test_co2_capture_uses_explicit_fraction_only():
    response = calculate_engineering("co2_capture", _snapshot(capture_fraction="0.25"))
    assert response["status"] == "ready"
    assert response["results"]["inlet_co2_mass_flow_kg_s"] == "0.2"
    assert response["results"]["captured_co2_mass_flow_kg_s"] == "0.05"
    assert response["results"]["outlet_co2_mass_flow_kg_s"] == "0.15"


def test_invalid_units_and_closed_state_are_blocked():
    snapshot = _snapshot()
    snapshot["gas_stream"]["conditions"]["gas_flow_rate"]["unit"] = "mol/s"
    response = calculate_engineering("mass_balance", snapshot)
    assert response["status"] == "blocked"
    assert "conditions.gas_flow_rate.unit" in response["missing_inputs"]

    blocked = calculate_engineering("energy_balance", snapshot)
    assert blocked["status"] == "blocked"
    assert any("analysis_inputs.energy" in item for item in blocked["missing_inputs"])
    sizing = calculate_engineering("equipment_sizing", snapshot)
    assert sizing["status"] == "blocked"
    assert "equipment.type.supported_type" in sizing["missing_inputs"]


def test_calculation_reproducibility_hash_is_stable():
    snapshot = _snapshot(capture_fraction="0.25")
    first = calculate_engineering("co2_capture", snapshot)
    second = calculate_engineering("co2_capture", snapshot)
    assert first["input_hash"] == second["input_hash"]
    assert len(first["input_hash"]) == 64


def test_mass_balance_supports_explicit_molar_masses():
    snapshot = _snapshot(capture_fraction="0.25")
    snapshot["analysis_inputs"] = {
        "molar_masses": {
            "co2": {"value": "44", "unit": "kg/kmol"},
            "n2": {"value": "28", "unit": "kg/kmol"},
            "o2": {"value": "32", "unit": "kg/kmol"},
        },
        "co2_product_composition": {
            "co2": {"value": "95", "unit": "percent"},
        },
    }
    mass = calculate_engineering("mass_balance", snapshot)
    assert mass["status"] == "ready"
    assert mass["results"]["total_molar_flow_kmol_s"] is not None
    assert abs(float(mass["results"]["total_molar_flow_kmol_s"]) - 0.03222403) < 1e-6
    assert len(mass["results"]["component_molar_data"]) == 3
    capture = calculate_engineering("co2_capture", snapshot)
    assert capture["status"] == "ready"
    assert capture["results"]["co2_balance_closure_kg_s"] == "0"
    assert capture["results"]["co2_product_purity"]["co2_purity_percent"] == "95"


def test_volume_composition_and_normal_volume_flow_convert_with_explicit_reference_state():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "100", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "100", "unit": "Nm3/hour"},
                "flow_reference_temperature": {"value": "0", "unit": "°C"},
                "flow_reference_pressure": {"value": "1.01325", "unit": "bar(a)"},
            },
        },
        "analysis_inputs": {
            "molar_masses": {
                "co2": {"value": "44.01", "unit": "g/mol"},
            },
        },
    }

    basis = calculate_engineering("process_basis", snapshot)
    assert basis["status"] == "ready"
    assert basis["results"]["component_fractions"][0]["value"] == "1"
    assert basis["results"]["component_fractions"][0]["unit"] == "mole fraction"

    mass = calculate_engineering("mass_balance", snapshot)
    assert mass["status"] == "ready"
    flow_conversion = mass["results"]["flow_conversion"]
    assert flow_conversion["original_unit"] == "Nm3/hour"
    assert flow_conversion["converted_unit"] == "kg/s"
    assert flow_conversion["reference_temperature_K"] == "273.15"
    assert flow_conversion["reference_pressure_Pa"] == "101325"
    assert abs(float(mass["results"]["total_gas_mass_flow_kg_s"]) - 0.05455) < 0.00002
    assert mass["results"]["composition_conversion"][0]["mass_fraction"] == "1"


def test_normal_volume_and_volume_composition_block_without_required_conversion_data():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "vol%"},
                {"component_code": "n2", "value": "80", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "100000", "unit": "Nm3/hour"},
            },
        },
    }

    result = calculate_engineering("mass_balance", snapshot)
    assert result["status"] == "blocked"
    assert "conditions.flow_reference_temperature.value/unit" in result["missing_inputs"]
    assert "conditions.flow_reference_pressure.value/unit" in result["missing_inputs"]
    assert "analysis_inputs.molar_masses.co2.value/unit" in result["missing_inputs"]
    assert "analysis_inputs.molar_masses.n2.value/unit" in result["missing_inputs"]
    assert result["results"] == {}


def test_normal_volume_molar_balance_and_capture_need_only_explicit_reference_state():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "vol%"},
                {"component_code": "n2", "value": "74.95", "unit": "vol%"},
                {"component_code": "o2", "value": "5", "unit": "vol%"},
                {"component_code": "so2", "value": "200", "unit": "ppmv"},
                {"component_code": "nox", "value": "300", "unit": "ppmv"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "100000", "unit": "Nm3/hour"},
            },
        },
        "analysis_inputs": {
            "flow_reference_temperature": {
                "value": "0",
                "unit": "°C",
                "source_reference": "Explicit design-basis selection",
                "data_classification": "engineering_assumption",
            },
            "flow_reference_pressure": {
                "value": "1.01325",
                "unit": "bar(a)",
                "source_reference": "Explicit design-basis selection",
                "data_classification": "engineering_assumption",
            },
        },
        "operating_overrides": {
            "co2_capture_fraction": {"value": "0.9", "unit": "fraction"},
        },
    }

    balance = calculate_engineering("molar_balance", snapshot)
    assert balance["status"] == "ready"
    assert balance["results"]["composition_basis"] == "dry"
    assert balance["results"]["normal_volume_conversion"]["reference_state"][
        "flow_reference_temperature"
    ]["converted_value"] == "273.15"
    assert balance["results"]["co2_mass_flow_kg_s"] is not None
    assert not any("molar_masses" in item for item in balance["missing_inputs"])

    capture = calculate_engineering("co2_capture", snapshot)
    assert capture["status"] == "ready"
    inlet_tonne_hour = float(capture["results"]["inlet_co2_mass_flow_kg_s"]) * 3.6
    captured_tonne_hour = float(capture["results"]["captured_co2_mass_flow_kg_s"]) * 3.6
    assert abs(inlet_tonne_hour - 39.27) < 0.03
    assert abs(captured_tonne_hour - 35.34) < 0.03
    assert capture["results"]["flow_basis"] == "molar"
    assert capture["results"]["captured_co2_molar_flow_kmol_s"] is not None
    assert capture["method"]["equation_ids"] == ["EQ-GAS-IDEAL-001"]


def test_molar_balance_rejects_missing_or_gauge_reference_conditions():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "vol%"},
                {"component_code": "n2", "value": "80", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "100000", "unit": "Nm3/hour"},
            },
        },
    }

    missing_state = calculate_engineering("molar_balance", snapshot)
    assert missing_state["status"] == "blocked"
    assert "conditions.flow_reference_temperature.value/unit" in missing_state["missing_inputs"]
    assert "conditions.flow_reference_pressure.value/unit" in missing_state["missing_inputs"]

    snapshot["analysis_inputs"] = {
        "flow_reference_temperature": {"value": "0", "unit": "°C"},
        "flow_reference_pressure": {"value": "1.01325", "unit": "bar(g)"},
    }
    gauge_state = calculate_engineering("molar_balance", snapshot)
    assert gauge_state["status"] == "blocked"
    assert "conditions.flow_reference_pressure.value/unit" in gauge_state["missing_inputs"]


def test_molar_balance_matches_openstax_ideal_gas_example():
    response = calculate_engineering(
        "molar_balance",
        {
            "gas_stream": {
                "composition_basis": "dry",
                "components": [
                    {"component_code": "ch4", "value": "100", "unit": "vol%"},
                ],
                "conditions": {
                    "gas_flow_rate": {"value": "1.02", "unit": "Nm3/s"},
                    "flow_reference_temperature": {"value": "298", "unit": "K"},
                    "flow_reference_pressure": {"value": "0.980", "unit": "atm"},
                },
            },
        },
    )

    assert response["status"] == "ready"
    molar_flow_kmol_s = float(response["results"]["total_gas_molar_flow_kmol_s"])
    assert abs(molar_flow_kmol_s - 0.0408) < 0.0002
    assert response["method"]["equation_ids"] == ["EQ-GAS-IDEAL-001"]


def test_volume_fraction_ppmv_and_basis_mismatch_are_explicit():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "vol% dry"},
                {"component_code": "n2", "value": "79.98", "unit": "vol% dry"},
                {"component_code": "so2", "value": "200", "unit": "ppmv dry"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "1", "unit": "kg/s"},
            },
        },
    }
    valid = calculate_engineering("process_basis", snapshot)
    assert valid["status"] == "ready"
    assert [row["value"] for row in valid["results"]["component_fractions"]] == [
        "0.2",
        "0.7998",
        "0.0002",
    ]

    snapshot["gas_stream"]["composition_basis"] = "wet"
    mismatched = calculate_engineering("process_basis", snapshot)
    assert mismatched["status"] == "blocked"
    assert "components.co2.basis" in mismatched["missing_inputs"]
    assert any("stated on a dry basis" in warning for warning in mismatched["warnings"])

    snapshot["gas_stream"]["composition_basis"] = "dry"
    snapshot["gas_stream"]["components"][0]["unit"] = "ppm"
    unsupported_unit = calculate_engineering("process_basis", snapshot)
    assert unsupported_unit["status"] == "blocked"
    assert "components.co2.unit" in unsupported_unit["missing_inputs"]


def test_normal_volume_conversion_rejects_gauge_pressure():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "n2", "value": "100", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "1000", "unit": "Nm3/hour"},
                "flow_reference_temperature": {"value": "273.15", "unit": "K"},
                "flow_reference_pressure": {"value": "1.01325", "unit": "bar(g)"},
            },
        },
        "analysis_inputs": {
            "molar_masses": {
                "n2": {"value": "28.0134", "unit": "kg/kmol"},
            },
        },
    }

    result = calculate_engineering("mass_balance", snapshot)

    assert result["status"] == "blocked"
    assert "conditions.flow_reference_pressure.value/unit" in result["missing_inputs"]
    assert result["results"] == {}


def test_explicit_sensible_energy_and_specific_energy():
    snapshot = _snapshot(capture_fraction="0.25")
    snapshot["analysis_inputs"] = {
        "energy": {
            "boundary": "Adsorption-bed regeneration boundary",
            "reference_states": "Inlet 298 K; outlet 373 K",
            "heat_loss_or_duty_method": "Direct enthalpy-based sensible duty; no loss term",
            "sensible_terms": [
                {
                    "mass_flow_kg_s": {"value": "10", "unit": "kg/s"},
                    "cp_kj_kg_k": {"value": "2", "unit": "kJ/kg K"},
                    "delta_t_k": {"value": "50", "unit": "K"},
                }
            ],
        }
    }
    response = calculate_engineering("energy_balance", snapshot)
    assert response["status"] == "ready"
    assert response["results"]["total_sensible_heat_duty_kw"] == "1000"
    assert response["results"]["captured_co2_tonne_h"] == "0.18"
    assert response["results"]["specific_energy_mj_per_tonne_co2"] == "20000"


def test_supported_preliminary_equipment_sizing():
    snapshot = _snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "adsorption_column",
            "volumetric_flow": {"value": "1", "unit": "m3/s"},
            "superficial_velocity": {"value": "0.25", "unit": "m/s"},
            "bed_height": {"value": "5", "unit": "m"},
        }
    }
    response = calculate_engineering("equipment_sizing", snapshot)
    assert response["status"] == "ready"
    assert abs(float(response["results"]["cross_section_area_m2"]) - 4.0) < 1e-6
    assert abs(float(response["results"]["diameter_m"]) - 2.256758) < 1e-5
    assert response["results"]["bed_volume_m3"]


def test_equipment_sizing_blocks_zero_velocity_and_invalid_heat_exchanger():
    snapshot = _snapshot()
    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "adsorption_column",
            "volumetric_flow": {"value": "1", "unit": "m3/s"},
            "superficial_velocity": {"value": "0", "unit": "m/s"},
            "bed_height": {"value": "5", "unit": "m"},
        }
    }
    blocked_column = calculate_engineering("equipment_sizing", snapshot)
    assert blocked_column["status"] == "blocked"
    assert any("positive_flow_and_velocity" in item for item in blocked_column["missing_inputs"])

    snapshot["analysis_inputs"] = {
        "equipment": {
            "type": "heat_exchanger",
            "duty": {"value": "-100", "unit": "kW"},
            "overall_heat_transfer_coefficient": {"value": "100", "unit": "W/m2 K"},
            "log_mean_temperature_difference": {"value": "10", "unit": "K"},
        }
    }
    blocked_exchanger = calculate_engineering("equipment_sizing", snapshot)
    assert blocked_exchanger["status"] == "blocked"
    assert any("positive_duty" in item for item in blocked_exchanger["missing_inputs"])


def test_adsorbent_degradation_and_process_run():
    snapshot = _snapshot(capture_fraction="0.25")
    snapshot["analysis_inputs"] = {
        "adsorbent": {
            "initial_capacity": "1",
            "final_capacity": "0.8",
            "capacity_unit": "mmol/g",
            "cycles": "100",
        }
    }
    degradation = calculate_engineering("adsorbent_degradation", snapshot)
    assert degradation["status"] == "ready"
    assert degradation["results"]["capacity_loss_fraction"] == "0.2"
    process_run = calculate_engineering("process_run", snapshot)
    assert process_run["status"] == "ready"
    assert process_run["results"]["co2_capture"]["status"] == "ready"
    assert process_run["results"]["validation"]["closure_absolute"] == "0"


def test_adsorbent_working_capacity_and_inventory_use_explicit_inputs():
    snapshot = _snapshot(capture_fraction="0.5")
    snapshot["engineering_design_basis"] = {
        "version": 1,
        "sections": {
            "adsorbent": {
                "adsorption_capacity": {
                    "value": "0.30",
                    "unit": "kg CO2/kg adsorbent",
                    "status": "literature_derived",
                    "doi": "10.0000/source",
                    "source_location": "Table 3",
                },
                "regeneration_capacity": {
                    "value": "0.10",
                    "unit": "kg CO2/kg adsorbent",
                    "status": "measured",
                    "document_identifier": "test report",
                    "source_location": "Page 4",
                },
            },
            "operating_conditions": {
                "cycle_time": {
                    "value": "60",
                    "unit": "s",
                    "status": "unverified",
                },
            },
        },
    }

    working_capacity = calculate_engineering("adsorbent_working_capacity", snapshot)
    assert working_capacity["status"] == "ready"
    assert working_capacity["results"]["unit"] == "mol/kg"
    assert float(working_capacity["results"]["working_capacity"]) > 4.54
    assert working_capacity["results"]["original_adsorption_unit"] == "kg CO2/kg adsorbent"
    adsorption_source = next(
        source
        for source in working_capacity["sources"]
        if source.get("input") == "adsorption_capacity"
    )
    assert adsorption_source["doi"] == "10.0000/source"
    assert adsorption_source["source_location"] == "Table 3"

    inventory = calculate_engineering("adsorbent_inventory", snapshot)
    assert inventory["status"] == "ready"
    assert inventory["results"]["captured_co2_mass_flow_kg_s"] == "0.1"
    assert inventory["results"]["cycle_time_s"] == "60"
    assert abs(float(inventory["results"]["preliminary_adsorbent_inventory_kg"]) - 30) < 0.001


def test_direct_imported_working_capacity_is_not_confused_with_equilibrium_capacity():
    snapshot = _snapshot(capture_fraction="0.5")
    snapshot["material"] = {
        "properties": [
            {
                "label": "Working capacity",
                "value": "1.2",
                "unit": "mmol CO2/g",
                "classification": "engineering_assumption",
                "unit_source": "Unit stated in uploaded workbook.",
                "provenance": "CARBONWISE_Test_Dataset.xlsx; Illustrative assumption",
            },
        ],
    }

    working_capacity = calculate_engineering("adsorbent_working_capacity", snapshot)
    assert working_capacity["status"] == "ready"
    assert working_capacity["results"]["working_capacity"] == "1.2"
    assert working_capacity["results"]["unit"] == "mol/kg"
    assert working_capacity["results"]["capacity_source_type"] == (
        "directly_supplied_working_capacity"
    )
    assert working_capacity["results"]["data_classification"] == "engineering_assumption"
    assert any("not derived from equilibrium" in warning for warning in working_capacity["warnings"])

    inventory = calculate_engineering("adsorbent_inventory", snapshot)
    assert inventory["status"] == "blocked"
    assert "engineering_design_basis.operating_conditions.cycle_time.value" in (
        inventory["missing_inputs"]
    )


def test_adsorbent_inventory_handles_equivalent_units_and_blocks_unknown_units():
    snapshot = {
        "engineering_design_basis": {
            "sections": {
                "adsorbent": {
                    "adsorption_capacity": {"value": "2", "unit": "mmol/g"},
                    "regeneration_capacity": {"value": "0.5", "unit": "mol/kg"},
                },
            },
        },
    }
    equivalent = calculate_engineering("adsorbent_working_capacity", snapshot)
    assert equivalent["status"] == "ready"
    assert equivalent["results"]["unit"] == "mol/kg"
    assert float(equivalent["results"]["working_capacity"]) == 1.5

    snapshot["engineering_design_basis"]["sections"]["adsorbent"]["adsorption_capacity"]["unit"] = "unknown"
    unsupported = calculate_engineering("adsorbent_working_capacity", snapshot)
    assert unsupported["status"] == "blocked"
    assert any("unit" in item for item in unsupported["missing_inputs"])


def test_emissions_are_blocked_without_source_factor():
    snapshot = _snapshot()
    snapshot["analysis_inputs"] = {
        "emissions": {
            "energy_consumption": {
                "value": "3600",
                "unit": "kWh/h",
                "source": "Synthetic test meter",
            },
        }
    }
    response = calculate_engineering("emissions", snapshot)
    assert response["status"] == "blocked"
    assert "analysis_inputs.emissions.emission_factor_kg_co2_per_kwh.value" in response["missing_inputs"]


def test_carbon_accounting_prevents_double_counting():
    snapshot = _snapshot(capture_fraction="0.25")
    snapshot["analysis_inputs"] = {
        "emissions": {
            "energy_consumption": {
                "value": "3600",
                "unit": "kWh/h",
                "source": "Synthetic test meter",
            },
            "emission_factor_kg_co2_per_kwh": {
                "value": "0.4",
                "unit": "kg CO2/kWh",
                "source": "Synthetic test factor",
            },
        },
        "carbon_accounting": {
            "permanent_storage_fraction": {
                "value": "0.6",
                "unit": "fraction",
                "source": "Synthetic test allocation",
            },
            "recovered_utilized_fraction": {
                "value": "0.5",
                "unit": "fraction",
                "source": "Synthetic test allocation",
            },
            "baseline_reference_kg_co2_s": {
                "value": "0.25",
                "unit": "kg CO2/s",
                "source": "Synthetic test baseline",
            },
        },
    }
    response = calculate_engineering("carbon_accounting", snapshot)
    assert response["status"] == "blocked"
    assert any("permanent_storage_fraction/recovered_utilized_fraction" in item for item in response["missing_inputs"])


def test_capture_optimization_is_always_blocked():
    response = calculate_engineering("capture_optimization", _snapshot())
    assert response["status"] == "blocked"
    assert "optimization.validated_process_model" in response["missing_inputs"]
    assert "optimization.objective_function" in response["missing_inputs"]


def _money(value: str, currency: str = "USD") -> dict:
    return {
        "value": value,
        "currency": currency,
        "basis": "constant software test currency",
        "date": "2026-11-25",
        "source": "Synthetic test assumption",
    }


def test_economics_npv_and_payback_are_explicit():
    snapshot = _snapshot()
    snapshot["analysis_inputs"] = {
        "economics": {
            "capex": _money("100"),
            "annual_opex": _money("10"),
            "energy_utility_cost": _money("5"),
            "adsorbent_replacement": _money("5"),
            "maintenance": _money("5"),
            "labor": _money("5"),
            "annual_net_cash_flow": _money("30"),
            "project_lifetime_years": "5",
            "discount_rate_fraction": "0.10",
        }
    }
    response = calculate_engineering("economics", snapshot)
    assert response["status"] == "ready"
    assert response["results"]["currency"] == "USD"
    assert response["results"]["payback_status"] == "achieved"
    assert response["results"]["npv"] != ""


def test_blower_and_separator_sizing_are_preliminary_and_unit_checked():
    blower = _snapshot()
    blower["analysis_inputs"] = {
        "equipment": {
            "type": "blower",
            "volumetric_flow": {"value": "10", "unit": "m3/s"},
            "pressure_rise": {"value": "5", "unit": "kPa"},
            "efficiency": {"value": "75", "unit": "percent"},
        }
    }
    blower_result = calculate_engineering("equipment_sizing", blower)
    assert blower_result["status"] == "ready"
    assert abs(float(blower_result["results"]["shaft_power_kw_preliminary"]) - 66.66666666666667) < 1e-12

    separator = _snapshot()
    separator["analysis_inputs"] = {
        "equipment": {
            "type": "separator",
            "volumetric_flow": {"value": "18", "unit": "m3/h"},
            "residence_time": {"value": "10", "unit": "min"},
        }
    }
    separator_result = calculate_engineering("equipment_sizing", separator)
    assert separator_result["status"] == "ready"
    assert float(separator_result["results"]["liquid_or_gas_volume_m3_preliminary"]) == 3.0

    invalid = _snapshot()
    invalid["analysis_inputs"] = {
        "equipment": {
            "type": "blower",
            "volumetric_flow": {"value": "-1", "unit": "m3/s"},
            "pressure_rise": {"value": "5", "unit": "kPa"},
            "efficiency": {"value": "75", "unit": "percent"},
        }
    }
    invalid_result = calculate_engineering("equipment_sizing", invalid)
    assert invalid_result["status"] == "blocked"


def test_economics_missing_currency_is_blocked():
    snapshot = _snapshot()
    snapshot["analysis_inputs"] = {
        "economics": {
            "capex": {"value": "100", "basis": "test", "date": "2026-11-25", "source": "test"},
        }
    }
    response = calculate_engineering("economics", snapshot)
    assert response["status"] == "blocked"
    assert any("currency/basis/date/source" in item for item in response["missing_inputs"])


def test_report_exports_use_persisted_trace_and_produce_csv_xlsx_pdf():
    project = SimpleNamespace(id="11111111-1111-1111-1111-111111111111", name="Synthetic project")
    scenario = SimpleNamespace(
        id="22222222-2222-2222-2222-222222222222",
        name="Synthetic scenario",
        input_snapshot={"gas_stream": {"name": "Synthetic"}},
        validation_report={"completeness": "incomplete", "missing_inputs": ["test"]},
    )
    run = SimpleNamespace(
        id="33333333-3333-3333-3333-333333333333",
        calculation_type="economics",
        status="blocked",
        calculation_version="mp3-impact-economics-1.0",
        input_hash="a" * 64,
        created_at=SimpleNamespace(isoformat=lambda: "2026-11-25T00:00:00+00:00"),
        missing_inputs=["analysis_inputs.economics.capex"],
        warnings=["Synthetic incomplete report"],
        results={},
        assumptions=[],
        sources=[],
        method={"equation": "No result"},
    )
    csv_bytes = export_csv(project, scenario, [run])
    assert b"33333333-3333-3333-3333-333333333333" in csv_bytes
    assert b"mp3-impact-economics-1.0" in csv_bytes

    xlsx_bytes = export_xlsx(project, scenario, [run])
    workbook = load_workbook(io.BytesIO(xlsx_bytes), read_only=True)
    assert "Report Summary" in workbook.sheetnames
    assert "Calculation Runs" in workbook.sheetnames

    pdf_bytes = export_pdf(project, scenario, [run])
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"33333333-3333-3333-3333-333333333333" in pdf_bytes


def test_report_marks_input_snapshot_hash_mismatch_stale():
    from backend.app.services.reports import build_report_payload

    project = SimpleNamespace(id="11111111-1111-1111-1111-111111111111", name="Synthetic project")
    scenario = SimpleNamespace(
        id="22222222-2222-2222-2222-222222222222",
        name="Synthetic scenario",
        input_snapshot={"gas_stream": {"name": "Updated"}},
        validation_report={"completeness": "complete"},
    )
    run = SimpleNamespace(
        id="33333333-3333-3333-3333-333333333333",
        calculation_type="process_basis",
        status="ready",
        calculation_version="test-v1",
        input_hash="0" * 64,
        input_snapshot={"gas_stream": {"name": "Previous"}},
        created_at=SimpleNamespace(isoformat=lambda: "2026-11-25T00:00:00+00:00"),
        missing_inputs=[],
        warnings=[],
        results={"preliminary_state": "test"},
        assumptions=[],
        sources=[],
        method={"equation": "test"},
    )
    payload = build_report_payload(project, scenario, [run])
    assert payload["runs"][0]["stale"] is True


def test_phase6_process_chain_exposes_core_and_optional_stage_dependencies():
    snapshot = _snapshot(capture_fraction="0.25")
    snapshot["engineering_design_basis"] = {
        "version": 1,
        "sections": {
            "adsorbent": {
                "adsorption_capacity": {"value": "0.30", "unit": "kg CO2/kg adsorbent", "status": "literature_derived"},
                "regeneration_capacity": {"value": "0.10", "unit": "kg CO2/kg adsorbent", "status": "measured"},
            },
            "operating_conditions": {
                "cycle_time": {"value": "60", "unit": "s", "status": "measured"},
            },
        },
    }
    snapshot["analysis_inputs"] = {
        "energy": {
            "boundary": "Adsorption-bed regeneration boundary",
            "reference_states": "Explicit inlet/outlet reference states",
            "heat_loss_or_duty_method": "Sensible duty only",
            "sensible_terms": [{
                "mass_flow_kg_s": {"value": "10", "unit": "kg/s"},
                "cp_kj_kg_k": {"value": "2", "unit": "kJ/kg K"},
                "delta_t_k": {"value": "50", "unit": "K"},
            }],
        },
        "equipment": {
            "type": "adsorption_column",
            "volumetric_flow": {"value": "1", "unit": "m3/s"},
            "superficial_velocity": {"value": "0.25", "unit": "m/s"},
            "bed_height": {"value": "5", "unit": "m"},
        },
    }
    response = calculate_engineering("process_chain", snapshot)
    assert response["status"] == "blocked"
    assert response["results"]["core_ready"] is True
    assert response["results"]["optional_impact_and_economics_ready"] is False
    stages = response["results"]["stages"]
    assert stages["mass_balance"]["status"] == "ready"
    assert stages["co2_capture"]["status"] == "ready"
    assert stages["adsorbent_inventory"]["status"] == "ready"
    assert stages["energy_balance"]["status"] == "ready"
    assert stages["equipment_sizing"]["status"] == "ready"
    assert stages["equipment_sizing"]["results"]["validation_status"] == "preliminary_not_certified"
