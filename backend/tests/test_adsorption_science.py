import math

from backend.app.services.adsorption_science import (
    clausius_clapeyron,
    dual_exponential_kinetics,
    ergun_pressure_drop,
    freundlich_isotherm,
    langmuir_isotherm,
)


def test_langmuir_reference_number():
    response = langmuir_isotherm({
        "qmax": 2.0,
        "qmax_unit": "mmol/g",
        "K": 1.0,
        "K_unit": "1/bar",
        "pressure": 1.0,
        "pressure_unit": "bar",
        "temperature": 25,
        "temperature_unit": "degC",
        "source": "Independent numerical reference",
    })
    assert response["status"] == "ready"
    assert abs(response["results"]["capacity"] - 1.0) < 1e-12


def test_freundlich_reference_number():
    response = freundlich_isotherm({
        "K": 1.0,
        "K_unit": "mmol/g/bar^(1/n)",
        "n": 2.0,
        "pressure": 4.0,
        "pressure_unit": "bar",
        "capacity_unit": "mmol/g",
        "source": "Independent numerical reference",
    })
    assert response["status"] == "ready"
    assert abs(response["results"]["capacity"] - 2.0) < 1e-12


def test_clausius_clapeyron_reference_number():
    response = clausius_clapeyron({
        "pressure1": 1.0,
        "pressure2": 1.15,
        "pressure_unit": "bar",
        "temperature1": 300.0,
        "temperature2": 310.0,
        "temperature_unit": "K",
        "isosteric_heat": 1000.0,
        "heat_unit": "J/mol",
        "source": "Independent numerical reference",
    })
    assert response["status"] == "ready"
    expected = math.exp(-(1000.0 / 8.314462618) * (1.0 / 310.0 - 1.0 / 300.0))
    assert abs(response["results"]["pressure_ratio"] - expected) < 1e-12


def test_dual_exponential_reference_number():
    response = dual_exponential_kinetics({
        "qe": 2.0,
        "D1": 1.0,
        "K1": 1.0,
        "K1_unit": "s^-1",
        "D2": 1.0,
        "K2": 0.1,
        "K2_unit": "s^-1",
        "time": 1.0,
        "time_unit": "s",
        "capacity_unit": "mmol/g",
        "source": "Wang supplementary equation code",
    })
    assert response["status"] == "ready"
    expected = 2.0 - math.exp(-1.0) - math.exp(-0.1)
    assert abs(response["results"]["qt"] - expected) < 1e-12


def test_ergun_reference_number_and_missing_source_block():
    response = ergun_pressure_drop({
        "bed_length": 1.0,
        "particle_diameter": 0.002,
        "superficial_velocity": 1.0,
        "bed_porosity": 0.4,
        "gas_viscosity": 1.8e-5,
        "gas_density": 1.2,
        "source": "Independent numerical reference",
    })
    assert response["status"] == "ready"
    expected_gradient = (
        150 * 1.8e-5 * (1 - 0.4) ** 2 * 1.0 / (0.002 ** 2 * 0.4 ** 3)
        + 1.75 * 1.2 * 1.0 ** 2 * (1 - 0.4) / (0.002 * 0.4 ** 3)
    )
    assert abs(response["results"]["pressure_gradient_pa_m"] - expected_gradient) < 1e-8
    blocked = ergun_pressure_drop({"bed_length": 1.0})
    assert blocked["status"] == "blocked"
    assert blocked["missing_inputs"]


def test_adsorption_models_reject_missing_and_nonfinite_inputs():
    blocked = langmuir_isotherm({
        "qmax": "NaN",
        "qmax_unit": "mmol/g",
        "K": 1,
        "K_unit": "1/bar",
        "pressure": 1,
        "pressure_unit": "bar",
        "source": "Test",
    })
    assert blocked["status"] == "blocked"
