import assert from "node:assert/strict";
import test from "node:test";
import { getScenarioComparisonMetrics } from "../src/scientificData.ts";
import { processTopologyFor } from "../src/processTopology.ts";
import {
  getCumulativeCashFlowPoints,
  getPhase3ComparisonMetrics,
} from "../src/engineeringVisualizationData.ts";

function comparisonWith(scenarios, rows) {
  return {
    project: { id: "project-1", name: "Test project" },
    scenarios: scenarios.map(([id, name]) => ({
      id,
      name,
      industry_code: "cement",
      input_snapshot: {},
      validation_report: {},
    })),
    comparison: rows,
    incompatible: [],
    ranking: [],
    limitations: [],
  };
}

function calculationRow(
  scenarios,
  values,
  compatibility = "compatible",
  calculationType = "mass_balance",
) {
  return {
    calculation_type: calculationType,
    calculation_versions: ["1"],
    compatibility,
    scenarios: Object.fromEntries(scenarios.map(([id]) => [
      id,
      {
        status: "ready",
        results: values[id],
        missing_inputs: [],
        warnings: [],
        calculation_version: "1",
        run_id: `${id}-run`,
      },
    ])),
  };
}

test("scenario charts include only shared numeric results with a known common unit", () => {
  const scenarios = [["scenario-a", "Baseline"], ["scenario-b", "Alternative"]];
  const comparison = comparisonWith(scenarios, [
    calculationRow(scenarios, {
      "scenario-a": {
        captured_co2_mass_flow_kg_s: 2,
        unclassified_metric: 9,
      },
      "scenario-b": {
        captured_co2_mass_flow_kg_s: 3,
        unclassified_metric: 12,
      },
    }),
    calculationRow(scenarios, {
      "scenario-a": { captured_co2_mass_flow_kg_s: 2 },
      "scenario-b": { captured_co2_mass_flow_kg_s: 3 },
    }, "version_mismatch"),
  ]);

  assert.deepEqual(getScenarioComparisonMetrics(comparison), [
    {
      id: "mass_balance:captured_co2_mass_flow_kg_s",
      calculationType: "mass_balance",
      key: "captured_co2_mass_flow_kg_s",
      label: "captured co2 mass flow kg s",
      unit: "kg CO2/s",
      values: [
        { scenarioId: "scenario-a", scenarioName: "Baseline", value: 2 },
        { scenarioId: "scenario-b", scenarioName: "Alternative", value: 3 },
      ],
    },
  ]);
});

test("Cement Benchmark comparison charts explicitly unit-mapped persisted outputs", () => {
  const scenarios = [["scenario-a", "Baseline"], ["scenario-b", "Alternative"]];
  const comparison = comparisonWith(scenarios, [
    calculationRow(scenarios, {
      "scenario-a": {
        calculations: {
          co2: {
            captured_mass_flow_kg_hour: 111375,
            captured_annual_tonne_year: 891000,
          },
          economics: { calculated_lcoc_USD_tCO2: 48.7 },
        },
      },
      "scenario-b": {
        calculations: {
          co2: {
            captured_mass_flow_kg_hour: 100000,
            captured_annual_tonne_year: 800000,
          },
          economics: { calculated_lcoc_USD_tCO2: 52.1 },
        },
      },
    }, "compatible", "industrial_case"),
  ]);

  assert.deepEqual(getScenarioComparisonMetrics(comparison), [
    {
      id: "industrial_case:co2.captured_mass_flow_kg_hour",
      calculationType: "industrial_case",
      key: "co2.captured_mass_flow_kg_hour",
      label: "Captured CO₂ mass flow",
      unit: "kg CO₂/h",
      values: [
        { scenarioId: "scenario-a", scenarioName: "Baseline", value: 111375 },
        { scenarioId: "scenario-b", scenarioName: "Alternative", value: 100000 },
      ],
    },
    {
      id: "industrial_case:co2.captured_annual_tonne_year",
      calculationType: "industrial_case",
      key: "co2.captured_annual_tonne_year",
      label: "Annual captured CO₂",
      unit: "t CO₂/year",
      values: [
        { scenarioId: "scenario-a", scenarioName: "Baseline", value: 891000 },
        { scenarioId: "scenario-b", scenarioName: "Alternative", value: 800000 },
      ],
    },
    {
      id: "industrial_case:economics.calculated_lcoc_USD_tCO2",
      calculationType: "industrial_case",
      key: "economics.calculated_lcoc_USD_tCO2",
      label: "Calculated levelized cost of capture",
      unit: "USD/t CO₂",
      values: [
        { scenarioId: "scenario-a", scenarioName: "Baseline", value: 48.7 },
        { scenarioId: "scenario-b", scenarioName: "Alternative", value: 52.1 },
      ],
    },
  ]);
});

test("Cement Benchmark comparison omits metrics missing from a selected run", () => {
  const scenarios = [["scenario-a", "Baseline"], ["scenario-b", "Alternative"]];
  const comparison = comparisonWith(scenarios, [
    calculationRow(scenarios, {
      "scenario-a": {
        calculations: {
          co2: { captured_mass_flow_kg_hour: 111375 },
          economics: { calculated_lcoc_USD_tCO2: 48.7 },
        },
      },
      "scenario-b": {
        calculations: {
          co2: { captured_mass_flow_kg_hour: 100000 },
        },
      },
    }, "compatible", "industrial_case"),
  ]);

  assert.deepEqual(
    getScenarioComparisonMetrics(comparison).map((metric) => metric.key),
    ["co2.captured_mass_flow_kg_hour"],
  );
});

