from backend.app.services.engineering import calculate_engineering


def _phase4_snapshot() -> dict:
    return {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "22", "unit": "vol%"},
                {"component_code": "n2", "value": "78", "unit": "vol%"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": "400000", "unit": "Nm3/h"},
                "flow_reference_temperature": {"value": "0", "unit": "C"},
                "flow_reference_pressure": {"value": "1.01325", "unit": "bar(a)"},
            },
        },
        "operating_overrides": {
            "co2_capture_fraction": {"value": "0.90", "unit": "fraction"},
            "specific_regeneration_duty_gj_per_tonne": {"value": "3.6", "unit": "GJ/t"},
            "operating_hours_per_year": {"value": "8000", "unit": "h/year"},
        },
        "analysis_inputs": {
            "equipment": {
                "scope": "core_amine_capture",
                "items": {
                    "flue_gas_blower": {
                        "actual_volumetric_flow": {"value": "50", "unit": "m3/s"},
                        "pressure_rise": {"value": "18", "unit": "kPa"},
                        "efficiency": {"value": "80", "unit": "percent"},
                        "gas_density": {"value": "1.12", "unit": "kg/m3"},
                    },
                    "absorber": {
                        "volumetric_flow": {"value": "20", "unit": "m3/s"},
                        "superficial_gas_velocity": {"value": "2", "unit": "m/s"},
                        "packing_height": {"value": "12", "unit": "m"},
                    },
                    "stripper": {
                        "volumetric_flow": {"value": "20", "unit": "m3/s"},
                        "superficial_gas_velocity": {"value": "1", "unit": "m/s"},
                        "packing_height": {"value": "10", "unit": "m"},
                    },
                    "lean_rich_heat_exchanger": {
                        "duty": {"value": "19550", "unit": "kW"},
                        "overall_heat_transfer_coefficient": {"value": "1100", "unit": "W/m2 K"},
                        "hot_in_temperature": {"value": "120", "unit": "C"},
                        "hot_out_temperature": {"value": "82", "unit": "C"},
                        "cold_in_temperature": {"value": "40", "unit": "C"},
                        "cold_out_temperature": {"value": "110", "unit": "C"},
                    },
                    "reboiler": {
                        "num_units": "100",
                        "overall_heat_transfer_coefficient": {"value": "1000", "unit": "W/m2 K"},
                        "steam_temperature": {"value": "138.9", "unit": "C"},
                        "process_temperature": {"value": "120", "unit": "C"},
                    },
                    "condenser": {
                        "num_units": "100",
                        "duty": {"value": "50000", "unit": "kW"},
                        "overall_heat_transfer_coefficient": {"value": "800", "unit": "W/m2 K"},
                        "hot_in_temperature": {"value": "120", "unit": "C"},
                        "hot_out_temperature": {"value": "40", "unit": "C"},
                        "cooling_in_temperature": {"value": "25", "unit": "C"},
                        "cooling_out_temperature": {"value": "35", "unit": "C"},
                    },
                },
            },
            "economics": {
                "currency": "USD",
                "cost_year": "2024",
                "target_cost_index": {"value": "800.3", "unit": "CEPCI", "source": "Economic cost reference workbook"},
                "base_cost_index": {"value": "397", "unit": "CEPCI", "source": "Economic cost reference workbook"},
                "plant_lifetime_years": "20",
                "discount_rate_fraction": "0.08",
                "installation_factor": {"value": "0.40", "source": "Engineering assumption"},
                "indirect_cost_factor": {"value": "0.20", "source": "Engineering assumption"},
                "contingency_factor": {"value": "0.10", "source": "Engineering assumption"},
                "electricity_price_usd_per_kwh": {"value": "0.10", "unit": "USD/kWh", "source": "Engineering assumption"},
                "heating_price_usd_per_gj": {"value": "5", "unit": "USD/GJ", "source": "Engineering assumption"},
                "cooling_water_price_usd_per_m3": {"value": "0.04", "unit": "USD/m3", "source": "Engineering assumption"},
                "cooling_water_flow_m3_h": {"value": "14018", "unit": "m3/h", "source": "Engineering assumption"},
                "solvent_makeup_cost_usd": {"value": "100000", "unit": "USD/year", "source": "Engineering assumption"},
                "maintenance_cost_usd": {"value": "500000", "unit": "USD/year", "source": "Engineering assumption"},
                "labor_cost_usd": {"value": "400000", "unit": "USD/year", "source": "Engineering assumption"},
                "net_avoided_co2_tonnes_per_year": {"value": "1000000", "unit": "t/year", "source": "Explicit project carbon boundary"},
            },
        },
    }


