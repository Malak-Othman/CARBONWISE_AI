from uuid import uuid4

from backend.app.services.technology_screening import screen_technology_options


def _technology_record() -> dict:
    return {
        "id": uuid4(),
        "source_filename": "Technology_Reference_Data-v2.xlsx",
        "workbook_sha256": "a" * 64,
        "worksheet_name": "Capture_Technologies",
        "source_row_number": 2,
        "review_status": "unreviewed",
        "column_names": [
            "Technology / Solvent",
            "Capture Type",
            "Feed CO2 Conc. / Basis",
            "Capture Efficiency (%)",
            "Regeneration / Energy Penalty",
        ],
        "raw_values": [
            "30 wt% MEA",
            "Post-Combustion Chemical Absorption",
            "Flue gas (~4 - 14 vol%)",
            90,
            "3.60 GJ_th/tCO2",
        ],
    }


def test_screening_does_not_treat_mole_percent_as_volume_percent():
    candidates = screen_technology_options(
        [_technology_record()],
        industry_code="cement",
        source_name="Kiln source",
        source_category="Post-combustion flue gas",
        gas_stream_name="Cement flue gas",
        components=[{
            "component_code": "co2",
            "value": "10",
            "unit": "mol%",
            "data_classification": "user_input",
        }],
    )

    candidate = candidates[0]
    assert candidate["eligibility"] == "conditionally_eligible"
    assert not any("falls within the stated reference range" in row for row in candidate["reason"])
    assert any("no conversion from 'mol%' was applied" in row for row in candidate["missing_information"])
    assert candidate["review_status"] == "unreviewed"
    assert candidate["feasibility_status"] == "insufficient_data"


def test_co2_outside_reference_range_fails_mandatory_feasibility_gate():
    record = _technology_record()
    record["review_status"] = "verified"

    candidate = screen_technology_options(
        [record],
        industry_code="cement",
        source_name="Kiln source",
        source_category="Post-combustion flue gas",
        gas_stream_name="Cement flue gas",
        components=[{
            "component_code": "co2",
            "value": "20",
            "unit": "vol%",
            "data_classification": "user_input",
        }],
        project_process_conditions=[
            {
                "parameter": "gas_flow_rate",
                "normalized_value": 100,
                "normalized_unit": "Nm3/s",
                "classification": "user_input",
            }
        ],
    )[0]

    assert candidate["eligibility"] == "unsuitable"
    assert candidate["feasibility_status"] == "unsuitable"
    assert next(
        item for item in candidate["constraints"]
        if item["criterion"] == "CO2 concentration"
    )["status"] == "outside_reference_range"


def test_partial_pressure_requires_explicit_absolute_pressure_and_project_composition():
    record = _technology_record()
    record["review_status"] = "verified"
    common = {
        "industry_code": "cement",
        "source_name": "Kiln source",
        "source_category": "Post-combustion flue gas",
        "gas_stream_name": "Cement flue gas",
        "components": [{
            "component_code": "co2",
            "value": "10",
            "unit": "vol%",
            "data_classification": "user_input",
        }],
    }

    absolute = screen_technology_options(
        [record],
        **common,
        project_process_conditions=[
            {
                "parameter": "gas_pressure",
                "value": 1.01,
                "unit": "bar(a)",
                "normalized_value": 101000,
                "normalized_unit": "Pa",
                "classification": "user_input",
            }
        ],
    )[0]
    gauge = screen_technology_options(
        [record],
        **common,
        project_process_conditions=[
            {
                "parameter": "gas_pressure",
                "value": 1.01,
                "unit": "bar(g)",
                "normalized_value": 101000,
                "normalized_unit": "Pa",
                "classification": "user_input",
            }
        ],
    )[0]

    absolute_pressure_constraint = next(
        item for item in absolute["constraints"]
        if item["criterion"] == "CO2 partial pressure"
    )
    gauge_pressure_constraint = next(
        item for item in gauge["constraints"]
        if item["criterion"] == "CO2 partial pressure"
    )
    assert absolute_pressure_constraint["observed"] == {"value": 10100, "unit": "Pa"}
    assert gauge_pressure_constraint["observed"] is None


def test_reference_only_composition_is_not_consumed_as_project_feed():
    for classification in ("unverified_benchmark", None):
        component = {
            "component_code": "co2",
            "value": "10",
            "unit": "vol%",
        }
        if classification is not None:
            component["data_classification"] = classification
        candidate = screen_technology_options(
            [_technology_record()],
            industry_code="cement",
            source_name="Kiln source",
            source_category="Post-combustion flue gas",
            gas_stream_name="Cement flue gas",
            components=[component],
        )[0]

        assert candidate["feasibility_status"] == "insufficient_data"
        assert next(
            item for item in candidate["constraints"]
            if item["criterion"] == "CO2 concentration"
        )["observed"] is None


def test_oxyfuel_is_identified_as_major_modification_for_conventional_flue_gas():
    record = _technology_record()
    record["raw_values"][1] = "Oxy-fuel combustion"

    candidate = screen_technology_options(
        [record],
        industry_code="cement",
        source_name="Kiln source",
        source_category="Post-combustion flue gas",
        gas_stream_name="Cement flue gas",
        components=[],
    )[0]

    assert candidate["feasibility_status"] == "requires_major_plant_modification"
