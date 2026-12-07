"""Linear Driving Force (LDF) adsorption/desorption kinetics model.

Equation:
    dq/dt = k_LDF * (q* - q)

Uses exact exponential integration over a step dt (assuming constant q* over dt),
which is unconditionally stable for any k_LDF * dt and prevents overshoot.
"""

import numpy as np


def ldf_step(
    q_current: float | np.ndarray,
    q_eq: float | np.ndarray,
    k_ldf_s_inv: float,
    dt_s: float,
    q_max: float | None = None,
) -> float | np.ndarray:
    """Advance solid-phase loading q [mmol/g = mol/kg] by dt_s using LDF kinetics."""
    if k_ldf_s_inv < 0 or dt_s < 0:
        raise ValueError("k_ldf_s_inv and dt_s must be non-negative.")

    q_arr = np.asarray(q_current, dtype=float)
    q_eq_arr = np.asarray(q_eq, dtype=float)
    decay = np.exp(-k_ldf_s_inv * dt_s)
    q_next = q_eq_arr - (q_eq_arr - q_arr) * decay

    q_next = np.maximum(0.0, q_next)
    if q_max is not None:
        q_next = np.minimum(q_max, q_next)

    return float(q_next) if np.ndim(q_current) == 0 and np.ndim(q_eq) == 0 else q_next
