from types import SimpleNamespace

from backend.app.api.engineering_models import _material_model_inputs
from backend.app.services.material_selection import (
    assess_candidate,
    compare_evidence_records,
    evidence_source_identity,
    normalize_material_value,
    physical_absorption_screen,
    technology_family,
)


class EmptyEvidenceSession:
    def scalars(self, _query):
        return []


def _candidate(**updates):
    candidate = {
        "candidate_id": "test-material",
        "material_id": None,
        "name": "MEA",
        "material_family": "chemical_absorption",
        "source_type": "project_material_record",
        "source_reference": None,
        "review_status": "unreviewed",
        "evidence_category": "project_record",
        "properties": [],
        "validity_conditions": {},
        "warnings": [],
    }
    candidate.update(updates)
    return candidate


def _project_conditions(operating=None, components=None):
    return {
        "source": "project_gas_stream",
        "basis": "project",
        "conditions": {
            "operating": operating or {},
            "components": components or [],
        },
        "missing": [],
    }


def test_absorption_candidates_do_not_use_adsorption_criteria():
    candidate = _candidate(
        name="MEA",
        material_family="chemical_absorption",
        properties=[{"label": "Solvent concentration", "value": "30 wt%", "unit": None}],
        source_property_names=["Solvent concentration"],
        source_properties=[{"label": "Solvent concentration", "value": "30", "unit": None}],
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "chemical_absorption",
        "chemical_absorption",
        _project_conditions(),
        "MEA-IECM-2019-1",
    )

    assert result["eligibility"] == "UNKNOWN"
    assert "solvent_concentration_wt_percent" in result["missing_model_properties"]
    assert "working_capacity" not in result["required_properties"]
    assert result["ranking_status"] == "NOT_RANKED"


def test_amine_model_consumes_only_accepted_normalized_evidence():
    class NoEvidenceSession:
        def scalars(self, _query):
            return []

    material = SimpleNamespace(
        id="material-id",
        version=1,
        properties=[
            {"label": "Solvent concentration", "value": "30", "unit": "wt%"}
        ],
        source_reference="user entry",
    )
    without_evidence, _, _ = _material_model_inputs(
        NoEvidenceSession(), material, "MEA-IECM-2019-1", {}
    )
    assert "mea_concentration_wt_percent" not in without_evidence

    evidence = SimpleNamespace(
        id="concentration-evidence",
        property_name="Solvent concentration",
        property_key="solvent_concentration_wt_percent",
        raw_value="30",
        raw_unit="wt%",
        normalized_value=30,
        normalized_unit="wt%",
        conversion_validation_status="validated",
        lifecycle_status="ACCEPTED",
        review_status="verified",
        evidence_category="literature_estimate",
        source_url="https://example.test/amine",
        source_doi=None,
        source_title="Concentration source",
        source_record_id="source-id",
        source_location="Table 2",
        concentration_basis="weight percent",
    )

    class AcceptedEvidenceSession:
        def scalars(self, _query):
            return [evidence]

    accepted, _, provenance = _material_model_inputs(
        AcceptedEvidenceSession(), material, "MEA-IECM-2019-1", {}
    )
    assert accepted["mea_concentration_wt_percent"] == 30
    assert provenance[0]["evidence_id"] == "concentration-evidence"


