"""1D Dynamic Fixed-Bed Adsorption Column Model (Finite-Volume + LDF Kinetics).

Assumptions & Simplifications:
- 1D plug-flow axial discretization (no radial gradients, no axial dispersion term beyond
  numerical Peclet dispersion of the N-cell finite-volume scheme).
- Isothermal during adsorption at the pretreated gas inlet temperature (heat of adsorption
  thermal wave is not coupled into the adsorption energy balance in this prototype).
- Ideal gas law for converting between partial pressure P_CO2 [bar] and molar concentration C [mol/m3].
- Single-component CO2 adsorption (N2 and residual H2O are treated as inert carrier gases).
"""

from dataclasses import dataclass
import math
import numpy as np

from backend.app.mof_simulator.config.default_parameters import BedConfig, R_GAS_J_MOL_K
from backend.app.mof_simulator.config.mof_profiles import MOFProfile
from backend.app.mof_simulator.models.langmuir import langmuir_uptake_at_T
from backend.app.mof_simulator.models.adsorption_kinetics import ldf_step
from backend.app.mof_simulator.models.mass_balance import mol_to_kg_co2


@dataclass
class FixedBedStepResult:
    """Outputs from one dynamic fixed-bed adsorption time step."""
    co2_in_mol: float
    co2_out_mol: float
    co2_adsorbed_mol: float
    cout_cin_ratio: float
    c_out_mol_m3: float
    mean_q_mmol_g: float
    saturation_pct: float
    front_position_norm: float
    superficial_velocity_m_s: float
    interstitial_velocity_m_s: float


