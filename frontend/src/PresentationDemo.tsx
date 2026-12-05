import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  DEMO_DISCLAIMER,
  presentationDemo as demo,
  type PresentationPage,
  createPresentationDemoSnapshot,
  createPresentationDemoScenarioList,
  demoPfdTopology,
} from "./presentationDemoData";
import {
  evaluatePresentationEngineering,
  type PresentationEngineeringEvaluation,
} from "./api";
import DemoFinalProjectPresentation from "./DemoFinalProjectPresentation";
import PresentationPlant3D from "./PresentationPlant3D";
import {
  createPresentationDemoPdf,
  createPresentationDemoXlsx,
} from "./presentationDemoReport";

const scenarioColors = ["#9aabc4", "#315ee8", "#2c9b82"];

const headings: Record<PresentationPage, { eyebrow: string; title: string; summary: string }> = {
  projects: { eyebrow: "PROJECT WORKSPACE", title: demo.plant.name, summary: "Fictional local project workspace for presenting the integrated capture concept." },
  overview: { eyebrow: "PROJECT OVERVIEW", title: demo.plant.name, summary: "Integrated conceptual basis for a cement-plant MEA post-combustion capture system." },
  dataset: { eyebrow: "DATASET EXPLORER", title: "Flue-gas design basis", summary: "Illustrative source records, composition, and operating conditions used across this presentation." },
  technology: { eyebrow: "TECHNOLOGY DISCOVERY", title: "Capture technology screening", summary: "A high-level comparison of routes against the fictional cement-plant application." },
  materials: { eyebrow: "MATERIAL SELECTION", title: "Materials of construction", summary: "Indicative material comparison for conceptual solvent and flue-gas service." },
  foundation: { eyebrow: "ENGINEERING BASIS", title: "Design basis & assumptions", summary: "Inputs and assumptions are explicitly identified; this is not a construction design package." },
  process: { eyebrow: "PROCESS DESIGNER", title: "MEA capture process", summary: "Connected conceptual process flow from flue-gas conditioning through CO₂ product handling." },
  equipment: { eyebrow: "EQUIPMENT EXPLORER", title: "Major equipment register", summary: "Preliminary service descriptions and available demo-basis duties; unsized values are marked." },
  pilot: { eyebrow: "PILOT PLANT", title: "Pilot performance window", summary: "Illustrative 24-hour operating profile scaled around the selected capture basis." },
  optimizer: { eyebrow: "CAPTURE OPTIMIZER", title: "Operating scenario envelope", summary: "Compare capture and regeneration duty trade-offs; no optimization engine is being represented as run." },
  impact: { eyebrow: "CARBON IMPACT", title: "Annual emissions balance", summary: "Illustrative baseline, residual stack emissions, utility emissions, and net avoided CO₂." },
  investment: { eyebrow: "INVESTMENT CENTER", title: "Conceptual investment case", summary: "Screening-level cost indicators for presentation only, not a quotation or bankable estimate." },
  scenarios: { eyebrow: "SCENARIO COMPARISON", title: "Operating cases side by side", summary: "Conservative, Base Case, and High Capture cases share the same plant and feed basis." },
  reports: { eyebrow: "REPORTS CENTER", title: "Demo engineering reports", summary: "Preview and download the complete multi-page engineering report generated from the centralized illustrative dataset." },
  visualization: { eyebrow: "PLANT 3D", title: "Conceptual capture plant", summary: "Equipment and piping arrangement is illustrative and does not define plant coordinates or dimensions." },
};