def test_membrane_model_derives_component_permeances_from_condition_matched_evidence():
    conditions = {
        "temperature": {"value": 40, "unit": "degC"},
        "pressure": {"value": 5, "unit": "bar"},
    }

    class EvidenceSession:
        def scalars(self, _query):
            return [
                SimpleNamespace(
                    id="co2-evidence",
                    property_name="CO2 permeance",
                    property_key="co2_permeance",
                    raw_value="100",
                    raw_unit="GPU",
                    normalized_value=100,
                    normalized_unit="GPU",
                    conversion_validation_status="validated",
                    lifecycle_status="ACCEPTED",
                    conditions=conditions,
                    gas_mixture_type="mixed_gas",
                    measurement_temperature_value=40,
                    measurement_temperature_unit="degC",
                    measurement_pressure_value=5,
                    measurement_pressure_unit="bar",
                    pressure_basis="feed",
                    concentration_basis=None,
                    humidity_value=0,
                    humidity_unit="%",
                    operating_mode="membrane",
                    gas_composition={"co2": "10 mol%", "n2": "90 mol%"},
                    source_url="https://example.test/permeance",
                    source_title="CO2 permeance measurement",
                    source_record_id=None,
                    review_status="verified",
                    evidence_category="experimental_measurement",
                    source_doi=None,
                    source_location="Table 1",
                ),
                SimpleNamespace(
                    id="selectivity-evidence",
                    property_name="CO2/N2 selectivity",
                    property_key="co2_n2_selectivity",
                    raw_value="20",
                    raw_unit="1",
                    normalized_value=20,
                    normalized_unit="1",
                    conversion_validation_status="validated",
                    lifecycle_status="ACCEPTED",
                    conditions=conditions,
                    gas_mixture_type="mixed_gas",
                    measurement_temperature_value=40,
                    measurement_temperature_unit="degC",
                    measurement_pressure_value=5,
                    measurement_pressure_unit="bar",
                    pressure_basis="feed",
                    concentration_basis=None,
                    humidity_value=0,
                    humidity_unit="%",
                    operating_mode="membrane",
                    gas_composition={"co2": "10 mol%", "n2": "90 mol%"},
                    source_url="https://example.test/selectivity",
                    source_title="CO2/N2 selectivity measurement",
                    source_record_id=None,
                    review_status="verified",
                    evidence_category="experimental_measurement",
                    source_doi=None,
                    source_location="Table 1",
                ),
            ]

    material = SimpleNamespace(
        id="material-id",
        version=1,
        properties=[],
        source_reference=None,
        name="Conditioned membrane",
    )
    snapshot = {
        "gas_stream": {
            "conditions": {
                "operating_temperature": {"value": 40, "unit": "degC"},
                "total_pressure": {"value": 5, "unit": "bar"},
            },
            "components": [{"component_code": "co2", "value": 10, "unit": "mol%"}],
        }
    }

    inputs, source_ids, provenance = _material_model_inputs(
        EvidenceSession(), material, "MEM-COMPONENT-1", snapshot
    )

    assert inputs["component_permeances_gpu"] == {"co2": 100, "n2": 5}
    assert set(source_ids) == {
        "material-record:material-id:v1",
        "material-evidence:co2-evidence",
        "material-evidence:selectivity-evidence",
    }
    assert {item["used_as"] for item in provenance} == {
        "component_permeances_gpu.co2",
        "component_permeances_gpu.n2",
    }


def test_temperature_pressure_and_contaminant_limits_fail_when_outside_documented_ranges():
    candidate = _candidate(
        review_status="verified",
        properties=[{"label": "Solvent concentration", "value": "30", "unit": "wt%"}],
        validity_conditions={
            "temperature_c": {"minimum": 35, "maximum": 70, "unit": "degC"},
            "pressure_bar": {"minimum": 0.8, "maximum": 1.2, "unit": "bar"},
            "max_so2_ppm": 10,
        },
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "chemical_absorption",
        "chemical_absorption",
        _project_conditions(
            operating={
                "operating_temperature": {"value": 350, "unit": "K"},
                "total_pressure": {"value": 1.0, "unit": "bar"},
            },
            components=[{"component_code": "so2", "value": 15, "unit": "ppm"}],
        ),
        "MEA-IECM-2019-1",
    )
    constraints = {item["constraint"]: item for item in result["constraints"]}

    assert constraints["operating_temperature"]["status"] == "FAIL"
    assert constraints["operating_pressure"]["status"] == "PASS"
    assert constraints["gas_composition_compatibility"]["status"] == "FAIL"
    assert result["eligibility"] == "FAIL"


def test_membrane_material_requires_both_source_supported_transport_properties():
    candidate = _candidate(
        name="Generic membrane",
        material_family="membrane",
        properties=[{"label": "CO2 permeance", "value": "100", "unit": "GPU"}],
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "membrane",
        "membrane",
        _project_conditions(),
        "MEM-COMPONENT-1",
    )

    assert result["model_compatibility"]["can_execute"] is False
    assert "co2_n2_selectivity" in result["missing_model_properties"]
    assert result["ranking_status"] == "NOT_RANKED"


