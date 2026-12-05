import assert from "node:assert/strict";
import { test } from "node:test";

import {
  ApiError,
  createMaterial,
  createMaterialFromDataset,
  addMaterialEvidence,
  assessMaterialSelection,
  createGasStreamFromDataset,
  createProcessScenario,
  createProcessSource,
  createProject,
  deleteProcessScenario,
  deleteMaterial,
  emailScenarioReport,
  exportScenarioReport,
  getCsrfToken,
  getCurrentUser,
  getModelAvailability,
  getMaterialSelectionAssessment,
  getProjectTechnologyScreening,
  runProjectTechnologyScreening,
  getProjectEngineeringBasis,
  generateProjectScenarios,
  getDataGapReport,
  getEngineeringDesignBasis,
  listScientificParameters,
  saveEngineeringDesignBasisVersion,
  importScientificParameters,
  listMaterials,
  listMaterialEvidence,
  listMaterialSelectionCandidates,
  listIndustries,
  listProjects,
  listProcessScenarios,
  listEngineeringCalculations,
  listEngineeringEquations,
  runEngineeringCalculation,
  compareProcessScenarios,
  compareIndependentEngineeringScenarios,
  requestPrediction,
  reviewMaterialEvidence,
  registerMaterialEvidenceSource,
  compareMaterialEvidence,
  registerAccount,
  loginAccount,
  logoutAccount,
  renameProcessScenario,
  saveProcessScenarioAnalysisInputs,
  selectScenarioMaterial,
  subscribeToSessionExpired,
  triggerBlobDownload,
  updateMaterial,
  getVisualizationSnapshot,
} from "../src/api.ts";

