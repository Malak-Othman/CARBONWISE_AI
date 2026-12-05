import type { ScenarioComparisonResult } from "./api";

const resultUnits: Record<string, string> = {
  total_gas_mass_flow_kg_s: "kg/s",
  total_molar_flow_kmol_s: "kmol/s",
  total_gas_molar_flow_kmol_s: "kmol/s",
  component_fraction_sum: "fraction",
  component_mole_fraction_sum: "fraction",
  closure_absolute: "fraction",
  closure_tolerance: "fraction",
  capture_fraction: "fraction",
  co2_recovery_fraction: "fraction",
  co2_purity_fraction: "fraction",
  co2_purity_percent: "%",
  inlet_co2_mass_flow_kg_s: "kg CO2/s",
  inlet_co2_molar_flow_kmol_s: "kmol CO2/s",
  captured_co2_mass_flow_kg_s: "kg CO2/s",
  captured_co2_molar_flow_kmol_s: "kmol CO2/s",
  outlet_co2_mass_flow_kg_s: "kg CO2/s",
  outlet_co2_molar_flow_kmol_s: "kmol CO2/s",
  uncaptured_co2_mass_flow_kg_s: "kg CO2/s",
  co2_product_flow_kg_s: "kg CO2/s",
  co2_balance_closure_kg_s: "kg CO2/s",
  co2_balance_tolerance_kg_s: "kg CO2/s",
  co2_entering_kg_s: "kg CO2/s",
  co2_captured_kg_s: "kg CO2/s",
  co2_recovered_or_utilized_kg_s: "kg CO2/s",
  co2_permanently_stored_kg_s: "kg CO2/s",
  residual_direct_emissions_kg_co2_s: "kg CO2/s",
  indirect_emissions_kg_co2_s: "kg CO2/s",
  direct_process_emissions_kg_s: "kg CO2/s",
  indirect_electricity_emissions_kg_s: "kg CO2/s",
  thermal_utility_emissions_kg_s: "kg CO2/s",
  net_avoided_co2_kg_s: "kg CO2/s",
  energy_consumption_kwh_s: "kWh/s",
  annual_electricity_emissions_kg_co2: "kg CO2/year",
  net_avoided_co2_tonne_h: "tonne/h",
  specific_emissions_per_tonne_captured: "kg CO2/tonne CO2",
  specific_emissions_per_tonne_avoided: "kg CO2/tonne CO2",
  total_sensible_heat_duty_kw: "kW",
  captured_co2_tonne_h: "tonne/h",
  specific_energy_mj_per_tonne_co2: "MJ/tonne CO2",
  cycle_time_s: "s",
  preliminary_adsorbent_inventory_kg: "kg adsorbent",
  heat_transfer_area_m2: "m2",
  cross_section_area_m2: "m2",
  diameter_m: "m",
  bed_volume_m3: "m3",
  shaft_power_kw_preliminary: "kW",
  hydraulic_power_kw_preliminary: "kW",
  working_capacity_kg_co2_per_kg_adsorbent: "kg CO2/kg adsorbent",
  emission_factor_kg_co2_per_kwh: "kg CO2/kWh",
  discount_rate_fraction: "fraction",
  project_lifetime_years: "years",
  payback_years: "years",
};

const industrialCaseMetricDefinitions: Record<
  string,
  { label: string; unit: string }
