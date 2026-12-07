"""Scientific parameter validation and operating-limit warning checks."""

from typing import List
from backend.app.mof_simulator.config.default_parameters import SimulationConfig, PARAMETER_BOUNDS
from backend.app.mof_simulator.config.mof_profiles import MOFProfile


def validate_simulation_config(cfg: SimulationConfig, mof: MOFProfile) -> List[str]:
    """Validate physical ranges, gas composition sums, and MOF thermal/pressure limits.

    Raises ValueError on physically invalid inputs; returns a list of non-fatal engineering warnings.
    """
    warnings: List[str] = []

    checks = {
        "flow_rate_nm3_h": cfg.flue_gas.flow_rate_nm3_h,
        "co2_mole_fraction": cfg.flue_gas.co2_mole_fraction,
        "inlet_temp_C": cfg.flue_gas.inlet_temp_C,
        "inlet_pressure_bar": cfg.flue_gas.inlet_pressure_bar,
        "outlet_temp_C": cfg.pretreatment.outlet_temp_C,
        "bed_length_m": cfg.bed.bed_length_m,
        "bed_diameter_m": cfg.bed.bed_diameter_m,
        "bed_porosity": cfg.bed.bed_porosity,
        "adsorbent_mass_kg": cfg.bed.adsorbent_mass_kg,
        "regeneration_temp_C": cfg.cycle.regeneration_temp_C,
        "regeneration_duration_s": cfg.cycle.regeneration_duration_s,
        "saturation_switch_pct": cfg.cycle.saturation_switch_pct,
        "breakthrough_threshold_ratio": cfg.cycle.breakthrough_threshold_ratio,
    }

    for name, val in checks.items():
        lo, hi = PARAMETER_BOUNDS[name]
        if val < lo or val > hi:
            raise ValueError(f"Parameter '{name}'={val} is outside valid bounds [{lo}, {hi}].")

    comp_sum = (
        cfg.flue_gas.co2_mole_fraction
        + cfg.flue_gas.n2_mole_fraction
        + cfg.flue_gas.h2o_mole_fraction
        + cfg.flue_gas.other_mole_fraction
    )
    if abs(comp_sum - 1.0) > 0.02:
        raise ValueError(f"Flue gas mole fractions must sum to 1.0 (currently {comp_sum:.4f}).")

    if cfg.pretreatment.outlet_temp_C > cfg.flue_gas.inlet_temp_C:
        warnings.append(
            "Pretreatment outlet temperature exceeds raw flue gas temperature (heating instead of cooling)."
        )

    regen_temp_K = cfg.cycle.regeneration_temp_C + 273.15
    if regen_temp_K > mof.max_regeneration_temp_K:
        warnings.append(
            f"Regeneration temperature ({cfg.cycle.regeneration_temp_C:.1f} C) exceeds configured "
            f"thermal stability limit for {mof.name} ({mof.max_regeneration_temp_K - 273.15:.1f} C)."
        )

    co2_partial_p = cfg.flue_gas.inlet_pressure_bar * cfg.flue_gas.co2_mole_fraction
    if co2_partial_p > mof.pressure_range_bar[1]:
        warnings.append(
            f"CO2 partial pressure ({co2_partial_p:.2f} bar) exceeds the measured isotherm range "
            f"[{mof.pressure_range_bar[0]}, {mof.pressure_range_bar[1]}] bar for {mof.name}; "
            "Langmuir extrapolation is illustrative only."
        )

    if cfg.flue_gas.h2o_mole_fraction * (1.0 - cfg.pretreatment.h2o_removal_efficiency) > 0.02:
        warnings.append(
            "Residual moisture entering adsorption bed exceeds 2 mol%; competitive H2O adsorption "
            "is not explicitly modeled in the single-component Langmuir isotherm."
        )

    return warnings
