export interface ValveStates {
  inlet_flue: boolean;
  outlet_treated: boolean;
  regen_heating: boolean;
  co2_recovery: boolean;
  cooling_loop: boolean;
}

export interface ColumnSnapshot {
  name: string;
  mode: "Adsorption" | "Regeneration" | "Cooling" | "Standby";
  ready_for_adsorption: boolean;
  saturation_pct: number;
  mean_q_mmol_g: number;
  temperature_C: number;
  pressure_bar: number;
  co2_outlet_mol_pct: number;
  cout_cin_ratio: number;
  front_position_norm: number;
  breakthrough_reached: boolean;
  breakthrough_time_s: number | null;
  co2_adsorbed_cum_kg: number;
  co2_desorbed_cum_kg: number;
  co2_inventory_kg: number;
  axial_q_norm: number[];
  valves: ValveStates;
}

export interface SimulationHistory {
  time_s: number[];
  cout_cin: number[];
  inlet_co2_pct: number[];
  outlet_co2_pct: number[];
  col_a_q: number[];
  col_b_q: number[];
  col_a_sat: number[];
  col_b_sat: number[];
  col_a_mode: string[];
  col_b_mode: string[];
  total_captured_kg: number[];
  total_recovered_kg: number[];
}

export interface ProcessSnapshot {
  running: boolean;
  paused: boolean;
  sim_time_s: number;
  cycle_count: number;
  speed_multiplier: number;
  selected_mof_id: string;
  selected_mof_name: string;
  active_adsorption_column: "A" | "B";
  flue_flow_nm3_h: number;
  flue_co2_mol_pct: number;
  flue_n2_mol_pct: number;
  flue_h2o_mol_pct: number;
  flue_temp_C: number;
  flue_pressure_bar: number;
  pretreated_temp_C: number;
  pretreated_pressure_bar: number;
  pretreated_co2_mol_pct: number;
  pretreated_h2o_mol_pct: number;
  h2o_removed_kg_h: number;
  treated_gas_co2_mol_pct: number;
  capture_efficiency_pct: number;
  co2_captured_current_cycle_kg: number;
  co2_recovered_total_kg: number;
  co2_recovery_rate_kg_h: number;
  compressor_pressure_bar: number;
  storage_tank_fill_pct: number;
  mass_balance_closure_pct: number;
  warnings: string[];
  column_a: ColumnSnapshot;
  column_b: ColumnSnapshot;
  history: SimulationHistory;
}

export interface MofReferenceDetails {
  title?: string;
  authors?: string;
  year?: number | string;
  journal?: string;
  doi_url?: string;
  database?: string;
  parameters_obtained?: string;
  assumed_or_unavailable?: string;
}

export interface MOFProfileData {
  id: string;
  name: string;
  chemical_formula: string;
  data_type: string;
  source_doi: string;
  source_citation: string;
  measurement_temperature_K: number;
  pressure_range_bar: number[];
  q_max_mmol_g: number;
  b_bar_inv: number;
  langmuir_fit_r2: number | null;
  langmuir_fit_rmse: number | null;
  langmuir_provenance: string;
  bet_surface_area_m2_g: number | null;
  bet_status: string;
  pore_volume_cm3_g: number | null;
  pore_volume_status: string;
  pore_size_angstrom: number | null;
  pore_size_status: string;
  k_ldf_s_inv: number;
  delta_h_ads_kj_mol: number;
  max_regeneration_temp_K: number;
  recommended_regen_temp_K: number;
  engineering_provenance_warning: string;
  reference_details?: MofReferenceDetails;
}

export interface IsothermResponse {
  mof_id: string;
  mof_name: string;
  temp_C: number;
  ref_temp_K: number;
  p_op_bar: number;
  q_op_mmol_g: number;
  curve: { pressure_bar: number[]; uptake_mmol_g: number[] };
  curve_ref_298K?: { pressure_bar: number[]; uptake_mmol_g: number[] };
  experimental_pressures_bar?: number[];
  experimental_uptakes_mmol_g?: number[];
  fit_r2: number | null;
  fit_rmse: number | null;
  langmuir_provenance: string;
}

export interface SimConfigData {
  flow_rate_nm3_h: number;
  co2_mole_fraction: number;
  inlet_temp_C: number;
  inlet_pressure_bar: number;
  outlet_temp_C: number;
  bed_length_m: number;
  bed_diameter_m: number;
  adsorbent_mass_kg: number;
  regeneration_temp_C: number;
  regeneration_duration_s: number;
  saturation_switch_pct: number;
  breakthrough_threshold_ratio: number;
  speed_multiplier: number;
  selected_mof_id: string;
}

export interface SelectedEquipmentInfo {
  id: string;
  name: string;
  role: string;
}
