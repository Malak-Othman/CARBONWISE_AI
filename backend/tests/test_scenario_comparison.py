from copy import deepcopy

from backend.app.services.scenario_comparison import compare_engineering_scenarios


def _snapshot(capture_fraction="0.90", flow="400000", operating_hours="8000"):
    return {
        "id": "scenario-a",
        "name": "Scenario A",
        "snapshot": {
            "gas_stream": {
                "composition_basis": "dry",
                "components": [
                    {"component_code": "co2", "value": "22", "unit": "vol%"},
                    {"component_code": "n2", "value": "78", "unit": "vol%"},
                ],
                "conditions": {
                    "gas_flow_rate": {"value": flow, "unit": "Nm3/h"},
                    "flow_reference_temperature": {"value": "0", "unit": "C"},
                    "flow_reference_pressure": {"value": "1.01325", "unit": "bar(a)"},
                },
            },
            "operating_overrides": {
                "co2_capture_fraction": {"value": capture_fraction, "unit": "fraction"},
                "specific_regeneration_duty_gj_per_tonne": {"value": "3.6", "unit": "GJ/t"},
                "operating_hours_per_year": {"value": operating_hours, "unit": "h/year"},
            },
            "analysis_inputs": {
                "economics": {
                    "currency": "USD",
                    "cost_year": "2024",
                    "capture_boundary": "gross_captured",
                }
            },
        },
    }


def test_different_scenarios_recalculate_independently():
    base = _snapshot()
    alternative = _snapshot("0.95")
    alternative["id"] = "scenario-b"
    alternative["name"] = "Scenario B"

    result = compare_engineering_scenarios([base, alternative])
    assert result["common_basis"]["valid"]

    rows = {row["scenario_id"]: row for row in result["scenarios"]}
    base_capture = float(rows["scenario-a"]["metrics"]["captured_co2_tonne_h"]["value"])
    alternative_capture = float(rows["scenario-b"]["metrics"]["captured_co2_tonne_h"]["value"])
    assert alternative_capture > base_capture
    assert result["best_by_metric"]["captured_co2_tonne_h"]["scenario_id"] == "scenario-b"


def test_mutating_one_snapshot_does_not_mutate_another():
    first = _snapshot("0.85")
    second = _snapshot("0.95")
    second["id"] = "scenario-b"
    second["name"] = "Scenario B"
    second_before = deepcopy(second["snapshot"])

    changed = deepcopy(first)
    changed["snapshot"]["operating_overrides"]["co2_capture_fraction"]["value"] = "0.50"
    result = compare_engineering_scenarios([changed, second])

    assert second["snapshot"] == second_before
    assert float(result["scenarios"][1]["metrics"]["captured_co2_tonne_h"]["value"]) > 0


def test_same_inputs_are_reproducible():
    scenario = _snapshot()
    first = compare_engineering_scenarios([scenario])
    second = compare_engineering_scenarios([deepcopy(scenario)])
    assert first["scenarios"][0]["metrics"] == second["scenarios"][0]["metrics"]


def test_common_basis_rejects_feed_hours_or_currency_mismatch():
    first = _snapshot()
    second = _snapshot(operating_hours="6000")
    second["id"] = "scenario-b"
    second["name"] = "Scenario B"

    result = compare_engineering_scenarios([first, second])
    assert not result["common_basis"]["valid"]
    assert any("operating hours" in item for item in result["common_basis"]["invalid"])

    third = _snapshot(flow="500000")
    third["id"] = "scenario-b"
    third["name"] = "Scenario B"
    result = compare_engineering_scenarios([first, third])
    assert not result["common_basis"]["valid"]
    assert any("feed flow" in item for item in result["common_basis"]["invalid"])


def test_missing_scenario_data_is_explicit_without_affecting_other_scenario():
    complete = _snapshot()
    missing = _snapshot()
    missing["id"] = "scenario-missing"
    missing["name"] = "Missing Duty"
    del missing["snapshot"]["operating_overrides"]["specific_regeneration_duty_gj_per_tonne"]

    result = compare_engineering_scenarios([complete, missing])
    missing_row = next(row for row in result["scenarios"] if row["scenario_id"] == "scenario-missing")
    complete_row = next(row for row in result["scenarios"] if row["scenario_id"] == "scenario-a")

    assert missing_row["phase2"]["status"] == "blocked"
    assert missing_row["phase2"]["missing_inputs"]
    assert complete_row["phase2"]["status"] == "ready"
    assert complete_row["metrics"]["captured_co2_tonne_h"]["status"] == "CALCULATED"


def test_optimizer_output_is_not_silently_imported():
    scenario = _snapshot()
    scenario["snapshot"]["optimizer_output"] = {
        "objective": "maximize_co2_capture",
        "decision_variables": {"co2_capture_fraction": 0.95},
    }
    result = compare_engineering_scenarios([scenario])
    assert "optimizer_output" not in result["scenarios"][0]["metrics"]
