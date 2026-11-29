const resultUnits: Record<string, string> = {
  total_gas_mass_flow_kg_s: "kg/s",
  component_fraction_sum: "fraction",
  closure_absolute: "fraction",
  closure_tolerance: "fraction",
  capture_fraction: "fraction",
  inlet_co2_mass_flow_kg_s: "kg CO2/s",
  captured_co2_mass_flow_kg_s: "kg CO2/s",
  outlet_co2_mass_flow_kg_s: "kg CO2/s",
  co2_entering_kg_s: "kg CO2/s",
  co2_captured_kg_s: "kg CO2/s",
  co2_recovered_or_utilized_kg_s: "kg CO2/s",
  co2_permanently_stored_kg_s: "kg CO2/s",
  residual_direct_emissions_kg_co2_s: "kg CO2/s",
  indirect_emissions_kg_co2_s: "kg CO2/s",
  net_avoided_co2_kg_s: "kg CO2/s",
  energy_consumption_kwh_s: "kWh/s",
  emission_factor_kg_co2_per_kwh: "kg CO2/kWh",
  discount_rate_fraction: "fraction",
  project_lifetime_years: "years",
  payback_years: "years",
};

export interface ScalarResult {
  key: string;
  label: string;
  value: string;
  unit: string;
}

export function extractScalarResults(
  results: Record<string, unknown>,
  currency?: string,
): ScalarResult[] {
  const resultCurrency = currency
    ?? (typeof results.currency === "string" ? results.currency : undefined);
  return Object.entries(results)
    .filter(([, value]) => {
      if (typeof value !== "string" && typeof value !== "number") return false;
      return typeof value === "number"
        ? Number.isFinite(value)
        : value.trim() !== "" && Number.isFinite(Number(value));
    })
    .map(([key, value]) => ({
      key,
      label: key.replace(/_/g, " "),
      value: String(value),
      unit: key === "npv"
        ? resultCurrency || "Currency unavailable"
        : resultUnits[key] ?? "Unit unavailable",
    }));
}
