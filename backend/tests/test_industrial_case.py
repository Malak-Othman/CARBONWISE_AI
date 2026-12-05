import hashlib

import pytest

from backend.app.services.engineering import calculate_engineering
from backend.app.services.industrial_case import (
    INDUSTRIAL_CASE_PATH,
    _normal_flow_nm3_h,
)
from backend.app.services.workbook_loader import load_benchmark_workbook
from backend.app.services.workbook_import import (
    imported_workbook_snapshot,
    inspect_engineering_workbook,
)


def test_workbook_loads_all_expected_worksheets_and_preserves_source():
    original = INDUSTRIAL_CASE_PATH.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    data = load_benchmark_workbook()

    assert data["sha256"] == digest
    assert data["worksheet_names"] == [
        "Cover_&_References",
        "1_Material_Properties",
        "2_Adsorption_&_Kinetics",
        "3_Plant_&_Flue_Gas",
        "4_Process_&_Equipment",
        "5_TEA_&_Financials",
        "6_ML_&_Validation_Data",
        "7_Energy_&_Heat_Balance",
    ]
    assert INDUSTRIAL_CASE_PATH.read_bytes() == original


def test_excel_cement_benchmark_calculation():
    response = calculate_engineering("industrial_case", {})
    assert response["status"] == "ready"
    assert response["calculation_version"] == "cement-benchmark-1.0"
    assert response["results"]["case_id"] == "EXCEL_CEMENT_BENCHMARK"

    co2 = response["results"]["calculations"]["co2"]
    assert co2["inlet_mass_flow_kg_hour"] == 123750
    assert co2["captured_mass_flow_kg_hour"] == 111375
    assert co2["residual_mass_flow_kg_hour"] == 12375
    assert co2["captured_annual_tonne_year"] == 891000

    adsorbent = response["results"]["calculations"]["adsorbent"]
    assert adsorbent["bed_count"] == 4
    assert adsorbent["bed_volume_m3"] == 226
    assert adsorbent["total_bed_volume_m3"] == 904

    economics = response["results"]["calculations"]["economics"]
    assert economics["installed_capex_USD"] == 138500000
    assert economics["annual_opex_USD_year"] == 30420000


def test_cement_benchmark_normal_flow_preserves_hourly_value_and_converts_seconds():
    response = calculate_engineering("industrial_case", {})
    flow = response["results"]["calculations"]["flue_gas"]
    assert flow["normal_flow_Nm3_hour"] == 340_000

    nominal_only = {
        "worksheets": {
            "3_Plant_&_Flue_Gas": {
                "parameters": [{
                    "item": "3.6a",
                    "value": "Nominal: 94.4 Nm³/s",
                    "unit": "Nm³/h",
                }]
            }
        }
    }
    assert (_normal_flow_nm3_h(nominal_only), "Nm³/h") == (339_840, "Nm³/h")


def test_cement_benchmark_regeneration_and_steam_unit_conversions():
    response = calculate_engineering("industrial_case", {})
    energy = response["results"]["calculations"]["energy"]

    assert (energy["regeneration_specific_duty_gj_tonne"], "GJ/t") == (2.55, "GJ/t")
    assert (
        energy["calculated_regeneration_duty_MWth"],
        "MWth",
    ) == (pytest.approx(78.890625), "MWth")
    assert (
        energy["calculated_steam_flow_kg_hour"],
        "kg/h",
    ) == (pytest.approx(53_460), "kg/h")
    assert (
        energy["calculated_steam_latent_duty_MWth"],
        "MWth",
    ) == (pytest.approx(32.68485), "MWth")
    assert (energy["workbook_full_scale_steam_flow_kg_hour"], "kg/h") == (
        58_000,
        "kg/h",
    )
    assert energy["calculated_steam_flow_kg_hour"] != (
        energy["workbook_full_scale_steam_flow_kg_hour"]
    )


