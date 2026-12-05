from backend.app.services.phase3 import (
    calculate_tea,
    calculate_carbon_accounting_phase3,
    calculate_phase3_mass_balance,
    calculate_energy_phase3,
    calculate_phase3_sensitivity,
)
from backend.app.services.mp8 import optimize_process, pareto_process_analysis


def _snapshot(capture_fraction="0.25"):
    return {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "wt%"},
                {"component_code": "n2", "value": "80", "unit": "wt%"},
            ],
            "conditions": {"gas_flow_rate": {"value": "3600", "unit": "kg/h"}},
        },
        "operating_overrides": {
            "co2_capture_fraction": {
                "value": capture_fraction,
                "unit": "fraction",
            }
        },
    }


def _phase5_snapshot():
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
    }


def test_phase5_candidate_uses_phase1_phase2_outputs():
    trusted = {"trusted": True, "basis_version": 1}
    payload = {
        "objective": "maximize_co2_capture",
        "decision_variables": {
            "co2_capture_fraction": {"lower": 0.85, "upper": 0.95, "initial": 0.90},
        },
        "constraints": [],
        "scientific_approval": {},
    }
    first = optimize_process(payload, _phase5_snapshot(), trusted_evidence=trusted, reviewer_id="reviewer")
    repeated = optimize_process(payload, _phase5_snapshot(), trusted_evidence=trusted, reviewer_id="reviewer")

    assert first["status"] == "ready"
    assert repeated["status"] == "ready"
    assert first["results"]["decision_variables"] == repeated["results"]["decision_variables"]
    optimized = first["results"]["optimized_engineering_candidate"]
    outputs = optimized["outputs"]
    assert float(outputs["captured_co2_kg_s"]) > 0
    captured_tonne_h = float(outputs["captured_co2_kg_s"]) * 3600.0 / 1000.0
    assert abs(
        float(outputs["reboiler_duty_gj_h"])
        - captured_tonne_h * 3.6
    ) < 1e-9


def test_phase5_specific_regeneration_duty_changes_reboiler_and_objective():
    trusted = {"trusted": True, "basis_version": 1}
    payload = {
        "objective": "minimize_energy",
        "decision_variables": {
            "specific_regeneration_duty_gj_per_tonne": {
                "lower": 3.4,
                "upper": 4.0,
                "initial": 3.6,
            },
        },
        "constraints": [],
        "scientific_approval": {},
    }
    response = optimize_process(payload, _phase5_snapshot(), trusted_evidence=trusted, reviewer_id="reviewer")
    assert response["status"] == "ready"
    assert abs(response["results"]["decision_variables"]["specific_regeneration_duty_gj_per_tonne"] - 3.4) < 1e-6
    candidate = response["results"]["optimized_engineering_candidate"]
    assert candidate["phase1"]["status"] == "ready"
    assert float(candidate["outputs"]["specific_regeneration_energy_gj_per_tonne"]) >= 3.4


def test_phase5_unsupported_variable_remains_explicitly_blocked():
    response = optimize_process(
        {
            "objective": "maximize_co2_capture",
            "decision_variables": {
                "solvent_circulation_rate": {"lower": 1000, "upper": 5000, "initial": 3000},
            },
            "constraints": [],
            "scientific_approval": {},
        },
        _phase5_snapshot(),
        trusted_evidence={"trusted": True},
        reviewer_id="reviewer",
    )
    assert response["status"] == "blocked"
    assert "unsupported" in " ".join(response["missing_inputs"])


def test_process_optimization_executes_local_slsqp_capture_objective():
    payload = {
        "objective": "maximize_co2_capture",
        "decision_variables": {
            "co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25},
        },
        "constraints": [
            {"variable": "co2_capture_fraction", "operator": "ge", "value": 0.2},
        ],
        "scientific_approval": {
            "validated_process_model": True,
            "approved_objective": True,
            "verified_decision_bounds": True,
            "approved_constraints": True,
            "validation_domain": True,
        },
    }
    response = optimize_process(
        payload,
        _snapshot(),
        trusted_evidence={"trusted": True, "basis_version": 1},
        reviewer_id="00000000-0000-0000-0000-000000000001",
    )
    assert response["status"] == "ready"
    assert response["results"]["decision_variables"]["co2_capture_fraction"] >= 0.899999
    assert response["method"]["global_optimality_claim"] is False


