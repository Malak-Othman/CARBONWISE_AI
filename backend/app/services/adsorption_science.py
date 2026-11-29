from __future__ import annotations

import math
from copy import deepcopy
from typing import Any


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def langmuir_isotherm(payload: dict[str, Any]) -> dict[str, Any]:
    qmax = _finite(payload.get("qmax"))
    kl = _finite(payload.get("K"))
    pressure = _finite(payload.get("pressure"))
    qmax_unit = str(payload.get("qmax_unit") or "").strip()
    pressure_unit = str(payload.get("pressure_unit") or "").strip().casefold()
    kl_unit = str(payload.get("K_unit") or "").strip().casefold()
    source = str(payload.get("source") or "").strip()
    temperature = _finite(payload.get("temperature"))
    temperature_unit = str(payload.get("temperature_unit") or "").strip().casefold()

    missing: list[str] = []
    if qmax is None or qmax <= 0:
        missing.append("qmax.value")
    if kl is None or kl <= 0:
        missing.append("K.value")
    if pressure is None or pressure < 0:
        missing.append("pressure.value")
    if pressure_unit not in {"bar", "kpa", "pa"}:
        missing.append("pressure_unit")
    if kl_unit not in {"1/bar", "1/kpa", "1/pa"}:
        missing.append("K_unit")
    if not qmax_unit:
        missing.append("qmax_unit")
    if not source:
        missing.append("source")
    if temperature is not None and temperature_unit not in {"k", "degc", "c"}:
        missing.append("temperature_unit")

    if missing:
        return {"status": "blocked", "results": {}, "missing_inputs": missing,
                "warnings": ["Langmuir parameters and source provenance are required."]}

    pressure_pa = {"bar": pressure * 100000.0, "kpa": pressure * 1000.0, "pa": pressure}[pressure_unit]
    kl_per_pa = {
        "1/bar": kl / 100000.0,
        "1/kpa": kl / 1000.0,
        "1/pa": kl,
    }[kl_unit]
    capacity = qmax * kl_per_pa * pressure_pa / (1.0 + kl_per_pa * pressure_pa)
    temp_k = temperature + 273.15 if temperature is not None and temperature_unit in {"degc", "c"} else temperature
    return {
        "status": "ready",
        "method": {
            "equation": "q = qmax * K * P / (1 + K * P)",
            "assumptions": "Homogeneous monolayer sites, single-component adsorption, constant temperature",
            "limitations": "Not valid outside the supplied parameter and pressure range.",
            "source": source,
            "temperature_k": temp_k,
            "calculation_version": "phase-final-langmuir-1.0",
        },
        "results": {
            "capacity": capacity,
            "capacity_unit": qmax_unit,
            "pressure_unit": pressure_unit,
            "temperature_k": temp_k,
        },
        "missing_inputs": [],
        "warnings": ["Equilibrium model only; no breakthrough or mass-transfer behavior is implied."],
    }


def freundlich_isotherm(payload: dict[str, Any]) -> dict[str, Any]:
    k = _finite(payload.get("K"))
    n = _finite(payload.get("n"))
    pressure = _finite(payload.get("pressure"))
    pressure_unit = str(payload.get("pressure_unit") or "").strip().casefold()
    capacity_unit = str(payload.get("capacity_unit") or "").strip()
    source = str(payload.get("source") or "").strip()
    k_unit = str(payload.get("K_unit") or "").strip()
    missing: list[str] = []
    if k is None or k < 0:
        missing.append("K.value")
    if n is None or n <= 0:
        missing.append("n.value")
    if pressure is None or pressure < 0:
        missing.append("pressure.value")
    if pressure_unit not in {"bar", "kpa", "pa"}:
        missing.append("pressure_unit")
    if not capacity_unit:
        missing.append("capacity_unit")
    if not k_unit:
        missing.append("K_unit")
    if not source:
        missing.append("source")
    if missing:
        return {"status": "blocked", "results": {}, "missing_inputs": missing,
                "warnings": ["Freundlich parameters and source provenance are required."]}
    if pressure_unit != "bar" or k_unit.lower() not in {f"{capacity_unit.lower()}/bar^(1/n)", f"{capacity_unit.lower()}/bar**(1/n)", f"{capacity_unit.lower()}/bar"}:
        missing.append("K_unit_pressure_unit_match")
    if missing:
        return {"status": "blocked", "results": {}, "missing_inputs": missing,
                "warnings": ["Freundlich K unit must be source-consistent with bar pressure."]}
    capacity = k * (pressure ** (1.0 / n))
    return {
        "status": "ready",
        "method": {
            "equation": "q = K * P^(1/n)",
            "assumptions": "Empirical heterogeneous-surface model within the fitted pressure range",
            "limitations": "Pressure units and K basis must match the source parameterization.",
            "source": source,
            "calculation_version": "phase-final-freundlich-1.0",
        },
        "results": {"capacity": capacity, "capacity_unit": capacity_unit},
        "missing_inputs": [],
        "warnings": ["Freundlich fit is empirical and must not be extrapolated beyond its source range."],
    }


