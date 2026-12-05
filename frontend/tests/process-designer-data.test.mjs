import assert from "node:assert/strict";
import test from "node:test";
import {
  buildProcessDiagramModel,
  selectActiveProcessData,
} from "../src/processDesignerData.ts";

function scenario(id, projectId, streamId, configurationId, technologyCode = "solid-adsorption") {
  return {
    id,
    project_id: projectId,
    gas_stream_id: streamId,
    source_id: null,
    configuration_id: configurationId,
    material_id: null,
    technology_code: technologyCode,
  };
}

function stream(id, projectId, flow) {
  return {
    id,
    project_id: projectId,
    name: `Feed ${id}`,
    composition_basis: "dry",
    source_reference: "Workbook sheet 1",
    components: [],
    conditions: {
      gas_flow_rate: { value: flow, unit: "Nm3/h" },
      operating_temperature: { value: "140", unit: "°C" },
      total_pressure: { value: null, unit: "bar(a)" },
    },
  };
}

function run(id, projectId, scenarioId, calculationType, status, results, method = {}) {
  return {
    id,
    project_id: projectId,
    scenario_id: scenarioId,
    calculation_type: calculationType,
    status,
    results,
    method,
  };
}

test("active Process Designer data is isolated by project and scenario", () => {
  const scenarios = [
    scenario("scenario-a", "project-a", "stream-a", "config-a"),
    scenario("scenario-b", "project-a", "stream-b", "config-b", "membrane-technology"),
    scenario("scenario-other-project", "project-b", "stream-other", "config-other"),
  ];
  const streamA = stream("stream-a", "project-a", "100");
  const streamB = stream("stream-b", "project-a", "200");
  const otherStream = stream("stream-other", "project-b", "999");
  const runA = run("run-a", "project-a", "scenario-a", "co2_capture", "ready", {});
  const runB = run("run-b", "project-a", "scenario-b", "co2_capture", "ready", {});
  const foreignRun = run(
    "run-foreign",
    "project-b",
    "scenario-a",
    "co2_capture",
    "ready",
    {},
  );
  const base = {
    scenarios,
    sources: [],
    gasStreams: [streamA, streamB, otherStream],
    configurations: [
      { id: "config-a", project_id: "project-a" },
      { id: "config-b", project_id: "project-a" },
      { id: "config-other", project_id: "project-b" },
    ],
    materials: [],
    runs: [runA, runB, foreignRun],
  };

  const selectedA = selectActiveProcessData({
    ...base,
    projectId: "project-a",
    scenarioId: "scenario-a",
  });
  assert.equal(selectedA.gasStream.id, "stream-a");
  assert.equal(selectedA.configuration.id, "config-a");
  assert.deepEqual(selectedA.runs.map((item) => item.id), ["run-a"]);

  const selectedB = selectActiveProcessData({
    ...base,
    projectId: "project-a",
    scenarioId: "scenario-b",
  });
  assert.equal(selectedB.gasStream.id, "stream-b");
  assert.equal(selectedB.configuration.id, "config-b");
  assert.deepEqual(selectedB.runs.map((item) => item.id), ["run-b"]);

  const mismatched = selectActiveProcessData({
    ...base,
    projectId: "project-a",
    scenarioId: "scenario-other-project",
  });
  assert.equal(mismatched.scenario, null);
  assert.equal(mismatched.gasStream, null);
  assert.deepEqual(mismatched.runs, []);
});

test("PFD details use saved inputs and ready scenario calculations only", () => {
  const activeScenario = scenario(
    "scenario-a",
    "project-a",
    "stream-a",
    "config-a",
    "amine-impregnated-solid-adsorbents",
  );
  const activeStream = stream("stream-a", "project-a", "100");
  const captureRun = run(
    "capture",
    "project-a",
    "scenario-a",
    "co2_capture",
    "ready",
    {
      captured_co2_mass_flow_kg_s: 2.5,
      outlet_co2_mass_flow_kg_s: 0.4,
    },
  );
  const equipmentRun = run(
    "sizing",
    "project-a",
    "scenario-a",
    "equipment_sizing",
    "ready",
    { bed_volume_m3: 12 },
    { equipment_type: "Packed bed vessel" },
  );
  const model = buildProcessDiagramModel({
    scenario: activeScenario,
    gasStream: activeStream,
    configuration: { id: "config-a", name: "Configured bed", adsorber_type: "Fixed bed" },
    captureRun,
    equipmentRun,
  });

  assert.equal(model.family, "adsorption");
  assert.equal(model.equipmentLabel, "Packed bed vessel");
  assert.equal(model.inletFlow, "100 Nm3/h");
  assert.equal(model.operatingTemperature, "140 °C");
  assert.equal(model.operatingPressure, null);
  assert.equal(model.capturedCo2FlowKgPerSecond, 2.5);
  assert.equal(model.treatedCo2FlowKgPerSecond, 0.4);
  assert.deepEqual(model.equipmentSizing, { bed_volume_m3: 12 });
});

test("missing and unsupported process information stays unavailable", () => {
  const model = buildProcessDiagramModel({
    scenario: scenario("scenario-a", "project-a", null, null, "unclassified-technology"),
    gasStream: null,
    configuration: null,
    captureRun: run(
      "blocked-capture",
      "project-a",
      "scenario-a",
      "co2_capture",
      "blocked",
      { captured_co2_mass_flow_kg_s: 99 },
    ),
    equipmentRun: run(
      "blocked-sizing",
      "project-a",
      "scenario-a",
      "equipment_sizing",
      "blocked",
      { bed_volume_m3: 999 },
      { equipment_type: "Unverified unit" },
    ),
  });

  assert.equal(model.family, "unspecified");
  assert.equal(model.equipmentLabel, "Capture process unit");
  assert.equal(model.inletFlow, null);
  assert.equal(model.operatingTemperature, null);
  assert.equal(model.capturedCo2FlowKgPerSecond, null);
  assert.equal(model.treatedCo2FlowKgPerSecond, null);
  assert.equal(model.equipmentSizing, null);
});
