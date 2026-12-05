import assert from "node:assert/strict";
import { test } from "node:test";

import { listEngineeringReferenceRecords } from "../src/api.ts";

test("engineering reference queries preserve filters and raw workbook rows", async () => {
  const originalFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init = {}) => {
    calls.push({ url: String(input), init });
    return new Response(
      JSON.stringify({
        items: [{
          id: "reference-id",
          source_filename: "Energy_Utility_References-v3-full.xlsx",
          workbook_sha256: "a".repeat(64),
          reference_domain: "energy",
          worksheet_name: "Steam",
          source_row_number: 2,
          column_names: ["Parameter", "Value", "Unit"],
          raw_values: ["Saturated steam", 2675.5, "kJ/kg"],
          is_current: true,
          review_status: "unreviewed",
          created_at: "2026-01-01T00:00:00Z",
        }],
        total: 1,
        offset: 0,
        limit: 25,
      }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  };

  try {
    const result = await listEngineeringReferenceRecords({
      reference_domain: "energy",
      source_filename: "Energy_Utility_References-v3-full.xlsx",
      worksheet_name: "Steam",
      search: "saturated steam",
      offset: 1,
      limit: 25,
    });
    const requestUrl = new URL(calls[0].url, "http://localhost");
    assert.equal(requestUrl.pathname, "/api/reference-library/records");
    assert.equal(requestUrl.searchParams.get("reference_domain"), "energy");
    assert.equal(
      requestUrl.searchParams.get("source_filename"),
      "Energy_Utility_References-v3-full.xlsx",
    );
    assert.equal(requestUrl.searchParams.get("worksheet_name"), "Steam");
    assert.equal(requestUrl.searchParams.get("search"), "saturated steam");
    assert.equal(requestUrl.searchParams.get("offset"), "1");
    assert.equal(requestUrl.searchParams.get("limit"), "25");
    assert.deepEqual(result.items[0].raw_values, [
      "Saturated steam",
      2675.5,
      "kJ/kg",
    ]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
