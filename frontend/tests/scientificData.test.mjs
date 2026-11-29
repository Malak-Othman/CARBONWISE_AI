import assert from "node:assert/strict";
import test from "node:test";
import { extractScalarResults } from "../src/scientificData.ts";

test("keeps persisted outputs separate and uses only explicitly mapped units", () => {
  const rows = extractScalarResults({
    captured_co2_mass_flow_kg_s: "0.125",
    capture_fraction: "0.5",
    custom_value: "7.25",
    net_avoided_co2_kg_s: "0.01",
    total_gas_mass_flow_kg_s: 2,
  });

  assert.deepEqual(rows, [
    {
      key: "captured_co2_mass_flow_kg_s",
      label: "captured co2 mass flow kg s",
      value: "0.125",
      unit: "kg CO2/s",
    },
    {
      key: "capture_fraction",
      label: "capture fraction",
      value: "0.5",
      unit: "fraction",
    },
    {
      key: "custom_value",
      label: "custom value",
      value: "7.25",
      unit: "Unit unavailable",
    },
    {
      key: "net_avoided_co2_kg_s",
      label: "net avoided co2 kg s",
      value: "0.01",
      unit: "kg CO2/s",
    },
    {
      key: "total_gas_mass_flow_kg_s",
      label: "total gas mass flow kg s",
      value: "2",
      unit: "kg/s",
    },
  ]);
});

test("excludes non-scalar and non-finite calculation result values", () => {
  const rows = extractScalarResults({
    currency: "USD",
    npv: "1250.00",
    payback_years: "Infinity",
    is_complete: true,
    nested: { value: 3 },
    absent: null,
    blank: " ",
  });

  assert.deepEqual(rows, [
    {
      key: "npv",
      label: "npv",
      value: "1250.00",
      unit: "USD",
    },
  ]);
});