test("equation catalog API reads source-linked engineering equations", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ url: String(input), init });
    return new Response(JSON.stringify([
      { equation_id: "EQ-GAS-IDEAL-001", name: "Ideal gas law", sources: [] },
    ]), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const records = await listEngineeringEquations();
    assert.equal(records[0].equation_id, "EQ-GAS-IDEAL-001");
    assert.ok(calls[0].url.endsWith("/api/engineering-equations"));
    assert.equal(calls[0].init.credentials, "include");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("project engineering basis API is scoped to the requested project", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ url: String(input), init });
    return new Response(JSON.stringify({
      project_id: "project/id",
      revision: "basis-revision",
      datasets: [],
      observations: [],
      groups: [],
      scope_ambiguities: [],
      missing_reported: [],
      module_gaps: {},
      calculated: [],
      state_counts: {},
      warnings: [],
    }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const basis = await getProjectEngineeringBasis("project/id");
    assert.equal(basis.project_id, "project/id");
    assert.equal(basis.revision, "basis-revision");
    assert.ok(calls[0].url.endsWith("/api/projects/project%2Fid/engineering-basis"));
    assert.equal(calls[0].init.credentials, "include");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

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

test("blob downloads defer object URL revocation until after the click", () => {
  const originalDocument = globalThis.document;
  const originalCreateObjectURL = URL.createObjectURL;
  const originalRevokeObjectURL = URL.revokeObjectURL;
  const originalSetTimeout = globalThis.setTimeout;
  const scheduled = [];
  const revoked = [];
  const link = {
    href: "",
    download: "",
    clickCalled: false,
    removed: false,
    click() {
      this.clickCalled = true;
    },
    remove() {
      this.removed = true;
    },
  };
  URL.createObjectURL = () => "blob:scenario-report";
  URL.revokeObjectURL = (url) => revoked.push(url);
  globalThis.setTimeout = (callback, delay) => {
    scheduled.push({ callback, delay });
    return 1;
  };
  globalThis.document = {
    createElement: (tag) => {
      assert.equal(tag, "a");
      return link;
    },
    body: {
      appendChild: (element) => assert.equal(element, link),
    },
  };

  try {
    triggerBlobDownload(new Blob(["report"]), "scenario.pdf");
    assert.equal(link.href, "blob:scenario-report");
    assert.equal(link.download, "scenario.pdf");
    assert.equal(link.clickCalled, true);
    assert.equal(link.removed, true);
    assert.deepEqual(revoked, []);
    assert.equal(scheduled.length, 1);
    scheduled[0].callback();
    assert.deepEqual(revoked, ["blob:scenario-report"]);
  } finally {
    globalThis.document = originalDocument;
    URL.createObjectURL = originalCreateObjectURL;
    URL.revokeObjectURL = originalRevokeObjectURL;
    globalThis.setTimeout = originalSetTimeout;
  }
});

test("scenario report email uses the authenticated API and includes recipient and CSRF", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const call = { url: String(input), init };
    calls.push(call);
    if (call.url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "report-email-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(JSON.stringify({ message: "Reports sent." }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };
  try {
    const result = await emailScenarioReport(
      "project-id",
      "scenario-id",
      "delivered@resend.dev",
    );
    const write = calls.at(-1);
    assert.equal(result.message, "Reports sent.");
    assert.match(write.url, /\/api\/reports\/projects\/project-id\/scenarios\/scenario-id\/email$/);
    assert.equal(write.init.method, "POST");
    assert.equal(write.init.credentials, "include");
    assert.equal(new Headers(write.init.headers).get("X-CSRF-Token"), "report-email-csrf");
    assert.deepEqual(JSON.parse(write.init.body), {
      recipient_email: "delivered@resend.dev",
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

test("scenario material selection and evidence APIs use project-scoped routes and CSRF-protected writes", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "material-selection-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(
      JSON.stringify(url.endsWith("/evidence") ? [] : { accepted: true }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  };

  try {
    await listMaterialSelectionCandidates("project id", "scenario/id");
    await assessMaterialSelection("project id", "scenario/id");
    await getMaterialSelectionAssessment("project id", "scenario/id");
    await selectScenarioMaterial("project id", "scenario/id", "candidate/id", true);
    await listMaterialEvidence("project id", "material/id");
    await addMaterialEvidence("project id", "material/id", {
      property_name: "CO2 permeance",
      raw_value: "100",
      raw_unit: "GPU",
      normalized_value: 100,
      normalized_unit: "GPU",
      conditions: {},
      applicable_technology: "membrane",
      validity_range: {},
      evidence_category: "literature_estimate",
      source_title: "Test source",
      source_type: "peer_reviewed_paper",
      source_publisher: null,
      source_authors: null,
      source_doi: null,
      source_url: "https://example.test/source",
      source_location: null,
      data_classification: "literature_value",
      warnings: [],
    });
    await reviewMaterialEvidence(
      "project id",
      "material/id",
      "evidence/id",
      "ACCEPTED",
      "experimental_measurement",
      "Reviewed source and conditions.",
      {
        source_identifiable: "pass",
        material_identity_unambiguous: "pass",
        property_defined: "pass",
        units_and_basis_known: "pass",
        conditions_available: "pass",
        measurement_method_known: "pass",
        family_mode_applicable: "pass",
        validity_range_checked: "pass",
        uncertainty_limitations_recorded: "pass",
        contradictory_evidence_checked: "pass",
      },
    );

    assert.ok(calls.some(({ url }) =>
      url.endsWith("/api/projects/project%20id/scenarios/scenario%2Fid/material-selection/candidates"),
    ));
    assert.ok(calls.some(({ url }) =>
      url.endsWith("/api/projects/project%20id/materials/material%2Fid/evidence/evidence%2Fid/review"),
    ));
    const writes = calls.filter(({ init }) => init.method === "POST");
    assert.equal(writes.length, 4);
    for (const { init } of writes) {
      assert.equal(init.credentials, "include");
      assert.ok(new Headers(init.headers).get("X-CSRF-Token"));
    }
    const selection = writes.find(({ url }) => url.endsWith("/material-selection/select"));
    assert.deepEqual(JSON.parse(selection.init.body), {
      candidate_id: "candidate/id",
      acknowledge_unknown_constraints: true,
    });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Material evidence source and comparability APIs use stable project routes", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "material-evidence-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(JSON.stringify({ status: "INSUFFICIENT_EVIDENCE" }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    await registerMaterialEvidenceSource({
      source_title: "Test report",
      doi: "10.1000/test",
      source_type: "technical_report",
      document_access_status: "metadata_only",
    });
    await compareMaterialEvidence("project/id", "co2_permeance", ["evidence/1", "evidence/2"]);
    assert.ok(calls.some(({ url }) => url.endsWith("/api/materials/evidence-sources")));
    assert.ok(calls.some(({ url }) =>
      url.endsWith("/api/projects/project%2Fid/materials/evidence-comparability"),
    ));
    const comparison = calls.find(({ url }) => url.endsWith("/materials/evidence-comparability"));
    assert.deepEqual(JSON.parse(comparison.init.body), {
      property_key: "co2_permeance",
      evidence_ids: ["evidence/1", "evidence/2"],
    });
    for (const { init } of calls.filter(({ init }) => init.method === "POST")) {
      assert.equal(init.credentials, "include");
      assert.ok(new Headers(init.headers).get("X-CSRF-Token"));
    }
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

test("Engineering calculation API supports the Excel cement benchmark case", async () => {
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
    return new Response(JSON.stringify({
      id: "cement-benchmark-run-id",
      calculation_type: "industrial_case",
      status: "ready",
      calculation_version: "cement-benchmark-1.0",
      input_hash: "b".repeat(64),
      missing_inputs: [],
      warnings: [],
      results: { case_id: "EXCEL_CEMENT_BENCHMARK" },
    }), {
      status: 201,
      headers: { "content-type": "application/json" },
    });
  };
  try {
    const run = await runEngineeringCalculation(
      "project-id",
      "scenario-id",
      "industrial_case",
    );
    assert.equal(run.calculation_type, "industrial_case");
    assert.equal(run.results.case_id, "EXCEL_CEMENT_BENCHMARK");
    const write = calls.find((call) => call.init.method === "POST");
    assert.equal(new Headers(write.init.headers).get("X-CSRF-Token"), "engineering-test-csrf");
    assert.deepEqual(JSON.parse(write.init.body), {
      calculation_type: "industrial_case",
      analysis_inputs: {},
    });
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
      recommendation: {
        status: "unavailable",
        summary: "Insufficient evidence.",
        criteria: [],
        required_data: [],
      },
      limitations: ["No ranking is claimed."],
    }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    await getCsrfToken();
    const result = await compareProcessScenarios("project-id", ["scenario-a", "scenario-b"]);
    assert.deepEqual(result.ranking, []);
    assert.equal(result.recommendation.status, "unavailable");
    const write = calls.find((call) => call.init.method === "POST");
    assert.equal(write.input.endsWith("/api/process/projects/project-id/scenarios/compare"), true);
    assert.deepEqual(JSON.parse(write.init.body).scenario_ids, ["scenario-a", "scenario-b"]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("Independent engineering scenario comparison API uses the live comparison endpoint", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ input: String(input), init });
    const payload = String(input).includes("/api/auth/csrf")
      ? { csrf_token: "test-csrf" }
      : {
          comparison_type: "independent_engineering_scenarios",
          common_basis: { valid: true, invalid: [], warnings: [] },
          scenarios: [],
          best_by_metric: {},
          limitations: ["No universal winner."],
        };
    return new Response(JSON.stringify(payload), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };
  try {
    await getCsrfToken();
    const result = await compareIndependentEngineeringScenarios(
      "project-id",
      ["scenario-a", "scenario-b"],
    );
    assert.equal(result.comparison_type, "independent_engineering_scenarios");
    const write = calls.find((call) => call.init.method === "POST");
    assert.equal(
      write.input.endsWith(
        "/api/process/projects/project-id/scenarios/engineering-compare",
      ),
      true,
    );
    assert.deepEqual(
      JSON.parse(write.init.body).scenario_ids,
      ["scenario-a", "scenario-b"],
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("technology screening and generation APIs preserve active project context", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    const url = String(input);
    calls.push({ url, init });
    if (url.endsWith("/api/auth/csrf")) {
      return new Response(JSON.stringify({ csrf_token: "screening-csrf" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/technology-screening/run?scenario_id=scenario-id")) {
      return new Response(JSON.stringify({
        screening_run_id: "screening-run-id",
        basis_revision: "basis-revision",
        input_hash: "input-hash",
        stale: false,
        stale_reason: null,
        created_at: "2026-12-02T00:00:00Z",
        project_id: "project-id",
        scenario_id: "scenario-id",
        source: null,
        gas_stream: { id: "stream-id" },
        candidates: [],
        major_retrofit_alternatives: [],
        out_of_scope_alternatives: [],
        ranking: { status: "not_ranked", reason: "No comparable evidence.", method: null, criteria: [] },
        limitations: [],
        missing_information: [],
      }), { status: 200, headers: { "content-type": "application/json" } });
    }
    if (url.endsWith("/scenarios/generate")) {
      return new Response(JSON.stringify({
        project_id: "project-id",
        base_scenario_id: "scenario-id",
        created_count: 1,
        existing_count: 0,
        created: [],
        excluded: [],
        limitations: [],
      }), { status: 200, headers: { "content-type": "application/json" } });
    }
    return new Response(JSON.stringify({
      project_id: "project-id",
      scenario_id: "scenario-id",
      source: null,
      gas_stream: { id: "stream-id" },
      candidates: [],
      limitations: [],
      missing_information: [],
    }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const screening = await runProjectTechnologyScreening("project-id", "scenario-id");
    const persistedScreening = await getProjectTechnologyScreening("project-id", "scenario-id");
    const generated = await generateProjectScenarios("project-id", "scenario-id");
    assert.equal(screening.gas_stream.id, "stream-id");
    assert.equal(screening.screening_run_id, "screening-run-id");
    assert.equal(persistedScreening.gas_stream.id, "stream-id");
    assert.equal(generated.created_count, 1);
    const run = calls.find((call) => call.url.includes("/technology-screening/run"));
    assert.equal(run.url.endsWith("/technology-screening/run?scenario_id=scenario-id"), true);
    assert.equal(run.init.method, "POST");
    assert.ok(new Headers(run.init.headers).get("X-CSRF-Token"));
    const retrieval = calls.find((call) => call.url.endsWith("/technology-screening?scenario_id=scenario-id"));
    assert.equal(retrieval.init.method, "GET");
    const generation = calls.find((call) => call.url.endsWith("/scenarios/generate"));
    assert.deepEqual(JSON.parse(generation.init.body), { scenario_id: "scenario-id" });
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
    const analysisInputs = {
      flow_reference_temperature: { value: "0", unit: "°C" },
      flow_reference_pressure: { value: "1.01325", unit: "bar(a)" },
    };
    await saveProcessScenarioAnalysisInputs(
      "project-id",
      "scenario-id",
      "Synthetic scenario",
      analysisInputs,
    );

    const writes = calls.filter((call) => call.init.method && call.init.method !== "GET");
    assert.equal(writes.length, 4);
    for (const call of writes) {
      assert.equal(call.init.credentials, "include");
      assert.equal(new Headers(call.init.headers).get("X-CSRF-Token"), "process-test-csrf");
    }
    const importCall = calls.find((call) => call.url.endsWith("/gas-streams/from-dataset"));
    assert.equal(JSON.parse(importCall.init.body).component_columns.co2, 0);
    const scenarioCall = calls.find((call) => call.url.endsWith("/scenarios") && call.init.method === "POST");
    assert.equal(JSON.parse(scenarioCall.init.body).gas_stream_id, "gas-stream-id");
    const analysisCall = calls.find((call) => call.url.endsWith("/scenarios/scenario-id"));
    assert.equal(analysisCall.init.method, "PATCH");
    assert.deepEqual(JSON.parse(analysisCall.init.body).analysis_inputs, analysisInputs);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
