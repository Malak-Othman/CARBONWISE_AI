import { Fragment, useEffect, useMemo, useState, type KeyboardEvent } from "react";
import type {
  CalculationRun,
  CaptureTechnology,
  GasStream,
  MP3CarbonRun,
  MP3EnergyRun,
  MP3SensitivityRun,
  MP3TEARun,
  ProcessConfiguration,
  ProcessScenario,
  ScenarioComparisonResult,
} from "./api";
import EngineeringBarChart from "./EngineeringBarChart";
import { getScenarioComparisonMetrics } from "./scientificData";
import { processTopologyFor } from "./processTopology";
import { buildProcessDiagramModel } from "./processDesignerData";
import { ScientificStatus } from "./ScientificVisualization";
import {
  getCumulativeCashFlowPoints,
  getPhase3ComparisonMetrics,
} from "./engineeringVisualizationData";

type Phase3Run =
  | MP3CarbonRun
  | MP3EnergyRun
  | MP3TEARun
  | MP3SensitivityRun;

interface NumericField {
  key: string;
  label: string;
  value: number;
  unit: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function numericValue(value: unknown): number | null {
  if (typeof value !== "number" && typeof value !== "string") return null;
  if (typeof value === "string" && !value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function displayNumber(value: number): string {
  return value.toLocaleString(undefined, { maximumSignificantDigits: 6 });
}

function latestRun(
  runs: CalculationRun[],
  calculationType: CalculationRun["calculation_type"],
): CalculationRun | undefined {
  return runs
    .filter((run) => run.calculation_type === calculationType)
    .sort((left, right) => Date.parse(right.created_at) - Date.parse(left.created_at))[0];
}

function metricFields(
  results: Record<string, unknown>,
  definitions: Array<{ key: string; label: string; unit: string }>,
): NumericField[] {
  return definitions.flatMap(({ key, label, unit }) => {
    const value = numericValue(results[key]);
    return value === null ? [] : [{ key, label, value, unit }];
  });
}

function ResultStatus({
  run,
  emptyLabel,
}: {
  run: { status: "ready" | "blocked"; missing_inputs: string[]; warnings: string[] } | undefined;
  emptyLabel: string;
}) {
  if (!run) return <p className="module-visual-unavailable">{emptyLabel}</p>;
  return (
    <div className="module-visual-run-status">
      <ScientificStatus
        status={run.status === "ready" ? "Engineering calculation" : "Requires data"}
        label={run.status === "ready" ? "Persisted calculation · ready" : "Persisted calculation · blocked"}
      />
      {run.missing_inputs.length > 0 && <p>Missing inputs: {run.missing_inputs.join(", ")}</p>}
      {run.warnings.length > 0 && <p>{run.warnings.join(" ")}</p>}
    </div>
  );
}

function UnitCharts({
  title,
  fields,
  empty,
}: {
  title: string;
  fields: NumericField[];
  empty: string;
}) {
  const groups = new Map<string, NumericField[]>();
  fields.forEach((field) => {
    groups.set(field.unit, [...(groups.get(field.unit) ?? []), field]);
  });
  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>{title}</h3>
        <span>Persisted values · units kept separate</span>
      </div>
      {groups.size === 0 ? (
        <p className="module-visual-unavailable">{empty}</p>
      ) : [...groups].map(([unit, rows]) => (
        <EngineeringBarChart
          key={unit}
          description={title}
          unit={unit}
          data={rows.map((row) => ({ id: row.key, label: row.label, value: row.value }))}
        />
      ))}
    </article>
  );
}

function measurementText(value: unknown): string {
  if (!isRecord(value)) return "Not recorded";
  const actual = value.value;
  if (
    (typeof actual !== "number" && typeof actual !== "string") ||
    (typeof actual === "string" && !actual.trim())
  ) {
    return "Not recorded";
  }
  const unit = typeof value.unit === "string" && value.unit.trim()
    ? ` ${value.unit.trim()}`
    : "";
  return `${actual}${unit}`;
}

function measurementProvenance(value: unknown): string {
  if (!isRecord(value)) return "Unavailable";
  const parts = [
    typeof value.data_classification === "string" ? value.data_classification : null,
    typeof value.verification_status === "string" ? value.verification_status : null,
    typeof value.source_reference === "string" && value.source_reference
      ? value.source_reference
      : null,
  ].filter((part): part is string => Boolean(part));
  return parts.join(" · ") || "Source not recorded";
}

function ProcessFlowDiagram({
  scenario,
  gasStream,
  configuration,
  captureRun,
  equipmentRun,
  technologyName,
  topology,
}: {
  scenario: ProcessScenario;
  gasStream: GasStream | null;
  configuration: ProcessConfiguration | null;
  captureRun: CalculationRun | undefined;
  equipmentRun: CalculationRun | undefined;
  technologyName: string | null;
  topology: ReturnType<typeof processTopologyFor>;
}) {
  const [selectedItem, setSelectedItem] = useState("feed");
  const model = buildProcessDiagramModel({
    scenario,
    gasStream,
    configuration,
    captureRun,
    equipmentRun,
  });
  const selected = ["feed", "capture-unit", "capture-side", "treated-gas"].includes(selectedItem)
    ? selectedItem
    : "feed";
  const flowLabel = (value: number | null) =>
    value === null ? "Unavailable" : `${displayNumber(value)} kg CO₂/s`;
  const equipmentSizingRows = model.equipmentSizing
    ? Object.entries(model.equipmentSizing).flatMap(([key, value]) => {
        const unit = equipmentOutputUnits[key];
        const number = numericValue(value);
        return number === null || !unit
          ? []
          : [{ label: key.replace(/_/g, " "), value: `${displayNumber(number)} ${unit}` }];
      })
    : [];
  const onNodeKeyDown = (
    event: KeyboardEvent<SVGGElement>,
    item: string,
  ) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      setSelectedItem(item);
    }
  };