function Metric({
  label,
  value,
  unit,
  accent = false,
}: {
  label: string;
  value: string;
  unit: string;
  accent?: boolean;
}) {
  return (
    <article className={`demo-metric${accent ? " demo-metric--accent" : ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{unit}</small>
    </article>
  );
}

function Section({
  title,
  detail,
  children,
}: {
  title: string;
  detail?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="demo-section">
      <header className="demo-section__heading">
        <div><h2>{title}</h2>{detail && <p>{detail}</p>}</div>
      </header>
      {children}
    </section>
  );
}

function Table({
  headers,
  rows,
}: {
  headers: string[];
  rows: Array<Array<string | number>>;
}) {
  return (
    <div className="demo-table-wrap">
      <table className="demo-table">
        <thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${String(row[0])}-${index}`}>{row.map((cell, cellIndex) => <td key={`${cellIndex}-${String(cell)}`}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function liveResults(
  evaluation: PresentationEngineeringEvaluation | null,
  phase: "phase1_phase2" | "phase3" | "phase4",
): Record<string, unknown> {
  if (!evaluation) return {};
  const record = evaluation[phase] as Record<string, unknown> | undefined;
  return record?.results && typeof record.results === "object"
    ? record.results as Record<string, unknown>
    : {};
}

function liveNumber(
  evaluation: PresentationEngineeringEvaluation | null,
  phase: "phase1_phase2" | "phase3" | "phase4",
  key: string,
): number | null {
  const value = liveResults(evaluation, phase)[key];
  const number = typeof value === "number" ? value : Number(value);
  return Number.isFinite(number) ? number : null;
}

function ScenarioChart({
  liveEvaluation,
  liveStatus,
}: {
  liveEvaluation: PresentationEngineeringEvaluation | null;
  liveStatus: "loading" | "live" | "fallback";
}) {
  const liveComparison = liveStatus === "live" && liveEvaluation?.scenarios
    ? liveEvaluation.scenarios as {
        scenarios?: Array<{
          name: string;
          metrics: Record<string, { value: string | null }>;
        }>;
      }
    : null;
  const chartData = liveComparison?.scenarios
    ? liveComparison.scenarios.map((scenario) => ({
        name: scenario.name,
        captured: Number(scenario.metrics.captured_co2_tonne_h?.value),
      })).filter((row) => Number.isFinite(row.captured))
    : demo.scenarios.map((row) => ({ name: row.name, captured: row.captured }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={chartData} margin={{ top: 12, right: 12, left: 0, bottom: 4 }}>
        <CartesianGrid stroke="#e9eef5" vertical={false} />
        <XAxis dataKey="name" tick={{ fill: "#64748b", fontSize: 12 }} axisLine={false} tickLine={false} />
        <YAxis unit=" t/h" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} />
        <Tooltip formatter={(value) => [`${value} t CO₂/h`, "Captured"]} />
        <Bar dataKey="captured" name="Captured CO₂" radius={[6, 6, 0, 0]}>
          {chartData.map((scenario, index) => <Cell key={scenario.name} fill={scenarioColors[index]} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function LegacyProcessFlowDiagram({
  liveEvaluation,
  liveStatus,
}: {
  liveEvaluation?: PresentationEngineeringEvaluation | null;
  liveStatus?: "loading" | "live" | "fallback";
}) {
  const liveCaptured = liveNumber(liveEvaluation ?? null, "phase1_phase2", "captured_co2_tonne_h");
  const liveResidual = liveNumber(liveEvaluation ?? null, "phase1_phase2", "residual_co2_tonne_h");
  const liveDuty = liveNumber(liveEvaluation ?? null, "phase1_phase2", "reboiler_duty_gj_h");
  return (
    <div className="demo-pfd">
      <div className="demo-pfd__topline">
        <span>CONCEPTUAL PROCESS FLOW DIAGRAM</span>
        <span>MEA · post-combustion · not for construction</span>
      </div>
      <div className="demo-pfd__scroll">
        <svg className="demo-pfd__svg" viewBox="0 0 1240 495" role="img" aria-label="Connected amine carbon capture process flow diagram">
          <defs>
            <marker id="pfd-arrow" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto">
              <path d="M0 0L9 4L0 8Z" fill="#315ee8" />
            </marker>
            <marker id="pfd-arrow-green" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto">
              <path d="M0 0L9 4L0 8Z" fill="#16856e" />
            </marker>
            <marker id="pfd-arrow-utility" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto">
              <path d="M0 0L9 4L0 8Z" fill="#d28a2e" />
            </marker>
            <linearGradient id="column-shell" x1="0" x2="1">
              <stop offset="0" stopColor="#d9e1e7" />
              <stop offset=".48" stopColor="#f9fbfc" />
              <stop offset="1" stopColor="#bdc9d2" />
            </linearGradient>
          </defs>
          <path className="demo-pfd__gas" d="M27 234H78" markerEnd="url(#pfd-arrow)" />
          <path className="demo-pfd__gas" d="M157 234H175" markerEnd="url(#pfd-arrow)" />
          <path className="demo-pfd__gas" d="M244 234H280" markerEnd="url(#pfd-arrow)" />
          <path className="demo-pfd__gas" d="M330 132V101H1110" markerEnd="url(#pfd-arrow)" />
          <path className="demo-pfd__liquid" d="M330 349V380H410V290" markerEnd="url(#pfd-arrow-green)" />
          <path className="demo-pfd__liquid" d="M538 328V355H640V234" markerEnd="url(#pfd-arrow-green)" />
          <path className="demo-pfd__liquid" d="M700 349V392H378" markerEnd="url(#pfd-arrow-green)" />
          <path className="demo-pfd__liquid" d="M481 392V370H414V203H380" markerEnd="url(#pfd-arrow-green)" />
          <path className="demo-pfd__product" d="M700 132V70H950V132" markerEnd="url(#pfd-arrow-green)" />
          <path className="demo-pfd__product" d="M1004 197H1110" markerEnd="url(#pfd-arrow-green)" />
          <path className="demo-pfd__utility" d="M746 466V368" markerEnd="url(#pfd-arrow-utility)" />

          <g className="demo-pfd__tag"><rect x="18" y="151" width="116" height="27" rx="4" /><text x="76" y="169">S-101 · FLUE GAS</text></g>
          <g className="demo-pfd__tag"><rect x="162" y="156" width="126" height="27" rx="4" /><text x="225" y="174">S-102 · COOLED GAS</text></g>
          <g className="demo-pfd__tag"><rect x="755" y="112" width="123" height="27" rx="4" /><text x="816" y="130">S-103 · TREATED GAS</text></g>
          <g className="demo-pfd__tag"><rect x="825" y="39" width="115" height="27" rx="4" /><text x="882" y="57">S-104 · CO₂ PRODUCT</text></g>
          <g className="demo-pfd__tag"><rect x="428" y="237" width="132" height="27" rx="4" /><text x="494" y="255">S-201 · RICH SOLVENT</text></g>
          <g className="demo-pfd__tag"><rect x="421" y="179" width="135" height="27" rx="4" /><text x="488" y="197">S-202 · LEAN SOLVENT</text></g>

          <g transform="translate(280 144)">
            <rect className="demo-pfd__column" x="0" y="0" width="100" height="191" rx="37" />
            <path className="demo-pfd__head" d="M13 44H87M13 147H87" />
            {[60, 78, 96, 114, 132].map((y) => <path key={y} className="demo-pfd__packing" d={`M22 ${y}L42 ${y - 6}L61 ${y + 6}L80 ${y - 4}`} />)}
            <path className="demo-pfd__nozzle" d="M-14 90H0M100 59H114M52-12V0M50 191V205" />
            <text className="demo-pfd__equip-tag" x="50" y="228">T-101</text>
            <text className="demo-pfd__equip-name" x="50" y="246">ABSORBER</text>
          </g>
          <g transform="translate(175 201)">
            <circle className="demo-pfd__exchanger" cx="30" cy="33" r="30" />
            <path className="demo-pfd__exchanger-detail" d="M10 15L50 51M10 51L50 15M4 33H-5M60 33H69" />
            <text className="demo-pfd__equip-tag" x="30" y="78">E-101</text>
            <text className="demo-pfd__equip-name" x="30" y="96">GAS COOLER</text>
          </g>
          <g transform="translate(410 268)">
            <path className="demo-pfd__exchanger-shell" d="M12 12H94Q108 12 108 28V56Q108 72 94 72H12Q0 72 0 56V28Q0 12 12 12Z" />
            <path className="demo-pfd__tube" d="M12 22H94M12 32H94M12 42H94M12 52H94M12 62H94" />
            <path className="demo-pfd__nozzle" d="M-10 22H0M108 60H118" />
            <text className="demo-pfd__equip-tag" x="54" y="95">E-102</text>
            <text className="demo-pfd__equip-name" x="54" y="112">LEAN / RICH EXCHANGER</text>
          </g>
          <g transform="translate(650 144)">
            <rect className="demo-pfd__column" x="0" y="0" width="100" height="191" rx="37" />
            <path className="demo-pfd__head" d="M13 44H87M13 147H87" />
            {[60, 78, 96, 114, 132].map((y) => <path key={y} className="demo-pfd__packing" d={`M22 ${y}L42 ${y - 6}L61 ${y + 6}L80 ${y - 4}`} />)}
            <path className="demo-pfd__nozzle" d="M-12 90H0M100 59H112M52-12V0M50 191V205" />
            <text className="demo-pfd__equip-tag" x="50" y="228">T-201</text>
            <text className="demo-pfd__equip-name" x="50" y="246">STRIPPER</text>
          </g>
          <g transform="translate(696 286)">
            <path className="demo-pfd__exchanger-shell" d="M9 10H90Q106 10 106 28V54Q106 72 90 72H9Q-7 72-7 54V28Q-7 10 9 10Z" />
            <path className="demo-pfd__tube" d="M10 18H89M10 26H89M10 34H89M10 42H89M10 50H89M10 58H89" />
            <path className="demo-pfd__nozzle" d="M-7 19H-19M106 62H118M50 72V82" />
            <text className="demo-pfd__equip-tag" x="50" y="96">E-201</text>
            <text className="demo-pfd__equip-name" x="50" y="114">REBOILER</text>
          </g>
          <g transform="translate(910 144)">
            <rect className="demo-pfd__column" x="0" y="0" width="80" height="199" rx="30" />
            <path className="demo-pfd__head" d="M12 47H68M12 150H68" />
            <path className="demo-pfd__nozzle" d="M-14 74H0M80 53H94M40-12V0M40 199V212" />
            <text className="demo-pfd__equip-tag" x="40" y="233">V-301</text>
            <text className="demo-pfd__equip-name" x="40" y="251">CO₂ DRUM</text>
          </g>
          <g transform="translate(390 360)">
            <path className="demo-pfd__pump" d="M0 18L25 2L50 18V47L25 63L0 47Z" />
            <circle className="demo-pfd__pump-center" cx="25" cy="32" r="8" />
            <path className="demo-pfd__motor" d="M50 20H80V45H50M-12 32H0M80 32H91" />
            <text className="demo-pfd__equip-tag" x="39" y="83">P-101A/B</text>
            <text className="demo-pfd__equip-name" x="39" y="101">LEAN PUMPS</text>
          </g>
          <g transform="translate(74 203)">
            <circle className="demo-pfd__blower" cx="31" cy="31" r="27" />
            <path className="demo-pfd__blower-vane" d="M31 9V31L46 42M8 31H31M31 53V31" />
            <path className="demo-pfd__motor" d="M58 21H83V41H58" />
            <text className="demo-pfd__equip-tag" x="43" y="78">B-101</text>
            <text className="demo-pfd__equip-name" x="43" y="96">GAS BLOWER</text>
          </g>

          <g className="demo-pfd__stream-note" transform="translate(30 277)">
            <text x="0" y="0">{demo.plant.flueGasFlow.value.toLocaleString()} {demo.plant.flueGasFlow.unit}</text><text x="0" y="17">{demo.plant.co2Fraction.value} vol% CO₂ · {demo.operating[0].value}°C</text>
          </g>
          <g className="demo-pfd__stream-note" transform="translate(1004 286)">
            <text x="0" y="0">{liveStatus === "live" && liveCaptured !== null ? `${liveCaptured.toFixed(1)} t/h captured · calculated` : `${demo.plant.co2Captured.value} t/h captured · illustrative`}</text><text x="0" y="17">{liveStatus === "live" && liveResidual !== null ? `${liveResidual.toFixed(1)} t/h residual · calculated` : "Residual and conditioning basis unavailable"}</text>
          </g>
          <g className="demo-pfd__stream-note" transform="translate(590 475)">
            <text x="0" y="0">{demo.plant.solventCirculation.value.toLocaleString()} m³/h solvent · {liveStatus === "live" && liveDuty !== null ? `${liveDuty.toFixed(1)} GJ/h calculated` : `${demo.plant.thermalDuty.value} GJ/h illustrative`}</text>
          </g>
          <text className="demo-pfd__flow" x="1074" y="92">TREATED GAS TO STACK</text>
          <text className="demo-pfd__flow demo-pfd__flow--green" x="1027" y="220">CO₂ PRODUCT</text>
          <text className="demo-pfd__flow" x="766" y="426">THERMAL UTILITY</text>
        </svg>
      </div>
      <div className="demo-pfd__legend">
        <span><i className="demo-legend-gas" /> Gas stream</span>
        <span><i className="demo-legend-liquid" /> Solvent / CO₂ product</span>
        <span>Unavailable stream composition, pressure, and detailed sizing are not inferred.</span>
      </div>
    </div>
  );
}

export function ProcessFlowDiagram({
  liveEvaluation,
  liveStatus,
}: {
  liveEvaluation?: PresentationEngineeringEvaluation | null;
  liveStatus?: "loading" | "live" | "fallback";
}) {
  const [zoom, setZoom] = useState(1);
  const liveCaptured = liveNumber(liveEvaluation ?? null, "phase1_phase2", "captured_co2_tonne_h");
  const liveResidual = liveNumber(liveEvaluation ?? null, "phase1_phase2", "residual_co2_tonne_h");
  const liveDuty = liveNumber(liveEvaluation ?? null, "phase1_phase2", "reboiler_duty_gj_h");
  const [viewX, viewY, viewWidth, viewHeight] = demoPfdTopology.viewBox;
  const zoomWidth = viewWidth / zoom;
  const zoomHeight = viewHeight / zoom;
  const viewBox = `${viewX + (viewWidth - zoomWidth) / 2} ${viewY + (viewHeight - zoomHeight) / 2} ${zoomWidth} ${zoomHeight}`;

  const streamMarker = (kind: "gas" | "liquid" | "product" | "utility") =>
    kind === "gas" ? "pfd-arrow-gas"
      : kind === "utility" ? "pfd-arrow-utility"
      : kind === "product" ? "pfd-arrow-product"
      : "pfd-arrow-liquid";

  const renderEquipment = (item: (typeof demoPfdTopology.equipment)[number]) => {
    const cx = item.x + item.width / 2;
    const cy = item.y + item.height / 2;
    const labelY = item.y + item.height + 23;
    const label = (
      <g className="demo-pfd__equipment-label">
        <text x={cx} y={labelY} className="demo-pfd__equip-tag">{item.tag}</text>
        <text x={cx} y={labelY + 15} className="demo-pfd__equip-name">{item.name}</text>
      </g>
    );

    if (item.symbol === "blower") {
      return (
        <g key={item.tag}>
          <circle cx={cx} cy={cy} r={item.height * 0.38} className="demo-pfd__blower" />
          <path d={`M${cx} ${item.y + item.height * 0.18}V${cy}L${cx + item.width * 0.24} ${item.y + item.height * 0.68}M${cx - item.width * 0.24} ${cy}H${cx}M${cx} ${item.y + item.height * 0.82}V${cy}`} className="demo-pfd__blower-vane" />
          <rect x={item.x + item.width * 0.72} y={item.y + item.height * 0.40} width={item.width * 0.22} height={item.height * 0.24} rx={6} className="demo-pfd__motor" />
          {label}
        </g>
      );
    }
    if (item.symbol === "cooler" || item.symbol === "heat-exchanger" || item.symbol === "condenser" || item.symbol === "reboiler") {
      return (
        <g key={item.tag}>
          <rect x={item.x} y={item.y} width={item.width} height={item.height} rx={18} className="demo-pfd__exchanger-shell" />
          {[0.25, 0.38, 0.51, 0.64].map((ratio) => (
            <line key={ratio} x1={item.x + 18} y1={item.y + item.height * ratio} x2={item.x + item.width - 18} y2={item.y + item.height * ratio} className="demo-pfd__tube" />
          ))}
          {item.symbol === "reboiler" && (
            <path d={`M${item.x + item.width * 0.20} ${item.y + item.height * 0.82}H${item.x + item.width * 0.80}`} className="demo-pfd__reboiler-level" />
          )}
          {label}
        </g>
      );
    }
    if (item.symbol === "absorber" || item.symbol === "stripper") {
      return (
        <g key={item.tag}>
          <rect x={item.x} y={item.y} width={item.width} height={item.height} rx={32} className="demo-pfd__column" />
          <ellipse cx={cx} cy={item.y + 10} rx={item.width / 2 - 8} ry={12} className="demo-pfd__head" />
          <ellipse cx={cx} cy={item.y + item.height - 10} rx={item.width / 2 - 8} ry={12} className="demo-pfd__head" />
          {[0.28, 0.42, 0.56, 0.70].map((ratio) => (
            <path key={ratio} d={`M${item.x + 24} ${item.y + item.height * ratio}L${cx} ${item.y + item.height * ratio - 8}L${item.x + item.width - 24} ${item.y + item.height * ratio}`} className="demo-pfd__packing" />
          ))}
          {label}
        </g>
      );
    }
    if (item.symbol === "pump") {
      return (
        <g key={item.tag}>
          <circle cx={cx - 12} cy={cy} r={item.height * 0.32} className="demo-pfd__pump" />
          <circle cx={cx - 12} cy={cy} r={8} className="demo-pfd__pump-center" />
          <rect x={item.x + item.width * 0.62} y={item.y + item.height * 0.38} width={item.width * 0.26} height={item.height * 0.24} rx={8} className="demo-pfd__motor" />
          {label}
        </g>
      );
    }
    if (item.symbol === "separator" || item.symbol === "tank") {
      return (
        <g key={item.tag}>
          {item.symbol === "separator"
            ? <rect x={item.x} y={item.y} width={item.width} height={item.height} rx={item.height / 2} className="demo-pfd__vessel" />
            : <rect x={item.x} y={item.y} width={item.width} height={item.height} rx={18} className="demo-pfd__tank" />}
          <line x1={item.x + 25} y1={item.y + item.height * 0.50} x2={item.x + item.width - 25} y2={item.y + item.height * 0.50} className="demo-pfd__vessel-internal" />
          {label}
        </g>
      );
    }
    return null;
  };

  return (
    <div className="demo-pfd">
      <div className="demo-pfd__topline">
        <div>
          <span>CONCEPTUAL PROCESS FLOW DIAGRAM</span>
          <span className="demo-pfd__topline-status">
            {liveStatus === "live" ? "Live engineering values" : "Presentation-data fallback"}
          </span>
        </div>
        <div className="demo-pfd__controls" aria-label="PFD zoom controls">
          <button type="button" onClick={() => setZoom((value) => Math.max(1, value - 0.25))} aria-label="Zoom out">−</button>
          <button type="button" onClick={() => setZoom(1)} aria-label="Fit PFD to screen">Fit</button>
          <button type="button" onClick={() => setZoom((value) => Math.min(2, value + 0.25))} aria-label="Zoom in">+</button>
        </div>
      </div>
      <div className="demo-pfd__scroll">
        <svg
          className="demo-pfd__svg"
          viewBox={viewBox}
          role="img"
          aria-label="MEA capture process flow diagram"
        >
          <defs>
            <marker id="pfd-arrow-gas" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L9 4L0 8Z" fill="#315ee8" /></marker>
            <marker id="pfd-arrow-liquid" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L9 4L0 8Z" fill="#16856e" /></marker>
            <marker id="pfd-arrow-product" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L9 4L0 8Z" fill="#16856e" /></marker>
            <marker id="pfd-arrow-utility" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L9 4L0  8Z" fill="#d28a2e" /></marker>
            <linearGradient id="column-shell" x1="0" x2="1"><stop offset="0" stopColor="#d9e1e7" /><stop offset=".48" stopColor="#f9fbfc" /><stop offset="1" stopColor="#bdc9d2" /></linearGradient>
          </defs>

          <g className="demo-pfd__zone">
            <rect x="20" y="70" width="430" height="300" rx="16" />
            <text x="42" y="96">FEED &amp; GAS HANDLING</text>
            <rect x="470" y="70" width="310" height="300" rx="16" />
            <text x="492" y="96">MAIN CO₂ CAPTURE</text>
            <rect x="800" y="70" width="680" height="300" rx="16" />
            <text x="822" y="96">SOLVENT LOOP &amp; PRODUCT BUFFER</text>
            <rect x="470" y="390" width="1010" height="430" rx="16" />
            <text x="492" y="416">REGENERATION &amp; CO₂ SEPARATION</text>
          </g>

          {demoPfdTopology.streams.map((stream) => (
            <g key={stream.id}>
              <path d={stream.route} className={`demo-pfd__${stream.kind}`} markerEnd={`url(#${streamMarker(stream.kind)})`} />
              <g className="demo-pfd__stream-label" transform={`translate(${stream.labelX} ${stream.labelY})`}>
                <rect x="-48" y="-12" width="96" height="24" rx="12" />
                <text x="0" y="4">{stream.id}</text>
              </g>
            </g>
          ))}

          {demoPfdTopology.equipment.map(renderEquipment)}

          <g className="demo-pfd__flow-summary" transform="translate(40 820)">
            <text x="0" y="0">
              {liveStatus === "live" && liveCaptured !== null
                ? `Captured ${liveCaptured.toFixed(1)} t/h · Residual ${liveResidual?.toFixed(1) ?? "—"} t/h`
                : `Captured ${demo.plant.co2Captured.value} t/h illustrative`}
              {liveStatus === "live" && liveDuty !== null ? ` · Reboiler ${liveDuty.toFixed(1)} GJ/h` : ` · Reboiler ${demo.plant.thermalDuty.value} GJ/h illustrative`}
            </text>
          </g>
        </svg>
      </div>
      <div className="demo-pfd__legend">
        <span><i className="demo-legend-gas" /> Gas</span>
        <span><i className="demo-legend-liquid" /> Solvent / rich-lean loop</span>
        <span><i className="demo-legend-product" /> CO₂ product</span>
        <span><i className="demo-legend-utility" /> Steam / cooling utility</span>
        <span>Equipment and streams derive from the existing DEMO process register.</span>
      </div>
    </div>
  );
}

function ReportDemo({
  onPresentProject,
  liveEvaluation,
  liveStatus,
}: {
  onPresentProject: () => void;
  liveEvaluation: PresentationEngineeringEvaluation | null;
  liveStatus: "loading" | "live" | "fallback";
}) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  function download() {
    const pdf = createPresentationDemoPdf(liveEvaluation, liveStatus);
    const url = URL.createObjectURL(new Blob([pdf], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "carbonwise-illustrative-engineering-report.pdf";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
  }

  function downloadExcel() {
    const workbook = createPresentationDemoXlsx(liveEvaluation, liveStatus);
    const url = URL.createObjectURL(new Blob([workbook], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "carbonwise-demonstration-engineering-report.xlsx";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
  }

  function togglePreview() {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      setPreviewUrl(null);
      return;
    }
    const pdf = createPresentationDemoPdf(liveEvaluation, liveStatus);
    setPreviewUrl(URL.createObjectURL(new Blob([pdf], { type: "application/pdf" })));
  }

  return (
    <>
      <div className="demo-report-card">
        <div className="demo-report-card__icon">CW</div>
        <div><span>ENGINEERING REPORT · ILLUSTRATIVE DEMO</span><h3>Preliminary CCUS Engineering Report</h3><p>Design basis, process diagram, calculations, equipment, utilities, economics, environmental indicators, and scenarios.</p></div>
        <div className="demo-report-card__actions">
          <button type="button" className="demo-button" onClick={onPresentProject}>Present Project</button>
          <button type="button" className="demo-button demo-button--secondary" onClick={togglePreview}>{previewUrl ? "Close preview" : "View full PDF"}</button>
          <button type="button" className="demo-button" onClick={download}>Download PDF report</button>
          <button type="button" className="demo-button demo-button--secondary" onClick={downloadExcel}>Download Excel report</button>
        </div>
      </div>
      {previewUrl && <iframe className="demo-report-preview" src={previewUrl} title="Illustrative CCUS engineering report PDF" />}
    </>
  );
}

function DemoContent({
  page,
  onNavigate,
  onPresentProject,
  liveEvaluation,
  liveStatus,
}: {
  page: PresentationPage;
  onNavigate: (page: PresentationPage) => void;
  onPresentProject: () => void;
  liveEvaluation: PresentationEngineeringEvaluation | null;
  liveStatus: "loading" | "live" | "fallback";
}) {
  const phase2 = liveResults(liveEvaluation, "phase1_phase2");
  const phase3 = liveResults(liveEvaluation, "phase3");
  const phase4 = liveResults(liveEvaluation, "phase4");
  const liveCaptured = liveNumber(liveEvaluation, "phase1_phase2", "captured_co2_tonne_h");
  const liveResidual = liveNumber(liveEvaluation, "phase1_phase2", "residual_co2_tonne_h");
  const liveAnnual = liveNumber(liveEvaluation, "phase1_phase2", "annual_gross_capture_tonnes");
  const liveDuty = liveNumber(liveEvaluation, "phase1_phase2", "reboiler_duty_gj_h");
  const liveSpecificDuty = liveNumber(liveEvaluation, "phase1_phase2", "specific_regeneration_duty_gj_per_tonne");
  const liveThermal = liveNumber(liveEvaluation, "phase1_phase2", "thermal_power_mw");
  const livePurchased = liveNumber(liveEvaluation, "phase4", "purchased_equipment_cost_usd");
  const livePartialInstalled = liveNumber(liveEvaluation, "phase4", "partial_installed_capex_available_scope_usd");
  const livePartialCostPerTonne = liveNumber(liveEvaluation, "phase4", "partial_scope_cost_per_tonne_captured_usd");
  const livePartialAnnualized = liveNumber(liveEvaluation, "phase4", "partial_scope_annualized_capex_usd");
  const liveInstalled = liveNumber(liveEvaluation, "phase4", "installed_capex_usd");
  const liveFixedOpex = liveNumber(liveEvaluation, "phase4", "annual_fixed_opex_usd");
  const liveVariableOpex = liveNumber(liveEvaluation, "phase4", "annual_variable_opex_usd");
  const liveAnnualOpex = liveNumber(liveEvaluation, "phase4", "annual_opex_usd");
  const liveAnnualized = liveNumber(liveEvaluation, "phase4", "annualized_capex_usd");
  const liveCostPerTonne = liveNumber(liveEvaluation, "phase4", "cost_per_tonne_captured_usd");
  const liveNetAvoided = liveNumber(liveEvaluation, "phase4", "net_avoided_tonnes_per_year");
  const liveAnnualCashFlow = liveNumber(liveEvaluation, "phase4", "annual_cash_flow_usd");
  const liveNpv = liveNumber(liveEvaluation, "phase4", "npv_usd");
  const liveIrr = liveNumber(liveEvaluation, "phase4", "irr_fraction");
  const liveSimplePayback = liveNumber(liveEvaluation, "phase4", "simple_payback_years");
  const liveDiscountedPayback = liveNumber(liveEvaluation, "phase4", "discounted_payback_years");
  const liveLevelizedCost = liveNumber(liveEvaluation, "phase4", "levelized_cost_usd_per_tonne");
  const livePhase4Results = liveResults(liveEvaluation, "phase4");
  const liveCompleteProject =
    livePhase4Results.complete_project && typeof livePhase4Results.complete_project === "object"
      ? livePhase4Results.complete_project as Record<string, unknown>
      : null;
  const livePhase4Status = liveStatus === "live"
    ? ((liveEvaluation?.phase4 as Record<string, unknown> | undefined)?.status as string | undefined) ?? null
    : null;
  const liveScenarioTradeoff = liveStatus === "live" && liveEvaluation?.scenarios
    ? (((liveEvaluation.scenarios as { scenarios?: Array<{ name: string; metrics: Record<string, { value: string | null }> }> }).scenarios ?? [])
        .map((scenario) => ({
          name: scenario.name,
          captured: Number(scenario.metrics.captured_co2_tonne_h?.value),
          thermal: Number(scenario.metrics.specific_regeneration_duty_gj_per_tonne?.value),
        }))
        .filter((row) => Number.isFinite(row.captured) && Number.isFinite(row.thermal)))
    : null;
  switch (page) {
    case "projects":
      return (
        <>
          <div className="demo-project-card">
            <div className="demo-project-card__identity"><span className="demo-project-card__mark">NW</span><div><span>LOCAL PRESENTATION PROJECT</span><h3>{demo.plant.name}</h3><p>{demo.plant.basis}</p></div></div>
            <div className="demo-project-card__metrics"><div><strong>{demo.plant.captureEfficiency.value}%</strong><span>capture target</span></div><div><strong>{(demo.plant.cementCapacity.value / 1_000_000).toFixed(2)} Mt/y</strong><span>cement basis</span></div><div><strong>Illustrative</strong><span>data status</span></div></div>
            <div className="demo-project-card__actions"><button type="button" className="demo-button" onClick={() => onNavigate("dataset")}>Open design basis</button><button type="button" className="demo-button demo-button--secondary" onClick={() => onNavigate("process")}>View process flow</button></div>
          </div>
          <div className="demo-source-note"><strong>Persistence:</strong> This presentation project is a frontend-only fictional dataset and is not saved as a real account project.</div>
        </>
      );
    case "overview":
      return (
        <>
          <div className="demo-hero">
            <div><span className="demo-hero__kicker">CEMENT · POST-COMBUSTION · MEA</span><h2>Capture performance, process design, and project economics — in one view.</h2><p>A coherent concept basis for exploring an industrial capture system. Every displayed figure is illustrative.</p><button className="demo-button" onClick={() => onNavigate("process")}>Explore process flow <span aria-hidden="true">→</span></button></div>
            <div className="demo-hero__art" aria-hidden="true"><div className="demo-art-column demo-art-column--one" /><div className="demo-art-column demo-art-column--two" /><div className="demo-art-pipe" /><div className="demo-art-ground" /></div>
          </div>
          <div className="demo-metrics">
            <Metric label="CO₂ capture rate" value={liveStatus === "live" && liveCaptured !== null ? liveCaptured.toFixed(1) : `${demo.plant.co2Captured.value}`} unit={liveStatus === "live" ? "t CO₂/h · CALCULATED" : demo.plant.co2Captured.unit} accent />
            <Metric label="Capture efficiency" value={`${demo.plant.captureEfficiency.value}`} unit={demo.plant.captureEfficiency.unit} />
            <Metric label="Net CO₂ avoided" value={liveStatus === "live" && liveNetAvoided !== null ? (liveNetAvoided / 1_000_000).toFixed(2) : `${(demo.plant.annualAvoided.value / 1_000_000).toFixed(2)}`} unit={liveStatus === "live" && liveNetAvoided !== null ? "Mt CO₂/year · CALCULATED" : "Mt CO₂/year · ILLUSTRATIVE"} />
            <Metric label="Specific regeneration" value={liveStatus === "live" && liveSpecificDuty !== null ? liveSpecificDuty.toFixed(1) : `${demo.plant.regenerationDuty.value}`} unit={liveStatus === "live" ? "GJ/t CO₂ · ASSUMED" : demo.plant.regenerationDuty.unit} />
          </div>
          <div className="demo-grid demo-grid--two">
            <Section title="Capture cases" detail={liveStatus === "live" ? "Captured CO₂ recalculated independently through the live engineering chain." : "Captured CO₂ at the same illustrative feed basis."}><div className="demo-chart"><ScenarioChart liveEvaluation={liveEvaluation} liveStatus={liveStatus} /></div></Section>
            <Section title="Design snapshot" detail="Centralized concept inputs used throughout the demo.">
              <div className="demo-facts">
                <div><span>Cement capacity</span><strong>{demo.plant.cementCapacity.value.toLocaleString()} {demo.plant.cementCapacity.unit}</strong></div>
                <div><span>Flue-gas flow</span><strong>{demo.plant.flueGasFlow.value.toLocaleString()} {demo.plant.flueGasFlow.unit}</strong></div>
                <div><span>Solvent system</span><strong>{demo.plant.meaConcentration.value} {demo.plant.meaConcentration.unit} aqueous MEA</strong></div>
                <div><span>Annual captured</span><strong>{demo.plant.annualCaptured.value.toLocaleString()} {demo.plant.annualCaptured.unit}</strong></div>
                <div><span>Project stage</span><strong>Conceptual screening · illustrative</strong></div>
              </div>
            </Section>
          </div>
          <Section title="Energy & utilities" detail="Indicative loads shown at the selected base-case operating point.">
            <div className="demo-metrics">
              <Metric label="Thermal duty" value={demo.plant.thermalDuty.value.toFixed(1)} unit={demo.plant.thermalDuty.unit} />
              <Metric label="Electricity demand" value={demo.plant.electricity.value.toLocaleString()} unit={demo.plant.electricity.unit} accent />
              <Metric label="Cooling-water circulation" value={demo.plant.coolingWater.value.toLocaleString()} unit={demo.plant.coolingWater.unit} />
              <Metric label="Operating schedule" value={demo.plant.operatingHours.value.toLocaleString()} unit={demo.plant.operatingHours.unit} />
            </div>
          </Section>
          <Section title="Workflow modules" detail="Navigate the presentation; switch to engineering workspace to access the existing API-backed view.">
            <div className="demo-module-links">
              {[
                ["dataset", "Dataset Explorer"], ["foundation", "Engineering Basis"], ["materials", "Material Selection"], ["process", "Process Designer"],
                ["equipment", "Equipment Explorer"], ["visualization", "Plant 3D"], ["optimizer", "Capture Optimizer"], ["pilot", "Pilot Plant"],
                ["impact", "Carbon Impact"], ["investment", "Investment Center"], ["scenarios", "Scenario Comparison"], ["reports", "Reports Center"],
              ].map(([target, label]) => <button key={target} onClick={() => onNavigate(target as PresentationPage)}>{label}<span>→</span></button>)}
            </div>
          </Section>
        </>
      );
    case "dataset":
      return (
        <>
          <div className="demo-metrics"><Metric label="Cement production" value={(demo.plant.cementCapacity.value / 1_000_000).toFixed(2)} unit="Mt/year" /><Metric label="Operating hours" value={demo.plant.operatingHours.value.toLocaleString()} unit={demo.plant.operatingHours.unit} /><Metric label="Flue-gas flow" value={demo.plant.flueGasFlow.value.toLocaleString()} unit={demo.plant.flueGasFlow.unit} accent /><Metric label="CO₂ feed" value={String(demo.plant.co2Feed.value)} unit={demo.plant.co2Feed.unit} /></div>
          <div className="demo-grid demo-grid--two">
            <Section title="Flue-gas composition" detail="Dry gas species and wet-basis moisture are explicitly identified."><Table headers={["Component", "Value", "Basis"]} rows={demo.composition.map((row) => [row.component, row.value, row.unit])} /></Section>
            <Section title="Operating conditions" detail="Selected design-point values; not field measurements."><Table headers={["Parameter", "Value", "Unit"]} rows={demo.operating.map((row) => [row.parameter, row.value, row.unit])} /></Section>
          </div>
          <div className="demo-source-note"><strong>Source status:</strong> Fictional internally generated presentation dataset. No workbook or plant historian is represented.</div>
        </>
      );
    case "technology":
      return <Section title="Technology screen" detail="Qualitative fit is illustrative and not a technology qualification."><Table headers={["Route", "Readiness context", "Indicative fit", "Capture context", "Demo note"]} rows={demo.technology.map((row) => [row.option, row.readiness, row.fit, row.capture, row.note])} /></Section>;
    case "materials":
      return (
        <>
          <Section title="Candidate material comparison" detail="Relative scores are illustrative screening indicators, not material qualification values.">
            <div className="demo-chart demo-chart--tall"><ResponsiveContainer width="100%" height="100%"><BarChart data={demo.materials.map((row) => ({ ...row }))} margin={{ top: 16, right: 20, bottom: 30, left: 4 }}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="material" interval={0} angle={-8} textAnchor="end" height={55} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} /><YAxis domain={[0, 5]} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} /><Tooltip /><Legend /><Bar dataKey="corrosion" name="Corrosion compatibility (relative / 5)" fill="#315ee8" radius={[5, 5, 0, 0]} /><Bar dataKey="temperature" name="Temperature compatibility (relative / 5)" fill="#2c9b82" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div>
          </Section>
          <Section title="Service considerations"><Table headers={["Candidate", "Indicative service", "Corrosion score / 5", "Temperature score / 5", "Relative cost index"]} rows={demo.materials.map((row) => [row.material, row.service, row.corrosion, row.temperature, row.cost])} /></Section>
        </>
      );
    case "foundation":
      return (
        <>
          <div className="demo-metrics"><Metric label="Process basis" value="MEA" unit="Post-combustion capture" /><Metric label="Design feed" value={demo.plant.flueGasFlow.value.toLocaleString()} unit={demo.plant.flueGasFlow.unit} /><Metric label="Target capture" value={String(demo.plant.captureEfficiency.value)} unit={demo.plant.captureEfficiency.unit} /><Metric label="CO₂ product" value={String(demo.plant.co2Captured.value)} unit="t/h captured" /></div>
          <Section title="Basis assumptions and provenance" detail="Assumptions are explicitly labeled and should be replaced with project-specific evidence."><Table headers={["Basis item", "Selected value", "Status / basis"]} rows={demo.assumptions.map((row) => [row.item, row.value, row.basis])} /></Section>
          <Section title="Operating design point"><Table headers={["Parameter", "Value", "Unit"]} rows={demo.operating.map((row) => [row.parameter, row.value, row.unit])} /></Section>
        </>
      );
    case "process":
      return (
        <>
          <ProcessFlowDiagram liveEvaluation={liveEvaluation} liveStatus={liveStatus} />
          {
            (() => {
              const phase3Record = liveEvaluation?.phase3 as Record<string, unknown> | undefined;
              const phase3Results = phase3Record?.results && typeof phase3Record.results === "object"
                ? phase3Record.results as Record<string, unknown>
                : {};
              const liveEquipment = typeof phase3Results.equipment === "object"
                ? phase3Results.equipment as Record<string, unknown>
                : null;
              return (
                <Section title="Industrial 3D plant" detail={liveStatus === "live" ? "Spatial layout below the PFD uses ready preliminary sizing values where available." : "Spatial presentation layout derived from the existing DEMO equipment register."}>
                  <PresentationPlant3D liveSizing={liveStatus === "live" ? liveEquipment : null} />
                </Section>
              );
            })()
          }
          <div className="demo-metrics">
            <Metric label="Gas feed" value={demo.plant.flueGasFlow.value.toLocaleString()} unit={demo.plant.flueGasFlow.unit} />
            <Metric label="CO₂ entering" value={liveStatus === "live" && liveNumber(liveEvaluation, "phase1_phase2", "co2_feed_mass_flow_kg_s") !== null ? (liveNumber(liveEvaluation, "phase1_phase2", "co2_feed_mass_flow_kg_s")! * 3.6).toFixed(1) : String(demo.plant.co2Feed.value)} unit={liveStatus === "live" ? "t CO₂/h · CALCULATED" : demo.plant.co2Feed.unit} />
            <Metric label="CO₂ captured" value={liveStatus === "live" && liveCaptured !== null ? liveCaptured.toFixed(1) : String(demo.plant.co2Captured.value)} unit={liveStatus === "live" ? "t CO₂/h · CALCULATED" : demo.plant.co2Captured.unit} accent />
            <Metric label="Solvent circulation" value={demo.plant.solventCirculation.value.toLocaleString()} unit={`${demo.plant.solventCirculation.unit} · ILLUSTRATIVE`} />
          </div>
          <Section title="Synthetic demo process streams" detail="Every stream condition is classified as SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION; absolute pressure hierarchy is preserved."><Table headers={["Stream", "Phase / composition", "Temperature", "Absolute pressure", "Flow / function", "Rationale / uncertainty"]} rows={demo.processStreams.map((stream) => [
            `${stream.id} · ${stream.name}`,
            `${stream.phase} · ${stream.composition}`,
            stream.temperature,
            stream.pressure,
            stream.id === "S-101" || stream.id === "S-102" || stream.id === "S-103"
              ? `${demo.plant.flueGasFlow.value.toLocaleString()} Nm³/h where applicable`
              : stream.id.startsWith("S-2")
                ? `${demo.plant.solventCirculation.value.toLocaleString()} m³/h solvent loop`
                : stream.id === "S-104" && liveCaptured !== null
                  ? `${liveCaptured.toFixed(1)} t CO₂/h`
                  : "Per process-stream basis",
            `${stream.rationale} · ${stream.uncertainty}`,
          ])} /></Section>
        </>
      );
    case "equipment":
      if (liveStatus === "live") {
        const equipment = liveEvaluation?.phase3 && typeof (liveEvaluation.phase3 as Record<string, unknown>).results === "object"
          ? ((liveEvaluation.phase3 as Record<string, unknown>).results as Record<string, unknown>).equipment as Record<string, { status?: string; results?: Record<string, unknown>; missing_inputs?: string[] }> | undefined
          : undefined;
        const liveRows = demo.equipment.map((row) => {
          const key = row.tag === "B-101" ? "flue_gas_blower"
            : row.tag === "T-101" ? "absorber"
            : row.tag === "T-201" ? "stripper"
            : row.tag === "E-102" ? "lean_rich_heat_exchanger"
            : row.tag === "E-201" ? "reboiler"
            : row.tag === "E-202" ? "condenser"
            : null;
          const block = key ? equipment?.[key] : undefined;
          const resultValues = block?.results ?? {};
          const detail = Object.entries(resultValues).length
            ? Object.entries(resultValues).map(([name, value]) => `${name.replace(/_/g, " ")}: ${String(value)}`).join("; ")
            : block?.missing_inputs?.length
              ? `MISSING: ${block.missing_inputs.join(", ")}`
              : "No live sizing result";
          return [row.tag, row.name, row.type, detail, block?.status === "ready" ? "PRELIMINARY · CALCULATED" : "BLOCKED / MISSING INPUT"];
        });
        return <Section title="Major equipment register" detail="Live Phase 3 preliminary sizing; dimensions and areas are shown only for ready calculations."><Table headers={["Tag", "Service", "Equipment type", "Calculated result / missing input", "Status"]} rows={liveRows} /></Section>;
      }
      return <Section title="Major equipment register" detail="Presentation-data fallback: concept geometry and service duties; missing sizing inputs are not fabricated."><Table headers={["Tag", "Service", "Equipment type", "Duty / basis", "Preliminary design status"]} rows={demo.equipment.map((row) => [row.tag, row.name, row.type, row.duty, row.design])} /></Section>;
    case "pilot":
      return (
        <>
          <div className="demo-metrics"><Metric label="Average capture" value={(demo.pilotTrend.reduce((sum, row) => sum + row.capture, 0) / demo.pilotTrend.length).toFixed(1)} unit="% illustrative" accent /><Metric label="Solvent circulation" value={demo.plant.solventCirculation.value.toLocaleString()} unit={demo.plant.solventCirculation.unit} /><Metric label="Pilot basis" value={String(demo.plant.pilotDuration.value)} unit={`${demo.plant.pilotDuration.unit} indicative profile`} /><Metric label="CO₂ throughput" value={String(demo.plant.co2Captured.value)} unit="t/h scaled design basis" /></div>
          <Section title="Operating profile" detail="Illustrative trend points across a representative day; not measured pilot data.">
            <div className="demo-chart demo-chart--tall"><ResponsiveContainer width="100%" height="100%"><LineChart data={demo.pilotTrend.map((row) => ({ ...row }))} margin={{ top: 12, right: 16, left: 4, bottom: 4 }}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="hour" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis yAxisId="left" domain={[85, 95]} unit="%" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis yAxisId="right" orientation="right" unit=" m³/h" tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip /><Legend /><Line yAxisId="left" type="monotone" dataKey="capture" name="Capture efficiency" stroke="#315ee8" strokeWidth={3} dot={{ r: 4 }} /><Line yAxisId="right" type="monotone" dataKey="solvent" name="Solvent circulation" stroke="#2c9b82" strokeWidth={2} dot={{ r: 3 }} /></LineChart></ResponsiveContainer></div>
          </Section>
        </>
      );
    case "optimizer":
      return (
        <>
          <div className="demo-metrics">
            <Metric label="Selected case" value="Base Case" unit={liveStatus === "live" ? "LIVE BASIS · 90% capture" : "ILLUSTRATIVE · 90% capture"} accent />
            <Metric label="Captured flow" value={liveStatus === "live" && liveCaptured !== null ? liveCaptured.toFixed(1) : String(demo.plant.co2Captured.value)} unit={liveStatus === "live" ? "t CO₂/h · CALCULATED" : "t CO₂/h"} />
            <Metric label="Regeneration duty" value={liveStatus === "live" && liveSpecificDuty !== null ? liveSpecificDuty.toFixed(1) : String(demo.plant.regenerationDuty.value)} unit={liveStatus === "live" ? "GJ/t · ASSUMED" : demo.plant.regenerationDuty.unit} />
            <Metric label="Solver status" value={liveStatus === "live" ? "Not persisted" : "Fallback"} unit="LIVE OPTIMUM requires trusted project run" />
          </div>
          <Section title="Capture / independent scenario trade-off" detail={liveStatus === "live" ? "Independently recalculated scenario cases; no optimizer result is imported or represented as an optimum." : "Presentation-data fallback; no live optimizer has been executed."}><div className="demo-chart demo-chart--tall"><ResponsiveContainer width="100%" height="100%"><BarChart data={liveScenarioTradeoff ?? demo.scenarios.map((row) => ({ ...row }))} margin={{ top: 16, right: 14, left: 3, bottom: 4 }}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} /><YAxis yAxisId="left" unit=" t/h" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} /><YAxis yAxisId="right" orientation="right" unit=" GJ/t" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} /><Tooltip /><Legend /><Bar yAxisId="left" dataKey="captured" name="Captured CO₂" fill="#315ee8" radius={[5, 5, 0, 0]} /><Line yAxisId="right" type="monotone" dataKey="thermal" name="Regeneration duty" stroke="#d28a2e" strokeWidth={3} /></BarChart></ResponsiveContainer></div></Section>
        </>
      );
    case "impact": {
      const liveImpactData = liveStatus === "live"
        ? [
            { category: "Baseline CO₂", value: demo.emissions[0].value, unit: "Mt/year" },
            { category: "Residual stack CO₂", value: liveResidual !== null ? liveResidual * demo.plant.operatingHours.value / 1_000_000 : demo.emissions[1].value, unit: "Mt/year" },
            { category: "Capture utility emissions", value: demo.emissions[2].value, unit: "Mt/year · ILLUSTRATIVE" },
            { category: "Net CO₂ avoided", value: liveNetAvoided !== null ? liveNetAvoided / 1_000_000 : demo.emissions[3].value, unit: "Mt/year" },
          ]
        : demo.emissions.map((row) => ({ ...row }));
      return (
        <>
          <div className="demo-metrics">
            <Metric label="Annual CO₂ captured" value={liveStatus === "live" && liveAnnual !== null ? (liveAnnual / 1_000_000).toFixed(3) : (demo.plant.annualCaptured.value / 1_000_000).toFixed(3)} unit={liveStatus === "live" ? "Mt CO₂/year gross · CALCULATED" : "Mt CO₂/year"} accent />
            <Metric label="Annual CO₂ avoided" value={liveStatus === "live" && liveNetAvoided !== null ? (liveNetAvoided / 1_000_000).toFixed(2) : (demo.plant.annualAvoided.value / 1_000_000).toFixed(2)} unit={liveStatus === "live" ? "Mt CO₂/year net · CALCULATED" : "Mt CO₂/year net"} />
            <Metric label="Residual CO₂" value={liveStatus === "live" && liveResidual !== null ? liveResidual.toFixed(1) : String(demo.plant.co2Residual.value)} unit={liveStatus === "live" ? "t CO₂/h · CALCULATED" : "t CO₂/h illustrative"} />
            <Metric label="Utility emissions" value={demo.emissions[2].value.toFixed(2)} unit={`${demo.emissions[2].unit} · ILLUSTRATIVE`} />
          </div>
          <div className="demo-grid demo-grid--two">
            <Section title="Annual carbon balance" detail={liveStatus === "live" ? "Mt CO₂/year · live gross/residual and explicitly supplied avoided boundary" : "Mt CO₂/year · illustrative system boundary"}><div className="demo-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={liveImpactData} margin={{ top: 12, right: 12, left: 4, bottom: 4 }}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="category" interval={0} angle={-14} textAnchor="end" height={58} tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} /><YAxis unit=" Mt" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} /><Tooltip /><Bar dataKey="value" name="CO₂ balance" fill="#315ee8" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div></Section>
            <Section title="Boundary indicators"><Table headers={["Indicator", liveStatus === "live" ? "Live / assumed value" : "Illustrative value", "Unit"]} rows={liveImpactData.map((row) => [row.category, row.value.toFixed(3), row.unit])} /></Section>
          </div>
        </>
      );
    }
    case "investment":
      return (
        <>
          <div className="demo-metrics">
            <Metric label="Purchased equipment" value={liveCompleteProject && livePurchased !== null ? (livePurchased / 1_000_000).toFixed(2) : liveStatus === "live" ? "Unavailable" : String(demo.plant.capex.value)} unit={liveStatus === "live" ? "million USD · SYNTHETIC COMPLETE CHAIN" : demo.plant.capex.unit} accent />
            <Metric label="Total installed CAPEX" value={liveCompleteProject?.total_installed_capex_usd ? (Number(liveCompleteProject.total_installed_capex_usd) / 1_000_000).toFixed(2) : "Unavailable"} unit="million USD · ASSUMED/SYNTHETIC" />
            <Metric label="Annual complete OPEX" value={liveCompleteProject?.annual_opex_usd ? (Number(liveCompleteProject.annual_opex_usd) / 1_000_000).toFixed(2) : "Unavailable"} unit="million USD/year · ASSUMED/SYNTHETIC" />
            <Metric label="Complete CCUS cost" value={liveCompleteProject?.complete_ccus_cost_per_tonne_usd ? Number(liveCompleteProject.complete_ccus_cost_per_tonne_usd).toFixed(2) : "Unavailable"} unit="USD/t gross captured · ASSUMED/SYNTHETIC" />
          </div>
          <div className="demo-grid demo-grid--two">
            <Section title="Complete CCUS CAPEX allocation" detail="Million USD · ASSUMED/SYNTHETIC complete Base Case">
              <div className="demo-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={liveCompleteProject ? [
                        { category: "Capture island", value: Number(liveCompleteProject.capture_island_installed_capex_usd) / 1_000_000 },
                        { category: "Compression", value: Number((liveCompleteProject.compression as Record<string, unknown> | undefined)?.installed_usd) / 1_000_000 },
                        { category: "Dehydration", value: Number((liveCompleteProject.dehydration as Record<string, unknown> | undefined)?.capex_usd) / 1_000_000 },
                        { category: "Conditioning", value: Number((liveCompleteProject.conditioning as Record<string, unknown> | undefined)?.capex_usd) / 1_000_000 },
                        { category: "Transport", value: Number((liveCompleteProject.transport as Record<string, unknown> | undefined)?.pipeline_capex_usd) / 1_000_000 },
                        { category: "Storage", value: Number((liveCompleteProject.storage as Record<string, unknown> | undefined)?.facility_capex_usd) / 1_000_000 },
                      ].filter((row) => Number.isFinite(row.value) && row.value > 0) : demo.costBreakdown.map((row) => ({ ...row }))}
                      dataKey="value"
                      nameKey="category"
                      innerRadius={56}
                      outerRadius={92}
                      paddingAngle={3}
                    >
                      {(liveCompleteProject ? [
                        "Capture island",
                        "Compression",
                        "Dehydration",
                        "Conditioning",
                        "Transport",
                        "Storage",
                      ] : demo.costBreakdown.map((row) => row.category)).map((category, index) => (
                        <Cell key={category} fill={scenarioColors[index % scenarioColors.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(value) => [`${value} million USD`, "CAPEX"]} />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </Section>
            <Section title="Economics snapshot"><Table headers={["Metric", "Illustrative value", "Unit"]} rows={[
              ["Purchased equipment", liveStatus === "live" ? (livePurchased !== null ? livePurchased.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable") : String(demo.plant.capex.value), liveStatus === "live" ? (livePhase4Status === "ready" ? "USD · CALCULATED" : "USD · BLOCKED") : demo.plant.capex.unit],
              ["Installed CAPEX", liveStatus === "live" ? (liveInstalled !== null ? liveInstalled.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable") : String(demo.plant.capex.value), liveStatus === "live" ? (livePhase4Status === "ready" ? "USD · CALCULATED" : "USD · BLOCKED") : demo.plant.capex.unit],
              ["Fixed OPEX", liveStatus === "live" ? (liveFixedOpex !== null ? liveFixedOpex.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable") : "Unavailable", liveStatus === "live" ? (livePhase4Status === "ready" ? "USD/year" : "USD/year · BLOCKED") : "Unavailable"],
              ["Variable OPEX", liveStatus === "live" ? (liveVariableOpex !== null ? liveVariableOpex.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable") : "Unavailable", liveStatus === "live" ? (livePhase4Status === "ready" ? "USD/year" : "USD/year · BLOCKED") : "Unavailable"],
              ["Annualized CAPEX", liveStatus === "live" ? (liveAnnualized !== null ? liveAnnualized.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable") : "Unavailable", liveStatus === "live" ? (livePhase4Status === "ready" ? "USD/year" : "USD/year · BLOCKED") : "Unavailable"],
              ["Partial-scope annualized CAPEX", livePartialAnnualized !== null ? livePartialAnnualized.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD/year · EXCLUDES REBOILER COST"],
              ["Levelized capture cost", liveStatus === "live" ? (liveCostPerTonne !== null ? liveCostPerTonne.toFixed(2) : "Unavailable") : String(demo.plant.costPerTonne.value), liveStatus === "live" ? (livePhase4Status === "ready" ? "USD/t gross captured" : "USD/t gross captured · BLOCKED") : demo.plant.costPerTonne.unit],
              ["Partial-scope levelized cost", livePartialCostPerTonne !== null ? livePartialCostPerTonne.toFixed(2) : "Unavailable", "USD/t gross captured · EXCLUDES REBOILER COST"],
              ["Capture cost", liveCompleteProject?.capture_cost_per_tonne_usd ? `${Number(liveCompleteProject.capture_cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "ASSUMED/SYNTHETIC capture-island cost"],
              ["Compression cost", liveCompleteProject?.compression?.cost_per_tonne_usd ? `${Number(liveCompleteProject.compression.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "150 bar(a), 4 stages · ASSUMED/SYNTHETIC"],
              ["Dehydration cost", liveCompleteProject?.dehydration?.cost_per_tonne_usd ? `${Number(liveCompleteProject.dehydration.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "ASSUMED/SYNTHETIC ±50%"],
              ["Conditioning cost", liveCompleteProject?.conditioning?.cost_per_tonne_usd ? `${Number(liveCompleteProject.conditioning.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "ASSUMED/SYNTHETIC ±50%"],
              ["Transport cost", liveCompleteProject?.transport?.cost_per_tonne_usd ? `${Number(liveCompleteProject.transport.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "100 km pipeline · ASSUMED/SYNTHETIC ±50%"],
              ["Storage cost", liveCompleteProject?.storage?.cost_per_tonne_usd ? `${Number(liveCompleteProject.storage.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "Synthetic geological storage · ASSUMED/SYNTHETIC ±50%"],
              ["CO2 sales revenue", livePhase4Results.revenue_breakdown?.co2_sales?.value ? `${(Number(livePhase4Results.revenue_breakdown.co2_sales.value) / 1_000_000).toFixed(2)} million USD/year` : "Unavailable", "$80/t; 50% of gross captured tonnes · ASSUMED/SYNTHETIC"],
              ["Carbon-credit revenue", livePhase4Results.revenue_breakdown?.carbon_credits?.value ? `${(Number(livePhase4Results.revenue_breakdown.carbon_credits.value) / 1_000_000).toFixed(2)} million USD/year` : "Unavailable", "$30/t net avoided; 50% eligible · no tonne double count"],
              ["Complete CCUS annual cash flow", liveCompleteProject?.annual_cash_flow_usd ? Number(liveCompleteProject.annual_cash_flow_usd).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD/year · complete synthetic boundary"],
              ["Complete CCUS NPV", liveCompleteProject?.npv_usd ? Number(liveCompleteProject.npv_usd).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD · complete synthetic boundary"],
              ["Complete CCUS IRR", liveCompleteProject?.irr_fraction ? `${(Number(liveCompleteProject.irr_fraction) * 100).toFixed(2)}%` : "Undefined", "Complete-chain IRR requires a sign-changing NPV profile"],
              ["Total installed complete CCUS CAPEX", liveCompleteProject?.total_installed_capex_usd ? Number(liveCompleteProject.total_installed_capex_usd).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD · ASSUMED/SYNTHETIC complete CCUS screening"],
              ["Complete CCUS annual OPEX", liveCompleteProject?.annual_opex_usd ? Number(liveCompleteProject.annual_opex_usd).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD/year · ASSUMED/SYNTHETIC"],
              ["Complete CCUS cost per tonne", liveCompleteProject?.complete_ccus_cost_per_tonne_usd ? Number(liveCompleteProject.complete_ccus_cost_per_tonne_usd).toFixed(2) : "Unavailable", "USD/t gross captured · ASSUMED/SYNTHETIC"],
              ["Capture cost per tonne", liveCompleteProject?.capture_cost_per_tonne_usd ? Number(liveCompleteProject.capture_cost_per_tonne_usd).toFixed(2) : "Unavailable", "USD/t gross captured"],
              ["Transport cost per tonne", liveCompleteProject?.transport?.cost_per_tonne_usd ? `${Number(liveCompleteProject.transport.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "100 km pipeline · ASSUMED/SYNTHETIC ±50%"],
              ["Storage cost per tonne", liveCompleteProject?.storage?.cost_per_tonne_usd ? `${Number(liveCompleteProject.storage.cost_per_tonne_usd).toFixed(2)} USD/t` : "Unavailable", "Synthetic geological storage · ASSUMED/SYNTHETIC ±50%"],
              ["Compression basis", liveCompleteProject?.compression?.discharge_pressure_bar ? `${liveCompleteProject.compression.discharge_pressure_bar} bar(a), ${liveCompleteProject.compression.stages} stages, ${Number(liveCompleteProject.compression.efficiency_fraction) * 100}% efficiency` : "Unavailable", "ASSUMED 150 bar, 4 stages, ±40%"],
              ["Compression power / cost", liveCompleteProject?.compression?.power_kw ? `${Number(liveCompleteProject.compression.power_kw).toLocaleString(undefined, { maximumFractionDigits: 0 })} kW · ${(Number(liveCompleteProject.compression.installed_usd) / 1_000_000).toFixed(2)} million USD installed` : "Unavailable", "ASSUMED/SYNTHETIC ±40%"],
              ["Dehydration / conditioning", liveCompleteProject?.dehydration && liveCompleteProject?.conditioning ? `${(Number(liveCompleteProject.dehydration.capex_usd) / 1_000_000).toFixed(2)} / ${(Number(liveCompleteProject.conditioning.capex_usd) / 1_000_000).toFixed(2)} million USD CAPEX` : "Unavailable", "ASSUMED/SYNTHETIC ±50%"],
              ["Plant lifetime", "20", liveStatus === "live" ? "years · ASSUMED" : "Not specified"],
              ["Complete annual net cash flow", liveCompleteProject?.annual_cash_flow_usd ? Number(liveCompleteProject.annual_cash_flow_usd).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "N/A", "USD/year · complete synthetic revenue less complete annual CCUS cost"],
              ["NPV (20 years)", liveCompleteProject?.npv_usd ? Number(liveCompleteProject.npv_usd).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "N/A", "USD · 8% discount rate · 20-year Base Case"],
              ["IRR", liveCompleteProject?.irr_fraction ? `${(Number(liveCompleteProject.irr_fraction) * 100).toFixed(2)}%` : "N/A", "No sign-changing NPV profile under the synthetic Base Case"],
              ["Simple payback", liveCompleteProject?.simple_payback_years ? `${Number(liveCompleteProject.simple_payback_years).toFixed(2)} years` : "N/A", "Not mathematically achieved in 20 years"],
              ["Discounted payback", liveCompleteProject?.discounted_payback_years ? `${Number(liveCompleteProject.discounted_payback_years).toFixed(2)} years` : "N/A", "Not mathematically achieved at 8%"],
            ]} /></Section>
          <Section title="Synthetic assumptions register" detail="All values below are screening assumptions, not measured plant data.">
            <Table headers={["Input", "Value / unit", "Affected calculations", "Status / uncertainty"]} rows={[
              ["Annual CO2 feed", "1.384 Mt/year", "Capture, capture rate and gross capture basis", "ASSUMED/SYNTHETIC Base Case"],
              ["Gross captured CO2", "1.2456 Mt/year", "Annual capture, stage costs and revenue denominator", "ASSUMED/SYNTHETIC; 90% capture"],
              ["Operating hours", "8,000 h/year", "Annual utilities and financial basis", "ASSUMED/SYNTHETIC"],
              ["Reboiler estimate", "Synthetic kettle surrogate; +/-35%", "Reboiler purchase cost", "ASSUMED/SYNTHETIC"],
              ["Auxiliary pumps", "500 kW; USD 1.5M purchase; 1.35 installed factor", "Pump CAPEX and electricity", "ASSUMED/SYNTHETIC; +/-50%"],
              ["Compression", "150 bar(a); 4 stages; 75% efficiency", "Power, electricity cost, compression CAPEX", "ASSUMED/SYNTHETIC; +/-40%"],
              ["Dehydration", "USD 8/t CAPEX + USD 2/t/year OPEX", "Dehydration CAPEX/OPEX and complete cost", "ASSUMED/SYNTHETIC; +/-50%"],
              ["Conditioning", "USD 12/t CAPEX + USD 1.5/t/year OPEX", "Conditioning CAPEX/OPEX and complete cost", "ASSUMED/SYNTHETIC; +/-50%"],
              ["Transport", "Pipeline; 100 km; USD 25M CAPEX", "Transport OPEX and complete CCUS cost", "ASSUMED/SYNTHETIC; +/-50%"],
              ["Storage", "USD 30M CAPEX; USD 8/t/year OPEX", "Storage and complete CCUS cost", "ASSUMED/SYNTHETIC; +/-50%"],
              ["CO2 sales", "USD 80/t; 50% of gross captured tonnes eligible", "Annual revenue", "ASSUMED/SYNTHETIC; +/-50%"],
              ["Carbon credits", "USD 30/t net avoided; 50% of net avoided tonnes eligible", "Annual revenue; no gross-capture double count", "ASSUMED/SYNTHETIC; +/-50%"],
              ["Owner costs", "10% of pre-owner installed cost", "Total installed CAPEX", "ASSUMED/SYNTHETIC; +/-50%"],
            ]} />
          </Section>
          </div>
        </>
      );
    case "scenarios":
      return <><Section title="Scenario comparison" detail={liveStatus === "live" ? "Independent live engineering scenarios; common-basis validation and per-metric winners are shown." : `All cases use the same ${demo.plant.co2Feed.value} t CO₂/h feed basis; scenario assumptions remain illustrative.`}><ScenarioTable liveEvaluation={liveEvaluation} liveStatus={liveStatus} /></Section><Section title="Captured CO₂ by case"><div className="demo-chart"><ScenarioChart liveEvaluation={liveEvaluation} liveStatus={liveStatus} /></div></Section></>;
    case "reports":
      return <><Section title="Available demo report" detail={liveStatus === "live" ? "PDF and Excel outputs use live backend engineering results plus clearly labeled assumptions." : "PDF and Excel outputs use the centralized presentation fallback dataset."}><ReportDemo onPresentProject={onPresentProject} liveEvaluation={liveEvaluation} liveStatus={liveStatus} /></Section><Section title="Included report sections"><div className="demo-report-sections"><span>01 · Cover page</span><span>02 · Executive summary</span><span>03 · Project design basis</span><span>04 · Technology selection</span><span>05 · Process description & PFD</span><span>06 · Engineering calculations</span><span>07 · Equipment summary</span><span>08 · Energy and utilities</span><span>09 · Economic assessment</span><span>10 · Environmental assessment</span><span>11 · Scenario comparison</span><span>12 · Conclusions & recommendations</span><span>13 · Appendix</span></div></Section></>;
    case "visualization":
      return null;
  }
}

function ScenarioTable({
  liveEvaluation,
  liveStatus,
}: {
  liveEvaluation: PresentationEngineeringEvaluation | null;
  liveStatus: "loading" | "live" | "fallback";
}) {
  if (liveStatus === "live" && liveEvaluation?.scenarios) {
    const comparison = liveEvaluation.scenarios as {
      common_basis?: { valid: boolean; invalid: string[] };
      scenarios?: Array<{
        name: string;
        metrics: Record<string, { value: string | null; unit: string }>;
      }>;
    };
    const rows = (comparison.scenarios ?? []).map((scenario) => {
      const metric = (key: string) => {
        const value = scenario.metrics[key]?.value;
        const unit = scenario.metrics[key]?.unit ?? "";
        return value === null || value === undefined ? "Unavailable" : `${Number(value).toLocaleString(undefined, { maximumSignificantDigits: 7 })} ${unit}`;
      };
      return [
        scenario.name,
        metric("captured_co2_tonne_h"),
        metric("annual_gross_capture_tonnes"),
        metric("reboiler_duty_gj_h"),
        metric("installed_capex_usd"),
        metric("annual_opex_usd"),
        metric("cost_per_tonne_captured_usd"),
      ];
    });
    return (
      <>
        {comparison.common_basis?.valid === false && (
          <div className="process-error">
            Common basis invalid: {comparison.common_basis.invalid.join("; ")}
          </div>
        )}
        <Table
          headers={["Operating case", "Captured flow", "Annual captured", "Reboiler duty", "Installed CAPEX", "Annual OPEX", "Capture cost"]}
          rows={rows}
        />
      </>
    );
  }
  return <Table headers={["Operating case", "Capture efficiency", "Captured flow", "Annual captured", "Regeneration duty", "CAPEX", "OPEX", "Capture cost"]} rows={demo.scenarios.map((row) => [row.name, `${row.capture}%`, `${row.captured} t/h`, `${row.annual.toLocaleString()} t/year`, `${row.thermal} GJ/t`, `${row.capex} million USD`, `${row.opex} million USD/year`, `${row.cost} USD/t`])} />;
}

export default function PresentationDemo({
  page,
  onNavigate,
}: {
  page: PresentationPage;
  onNavigate: (page: PresentationPage) => void;
}) {
  const heading = headings[page];
  const [presenting, setPresenting] = useState(false);
  const [liveEvaluation, setLiveEvaluation] = useState<PresentationEngineeringEvaluation | null>(null);
  const [liveStatus, setLiveStatus] = useState<"loading" | "live" | "fallback">("loading");
  useEffect(() => {
    let active = true;
    evaluatePresentationEngineering(
      createPresentationDemoSnapshot(0.90, 3.6),
      createPresentationDemoScenarioList(),
    ).then((evaluation) => {
      if (active) {
        setLiveEvaluation(evaluation);
        setLiveStatus("live");
      }
    }).catch(() => {
      if (active) setLiveStatus("fallback");
    });
    return () => {
      active = false;
    };
  }, []);
  if (presenting) {
    return <DemoFinalProjectPresentation onClose={() => setPresenting(false)} />;
  }
  return (
    <section className="presentation-demo" aria-label={`${heading.title} presentation demo`}>
      <div className="demo-disclaimer">
        <span className="demo-disclaimer__mark">i</span>
        <strong>{DEMO_DISCLAIMER}</strong>
        <span>
          {liveStatus === "live"
            ? "LIVE ENGINEERING RESULTS · assumptions remain visibly classified"
            : liveStatus === "loading"
              ? "Connecting to engineering calculation API…"
              : "PRESENTATION-DATA FALLBACK · not a live calculation"}
        </span>
      </div>
      <header className="demo-page-intro">
        <div><span>{heading.eyebrow}</span><h2>{heading.title}</h2><p>{heading.summary}</p></div>
        <div className="demo-project-chip"><span className="demo-project-chip__dot" /><div><strong>{demo.plant.name}</strong><small>{demo.plant.basis}</small></div></div>
      </header>
      <DemoContent
        page={page}
        onNavigate={onNavigate}
        onPresentProject={() => setPresenting(true)}
        liveEvaluation={liveEvaluation}
        liveStatus={liveStatus}
      />
    </section>
  );
}
