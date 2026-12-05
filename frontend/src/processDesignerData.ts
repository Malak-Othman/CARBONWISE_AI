import type {
  CalculationRun,
  GasStream,
  Material,
  ProcessConfiguration,
  ProcessScenario,
  ProcessSource,
} from "./api";
import { processTopologyFor } from "./processTopology.ts";

export interface ActiveProcessData {
  scenario: ProcessScenario | null;
  source: ProcessSource | null;
  gasStream: GasStream | null;
  configuration: ProcessConfiguration | null;
  material: Material | null;
  runs: CalculationRun[];
}

export function selectActiveProcessData({
  projectId,
  scenarioId,
  scenarios,
  sources,
  gasStreams,
  configurations,
  materials,
  runs,
}: {
  projectId: string | null;
  scenarioId: string | null;
  scenarios: ProcessScenario[];
  sources: ProcessSource[];
  gasStreams: GasStream[];
  configurations: ProcessConfiguration[];
  materials: Material[];
  runs: CalculationRun[];
}): ActiveProcessData {
  const scenario = projectId && scenarioId
    ? scenarios.find(
        (item) => item.id === scenarioId && item.project_id === projectId,
      ) ?? null
    : null;
  if (!projectId || !scenario) {
    return {
      scenario: null,
      source: null,
      gasStream: null,
      configuration: null,
      material: null,
      runs: [],
    };
  }

  return {
    scenario,
    source: sources.find(
      (item) => item.id === scenario.source_id && item.project_id === projectId,
    ) ?? null,
    gasStream: gasStreams.find(
      (item) => item.id === scenario.gas_stream_id && item.project_id === projectId,
    ) ?? null,
    configuration: configurations.find(
      (item) => item.id === scenario.configuration_id && item.project_id === projectId,
    ) ?? null,
    material: materials.find(
      (item) => item.id === scenario.material_id && item.project_id === projectId,
    ) ?? null,
    runs: runs.filter(
      (run) => run.project_id === projectId && run.scenario_id === scenario.id,
    ),
  };
}

function numericResult(run: CalculationRun | undefined, key: string): number | null {
  if (!run || run.status !== "ready") return null;
  const value = run.results[key];
  if (typeof value !== "number" && typeof value !== "string") return null;
  if (typeof value === "string" && !value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export interface ProcessDiagramModel {
  family: ReturnType<typeof processTopologyFor>["family"];
  equipmentLabel: string;
  equipmentBasis: string;
  inletFlow: string | null;
  operatingTemperature: string | null;
  operatingPressure: string | null;
  capturedCo2FlowKgPerSecond: number | null;
  treatedCo2FlowKgPerSecond: number | null;
  equipmentSizing: Record<string, unknown> | null;
}

function measurementText(
  measurement: { value: string | null; unit: string | null } | undefined,
): string | null {
  if (!measurement?.value?.trim()) return null;
  return `${measurement.value}${measurement.unit ? ` ${measurement.unit}` : ""}`;
}

export function buildProcessDiagramModel({
  scenario,
  gasStream,
  configuration,
  captureRun,
  equipmentRun,
}: {
  scenario: ProcessScenario;
  gasStream: GasStream | null;
  configuration: ProcessConfiguration | null;
  captureRun: CalculationRun | undefined;
  equipmentRun: CalculationRun | undefined;
}): ProcessDiagramModel {
  const family = processTopologyFor(scenario.technology_code).family;
  const calculatedEquipmentType =
    equipmentRun?.status === "ready" &&
    typeof equipmentRun.method.equipment_type === "string"
      ? equipmentRun.method.equipment_type.trim()
      : "";
  const configuredEquipmentType = configuration?.adsorber_type?.trim() ?? "";
  const familyLabel = {
    adsorption: "Adsorption capture unit",
    absorption: "Absorption capture unit",
    membrane: "Membrane separation unit",
    unspecified: "Capture process unit",
  }[family];
  const conditions = gasStream?.conditions;

  return {
    family,
    equipmentLabel: calculatedEquipmentType || configuredEquipmentType || familyLabel,
    equipmentBasis: calculatedEquipmentType
      ? "Equipment type from the ready sizing calculation"
      : configuredEquipmentType
        ? "Equipment type from the saved project configuration"
        : family === "unspecified"
          ? "Technology equipment type is not classified"
          : "Capture family inferred from the selected technology registry code",
    inletFlow: measurementText(conditions?.gas_flow_rate),
    operatingTemperature: measurementText(conditions?.operating_temperature),
    operatingPressure: measurementText(conditions?.total_pressure),
    capturedCo2FlowKgPerSecond: numericResult(
      captureRun,
      "captured_co2_mass_flow_kg_s",
    ),
    treatedCo2FlowKgPerSecond: numericResult(
      captureRun,
      "outlet_co2_mass_flow_kg_s",
    ),
    equipmentSizing:
      equipmentRun?.status === "ready" ? equipmentRun.results : null,
  };
}
