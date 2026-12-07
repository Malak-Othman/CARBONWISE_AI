"""Master Simulation Engine connecting all 5 industrial stages and live history."""

from typing import Dict, List, Optional
import threading

from backend.app.mof_simulator.config.default_parameters import SimulationConfig, H2O_MOLAR_MASS_G_MOL
from backend.app.mof_simulator.config.mof_profiles import MOFProfile, load_default_mof_profiles
from backend.app.mof_simulator.models.mass_balance import (
    nm3_per_h_to_mol_per_s,
    compute_capture_efficiency_pct,
    compute_mass_balance,
)
from backend.app.mof_simulator.models.validation import validate_simulation_config
from backend.app.mof_simulator.simulation.column_controller import ColumnController
from backend.app.mof_simulator.simulation.process_controller import ProcessController
from backend.app.mof_simulator.simulation.state_manager import ColumnMode, ProcessSnapshot


MAX_HISTORY_POINTS = 500


class SimulationEngine:
    """Thread-safe, deterministic industrial CO2 capture simulation engine."""

    def __init__(self, config: Optional[SimulationConfig] = None):
        self._lock = threading.RLock()
        self.mof_profiles: Dict[str, MOFProfile] = load_default_mof_profiles()
        self.config = config or SimulationConfig()
        self.warnings: List[str] = []

        self.running = False
        self.paused = False
        self.sim_time_s = 0.0

        self.col_a = ColumnController(
            "Column A",
            self.config.bed,
            ColumnMode.ADSORPTION,
            self.config.pretreatment.outlet_temp_C,
        )
        self.col_b = ColumnController(
            "Column B",
            self.config.bed,
            ColumnMode.STANDBY,
            self.config.pretreatment.outlet_temp_C,
        )
        self.process_ctrl = ProcessController(self.col_a, self.col_b)

        # Cumulative totals
        self.co2_in_total_kg = 0.0
        self.co2_treated_out_total_kg = 0.0
        self.co2_recovered_total_kg = 0.0
        self.co2_regen_loss_total_kg = 0.0
        self.co2_captured_current_cycle_kg = 0.0
        self.last_recovery_rate_kg_h = 0.0
        self.storage_tank_capacity_kg = 2500.0

        self.history: Dict[str, list] = self._empty_history()
        self._validate()

    @staticmethod
    def _empty_history() -> Dict[str, list]:
        return {
            "time_s": [],
            "cout_cin": [],
            "inlet_co2_pct": [],
            "outlet_co2_pct": [],
            "col_a_q": [],
            "col_b_q": [],
            "col_a_sat": [],
            "col_b_sat": [],
            "col_a_mode": [],
            "col_b_mode": [],
            "total_captured_kg": [],
            "total_recovered_kg": [],
        }

    @property
    def current_mof(self) -> MOFProfile:
        return self.mof_profiles[self.config.selected_mof_id]

    def _validate(self) -> None:
        self.warnings = validate_simulation_config(self.config, self.current_mof)

    def start(self) -> None:
        with self._lock:
            self.running = True
            self.paused = False

    def pause(self) -> None:
        with self._lock:
            if self.running:
                self.paused = True

    def resume(self) -> None:
        with self._lock:
            if self.running:
                self.paused = False

    def reset(self) -> None:
        with self._lock:
            self.running = False
            self.paused = False
            self.sim_time_s = 0.0
            self.col_a.reset(ColumnMode.ADSORPTION, self.config.pretreatment.outlet_temp_C)
            self.col_b.reset(ColumnMode.STANDBY, self.config.pretreatment.outlet_temp_C)
            self.process_ctrl.cycle_count = 1
            self.co2_in_total_kg = 0.0
            self.co2_treated_out_total_kg = 0.0
            self.co2_recovered_total_kg = 0.0
            self.co2_regen_loss_total_kg = 0.0
            self.co2_captured_current_cycle_kg = 0.0
            self.last_recovery_rate_kg_h = 0.0
            self.history = self._empty_history()
            self._validate()

    def manual_switch(self) -> tuple[bool, Optional[str]]:
        with self._lock:
            ok, msg = self.process_ctrl.manual_switch(self.config.cycle)
            if ok:
                self.co2_captured_current_cycle_kg = 0.0
                self._validate()
            elif msg:
                self._validate()
                self.warnings.append(msg)
            return ok, msg

    def update_parameters(self, params: dict) -> List[str]:
        """Update configurable operating parameters with validation."""
        with self._lock:
            fg = self.config.flue_gas
            pt = self.config.pretreatment
            bed = self.config.bed
            cyc = self.config.cycle

            if "flow_rate_nm3_h" in params:
                fg.flow_rate_nm3_h = float(params["flow_rate_nm3_h"])
            if "co2_mole_fraction" in params:
                new_co2 = float(params["co2_mole_fraction"])
                delta = new_co2 - fg.co2_mole_fraction
                fg.co2_mole_fraction = new_co2
                fg.n2_mole_fraction = max(0.01, fg.n2_mole_fraction - delta)
            if "inlet_temp_C" in params:
                fg.inlet_temp_C = float(params["inlet_temp_C"])
            if "inlet_pressure_bar" in params:
                fg.inlet_pressure_bar = float(params["inlet_pressure_bar"])
            if "outlet_temp_C" in params:
                pt.outlet_temp_C = float(params["outlet_temp_C"])
            if "bed_length_m" in params:
                bed.bed_length_m = float(params["bed_length_m"])
            if "bed_diameter_m" in params:
                bed.bed_diameter_m = float(params["bed_diameter_m"])
            if "adsorbent_mass_kg" in params:
                bed.adsorbent_mass_kg = float(params["adsorbent_mass_kg"])
            if "regeneration_temp_C" in params:
                cyc.regeneration_temp_C = float(params["regeneration_temp_C"])
            if "regeneration_duration_s" in params:
                cyc.regeneration_duration_s = float(params["regeneration_duration_s"])
            if "saturation_switch_pct" in params:
                cyc.saturation_switch_pct = float(params["saturation_switch_pct"])
            if "breakthrough_threshold_ratio" in params:
                cyc.breakthrough_threshold_ratio = float(params["breakthrough_threshold_ratio"])
            if "speed_multiplier" in params:
                self.config.speed_multiplier = max(0.25, min(20.0, float(params["speed_multiplier"])))
            if "selected_mof_id" in params and params["selected_mof_id"] in self.mof_profiles:
                self.config.selected_mof_id = params["selected_mof_id"]

            self._validate()
            return self.warnings

    def step(self, dt_s: Optional[float] = None) -> ProcessSnapshot:
        """Advance the entire facility simulation by dt_s."""
        with self._lock:
            dt = dt_s if dt_s is not None else self.config.dt_s
            mof = self.current_mof
            fg = self.config.flue_gas
            pt = self.config.pretreatment
            cyc = self.config.cycle

            # Stage 1 -> Stage 2: Pretreatment calculations
            total_mol_s_raw = nm3_per_h_to_mol_per_s(fg.flow_rate_nm3_h)
            h2o_mol_s_raw = total_mol_s_raw * fg.h2o_mole_fraction
            h2o_removed_mol_s = h2o_mol_s_raw * pt.h2o_removal_efficiency
            total_mol_s_pre = max(1e-6, total_mol_s_raw - h2o_removed_mol_s)

            co2_mol_frac_pre = (total_mol_s_raw * fg.co2_mole_fraction) / total_mol_s_pre
            h2o_mol_frac_pre = (h2o_mol_s_raw - h2o_removed_mol_s) / total_mol_s_pre
            pretreated_pressure_bar = max(0.5, fg.inlet_pressure_bar - pt.pressure_drop_bar)
            pretreated_temp_K = pt.outlet_temp_C + 273.15

            # Stage 3 & 4: Step both columns
            res_a = self.col_a.step(
                dt_s=dt,
                total_gas_mol_s=total_mol_s_pre,
                co2_in_mol_frac=co2_mol_frac_pre,
                inlet_pressure_bar=pretreated_pressure_bar,
                inlet_temp_K=pretreated_temp_K,
                mof=mof,
                cycle_cfg=cyc,
            )
            res_b = self.col_b.step(
                dt_s=dt,
                total_gas_mol_s=total_mol_s_pre,
                co2_in_mol_frac=co2_mol_frac_pre,
                inlet_pressure_bar=pretreated_pressure_bar,
                inlet_temp_K=pretreated_temp_K,
                mof=mof,
                cycle_cfg=cyc,
            )

            co2_in_step = res_a["co2_in_kg"] + res_b["co2_in_kg"]
            co2_out_step = res_a["co2_treated_out_kg"] + res_b["co2_treated_out_kg"]
            co2_rec_step = res_a["co2_recovered_kg"] + res_b["co2_recovered_kg"]
            co2_loss_step = res_a["co2_loss_kg"] + res_b["co2_loss_kg"]

            self.co2_in_total_kg += co2_in_step
            self.co2_treated_out_total_kg += co2_out_step
            self.co2_recovered_total_kg += co2_rec_step
            self.co2_regen_loss_total_kg += co2_loss_step
            self.co2_captured_current_cycle_kg += max(0.0, co2_in_step - co2_out_step)
            self.last_recovery_rate_kg_h = (co2_rec_step / dt) * 3600.0

            switched = self.process_ctrl.evaluate_transitions(cyc)
            if switched:
                self.co2_captured_current_cycle_kg = 0.0

            self.sim_time_s += dt
            self._append_history(co2_mol_frac_pre * 100.0)
            return self.get_snapshot()

    def _append_history(self, inlet_co2_pct: float) -> None:
        active_col = (
            self.col_a if self.col_a.mode == ColumnMode.ADSORPTION
            else self.col_b if self.col_b.mode == ColumnMode.ADSORPTION
            else self.col_a
        )
        h = self.history
        h["time_s"].append(round(self.sim_time_s, 1))
        h["cout_cin"].append(round(active_col.cout_cin_ratio, 4))
        h["inlet_co2_pct"].append(round(inlet_co2_pct, 3))
        h["outlet_co2_pct"].append(round(active_col.co2_outlet_mol_pct, 3))
        h["col_a_q"].append(round(self.col_a.mean_q_mmol_g, 4))
        h["col_b_q"].append(round(self.col_b.mean_q_mmol_g, 4))
        h["col_a_sat"].append(round(self.col_a.saturation_pct, 2))
        h["col_b_sat"].append(round(self.col_b.saturation_pct, 2))
        h["col_a_mode"].append(self.col_a.mode.value)
        h["col_b_mode"].append(self.col_b.mode.value)
        h["total_captured_kg"].append(
            round(max(0.0, self.co2_in_total_kg - self.co2_treated_out_total_kg), 3)
        )
        h["total_recovered_kg"].append(round(self.co2_recovered_total_kg, 3))

        if len(h["time_s"]) > MAX_HISTORY_POINTS:
            for k in h:
                h[k].pop(0)

    def get_snapshot(self) -> ProcessSnapshot:
        with self._lock:
            mof = self.current_mof
            fg = self.config.flue_gas
            pt = self.config.pretreatment

            total_mol_s_raw = nm3_per_h_to_mol_per_s(fg.flow_rate_nm3_h)
            h2o_mol_s_raw = total_mol_s_raw * fg.h2o_mole_fraction
            h2o_removed_mol_s = h2o_mol_s_raw * pt.h2o_removal_efficiency
            total_mol_s_pre = max(1e-6, total_mol_s_raw - h2o_removed_mol_s)
            co2_mol_frac_pre = (total_mol_s_raw * fg.co2_mole_fraction) / total_mol_s_pre
            h2o_mol_frac_pre = (h2o_mol_s_raw - h2o_removed_mol_s) / total_mol_s_pre
            h2o_removed_kg_h = h2o_removed_mol_s * (H2O_MOLAR_MASS_G_MOL / 1000.0) * 3600.0

            inv_cols = self.col_a.bed.total_co2_inventory_kg() + self.col_b.bed.total_co2_inventory_kg()
            mb = compute_mass_balance(
                co2_in_total_kg=self.co2_in_total_kg,
                co2_treated_out_total_kg=self.co2_treated_out_total_kg,
                co2_recovered_total_kg=self.co2_recovered_total_kg,
                co2_inventory_columns_kg=inv_cols,
                co2_regen_loss_total_kg=self.co2_regen_loss_total_kg,
            )

            active_col = (
                "A" if self.col_a.mode == ColumnMode.ADSORPTION
                else "B" if self.col_b.mode == ColumnMode.ADSORPTION
                else "None"
            )
            active_obj = (
                self.col_a if active_col == "A" else self.col_b if active_col == "B" else None
            )
            treated_co2_pct = active_obj.co2_outlet_mol_pct if active_obj else 0.0
            inlet_co2_pct = co2_mol_frac_pre * 100.0
            cap_eff = compute_capture_efficiency_pct(inlet_co2_pct, treated_co2_pct) if active_obj else 0.0

            tank_fill_pct = min(100.0, (self.co2_recovered_total_kg / self.storage_tank_capacity_kg) * 100.0)
            total_adsorbed_kg = max(0.0, self.co2_in_total_kg - self.co2_treated_out_total_kg)

            return ProcessSnapshot(
                sim_time_s=round(self.sim_time_s, 1),
                running=self.running,
                paused=self.paused,
                speed_multiplier=self.config.speed_multiplier,
                selected_mof_id=mof.id,
                selected_mof_name=mof.name,
                cycle_count=self.process_ctrl.cycle_count,
                warnings=list(self.warnings),
                flue_flow_nm3_h=fg.flow_rate_nm3_h,
                flue_co2_mol_pct=round(fg.co2_mole_fraction * 100.0, 2),
                flue_n2_mol_pct=round(fg.n2_mole_fraction * 100.0, 2),
                flue_h2o_mol_pct=round(fg.h2o_mole_fraction * 100.0, 2),
                flue_temp_C=fg.inlet_temp_C,
                flue_pressure_bar=fg.inlet_pressure_bar,
                pretreated_temp_C=pt.outlet_temp_C,
                pretreated_pressure_bar=round(max(0.5, fg.inlet_pressure_bar - pt.pressure_drop_bar), 3),
                pretreated_co2_mol_pct=round(inlet_co2_pct, 3),
                pretreated_h2o_mol_pct=round(h2o_mol_frac_pre * 100.0, 3),
                h2o_removed_kg_h=round(h2o_removed_kg_h, 2),
                column_a=self.col_a.snapshot(mof, self.config.cycle),
                column_b=self.col_b.snapshot(mof, self.config.cycle),
                active_adsorption_column=active_col,
                treated_gas_co2_mol_pct=round(treated_co2_pct, 3),
                capture_efficiency_pct=round(cap_eff, 2),
                co2_captured_current_cycle_kg=round(self.co2_captured_current_cycle_kg, 2),
                co2_recovered_total_kg=round(self.co2_recovered_total_kg, 2),
                co2_recovery_rate_kg_h=round(self.last_recovery_rate_kg_h, 2),
                co2_total_adsorbed_kg=round(total_adsorbed_kg, 2),
                storage_tank_capacity_kg=self.storage_tank_capacity_kg,
                storage_tank_fill_pct=round(tank_fill_pct, 2),
                compressor_pressure_bar=75.0 if self.last_recovery_rate_kg_h > 0.1 else 1.05,
                co2_in_total_kg=round(mb.co2_in_total_kg, 3),
                co2_treated_out_total_kg=round(mb.co2_treated_out_total_kg, 3),
                mass_balance_error_kg=round(mb.mass_balance_error_kg, 5),
                mass_balance_closure_pct=round(mb.mass_balance_closure_pct, 3),
                history=self.history,
            )
