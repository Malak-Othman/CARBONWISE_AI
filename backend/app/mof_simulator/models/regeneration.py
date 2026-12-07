"""Temperature Swing Adsorption (TSA) Regeneration and Cooling Models.

During Regeneration:
- The column is isolated from flue gas and heated toward T_regen.
- As temperature rises, the van 't Hoff Langmuir affinity b(T) drops, reducing q*(P_regen, T).
- Adsorbed CO2 desorbs via LDF kinetics and exits through the CO2 recovery train.
- Mass balance is strictly preserved:
    CO2_desorbed = CO2_recovered + CO2_regen_loss
"""

from dataclasses import dataclass
import numpy as np

from backend.app.mof_simulator.config.mof_profiles import MOFProfile
from backend.app.mof_simulator.models.fixed_bed_model import FixedBedColumnModel
from backend.app.mof_simulator.models.langmuir import langmuir_uptake_at_T
from backend.app.mof_simulator.models.adsorption_kinetics import ldf_step


@dataclass
class RegenerationStepResult:
    """Outputs from one TSA regeneration or cooling step."""
    new_temp_K: float
    co2_desorbed_mol: float
    co2_recovered_mol: float
    co2_loss_mol: float
    mean_q_mmol_g: float
    saturation_pct: float


def step_tsa_regeneration(
    bed: FixedBedColumnModel,
    current_temp_K: float,
    target_regen_temp_K: float,
    regen_duration_s: float,
    dt_s: float,
    mof: MOFProfile,
    regen_pressure_bar: float = 1.05,
    regen_purge_factor: float = 0.92,
) -> RegenerationStepResult:
    """Advance TSA heating & desorption by dt_s."""
    # First-order thermal ramp (~95% of target reached within 3 * tau)
    tau_heat = max(regen_duration_s / 3.5, 5.0)
    decay_t = float(np.exp(-dt_s / tau_heat))
    new_temp_K = target_regen_temp_K - (target_regen_temp_K - current_temp_K) * decay_t

    # During TSA, CO2-rich sweep/desorption gas sits at ~0.25 bar partial pressure initially,
    # dropping as desorption proceeds. Use a representative sweep partial pressure of 0.15 bar.
    p_co2_regen_bar = 0.15 * regen_pressure_bar
    q_eq_regen = langmuir_uptake_at_T(
        pressure_bar=p_co2_regen_bar,
        temp_K=new_temp_K,
        q_max_mmol_g=mof.q_max_mmol_g,
        b_ref_bar_inv=mof.b_bar_inv,
        t_ref_K=mof.measurement_temperature_K,
        delta_h_ads_kj_mol=mof.delta_h_ads_kj_mol,
    )

    inv_before = bed.total_co2_inventory_mol()

    # Desorption kinetics accelerate slightly with temperature; only desorb (never adsorb out of vacuum)
    k_des = mof.k_ldf_s_inv * (new_temp_K / max(mof.measurement_temperature_K, 273.15))
    q_cand = ldf_step(
        q_current=bed.q_solid,
        q_eq=q_eq_regen,
        k_ldf_s_inv=k_des,
        dt_s=dt_s,
        q_max=mof.q_max_mmol_g,
    )
    bed.q_solid = np.minimum(bed.q_solid, q_cand)
    # Sweep gas clears interstitial gas-phase CO2 proportionally
    bed.c_gas = bed.c_gas * float(np.exp(-0.25 * dt_s))

    inv_after = bed.total_co2_inventory_mol()
    co2_desorbed_mol = max(0.0, inv_before - inv_after)
    co2_recovered_mol = co2_desorbed_mol * regen_purge_factor
    co2_loss_mol = co2_desorbed_mol * (1.0 - regen_purge_factor)

    mean_q = float(np.mean(bed.q_solid))
    sat_pct = float(max(0.0, min(100.0, (mean_q / max(mof.q_max_mmol_g, 1e-9)) * 100.0)))

    return RegenerationStepResult(
        new_temp_K=new_temp_K,
        co2_desorbed_mol=co2_desorbed_mol,
        co2_recovered_mol=co2_recovered_mol,
        co2_loss_mol=co2_loss_mol,
        mean_q_mmol_g=mean_q,
        saturation_pct=sat_pct,
    )


def step_tsa_cooling(
    bed: FixedBedColumnModel,
    current_temp_K: float,
    target_cool_temp_K: float,
    cooling_duration_s: float,
    dt_s: float,
    mof: MOFProfile,
) -> RegenerationStepResult:
    """Advance TSA column cooling (isolated) by dt_s."""
    tau_cool = max(cooling_duration_s / 3.5, 5.0)
    decay_t = float(np.exp(-dt_s / tau_cool))
    new_temp_K = target_cool_temp_K - (target_cool_temp_K - current_temp_K) * decay_t

    mean_q = float(np.mean(bed.q_solid))
    sat_pct = float(max(0.0, min(100.0, (mean_q / max(mof.q_max_mmol_g, 1e-9)) * 100.0)))

    return RegenerationStepResult(
        new_temp_K=new_temp_K,
        co2_desorbed_mol=0.0,
        co2_recovered_mol=0.0,
        co2_loss_mol=0.0,
        mean_q_mmol_g=mean_q,
        saturation_pct=sat_pct,
    )