def test_ergun_uses_nominal_extrudate_and_converts_density_to_50c():
    response = calculate_engineering("industrial_case", {})
    equipment = response["results"]["calculations"]["equipment"]

    assert (equipment["particle_diameter_m"], "m") == (
        pytest.approx(0.0025),
        "m",
    )
    assert (equipment["gas_density_normal_kg_Nm3"], "kg/Nm3") == (
        1.34,
        "kg/Nm3",
    )
    assert (equipment["ergun_temperature_C"], "degC") == (50.0, "degC")
    assert (
        equipment["ergun_pressure_bar_abs_provisional"],
        "bar(a)",
    ) == (1.015, "bar(a)")
    assert (
        equipment["gas_density_kg_m3_at_50C"],
        "kg/m3",
    ) == (pytest.approx(1.134902205110448), "kg/m3")
    assert (
        equipment["workbook_benchmark_pressure_drop_kPa"],
        "kPa",
    ) == (5.2, "kPa")
    assert (
        equipment["ergun_calculated_pressure_drop_kPa"],
        "kPa",
    ) == (pytest.approx(16.50691294067415), "kPa")
    assert equipment["ergun_calculated_pressure_drop_kPa"] != (
        equipment["workbook_benchmark_pressure_drop_kPa"]
    )
    assert any(
        "provisional" in assumption["limitation"]
        and "stack-base pressure" in assumption["limitation"]
        for assumption in response["assumptions"]
    )


def test_sensible_heat_uses_workbook_temperature_range_and_mass_bases():
    response = calculate_engineering("industrial_case", {})
    energy = response["results"]["calculations"]["energy"]

    assert (energy["adsorbent_sensible_heat_capacity_kJ_kg_K"], "kJ/(kg·K)") == (
        1.38,
        "kJ/(kg·K)",
    )
    assert (energy["adsorbent_sensible_start_temperature_C"], "°C") == (50.0, "°C")
    assert (energy["adsorbent_sensible_end_temperature_C"], "°C") == (115.0, "°C")
    assert (energy["adsorbent_sensible_temperature_difference_K"], "K") == (
        65.0,
        "K",
    )
    assert (energy["adsorbent_sensible_mass_per_bed_kg"], "kg/bed") == (
        117_500,
        "kg/bed",
    )
    assert (
        energy["adsorbent_sensible_total_mass_four_beds_kg"],
        "kg",
    ) == (470_000, "kg")
    assert (
        energy["calculated_adsorbent_sensible_per_bed_GJ"],
        "GJ/bed",
    ) == (pytest.approx(10.53975), "GJ/bed")
    assert (
        energy["calculated_adsorbent_sensible_total_four_beds_GJ"],
        "GJ",
    ) == (pytest.approx(42.159), "GJ")
    assert (energy["workbook_adsorbent_sensible_cycle_GJ"], "GJ/cycle") == (
        10.1,
        "GJ/cycle",
    )
    assert any(
        "scope and heat-recovery basis are unconfirmed" in assumption["limitation"]
        and "peak thermal power is inferred" in assumption["limitation"]
        for assumption in response["assumptions"]
    )


def test_cement_benchmark_tea_costs_and_emissions_keep_source_bases_separate():
    response = calculate_engineering("industrial_case", {})
    calculations = response["results"]["calculations"]
    energy = calculations["energy"]
    economics = calculations["economics"]
    carbon = calculations["carbon"]

    assert economics["installed_capex_USD"] == 138_500_000
    assert economics["calculated_crf"] == pytest.approx(0.09367877905196811)
    assert economics["annual_opex_USD_year"] == 30_420_000
    assert calculations["co2"]["captured_annual_tonne_year"] == 891_000
    assert economics["calculated_lcoc_USD_tCO2"] == pytest.approx(48.70315476845969)
    assert economics["workbook_lcoc_benchmark_USD_tCO2"] == 58.20

    assert energy["tea_electricity_consumption_kWh_tCO2"] == 135
    assert energy["full_scale_reference_electricity_consumption_kWh_tCO2"] == 142
    assert energy["full_scale_reference_electric_power_kW"] == 15_850
    assert energy["calculated_annual_electricity_consumption_kWh"] == 120_285_000
    assert economics["tea_electricity_price_USD_kWh"] == pytest.approx(0.07)
    assert economics["calculated_annual_electricity_cost_USD_year"] == pytest.approx(
        8_419_950
    )
    assert economics["workbook_annual_electricity_cost_USD_year"] == 8_420_000

    assert energy["regeneration_specific_duty_gj_tonne"] == 2.55
    assert energy["tea_thermal_cost_specific_duty_GJ_tCO2"] == 2.60
    assert energy["tea_thermal_price_USD_GJ"] == 5.50
    assert energy["calculated_annual_thermal_energy_GJ"] == 2_316_600
    assert economics["calculated_annual_thermal_cost_USD_year"] == pytest.approx(
        12_741_300
    )
    assert economics["workbook_annual_thermal_cost_USD_year"] == 12_740_000

    assert carbon["calculated_electricity_only_net_avoided_fraction"] == pytest.approx(
        0.84897
    )
    assert carbon["workbook_power_steam_net_avoided_benchmark_fraction"] == 0.845
    assert carbon["net_avoided_electricity_basis_kWh_tCO2"] == 135
    assert carbon["steam_emissions_included"] is False
    assert carbon["steam_emission_factor_kg_CO2_per_GJ"] is None
    assert any(
        "steam_emissions_factor_kg_CO2_per_GJ" in missing
        for missing in response["missing_inputs"]
    )
    assert any(
        "OPEX components leave about $2.05M/year unitemized" in assumption["limitation"]
        for assumption in response["assumptions"]
    )