def clausius_clapeyron(payload: dict[str, Any]) -> dict[str, Any]:
    pressure1 = _finite(payload.get("pressure1"))
    temperature1 = _finite(payload.get("temperature1"))
    pressure2 = _finite(payload.get("pressure2"))
    temperature2 = _finite(payload.get("temperature2"))
    isosteric_heat = _finite(payload.get("isosteric_heat"))
    pressure_unit = str(payload.get("pressure_unit") or "").strip().casefold()
    temperature_unit = str(payload.get("temperature_unit") or "").strip().casefold()
    heat_unit = str(payload.get("heat_unit") or "").strip().casefold()
    source = str(payload.get("source") or "").strip()
    missing: list[str] = []
    if pressure1 is None or pressure1 <= 0 or pressure2 is None or pressure2 <= 0:
        missing.append("pressure.value")
    if pressure_unit not in {"bar", "kpa", "pa"}:
        missing.append("pressure_unit")
    if temperature1 is None or temperature2 is None:
        missing.append("temperature.value")
    if temperature_unit not in {"k", "degc", "c"}:
        missing.append("temperature_unit")
    if isosteric_heat is None or isosteric_heat <= 0:
        missing.append("isosteric_heat.value")
    if heat_unit not in {"j/mol", "kj/mol"}:
        missing.append("heat_unit")
    if not source:
        missing.append("source")
    if missing:
        return {"status": "blocked", "results": {}, "missing_inputs": missing,
                "warnings": ["Clausius-Clapeyron calculation requires explicit pressures, temperatures, heat, and provenance."]}
    t1 = temperature1 + 273.15 if temperature_unit in {"degc", "c"} else temperature1
    t2 = temperature2 + 273.15 if temperature_unit in {"degc", "c"} else temperature2
    q = isosteric_heat * 1000.0 if heat_unit == "kj/mol" else isosteric_heat
    if t1 <= 0 or t2 <= 0:
        return {"status": "blocked", "results": {}, "missing_inputs": ["temperature.absolute_scale"],
                "warnings": ["Absolute temperatures must be positive."]}
    pressure2_from_heat = pressure1 * math.exp(-(q / 8.314462618) * (1.0 / t2 - 1.0 / t1))
    pressure_ratio = pressure2_from_heat / pressure1
    return {
        "status": "ready",
        "method": {
            "equation": "P2/P1 = exp[-Qst/R*(1/T2-1/T1)]",
            "assumptions": "Constant isosteric heat over the specified temperature interval",
            "limitations": "No equilibrium data or phase-change assumption is inferred.",
            "source": source,
            "calculation_version": "phase-final-clausius-clapeyron-1.0",
        },
        "results": {
            "pressure2_calculated": pressure2_from_heat,
            "pressure2_supplied": pressure2,
            "pressure_unit": pressure_unit,
            "temperature1_k": t1,
            "temperature2_k": t2,
            "pressure_ratio": pressure_ratio,
        },
        "missing_inputs": [],
        "warnings": ["The supplied and calculated pressure can be compared, but mismatch does not validate the model automatically."],
    }