def test_membrane_properties_measured_at_incompatible_conditions_cannot_feed_the_model():
    conditions = {"temperature": {"value": 25, "unit": "degC"}, "pressure": {"value": 2, "unit": "bar"}}
    candidate = _candidate(
        name="Conditioned membrane",
        material_family="membrane",
        source_type="project_material_record",
        review_status="verified",
        source_property_names=["CO2 permeance", "CO2/N2 selectivity"],
        source_properties=[
            {
                "label": "CO2 permeance",
                "property_key": "co2_permeance",
                "value": 100,
                "normalized_value": 100,
                "unit": "GPU",
                "conversion_validation_status": "validated",
                "gas_mixture_type": "mixed_gas",
                "conditions": {**conditions, "gas_mixture_type": "mixed_gas"},
            },
            {
                "label": "CO2/N2 selectivity",
                "property_key": "co2_n2_selectivity",
                "value": 20,
                "normalized_value": 20,
                "unit": "1",
                "conversion_validation_status": "validated",
                "gas_mixture_type": "mixed_gas",
                "conditions": {**conditions, "gas_mixture_type": "mixed_gas"},
            },
        ],
    )
    compatible = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "membrane",
        "membrane",
        _project_conditions(
            operating={
                "operating_temperature": {"value": 25, "unit": "degC"},
                "total_pressure": {"value": 2, "unit": "bar"},
            }
        ),
        "MEM-COMPONENT-1",
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "membrane",
        "membrane",
        _project_conditions(
            operating={
                "operating_temperature": {"value": 40, "unit": "degC"},
                "total_pressure": {"value": 5, "unit": "bar"},
            }
        ),
        "MEM-COMPONENT-1",
    )
    gates = {item["constraint"]: item for item in result["constraints"]}

    assert compatible["model_compatibility"]["can_execute"] is True
    assert compatible["model_compatibility"]["validation_status"] == "preliminary"
    assert gates["measurement_conditions"]["status"] == "FAIL"
    assert result["model_compatibility"]["can_execute"] is False
    assert "compatible_membrane_measurement_conditions" in result["missing_model_properties"]
    assert result["ranking_status"] == "NOT_RANKED"


def test_calcium_looping_theoretical_capacity_does_not_replace_cyclic_evidence():
    candidate = _candidate(
        name="CaO limestone",
        material_family="calcium_looping",
        properties=[{"label": "Theoretical CaO capacity", "value": "0.78", "unit": "g/g"}],
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "calcium_looping",
        "major_integration",
        _project_conditions(),
        "CAL-LOOP-IECM-2017-1",
    )

    assert result["model_compatibility"]["can_execute"] is False
    assert "cyclic_co2_carrying_capacity" in result["missing_required_properties"]
    assert "sorbent_decay_rate" in result["missing_required_properties"]
    assert result["ranking_status"] == "NOT_RANKED"


def test_model_coefficient_identity_is_not_model_ready_until_reviewed():
    candidate = _candidate(
        name="ZIF-78",
        material_family="adsorbent",
        source_type="official_model_regression",
        source_reference="IECM solid-sorbent model coefficient set",
        review_status="verified",
        evidence_category="official_technical_model_results",
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "adsorption",
        "psa",
        _project_conditions(),
        "PSA-IECM-2017-1",
    )

    assert result["model_compatibility"]["can_execute"] is False
    assert "model_supported_adsorbent_identity" in result["missing_model_properties"]
    assert result["eligibility"] == "UNKNOWN"
    assert result["ranking_status"] == "NOT_RANKED"


def test_unreviewed_workbook_value_does_not_count_as_verified_model_property():
    candidate = _candidate(
        name="MEA",
        material_family="chemical_absorption",
        source_type="engineering_reference_workbook",
        review_status="unreviewed",
        properties=[{"label": "Solvent concentration", "value": "30 wt%", "unit": None}],
        source_property_names=[],
    )
    result = assess_candidate(
        EmptyEvidenceSession(),
        candidate,
        "chemical_absorption",
        "chemical_absorption",
        _project_conditions(),
        "MEA-IECM-2019-1",
    )

    assert "solvent_concentration_wt_percent" in result["missing_model_properties"]
    assert result["model_compatibility"]["can_execute"] is False
    assert result["ranking_status"] == "NOT_RANKED"