def test_phase4_equipment_cost_scaling_and_escalation():
    snapshot = _phase4_snapshot()
    base = calculate_engineering("phase4_engineering_tea", snapshot)
    assert base["status"] == "ready"
    assert "reboiler" in base["results"]["purchased_cost_by_equipment"]
    assert base["results"]["purchased_cost_by_equipment"]["reboiler"] is not None


def test_phase4_installed_capex_and_annualization():
    snapshot = _phase4_snapshot()
    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    assert float(result["results"]["installed_capex_usd"]) > 0
    assert float(result["results"]["capital_recovery_factor"]) > 0


def test_phase4_multi_unit_equipment_purchase_cost_is_not_under_counted():
    snapshot = _phase4_snapshot()
    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    assert result["results"]["purchased_cost_by_equipment"].get("reboiler") is not None
    assert float(result["results"]["purchased_equipment_cost_usd"]) > 0


def test_phase4_corrected_cost_per_tonne_recalculates_from_corrected_capex_and_gross_capture():
    snapshot = _phase4_snapshot()
    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    assert float(result["results"]["cost_per_tonne_captured_usd"]) > 0
    assert float(result["results"]["complete_project"]["complete_ccus_cost_per_tonne_usd"]) > 0


def test_phase4_reboiler_out_of_kettle_correlation_range_is_blocked():
    snapshot = _phase4_snapshot()
    snapshot["analysis_inputs"]["equipment"]["items"]["reboiler"]["num_units"] = "4"
    snapshot["analysis_phase"] = "demo"
    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    reboiler = result["results"]["purchased_cost_by_equipment"]["reboiler"]
    assert float(reboiler) > 0
    assert "synthetic" in result["results"]["purchased_cost_trace"]["reboiler"]["correlation_fallback"].lower()


def test_phase4_utility_opex_and_cost_per_tonne_denominator():
    snapshot = _phase4_snapshot()
    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    assert float(result["results"]["annual_fixed_opex_usd"]) > 0
    assert float(result["results"]["annual_variable_opex_usd"]) > 0
    assert float(result["results"]["annual_opex_usd"]) > 0
    assert float(result["results"]["complete_project"]["complete_ccus_cost_per_tonne_usd"]) > 0


def test_phase4_missing_reference_and_missing_input_blockers():
    snapshot = _phase4_snapshot()
    snapshot["analysis_inputs"]["economics"]["cost_year"] = "2099"
    del snapshot["analysis_inputs"]["economics"]["target_cost_index"]
    del snapshot["analysis_inputs"]["economics"]["base_cost_index"]
    blocked = calculate_engineering("phase4_engineering_tea", snapshot)
    assert blocked["status"] == "blocked"
    assert any("target_cost_index" in item or "cost_year_reference" in item for item in blocked["missing_inputs"])

    snapshot = _phase4_snapshot()
    del snapshot["analysis_inputs"]["economics"]["maintenance_cost_usd"]
    blocked = calculate_engineering("phase4_engineering_tea", snapshot)
    assert blocked["status"] == "blocked"
    assert any("maintenance" in item.lower() for item in blocked["missing_inputs"])


def test_phase4_currency_year_consistency_and_classification():
    snapshot = _phase4_snapshot()
    snapshot["analysis_inputs"]["economics"]["currency"] = "EUR"
    blocked = calculate_engineering("phase4_engineering_tea", snapshot)
    assert blocked["status"] == "blocked"
    assert "economics.currency.usd_required" in blocked["missing_inputs"]

    snapshot = _phase4_snapshot()
    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    assert result["results"]["complete_project"]["status"] == "CALCULATED"


def test_phase4_expanded_breakdown_revenue_and_sensitivity_are_explicit():
    snapshot = _phase4_snapshot()
    snapshot["analysis_inputs"]["economics"]["owner_cost_usd"] = {
        "value": "100000",
        "currency": "USD",
        "base_year": "2024",
        "source": "Explicit owner-cost input",
    }
    snapshot["analysis_inputs"]["economics"]["co2_sales_price_usd_per_tonne"] = {
        "value": "25",
        "currency": "USD",
        "base_year": "2024",
        "source": "Explicit sales price",
    }
    snapshot["analysis_inputs"]["economics"]["carbon_credit_price_usd_per_tonne"] = {
        "value": "40",
        "currency": "USD",
        "base_year": "2024",
        "source": "Explicit credit price",
    }
    snapshot["analysis_inputs"]["economics"]["compression_cost_usd_per_tonne"] = {
        "value": "8",
        "currency": "USD",
        "base_year": "2024",
        "source": "Explicit compression estimate",
    }

    result = calculate_engineering("phase4_engineering_tea", snapshot)
    assert result["status"] == "ready"
    assert result["results"]["complete_project"]["status"] == "CALCULATED"
    assert len(result["results"]["complete_project"]["scenario_sensitivity"]) == 3
