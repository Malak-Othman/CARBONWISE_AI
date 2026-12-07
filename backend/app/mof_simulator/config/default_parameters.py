"""Default process, column, and simulation parameters with explicit units and validation bounds."""

from dataclasses import dataclass, field
from typing import Dict, Tuple


R_GAS_J_MOL_K = 8.314462618  # Universal gas constant [J/(mol*K)]
CO2_MOLAR_MASS_G_MOL = 44.0095  # g/mol
N2_MOLAR_MASS_G_MOL = 28.0134   # g/mol
H2O_MOLAR_MASS_G_MOL = 18.01528 # g/mol


@dataclass
class FlueGasConfig:
    """Stage 1: Industrial Flue Gas Source parameters."""
    flow_rate_nm3_h: float = 1200.0      # Normal m3/h (0 C, 1.01325 bar)
    co2_mole_fraction: float = 0.15      # 15% CO2 (post-combustion flue gas)
    n2_mole_fraction: float = 0.78       # 78% N2
    h2o_mole_fraction: float = 0.05      # 5% H2O
    other_mole_fraction: float = 0.02    # 2% O2/Ar/trace
    inlet_temp_C: float = 140.0          # Raw furnace exhaust temp [C]
    inlet_pressure_bar: float = 1.20     # Gauge/abs operating pressure [bar]


@dataclass
class PretreatmentConfig:
    """Stage 2: Gas Pretreatment (cooling, filtration, partial moisture removal)."""
    outlet_temp_C: float = 35.0          # Cooled flue gas temp entering column [C]
    pressure_drop_bar: float = 0.05      # Pressure drop across cooler + filter [bar]
    h2o_removal_efficiency: float = 0.80 # 80% moisture knocked out (not 100%)
    particulate_removal_efficiency: float = 0.995


@dataclass
class BedConfig:
    """Stage 3: Fixed-Bed Adsorption Column geometry & packing."""
    bed_length_m: float = 1.6            # Packed bed height [m]
    bed_diameter_m: float = 0.7          # Internal column diameter [m]
    bed_porosity: float = 0.42           # Void fraction epsilon [-]
    adsorbent_mass_kg: float = 240.0     # Mass of MOF adsorbent per column [kg]
    n_axial_nodes: int = 30              # 1D finite-volume axial discretization nodes


@dataclass
class CycleConfig:
    """Stage 4 & 5: Dual-column TSA operating cycle & switching thresholds."""
    breakthrough_threshold_ratio: float = 0.10  # Cout/Cin threshold for breakthrough (10%)
    saturation_switch_pct: float = 82.0         # Auto-switch threshold (% saturation)
    regeneration_temp_C: float = 120.0          # TSA heating target [C]
    regeneration_duration_s: float = 200.0      # Target heating/desorption duration [s] (>= adsorption half-cycle)
    cooling_target_temp_C: float = 35.0         # Cooling target before returning to adsorption [C]
    cooling_duration_s: float = 60.0            # Target cooling duration [s]
    regen_purge_factor: float = 0.92            # Fraction of desorbed CO2 recovered in recovery train


@dataclass
class SimulationConfig:
    """Master simulation configuration."""
    flue_gas: FlueGasConfig = field(default_factory=FlueGasConfig)
    pretreatment: PretreatmentConfig = field(default_factory=PretreatmentConfig)
    bed: BedConfig = field(default_factory=BedConfig)
    cycle: CycleConfig = field(default_factory=CycleConfig)
    selected_mof_id: str = "calf_20"
    dt_s: float = 1.0                    # Base integration time step [s]
    speed_multiplier: float = 5.0        # Interactive playback speed


PARAMETER_BOUNDS: Dict[str, Tuple[float, float]] = {
    "flow_rate_nm3_h": (50.0, 20000.0),
    "co2_mole_fraction": (0.01, 0.95),
    "inlet_temp_C": (20.0, 500.0),
    "inlet_pressure_bar": (0.5, 20.0),
    "outlet_temp_C": (15.0, 120.0),
    "bed_length_m": (0.5, 12.0),
    "bed_diameter_m": (0.2, 5.0),
    "bed_porosity": (0.20, 0.75),
    "adsorbent_mass_kg": (50.0, 50000.0),
    "regeneration_temp_C": (60.0, 300.0),
    "regeneration_duration_s": (30.0, 3600.0),
    "saturation_switch_pct": (30.0, 99.0),
    "breakthrough_threshold_ratio": (0.01, 0.50),
}
