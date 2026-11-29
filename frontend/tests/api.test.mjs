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
  deleteProcessScenario,
  deleteMaterial,
  exportScenarioReport,
  getCsrfToken,
  getCurrentUser,
  getModelAvailability,
  getDataGapReport,
  getEngineeringDesignBasis,
  listScientificParameters,
  saveEngineeringDesignBasisVersion,
  importScientificParameters,
  listMaterials,
  listIndustries,
  listProjects,
  listProcessScenarios,
  listEngineeringCalculations,
  runEngineeringCalculation,
  compareProcessScenarios,
  requestPrediction,
  registerAccount,
  loginAccount,
  logoutAccount,
  renameProcessScenario,
  subscribeToSessionExpired,
  updateMaterial,
  getVisualizationSnapshot,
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

    test("scientific foundation APIs preserve project scope and CSRF on versioned writes", async () => {
      const originalFetch = globalThis.fetch;
      const calls = [];
      globalThis.fetch = async (input, init = {}) => {
        const call = { url: String(input), init };
        calls.push(call);
        if (call.url.endsWith("/api/auth/csrf")) {
          return new Response(JSON.stringify({ csrf_token: "foundation-csrf" }), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        if (call.url.endsWith("/scientific-parameters")) {
          return new Response("[]", {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        if (call.url.endsWith("/engineering-design-basis")) {
          return new Response(JSON.stringify({ catalog: [], latest: null, versions: [] }), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        if (call.url.endsWith("/data-gaps")) {
          return new Response(JSON.stringify({
            project_id: "project-id",
            design_basis_version: null,
            total_gaps: 0,
            gaps: [],
          }), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        if (call.url.endsWith("/engineering-design-basis/versions")) {
          return new Response(JSON.stringify({
            id: "basis-id",
            project_id: "project-id",
            version: 1,
            sections: {},
            missing_required_count: 0,
            created_by_user_id: "user-id",
            created_at: "2026-01-01T00:00:00Z",
          }), {
            status: 201,
            headers: { "content-type": "application/json" },
          });
        }
        if (call.url.endsWith("/scientific-parameters/import")) {
          return new Response(JSON.stringify({ imported_count: 0, parameter_records: [] }), {
            status: 201,
            headers: { "content-type": "application/json" },
          });
        }
        throw new Error("Unexpected scientific-foundation route");
      };

      try {
        assert.deepEqual(await listScientificParameters("project-id"), []);
        assert.equal((await getEngineeringDesignBasis("project-id")).latest, null);
        assert.equal((await getDataGapReport("project-id")).project_id, "project-id");
        const version = await saveEngineeringDesignBasisVersion("project-id", {
          base_version: null,
          sections: {},
        });
        assert.equal(version.version, 1);
        const imported = await importScientificParameters(
          "project-id",
          "adsorption_experiment",
          "header-only",
        );
        assert.equal(imported.imported_count, 0);

        const write = calls.find((call) =>
          call.url.endsWith("/engineering-design-basis/versions"),
        );
        assert.equal(write.init.method, "POST");
        assert.equal(write.init.credentials, "include");
        assert.ok(new Headers(write.init.headers).get("X-CSRF-Token"));
        assert.deepEqual(JSON.parse(write.init.body), {
          base_version: null,
          sections: {},
        });
      } finally {
        globalThis.fetch = originalFetch;
      }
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

test("CSRF, registration, login and session persistence share credentials and rotate CSRF tokens", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  const user = {
    id: "user-id",
    email: "person@example.com",
    status: "active",
    is_scientific_reviewer: false,
  };
  globalThis.fetch = async (input, init = {}) => {
    const call = { url: String(input), init };
    calls.push(call);
    if (call.url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "initial-csrf" }), {
        status: 200,
        headers: {
          "content-type": "application/json",
          "set-cookie": "carbonwise_csrf=<redacted>; HttpOnly; SameSite=Lax",
        },
      });
    }
    if (call.url.endsWith("/api/auth/register")) {
      return new Response(JSON.stringify(user), {
        status: 201,
        headers: { "content-type": "application/json" },
      });
    }
    if (call.url.endsWith("/api/auth/login")) {
      return new Response(
        JSON.stringify({ user, csrf_token: "rotated-csrf" }),
        { status: 200, headers: { "content-type": "application/json" } },
      );
    }
    if (call.url.endsWith("/api/auth/me")) {
      return new Response(JSON.stringify(user), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (call.url.endsWith("/api/auth/logout")) {
      return new Response(null, { status: 204 });
    }
    throw new Error("Unexpected API route");
  };

  try {
    assert.equal(await getCsrfToken(), "initial-csrf");
    await registerAccount("person@example.com", "test-password-not-logged");
    await loginAccount("person@example.com", "test-password-not-logged");
    assert.equal((await getCurrentUser()).id, "user-id");
    await logoutAccount();

    const csrfCall = calls.find((call) => call.url.endsWith("/csrf"));
    const registerCall = calls.find((call) => call.url.endsWith("/register"));
    const loginCall = calls.find((call) => call.url.endsWith("/login"));
    const logoutCall = calls.find((call) => call.url.endsWith("/logout"));
    assert.equal(csrfCall.init.credentials, "include");
    assert.equal(registerCall.init.method, "POST");
    assert.equal(registerCall.init.credentials, "include");
    assert.equal(
      new Headers(registerCall.init.headers).get("X-CSRF-Token"),
      "initial-csrf",
    );
    assert.deepEqual(JSON.parse(registerCall.init.body), {
      email: "person@example.com",
      password: "test-password-not-logged",
    });
    assert.equal(loginCall.init.credentials, "include");
    assert.equal(
      new Headers(loginCall.init.headers).get("X-CSRF-Token"),
      "initial-csrf",
    );
    assert.equal(logoutCall.init.credentials, "include");
    assert.equal(
      new Headers(logoutCall.init.headers).get("X-CSRF-Token"),
      "rotated-csrf",
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("authentication HTTP errors retain status and never resemble network failures", async () => {
  const originalFetch = globalThis.fetch;
  const cases = [
    [401, "Email or password is incorrect."],
    [403, "A valid CSRF token is required."],
    [422, "Invalid account input."],
    [500, "Internal Server Error"],
  ];

  try {
    for (const [status, detail] of cases) {
      globalThis.fetch = async (input) => {
        if (String(input).endsWith("/api/auth/csrf")) {
          return new Response(JSON.stringify({ csrf_token: "status-csrf" }), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
        }
        return new Response(JSON.stringify({ detail }), {
          status,
          headers: { "content-type": "application/json" },
        });
      };
      await getCsrfToken();
      await assert.rejects(loginAccount("person@example.com", "not-logged"), (error) => {
        assert.ok(error instanceof ApiError);
        assert.equal(error.status, status);
        assert.equal(error.kind, "http");
        if (status === 500) {
          assert.match(error.message, /internal server error/i);
          assert.doesNotMatch(error.message, /Internal Server Error/);
        } else {
          assert.equal(error.message, detail);
        }
        return true;
      });
    }

    globalThis.fetch = async () => {
      throw new TypeError("fetch failed");
    };
    await assert.rejects(loginAccount("person@example.com", "not-logged"), (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, null);
      assert.equal(error.kind, "network");
      assert.match(error.message, /Could not connect/);
      return true;
    });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("422 validation diagnostics omit submitted values", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input) => {
    if (String(input).endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "validation-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(
      JSON.stringify({
        detail: [
          {
            loc: ["body", "password"],
            msg: "String should have at least 12 characters",
            input: "short-secret-value",
          },
        ],
      }),
      { status: 422, headers: { "content-type": "application/json" } },
    );
  };

  try {
    await getCsrfToken();
    await assert.rejects(
      loginAccount("person@example.com", "short-secret-value"),
      (error) => {
        assert.ok(error instanceof ApiError);
        assert.equal(error.status, 422);
        assert.match(error.message, /password: String should have at least 12 characters/);
        assert.doesNotMatch(error.message, /short-secret-value/);
        return true;
      },
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("scenario API preserves descriptive metadata and uses the existing authenticated routes", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  const scenario = {
    id: "scenario-id",
    project_id: "project-id",
    industry_code: "other_custom",
    source_id: null,
    gas_stream_id: null,
    literature_case_id: null,
    technology_code: "technology-id",
    configuration_id: null,
    material_id: null,
    name: "Scenario draft",
    status: "draft",
    input_snapshot: { notes: "Description" },
    validation_report: {
      completeness: "incomplete",
      missing_inputs: ["source"],
      warnings: [],
      scientific_verification: "not_assessed",
    },
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ url: String(input), init });
    if (init.method === "DELETE") return new Response(null, { status: 204 });
    return new Response(JSON.stringify(scenario), {
      status: init.method === "POST" ? 201 : 200,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    await createProcessScenario("project-id", {
      name: "Scenario draft",
      industry_code: "other_custom",
      source_id: null,
      gas_stream_id: null,
      literature_case_id: null,
      technology_code: "technology-id",
      configuration_id: null,
      material_id: null,
      operating_overrides: {},
      notes: "Description",
    });
    await renameProcessScenario(
      "project-id",
      "scenario-id",
      "Scenario draft",
      "Revised description",
    );
    await deleteProcessScenario("project-id", "scenario-id");
    const deleteCall = calls.at(-1);
    assert.equal(calls[0].init.credentials, "include");
    assert.equal(calls[0].init.method, "POST");
    assert.equal(JSON.parse(calls[0].init.body).source_id, null);
    assert.deepEqual(JSON.parse(calls[0].init.body).operating_overrides, {});
    assert.equal(calls[1].init.credentials, "include");
    assert.deepEqual(JSON.parse(calls[1].init.body), {
      name: "Scenario draft",
      notes: "Revised description",
    });
    assert.equal(deleteCall.init.method, "DELETE");
    assert.equal(deleteCall.init.credentials, "include");
    assert.match(deleteCall.url, /\/api\/process\/projects\/project-id\/scenarios\/scenario-id$/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("a protected scenario 401 reports session expiry while retaining cookie credentials", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  let expiredCount = 0;
  const unsubscribe = subscribeToSessionExpired(() => {
    expiredCount += 1;
  });
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ url: String(input), init });
    return new Response(JSON.stringify({ detail: "Authentication is required." }), {
      status: 401,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    await assert.rejects(listProcessScenarios("project-id"), (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 401);
      assert.equal(error.message, "Authentication is required.");
      return true;
    });
    assert.equal(calls[0].init.credentials, "include");
    assert.match(calls[0].url, /\/api\/process\/projects\/project-id\/scenarios$/);
    assert.equal(expiredCount, 1);
  } finally {
    unsubscribe();
    globalThis.fetch = originalFetch;
  }
});

test("scenario report downloads use the shared API origin and cookie credentials", async () => {
  const originalFetch = globalThis.fetch;
  let call;
  globalThis.fetch = async (input, init = {}) => {
    call = { url: String(input), init };
    return new Response("report contents", {
      status: 200,
      headers: { "content-disposition": 'attachment; filename="scenario.pdf"' },
    });
  };
  try {
    const report = await exportScenarioReport("project-id", "scenario-id", "pdf");
    assert.equal(report.filename, "scenario.pdf");
    assert.equal(await report.blob.text(), "report contents");
    assert.equal(call.init.credentials, "include");
    assert.match(call.url, /^http:\/\/localhost:8000\/api\/reports\//);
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

test("Engineering calculation API preserves scenario ownership and calculation type", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "engineering-test-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (init.method === "POST") {
      return new Response(JSON.stringify({
        id: "run-id",
        calculation_type: "mass_balance",
        status: "ready",
        calculation_version: "mass-energy-foundation-1.0",
        input_hash: "a".repeat(64),
        missing_inputs: [],
      }), {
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
    const run = await runEngineeringCalculation(
      "project-id",
      "scenario-id",
      "economics",
      { economics: { project_lifetime_years: "5" } },
    );
    assert.equal(run.id, "run-id");
    assert.equal(run.status, "ready");
    assert.deepEqual(await listEngineeringCalculations("project-id", "scenario-id"), []);
    const write = calls.find((call) => call.init.method === "POST");
    assert.equal(write.url.endsWith("/scenarios/scenario-id/calculations"), true);
    assert.equal(new Headers(write.init.headers).get("X-CSRF-Token"), "engineering-test-csrf");
    assert.equal(JSON.parse(write.init.body).calculation_type, "economics");
    assert.equal(
      JSON.parse(write.init.body).analysis_inputs.economics.project_lifetime_years,
      "5",
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Scenario comparison API preserves scenario IDs and no ranking", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ input: String(input), init });
    if (String(input).endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "comparison-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(JSON.stringify({
      project: { id: "project-id", name: "Test project" },
      scenarios: [],
      comparison: [],
      incompatible: [],
      ranking: [],
      limitations: ["No ranking is claimed."],
    }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    await getCsrfToken();
    const result = await compareProcessScenarios("project-id", ["scenario-a", "scenario-b"]);
    assert.deepEqual(result.ranking, []);
    const write = calls.find((call) => call.init.method === "POST");
    assert.equal(write.input.endsWith("/api/process/projects/project-id/scenarios/compare"), true);
    assert.deepEqual(JSON.parse(write.init.body).scenario_ids, ["scenario-a", "scenario-b"]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Visualization snapshot API preserves project and scenario context", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    return new Response(JSON.stringify({
      project_id: "project-id",
      scenario: { id: "scenario-id", name: "Test scenario", industry_code: "cement", input_snapshot: {}, validation_report: {} },
      engineering: [],
      adsorbents: [],
      optimization: [],
      uncertainty: [],
      tea: [],
      carbon: [],
      ml: { approvals: [], training_runs: [] },
    }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const snapshot = await getVisualizationSnapshot("project-id", "scenario-id");
    assert.equal(snapshot.project_id, "project-id");
    assert.equal(snapshot.scenario.id, "scenario-id");
    assert.deepEqual(snapshot.engineering, []);
    assert.equal(calls[0].url.endsWith("/api/visualization/projects/project-id/scenarios/scenario-id"), true);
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
