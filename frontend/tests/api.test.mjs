import assert from "node:assert/strict";
import { test } from "node:test";

import {
  ApiError,
  createMaterial,
  createMaterialFromDataset,
  createGasStreamFromDataset,
  createProcessScenario,
  createProcessSource,
  createProject,
  deleteMaterial,
  getCsrfToken,
  getModelAvailability,
  listMaterials,
  listIndustries,
  listProjects,
  listProcessScenarios,
  requestPrediction,
  updateMaterial,
} from "../src/api.ts";

test("API writes include credentials and a CSRF token", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ url: String(input), init });
    if (String(input).endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "test-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(
      JSON.stringify({
        id: "project-id",
        owner_id: "user-id",
        name: "Test project",
        description: "",
        status: "active",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      }),
      { status: 201, headers: { "content-type": "application/json" } },
    );
  };

  try {
    const project = await createProject("Test project", "");
    const write = calls.at(-1);
    assert.equal(project.id, "project-id");
    assert.equal(write.init.credentials, "include");
    assert.equal(new Headers(write.init.headers).get("X-CSRF-Token"), "test-csrf");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("API failures are surfaced instead of falling back to browser storage", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    return new Response(JSON.stringify({ detail: "Project not found." }), {
      status: 404,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    await assert.rejects(listProjects(), (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 404);
      assert.match(error.message, /Project not found/);
      return true;
    });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Material Lab API calls preserve explicit input and use authenticated owner-scoped routes", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  const material = {
    id: "material-id",
    project_id: "project-id",
    name: "Synthetic material",
    description: null,
    properties: [],
    source_reference: null,
    source_dataset_id: null,
    processed_dataset_id: null,
    source_row_number: null,
    source_filename: null,
    source_sha256: null,
    mapping_approved: false,
    mapping_approved_at: null,
    version: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    warnings: [],
  };
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "material-test-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/api/projects/project-id/materials") && init.method === "GET") {
      return new Response("[]", {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (
      url.endsWith("/api/projects/project-id/materials") ||
      url.endsWith("/api/processed-datasets/processed-id/materials")
    ) {
      return new Response(JSON.stringify(material), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/api/materials/material-id") && init.method === "PATCH") {
      return new Response(JSON.stringify({ ...material, version: 2 }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/api/materials/material-id") && init.method === "DELETE") {
      return new Response(null, { status: 204 });
    }
    return new Response(JSON.stringify({ detail: "Unexpected test request." }), {
      status: 500,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    await getCsrfToken();
    assert.deepEqual(await listMaterials("project-id"), []);
    assert.equal((await createMaterial("project-id", {
      name: "Synthetic material",
      description: null,
      properties: [],
      source_reference: null,
    })).id, "material-id");
    const imported = await createMaterialFromDataset("processed-id", {
      source_row_number: 2,
      material_name: "Synthetic mapped row",
      mapping_confirmed: true,
      description: null,
      source_reference: null,
    });
    assert.equal(imported.id, "material-id");
    assert.equal((await updateMaterial("material-id", { name: "Revised material" })).version, 2);
    await deleteMaterial("material-id");

    const mutationCalls = calls.filter((call) => call.init.method && call.init.method !== "GET");
    assert.equal(mutationCalls.length, 4);
    for (const call of mutationCalls) {
      assert.equal(call.init.credentials, "include");
      assert.equal(new Headers(call.init.headers).get("X-CSRF-Token"), "material-test-csrf");
    }
    const importCall = calls.find((call) => call.url.endsWith("/api/processed-datasets/processed-id/materials"));
    assert.equal(JSON.parse(importCall.init.body).mapping_confirmed, true);
    assert.equal(importCall.url, "http://localhost:8000/api/processed-datasets/processed-id/materials");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Material Lab exposes unavailable prediction responses instead of fake values", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input) => {
    const url = String(input);
    if (url.endsWith("/api/ml/availability")) {
      return new Response(JSON.stringify({
        available: false,
        status: "unavailable",
        reason: "Pending source verification and target definition.",
        model_id: null,
        model_version: null,
      }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(JSON.stringify({
      status: "unavailable",
      reason: "Pending source verification and target definition.",
    }), {
      status: 409,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    const availability = await getModelAvailability();
    assert.equal(availability.available, false);
    assert.match(availability.reason, /source verification/);
    await assert.rejects(requestPrediction({
      project_id: "project-id",
      model_id: null,
      feature_inputs: {},
      input_units: {},
    }), (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 409);
      assert.match(error.message, /target definition/);
      return true;
    });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Process Designer API preserves explicit project mappings and scenario inputs", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "process-test-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/api/process/industries")) {
      return new Response("[]", {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/api/process/projects/project-id/sources")) {
      return new Response(JSON.stringify({ id: "source-id" }), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/api/process/projects/project-id/gas-streams/from-dataset")) {
      return new Response(JSON.stringify({
        id: "gas-stream-id",
        source_sha256: "original-file-hash",
      }), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }
    if (
      url.endsWith("/api/process/projects/project-id/scenarios")
      && init.method === "POST"
    ) {
      return new Response(JSON.stringify({ id: "scenario-id" }), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response("[]", {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    await getCsrfToken();
    assert.deepEqual(await listIndustries(), []);
    assert.deepEqual(await listProcessScenarios("project-id"), []);
    const source = await createProcessSource("project-id", {
      industry_code: "steel",
      name: "Synthetic source",
      source_category: "Test-only category",
      location: null,
      operator: null,
      metadata_values: {},
      data_classification: "user_input",
      verification_status: "user_supplied",
      source_reference: null,
    });
    assert.equal(source.id, "source-id");
    const stream = await createGasStreamFromDataset("project-id", {
      industry_code: "steel",
      source_id: null,
      processed_dataset_id: "processed-id",
      source_row_number: 2,
      name: "Synthetic gas stream",
      composition_basis: "unknown",
      component_columns: { co2: 0 },
      component_units: { co2: "test-only unit" },
      component_unit_sources: { co2: "Synthetic API test mapping" },
      condition_columns: {},
      condition_units: {},
      condition_unit_sources: {},
      source_reference: null,
    });
    assert.equal(stream.source_sha256, "original-file-hash");
    const scenario = await createProcessScenario("project-id", {
      name: "Synthetic scenario",
      industry_code: "steel",
      source_id: "source-id",
      gas_stream_id: "gas-stream-id",
      literature_case_id: null,
      technology_code: "amine-impregnated-solid-adsorbents",
      configuration_id: null,
      material_id: null,
      operating_overrides: {},
      notes: null,
    });
    assert.equal(scenario.id, "scenario-id");

    const writes = calls.filter((call) => call.init.method && call.init.method !== "GET");
    assert.equal(writes.length, 3);
    for (const call of writes) {
      assert.equal(call.init.credentials, "include");
      assert.equal(new Headers(call.init.headers).get("X-CSRF-Token"), "process-test-csrf");
    }
    const importCall = calls.find((call) => call.url.endsWith("/gas-streams/from-dataset"));
    assert.equal(JSON.parse(importCall.init.body).component_columns.co2, 0);
    const scenarioCall = calls.find((call) => call.url.endsWith("/scenarios") && call.init.method === "POST");
    assert.equal(JSON.parse(scenarioCall.init.body).gas_stream_id, "gas-stream-id");
  } finally {
    globalThis.fetch = originalFetch;
  }
});