def test_capture_and_recovery_objectives_have_distinct_definitions():
    trusted = {"trusted": True, "basis_version": 1}
    reviewer = "00000000-0000-0000-0000-000000000001"
    payload_capture = {
        "objective": "maximize_co2_capture",
        "decision_variables": {
            "co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25},
            "gas_flow_rate": {"lower": 0.5, "upper": 2.0, "initial": 1.0},
        },
        "constraints": [],
        "scientific_approval": {},
    }
    payload_recovery = {**payload_capture, "objective": "maximize_co2_recovery"}
    capture = optimize_process(payload_capture, _snapshot(), trusted_evidence=trusted, reviewer_id=reviewer)
    recovery = optimize_process(payload_recovery, _snapshot(), trusted_evidence=trusted, reviewer_id=reviewer)
    assert capture["status"] == "ready"
    assert recovery["status"] == "ready"
    assert capture["method"]["objective"] != recovery["method"]["objective"]
    assert capture["results"]["optimized_objective"] >= capture["results"]["baseline_objective"]
    assert recovery["results"]["optimized_objective"] >= recovery["results"]["baseline_objective"]


def test_process_optimization_blocks_missing_approval_and_unsupported_variable():
    blocked = optimize_process({
        "objective": "maximize_co2_capture",
        "decision_variables": {},
        "constraints": [],
        "scientific_approval": {},
    }, _snapshot())
    assert blocked["status"] == "blocked"
    assert blocked["missing_inputs"]

    unsupported = optimize_process({
        "objective": "maximize_co2_capture",
        "decision_variables": {"adsorption_temperature": {"lower": 20, "upper": 50}},
        "constraints": [],
        "scientific_approval": {
            "validated_process_model": True,
            "approved_objective": True,
            "verified_decision_bounds": True,
            "approved_constraints": True,
            "validation_domain": True,
        },
    }, _snapshot(), trusted_evidence={"trusted": True}, reviewer_id="reviewer")
    assert unsupported["status"] == "blocked"
    assert "unsupported" in unsupported["missing_inputs"][0]


