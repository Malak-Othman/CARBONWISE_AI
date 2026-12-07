"""Synchronized simulation state definitions shared between Python engine and 3D Three.js views."""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Any


class ColumnMode(str, Enum):
    ADSORPTION = "Adsorption"
    REGENERATION = "Regeneration"
    COOLING = "Cooling"
    STANDBY = "Standby"


@dataclass
class ColumnSnapshot:
    name: str
    mode: ColumnMode
    temperature_C: float
    pressure_bar: float
    mean_q_mmol_g: float
    saturation_pct: float
    front_position_norm: float
    cout_cin_ratio: float
    co2_outlet_mol_pct: float
    co2_inventory_kg: float
    mode_elapsed_s: float
    breakthrough_reached: bool
    breakthrough_time_s: Optional[float]
    ready_for_adsorption: bool = True
    co2_adsorbed_cum_kg: float = 0.0
    co2_desorbed_cum_kg: float = 0.0
    valves: Dict[str, bool] = field(default_factory=dict)
    axial_q_norm: List[float] = field(default_factory=list)
    axial_c_norm: List[float] = field(default_factory=list)


@dataclass
class ProcessSnapshot:
    sim_time_s: float
    running: bool
    paused: bool
    speed_multiplier: float
    selected_mof_id: str
    selected_mof_name: str
    cycle_count: int
    warnings: List[str]

    # Stage 1: Flue Gas Source
    flue_flow_nm3_h: float
    flue_co2_mol_pct: float
    flue_n2_mol_pct: float
    flue_h2o_mol_pct: float
    flue_temp_C: float
    flue_pressure_bar: float

    # Stage 2: Pretreatment
    pretreated_temp_C: float
    pretreated_pressure_bar: float
    pretreated_co2_mol_pct: float
    pretreated_h2o_mol_pct: float
    h2o_removed_kg_h: float

    # Stage 3: Dual Columns
    column_a: ColumnSnapshot
    column_b: ColumnSnapshot
    active_adsorption_column: str  # "A", "B", or "None"

    # Stage 5: CO2 Recovery, Compression & Storage
    treated_gas_co2_mol_pct: float
    capture_efficiency_pct: float
    co2_captured_current_cycle_kg: float
    co2_recovered_total_kg: float
    co2_recovery_rate_kg_h: float
    co2_total_adsorbed_kg: float
    storage_tank_capacity_kg: float
    storage_tank_fill_pct: float
    compressor_pressure_bar: float

    # Mass Balance
    co2_in_total_kg: float
    co2_treated_out_total_kg: float
    mass_balance_error_kg: float
    mass_balance_closure_pct: float

    # Time-series history for live charts
    history: Dict[str, List[Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