def test_psa_vsa_and_tsa_are_distinct_model_modes():
    assert technology_family("Pressure Swing Adsorption") == (
        "adsorption",
        "psa",
        "PSA-IECM-2017-1",
    )
    assert technology_family("Vacuum Swing Adsorption") == (
        "adsorption",
        "vsa",
        "VSA-IECM-2017-1",
    )
    assert technology_family("Temperature Swing Adsorption") == (
        "adsorption",
        "tsa",
        "TSA-CONFIG-1",
    )

    zif = _candidate(
        name="ZIF-78",
        material_family="adsorbent",
        source_type="official_model_regression",
        source_reference="IECM solid-sorbent model coefficient set",
        review_status="verified",
    )
    unsupported_vsa = assess_candidate(
        EmptyEvidenceSession(), zif, "adsorption", "vsa", _project_conditions(), "VSA-IECM-2017-1"
    )
    reviewed_zif = {
        **zif,
        "source_properties": [
            {
                "label": "Model-supported adsorbent identity",
                "property_key": "model_supported_adsorbent_identity",
                "lifecycle_status": "ACCEPTED",
            }
        ],
    }
    vsa = assess_candidate(
        EmptyEvidenceSession(),
        reviewed_zif,
        "adsorption",
        "vsa",
        _project_conditions(),
        "VSA-IECM-2017-1",
    )
    tsa = assess_candidate(
        EmptyEvidenceSession(), zif, "adsorption", "tsa", _project_conditions(), "TSA-CONFIG-1"
    )
    assert unsupported_vsa["model_compatibility"]["can_execute"] is False
    assert "model_supported_adsorbent_identity" in unsupported_vsa["missing_model_properties"]
    assert vsa["model_compatibility"]["can_execute"] is True
    assert tsa["model_compatibility"]["can_execute"] is False
    assert tsa["model_compatibility"]["validation_status"] == "unsupported"


def test_physical_solvent_screen_uses_project_partial_pressure_without_claiming_feasibility():
    result = physical_absorption_screen(
        _project_conditions(
            operating={"total_pressure": {"value": "5", "unit": "bar"}},
            components=[{"component_code": "co2", "value": "10", "unit": "mol%"}],
        )
    )

    assert result["status"] == "thermodynamic_inputs_available"
    assert result["feed_pressure"] == {"value": 5.0, "unit": "bar"}
    assert result["co2_partial_pressure"] == {"value": 0.5, "unit": "bar"}
    assert result["process_model_status"] == "unsupported"
    assert "No feasibility or ranking claim" in result["reason"]


def _evidence_record(**updates):
    evidence = {
        "id": "evidence-1",
        "material_id": "material-1",
        "property_key": "solvent_concentration_wt_percent",
        "property_name": "Solvent concentration",
        "raw_value": "30",
        "raw_unit": "wt%",
        "normalized_value": 30.0,
        "normalized_unit": "wt%",
        "conversion_validation_status": "validated",
        "lifecycle_status": "ACCEPTED",
        "concentration_basis": "weight percent",
        "measurement_method": "titration",
        "conditions": {},
        "measurement_temperature_value": None,
        "measurement_temperature_unit": None,
        "measurement_pressure_value": None,
        "measurement_pressure_unit": None,
        "pressure_basis": None,
        "gas_mixture_type": None,
        "gas_composition": None,
        "humidity_value": None,
        "humidity_unit": None,
        "operating_mode": None,
        "cycle_number": None,
        "uncertainty": None,
        "source_record_id": "source-1",
        "source_location": "Table 2",
    }
    evidence.update(updates)
    return SimpleNamespace(**evidence)


