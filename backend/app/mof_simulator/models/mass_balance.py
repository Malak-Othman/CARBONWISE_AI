"""Mass balance, unit conversions, and performance indicator calculations.

All mass balances are tracked in SI mass [kg] and molar [mol] units to ensure
strict consistency between gas-phase flows and solid-phase MOF inventories.
"""

from dataclasses import dataclass
from backend.app.mof_simulator.config.default_parameters import CO2_MOLAR_MASS_G_MOL, R_GAS_J_MOL_K


NM3_TO_MOL = 101325.0 / (R_GAS_J_MOL_K * 273.15)  # ~44.615 mol per Normal m3


@dataclass
class MassBalanceSnapshot:
    """Cumulative and instantaneous mass balance metrics for the facility."""
    co2_in_total_kg: float
    co2_treated_out_total_kg: float
    co2_recovered_total_kg: float
    co2_inventory_columns_kg: float
    co2_regen_loss_total_kg: float
    mass_balance_error_kg: float
    mass_balance_closure_pct: float


def nm3_per_h_to_mol_per_s(flow_nm3_h: float) -> float:
    """Convert volumetric flow rate at Normal conditions (0 C, 1 atm) [Nm3/h] to [mol/s]."""
    if flow_nm3_h < 0:
        raise ValueError("Flow rate must be non-negative.")
    return (flow_nm3_h * NM3_TO_MOL) / 3600.0


def mol_to_kg_co2(moles: float) -> float:
    """Convert moles of CO2 to kilograms."""
    return moles * (CO2_MOLAR_MASS_G_MOL / 1000.0)


def kg_to_mol_co2(kg: float) -> float:
    """Convert kilograms of CO2 to moles."""
    return (kg * 1000.0) / CO2_MOLAR_MASS_G_MOL


def mmol_g_to_mol_kg(q_mmol_g: float) -> float:
    """Convert uptake from [mmol/g] to [mol/kg] (numerically identical: 1 mmol/g = 1 mol/kg)."""
    return float(q_mmol_g)


def compute_capture_efficiency_pct(co2_in_rate_kg_s: float, co2_out_rate_kg_s: float) -> float:
    """Compute instantaneous CO2 capture efficiency [%]."""
    if co2_in_rate_kg_s <= 1e-12:
        return 0.0
    eff = ((co2_in_rate_kg_s - co2_out_rate_kg_s) / co2_in_rate_kg_s) * 100.0
    return float(max(0.0, min(100.0, eff)))


def compute_mass_balance(
    co2_in_total_kg: float,
    co2_treated_out_total_kg: float,
    co2_recovered_total_kg: float,
    co2_inventory_columns_kg: float,
    co2_regen_loss_total_kg: float,
    initial_inventory_kg: float = 0.0,
) -> MassBalanceSnapshot:
    """Compute overall facility CO2 mass balance closure.

    CO2_in + initial_inventory = CO2_treated_out + CO2_recovered + CO2_regen_loss + current_inventory
    """
    total_input = co2_in_total_kg + initial_inventory_kg
    total_accounted = (
        co2_treated_out_total_kg
        + co2_recovered_total_kg
        + co2_regen_loss_total_kg
        + co2_inventory_columns_kg
    )
    error_kg = total_input - total_accounted
    if total_input > 1e-9:
        closure_pct = (total_accounted / total_input) * 100.0
    else:
        closure_pct = 100.0

    return MassBalanceSnapshot(
        co2_in_total_kg=co2_in_total_kg,
        co2_treated_out_total_kg=co2_treated_out_total_kg,
        co2_recovered_total_kg=co2_recovered_total_kg,
        co2_inventory_columns_kg=co2_inventory_columns_kg,
        co2_regen_loss_total_kg=co2_regen_loss_total_kg,
        mass_balance_error_kg=error_kg,
        mass_balance_closure_pct=closure_pct,
    )
