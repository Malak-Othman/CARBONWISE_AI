"""Langmuir adsorption isotherm model, temperature dependence (van 't Hoff), and experimental fitting.

Scientific Notes & Limitations:
- The Langmuir model: q = (q_max * b * P) / (1 + b * P) assumes idealized monolayer adsorption
  on energetically homogeneous sites with no adsorbate-adsorbate lateral interactions.
- Real MOFs (especially those with open metal sites like Mg-MOF-74 or flexible pores like CALF-20)
  may deviate from ideal single-site Langmuir behavior; dual-site Langmuir or Toth models are
  often used for higher-precision work.
- Temperature dependence of the affinity constant b(T) is modeled via van 't Hoff:
  b(T) = b_ref * exp((delta_H_ads / R) * (1/T - 1/T_ref)), where delta_H_ads > 0 is the
  exothermic isosteric heat of adsorption magnitude [J/mol].
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np
from scipy.optimize import curve_fit

from backend.app.mof_simulator.config.default_parameters import R_GAS_J_MOL_K


@dataclass
class LangmuirFitResult:
    """Result of fitting the Langmuir isotherm to experimental data."""
    q_max_mmol_g: float
    b_bar_inv: float
    r_squared: float
    rmse_mmol_g: float
    predicted_mmol_g: List[float]
    residuals_mmol_g: List[float]


def langmuir_uptake(
    pressure_bar: float | np.ndarray,
    q_max_mmol_g: float,
    b_bar_inv: float,
) -> float | np.ndarray:
    """Compute equilibrium CO2 uptake [mmol/g] using the single-site Langmuir isotherm.

    q = (q_max * b * P) / (1 + b * P)
    """
    p = np.asarray(pressure_bar, dtype=float)
    if np.any(p < 0):
        raise ValueError("CO2 partial pressure must be non-negative.")
    if q_max_mmol_g < 0 or b_bar_inv < 0:
        raise ValueError("Langmuir parameters q_max and b must be non-negative.")

    denom = 1.0 + b_bar_inv * p
    q = (q_max_mmol_g * b_bar_inv * p) / denom
    return float(q) if np.ndim(pressure_bar) == 0 else q


def langmuir_b_at_temperature(
    b_ref_bar_inv: float,
    temp_K: float,
    t_ref_K: float = 298.15,
    delta_h_ads_kj_mol: float = 35.0,
) -> float:
    """Adjust Langmuir affinity constant b(T) using the van 't Hoff equation.

    Higher temperature decreases b(T) for exothermic physisorption, enabling TSA regeneration.
    """
    if temp_K <= 0 or t_ref_K <= 0:
        raise ValueError("Temperatures must be strictly positive in Kelvin.")
    if b_ref_bar_inv < 0:
        raise ValueError("Reference affinity constant b_ref must be non-negative.")

    delta_h_j_mol = delta_h_ads_kj_mol * 1000.0
    exponent = (delta_h_j_mol / R_GAS_J_MOL_K) * ((1.0 / temp_K) - (1.0 / t_ref_K))
    # Clamp exponent to avoid overflow at extreme temperatures
    exponent = float(np.clip(exponent, -50.0, 50.0))
    return float(b_ref_bar_inv * np.exp(exponent))


def langmuir_uptake_at_T(
    pressure_bar: float | np.ndarray,
    temp_K: float,
    q_max_mmol_g: float,
    b_ref_bar_inv: float,
    t_ref_K: float = 298.15,
    delta_h_ads_kj_mol: float = 35.0,
) -> float | np.ndarray:
    """Compute temperature-dependent Langmuir equilibrium uptake [mmol/g]."""
    b_t = langmuir_b_at_temperature(
        b_ref_bar_inv=b_ref_bar_inv,
        temp_K=temp_K,
        t_ref_K=t_ref_K,
        delta_h_ads_kj_mol=delta_h_ads_kj_mol,
    )
    return langmuir_uptake(pressure_bar, q_max_mmol_g, b_t)


def fit_langmuir_isotherm(
    pressures_bar: List[float],
    uptakes_mmol_g: List[float],
) -> LangmuirFitResult:
    """Fit single-site Langmuir parameters (q_max, b) to experimental (P, q) data.

    Returns R^2 and RMSE alongside predicted values and residuals.
    """
    p_arr = np.asarray(pressures_bar, dtype=float)
    q_arr = np.asarray(uptakes_mmol_g, dtype=float)

    if len(p_arr) != len(q_arr) or len(p_arr) < 3:
        raise ValueError("At least 3 (P, q) data points are required to fit Langmuir isotherm.")
    if np.any(p_arr < 0) or np.any(q_arr < 0):
        raise ValueError("Experimental pressures and uptakes must be non-negative.")

    def _model(p, q_max, b):
        return (q_max * b * p) / (1.0 + b * p)

    q_max_init = max(float(np.max(q_arr)) * 1.2, 1.0)
    popt, _ = curve_fit(
        _model,
        p_arr,
        q_arr,
        p0=[q_max_init, 5.0],
        bounds=([0.01, 0.001], [50.0, 1000.0]),
        maxfev=10000,
    )
    q_max_fit, b_fit = float(popt[0]), float(popt[1])
    q_pred = _model(p_arr, q_max_fit, b_fit)
    residuals = q_arr - q_pred

    ss_res = float(np.sum(residuals ** 2))
    ss_tot = float(np.sum((q_arr - np.mean(q_arr)) ** 2))
    r_squared = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0
    rmse = float(np.sqrt(np.mean(residuals ** 2)))

    return LangmuirFitResult(
        q_max_mmol_g=q_max_fit,
        b_bar_inv=b_fit,
        r_squared=r_squared,
        rmse_mmol_g=rmse,
        predicted_mmol_g=[float(v) for v in q_pred],
        residuals_mmol_g=[float(v) for v in residuals],
    )


def generate_isotherm_curve(
    q_max_mmol_g: float,
    b_ref_bar_inv: float,
    temp_K: float = 298.15,
    t_ref_K: float = 298.15,
    delta_h_ads_kj_mol: float = 35.0,
    p_min_bar: float = 0.0,
    p_max_bar: float = 1.0,
    n_points: int = 60,
) -> Dict[str, List[float]]:
    """Generate smooth Langmuir isotherm curve points for plotting."""
    pressures = np.linspace(p_min_bar, p_max_bar, n_points)
    uptakes = langmuir_uptake_at_T(
        pressure_bar=pressures,
        temp_K=temp_K,
        q_max_mmol_g=q_max_mmol_g,
        b_ref_bar_inv=b_ref_bar_inv,
        t_ref_K=t_ref_K,
        delta_h_ads_kj_mol=delta_h_ads_kj_mol,
    )
    return {
        "pressure_bar": [float(p) for p in pressures],
        "uptake_mmol_g": [float(q) for q in uptakes],
    }
