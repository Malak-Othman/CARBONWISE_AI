from backend.app.services.engineering import calculate_engineering
import io
from types import SimpleNamespace
from openpyxl import load_workbook

from backend.app.services.reports import export_csv, export_pdf, export_xlsx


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
    assert inventory["results"]["preliminary_adsorbent_inventory_kg"] == "30"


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
