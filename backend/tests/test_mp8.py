from backend.app.services.mp8 import optimize, rank_adsorbents, sensitivity, optimize_process


def test_adsorbent_working_capacity_converts_equivalent_units():
    result = rank_adsorbents([
        {
            "id": "a",
            "name": "Candidate A",
            "amine": None,
            "support": None,
            "properties": {
                "adsorption_capacity": 2.0,
                "adsorption_capacity_unit": "mmol/g",
                "regeneration_capacity": 1.0,
                "regeneration_capacity_unit": "mmol/g",
                "temperature_c": 75,
                "pressure_bar": 0.1,
            },
            "evidence": {
                "adsorption_source": "10.1000/example",
                "regeneration_source": "10.1000/example",
                "temperature_pressure_source": "10.1000/example",
                "review_status": "approved",
            },
        },
        {
            "id": "b",
            "name": "Candidate B",
            "amine": None,
            "support": None,
            "properties": {
                "adsorption_capacity": 2.0,
                "adsorption_capacity_unit": "mmol/g",
                "regeneration_capacity": 1.0,
                "regeneration_capacity_unit": "mol/kg",
                "temperature_c": 75,
                "pressure_bar": 0.1,
            },
            "evidence": {},
        },
    ], {
        "working_capacity": 0.30,
        "adsorption": 0.25,
        "regeneration": 0.20,
        "evidence": 0.15,
        "completeness": 0.10,
    })
    candidates = {row["id"]: row for row in result["ranking"]}
    assert candidates["a"]["working_capacity"] == 1.0
    assert candidates["b"]["working_capacity"] == 1.0
    assert candidates["b"]["compatibility_warnings"] == []


def test_adsorbent_ranking_rejects_unknown_units_and_converts_mg_g():
    weights = {
        "working_capacity": 0.30,
        "adsorption": 0.25,
        "regeneration": 0.20,
        "evidence": 0.15,
        "completeness": 0.10,
    }
    result = rank_adsorbents([
        {
            "id": "valid",
            "name": "Valid",
            "properties": {
                "adsorption_capacity": 44.01,
                "adsorption_capacity_unit": "mg/g",
                "regeneration_capacity": 22.005,
                "regeneration_capacity_unit": "mg/g",
                "temperature_c": 25,
                "pressure_bar": 1,
            },
            "evidence": {
                "adsorption_source": "source",
                "regeneration_source": "source",
                "temperature_pressure_source": "source",
                "review_status": "approved",
            },
        },
        {
            "id": "invalid",
            "name": "Invalid",
            "properties": {
                "adsorption_capacity": 2,
                "adsorption_capacity_unit": "unknown",
                "regeneration_capacity": 1,
                "regeneration_capacity_unit": "mmol/g",
                "temperature_c": 25,
                "pressure_bar": 1,
            },
            "evidence": {},
        },
    ], weights)
    rows = {row["id"]: row for row in result["ranking"]}
    assert abs(rows["valid"]["working_capacity"] - 0.5000056805916905) < 1e-12
    assert rows["valid"]["working_capacity_unit"] == "mol/kg"
    assert rows["invalid"]["score"] == 0.0
    assert any("Unsupported adsorption" in warning for warning in rows["invalid"]["compatibility_warnings"])


def test_optimization_is_blocked_without_scientific_approval():
    result = optimize({
        "objective": "maximize_co2_capture",
        "decision_variables": {},
        "constraints": [],
        "scientific_approval": {},
    })
    assert result["status"] == "blocked"
    assert result["missing_inputs"]
    assert "NOT APPROVED" in result["warnings"][0] or "NOT APPROVED" in " ".join(result["warnings"])


def test_oat_requires_explicit_perturbations():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "wt%"},
                {"component_code": "n2", "value": "80", "unit": "wt%"},
            ],
            "conditions": {"gas_flow_rate": {"value": "3600", "unit": "kg/h"}},
        },
        "operating_overrides": {
            "co2_capture_fraction": {"value": "0.25", "unit": "fraction"},
        },
    }
    blocked = sensitivity({
        "run_type": "one_at_a_time",
        "scenario_id": "00000000-0000-0000-0000-000000000001",
        "process_model": "co2_capture",
        "output_model": "captured_co2_mass_flow_kg_s",
        "base_inputs": {"co2_capture_fraction": 0.25},
        "perturbations": {},
        "distributions": {},
        "model": {},
        "samples": 100,
    }, scenario_snapshot=snapshot)
    assert blocked["status"] == "blocked"

    ready = sensitivity({
        "run_type": "one_at_a_time",
        "scenario_id": "00000000-0000-0000-0000-000000000001",
        "process_model": "co2_capture",
        "output_model": "captured_co2_mass_flow_kg_s",
        "base_inputs": {"co2_capture_fraction": 0.25},
        "perturbations": {"co2_capture_fraction": 0.1},
        "distributions": {},
        "model": {},
        "samples": 100,
    }, scenario_snapshot=snapshot)
    assert ready["status"] == "ready"
    evaluation = ready["results"]["parameters"][0]["evaluations"][0]
    assert evaluation["status"] == "ready"
    assert evaluation["captured_co2_mass_flow_kg_s"] == 0.03