def dual_exponential_kinetics(payload: dict[str, Any]) -> dict[str, Any]:
    qe = _finite(payload.get("qe"))
    d1 = _finite(payload.get("D1"))
    k1 = _finite(payload.get("K1"))
    d2 = _finite(payload.get("D2"))
    k2 = _finite(payload.get("K2"))
    time = _finite(payload.get("time"))
    capacity_unit = str(payload.get("capacity_unit") or "").strip()
    time_unit = str(payload.get("time_unit") or "").strip().casefold()
    k1_unit = str(payload.get("K1_unit") or "").strip().casefold()
    k2_unit = str(payload.get("K2_unit") or "").strip().casefold()
    source = str(payload.get("source") or "").strip()
    missing = []
    for name, value in (("qe", qe), ("D1", d1), ("K1", k1), ("D2", d2), ("K2", k2)):
        if value is None or value < 0:
            missing.append(f"{name}.value")
    if time is None or time < 0:
        missing.append("time.value")
    if not capacity_unit:
        missing.append("capacity_unit")
    if time_unit not in {"s", "min", "h"}:
        missing.append("time_unit")
    if k1_unit not in {"s^-1", "min^-1", "h^-1"}:
        missing.append("K1_unit")
    if k2_unit not in {"s^-1", "min^-1", "h^-1"}:
        missing.append("K2_unit")
    if not source:
        missing.append("source")
    if missing:
        return {"status": "blocked", "results": {}, "missing_inputs": missing,
                "warnings": ["Dual-exponential kinetic parameters require supplied units and provenance."]}
    time_s = {"s": time, "min": time * 60.0, "h": time * 3600.0}[time_unit]
    k1_s = {"s^-1": k1, "min^-1": k1 / 60.0, "h^-1": k1 / 3600.0}[k1_unit]
    k2_s = {"s^-1": k2, "min^-1": k2 / 60.0, "h^-1": k2 / 3600.0}[k2_unit]
    qt = qe - d1 * math.exp(-k1_s * time_s) - d2 * math.exp(-k2_s * time_s)
    return {
        "status": "ready",
        "method": {
            "equation": "qt = qe - D1*exp(-K1*t) - D2*exp(-K2*t)",
            "assumption": "Empirical dual-exponential uptake model",
            "limitations": "No physical mass-transfer mechanism or breakthrough validity is asserted.",
            "source": source,
            "calculation_version": "phase-final-dual-exponential-1.0",
        },
        "results": {"qt": qt, "capacity_unit": capacity_unit, "time": time, "time_unit": time_unit},
        "missing_inputs": [],
        "warnings": ["Kinetic parameters must have time units consistent with the fitted source equation."],
    }


def ergun_pressure_drop(payload: dict[str, Any]) -> dict[str, Any]:
    length = _finite(payload.get("bed_length"))
    diameter = _finite(payload.get("particle_diameter"))
    velocity = _finite(payload.get("superficial_velocity"))
    porosity = _finite(payload.get("bed_porosity"))
    viscosity = _finite(payload.get("gas_viscosity"))
    density = _finite(payload.get("gas_density"))
    source = str(payload.get("source") or "").strip()
    missing: list[str] = []
    if length is None or length <= 0:
        missing.append("bed_length.value")
    if diameter is None or diameter <= 0:
        missing.append("particle_diameter.value")
    if velocity is None or velocity <= 0:
        missing.append("superficial_velocity.value")
    if porosity is None or porosity <= 0 or porosity >= 1:
        missing.append("bed_porosity.value")
    if viscosity is None or viscosity <= 0:
        missing.append("gas_viscosity.value")
    if density is None or density <= 0:
        missing.append("gas_density.value")
    if not source:
        missing.append("source")
    if missing:
        return {"status": "blocked", "results": {}, "missing_inputs": missing,
                "warnings": ["Ergun screening requires explicit SI inputs and a source-provenance identifier."]}
    grad_pa_m = (
        150.0 * viscosity * (1.0 - porosity) ** 2 * velocity / (diameter ** 2 * porosity ** 3)
        + 1.75 * density * velocity ** 2 * (1.0 - porosity) / (diameter * porosity ** 3)
    )
    drop_pa = grad_pa_m * length
    return {
        "status": "ready",
        "method": {
            "equation": "dP/dL = 150 μ(1-e)^2 u/(dp^2 e^3) + 1.75 rho u^2(1-e)/(dp e^3)",
            "assumptions": "Packed bed, uniform spherical-equivalent particles, incompressible screening",
            "limitations": "Particle shape, wall effects, compressibility, two-phase behavior, and equipment limits require separate evidence.",
            "source": source,
            "calculation_version": "phase-final-ergun-1.0",
        },
        "results": {
            "pressure_drop_pa": drop_pa,
            "pressure_gradient_pa_m": grad_pa_m,
            "pressure_drop_bar": drop_pa / 100000.0,
        },
        "missing_inputs": [],
        "warnings": ["Preliminary pressure-drop screening only; not an equipment certification."],
    }