class FixedBedColumnModel:
    """1D Finite-Volume Fixed-Bed Adsorption Model for a single MOF column."""

    def __init__(self, bed_cfg: BedConfig):
        self.bed_cfg = bed_cfg
        self.n_nodes = bed_cfg.n_axial_nodes
        self.c_gas = np.zeros(self.n_nodes, dtype=float)  # [mol/m3]
        self.q_solid = np.zeros(self.n_nodes, dtype=float)  # [mol/kg == mmol/g]

    def reset(self) -> None:
        self.c_gas.fill(0.0)
        self.q_solid.fill(0.0)

    @property
    def cross_sectional_area_m2(self) -> float:
        r = self.bed_cfg.bed_diameter_m / 2.0
        return math.pi * r * r

    @property
    def cell_length_m(self) -> float:
        return self.bed_cfg.bed_length_m / self.n_nodes

    @property
    def cell_gas_volume_m3(self) -> float:
        return self.cross_sectional_area_m2 * self.cell_length_m * self.bed_cfg.bed_porosity

    @property
    def cell_adsorbent_mass_kg(self) -> float:
        return self.bed_cfg.adsorbent_mass_kg / self.n_nodes

    def total_co2_inventory_mol(self) -> float:
        """Total CO2 moles currently inside the column (adsorbed + interstitial gas)."""
        n_ads = float(np.sum(self.q_solid) * self.cell_adsorbent_mass_kg)
        n_gas = float(np.sum(self.c_gas) * self.cell_gas_volume_m3)
        return n_ads + n_gas

    def total_co2_inventory_kg(self) -> float:
        return mol_to_kg_co2(self.total_co2_inventory_mol())

    def step_adsorption(
        self,
        dt_s: float,
        total_gas_mol_s: float,
        co2_in_mol_frac: float,
        pressure_bar: float,
        temp_K: float,
        mof: MOFProfile,
    ) -> FixedBedStepResult:
        """Advance the fixed-bed adsorption column by dt_s with CFL-safe substepping."""
        if dt_s <= 0:
            raise ValueError("dt_s must be positive.")

        pressure_pa = pressure_bar * 1e5
        # Total molar concentration of gas C_total = P / (R * T) [mol/m3]
        c_total_mol_m3 = pressure_pa / (R_GAS_J_MOL_K * temp_K)
        c_in_mol_m3 = c_total_mol_m3 * co2_in_mol_frac

        # Actual volumetric flow rate Q_act [m3/s] = F_total / C_total
        q_vol_m3_s = total_gas_mol_s / max(c_total_mol_m3, 1e-9)
        u_sup = q_vol_m3_s / self.cross_sectional_area_m2
        v_int = u_sup / self.bed_cfg.bed_porosity

        dz = self.cell_length_m
        v_gas_cell = self.cell_gas_volume_m3
        m_cell = self.cell_adsorbent_mass_kg

        # CFL condition: v_int * dt_sub / dz <= 0.45
        courant_max = 0.45
        n_substeps = max(1, int(math.ceil((v_int * dt_s) / (courant_max * dz))))
        dt_sub = dt_s / n_substeps

        co2_in_total_mol = 0.0
        co2_out_total_mol = 0.0
        inv_before = self.total_co2_inventory_mol()

        for _ in range(n_substeps):
            c_prev = self.c_gas.copy()
            # Gas advection (upwind finite volume)
            flux_in_0 = q_vol_m3_s * c_in_mol_m3 * dt_sub  # [mol]
            co2_in_total_mol += flux_in_0

            for i in range(self.n_nodes):
                c_up = c_in_mol_m3 if i == 0 else c_prev[i - 1]
                flux_in = q_vol_m3_s * c_up * dt_sub
                flux_out = q_vol_m3_s * c_prev[i] * dt_sub
                if i == self.n_nodes - 1:
                    co2_out_total_mol += flux_out

                # Moles in cell after advection
                n_gas_avail = max(0.0, c_prev[i] * v_gas_cell + flux_in - flux_out)

                # Local CO2 partial pressure [bar]
                p_co2_cell = (n_gas_avail / max(v_gas_cell, 1e-12)) * R_GAS_J_MOL_K * temp_K / 1e5
                q_eq = langmuir_uptake_at_T(
                    pressure_bar=max(0.0, p_co2_cell),
                    temp_K=temp_K,
                    q_max_mmol_g=mof.q_max_mmol_g,
                    b_ref_bar_inv=mof.b_bar_inv,
                    t_ref_K=mof.measurement_temperature_K,
                    delta_h_ads_kj_mol=mof.delta_h_ads_kj_mol,
                )

                q_target = ldf_step(
                    q_current=self.q_solid[i],
                    q_eq=q_eq,
                    k_ldf_s_inv=mof.k_ldf_s_inv,
                    dt_s=dt_sub,
                    q_max=mof.q_max_mmol_g,
                )
                dq = q_target - self.q_solid[i]
                dn_ads = dq * m_cell

                # Conserve mass: cannot adsorb more CO2 than available in gas cell
                if dn_ads > n_gas_avail:
                    dn_ads = n_gas_avail
                    q_target = self.q_solid[i] + (dn_ads / m_cell)
                elif dn_ads < -self.q_solid[i] * m_cell:
                    dn_ads = -self.q_solid[i] * m_cell
                    q_target = 0.0

                self.q_solid[i] = q_target
                self.c_gas[i] = max(0.0, (n_gas_avail - dn_ads) / v_gas_cell)

        inv_after = self.total_co2_inventory_mol()
        co2_adsorbed_mol = inv_after - inv_before

        c_out = float(self.c_gas[-1])
        cout_cin = float(c_out / c_in_mol_m3) if c_in_mol_m3 > 1e-12 else 0.0
        cout_cin = float(max(0.0, min(1.5, cout_cin)))

        mean_q = float(np.mean(self.q_solid))

        # Operating equilibrium capacity q*(P_CO2_in, T_in)
        q_eq_inlet = langmuir_uptake_at_T(
            pressure_bar=pressure_bar * co2_in_mol_frac,
            temp_K=temp_K,
            q_max_mmol_g=mof.q_max_mmol_g,
            b_ref_bar_inv=mof.b_bar_inv,
            t_ref_K=mof.measurement_temperature_K,
            delta_h_ads_kj_mol=mof.delta_h_ads_kj_mol,
        )
        # Bed saturation relative to operating equilibrium capacity (100% = equilibrated with feed)
        sat_pct = float(max(0.0, min(100.0, (mean_q / max(q_eq_inlet, 1e-9)) * 100.0)))

        # Normalized adsorption front position (where q >= 50% of inlet-equilibrium q)
        half_q = 0.5 * max(q_eq_inlet, 1e-6)
        loaded_nodes = int(np.sum(self.q_solid >= half_q))
        front_pos = float(loaded_nodes / self.n_nodes)

        return FixedBedStepResult(
            co2_in_mol=co2_in_total_mol,
            co2_out_mol=co2_out_total_mol,
            co2_adsorbed_mol=co2_adsorbed_mol,
            cout_cin_ratio=cout_cin,
            c_out_mol_m3=c_out,
            mean_q_mmol_g=mean_q,
            saturation_pct=sat_pct,
            front_position_norm=front_pos,
            superficial_velocity_m_s=u_sup,
            interstitial_velocity_m_s=v_int,
        )
