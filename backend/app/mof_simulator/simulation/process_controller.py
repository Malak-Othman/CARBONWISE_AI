"""Dual-column operating cycle supervisor preventing physically contradictory states."""

from backend.app.mof_simulator.config.default_parameters import CycleConfig
from backend.app.mof_simulator.simulation.column_controller import ColumnController
from backend.app.mof_simulator.simulation.state_manager import ColumnMode


class ProcessController:
    """Coordinates Column A and Column B alternating TSA cycles."""

    def __init__(self, col_a: ColumnController, col_b: ColumnController):
        self.col_a = col_a
        self.col_b = col_b
        self.cycle_count = 1

    def enforce_consistency(self) -> None:
        """Ensure both columns are never simultaneously in Adsorption."""
        if self.col_a.mode == ColumnMode.ADSORPTION and self.col_b.mode == ColumnMode.ADSORPTION:
            self.col_b.set_mode(ColumnMode.STANDBY)

    def evaluate_transitions(self, cycle_cfg: CycleConfig) -> bool:
        """Check automatic TSA transitions (Regen -> Cooling -> Standby, and Adsorption switch).

        Returns True if a primary Adsorption switch occurred.
        """
        self.enforce_consistency()

        # 1. Advance background column through Regeneration -> Cooling -> Standby
        ready_temp_K = cycle_cfg.cooling_target_temp_C + 273.15 + 5.0
        for col in (self.col_a, self.col_b):
            if col.mode == ColumnMode.REGENERATION and col.mode_elapsed_s >= cycle_cfg.regeneration_duration_s:
                col.set_mode(ColumnMode.COOLING)
            elif col.mode == ColumnMode.COOLING and col.temperature_K <= ready_temp_K:
                col.set_mode(ColumnMode.STANDBY)

        # 2. Check if active adsorbing column reached saturation switch threshold
        adsorbing, other = (
            (self.col_a, self.col_b)
            if self.col_a.mode == ColumnMode.ADSORPTION
            else (self.col_b, self.col_a)
            if self.col_b.mode == ColumnMode.ADSORPTION
            else (None, None)
        )

        if adsorbing is not None and other is not None:
            if adsorbing.saturation_pct >= cycle_cfg.saturation_switch_pct:
                # Switch roles ONLY when the other column is in Standby and cooled
                if other.is_ready_for_adsorption(cycle_cfg):
                    adsorbing.set_mode(ColumnMode.REGENERATION)
                    other.set_mode(ColumnMode.ADSORPTION)
                    self.cycle_count += 1
                    return True

        return False

    def manual_switch(self, cycle_cfg: CycleConfig | None = None) -> tuple[bool, str | None]:
        """Manually swap the adsorbing column if the target column is cooled and ready."""
        if self.col_a.mode == ColumnMode.ADSORPTION:
            if cycle_cfg is not None and not self.col_b.is_ready_for_adsorption(cycle_cfg):
                return False, f"Manual switch blocked: Column B is {self.col_b.mode.value} ({self.col_b.temperature_K - 273.15:.1f} C) and not ready for adsorption."
            self.col_a.set_mode(ColumnMode.REGENERATION)
            self.col_b.set_mode(ColumnMode.ADSORPTION)
        elif self.col_b.mode == ColumnMode.ADSORPTION:
            if cycle_cfg is not None and not self.col_a.is_ready_for_adsorption(cycle_cfg):
                return False, f"Manual switch blocked: Column A is {self.col_a.mode.value} ({self.col_a.temperature_K - 273.15:.1f} C) and not ready for adsorption."
            self.col_b.set_mode(ColumnMode.REGENERATION)
            self.col_a.set_mode(ColumnMode.ADSORPTION)
        else:
            self.col_a.set_mode(ColumnMode.ADSORPTION)
            self.col_b.set_mode(ColumnMode.STANDBY)
        self.cycle_count += 1
        return True, None