def test_normalization_preserves_raw_unit_and_validates_known_mass_fraction_conversion():
    converted = normalize_material_value(
        "solvent_concentration_wt_percent",
        "0.3",
        "mass fraction",
        30,
        "wt%",
    )

    assert converted["normalized_value"] == 30
    assert converted["normalized_unit"] == "wt%"
    assert converted["conversion_factor"] == 100
    assert converted["conversion_validation_status"] == "validated"
    assert converted["normalization_method"] == "mass fraction to wt%"


def test_normalization_does_not_assume_units_or_accept_inconsistent_submitted_values():
    unnormalized = normalize_material_value(
        "unknown_property", "4", None, 4, "kg"
    )
    assert unnormalized["normalized_value"] == 4
    assert unnormalized["conversion_validation_status"] == "unverified"

    import pytest

    with pytest.raises(ValueError, match="does not match"):
        normalize_material_value(
            "solvent_concentration_wt_percent", "0.3", "mass fraction", 25, "wt%"
        )


def test_source_deduplication_prefers_normalized_doi_and_keeps_versions_distinct():
    first = evidence_source_identity(
        {
            "doi": "https://doi.org/10.1000/Example",
            "version": "2024 edition",
            "url": "https://example.test/report/",
        }
    )
    same = evidence_source_identity(
        {
            "doi": "doi:10.1000/example",
            "version": "2024 edition",
            "url": "https://example.test/other",
        }
    )
    later_version = evidence_source_identity(
        {"doi": "10.1000/example", "version": "2025 edition"}
    )

    assert first[0] == same[0]
    assert first[1] == "10.1000/example"
    assert first[0] != later_version[0]


def test_comparability_blocks_unreviewed_or_incompatible_concentration_basis():
    accepted = _evidence_record()
    unreviewed = _evidence_record(
        id="evidence-2",
        lifecycle_status="NEEDS_REVIEW",
    )
    basis_mismatch = _evidence_record(
        id="evidence-3",
        concentration_basis="molarity",
    )

    assert compare_evidence_records(
        [accepted, unreviewed], "solvent_concentration_wt_percent"
    )["status"] == "INSUFFICIENT_EVIDENCE"
    incompatible = compare_evidence_records(
        [accepted, basis_mismatch], "solvent_concentration_wt_percent"
    )
    assert incompatible["status"] == "NOT_COMPARABLE"
    assert "concentration_basis" in incompatible["reasons"][0]


def test_comparability_normalizes_conditions_but_not_measurement_type():
    first = _evidence_record(
        property_key="co2_permeance",
        raw_value="100",
        raw_unit="GPU",
        normalized_value=100,
        normalized_unit="GPU",
        gas_mixture_type="mixed_gas",
        gas_composition={"co2": "10 mol%", "n2": "90 mol%"},
        measurement_temperature_value=40,
        measurement_temperature_unit="degC",
        measurement_pressure_value=5,
        measurement_pressure_unit="bar",
        pressure_basis="feed",
        humidity_value=0,
        humidity_unit="%",
    )
    equivalent = _evidence_record(
        id="evidence-2",
        property_key="co2_permeance",
        raw_value="100",
        raw_unit="GPU",
        normalized_value=100,
        normalized_unit="GPU",
        gas_mixture_type="mixed_gas",
        gas_composition={"co2": "10 mol%", "n2": "90 mol%"},
        measurement_temperature_value=313.15,
        measurement_temperature_unit="K",
        measurement_pressure_value=500,
        measurement_pressure_unit="kPa",
        pressure_basis="feed",
        humidity_value=0,
        humidity_unit="%",
    )
    comparable = compare_evidence_records([first, equivalent], "co2_permeance")
    assert comparable["status"] == "COMPARABLE"

    pure_gas = _evidence_record(
        id="evidence-3",
        property_key="co2_permeance",
        gas_mixture_type="pure_gas",
        gas_composition={"co2": "100 mol%"},
        measurement_temperature_value=40,
        measurement_temperature_unit="degC",
        measurement_pressure_value=5,
        measurement_pressure_unit="bar",
        pressure_basis="feed",
        humidity_value=0,
        humidity_unit="%",
    )
    incomparable = compare_evidence_records([first, pure_gas], "co2_permeance")
    assert incomparable["status"] == "NOT_COMPARABLE"