def _imported_cement_scenario(capture_fraction: float = 0.9) -> dict:
    content = INDUSTRIAL_CASE_PATH.read_bytes()
    imported = imported_workbook_snapshot(
        inspect_engineering_workbook(
            content,
            INDUSTRIAL_CASE_PATH.name,
            "project-dataset-id",
            hashlib.sha256(content).hexdigest(),
        )
    )
    return {
        "scenario_context": {
            "project_id": "project-id",
            "scenario_name": f"Capture target {capture_fraction:.0%}",
        },
        "imported_workbook_inputs": imported,
        "operating_overrides": {
            "co2_capture_fraction": {
                "value": capture_fraction,
                "unit": "fraction",
            }
        },
    }


def test_cement_scenario_calculation_uses_persisted_inputs_and_separate_benchmark():
    base = _imported_cement_scenario(0.9)
    changed = _imported_cement_scenario(0.75)
    changed["source"] = {
        "metadata_values": {
            "co2_inlet_mass_flow": {
                "value": "100000",
                "unit": "kg/h",
            },
            "annual_co2_emissions": {
                "value": "800000",
                "unit": "t/yr",
            },
        }
    }
    changed["material"] = {
        "properties": [
            {"item_code": "1.5b", "value": "600", "unit": "kg/m3"},
        ]
    }
    changed["process_configuration"] = {
        "cycle_metadata": {
            "workbook_items": [
                {
                    "item_code": "4.2b",
                    "value": "200 m3 per bed; 3 active vessels",
                    "unit": "m3, count",
                }
            ]
        }
    }

    base_result = calculate_engineering("industrial_case", base)
    changed_result = calculate_engineering("industrial_case", changed)

    assert base_result["status"] == changed_result["status"] == "ready"
    assert base_result["results"]["case_id"] == "PROJECT_CEMENT_SCENARIO"
    assert base_result["results"]["case_name"] == "Capture target 90%"
    assert base_result["results"]["calculations"]["co2"]["captured_mass_flow_kg_hour"] == 111375
    assert changed_result["results"]["calculations"]["co2"]["capture_fraction"] == 0.75
    assert changed_result["results"]["calculations"]["co2"]["captured_mass_flow_kg_hour"] == 75000
    assert changed_result["results"]["calculations"]["co2"]["captured_annual_tonne_year"] == 600000
    assert changed_result["results"]["calculations"]["adsorbent"]["bed_count"] == 3
    assert changed_result["results"]["calculations"]["adsorbent"]["bed_volume_m3"] == 200
    assert changed_result["results"]["calculations"]["adsorbent"]["calculated_adsorbent_inventory_tonne"] == 360
    assert changed_result["results"]["benchmark_reference"]["classification"] == "unverified_benchmark"
    assert changed_result["results"]["calculations"]["economics"]["workbook_lcoc_benchmark_USD_tCO2"] == 58.2
    assert changed_result["results"]["source_metadata"]["dataset_id"] == "project-dataset-id"


def test_cement_scenario_reports_missing_imports_without_benchmark_fallback():
    scenario = _imported_cement_scenario()
    imported = scenario["imported_workbook_inputs"]
    for worksheet in imported["worksheet_values"]:
        worksheet["fields"] = [
            field
            for field in worksheet["fields"]
            if field.get("source", {}).get("item_code") != "5.2"
        ]

    result = calculate_engineering("industrial_case", scenario)

    assert result["status"] == "blocked"
    assert "imported_workbook_inputs.5_TEA_&_Financials.5.2" in result["missing_inputs"]
    assert result["results"]["calculations"] == {}
    assert result["results"]["benchmark_reference"]["status"] == "unavailable_until_imported"


def test_excel_benchmark_reports_unresolved_data_conflicts():
    response = calculate_engineering("industrial_case", {})
    warnings = " ".join(response["warnings"])
    assert "0.5" in warnings
    assert "142.0 kWh/t" in warnings
    assert "LCOC" in warnings
    assert any("particle.diameter" in item for item in response["missing_inputs"])