test("scenario charts omit metrics when currencies differ", () => {
  const scenarios = [["scenario-a", "Baseline"], ["scenario-b", "Alternative"]];
  const comparison = comparisonWith(scenarios, [
    calculationRow(scenarios, {
      "scenario-a": { npv: 100, currency: "USD" },
      "scenario-b": { npv: 125, currency: "EUR" },
    }),
  ]);

  assert.deepEqual(getScenarioComparisonMetrics(comparison), []);
});

test("3D process topology displays only equipment for the selected technology family", () => {
  const adsorption = processTopologyFor("amine-impregnated-solid-adsorbents");
  assert.equal(adsorption.family, "adsorption");
  assert.deepEqual(adsorption.equipment.map((item) => item.label), [
    "Gas pretreatment",
    "Adsorber",
    "Regenerator",
    "Heat exchanger",
  ]);

  const absorption = processTopologyFor("post-combustion-solvent-absorption");
  assert.equal(absorption.family, "absorption");
  assert.ok(absorption.equipment.some((item) => item.label === "Absorber"));
  assert.ok(!absorption.equipment.some((item) => item.label === "Adsorber"));

  const membrane = processTopologyFor("polymeric-membrane");
  assert.equal(membrane.family, "membrane");
  assert.deepEqual(membrane.equipment.map((item) => item.label), [
    "Gas pretreatment",
    "Membrane module",
  ]);
});

test("unclassified technology does not show adsorption or absorption equipment", () => {
  const topology = processTopologyFor("proprietary-capture-process");

  assert.equal(topology.family, "unspecified");
  assert.deepEqual(topology.equipment.map((item) => item.label), ["Capture unit"]);
});

test("Phase 3 charts include ready results with shared units and currency", () => {
  const comparison = {
    scenarios: [
      {
        scenario_id: "scenario-a",
        name: "Baseline",
        energy: { status: "ready", results: { electricity_kwh_per_hour: 12 } },
        tea: { status: "ready", results: { cost_per_tonne_captured: 80, currency: "USD" } },
        carbon: { status: "blocked", results: { net_avoided_co2_kg_s: 4 } },
      },
      {
        scenario_id: "scenario-b",
        name: "Alternative",
        energy: { status: "ready", results: { electricity_kwh_per_hour: 15 } },
        tea: { status: "ready", results: { cost_per_tonne_captured: 92, currency: "USD" } },
        carbon: { status: "ready", results: { net_avoided_co2_kg_s: 6 } },
      },
    ],
  };

  assert.deepEqual(getPhase3ComparisonMetrics(comparison), [
    {
      id: "energy:electricity_kwh_per_hour",
      domain: "energy",
      key: "electricity_kwh_per_hour",
      label: "Electricity",
      unit: "kWh/h",
      values: [
        { scenarioId: "scenario-a", scenarioName: "Baseline", value: 12 },
        { scenarioId: "scenario-b", scenarioName: "Alternative", value: 15 },
      ],
    },
    {
      id: "tea:cost_per_tonne_captured",
      domain: "tea",
      key: "cost_per_tonne_captured",
      label: "Cost per tonne captured",
      unit: "USD/t CO₂",
      values: [
        { scenarioId: "scenario-a", scenarioName: "Baseline", value: 80 },
        { scenarioId: "scenario-b", scenarioName: "Alternative", value: 92 },
      ],
    },
  ]);
});

test("Phase 3 comparisons omit metrics with blocked or incompatible results", () => {
  const comparison = {
    scenarios: [
      {
        scenario_id: "scenario-a",
        name: "Baseline",
        energy: { status: "ready", results: { electricity_kwh_per_hour: 12 } },
        tea: { status: "ready", results: { cost_per_tonne_captured: 80, currency: "USD" } },
        carbon: { status: "ready", results: { net_avoided_co2_kg_s: 4 } },
      },
      {
        scenario_id: "scenario-b",
        name: "Alternative",
        energy: { status: "ready", results: { electricity_kwh_per_hour: null } },
        tea: { status: "ready", results: { cost_per_tonne_captured: 92, currency: "EUR" } },
        carbon: { status: "blocked", results: { net_avoided_co2_kg_s: 6 } },
      },
    ],
  };

  assert.deepEqual(getPhase3ComparisonMetrics(comparison), []);
});

test("cumulative cash flow uses only explicit currency-matched TEA inputs", () => {
  const run = {
    status: "ready",
    input_snapshot: {
      tea: {
        plant_lifetime_years: 4,
        annual_net_cash_flow: { value: 30, currency: "USD" },
      },
    },
    results: { total_installed_capex: 100, currency: "USD" },
  };

  assert.deepEqual(getCumulativeCashFlowPoints(run), [
    { year: 0, value: -100, currency: "USD" },
    { year: 1, value: -70, currency: "USD" },
    { year: 2, value: -40, currency: "USD" },
    { year: 3, value: -10, currency: "USD" },
    { year: 4, value: 20, currency: "USD" },
  ]);
  assert.deepEqual(
    getCumulativeCashFlowPoints({
      ...run,
      input_snapshot: {
        tea: {
          plant_lifetime_years: 4.5,
          annual_net_cash_flow: { value: 30, currency: "EUR" },
        },
      },
    }),
    [],
  );
});