def test_process_optimization_blocks_invalid_and_unsupported_constraints():
    trusted = {"trusted": True, "basis_version": 1}
    reviewer = "00000000-0000-0000-0000-000000000001"
    unsupported = optimize_process({
        "objective": "maximize_co2_capture",
        "decision_variables": {"co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25}},
        "constraints": [{"variable": "adsorption_temperature", "operator": "le", "value": 50}],
        "scientific_approval": {},
    }, _snapshot(), trusted_evidence=trusted, reviewer_id=reviewer)
    assert unsupported["status"] == "blocked"
    assert unsupported["missing_inputs"][0].startswith("constraints.")

    invalid = optimize_process({
        "objective": "maximize_co2_capture",
        "decision_variables": {"co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25}},
        "constraints": [{"variable": "co2_capture_fraction", "operator": "unknown", "value": 0.5}],
        "scientific_approval": {},
    }, _snapshot(), trusted_evidence=trusted, reviewer_id=reviewer)
    assert invalid["status"] == "blocked"
    assert "invalid" in " ".join(invalid["missing_inputs"])

    infeasible = optimize_process({
        "objective": "maximize_co2_capture",
        "decision_variables": {"co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25}},
        "constraints": [{"variable": "co2_capture_fraction", "operator": "ge", "value": 0.95}],
        "scientific_approval": {},
    }, _snapshot(), trusted_evidence=trusted, reviewer_id=reviewer)
    assert infeasible["status"] == "blocked"

    outside_baseline = optimize_process({
        "objective": "maximize_co2_capture",
        "decision_variables": {"co2_capture_fraction": {"lower": 0.5, "upper": 0.9, "initial": 0.75}},
        "constraints": [],
        "scientific_approval": {},
    }, _snapshot("0.25"), trusted_evidence=trusted, reviewer_id=reviewer)
    assert outside_baseline["status"] == "blocked"
    assert "outside_decision_bounds" in " ".join(outside_baseline["missing_inputs"])


def test_tea_calculation_requires_explicit_complete_provenance():
    incomplete = calculate_tea({"tea": {"currency": "USD"}}, {})
    assert incomplete["status"] == "blocked"
    assert incomplete["missing_inputs"]

    def cost(value, source):
        return {
            "value": str(value),
            "currency": "USD",
            "basis": "installed equipment",
            "base_year": "2026",
            "source": source,
        }

    payload = {
        "tea": {
            "currency": "USD",
            "base_year": "2026",
            "plant_lifetime_years": 20,
            "operating_hours_per_year": 8000,
            "discount_rate_fraction": 0.08,
            "captured_co2_tonnes_per_year": 10000,
            "equipment_purchase_cost": {
                "adsorber": cost(1000000, "Approved vendor quotation"),
                "regeneration_unit": cost(500000, "Approved vendor quotation"),
            },
            "installation_factor": {"value": 0.4, "source": "Approved project estimate"},
            "electricity": cost(100000, "Utility tariff"),
            "adsorbent_replacement": cost(50000, "Vendor quote"),
            "maintenance": cost(80000, "Approved maintenance basis"),
            "labor": cost(120000, "Approved labor basis"),
            "annual_net_cash_flow": cost(1000000, "Approved project cash-flow basis"),
        }
    }
    response = calculate_tea(payload, {})
    assert response["status"] == "ready"
    assert response["results"]["total_installed_capex"] == 2100000
    assert response["results"]["total_annualized_cost"] > 0
    assert response["results"]["cost_per_tonne_captured"] > 0
    assert response["results"]["npv"] is not None


def test_aggregate_tea_uses_scenario_capture_and_energy_utility_costs():
    response = calculate_tea(
        {
            "tea": {
                "currency": "USD",
                "base_year": "2025",
                "plant_lifetime_years": 20,
                "operating_hours_per_year": 8000,
                "discount_rate_fraction": 0.08,
                "total_installed_capex": {
                    "value": 25_000_000,
                    "unit": "USD",
                    "currency": "USD",
                    "basis": "total installed CAPEX as reported",
                    "source": "Synthetic test input",
                    "data_classification": "engineering_assumption",
                },
                "annual_fixed_opex": {
                    "value": 2_000_000,
                    "unit": "USD/year",
                    "currency": "USD",
                    "basis": "annual fixed OPEX as reported",
                    "source": "Synthetic test input",
                    "data_classification": "engineering_assumption",
                },
                "energy": {
                    "operating_hours_per_year": 8000,
                    "specific_electricity_kwh_per_tonne_captured": {
                        "value": 100,
                        "unit": "kWh/t CO2 captured",
                        "data_classification": "engineering_assumption",
                    },
                    "specific_thermal_mj_per_tonne_captured": {
                        "value": 3.5,
                        "unit": "GJ/t CO2 captured",
                        "data_classification": "engineering_assumption",
                    },
                    "electricity_price": {
                        "value": 0.1,
                        "unit": "USD/kWh",
                        "currency": "USD",
                        "source": "Synthetic test tariff",
                    },
                    "heating_price": {
                        "value": 5,
                        "unit": "USD/GJ",
                        "currency": "USD",
                        "source": "Synthetic test tariff",
                    },
                },
            }
        },
        _snapshot(),
    )
    assert response["status"] == "ready"
    assert response["results"]["captured_co2_tonnes_per_year"] == 1440
    assert abs(response["results"]["annual_utility_cost"] - 39600) < 1e-6
    assert abs(response["results"]["annual_opex"] - 2039600) < 1e-6
    assert response["results"]["cost_data_classifications"] == {
        "total_installed_capex": "engineering_assumption",
        "annual_fixed_opex": "engineering_assumption",
    }
    assert response["results"]["cost_per_tonne_captured"] > 3000
    assert response["method"]["calculation_version"] == "phase3-aggregate-tea-1.0"


def test_aggregate_tea_requires_explicit_cost_base_year():
    response = calculate_tea(
        {
            "tea": {
                "currency": "USD",
                "plant_lifetime_years": 20,
                "operating_hours_per_year": 8000,
                "discount_rate_fraction": 0.08,
                "total_installed_capex": {
                    "value": 25_000_000,
                    "unit": "USD",
                    "currency": "USD",
                    "basis": "total installed CAPEX",
                    "source": "Synthetic test input",
                },
                "annual_fixed_opex": {
                    "value": 2_000_000,
                    "unit": "USD/year",
                    "currency": "USD",
                    "basis": "annual fixed OPEX",
                    "source": "Synthetic test input",
                },
                "energy": {
                    "operating_hours_per_year": 8000,
                    "specific_electricity_kwh_per_tonne_captured": {
                        "value": 100,
                        "unit": "kWh/t CO2 captured",
                    },
                    "specific_thermal_mj_per_tonne_captured": {
                        "value": 3.5,
                        "unit": "GJ/t CO2 captured",
                    },
                    "electricity_price": {
                        "value": 0.1,
                        "unit": "USD/kWh",
                        "currency": "USD",
                        "source": "Synthetic test tariff",
                    },
                    "heating_price": {
                        "value": 5,
                        "unit": "USD/GJ",
                        "currency": "USD",
                        "source": "Synthetic test tariff",
                    },
                },
            }
        },
        _snapshot(),
    )
    assert response["status"] == "blocked"
    assert "tea.base_year" in response["missing_inputs"]


def test_carbon_accounting_requires_boundary_and_source_metadata():
    blocked = calculate_carbon_accounting_phase3({
        "carbon_accounting": {}
    }, _snapshot())
    assert blocked["status"] == "blocked"
    assert "carbon_accounting.boundary" in blocked["missing_inputs"]

    payload = {
        "carbon_accounting": {
            "boundary": "Gate-to-gate capture and processing",
            "baseline": {"value": "0.30", "unit": "kg CO2/s", "source": "Approved baseline"},
            "storage_or_utilization_fraction": {"value": "0.8", "source": "Approved allocation"},
            "energy_related": {"value": "0.02", "unit": "kg CO2/s", "source": "Approved grid factor"},
            "transport": {"value": "0.01", "unit": "kg CO2/s", "source": "Approved transport factor"},
        }
    }
    response = calculate_carbon_accounting_phase3(payload, _snapshot("0.25"))
    assert response["status"] == "ready"
    assert response["results"]["co2_captured_kg_s"] == 0.05
    assert response["results"]["emissions_kg_s"] == 0.03
    assert response["results"]["gross_co2_captured_kg_s"] == 0.05
    assert response["results"]["net_avoided_co2_kg_s"] == 0.12


def test_carbon_accounting_derives_only_source_verified_electricity_co2():
    payload = {
        "carbon_accounting": {
            "boundary": "Gate-to-gate capture and electricity",
            "baseline": {
                "value": "0.30",
                "unit": "kg CO2/s",
                "source": "Synthetic test baseline",
            },
            "storage_or_utilization_fraction": {
                "value": "0.8",
                "source": "Synthetic test allocation",
            },
            "energy": {
                "operating_hours_per_year": 8000,
                "specific_electricity_kwh_per_tonne_captured": {
                    "value": 100,
                    "unit": "kWh/t CO2 captured",
                },
                "electricity_emission_factor": {
                    "value": 0.4,
                    "unit": "kg CO2/kWh",
                    "source": "Synthetic test source",
                    "source_title": "Synthetic test factor",
                    "geography": "Test region",
                    "reference_year": "2025",
                },
            },
        }
    }

    response = calculate_carbon_accounting_phase3(payload, _snapshot("0.25"))

    assert response["status"] == "ready"
    assert abs(response["results"]["indirect_electricity_emissions_kg_s"] - 0.002) < 1e-12
    assert abs(response["results"]["net_avoided_co2_kg_s"] - 0.148) < 1e-12


def test_carbon_accounting_does_not_treat_co2e_factor_as_co2():
    payload = {
        "carbon_accounting": {
            "boundary": "Gate-to-gate capture and electricity",
            "baseline": {
                "value": "0.30",
                "unit": "kg CO2/s",
                "source": "Synthetic test baseline",
            },
            "storage_or_utilization_fraction": {
                "value": "0.8",
                "source": "Synthetic test allocation",
            },
            "energy": {
                "operating_hours_per_year": 8000,
                "specific_electricity_kwh_per_tonne_captured": {
                    "value": 100,
                    "unit": "kWh/t CO2 captured",
                },
                "electricity_emission_factor": {
                    "value": 0.4,
                    "unit": "kg CO2e/kWh",
                    "source": "Synthetic test source",
                    "source_title": "Synthetic test factor",
                    "geography": "Test region",
                    "reference_year": "2025",
                },
            },
        }
    }

    response = calculate_carbon_accounting_phase3(payload, _snapshot("0.25"))

    assert response["status"] == "blocked"
    assert (
        "carbon_accounting.energy_related.requires_co2_factor_not_co2e"
        in response["missing_inputs"]
    )


def test_phase3_mass_balance_independent_numbers_and_recovery_definition():
    payload = {
        "carbon_accounting": {
            "inlet_co2_mass_flow_kg_s": 1.0,
            "capture_fraction": 0.25,
            "product_co2_mass_flow_kg_s": 0.20,
        }
    }
    response = calculate_phase3_mass_balance(payload, _snapshot("0.25"))
    assert response["status"] == "ready"
    result = response["results"]
    assert result["inlet_co2_mass_flow_kg_s"] == 1.0
    assert result["captured_co2_mass_flow_kg_s"] == 0.25
    assert result["uncaptured_co2_mass_flow_kg_s"] == 0.75
    assert result["capture_fraction"] == 0.25
    assert result["recovery_fraction"] == 0.20
    assert result["mass_balance_residual_kg_s"] == 0.0
    assert result["balance_closure_percent"] == 100.0


def test_phase3_mass_balance_rejects_invalid_boundaries_and_zero_inlet():
    for payload in (
        {"carbon_accounting": {"inlet_co2_mass_flow_kg_s": -1, "capture_fraction": 0.2}},
        {"carbon_accounting": {"inlet_co2_mass_flow_kg_s": 1, "capture_fraction": 1.2}},
        {"carbon_accounting": {"inlet_co2_mass_flow_kg_s": 1, "capture_fraction": 0.2, "product_co2_mass_flow_kg_s": 0.3}},
        {"carbon_accounting": {"inlet_co2_mass_flow_kg_s": 0, "capture_fraction": 0.2}},
    ):
        response = calculate_phase3_mass_balance(payload, _snapshot("0.25"))
        assert response["status"] == "blocked"
        assert response["missing_inputs"]


def test_phase3_energy_uses_explicit_units_and_operating_hours():
    payload = {
        "energy": {
            "operating_hours_per_year": 8000,
            "electricity_kwh": {"value": 100, "unit": "kWh"},
            "thermal_mj": {"value": 360, "unit": "MJ"},
            "heating_duty_kw": {"value": 50, "unit": "kW"},
            "cooling_duty_kw": {"value": 25, "unit": "kW"},
            "electricity_price": {"value": 0.12, "currency": "USD", "unit": "USD/kWh", "source": "User tariff"},
            "heating_price": {"value": 0.02, "currency": "USD", "unit": "USD/kWh", "source": "User tariff"},
            "cooling_price": {"value": 0.01, "currency": "USD", "unit": "USD/kWh", "source": "User tariff"},
            "electricity_emission_factor": {"value": 0.4, "unit": "kg CO2/kWh", "geography": "Test", "reference_year": "2026", "source_title": "Test factor", "source": "Test factor"},
        }
    }
    response = calculate_energy_phase3(payload, _snapshot("0.25"))
    assert response["status"] == "ready"
    result = response["results"]
    assert result["annual_electricity_kwh"] == 800000
    assert result["annual_thermal_mj"] == 2880000
    assert result["annual_electricity_emissions_kg_co2"] == 320000
    assert result["annual_utility_cost"]["electricity"] == 96000


def test_phase3_energy_converts_imported_specific_energy_and_utility_price_units():
    payload = {
        "energy": {
            "operating_hours_per_year": 8000,
            "specific_electricity_kwh_per_tonne_captured": {
                "value": 100,
                "unit": "kWh/t CO2 captured",
                "source": "Imported energy assumption",
                "data_classification": "engineering_assumption",
            },
            "specific_thermal_mj_per_tonne_captured": {
                "value": 3.5,
                "unit": "GJ/t CO2 captured",
                "source": "Imported energy assumption",
                "data_classification": "engineering_assumption",
            },
            "electricity_price": {
                "value": 0.1,
                "currency": "USD",
                "unit": "USD/kWh",
                "source": "Imported utility price",
            },
            "heating_price": {
                "value": 8,
                "currency": "USD",
                "unit": "USD/GJ",
                "source": "Imported utility price",
            },
        }
    }

    response = calculate_energy_phase3(payload, _snapshot("0.25"))

    assert response["status"] == "ready"
    results = response["results"]
    assert abs(results["electricity_kwh_per_hour"] - 18) < 1e-9
    assert abs(results["thermal_mj_per_hour"] - 630) < 1e-9
    assert abs(results["heating_duty_kw"] - 175) < 1e-9
    assert abs(results["annual_electricity_kwh"] - 144000) < 1e-6
    assert abs(results["annual_thermal_mj"] - 5040000) < 1e-6
    assert abs(results["annual_utility_cost"]["electricity"] - 14400) < 1e-6
    assert abs(results["annual_utility_cost"]["heating"] - 40320) < 1e-6
    assert abs(results["specific_energy_conversions"][
        "specific_thermal_mj_per_tonne_captured"
    ]["converted_value"] - 3500) < 1e-9
    assert abs(
        results["utility_price_conversions"]["heating_price"]["converted_value"] - 0.0288
    ) < 1e-12


def test_phase3_energy_requires_capture_rate_and_rejects_conflicting_bases():
    missing_capture = calculate_energy_phase3(
        {
            "energy": {
                "operating_hours_per_year": 8000,
                "specific_electricity_kwh_per_tonne_captured": {
                    "value": 100,
                    "unit": "kWh/t CO2 captured",
                },
            }
        },
        {},
    )
    assert missing_capture["status"] == "blocked"
    assert "energy.specific_electricity_kwh_per_tonne_captured.requires_calculable_captured_co2_rate" in (
        missing_capture["missing_inputs"]
    )

    conflict = calculate_energy_phase3(
        {
            "energy": {
                "operating_hours_per_year": 8000,
                "electricity_kwh": {"value": 10, "unit": "kWh"},
                "specific_electricity_kwh_per_tonne_captured": {
                    "value": 100,
                    "unit": "kWh/t CO2 captured",
                },
            }
        },
        _snapshot("0.25"),
    )
    assert conflict["status"] == "blocked"
    assert "energy.electricity_kwh_or_specific_electricity_kwh_per_tonne_captured.exclusive" in (
        conflict["missing_inputs"]
    )


def test_phase3_sensitivity_rejects_unsupported_and_recalculates_supported_variable():
    cost = lambda value, source: {
        "value": str(value),
        "currency": "USD",
        "basis": "annual cost",
        "base_year": "2026",
        "source": source,
    }
    tea = {
        "currency": "USD",
        "base_year": "2026",
        "plant_lifetime_years": 20,
        "operating_hours_per_year": 8000,
        "discount_rate_fraction": 0.08,
        "captured_co2_tonnes_per_year": 10000,
        "net_avoided_co2_tonnes_per_year": cost(8000, "Approved carbon result"),
        "equipment_purchase_cost": {"adsorber": cost(1000000, "Approved vendor quotation")},
        "installation_factor": {"value": 0.4, "source": "Approved project estimate"},
        "electricity": cost(100000, "Utility tariff"),
        "adsorbent_replacement": cost(50000, "Vendor quote"),
        "maintenance": cost(80000, "Maintenance basis"),
        "labor": cost(120000, "Labor basis"),
    }
    carbon = {
        "boundary": "Gate-to-gate",
        "baseline": {"value": "0.30", "unit": "kg CO2/s", "source": "Approved baseline"},
        "storage_or_utilization_fraction": {"value": "0.8", "source": "Approved allocation"},
        "energy_related": {"value": "0.02", "unit": "kg CO2/s", "source": "Approved grid factor"},
    }
    energy = {
        "operating_hours_per_year": 8000,
        "electricity_kwh": {"value": 100, "unit": "kWh"},
        "electricity_price": {"value": 0.12, "currency": "USD", "unit": "USD/kWh", "source": "Utility tariff"},
    }
    payload = {
        "tea": tea,
        "carbon_accounting": carbon,
        "energy": energy,
        "perturbations": {
            "electricity_price": {"low": 0.09, "baseline": 0.12, "high": 0.15, "unit": "USD/kWh"},
            "unsupported_variable": {"low": 1, "high": 2},
        },
    }
    unsupported = calculate_phase3_sensitivity(payload, _snapshot("0.25"))
    assert unsupported["status"] == "blocked"
    assert any("unsupported" in item for item in unsupported["missing_inputs"])

    payload["perturbations"].pop("unsupported_variable")
    response = calculate_phase3_sensitivity(payload, _snapshot("0.25"))
    assert response["status"] == "ready"
    row = response["results"]["parameters"][0]
    assert row["parameter"] == "electricity_price"
    assert row["cases"]["low"]["status"] == "ready"
    assert row["cases"]["high"]["status"] == "ready"


def test_phase6_minimize_energy_objective_uses_actual_energy_calculation():
    snapshot = _snapshot("0.25")
    snapshot["analysis_inputs"] = {
        "energy": {
            "boundary": "Test boundary",
            "reference_states": "Test states",
            "heat_loss_or_duty_method": "Test sensible duty",
            "sensible_terms": [{
                "mass_flow_kg_s": {"value": "10", "unit": "kg/s"},
                "cp_kj_kg_k": {"value": "2", "unit": "kJ/kg K"},
                "delta_t_k": {"value": "50", "unit": "K"},
            }],
        }
    }
    response = optimize_process(
        {
            "objective": "minimize_energy",
            "decision_variables": {
                "co2_capture_fraction": {"lower": 0.1, "upper": 0.9, "initial": 0.25},
            },
            "constraints": [],
            "scientific_approval": {},
        },
        snapshot,
        trusted_evidence={"trusted": True, "basis_version": 1},
        reviewer_id="00000000-0000-0000-0000-000000000001",
    )
    assert response["status"] == "ready"
    assert response["method"]["objective"] == "minimize_energy"
    assert response["results"]["optimized_objective"] == 1000


def test_phase_final_pareto_grid_is_real_and_does_not_claim_global_optimality():
    snapshot = _snapshot("0.25")
    snapshot["analysis_inputs"] = {
        "energy": {
            "boundary": "Test boundary",
            "reference_states": "Test states",
            "heat_loss_or_duty_method": "Test sensible duty",
            "sensible_terms": [{
                "mass_flow_kg_s": {"value": "10", "unit": "kg/s"},
                "cp_kj_kg_k": {"value": "2", "unit": "kJ/kg K"},
                "delta_t_k": {"value": "50", "unit": "K"},
            }],
        }
    }
    response = pareto_process_analysis({
        "capture_fraction_low": 0.1,
        "capture_fraction_high": 0.9,
        "flow_scale_low": 0.5,
        "flow_scale_high": 1.5,
        "grid_size": 5,
    }, snapshot)
    assert response["status"] == "ready"
    assert response["results"]["candidate_count"] > 0
    assert response["results"]["pareto_count"] >= 1
    assert response["method"]["global_optimality_claim"] is False


def test_aggregate_tea_calculates_npv_irr_roi_payback_and_break_even():
    response = calculate_tea(
        {
            "tea": {
                "currency": "USD",
                "base_year": "2026",
                "plant_lifetime_years": 10,
                "operating_hours_per_year": 8000,
                "discount_rate_fraction": 0.10,
                "total_installed_capex": {
                    "value": 1000000,
                    "unit": "USD",
                    "currency": "USD",
                    "base_year": "2026",
                    "basis": "Worked example",
                    "source": "Independent test fixture",
                },
                "annual_fixed_opex": {
                    "value": 100000,
                    "unit": "USD/year",
                    "currency": "USD",
                    "base_year": "2026",
                    "basis": "Worked example",
                    "source": "Independent test fixture",
                },
                "annual_revenue": 350000,
                "product_price_usd_per_tonne": 100,
                "energy": {
                    "operating_hours_per_year": 8000,
                    "specific_electricity_kwh_per_tonne_captured": {
                        "value": 100,
                        "unit": "kWh/t CO2 captured",
                    },
                    "specific_thermal_mj_per_tonne_captured": {
                        "value": 3500,
                        "unit": "MJ/t CO2 captured",
                    },
                    "electricity_price": {
                        "value": 0.10,
                        "unit": "USD/kWh",
                        "currency": "USD",
                        "source": "Independent test tariff",
                    },
                    "heating_price": {
                        "value": 5,
                        "unit": "USD/GJ",
                        "currency": "USD",
                        "source": "Independent test tariff",
                    },
                },
            }
        },
        _snapshot("0.25"),
    )
    assert response["status"] == "ready"
    results = response["results"]
    assert results["annual_cash_flow"] > 0
    assert results["npv"] is not None
    assert results["irr_fraction"] is not None
    assert results["payback_years"] is not None
    assert results["roi_fraction"] is not None
    assert results["break_even_captured_tonnes_per_year"] is not None


def test_environmental_boundary_tracks_optional_emissions_without_double_counting():
    payload = {
        "carbon_accounting": {
            "boundary": "Gate-to-gate plus explicit utilities and transport",
            "baseline": {"value": "0.30", "unit": "kg CO2/s", "source": "Test baseline"},
            "storage_or_utilization_fraction": {"value": "0.8", "source": "Test allocation"},
            "energy_related": {"value": "0.02", "unit": "kg CO2/s", "source": "Test grid factor"},
            "thermal": {"value": "0.01", "unit": "kg CO2/s", "source": "Test steam factor"},
            "transport": {"value": "0.005", "unit": "kg CO2/s", "source": "Test transport factor"},
            "storage": {"value": "0.002", "unit": "kg CO2/s", "source": "Test storage factor"},
        }
    }
    response = calculate_carbon_accounting_phase3(payload, _snapshot("0.25"))
    assert response["status"] == "ready"
    assert response["results"]["emissions_kg_s"] == 0.037
    assert response["results"]["thermal_utility_emissions_kg_s"] == 0.01
    assert response["results"]["transport_emissions_kg_s"] == 0.005
    assert response["results"]["storage_emissions_kg_s"] == 0.002
    assert abs(response["results"]["net_avoided_co2_kg_s"] - 0.113) < 1e-12
