export type Phase3ComparisonDomain = "energy" | "tea" | "carbon";

export interface Phase3ComparisonMetric {
  id: string;
  domain: Phase3ComparisonDomain;
  key: string;
  label: string;
  unit: string;
  values: Array<{
    scenarioId: string;
    scenarioName: string;
    value: number;
  }>;
}

export interface CumulativeCashFlowPoint {
  year: number;
  value: number;
  currency: string;
}

interface MetricDefinition {
  domain: Phase3ComparisonDomain;
  key: string;
  label: string;
  unit: string | ((results: Record<string, unknown>) => string | null);
}

const phase3MetricDefinitions: MetricDefinition[] = [
  { domain: "energy", key: "electricity_kwh_per_hour", label: "Electricity", unit: "kWh/h" },
  { domain: "energy", key: "thermal_mj_per_hour", label: "Thermal energy", unit: "MJ/h" },
  { domain: "energy", key: "heating_duty_kw", label: "Heating duty", unit: "kW" },
  { domain: "energy", key: "cooling_duty_kw", label: "Cooling duty", unit: "kW" },
  { domain: "energy", key: "specific_electricity_kwh_per_tonne_captured", label: "Specific electricity", unit: "kWh/t CO₂" },
  { domain: "energy", key: "specific_thermal_mj_per_tonne_captured", label: "Specific thermal energy", unit: "MJ/t CO₂" },
  { domain: "energy", key: "annual_electricity_kwh", label: "Annual electricity", unit: "kWh/year" },
  { domain: "energy", key: "annual_thermal_mj", label: "Annual thermal energy", unit: "MJ/year" },
  { domain: "energy", key: "annual_electricity_emissions_kg_co2", label: "Annual electricity emissions", unit: "kg CO₂/year" },
  { domain: "energy", key: "captured_co2_tonne_h", label: "CO₂ captured", unit: "tonne/h" },
  { domain: "tea", key: "total_installed_capex", label: "Installed CAPEX", unit: (results) => currencyUnit(results, "") },
  { domain: "tea", key: "annualized_capex", label: "Annualized CAPEX", unit: (results) => currencyUnit(results, "/year") },
  { domain: "tea", key: "annual_opex", label: "Annual OPEX", unit: (results) => currencyUnit(results, "/year") },
  { domain: "tea", key: "total_annualized_cost", label: "Total annualized cost", unit: (results) => currencyUnit(results, "/year") },
  { domain: "tea", key: "cost_per_tonne_captured", label: "Cost per tonne captured", unit: (results) => currencyUnit(results, "/t CO₂") },
  { domain: "tea", key: "cost_per_tonne_avoided", label: "Cost per tonne avoided", unit: (results) => currencyUnit(results, "/t CO₂") },
  { domain: "tea", key: "npv", label: "Net present value", unit: (results) => currencyUnit(results, "") },
  { domain: "tea", key: "payback_years", label: "Payback", unit: "years" },
  { domain: "tea", key: "irr_fraction", label: "IRR", unit: "fraction" },
  { domain: "tea", key: "roi_fraction", label: "ROI", unit: "fraction" },
  { domain: "carbon", key: "co2_entering_kg_s", label: "CO₂ entering", unit: "kg CO₂/s" },
  { domain: "carbon", key: "co2_captured_kg_s", label: "CO₂ captured", unit: "kg CO₂/s" },
  { domain: "carbon", key: "co2_recovered_or_utilized_kg_s", label: "CO₂ recovered or utilized", unit: "kg CO₂/s" },
  { domain: "carbon", key: "co2_residual_kg_s", label: "Residual CO₂", unit: "kg CO₂/s" },
  { domain: "carbon", key: "direct_process_emissions_kg_s", label: "Direct process emissions", unit: "kg CO₂/s" },
  { domain: "carbon", key: "indirect_electricity_emissions_kg_s", label: "Electricity emissions", unit: "kg CO₂/s" },
  { domain: "carbon", key: "thermal_utility_emissions_kg_s", label: "Thermal utility emissions", unit: "kg CO₂/s" },
  { domain: "carbon", key: "other_attributable_emissions_kg_s", label: "Other attributable emissions", unit: "kg CO₂/s" },
  { domain: "carbon", key: "net_avoided_co2_kg_s", label: "Net CO₂ avoided", unit: "kg CO₂/s" },
  { domain: "carbon", key: "emissions_kg_s", label: "Attributable emissions", unit: "kg CO₂/s" },
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function finiteNumber(value: unknown): number | null {
  if (typeof value !== "number" && typeof value !== "string") return null;
  if (typeof value === "string" && !value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function currencyUnit(results: Record<string, unknown>, suffix: string): string | null {
  return typeof results.currency === "string" && results.currency.trim()
    ? `${results.currency.trim()}${suffix}`
    : null;
}

export function getCumulativeCashFlowPoints(run: {
  status: string;
  input_snapshot: Record<string, unknown>;
  results: Record<string, unknown>;
}): CumulativeCashFlowPoint[] {
  if (run.status !== "ready") return [];
  const tea = isRecord(run.input_snapshot.tea) ? run.input_snapshot.tea : {};
  const cashFlowInput = isRecord(tea.annual_net_cash_flow) ? tea.annual_net_cash_flow : {};
  const currency = typeof run.results.currency === "string" && run.results.currency.trim()
    ? run.results.currency.trim()
    : null;
  const cashFlowCurrency = typeof cashFlowInput.currency === "string"
    ? cashFlowInput.currency.trim()
    : null;
  const capex = finiteNumber(run.results.total_installed_capex);
  const annualCashFlow = finiteNumber(cashFlowInput.value);
  const lifetime = finiteNumber(tea.plant_lifetime_years);
  if (
    !currency ||
    cashFlowCurrency !== currency ||
    capex === null ||
    annualCashFlow === null ||
    lifetime === null ||
    !Number.isSafeInteger(lifetime) ||
    lifetime <= 0
  ) {
    return [];
  }

  const years = [...new Set([
    0,
    1,
    Math.round(lifetime / 4),
    Math.round(lifetime / 2),
    Math.round((lifetime * 3) / 4),
    lifetime,
  ])].filter((year) => year >= 0 && year <= lifetime).sort((left, right) => left - right);
  return years.map((year) => ({
    year,
    value: -capex + annualCashFlow * year,
    currency,
  }));
}

export function getPhase3ComparisonMetrics(
  comparison: Record<string, unknown>,
): Phase3ComparisonMetric[] {
  const scenarioRows = Array.isArray(comparison.scenarios)
    ? comparison.scenarios.filter(isRecord)
    : [];
  if (scenarioRows.length < 2) return [];

  return phase3MetricDefinitions.flatMap((definition) => {
    const values: Phase3ComparisonMetric["values"] = [];
    let sharedUnit: string | null = null;

    for (const scenario of scenarioRows) {
      const run = scenario[definition.domain];
      if (!isRecord(run) || run.status !== "ready" || !isRecord(run.results)) return [];
      const value = finiteNumber(run.results[definition.key]);
      const unit = typeof definition.unit === "function"
        ? definition.unit(run.results)
        : definition.unit;
      if (
        value === null ||
        !unit ||
        (sharedUnit !== null && unit !== sharedUnit) ||
        typeof scenario.scenario_id !== "string" ||
        typeof scenario.name !== "string"
      ) {
        return [];
      }
      sharedUnit = unit;
      values.push({
        scenarioId: scenario.scenario_id,
        scenarioName: scenario.name,
        value,
      });
    }

    return sharedUnit
      ? [{
          id: `${definition.domain}:${definition.key}`,
          domain: definition.domain,
          key: definition.key,
          label: definition.label,
          unit: sharedUnit,
          values,
        }]
      : [];
  });
}
