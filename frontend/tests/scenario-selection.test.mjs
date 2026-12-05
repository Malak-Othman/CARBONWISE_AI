import assert from "node:assert/strict";
import test from "node:test";
import { defaultComparisonScenarioIds } from "../src/scenarioSelection.ts";

function scenario(id, generated = false) {
  return {
    id,
    input_snapshot: generated ? { automatic_assessment: { eligibility: "conditionally_eligible" } } : {},
  };
}

test("comparison defaults to generated scenarios and caps selection at three", () => {
  const rows = [
    scenario("manual"),
    scenario("generated-a", true),
    scenario("generated-b", true),
    scenario("generated-c", true),
    scenario("generated-d", true),
  ];

  assert.deepEqual(defaultComparisonScenarioIds(rows, []), [
    "generated-a",
    "generated-b",
    "generated-c",
  ]);
});

test("existing valid selections take precedence over generated defaults", () => {
  const rows = [scenario("manual"), scenario("generated", true)];

  assert.deepEqual(defaultComparisonScenarioIds(rows, ["missing", "manual"]), ["manual"]);
});
