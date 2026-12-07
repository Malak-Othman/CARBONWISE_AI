"""Single-column controller wrapping FixedBedColumnModel and TSA thermal/state transitions."""

from typing import List, Optional
import numpy as np

from backend.app.mof_simulator.config.default_parameters import BedConfig, CycleConfig
from backend.app.mof_simulator.config.mof_profiles import MOFProfile
from backend.app.mof_simulator.models.fixed_bed_model import FixedBedColumnModel
from backend.app.mof_simulator.models.langmuir import langmuir_uptake_at_T
from backend.app.mof_simulator.models.regeneration import step_tsa_regeneration, step_tsa_cooling
from backend.app.mof_simulator.models.mass_balance import mol_to_kg_co2
from backend.app.mof_simulator.simulation.state_manager import ColumnMode, ColumnSnapshot


class ColumnController:
    """Manages one adsorption column's physics, thermal state, and operating mode."""

    def __init__(self, name: str, bed_cfg: BedConfig, initial_mode: ColumnMode, ambient_temp_C: float):
        self.name = name
        self.bed = FixedBedColumnModel(bed_cfg)
        self.mode = initial_mode
        self.temperature_K = ambient_temp_C + 273.15
        self.pressure_bar = 1.15
        self.mode_elapsed_s = 0.0
        self.cout_cin_ratio = 0.0
        self.co2_outlet_mol_pct = 0.0
        self.mean_q_mmol_g = 0.0
        self.saturation_pct = 0.0
        self.front_position_norm = 0.0
        self.breakthrough_reached = False
        self.breakthrough_time_s: Optional[float] = None
        self.superficial_velocity_m_s = 0.0
        self.reference_q_eq = 1.0
        self.co2_adsorbed_cum_kg = 0.0
        self.co2_desorbed_cum_kg = 0.0

    def is_ready_for_adsorption(self, cycle_cfg: CycleConfig) -> bool:
        """Column is ready only in Standby and cooled within +5 C of target temperature."""
        if self.mode != ColumnMode.STANDBY:
            return False
        max_ready_temp_K = cycle_cfg.cooling_target_temp_C + 273.15 + 5.0
        return self.temperature_K <= max_ready_temp_K

    def valve_states(self) -> dict:
        """Physical valve positions corresponding to the column's active mode."""
        return {
            "inlet_flue": self.mode == ColumnMode.ADSORPTION,
            "outlet_treated": self.mode == ColumnMode.ADSORPTION,
            "regen_heating": self.mode == ColumnMode.REGENERATION,
            "co2_recovery": self.mode == ColumnMode.REGENERATION,
            "cooling_loop": self.mode == ColumnMode.COOLING,
        }

    def reset(self, initial_mode: ColumnMode, ambient_temp_C: float) -> None:
        self.bed.reset()
        self.mode = initial_mode
        self.temperature_K = ambient_temp_C + 273.15
        self.pressure_bar = 1.15
        self.mode_elapsed_s = 0.0
        self.cout_cin_ratio = 0.0
        self.co2_outlet_mol_pct = 0.0
        self.mean_q_mmol_g = 0.0
        self.saturation_pct = 0.0
        self.front_position_norm = 0.0
        self.breakthrough_reached = False
        self.breakthrough_time_s = None
        self.co2_adsorbed_cum_kg = 0.0
        self.co2_desorbed_cum_kg = 0.0

    def set_mode(self, new_mode: ColumnMode) -> None:
        if new_mode != self.mode:
            self.mode = new_mode
            self.mode_elapsed_s = 0.0
            if new_mode == ColumnMode.ADSORPTION:
                self.breakthrough_reached = False
                self.breakthrough_time_s = None

    def step(
        self,
        dt_s: float,
        total_gas_mol_s: float,
        co2_in_mol_frac: float,
        inlet_pressure_bar: float,
        inlet_temp_K: float,
        mof: MOFProfile,
        cycle_cfg: CycleConfig,
    ) -> dict:
        """Advance this column by dt_s according to its current operating mode."""
        self.mode_elapsed_s += dt_s
        self.reference_q_eq = max(
            1e-6,
            langmuir_uptake_at_T(
                pressure_bar=inlet_pressure_bar * co2_in_mol_frac,
                temp_K=inlet_temp_K,
                q_max_mmol_g=mof.q_max_mmol_g,
                b_ref_bar_inv=mof.b_bar_inv,
                t_ref_K=mof.measurement_temperature_K,
                delta_h_ads_kj_mol=mof.delta_h_ads_kj_mol,
            ),
        )

        if self.mode == ColumnMode.ADSORPTION:
            self.pressure_bar = inlet_pressure_bar
            # Smoothly equilibrate column temp toward pretreated gas temp
            self.temperature_K += (inlet_temp_K - self.temperature_K) * min(1.0, dt_s / 15.0)
            res = self.bed.step_adsorption(
                dt_s=dt_s,
                total_gas_mol_s=total_gas_mol_s,
                co2_in_mol_frac=co2_in_mol_frac,
                pressure_bar=self.pressure_bar,
                temp_K=self.temperature_K,
                mof=mof,
            )
            self.cout_cin_ratio = res.cout_cin_ratio
            self.co2_outlet_mol_pct = co2_in_mol_frac * 100.0 * res.cout_cin_ratio
            self.mean_q_mmol_g = res.mean_q_mmol_g
            self.saturation_pct = res.saturation_pct
            self.front_position_norm = res.front_position_norm
            self.superficial_velocity_m_s = res.superficial_velocity_m_s

            # Only trigger breakthrough after initial gas residence/heel-sweep transient (>= 10 s)
            if (
                (not self.breakthrough_reached)
                and (self.mode_elapsed_s >= 10.0)
                and (res.co2_adsorbed_mol >= 0.0)
                and (res.cout_cin_ratio >= cycle_cfg.breakthrough_threshold_ratio)
            ):
                self.breakthrough_reached = True
                self.breakthrough_time_s = self.mode_elapsed_s

            ads_kg = mol_to_kg_co2(max(0.0, res.co2_adsorbed_mol))
            self.co2_adsorbed_cum_kg += ads_kg
            return {
                "co2_in_kg": mol_to_kg_co2(res.co2_in_mol),
                "co2_treated_out_kg": mol_to_kg_co2(res.co2_out_mol),
                "co2_recovered_kg": 0.0,
                "co2_loss_kg": 0.0,
            }

        elif self.mode == ColumnMode.REGENERATION:
            self.pressure_bar = 1.05
            res = step_tsa_regeneration(
                bed=self.bed,
                current_temp_K=self.temperature_K,
                target_regen_temp_K=cycle_cfg.regeneration_temp_C + 273.15,
                regen_duration_s=cycle_cfg.regeneration_duration_s,
                dt_s=dt_s,
                mof=mof,
                regen_pressure_bar=self.pressure_bar,
                regen_purge_factor=cycle_cfg.regen_purge_factor,
            )
            self.temperature_K = res.new_temp_K
            self.mean_q_mmol_g = res.mean_q_mmol_g
            self.saturation_pct = float(max(0.0, min(100.0, (self.mean_q_mmol_g / self.reference_q_eq) * 100.0)))
            self.cout_cin_ratio = 0.0
            self.co2_outlet_mol_pct = 0.0
            self.front_position_norm = self.saturation_pct / 100.0
            des_kg = mol_to_kg_co2(res.co2_desorbed_mol)
            self.co2_desorbed_cum_kg += des_kg
            return {
                "co2_in_kg": 0.0,
                "co2_treated_out_kg": 0.0,
                "co2_recovered_kg": mol_to_kg_co2(res.co2_recovered_mol),
                "co2_loss_kg": mol_to_kg_co2(res.co2_loss_mol),
            }

        elif self.mode == ColumnMode.COOLING:
            self.pressure_bar = 1.05
            res = step_tsa_cooling(
                bed=self.bed,
                current_temp_K=self.temperature_K,
                target_cool_temp_K=cycle_cfg.cooling_target_temp_C + 273.15,
                cooling_duration_s=cycle_cfg.cooling_duration_s,
                dt_s=dt_s,
                mof=mof,
            )
            self.temperature_K = res.new_temp_K
            self.mean_q_mmol_g = res.mean_q_mmol_g
            self.saturation_pct = float(max(0.0, min(100.0, (self.mean_q_mmol_g / self.reference_q_eq) * 100.0)))
            self.cout_cin_ratio = 0.0
            self.co2_outlet_mol_pct = 0.0
            return {
                "co2_in_kg": 0.0,
                "co2_treated_out_kg": 0.0,
                "co2_recovered_kg": 0.0,
                "co2_loss_kg": 0.0,
            }

        else:  # STANDBY
            self.mean_q_mmol_g = float(np.mean(self.bed.q_solid))
            self.saturation_pct = float(
                max(0.0, min(100.0, (self.mean_q_mmol_g / self.reference_q_eq) * 100.0))
            )
            self.cout_cin_ratio = 0.0
            self.co2_outlet_mol_pct = 0.0
            return {
                "co2_in_kg": 0.0,
                "co2_treated_out_kg": 0.0,
                "co2_recovered_kg": 0.0,
                "co2_loss_kg": 0.0,
            }

    def snapshot(self, mof: MOFProfile, cycle_cfg: Optional[CycleConfig] = None) -> ColumnSnapshot:
        q_norm = np.clip(self.bed.q_solid / max(self.reference_q_eq, 1e-9), 0.0, 1.0)
        c_max = max(float(np.max(self.bed.c_gas)), 1e-6)
        c_norm = np.clip(self.bed.c_gas / c_max, 0.0, 1.0)
        ready = self.is_ready_for_adsorption(cycle_cfg) if cycle_cfg is not None else (self.mode == ColumnMode.STANDBY)
        return ColumnSnapshot(
            name=self.name,
            mode=self.mode,
            temperature_C=round(self.temperature_K - 273.15, 2),
            pressure_bar=round(self.pressure_bar, 3),
            mean_q_mmol_g=round(self.mean_q_mmol_g, 4),
            saturation_pct=round(self.saturation_pct, 2),
            front_position_norm=round(self.front_position_norm, 3),
            cout_cin_ratio=round(self.cout_cin_ratio, 4),
            co2_outlet_mol_pct=round(self.co2_outlet_mol_pct, 3),
            co2_inventory_kg=round(self.bed.total_co2_inventory_kg(), 3),
            mode_elapsed_s=round(self.mode_elapsed_s, 1),
            breakthrough_reached=self.breakthrough_reached,
            breakthrough_time_s=(
                round(self.breakthrough_time_s, 1) if self.breakthrough_time_s is not None else None
            ),
            ready_for_adsorption=ready,
            co2_adsorbed_cum_kg=round(self.co2_adsorbed_cum_kg, 3),
            co2_desorbed_cum_kg=round(self.co2_desorbed_cum_kg, 3),
            valves=self.valve_states(),
            axial_q_norm=[round(float(x), 3) for x in q_norm],
            axial_c_norm=[round(float(x), 3) for x in c_norm],
        )