> = {
  "co2.captured_mass_flow_kg_hour": {
    label: "Captured CO₂ mass flow",
    unit: "kg CO₂/h",
  },
  "co2.residual_mass_flow_kg_hour": {
    label: "Residual CO₂ mass flow",
    unit: "kg CO₂/h",
  },
  "co2.captured_annual_tonne_year": {
    label: "Annual captured CO₂",
    unit: "t CO₂/year",
  },
  "co2.residual_annual_tonne_year": {
    label: "Annual residual CO₂",
    unit: "t CO₂/year",
  },
  "adsorbent.calculated_adsorbent_inventory_tonne": {
    label: "Calculated adsorbent inventory",
    unit: "tonne adsorbent",
  },
  "energy.calculated_regeneration_duty_MWth": {
    label: "Calculated regeneration duty",
    unit: "MWth",
  },
  "energy.calculated_steam_flow_kg_hour": {
    label: "Calculated steam flow",
    unit: "kg steam/h",
  },
  "energy.calculated_steam_latent_duty_MWth": {
    label: "Calculated steam latent duty",
    unit: "MWth",
  },
  "energy.calculated_adsorbent_sensible_per_bed_GJ": {
    label: "Calculated sensible heat per bed",
    unit: "GJ/cycle/bed",
  },
  "energy.calculated_adsorbent_sensible_total_four_beds_GJ": {
    label: "Calculated sensible heat, four beds",
    unit: "GJ/cycle (four beds)",
  },
  "energy.calculated_annual_electricity_consumption_kWh": {
    label: "Calculated annual electricity consumption",
    unit: "kWh/year",
  },
  "energy.calculated_annual_thermal_energy_GJ": {
    label: "Calculated annual thermal energy",
    unit: "GJ/year",
  },
  "equipment.ergun_calculated_pressure_drop_kPa": {
    label: "Calculated Ergun pressure drop",
    unit: "kPa",
  },
  "economics.calculated_annual_electricity_cost_USD_year": {
    label: "Calculated annual electricity cost",
    unit: "USD/year",
  },
  "economics.calculated_annual_thermal_cost_USD_year": {
    label: "Calculated annual thermal cost",
    unit: "USD/year",
  },
  "economics.calculated_lcoc_USD_tCO2": {
    label: "Calculated levelized cost of capture",
    unit: "USD/t CO₂",
  },
  "carbon.annual_indirect_emissions_tonne_year": {
    label: "Annual indirect emissions",
    unit: "t CO₂/year",
  },
  "carbon.net_avoided_CO2_tonne_year": {
    label: "Annual net CO₂ avoided",
    unit: "t CO₂/year",
  },
  "carbon.calculated_electricity_only_net_avoided_fraction": {
    label: "Electricity-only net avoided fraction",
    unit: "fraction",
  },
};

export interface ScalarResult {
  key: string;
  label: string;
  value: string;
  unit: string;
}

export interface ScenarioComparisonMetric {
  id: string;
  calculationType: string;
  key: string;
  label: string;
  unit: string;
  values: Array<{
    scenarioId: string;
    scenarioName: string;
    value: number;
  }>;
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function extractIndustrialCaseResults(
  results: Record<string, unknown>,
): ScalarResult[] {
  const calculations = results.calculations;
  if (!isRecord(calculations)) return [];

  return Object.entries(industrialCaseMetricDefinitions).flatMap(
    ([path, definition]) => {
      let value: unknown = calculations;
      for (const segment of path.split(".")) {
        if (!isRecord(value)) return [];
        value = value[segment];
      }

      if (typeof value !== "string" && typeof value !== "number") return [];
      const numericValue = typeof value === "number" ? value : Number(value);
      if (!Number.isFinite(numericValue)) return [];

      return [{
        key: path,
        label: definition.label,
        value: String(value),
        unit: definition.unit,
      }];
    },
  );
}

export function getScenarioComparisonMetrics(
  comparison: ScenarioComparisonResult,
): ScenarioComparisonMetric[] {
  if (comparison.scenarios.length < 2) return [];

  return comparison.comparison.flatMap((row) => {
    if (row.compatibility !== "compatible") return [];
    const scenarioResults = comparison.scenarios.map((scenario) => ({
      scenario,
      result: row.scenarios[scenario.id],
    }));
    if (scenarioResults.some(({ result }) => result?.status !== "ready")) return [];

    const scalarResults = scenarioResults.map(({ scenario, result }) => ({
      scenario,
      scalars: result
        ? row.calculation_type === "industrial_case"
          ? extractIndustrialCaseResults(result.results)
          : extractScalarResults(result.results)
        : [],
    }));
    const firstScalars = scalarResults[0]?.scalars ?? [];
    return firstScalars.flatMap((scalar) => {
      if (scalar.unit === "Unit unavailable" || scalar.unit === "Currency unavailable") {
        return [];
      }
      const values = scalarResults.map(({ scenario, scalars }) => {
        const matching = scalars.find((item) => item.key === scalar.key);
        const value = matching ? Number(matching.value) : Number.NaN;
        return matching?.unit === scalar.unit && Number.isFinite(value)
          ? { scenarioId: scenario.id, scenarioName: scenario.name, value }
          : null;
      });
      if (values.some((value) => value === null)) return [];
      return [{
        id: `${row.calculation_type}:${scalar.key}`,
        calculationType: row.calculation_type,
        key: scalar.key,
        label: scalar.label,
        unit: scalar.unit,
        values: values.filter((value): value is NonNullable<typeof value> => value !== null),
      }];
    });
  });
}