  return (
    <article className="module-visual-card module-visual-card--pfd">
      <div className="module-visual-card__heading">
        <div>
          <h3>Project process flow diagram</h3>
          <span>{scenario.name} · {technologyName ?? scenario.technology_code}</span>
        </div>
        <ScientificStatus
          status="Illustrative"
          label="Scenario-linked schematic · not a validated mechanical design"
        />
      </div>
      <div className="module-pfd__scroll">
        <svg
          className="module-pfd__diagram"
          viewBox="0 0 980 330"
          role="group"
          aria-label={`Process flow for ${scenario.name}`}
        >
          <defs>
            <marker id={`pfd-arrow-${scenario.id}`} markerWidth="9" markerHeight="8" refX="8" refY="4" orient="auto">
              <path d="M0,0 L9,4 L0,8 Z" />
            </marker>
          </defs>
          <path className="module-pfd__pipe" d="M210 164 H352" markerEnd={`url(#pfd-arrow-${scenario.id})`} />
          <path className="module-pfd__pipe" d="M532 164 H625 V87 H680" markerEnd={`url(#pfd-arrow-${scenario.id})`} />
          <path className="module-pfd__pipe module-pfd__pipe--capture" d="M532 164 H625 V247 H680" markerEnd={`url(#pfd-arrow-${scenario.id})`} />
          <text className="module-pfd__line-label" x="244" y="150">Feed gas</text>
          <text className="module-pfd__line-label" x="560" y="74">Treated-gas outlet</text>
          <text className="module-pfd__line-label" x="554" y="278">Capture-side outlet</text>
          <g
            className={`module-pfd__item${selected === "feed" ? " is-selected" : ""}`}
            role="button"
            tabIndex={0}
            aria-label={`Inspect feed stream ${gasStream?.name ?? "not selected"}`}
            aria-pressed={selected === "feed"}
            onClick={() => setSelectedItem("feed")}
            onKeyDown={(event) => onNodeKeyDown(event, "feed")}
          >
            <rect x="40" y="125" width="170" height="78" rx="10" />
            <text x="125" y="156" textAnchor="middle">{gasStream?.name ?? "Feed stream not selected"}</text>
            <text className="module-pfd__sub-label" x="125" y="180" textAnchor="middle">
              {model.inletFlow ?? "Flow not recorded"}
            </text>
          </g>
          <g
            className={`module-pfd__item module-pfd__item--equipment${selected === "capture-unit" ? " is-selected" : ""}`}
            role="button"
            tabIndex={0}
            aria-label={`Inspect ${model.equipmentLabel}`}
            aria-pressed={selected === "capture-unit"}
            onClick={() => setSelectedItem("capture-unit")}
            onKeyDown={(event) => onNodeKeyDown(event, "capture-unit")}
          >
            {topology.family === "membrane" ? (
              <>
                <rect x="352" y="111" width="180" height="106" rx="12" />
                <path className="module-pfd__equipment-detail" d="M375 130 H510 M375 145 H510 M375 160 H510 M375 175 H510 M375 190 H510" />
              </>
            ) : topology.family === "unspecified" ? (
              <rect x="352" y="111" width="180" height="106" rx="12" />
            ) : (
              <>
                <path d="M386 119 Q442 99 498 119 V207 Q442 227 386 207 Z" />
                <ellipse cx="442" cy="119" rx="56" ry="12" />
                <path className="module-pfd__equipment-detail" d="M395 147 H489 M395 174 H489" />
              </>
            )}
            <text x="442" y="162" textAnchor="middle">{model.equipmentLabel}</text>
            <text className="module-pfd__sub-label" x="442" y="187" textAnchor="middle">Primary capture unit</text>
          </g>
          <g
            className={`module-pfd__item module-pfd__item--outlet${selected === "treated-gas" ? " is-selected" : ""}`}
            role="button"
            tabIndex={0}
            aria-label="Inspect treated-gas outlet stream"
            aria-pressed={selected === "treated-gas"}
            onClick={() => setSelectedItem("treated-gas")}
            onKeyDown={(event) => onNodeKeyDown(event, "treated-gas")}
          >
            <rect x="680" y="51" width="250" height="72" rx="10" />
            <text x="805" y="82" textAnchor="middle">Treated-gas outlet</text>
            <text className="module-pfd__sub-label" x="805" y="105" textAnchor="middle">
              CO₂ {flowLabel(model.treatedCo2FlowKgPerSecond)}
            </text>
          </g>
          <g
            className={`module-pfd__item module-pfd__item--outlet module-pfd__item--capture${selected === "capture-side" ? " is-selected" : ""}`}
            role="button"
            tabIndex={0}
            aria-label="Inspect capture-side outlet stream"
            aria-pressed={selected === "capture-side"}
            onClick={() => setSelectedItem("capture-side")}
            onKeyDown={(event) => onNodeKeyDown(event, "capture-side")}
          >
            <rect x="680" y="211" width="250" height="72" rx="10" />
            <text x="805" y="242" textAnchor="middle">
              {topology.family === "membrane" ? "CO₂-rich side" : "Capture-side outlet"}
            </text>
            <text className="module-pfd__sub-label" x="805" y="265" textAnchor="middle">
              CO₂ captured {flowLabel(model.capturedCo2FlowKgPerSecond)}
            </text>
          </g>
        </svg>
      </div>
      <div className="module-pfd__details" aria-live="polite">
        <div className="module-visual-card__heading">
          <div>
            <h4>{selected === "feed" ? gasStream?.name ?? "Feed stream" : selected === "capture-unit" ? model.equipmentLabel : selected === "treated-gas" ? "Treated-gas outlet" : "Capture-side outlet"}</h4>
            <span>{selected === "capture-unit" ? model.equipmentBasis : "Select a PFD item to inspect its recorded data."}</span>
          </div>
          <ScientificStatus
            status={selected === "capture-unit" ? "Illustrative" : "Available"}
            label={selected === "capture-unit" ? "Schematic equipment representation" : "Project / scenario data"}
          />
        </div>
        {selected === "feed" ? (
          <>
            <dl>
              <dt>Feed gas flow</dt><dd>{model.inletFlow ?? "Unavailable — no flow with unit recorded"}</dd>
              <dt>Operating temperature</dt><dd>{model.operatingTemperature ?? "Unavailable — not recorded"}</dd>
              <dt>Operating pressure</dt><dd>{model.operatingPressure ?? "Unavailable — not recorded"}</dd>
              <dt>Composition basis</dt><dd>{gasStream?.composition_basis ?? "Unavailable — no stream selected"}</dd>
              <dt>Source</dt><dd>{gasStream?.source_reference ?? "Not stated"}</dd>
            </dl>
            {gasStream && gasStream.components.length > 0 && (
              <ul className="module-pfd__component-list" aria-label="Recorded feed composition">
                {gasStream.components.map((component) => (
                  <li key={component.component_code}>
                    <span>{component.component_code.toUpperCase()}</span>
                    <strong>{component.value ?? "Unavailable"}{component.unit ? ` ${component.unit}` : ""}</strong>
                    <small>{component.data_classification} · {component.verification_status}</small>
                  </li>
                ))}
              </ul>
            )}
          </>
        ) : selected === "capture-unit" ? (
          <dl>
            <dt>Function</dt><dd>{topology.family === "unspecified" ? "Capture technology not classified; unit arrangement unavailable." : `${topology.family} capture unit based on the selected technology.`}</dd>
            <dt>Configuration</dt><dd>{configuration?.name ?? "No process configuration linked"}</dd>
            <dt>Equipment classification</dt><dd>{model.equipmentBasis}</dd>
            <dt>Operating temperature</dt><dd>{model.operatingTemperature ?? "Unavailable — not recorded"}</dd>
            <dt>Operating pressure</dt><dd>{model.operatingPressure ?? "Unavailable — not recorded"}</dd>
            {equipmentSizingRows.map((row) => <Fragment key={row.label}><dt>{row.label}</dt><dd>{row.value} · persisted preliminary sizing</dd></Fragment>)}
            {equipmentSizingRows.length === 0 && <><dt>Dimensions / duty</dt><dd>Unavailable — no ready equipment-sizing result reports these values.</dd></>}
          </dl>
        ) : (
          <dl>
            <dt>CO₂ flow</dt><dd>{selected === "capture-side" ? flowLabel(model.capturedCo2FlowKgPerSecond) : flowLabel(model.treatedCo2FlowKgPerSecond)}</dd>
            <dt>Result basis</dt><dd>{captureRun?.status === "ready" ? "Persisted CO₂ capture calculation" : "Unavailable — requires a ready CO₂ capture calculation for this scenario"}</dd>
            <dt>Stream temperature / pressure</dt><dd>Unavailable — outlet conditions are not reported by the selected calculation.</dd>
          </dl>
        )}
      </div>
    </article>
  );
}

