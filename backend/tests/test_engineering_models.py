from backend.app.services.engineering_models import execute_model


def _snapshot(flow_kmol_s=100.0, co2_fraction=0.10):
    return {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": str(co2_fraction), "unit": "mol/mol", "data_classification": "user_input"},
                {"component_code": "n2", "value": "0.90", "unit": "mol/mol", "data_classification": "user_input"},
            ],
            "conditions": {
                "gas_flow_rate": {"value": flow_kmol_s, "unit": "kmol/s", "normalized_value": flow_kmol_s, "normalized_unit": "kmol/s"},
                "operating_temperature": {"value": 50.0, "unit": "degC", "normalized_value": 323.15, "normalized_unit": "K"},
            },
        }
    }


def test_mea_model_closes_co2_balance_and_calculates_iecm_regressions():
    result = execute_model(
        "MEA-IECM-2019-1",
        _snapshot(),
        {
            "target_capture_fraction": 0.90,
            "lean_loading": 0.20,
            "rich_loading": 0.45,
            "mea_concentration_wt_percent": 30,
            "feed_temperature_c": 50,
        },
    )
    assert result["status"] in {"ready", "out_of_domain"}
    outputs = result["outputs"]
    assert abs(outputs["co2_feed_molar_flow_kmol_s"] - 10.0) < 1e-12
    assert abs(outputs["co2_captured_molar_flow_kmol_s"] - 9.0) < 1e-12
    assert abs(outputs["co2_remaining_molar_flow_kmol_s"] - 1.0) < 1e-12
    assert outputs["reboiler_duty_mw"] > 0
    assert result["balance_errors"]["relative"] < 1e-9


def test_mea_model_rejects_missing_loading_and_rich_outside_domain():
    missing = execute_model("MEA-IECM-2019-1", _snapshot(), {"target_capture_fraction": 0.90, "mea_concentration_wt_percent": 30})
    assert missing["status"] == "invalid_inputs"
    assert "lean_loading" in missing["missing_inputs"]

    invalid = execute_model(
        "MEA-IECM-2019-1",
        _snapshot(),
        {"target_capture_fraction": 0.90, "lean_loading": 0.50, "rich_loading": 0.45, "mea_concentration_wt_percent": 30},
    )
    assert invalid["status"] == "invalid_inputs"


def test_mea_model_blocks_normal_volume_flow_without_reference_state():
    snapshot = _snapshot()
    snapshot["gas_stream"]["conditions"]["gas_flow_rate"] = {
        "value": 1.0,
        "unit": "Nm3/s",
    }

    result = execute_model(
        "MEA-IECM-2019-1",
        snapshot,
        {
            "target_capture_fraction": 0.90,
            "lean_loading": 0.20,
            "mea_concentration_wt_percent": 30,
            "feed_temperature_c": 50,
        },
    )

    assert result["status"] == "blocked"
    assert "conditions.flow_reference_temperature.value/unit" in result["missing_inputs"]
    assert "conditions.flow_reference_pressure.value/unit" in result["missing_inputs"]


def test_mea_model_converts_normal_volume_flow_at_explicit_reference_state():
    snapshot = _snapshot()
    snapshot["gas_stream"]["conditions"].update(
        {
            "gas_flow_rate": {"value": 1.0, "unit": "Nm3/s"},
            "flow_reference_temperature": {"value": 0.0, "unit": "degC"},
            "flow_reference_pressure": {"value": 1.01325, "unit": "bar(a)"},
        }
    )

    result = execute_model(
        "MEA-IECM-2019-1",
        snapshot,
        {
            "target_capture_fraction": 0.90,
            "lean_loading": 0.20,
            "mea_concentration_wt_percent": 30,
            "feed_temperature_c": 50,
        },
    )

    expected_total_kmol_s = 101325.0 / (8314.46261815324 * 273.15)
    assert result["status"] in {"ready", "out_of_domain"}
    assert abs(
        result["outputs"]["co2_feed_molar_flow_kmol_s"]
        - expected_total_kmol_s * 0.10
    ) < 1e-12


def test_psa_zif78_is_executable_and_closes_feed_balance():
    result = execute_model(
        "PSA-IECM-2017-1",
        _snapshot(),
        {
            "technology": "psa",
            "adsorbent_id": "ZIF-78",
            "feed_temperature_c": 40,
            "adsorption_pressure_bar": 2.0,
            "desorption_pressure_bar": 0.5,
            "target_capture_fraction": 0.90,
        },
    )
    assert result["status"] in {"preliminary", "out_of_domain"}
    assert result["outputs"]["co2_feed_molar_flow_kmol_s"] == 10.0
    assert result["outputs"]["co2_captured_molar_flow_kmol_s"] == 9.0
    assert result["outputs"]["co2_product_purity"] >= 0
    assert result["outputs"]["co2_product_purity"] <= 1
    assert result["balance_errors"]["relative"] < 1e-9


def test_psa_su_mac_rejects_temperature_outside_25c():
    result = execute_model(
        "PSA-IECM-2017-1",
        _snapshot(),
        {"adsorbent_id": "SU-MAC", "feed_temperature_c": 40, "adsorption_pressure_bar": 2.0, "desorption_pressure_bar": 0.5, "target_capture_fraction": 0.90},
    )
    assert result["status"] == "out_of_domain"
    assert any("25 C" in warning for warning in result["warnings"])


def test_membrane_flux_balance_and_selectivity_invariant():
    result = execute_model(
        "MEM-COMPONENT-1",
        _snapshot(),
        {
            "component_molar_flows_mol_s": {"co2": 1.0, "n2": 9.0},
            "feed_pressure_pa": 101325.0,
            "permeate_pressure_pa": 10132.5,
            "component_permeances_gpu": {"co2": 100.0, "n2": 5.0},
            "stage_cut": 0.05,
        },
    )
    assert result["status"] == "preliminary"
    assert 0 <= result["outputs"]["co2_recovery"] <= 1
    assert 0 <= result["outputs"]["co2_permeate_purity"] <= 1
    assert abs(
        sum(result["outputs"]["permeate_composition"].values()) - 1.0
    ) < 1e-9
    assert max(v["relative"] for v in result["balance_errors"]["components"].values()) < 1e-8


def test_membrane_rejects_zero_driving_force_and_missing_permeance():
    invalid = execute_model(
        "MEM-COMPONENT-1",
        _snapshot(),
        {"component_molar_flows_mol_s": {"co2": 1.0, "n2": 9.0}, "feed_pressure_pa": 101325.0, "permeate_pressure_pa": 101325.0, "component_permeances_gpu": {"co2": 100.0, "n2": 5.0}, "stage_cut": 0.2},
    )
    assert invalid["status"] == "invalid_inputs"

    blocked = execute_model("MEM-COMPONENT-1", _snapshot(), {"component_molar_flows_mol_s": {"co2": 1.0, "n2": 9.0}})
    assert blocked["status"] == "blocked"


def test_calcium_looping_stoichiometric_balance():
    result = execute_model(
        "CAL-LOOP-IECM-2017-1",
        _snapshot(),
        {"target_capture_fraction": 0.90, "x_carb": 0.20, "x_calc": 0.05, "makeup_ratio": 0.05, "limestone_purity": 0.95, "flue_so2_mol_s": 0.0},
    )
    assert result["status"] == "preliminary"
    captured = result["outputs"]["co2_captured_molar_flow_kmol_s"]
    formed = result["outputs"]["caco3_formed_kmol_s"]
    assert abs(captured - formed) < 1e-12
    assert result["balance_errors"]["carbonator_relative"] < 1e-8
