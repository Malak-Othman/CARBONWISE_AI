import type { ProcessScenario } from "./api";

export function defaultComparisonScenarioIds(
  scenarios: ProcessScenario[],
  selectedIds: string[],
  limit = 3,
): string[] {
  const retained = selectedIds
    .filter((id) => scenarios.some((scenario) => scenario.id === id))
    .slice(0, limit);
  if (retained.length > 0) return retained;

  return scenarios
    .filter((scenario) => {
      const assessment = scenario.input_snapshot.automatic_assessment;
      return typeof assessment === "object" && assessment !== null;
    })
    .slice(0, limit)
    .map((scenario) => scenario.id);
}