def test_adsorbent_ranking_ties_are_unit_and_order_stable():
    weights = {
        "working_capacity": 0.30,
        "adsorption": 0.25,
        "regeneration": 0.20,
        "evidence": 0.15,
        "completeness": 0.10,
    }
    candidates = [
        {
            "id": "a",
            "name": "A",
            "properties": {
                "adsorption_capacity": 2,
                "adsorption_capacity_unit": "mmol/g",
                "regeneration_capacity": 1,
                "regeneration_capacity_unit": "mol/kg",
                "temperature_c": 25,
                "pressure_bar": 1,
            },
            "evidence": {
                "adsorption_source": "source",
                "regeneration_source": "source",
                "temperature_pressure_source": "source",
                "review_status": "approved",
            },
        },
        {
            "id": "b",
            "name": "B",
            "properties": {
                "adsorption_capacity": 2,
                "adsorption_capacity_unit": "mol/kg",
                "regeneration_capacity": 1,
                "regeneration_capacity_unit": "mmol/g",
                "temperature_c": 25,
                "pressure_bar": 1,
            },
            "evidence": {
                "adsorption_source": "source",
                "regeneration_source": "source",
                "temperature_pressure_source": "source",
                "review_status": "approved",
            },
        },
    ]
    forward = rank_adsorbents(candidates, weights)
    reverse = rank_adsorbents(list(reversed(candidates)), weights)
    forward_scores = {row["id"]: row["score"] for row in forward["ranking"]}
    reverse_scores = {row["id"]: row["score"] for row in reverse["ranking"]}
    assert forward_scores["a"] == forward_scores["b"]
    assert reverse_scores["a"] == reverse_scores["b"]


def test_adsorbent_ranking_rejects_negative_and_missing_capacity():
    weights = {
        "working_capacity": 0.30,
        "adsorption": 0.25,
        "regeneration": 0.20,
        "evidence": 0.15,
        "completeness": 0.10,
    }
    result = rank_adsorbents([
        {
            "id": "negative",
            "name": "Negative",
            "properties": {
                "adsorption_capacity": -1,
                "adsorption_capacity_unit": "mmol/g",
                "regeneration_capacity": 0,
                "regeneration_capacity_unit": "mmol/g",
            },
            "evidence": {},
        },
        {
            "id": "missing",
            "name": "Missing",
            "properties": {
                "adsorption_capacity": None,
                "adsorption_capacity_unit": "mmol/g",
                "regeneration_capacity": None,
                "regeneration_capacity_unit": "mmol/g",
            },
            "evidence": {},
        },
    ], weights)
    for row in result["ranking"]:
        assert row["score"] == 0.0
        assert row["missing_data"]


def test_monte_carlo_propagates_through_capture_model_with_fixed_seed():
    snapshot = {
        "gas_stream": {
            "composition_basis": "dry",
            "components": [
                {"component_code": "co2", "value": "20", "unit": "wt%"},
                {"component_code": "n2", "value": "80", "unit": "wt%"},
            ],
            "conditions": {"gas_flow_rate": {"value": "3600", "unit": "kg/h"}},
        },
        "operating_overrides": {
            "co2_capture_fraction": {"value": "0.25", "unit": "fraction"},
        },
    }
    payload = {
        "run_type": "monte_carlo",
        "scenario_id": "00000000-0000-0000-0000-000000000001",
        "process_model": "co2_capture",
        "output_model": "captured_co2_mass_flow_kg_s",
        "base_inputs": {"co2_capture_fraction": 0.25},
        "perturbations": {},
        "distributions": {
            "co2_capture_fraction": {
                "low": 0.15,
                "high": 0.35,
                "source": "Synthetic test distribution",
                "classification": "engineering_assumption",
            },
        },
        "model": {"approved_uncertainty_model": True},
        "samples": 100,
        "random_seed": 42,
    }
    first = sensitivity(
        payload,
        scenario_snapshot=snapshot,
        trusted_evidence={"trusted": True},
        reviewer_id="reviewer",
    )
    second = sensitivity(
        payload,
        scenario_snapshot=snapshot,
        trusted_evidence={"trusted": True},
        reviewer_id="reviewer",
    )
    assert first["status"] == "ready"
    assert first["results"]["samples"] == 100
    assert first["results"]["successful_evaluations"] == 100
    assert first["results"]["failed_evaluations"] == 0
    assert first["results"]["rejected_samples"] == 0
    assert first["results"]["p05"] < first["results"]["p50"] < first["results"]["p95"]
    assert first["results"] == second["results"]