function GasComposition({
  stream,
}: {
  stream: GasStream | null;
}) {
  const components = stream?.components ?? [];
  const chartGroups = new Map<string, Array<{ code: string; value: number }>>();
  components.forEach((component) => {
    const value = numericValue(component.value);
    if (value === null || !component.unit?.trim()) return;
    const unit = component.unit.trim();
    chartGroups.set(unit, [
      ...(chartGroups.get(unit) ?? []),
      { code: component.component_code.toUpperCase(), value },
    ]);
  });

  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>Feed-gas composition</h3>
        <span>{stream ? `${stream.name} · ${stream.composition_basis} basis` : "No selected feed stream"}</span>
      </div>
      {chartGroups.size > 0 ? [...chartGroups].map(([unit, values]) => (
        <EngineeringBarChart
          key={unit}
          description={`Recorded component values · ${unit}`}
          unit={unit}
          data={values.map((item) => ({ id: item.code, label: item.code, value: item.value }))}
        />
      )) : (
        <p className="module-visual-unavailable">
          Composition chart unavailable: no numeric components with recorded units.
        </p>
      )}
      <div className="module-visual-table-wrap">
        <table className="module-visual-table">
          <thead><tr><th>Component</th><th>Recorded value</th><th>Evidence status</th><th>Source</th></tr></thead>
          <tbody>
            {components.map((component) => (
              <tr key={component.component_code}>
                <th scope="row">{component.component_code.toUpperCase()}</th>
                <td>{component.value ?? "Not recorded"}{component.unit ? ` ${component.unit}` : ""}</td>
                <td>{component.data_classification} · {component.verification_status}</td>
                <td>{component.source_reference ?? "Not recorded"}</td>
              </tr>
            ))}
            {components.length === 0 && (
              <tr><td colSpan={4}>No composition data is recorded for the selected stream.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </article>
  );
}

function StreamDataTable({
  stream,
  captureResults,
}: {
  stream: GasStream | null;
  captureResults: Record<string, unknown>;
}) {
  const conditions = stream?.conditions as unknown as Record<string, unknown> | undefined;
  const conditionRows = [
    ["Gas flow rate", conditions?.gas_flow_rate],
    ["Flow reference temperature", conditions?.flow_reference_temperature],
    ["Flow reference pressure", conditions?.flow_reference_pressure],
    ["Operating temperature", conditions?.operating_temperature],
    ["Total pressure", conditions?.total_pressure],
    ["CO₂ partial pressure", conditions?.co2_partial_pressure],
    ["Humidity", conditions?.humidity],
  ];
  const outputRows = [
    ["CO₂ inlet", captureResults.inlet_co2_mass_flow_kg_s, "kg CO₂/s"],
    ["CO₂ captured", captureResults.captured_co2_mass_flow_kg_s, "kg CO₂/s"],
    ["CO₂ outlet", captureResults.outlet_co2_mass_flow_kg_s, "kg CO₂/s"],
    ["CO₂ product", captureResults.co2_product_flow_kg_s, "kg CO₂/s"],
    ["Capture efficiency", captureResults.co2_removal_efficiency_percent, "%"],
    ["CO₂ recovery", captureResults.co2_recovery_fraction, "fraction"],
    ["CO₂ balance closure", captureResults.co2_balance_closure_kg_s, "kg CO₂/s"],
    [
      "CO₂ product purity",
      isRecord(captureResults.co2_product_purity)
        ? captureResults.co2_product_purity.co2_purity_percent
        : null,
      "%",
    ],
  ];
  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>Stream data & operating conditions</h3>
        <span>Input records and ready calculation outputs are distinguished</span>
      </div>
      <div className="module-visual-table-wrap">
        <table className="module-visual-table">
          <thead><tr><th>Stream / parameter</th><th>Value</th><th>Status / provenance</th></tr></thead>
          <tbody>
            {conditionRows.map(([label, value]) => (
              <tr key={String(label)}>
                <th scope="row">{String(label)}</th>
                <td>{measurementText(value)}</td>
                <td>{measurementProvenance(value)}</td>
              </tr>
            ))}
            {outputRows.map(([label, value, unit]) => {
              const number = numericValue(value);
              return (
                <tr key={String(label)}>
                  <th scope="row">{String(label)}</th>
                  <td>{number === null ? "Unavailable" : `${displayNumber(number)} ${String(unit)}`}</td>
                  <td>{number === null ? "No ready result" : "Persisted engineering calculation"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </article>
  );
}

function ConfigurationData({ configuration }: { configuration: ProcessConfiguration | null }) {
  if (!configuration) {
    return (
      <article className="module-visual-card">
        <div className="module-visual-card__heading"><h3>Process configuration</h3></div>
        <p className="module-visual-unavailable">No saved process configuration is linked to this scenario.</p>
      </article>
    );
  }
  const rows = Object.entries(configuration.operating_conditions).map(([key, value]) => ({
    key,
    value: measurementText(value),
    provenance: measurementProvenance(value),
  }));
  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>Configured operating conditions</h3>
        <span>{configuration.name} · {configuration.data_classification}</span>
      </div>
      {configuration.adsorber_type && <p>Configured adsorber type: {configuration.adsorber_type}</p>}
      <div className="module-visual-table-wrap">
        <table className="module-visual-table">
          <thead><tr><th>Condition</th><th>Recorded value</th><th>Source / evidence</th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key}>
                <th scope="row">{row.key.replace(/_/g, " ")}</th>
                <td>{row.value}</td>
                <td>{row.provenance}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr><td colSpan={3}>No unit-bearing operating conditions are recorded.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <details className="module-visual-trace">
        <summary>Cycle and configuration metadata</summary>
        <pre>{JSON.stringify(configuration.cycle_metadata, null, 2)}</pre>
      </details>
    </article>
  );
}

const equipmentOutputUnits: Record<string, string> = {
  cross_section_area_m2: "m²",
  diameter_m: "m",
  bed_volume_m3: "m³",
  heat_transfer_area_m2: "m²",
  shaft_power_kw_preliminary: "kW",
  hydraulic_power_kw_preliminary: "kW",
};

function EquipmentSpecifications({ run }: { run: CalculationRun | undefined }) {
  const analysisInputs = run && isRecord(run.input_snapshot.analysis_inputs)
    ? run.input_snapshot.analysis_inputs
    : {};
  const equipment = isRecord(analysisInputs.equipment) ? analysisInputs.equipment : {};
  const inputRows = Object.entries(equipment).flatMap(([key, value]) => {
    if (isRecord(value) && (typeof value.value === "string" || typeof value.value === "number")) {
      return [{
        key,
        value: String(value.value),
        unit: typeof value.unit === "string" ? value.unit : "Unit unavailable",
        source: typeof value.source === "string"
          ? value.source
          : typeof value.source_reference === "string"
            ? value.source_reference
            : "Source not recorded",
      }];
    }
    if (typeof value === "string" || typeof value === "number") {
      return [{ key, value: String(value), unit: "Not applicable", source: "Recorded input" }];
    }
    return [];
  });
  const resultRows = run?.status === "ready"
    ? Object.entries(run.results).flatMap(([key, value]) => {
        const number = numericValue(value);
        const unit = equipmentOutputUnits[key];
        return number === null || !unit
          ? []
          : [{ key, value: displayNumber(number), unit }];
      })
    : [];
  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>Equipment specifications</h3>
        <span>{run?.method.equipment_type ? String(run.method.equipment_type) : "Equipment type not specified"}</span>
      </div>
      <ResultStatus
        run={run}
        emptyLabel="No equipment-sizing calculation is saved for this scenario."
      />
      {run?.status === "ready" && (
        <p className="module-visual-note">Preliminary analytical sizing only; not a certified mechanical design.</p>
      )}
      <div className="module-visual-table-wrap">
        <table className="module-visual-table">
          <thead><tr><th>Parameter</th><th>Value</th><th>Unit</th><th>Source</th></tr></thead>
          <tbody>
            {inputRows.map((row) => (
              <tr key={`input-${row.key}`}>
                <th scope="row">{row.key.replace(/_/g, " ")}</th>
                <td>{row.value}</td>
                <td>{row.unit}</td>
                <td>{row.source}</td>
              </tr>
            ))}
            {resultRows.map((row) => (
              <tr key={`result-${row.key}`}>
                <th scope="row">{row.key.replace(/_/g, " ")}</th>
                <td>{row.value}</td>
                <td>{row.unit}</td>
                <td>Persisted preliminary sizing result</td>
              </tr>
            ))}
            {inputRows.length === 0 && resultRows.length === 0 && (
              <tr><td colSpan={4}>No equipment input specifications or sizing results are available.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </article>
  );
}

function AdsorptionCycleVisuals({
  adsorptionRun,
  regenerationRun,
}: {
  adsorptionRun: CalculationRun | undefined;
  regenerationRun: CalculationRun | undefined;
}) {
  const adsorptionResults = adsorptionRun?.status === "ready" ? adsorptionRun.results : {};
  const regenerationResults = regenerationRun?.status === "ready" ? regenerationRun.results : {};
  const adsorptionFields = metricFields(adsorptionResults, [
    { key: "cycle_time_s", label: "Total cycle time", unit: "s" },
    { key: "preliminary_adsorbent_inventory_kg", label: "Preliminary adsorbent inventory", unit: "kg" },
    {
      key: "working_capacity",
      label: "Working capacity",
      unit: typeof adsorptionResults.working_capacity_unit === "string"
        ? adsorptionResults.working_capacity_unit
        : "Unit unavailable",
    },
  ]);
  const regenerationFields = metricFields(regenerationResults, [
    { key: "total_sensible_heat_duty_kw", label: "Sensible regeneration duty", unit: "kW" },
    { key: "specific_energy_mj_per_tonne_co2", label: "Specific regeneration energy", unit: "MJ/t CO₂" },
  ]);
  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>Adsorption & regeneration cycle</h3>
        <span>Cycle totals only; no time-resolved profile is reported</span>
      </div>
      <div className="adsorption-cycle-stages" aria-label="Conceptual adsorption and regeneration stages">
        <span>Adsorption</span><i aria-hidden="true">→</i><span>Regeneration</span><i aria-hidden="true">↻</i>
      </div>
      <ResultStatus
        run={adsorptionRun}
        emptyLabel="No persisted adsorption-cycle calculation exists for this scenario."
      />
      <UnitCharts
        title="Adsorption-cycle outputs"
        fields={adsorptionFields}
        empty="No ready adsorption-cycle outputs are available."
      />
      <ResultStatus
        run={regenerationRun}
        emptyLabel="No persisted regeneration-cycle calculation exists for this scenario."
      />
      <UnitCharts
        title="Regeneration duty"
        fields={regenerationFields}
        empty="No ready regeneration-cycle energy outputs are available."
      />
      <p className="module-visual-note">
        Stage durations, loading curves, temperature profiles, pressure drop, and breakthrough are
        not calculated by the saved cycle runs and are intentionally not plotted.
      </p>
    </article>
  );
}

export function ProcessEngineeringVisualizations({
  scenario,
  gasStream,
  configuration,
  technologies,
  runs,
}: {
  scenario: ProcessScenario | null;
  gasStream: GasStream | null;
  configuration: ProcessConfiguration | null;
  technologies: CaptureTechnology[];
  runs: CalculationRun[];
}) {
  const topology = useMemo(
    () => processTopologyFor(scenario?.technology_code),
    [scenario?.technology_code],
  );
  if (!scenario) {
    return (
      <section className="module-engineering-visuals">
        <div className="module-visual-unavailable">
          Select an active saved scenario to view its process topology and engineering records.
        </div>
      </section>
    );
  }

  const captureRun = latestRun(runs, "co2_capture");
  const captureResults = captureRun?.status === "ready" ? captureRun.results : {};
  const energyRun = latestRun(runs, "energy_balance");
  const equipmentRun = latestRun(runs, "equipment_sizing");
  const technologyName =
    technologies.find((technology) => technology.code === scenario.technology_code)?.name ?? null;
  const adsorptionRun = latestRun(runs, "adsorption_cycle");
  const regenerationRun = latestRun(runs, "regeneration_cycle");
  const captureFields = metricFields(captureResults, [
    { key: "inlet_co2_mass_flow_kg_s", label: "CO₂ inlet", unit: "kg CO₂/s" },
    { key: "captured_co2_mass_flow_kg_s", label: "CO₂ captured", unit: "kg CO₂/s" },
    { key: "outlet_co2_mass_flow_kg_s", label: "CO₂ outlet", unit: "kg CO₂/s" },
  ]);
  const efficiencyFields = metricFields(captureResults, [
    { key: "co2_removal_efficiency_percent", label: "CO₂ removal efficiency", unit: "%" },
  ]);
  const equipmentFields = equipmentRun?.status === "ready"
    ? Object.entries(equipmentRun.results).flatMap(([key, value]) => {
        const number = numericValue(value);
        const unit = equipmentOutputUnits[key];
        if (number === null || !unit) return [];
        return [{
          key,
          label: key.replace(/_/g, " "),
          value: number,
          unit,
        }];
      })
    : [];
  const conditions = gasStream?.conditions as unknown as Record<string, unknown> | undefined;
  const feedConditionRows = [
    ["Temperature", conditions?.operating_temperature],
    ["Pressure", conditions?.total_pressure],
    ["CO₂ partial pressure", conditions?.co2_partial_pressure],
  ];

  return (
    <section className="module-engineering-visuals" aria-labelledby="process-visuals-title">
      <div className="module-visual-section-heading">
        <div>
          <span className="section-kicker">ACTIVE SCENARIO ENGINEERING VIEW</span>
          <h2 id="process-visuals-title">{scenario.name} · process analysis</h2>
          <p>Inputs, configured equipment, and persisted calculation results remain separately identified.</p>
        </div>
        <ScientificStatus
          status={scenario.validation_report.completeness === "inputs_recorded" ? "Available" : "Requires data"}
          label={scenario.validation_report.completeness === "inputs_recorded" ? "Inputs recorded" : "Scenario incomplete"}
        />
      </div>

      <div className="module-visual-grid module-visual-grid--lead">
        <ProcessFlowDiagram
          scenario={scenario}
          gasStream={gasStream}
          configuration={configuration}
          captureRun={captureRun}
          equipmentRun={equipmentRun}
          technologyName={technologyName}
          topology={topology}
        />
      </div>

      <div className="module-visual-grid">
        <GasComposition stream={gasStream} />
        <article className="module-visual-card">
          <div className="module-visual-card__heading">
            <h3>CO₂ capture performance</h3>
            <span>Steady-state results only</span>
          </div>
          <ResultStatus
            run={captureRun}
            emptyLabel="No persisted CO₂ capture calculation exists for this scenario."
          />
          {captureRun?.status === "ready" ? (
            <>
              <EngineeringBarChart
                description="CO₂ inlet, captured, and outlet mass flow"
                unit="kg CO₂/s"
                data={captureFields.map((field) => ({ id: field.key, label: field.label, value: field.value }))}
              />
              <EngineeringBarChart
                description="Calculated CO₂ removal efficiency"
                unit="%"
                data={efficiencyFields.map((field) => ({ id: field.key, label: field.label, value: field.value }))}
              />
              <EngineeringBarChart
                description="CO₂ product recovery fraction"
                unit="fraction"
                data={metricFields(captureResults, [
                  { key: "co2_recovery_fraction", label: "CO₂ recovery", unit: "fraction" },
                ]).map((field) => ({ id: field.key, label: field.label, value: field.value }))}
              />
              <EngineeringBarChart
                description="CO₂ product purity"
                unit="%"
                data={metricFields(
                  isRecord(captureResults.co2_product_purity)
                    ? captureResults.co2_product_purity
                    : {},
                  [{ key: "co2_purity_percent", label: "CO₂ product purity", unit: "%" }],
                ).map((field) => ({ id: field.key, label: field.label, value: field.value }))}
              />
            </>
          ) : (
            <p className="module-visual-unavailable">Capture charts require a ready persisted CO₂ capture run.</p>
          )}
          <div className="module-visual-inline-values">
            {feedConditionRows.map(([label, value]) => (
              <div key={String(label)}><span>{String(label)}</span><strong>{measurementText(value)}</strong></div>
            ))}
            <p>Spatial temperature/pressure profiles require multiple measured or calculated positions; none are inferred from inlet conditions.</p>
          </div>
        </article>
        <StreamDataTable stream={gasStream} captureResults={captureResults} />
        <ConfigurationData configuration={configuration} />
        <EquipmentSpecifications run={equipmentRun} />
        {topology.family === "adsorption" && (
          <AdsorptionCycleVisuals
            adsorptionRun={adsorptionRun}
            regenerationRun={regenerationRun}
          />
        )}
        <UnitCharts
          title="Equipment sizing"
          fields={equipmentFields}
          empty={equipmentRun
            ? "Equipment sizing has no ready scalar outputs with reported values."
            : "Equipment dimensions and design duties are unavailable until a ready equipment-sizing run exists."}
        />
        <UnitCharts
          title="Energy balance"
          fields={metricFields(energyRun?.status === "ready" ? energyRun.results : {}, [
            { key: "total_sensible_heat_duty_kw", label: "Total sensible heat duty", unit: "kW" },
            { key: "captured_co2_tonne_h", label: "Captured CO₂ rate", unit: "tonne/h" },
            { key: "specific_energy_mj_per_tonne_co2", label: "Specific energy", unit: "MJ/t CO₂" },
          ])}
          empty={energyRun
            ? "The latest energy-balance run is blocked or contains no reported numeric outputs."
            : "No persisted energy-balance calculation exists for this scenario."}
        />
      </div>
    </section>
  );
}

function MiniTechnologyDiagram({ technology }: { technology: CaptureTechnology }) {
  const topology = processTopologyFor(technology.code);
  const captureUnit = topology.equipment.find((item) => item.id === "capture");
  return (
    <div
      className="technology-mini-flow"
      role="img"
      aria-label={`${topology.family} technology-family symbol; equipment configuration not inferred`}
    >
      <div className="technology-mini-flow__step">
        <span>{captureUnit?.abbreviation ?? "CAP"}</span>
        <small>{captureUnit?.label ?? "Capture process unit"}</small>
      </div>
      <small className="technology-mini-flow__note">Family symbol only · auxiliaries not inferred</small>
    </div>
  );
}

export function TechnologySelectionVisualizations({
  technologies,
  selectedTechnologyCode,
  comparison,
  gasStream,
}: {
  technologies: CaptureTechnology[];
  selectedTechnologyCode: string;
  comparison: ScenarioComparisonResult | null;
  gasStream: GasStream | null;
}) {
  const metrics = useMemo(
    () => comparison ? getScenarioComparisonMetrics(comparison) : [],
    [comparison],
  );
  const [metricId, setMetricId] = useState("");
  const selectedMetric = metrics.find((metric) => metric.id === metricId) ?? metrics[0];
  useEffect(() => {
    if (selectedMetric?.id !== metricId) setMetricId(selectedMetric?.id ?? "");
  }, [metricId, selectedMetric]);
  const operatingConditionCount = gasStream
    ? Object.entries(gasStream.conditions).filter(
        ([key, item]) => key !== "wet_dry_basis" && numericValue(item.value) !== null,
      ).length
    : 0;

  return (
    <div className="technology-visualization">
      <div className="module-visual-card__heading">
        <div>
          <h4>Capture technology comparison</h4>
          <span>Catalog scope and selected persisted scenario results</span>
        </div>
        <ScientificStatus
          status="Requires data"
          label="Suitability requires validated operating envelopes"
        />
      </div>
      {technologies.length === 0 ? (
        <p className="module-visual-unavailable">No capture technologies are registered for this project.</p>
      ) : (
        <div className="technology-visualization__cards">
          {technologies.map((technology) => {
            const family = processTopologyFor(technology.code).family;
            const active = technology.code === selectedTechnologyCode;
            return (
              <article
                className={`technology-visual-card${active ? " technology-visual-card--selected" : ""}`}
                key={technology.code}
                aria-current={active ? "true" : undefined}
              >
                <div className="technology-visual-card__title">
                  <strong>{technology.name}</strong>
                  <span>{family}</span>
                </div>
                <MiniTechnologyDiagram technology={technology} />
                <p>{technology.description || "No registry description is recorded."}</p>
                <dl>
                  <dt>Capture / energy / purity / costs</dt>
                  <dd>Not supplied by the technology registry; see compatible persisted scenario comparisons below.</dd>
                  <dt>Operating fit</dt>
                  <dd>Not assessed. {operatingConditionCount} numeric feed condition(s) are recorded; no validated compatibility ranges are available.</dd>
                </dl>
              </article>
            );
          })}
        </div>
      )}
      {selectedMetric ? (
        <div className="technology-visualization__comparison">
          <label>
            Persisted comparison metric
            <select value={selectedMetric.id} onChange={(event) => setMetricId(event.target.value)}>
              {metrics.map((metric) => (
                <option key={metric.id} value={metric.id}>
                  {metric.calculationType.replace(/_/g, " ")} · {metric.label} ({metric.unit})
                </option>
              ))}
            </select>
          </label>
          <EngineeringBarChart
            description={`${selectedMetric.calculationType.replace(/_/g, " ")} · ${selectedMetric.label}`}
            unit={selectedMetric.unit}
            data={selectedMetric.values.map((item) => ({
              id: item.scenarioId,
              label: item.scenarioName,
              value: item.value,
            }))}
          />
          <p>Only ready calculations with a shared known unit across the selected scenarios are shown.</p>
        </div>
      ) : (
        <p className="module-visual-unavailable">
          Numeric technology comparison is unavailable until at least two selected scenarios
          have compatible, ready calculation results with shared known units.
        </p>
      )}
    </div>
  );
}

function numericResultGroup(
  results: Record<string, unknown>,
  definitions: Array<{ key: string; label: string; unit: string }>,
): NumericField[] {
  return metricFields(results, definitions);
}

function objectValueFields(
  value: unknown,
  unit: string,
): NumericField[] {
  if (!isRecord(value)) return [];
  return Object.entries(value).flatMap(([key, item]) => {
    const number = isRecord(item) ? numericValue(item.value) : numericValue(item);
    return number === null
      ? []
      : [{ key, label: key.replace(/_/g, " "), value: number, unit }];
  });
}

function phase3UnitDefinitions(
  phase: "energy" | "tea" | "carbon",
  results: Record<string, unknown> = {},
) {
  if (phase === "energy") {
    return [
      { key: "electricity_kwh_per_hour", label: "Electricity", unit: "kWh/h" },
      { key: "thermal_mj_per_hour", label: "Thermal energy", unit: "MJ/h" },
      { key: "heating_duty_kw", label: "Heating duty", unit: "kW" },
      { key: "cooling_duty_kw", label: "Cooling demand", unit: "kW" },
      { key: "specific_electricity_kwh_per_tonne_captured", label: "Specific electricity", unit: "kWh/t CO₂" },
      { key: "specific_thermal_mj_per_tonne_captured", label: "Specific thermal energy", unit: "MJ/t CO₂" },
      { key: "annual_electricity_kwh", label: "Annual electricity", unit: "kWh/year" },
      { key: "annual_thermal_mj", label: "Annual thermal energy", unit: "MJ/year" },
    ];
  }
  if (phase === "tea") {
    const currency = typeof results.currency === "string" && results.currency.trim()
      ? results.currency.trim()
      : null;
    return [
      ...(currency ? [
        { key: "total_installed_capex", label: "Total installed CAPEX", unit: currency },
        { key: "annualized_capex", label: "Annualized CAPEX", unit: `${currency}/year` },
        { key: "annual_opex", label: "Annual OPEX", unit: `${currency}/year` },
        { key: "total_annualized_cost", label: "Total annualized cost", unit: `${currency}/year` },
        { key: "cost_per_tonne_captured", label: "Cost per tonne captured", unit: `${currency}/t CO₂` },
        { key: "cost_per_tonne_avoided", label: "Cost per tonne avoided", unit: `${currency}/t CO₂` },
        { key: "npv", label: "Net present value", unit: currency },
      ] : []),
      { key: "payback_years", label: "Payback", unit: "years" },
      { key: "irr_fraction", label: "IRR", unit: "fraction" },
      { key: "roi_fraction", label: "ROI", unit: "fraction" },
    ];
  }
  return [
    { key: "gross_co2_captured_kg_s", label: "CO₂ captured", unit: "kg CO₂/s" },
    { key: "direct_process_emissions_kg_s", label: "Direct process emissions", unit: "kg CO₂/s" },
    { key: "indirect_electricity_emissions_kg_s", label: "Electricity emissions", unit: "kg CO₂/s" },
    { key: "co2_entering_kg_s", label: "CO₂ entering", unit: "kg CO₂/s" },
    { key: "co2_captured_kg_s", label: "CO₂ captured", unit: "kg CO₂/s" },
    { key: "co2_recovered_or_utilized_kg_s", label: "CO₂ recovered/utilized", unit: "kg CO₂/s" },
    { key: "co2_residual_kg_s", label: "Residual CO₂", unit: "kg CO₂/s" },
    { key: "net_avoided_co2_kg_s", label: "Net CO₂ avoided", unit: "kg CO₂/s" },
    { key: "emissions_kg_s", label: "Attributable emissions", unit: "kg CO₂/s" },
    { key: "captured_co2_tonne_h", label: "CO₂ captured", unit: "tonne/h" },
    { key: "net_avoided_co2_tonne_h", label: "CO₂ avoided", unit: "tonne/h" },
  ];
}

function latestPhase3Run(runs: Phase3Run[]): Phase3Run | undefined {
  return [...runs].sort((left, right) =>
    Date.parse(right.created_at) - Date.parse(left.created_at),
  )[0];
}

function EnergyFlowDiagram({ run }: { run: MP3EnergyRun }) {
  const results = run.status === "ready" ? run.results : {};
  const flows = numericResultGroup(results, [
    { key: "electricity_kwh_per_hour", label: "Electricity", unit: "kWh/h" },
    { key: "thermal_mj_per_hour", label: "Thermal utility", unit: "MJ/h" },
    { key: "heating_duty_kw", label: "Heating duty", unit: "kW" },
    { key: "cooling_duty_kw", label: "Cooling demand", unit: "kW" },
  ]);
  return (
    <article className="module-visual-card">
      <div className="module-visual-card__heading">
        <h3>Heat & utility flow</h3>
        <span>Reported utility inputs to the process boundary</span>
      </div>
      {run.status === "ready" && flows.length > 0 ? (
        <div className="energy-flow-diagram" role="list" aria-label="Reported energy and utility streams">
          {flows.map((flow) => (
            <div className="energy-flow-diagram__row" role="listitem" key={flow.key}>
              <span>{flow.label}</span>
              <i aria-hidden="true">→</i>
              <strong>Process boundary</strong>
              <output>{displayNumber(flow.value)} {flow.unit}</output>
            </div>
          ))}
        </div>
      ) : (
        <p className="module-visual-unavailable">No ready run reports compatible utility flow values.</p>
      )}
      <p className="module-visual-note">
        A Sankey balance, energy recovery, and losses are unavailable unless the calculation supplies
        explicit compatible inlet, recovered, consumed, and lost energy streams. Values in different
        units are not combined.
      </p>
    </article>
  );
}

function EconomicVisuals({ run }: { run: MP3TEARun }) {
  const results = run.status === "ready" ? run.results : {};
  const currency = typeof results.currency === "string" ? results.currency : null;
  const annualOpex = objectValueFields(
    results.opex_breakdown,
    currency ? `${currency}/year` : "Currency unavailable",
  );
  const input = isRecord(run.input_snapshot.tea) ? run.input_snapshot.tea : {};
  const capexItems = isRecord(input.equipment_purchase_cost)
    ? Object.entries(input.equipment_purchase_cost).flatMap(([name, item]) => {
        if (!isRecord(item) || !currency || item.currency !== currency) return [];
        const value = numericValue(item.value);
        if (value === null) return [];
        return [{ key: name, label: name, value, unit: currency }];
      })
    : [];
  const costs = numericResultGroup(results, [
    ...(currency ? [
      { key: "total_installed_capex", label: "Installed CAPEX", unit: currency },
      { key: "annualized_capex", label: "Annualized CAPEX", unit: `${currency}/year` },
      { key: "annual_opex", label: "Annual OPEX", unit: `${currency}/year` },
      { key: "total_annualized_cost", label: "Total annualized cost", unit: `${currency}/year` },
      { key: "cost_per_tonne_captured", label: "Cost per tonne captured", unit: `${currency}/t CO₂` },
      { key: "cost_per_tonne_avoided", label: "Cost per tonne avoided", unit: `${currency}/t CO₂` },
      { key: "npv", label: "Net present value", unit: currency },
    ] : []),
    { key: "payback_years", label: "Payback", unit: "years" },
    { key: "irr_fraction", label: "IRR", unit: "fraction" },
    { key: "roi_fraction", label: "ROI", unit: "fraction" },
  ]);
  const cumulativeCashFlow = getCumulativeCashFlowPoints(run).map((point) => ({
    key: `year-${point.year}`,
    label: `Year ${point.year}`,
    value: point.value,
    unit: point.currency,
  }));

  return (
    <div className="module-visual-grid">
      <UnitCharts
        title="Equipment purchase-cost inputs (CAPEX breakdown)"
        fields={run.status === "ready" ? capexItems : []}
        empty="No ready, currency-consistent equipment purchase costs are recorded for a CAPEX breakdown."
      />
      <UnitCharts
        title="Annual OPEX breakdown"
        fields={run.status === "ready" ? annualOpex : []}
        empty="No ready OPEX category breakdown is recorded."
      />
      <UnitCharts
        title="Economic indicators"
        fields={costs}
        empty="Cost indicators are unavailable until the TEA run is ready and carries a currency."
      />
      <article className="module-visual-card">
        <div className="module-visual-card__heading">
          <h3>Cumulative net cash-flow screen</h3>
          <span>Only under the TEA constant-annual-cash-flow assumption</span>
        </div>
        <UnitCharts
          title="Cumulative net cash flow"
          fields={cumulativeCashFlow}
          empty="Unavailable: a ready TEA result, installed CAPEX, integer project lifetime, and explicit currency-matched annual net cash flow are required."
        />
        <p className="module-visual-note">
          Displayed points are derived from recorded installed CAPEX and the supplied constant
          annual net cash flow using the TEA run's end-of-year assumption. They are a screening
          curve, not year-specific forecasts.
        </p>
      </article>
    </div>
  );
}

function EnvironmentalVisuals({ run }: { run: MP3CarbonRun }) {
  const results = run.status === "ready" ? run.results : {};
  const carbonFlows = numericResultGroup(results, [
    { key: "co2_entering_kg_s", label: "CO₂ entering", unit: "kg CO₂/s" },
    { key: "co2_captured_kg_s", label: "CO₂ captured", unit: "kg CO₂/s" },
    { key: "co2_recovered_or_utilized_kg_s", label: "CO₂ recovered/utilized", unit: "kg CO₂/s" },
    { key: "co2_residual_kg_s", label: "CO₂ residual", unit: "kg CO₂/s" },
    { key: "net_avoided_co2_kg_s", label: "Net CO₂ avoided", unit: "kg CO₂/s" },
  ]);
  const emissions = objectValueFields(results.emissions_breakdown, "kg CO₂/s");
  const inputs = isRecord(run.input_snapshot.carbon_accounting)
    ? run.input_snapshot.carbon_accounting
    : {};
  const baseline = isRecord(inputs.baseline) ? inputs.baseline : null;
  const baselineUnit = typeof baseline?.unit === "string"
    ? baseline.unit.trim().toLowerCase().replace(/_/g, " ")
    : "";
  const baselineValue = baseline && baselineUnit === "kg co2/s"
    ? numericValue(baseline.value)
    : null;
  const directEmissions = numericValue(results.direct_process_emissions_kg_s);
  const attributableEmissions = numericValue(results.emissions_kg_s);
  const postCapture = directEmissions !== null && attributableEmissions !== null
    ? directEmissions + attributableEmissions
    : null;
  const baselineComparison = [
    ...(baselineValue === null
      ? []
      : [{ key: "baseline", label: "Explicit baseline", value: baselineValue, unit: "kg CO₂/s" }]),
    ...(postCapture === null
      ? []
      : [{ key: "post-capture", label: "Post-capture boundary emissions", value: postCapture, unit: "kg CO₂/s" }]),
  ];
  return (
    <div className="module-visual-grid">
      <UnitCharts
        title="Captured, residual & avoided CO₂"
        fields={carbonFlows}
        empty="No ready carbon-accounting result reports compatible CO₂ flow values."
      />
      <UnitCharts
        title="Emissions by reported source"
        fields={emissions}
        empty="No source-category emissions breakdown is recorded in this run."
      />
      <UnitCharts
        title="Baseline vs post-capture emissions"
        fields={baselineComparison}
        empty="Baseline/post-capture comparison requires an explicit baseline and ready direct plus attributable emissions in kg CO₂/s."
      />
      <article className="module-visual-card">
        <div className="module-visual-card__heading"><h3>Boundary & destinations</h3></div>
        <p><strong>System boundary:</strong> {String(run.method.scope ?? "Not recorded")}</p>
        <p className="module-visual-note">
          CCS storage, utilization, transport, and life-cycle impacts are not separated unless
          their own source-backed results are present. No zero emissions are assumed for missing
          categories.
        </p>
      </article>
    </div>
  );
}

function SensitivityVisuals({ run }: { run: MP3SensitivityRun }) {
  const rows = isRecord(run.results) && Array.isArray(run.results.parameters)
    ? run.results.parameters.filter(isRecord)
    : [];
  const charts = rows.flatMap((row) => {
    const cases = isRecord(row.cases) ? row.cases : {};
    const baselineCase = isRecord(cases.baseline) ? cases.baseline : null;
    const baselineTea = baselineCase && isRecord(baselineCase.tea) ? baselineCase.tea : null;
    const currency = baselineTea && typeof baselineTea.currency === "string"
      ? baselineTea.currency
      : null;
    if (!currency) return [];
    const values = (["low", "baseline", "high"] as const).flatMap((caseName) => {
      const evaluated = cases[caseName];
      if (!isRecord(evaluated) || evaluated.status !== "ready" || !isRecord(evaluated.tea)) return [];
      if (evaluated.tea.currency !== currency) return [];
      const value = numericValue(evaluated.tea.cost_per_tonne_captured);
      return value === null ? [] : [{ id: caseName, label: caseName, value }];
    });
    return typeof row.parameter === "string" && values.length > 0
      ? [{ id: row.parameter, parameter: row.parameter, values, unit: `${currency}/t CO₂` }]
      : [];
  });
  return (
    <div className="module-visual-grid">
      {charts.length > 0 ? charts.map((chart) => (
        <EngineeringBarChart
          key={chart.id}
          description={`Cost per tonne captured vs ${chart.parameter}`}
          unit={chart.unit}
          data={chart.values}
        />
      )) : (
        <article className="module-visual-card">
          <h3>Sensitivity response</h3>
          <p className="module-visual-unavailable">
            No ready low/baseline/high TEA outputs are stored for the selected sensitivity run.
          </p>
        </article>
      )}
    </div>
  );
}

export function Phase3ModuleVisualizations({
  phase,
  runs,
}: {
  phase: "energy" | "tea" | "carbon" | "sensitivity";
  runs: Phase3Run[];
}) {
  const run = latestPhase3Run(runs);
  const title = phase === "energy"
    ? "Energy analysis"
    : phase === "tea"
      ? "Economic analysis"
      : phase === "carbon"
        ? "Environmental analysis"
        : "Sensitivity analysis";
  if (!run) {
    return (
      <section className="module-engineering-visuals">
        <div className="module-visual-section-heading">
          <h2>{title} visualization</h2>
        </div>
        <p className="module-visual-unavailable">
          No persisted {phase} calculation is available for the selected scenario.
        </p>
      </section>
    );
  }

  return (
    <section className="module-engineering-visuals" aria-label={`${title} visual results`}>
      <div className="module-visual-section-heading">
        <div>
          <span className="section-kicker">PERSISTED PHASE 3 OUTPUTS</span>
          <h2>{title} visualization</h2>
          <p>Run {run.id.slice(0, 8)} · {new Date(run.created_at).toLocaleString()}</p>
        </div>
        <ScientificStatus
          status={run.status === "ready" ? "Engineering calculation" : "Requires data"}
          label={run.status === "ready" ? "Latest run ready" : "Latest run blocked"}
        />
      </div>
      {run.status === "blocked" && (
        <div className="module-visual-unavailable">
          Missing inputs: {run.missing_inputs.join(", ") || "The calculation did not report missing fields."}
        </div>
      )}
      {phase === "energy" && <EnergyFlowDiagram run={run as MP3EnergyRun} />}
      {phase === "energy" && (
        <UnitCharts
          title="Thermal, electrical & cooling demand"
          fields={numericResultGroup(
            run.status === "ready" ? run.results : {},
            phase3UnitDefinitions("energy"),
          )}
          empty="No ready energy outputs are available to chart."
        />
      )}
      {phase === "tea" && <EconomicVisuals run={run as MP3TEARun} />}
      {phase === "carbon" && <EnvironmentalVisuals run={run as MP3CarbonRun} />}
      {phase === "sensitivity" && <SensitivityVisuals run={run as MP3SensitivityRun} />}
      {run.warnings.length > 0 && (
        <details className="module-visual-trace">
          <summary>Assumptions and engineering warnings</summary>
          <ul>{run.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
        </details>
      )}
      <details className="module-visual-trace">
        <summary>Calculation inputs and traceability</summary>
        <p>Input SHA-256: {run.input_hash}</p>
        <pre>{JSON.stringify(run.input_snapshot, null, 2)}</pre>
      </details>
    </section>
  );
}

export function Phase3ScenarioComparisonVisualizations({
  comparison,
}: {
  comparison: Record<string, unknown>;
}) {
  const metrics = useMemo(
    () => getPhase3ComparisonMetrics(comparison),
    [comparison],
  );
  const [metricId, setMetricId] = useState("");
  const selectedMetric = metrics.find((metric) => metric.id === metricId) ?? metrics[0];
  useEffect(() => {
    if (selectedMetric?.id !== metricId) setMetricId(selectedMetric?.id ?? "");
  }, [metricId, selectedMetric]);

  return (
    <section className="module-engineering-visuals" aria-label="Phase 3 scenario comparison">
      <div className="module-visual-section-heading">
        <div>
          <span className="section-kicker">PHASE 3 SCENARIO COMPARISON</span>
          <h3>Carbon, energy & economic metrics</h3>
          <p>Comparable values are taken from ready persisted runs and must share a known unit.</p>
        </div>
      </div>
      {selectedMetric ? (
        <div className="module-visual-card">
          <label className="technology-visualization__metric">
            Comparison metric
            <select value={selectedMetric.id} onChange={(event) => setMetricId(event.target.value)}>
              {metrics.map((metric) => (
                <option key={metric.id} value={metric.id}>
                  {metric.domain} · {metric.label} ({metric.unit})
                </option>
              ))}
            </select>
          </label>
          <EngineeringBarChart
            description={`${selectedMetric.domain} · ${selectedMetric.label}`}
            unit={selectedMetric.unit}
            data={selectedMetric.values.map((item) => ({
              id: item.scenarioId,
              label: item.scenarioName,
              value: item.value,
            }))}
          />
        </div>
      ) : (
        <p className="module-visual-unavailable">
          No comparable Phase 3 results are available. Each selected scenario needs a ready
          calculation for the same metric; currencies and units must match exactly.
        </p>
      )}
    </section>
  );
}
