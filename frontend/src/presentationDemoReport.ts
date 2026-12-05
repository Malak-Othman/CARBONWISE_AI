import { DEMO_DISCLAIMER, presentationDemo as demo } from "./presentationDemoData.ts";
import type { PresentationEngineeringEvaluation } from "./api";

const PAGE_WIDTH = 612;
const PAGE_HEIGHT = 792;
const LEFT = 48;
const RIGHT = 564;
const CONTENT_WIDTH = RIGHT - LEFT;

type PdfPage = {
  commands: string[];
  y: number;
  section: string;
};

type LiveStatus = "loading" | "live" | "fallback";

function livePhaseResults(
  live: PresentationEngineeringEvaluation | null,
  phase: "phase1_phase2" | "phase3" | "phase4",
): Record<string, unknown> {
  if (!live) return {};
  const record = live[phase] as Record<string, unknown> | undefined;
  return record?.results && typeof record.results === "object"
    ? record.results as Record<string, unknown>
    : {};
}

function liveNumber(
  live: PresentationEngineeringEvaluation | null,
  phase: "phase1_phase2" | "phase3" | "phase4",
  key: string,
): number | null {
  const value = livePhaseResults(live, phase)[key];
  const number = typeof value === "number" ? value : Number(value);
  return Number.isFinite(number) ? number : null;
}

function pdfText(value: string): string {
  return value
    .replace(/CO₂/g, "CO2")
    .replace(/₂/g, "2")
    .replace(/°/g, " deg ")
    .replace(/[–—]/g, "-")
    .replace(/·/g, "|")
    .replace(/×/g, "x")
    .replace(/≥/g, ">=")
    .replace(/≤/g, "<=")
    .replace(/[^\x20-\x7E]/g, "")
    .replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(")
    .replace(/\)/g, "\\)");
}

function wrapText(text: string, limit: number): string[] {
  const words = text.split(/\s+/);
  const lines: string[] = [];
  let line = "";
  for (const word of words) {
    if (line && `${line} ${word}`.length > limit) {
      lines.push(line);
      line = word;
    } else {
      line = line ? `${line} ${word}` : word;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function formatNumber(value: number): string {
  return value.toLocaleString("en-US");
}

export function createPresentationDemoPdf(
  live: PresentationEngineeringEvaluation | null = null,
  liveStatus: LiveStatus = "fallback",
): ArrayBuffer {
  const pages: PdfPage[] = [];
  let current!: PdfPage;
  const liveCaptured = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "captured_co2_tonne_h")
    : null;
  const liveResidual = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "residual_co2_tonne_h")
    : null;
  const liveAnnual = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "annual_gross_capture_tonnes")
    : null;
  const liveDuty = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "reboiler_duty_gj_h")
    : null;
  const liveThermal = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "thermal_power_mw")
    : null;
  const liveInstalled = liveStatus === "live"
    ? liveNumber(live, "phase4", "installed_capex_usd")
    : null;
  const liveAnnualOpex = liveStatus === "live"
    ? liveNumber(live, "phase4", "annual_opex_usd")
    : null;
  const liveCostPerTonne = liveStatus === "live"
    ? liveNumber(live, "phase4", "cost_per_tonne_captured_usd")
    : null;
  const liveNetAvoided = liveStatus === "live"
    ? liveNumber(live, "phase4", "net_avoided_tonnes_per_year")
    : null;
  const liveFeedKgS = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "co2_feed_mass_flow_kg_s")
    : null;
  const liveFeedTonneH = liveFeedKgS !== null ? liveFeedKgS * 3.6 : null;
  const liveAnnualCashFlow = liveStatus === "live"
    ? liveNumber(live, "phase4", "annual_cash_flow_usd")
    : null;
  const liveNpv = liveStatus === "live"
    ? liveNumber(live, "phase4", "npv_usd")
    : null;
  const liveIrr = liveStatus === "live"
    ? liveNumber(live, "phase4", "irr_fraction")
    : null;
  const liveSimplePayback = liveStatus === "live"
    ? liveNumber(live, "phase4", "simple_payback_years")
    : null;
  const liveDiscountedPayback = liveStatus === "live"
    ? liveNumber(live, "phase4", "discounted_payback_years")
    : null;
  const livePurchased = liveStatus === "live"
    ? liveNumber(live, "phase4", "purchased_equipment_cost_usd")
    : null;
  const livePartialInstalled = liveStatus === "live"
    ? liveNumber(live, "phase4", "partial_installed_capex_available_scope_usd")
    : null;
  const livePartialCostPerTonne = liveStatus === "live"
    ? liveNumber(live, "phase4", "partial_scope_cost_per_tonne_captured_usd")
    : null;
  const liveSpecificDuty = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "specific_regeneration_duty_gj_per_tonne")
    : null;
  const livePhase4Results =
    liveStatus === "live" && live
      ? (((live.phase4 as Record<string, unknown> | undefined)?.results as Record<string, unknown> | undefined) ?? {})
      : {};
  const liveCompleteProject =
    livePhase4Results.complete_project && typeof livePhase4Results.complete_project === "object"
      ? livePhase4Results.complete_project as Record<string, unknown>
      : null;

  function raw(command: string) {
    current.commands.push(command);
  }

  function text(value: string, x: number, y: number, size = 9, bold = false, color = "253650") {
    raw(`BT /${bold ? "F2" : "F1"} ${size} Tf 0.239 0.337 0.478 rg 1 0 0 1 ${x.toFixed(2)} ${y.toFixed(2)} Tm (${pdfText(value)}) Tj ET`);
    if (color !== "253650") {
      current.commands[current.commands.length - 1] = current.commands[current.commands.length - 1]
        .replace("0.239 0.337 0.478 rg", `#${color}`);
      const [r, g, b] = [0, 2, 4].map((offset) => parseInt(color.slice(offset, offset + 2), 16) / 255);
      current.commands[current.commands.length - 1] = current.commands[current.commands.length - 1]
        .replace(`#${color}`, `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} rg`);
    }
  }

  function rectangle(x: number, y: number, width: number, height: number, fill: string, stroke?: string) {
    const [r, g, b] = [0, 2, 4].map((offset) => parseInt(fill.slice(offset, offset + 2), 16) / 255);
    raw(`${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} rg ${x} ${y} ${width} ${height} re ${stroke ? "B" : "f"}`);
  }

  function line(x1: number, y1: number, x2: number, y2: number, color = "CBD5E1", width = 1) {
    const [r, g, b] = [0, 2, 4].map((offset) => parseInt(color.slice(offset, offset + 2), 16) / 255);
    raw(`${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} RG ${width} w ${x1} ${y1} m ${x2} ${y2} l S`);
  }

  function startPage(section: string, cover = false) {
    current = { commands: [], y: cover ? 0 : 738, section };
    pages.push(current);
    if (cover) return;
    rectangle(0, 754, PAGE_WIDTH, 38, "142640");
    text("CARBONWISE", LEFT, 768, 11, true, "FFFFFF");
    text(section.toUpperCase(), RIGHT - section.length * 4.3, 768, 8, true, "DCE7F5");
    line(LEFT, 39, RIGHT, 39, "C8D2DF", 0.7);
    current.y = 737;
  }

  function nextPage(section = current.section) {
    startPage(section);
  }

  function ensureSpace(height: number) {
    if (current.y - height < 54) nextPage();
  }

  function section(title: string, description?: string) {
    ensureSpace(description ? 48 : 34);
    current.y -= 9;
    text(title, LEFT, current.y, 15, true, "19375E");
    line(LEFT, current.y - 7, RIGHT, current.y - 7, "315EE8", 1.5);
    current.y -= 24;
    if (description) paragraph(description, 8.5, "64748B");
  }

  function paragraph(value: string, size = 9, _color = "64748B") {
    const limit = Math.floor(CONTENT_WIDTH / (size * 0.51));
    const lines = wrapText(value, limit);
    ensureSpace(lines.length * (size + 4) + 4);
    for (const row of lines) {
      text(row, LEFT, current.y, size, false, _color);
      current.y -= size + 4;
    }
    current.y -= 4;
  }

  function bullet(value: string) {
    const lines = wrapText(value, 96);
    ensureSpace(lines.length * 13 + 3);
    text("-", LEFT + 2, current.y, 9, true, "315EE8");
    lines.forEach((row, index) => text(row, LEFT + 14, current.y - index * 12, 8.5, false, "42536B"));
    current.y -= lines.length * 12 + 3;
  }

  function table(headers: string[], rows: Array<Array<string | number>>, widths?: number[]) {
    const columnWidths = widths ?? headers.map(() => CONTENT_WIDTH / headers.length);
    const rowHeightFor = (values: Array<string | number>) => Math.max(
      1,
      ...values.map((value, index) =>
        wrapText(String(value), Math.max(8, Math.floor(columnWidths[index] / 4.1))).length,
      ),
    ) * 9 + 8;

    function drawHeader() {
      rectangle(LEFT, current.y - 20, CONTENT_WIDTH, 20, "19375E");
      let x = LEFT;
      headers.forEach((header, index) => {
        text(header, x + 5, current.y - 13, 7.4, true, "FFFFFF");
        x += columnWidths[index];
      });
      current.y -= 20;
    }

    ensureSpace(28);
    drawHeader();
    rows.forEach((row, rowIndex) => {
      const values = headers.map((_, index) => String(row[index] ?? ""));
      const height = rowHeightFor(values);
      if (current.y - height < 54) {
        nextPage();
        drawHeader();
      }
      if (rowIndex % 2 === 0) rectangle(LEFT, current.y - height, CONTENT_WIDTH, height, "F1F5F9");
      let x = LEFT;
      values.forEach((value, index) => {
        const lines = wrapText(value, Math.max(8, Math.floor(columnWidths[index] / 4.1)));
        lines.forEach((rowText, lineIndex) => text(rowText, x + 5, current.y - 12 - lineIndex * 9, 7.2, false, "334155"));
        x += columnWidths[index];
      });
      line(LEFT, current.y - height, RIGHT, current.y - height, "D9E1EA", 0.45);
      current.y -= height;
    });
    current.y -= 10;
  }

  function metric(label: string, value: string, x: number, y: number, width: number) {
    rectangle(x, y - 53, width, 53, "F1F5F9");
    text(label.toUpperCase(), x + 9, y - 15, 7, true, "64748B");
    text(value, x + 9, y - 34, 11, true, "19375E");
  }

  function drawProcessDiagram() {
    ensureSpace(218);
    const x = LEFT + 5;
    const y = current.y - 190;
    rectangle(x, y, CONTENT_WIDTH - 10, 174, "F8FAFC");
    const boxY = y + 71;
    const equipment = [
      { center: x + 42, label: "GAS COOLER", tag: "E-101", width: 54, height: 31, y: boxY },
      { center: x + 124, label: "ABSORBER", tag: "T-101", width: 48, height: 64, y: boxY },
      { center: x + 207, label: "LEAN/RICH HX", tag: "E-102", width: 60, height: 31, y: boxY },
      { center: x + 293, label: "STRIPPER", tag: "T-201", width: 48, height: 64, y: boxY },
      { center: x + 375, label: "CONDENSER", tag: "E-202", width: 58, height: 31, y: boxY + 43 },
      { center: x + 455, label: "CO2 DRUM", tag: "V-301", width: 54, height: 38, y: boxY },
      { center: x + 207, label: "SOLVENT PUMP", tag: "P-101", width: 58, height: 27, y: boxY - 54 },
      { center: x + 293, label: "REBOILER", tag: "E-201", width: 58, height: 27, y: boxY - 54 },
    ];
    const gasColor = "3978B9";
    const solventColor = "16856E";
    const productColor = "D28A2E";
    const route = (points: Array<[number, number]>, color: string) => {
      for (let index = 0; index < points.length - 1; index += 1) {
        line(points[index][0], points[index][1], points[index + 1][0], points[index + 1][1], color, 2.6);
      }
      const [x0, y0] = points[points.length - 2];
      const [x1, y1] = points[points.length - 1];
      const angle = Math.atan2(y1 - y0, x1 - x0);
      const arrowLength = 5;
      line(x1, y1, x1 - arrowLength * Math.cos(angle - 0.55), y1 - arrowLength * Math.sin(angle - 0.55), color, 1.6);
      line(x1, y1, x1 - arrowLength * Math.cos(angle + 0.55), y1 - arrowLength * Math.sin(angle + 0.55), color, 1.6);
    };
    route([[x + 2, boxY], [x + 15, boxY]], gasColor);
    route([[x + 69, boxY], [x + 100, boxY]], gasColor);
    route([[x + 124, boxY + 32], [x + 124, boxY + 58], [x + 191, boxY + 58]], gasColor);
    route([[x + 124, boxY - 32], [x + 124, boxY - 51], [x + 177, boxY - 51], [x + 177, boxY]], solventColor);
    route([[x + 237, boxY], [x + 269, boxY]], solventColor);
    route([[x + 293, boxY - 32], [x + 293, boxY - 72], [x + 236, boxY - 72], [x + 236, boxY - 54]], solventColor);
    route([[x + 178, boxY - 54], [x + 124, boxY - 54], [x + 124, boxY + 32]], solventColor);
    route([[x + 293, boxY + 32], [x + 293, boxY + 43], [x + 346, boxY + 43]], productColor);
    route([[x + 404, boxY + 43], [x + 428, boxY + 43], [x + 428, boxY + 18]], productColor);
    route([[x + 482, boxY], [x + 499, boxY]], productColor);
    route([[x + 293, boxY - 32], [x + 293, boxY - 40]], "D28A2E");
    equipment.forEach((item) => {
      const boxX = item.center - item.width / 2;
      const boxYValue = item.y - item.height / 2;
      rectangle(boxX, boxYValue, item.width, item.height, item.height > 50 ? "DCE5EC" : "E8EEF3");
      line(boxX, boxYValue, boxX + item.width, boxYValue, "64748B", 0.8);
      text(item.tag, item.center - item.tag.length * 1.8, item.y + 3, 6.5, true, "19375E");
      text(item.label, item.center - item.label.length * 1.5, boxYValue - 9, 4.8, true, "42536B");
    });
    text("S-101 FLUE GAS", x + 2, boxY + 15, 6.4, false, "3978B9");
    text("S-103 TREATED GAS TO STACK", x + 126, boxY + 69, 6.2, false, "3978B9");
    text("S-201 RICH / S-202 LEAN MEA", x + 130, boxY - 66, 6.2, false, "16856E");
    text("S-104 CO2 PRODUCT", x + 416, boxY + 62, 6.2, false, "D28A2E");
    text("Conceptual flow diagram | process details and equipment sizing unavailable", x + 15, y + 13, 7, false, "64748B");
    current.y = y - 12;
  }

  function drawScenarioChart() {
    ensureSpace(172);
    const chartX = LEFT + 35;
    const chartY = current.y - 140;
    const chartHeight = 100;
    const liveComparison = liveStatus === "live" && live?.scenarios
      ? live.scenarios as { scenarios?: Array<{ name: string; metrics: Record<string, { value: string | null }> }> }
      : null;
    const chartScenarios = liveComparison?.scenarios
      ? liveComparison.scenarios.map((scenario) => ({
          name: scenario.name,
          captured: Number(scenario.metrics.captured_co2_tonne_h?.value),
        })).filter((scenario) => Number.isFinite(scenario.captured))
      : demo.scenarios.map((scenario) => ({ name: scenario.name, captured: scenario.captured }));
    const maximum = Math.max(...chartScenarios.map((scenario) => scenario.captured)) * 1.1;
    line(chartX, chartY, chartX, chartY + chartHeight, "64748B", 0.8);
    line(chartX, chartY, RIGHT - 15, chartY, "64748B", 0.8);
    [0, 0.5, 1].forEach((ratio) => {
      const y = chartY + chartHeight * ratio;
      line(chartX, y, RIGHT - 15, y, "E2E8F0", 0.5);
      text(`${(maximum * ratio).toFixed(0)} t/h`, LEFT, y - 2, 6.5, false, "64748B");
    });
    const colors = ["9AABC4", "315EE8", "2C9B82"];
    chartScenarios.forEach((scenario, index) => {
      const barWidth = 68;
      const gap = 82;
      const x = chartX + 52 + index * gap;
      const height = scenario.captured / maximum * chartHeight;
      rectangle(x, chartY, barWidth, height, colors[index]);
      text(`${scenario.captured.toFixed(2)} t/h`, x - 2, chartY + height + 5, 7, true, "253650");
      text(scenario.name, x - 9, chartY - 14, 7, false, "42536B");
    });
    current.y = chartY - 35;
  }

  const today = new Date().toISOString().slice(0, 10);
  startPage("Cover", true);
  rectangle(0, 515, PAGE_WIDTH, 277, "142640");
  text("CARBONWISE", 52, 738, 16, true, "FFFFFF");
  text("PRELIMINARY CCUS ENGINEERING DESIGN", 52, 652, 10, true, "AFC6E5");
  text("& TECHNO-ECONOMIC ASSESSMENT", 52, 636, 10, true, "AFC6E5");
  text("Illustrative Cement Plant", 52, 574, 26, true, "FFFFFF");
  text("CO2 Capture Project", 52, 541, 26, true, "FFFFFF");
  rectangle(52, 454, 508, 34, "F5D778");
  text("ILLUSTRATIVE DEMO - NOT VERIFIED PLANT DATA", 65, 467, 10, true, "26374B");
  text(`Report date: ${today}`, 52, 418, 10, false, "42536B");
  text(`Project basis: ${demo.plant.name} | ${demo.plant.basis}`, 52, 396, 9, false, "42536B");
  text("Prepared as a conceptual presentation document. No values are verified plant measurements.", 52, 365, 8, false, "64748B");
  metric("Annual captured", `${formatNumber(demo.plant.annualCaptured.value)} t CO2/y`, 52, 304, 156);
  metric("Capture target", `${demo.plant.captureEfficiency.value}%`, 228, 304, 156);
  metric("Conceptual CAPEX", `${demo.plant.capex.value} million USD`, 404, 304, 156);
  text("Conceptual only | Not for design, procurement, permitting, or construction", 52, 75, 8, true, "8A4B18");

  startPage("Executive summary");
  section("01 | Executive Summary");
  paragraph(`This preliminary concept assesses aqueous monoethanolamine (MEA) post-combustion capture for a fictional cement facility. The stated basis is ${formatNumber(demo.plant.cementCapacity.value)} ${demo.plant.cementCapacity.unit}, operating ${formatNumber(demo.plant.operatingHours.value)} ${demo.plant.operatingHours.unit}. The illustrative target is ${demo.plant.captureEfficiency.value}% capture, equivalent to ${demo.plant.co2Captured.value} ${demo.plant.co2Captured.unit} and ${formatNumber(demo.plant.annualCaptured.value)} ${demo.plant.annualCaptured.unit}.`);
  paragraph(`The flue-gas basis is ${formatNumber(demo.plant.flueGasFlow.value)} ${demo.plant.flueGasFlow.unit} at ${demo.plant.co2Fraction.value} ${demo.plant.co2Fraction.unit}, with a stated CO2 feed of ${demo.plant.co2Feed.value} ${demo.plant.co2Feed.unit}. Indicative regeneration duty is ${demo.plant.regenerationDuty.value} ${demo.plant.regenerationDuty.unit}; conceptual cost indicators are ${demo.plant.capex.value} ${demo.plant.capex.unit} CAPEX and ${demo.plant.opex.value} ${demo.plant.opex.unit} OPEX.`);
  paragraph("These figures are illustrative presentation inputs and arithmetic summaries, not independently validated process simulation results, vendor estimates, or a bankable engineering assessment.");
  table(["Indicator", "Illustrative value", "Basis"], [
    ["Capture technology", "Aqueous MEA absorption", "Post-combustion concept"],
    ["Captured CO2", `${demo.plant.co2Captured.value} t/h | ${formatNumber(demo.plant.annualCaptured.value)} t/y`, "90% target; 8,000 h/y"],
    ["Net avoided CO2", `${formatNumber(demo.plant.annualAvoided.value)} t/y`, "Demo environmental boundary"],
    ["Thermal regeneration", `${demo.plant.thermalDuty.value} GJ/h`, `${demo.plant.regenerationDuty.value} GJ/t captured`],
    ["Economics", `${demo.plant.capex.value} million USD CAPEX`, "Conceptual screening only"],
  ], [125, 190, 201]);
  section("02 | Project Design Basis");
  table(["Parameter", "Value", "Classification"], [
    ["Cement capacity", `${formatNumber(demo.plant.cementCapacity.value)} ${demo.plant.cementCapacity.unit}`, "Illustrative basis"],
    ["Operating schedule", `${formatNumber(demo.plant.operatingHours.value)} ${demo.plant.operatingHours.unit}`, "Assumption"],
    ["Flue-gas flow", `${formatNumber(demo.plant.flueGasFlow.value)} ${demo.plant.flueGasFlow.unit}`, "Illustrative input"],
    ["CO2 feed rate", `${demo.plant.co2Feed.value} ${demo.plant.co2Feed.unit}`, "Illustrative input"],
    ["MEA concentration", `${demo.plant.meaConcentration.value} ${demo.plant.meaConcentration.unit}`, "Selected demo basis"],
    ["Absorber pressure", `${demo.operating[2].value} ${demo.operating[2].unit}`, "Illustrative condition"],
    ["Stripper pressure", `${demo.operating[5].value} ${demo.operating[5].unit}`, "Illustrative condition"],
  ], [145, 178, 193]);
  table(["Flue-gas component", "Value", "Unit / basis"], demo.composition.map((item) => [item.component, item.value, item.unit]), [174, 90, 252]);
  paragraph("Data provenance: a fictional, internally curated frontend presentation dataset. No workbook, plant historian, vendor package, or independently reviewed source is represented. Moisture is reported on a wet basis; dry species are reported on a dry basis.", 8);

  startPage("Technology and process");
  section("03 | Technology Selection");
  paragraph("Aqueous MEA chemical absorption is selected as the illustrative post-combustion configuration because it is a recognizable conventional solvent route for a dilute CO2-containing flue-gas stream. This selection is a demonstration basis, not a site-specific technology qualification.");
  table(["Option", "Readiness context", "Fit", "Basis / limitation"], demo.technology.map((item) => [item.option, item.readiness, item.fit, item.note]), [130, 105, 78, 195]);
  paragraph(`The selected solvent is ${demo.plant.meaConcentration.value} ${demo.plant.meaConcentration.unit} aqueous MEA. Material candidates include ${demo.materials.map((item) => item.material).join(", ")}. Scores are illustrative screening indicators only; corrosion qualification, degradation, oxygen exposure, metallurgy review, and vendor material specifications are not available in the current demo dataset.`);
  section("04 | Process Description");
  [
    "Flue gas is represented as entering a conceptual conditioning/cooling step before contacting the solvent in absorber T-101.",
    "Treated gas exits the absorber to a stack; treated-gas composition and emissions measurement are not available in the current demo dataset.",
    "Lean MEA contacts the gas counter-currently and absorbs CO2. Rich solvent leaves the absorber and passes through a conceptual lean/rich heat-recovery exchanger.",
    "The rich solvent enters stripper T-201, where thermal input to reboiler E-201 regenerates the solvent and releases a CO2-rich overhead stream.",
    "Overhead cooling/condensation and product separation are represented conceptually before the CO2 product drum. Product purity, pressure, and conditioning design are not available in the current demo dataset.",
    "Regenerated lean solvent returns through heat recovery and circulation equipment to the absorber, completing the conceptual solvent loop.",
  ].forEach(bullet);
  paragraph("Stream flow rates, detailed compositions, pipe diameters, control schemes, and hydraulic profiles are not available in the current demo dataset.");
  drawProcessDiagram();

  startPage("Engineering calculations");
  section("05 | Engineering Calculations");
  paragraph("The equations below document arithmetic relationships applied to the illustrative inputs. They do not constitute a validated mass-transfer, hydraulic, thermal, or equipment-sizing model.");
  const computedCaptured = liveCaptured ?? demo.plant.co2Feed.value * demo.plant.captureEfficiency.value / 100;
  const computedResidual = liveResidual ?? demo.plant.co2Feed.value - computedCaptured;
  const computedAnnual = liveAnnual ?? computedCaptured * demo.plant.operatingHours.value;
  const thermalCheck = liveDuty ?? computedCaptured * demo.plant.regenerationDuty.value;
  table(["Calculation", "Equation / inputs", "Result"], [
    ["CO2 captured", `${demo.plant.co2Feed.value} t/h x ${demo.plant.captureEfficiency.value}%`, `${computedCaptured.toFixed(2)} t/h`],
    ["Residual CO2", `${demo.plant.co2Feed.value} - ${computedCaptured.toFixed(2)} t/h`, `${computedResidual.toFixed(2)} t/h`],
    ["Annual captured", `${computedCaptured.toFixed(2)} t/h x ${formatNumber(demo.plant.operatingHours.value)} h/y`, `${formatNumber(computedAnnual)} t/y`],
    ["Thermal duty check", `${computedCaptured.toFixed(2)} t/h x ${demo.plant.regenerationDuty.value} GJ/t`, `${thermalCheck.toFixed(1)} GJ/h`],
    ["Specific electricity", `${formatNumber(demo.plant.electricity.value)} kWh/h / ${computedCaptured.toFixed(2)} t/h`, `${(demo.plant.electricity.value / computedCaptured).toFixed(1)} kWh/t captured`],
  ], [121, 251, 136]);
  paragraph(
    liveStatus === "live"
      ? `Live Phase 1-2 results: CO2 feed ${liveFeedTonneH !== null ? liveFeedTonneH.toFixed(2) : demo.plant.co2Feed.value} t/h, captured ${computedCaptured.toFixed(2)} t/h, residual ${computedResidual.toFixed(2)} t/h, and annual gross capture ${formatNumber(computedAnnual)} t/y. Assumed operating and duty inputs remain visibly classified.`
      : `Presentation-data fallback: CO2 feed ${demo.plant.co2Feed.value} t/h, captured ${demo.plant.co2Captured.value} t/h, residual ${demo.plant.co2Residual.value} t/h, and annual captured ${formatNumber(demo.plant.annualCaptured.value)} t/y. These fallback values are not live calculations.`,
  );
  section("06 | Equipment Summary");
  table(["Tag", "Equipment / function", "Design basis / status"], demo.equipment.map((item) => [
    item.tag,
    `${item.name} | ${item.type}`,
    `${item.duty}. ${item.design}`,
  ]), [72, 196, 240]);
  paragraph("Preliminary dimensions, design pressure, materials, nozzle schedules, equipment weights, and vendor sizing are not available in the current demo dataset. Equipment illustrations are conceptual and are not construction-ready.");

  startPage("Utilities and economics");
  section("07 | Energy and Utilities");
  table(["Utility / indicator", "Illustrative value", "Basis and status"], [
    ["Thermal regeneration duty", liveDuty !== null ? `${liveDuty.toFixed(1)} GJ/h` : `${demo.plant.thermalDuty.value} GJ/h`, liveStatus === "live" ? "Live Phase 2 calculation" : "Presentation-data fallback"],
    ["Specific regeneration", liveSpecificDuty !== null ? `${liveSpecificDuty.toFixed(2)} GJ/t CO2` : `${demo.plant.regenerationDuty.value} GJ/t CO2`, liveStatus === "live" ? "Live Phase 2 input · ASSUMED" : "Indicative assumption"],
    ["Electricity", `${formatNumber(demo.plant.electricity.value)} kWh/h`, "Illustrative load; breakdown unavailable"],
    ["Cooling water", `${formatNumber(demo.plant.coolingWater.value)} m3/h`, "Illustrative circulation; temperatures unavailable"],
    ["Cooling duty", "50 MW", "Explicit condenser design duty; 25-35°C water rise"],
    ["Steam pressure / condensate return", "Not available in current demo dataset", "Utility system not specified"],
  ], [155, 163, 190]);
  paragraph(`Thermal energy basis: ${demo.plant.thermalDuty.value} GJ/h at the base case. The duty is not a detailed reboiler simulation result. Utility emissions are shown separately in the environmental indicators.`);
  section("08 | Economic Assessment");
  table(["Economic metric", "Live / fallback value", "Basis / limitation"], [
    ["Purchased equipment", livePurchased !== null ? `${(livePurchased / 1_000_000).toFixed(2)} million USD` : "Blocked", liveStatus === "live" ? "Valid-correlation available-scope subtotal; reboiler excluded" : "Presentation-data fallback"],
  ], [203, 151, 154]);
  table(["Economic metric", "Value", "Basis / limitation"], [
    ["Available-scope installed CAPEX", liveStatus === "live" ? (livePartialInstalled !== null ? `${(livePartialInstalled / 1_000_000).toFixed(2)} million USD` : "Unavailable") : `${demo.plant.capex.value} ${demo.plant.capex.unit}`, "Available calculated scope; excludes the synthetic reboiler substitute from legacy partial view"],
    ["Total complete CCUS CAPEX", liveCompleteProject?.total_installed_capex_usd ? `${(Number(liveCompleteProject.total_installed_capex_usd) / 1_000_000).toFixed(2)} million USD` : "Unavailable", "ASSUMED/SYNTHETIC complete-chain Base Case"],
    ["Complete CCUS annual OPEX", liveCompleteProject?.annual_opex_usd ? `${(Number(liveCompleteProject.annual_opex_usd) / 1_000_000).toFixed(2)} million USD/year` : "Unavailable", "ASSUMED/SYNTHETIC complete-chain Base Case"],
    ["Complete CCUS cost per tonne", liveCompleteProject?.complete_ccus_cost_per_tonne_usd ? `${Number(liveCompleteProject.complete_ccus_cost_per_tonne_usd).toFixed(2)} USD/t gross captured` : "Unavailable", "ASSUMED/SYNTHETIC complete-chain Base Case"],
    ["Partial-scope cost per tonne", livePartialCostPerTonne !== null ? `${livePartialCostPerTonne.toFixed(2)} USD/t gross captured` : "Unavailable", "Available items only; not a full capture-island cost"],
    ["Total complete CCUS CAPEX", liveCompleteProject?.total_installed_capex_usd ? `${(Number(liveCompleteProject.total_installed_capex_usd) / 1_000_000).toFixed(2)} million USD` : "Unavailable", "ASSUMED/SYNTHETIC complete-chain screening"],
    ["Complete CCUS annual OPEX", liveCompleteProject?.annual_opex_usd ? `${(Number(liveCompleteProject.annual_opex_usd) / 1_000_000).toFixed(2)} million USD/year` : "Unavailable", "ASSUMED/SYNTHETIC complete-chain screening"],
    ["Complete CCUS cost per tonne", liveCompleteProject?.complete_ccus_cost_per_tonne_usd ? `${Number(liveCompleteProject.complete_ccus_cost_per_tonne_usd).toFixed(2)} USD/t gross captured` : "Unavailable", "ASSUMED/SYNTHETIC complete-chain screening"],
    ["Compression", liveCompleteProject?.compression ? `${liveCompleteProject.compression.discharge_pressure_bar} bar(a), ${liveCompleteProject.compression.stages} stages, ${Number(liveCompleteProject.compression.power_kw).toLocaleString(undefined, { maximumFractionDigits: 0 })} kW` : "Not supplied", "ASSUMED/SYNTHETIC ±40%; 150 bar(a), 4 stages"],
    ["Dehydration", liveCompleteProject?.dehydration ? `${(Number(liveCompleteProject.dehydration.capex_usd) / 1_000_000).toFixed(2)} million USD CAPEX; ${(Number(liveCompleteProject.dehydration.annual_opex_usd) / 1_000_000).toFixed(2)} million USD/year OPEX` : "Not supplied", "ASSUMED/SYNTHETIC ±50%"],
    ["Conditioning", liveCompleteProject?.conditioning ? `${(Number(liveCompleteProject.conditioning.capex_usd) / 1_000_000).toFixed(2)} million USD CAPEX; ${(Number(liveCompleteProject.conditioning.annual_opex_usd) / 1_000_000).toFixed(2)} million USD/year OPEX` : "Not supplied", "ASSUMED/SYNTHETIC ±50%"],
    ["Transport", liveCompleteProject?.transport ? `${liveCompleteProject.transport.distance_km} km pipeline; ${(Number(liveCompleteProject.transport.pipeline_capex_usd) / 1_000_000).toFixed(2)} million USD CAPEX` : "Not supplied", "ASSUMED/SYNTHETIC ±50%"],
    ["Storage", liveCompleteProject?.storage ? `${(Number(liveCompleteProject.storage.facility_capex_usd) / 1_000_000).toFixed(2)} million USD CAPEX; ${(Number(liveCompleteProject.storage.annual_opex_usd) / 1_000_000).toFixed(2)} million USD/year OPEX` : "Not supplied", "Synthetic geological storage · ASSUMED/SYNTHETIC ±50%"],
    ["Currency", "USD", "Demo cost basis"],
    ["Plant lifetime", "20 years", "ASSUMED presentation basis"],
    ["Discount rate", "8%", "ASSUMED presentation basis"],
    ["Annual net cash flow", liveCompleteProject?.annual_cash_flow_usd ? `${(Number(liveCompleteProject.annual_cash_flow_usd) / 1_000_000).toFixed(2)} million USD/year` : "N/A", "Complete synthetic Base Case: revenue less complete annual CCUS cost"],
    ["NPV", liveCompleteProject?.npv_usd ? `${(Number(liveCompleteProject.npv_usd) / 1_000_000).toFixed(2)} million USD` : "N/A", "20 years; 8% discount rate"],
    ["IRR", liveCompleteProject?.irr_fraction ? `${(Number(liveCompleteProject.irr_fraction) * 100).toFixed(2)}%` : "N/A", "No sign-changing NPV profile"],
    ["Simple payback", liveCompleteProject?.simple_payback_years ? `${Number(liveCompleteProject.simple_payback_years).toFixed(2)} years` : "N/A", "Not achieved within 20 years"],
    ["Discounted payback", liveCompleteProject?.discounted_payback_years ? `${Number(liveCompleteProject.discounted_payback_years).toFixed(2)} years` : "N/A", "Not achieved at 8% discount"],
  ], [203, 151, 154]);
  table(["Economic breakdown", "Status / value", "Basis"], [
    ["Owner costs", liveCompleteProject?.capture_island_installed_capex_usd ? "Included in complete synthetic total where applicable" : "Not supplied", "ASSUMED 10% of pre-owner installed cost"],
    ["CO2 sales revenue", livePhase4Results.revenue_breakdown?.co2_sales?.value ? `$${(Number(livePhase4Results.revenue_breakdown.co2_sales.value) / 1_000_000).toFixed(2)} million USD/year` : "Not supplied", "$80/t captured · 50% eligible · ASSUMED/SYNTHETIC"],
    ["Carbon-credit revenue", livePhase4Results.revenue_breakdown?.carbon_credits?.value ? `$${(Number(livePhase4Results.revenue_breakdown.carbon_credits.value) / 1_000_000).toFixed(2)} million USD/year` : "Not supplied", "$30/t net avoided · remaining eligible tonnes · no double count"],
    ["CO2 compression / dehydration / conditioning", liveCompleteProject?.compression && liveCompleteProject?.dehydration && liveCompleteProject?.conditioning ? "Numerical complete-chain estimates available" : "Not supplied", "ASSUMED/SYNTHETIC ±40–50%"],
    ["Transport / storage", liveCompleteProject?.transport && liveCompleteProject?.storage ? "Numerical 100 km pipeline and synthetic storage estimates available" : "Not supplied", "ASSUMED/SYNTHETIC ±50%"],
    ["Sensitivity", liveCompleteProject?.scenario_sensitivity ? "Conservative / Base / High numerical scenarios available" : "Not supplied", "ASSUMED ±15% annual total cost"],
  ], [203, 151, 154]);
  paragraph("CAPEX and OPEX are fictional conceptual screening values, not an estimate class, quotation, or approved budget. Financing, escalation, contingencies, taxes, and cost-year basis are not specified.");

  startPage("Environmental and scenarios");
  section("08B | Synthetic DEMO Process Streams");
  table(
    ["Stream", "Phase / composition", "Temperature", "Absolute pressure", "Basis", "Rationale / uncertainty"],
    demo.processStreams.map((stream) => [
      `${stream.id} - ${stream.name}`,
      `${stream.phase}; ${stream.composition}`,
      stream.temperature,
      stream.pressure,
      stream.basis,
      `${stream.rationale}; ${stream.uncertainty}`,
    ]),
    [72, 156, 70, 82, 92, 156],
  );
  section("09 | Environmental Assessment");
  const liveResidualAnnualMt = liveResidual !== null ? liveResidual * demo.plant.operatingHours.value / 1_000_000 : null;
  table(["Indicator", "Value", "Unit / boundary"], liveStatus === "live"
    ? [
        ["Baseline CO2", demo.emissions[0].value, "Mt/year illustrative baseline"],
        ["Residual stack CO2", liveResidualAnnualMt?.toFixed(3) ?? "Unavailable", "Mt/year gross residual from live capture balance"],
        ["Capture utility emissions", demo.emissions[2].value, "Mt/year illustrative; not calculated downstream"],
        ["Net CO2 avoided", liveNetAvoided !== null ? (liveNetAvoided / 1_000_000).toFixed(3) : "Unavailable", "Mt/year explicitly supplied carbon boundary"],
      ]
    : demo.emissions.map((item) => [item.category, item.value, item.unit]), [192, 106, 210]);
  paragraph(liveStatus === "live"
    ? `Live boundary results use the calculated gross/residual mass balance and explicitly supplied avoided-CO2 input. Utility emissions remain illustrative and lifecycle boundaries are not fully calculated.`
    : `Presentation fallback reports net avoided CO2 of ${formatNumber(demo.plant.annualAvoided.value)} ${demo.plant.annualAvoided.unit}. These values are not live calculations.`);
  section("10 | Scenario Comparison");
  drawScenarioChart();
  const liveScenarioRows = liveStatus === "live" && live?.scenarios
    ? ((live.scenarios as { scenarios?: Array<{ name: string; metrics: Record<string, { value: string | null }> }> }).scenarios ?? [])
    : null;
  table(["Scenario", "Capture", "Captured flow", "Annual captured", "Duty", "CAPEX", "OPEX", "Cost"], liveScenarioRows
    ? liveScenarioRows.map((item) => [
        item.name,
        "Independent",
        item.metrics.captured_co2_tonne_h?.value ? `${Number(item.metrics.captured_co2_tonne_h.value).toFixed(2)} t/h` : "Unavailable",
        item.metrics.annual_gross_capture_tonnes?.value ? `${formatNumber(Number(item.metrics.annual_gross_capture_tonnes.value))} t/y` : "Unavailable",
        item.metrics.specific_regeneration_duty_gj_per_tonne?.value ? `${Number(item.metrics.specific_regeneration_duty_gj_per_tonne.value).toFixed(2)} GJ/t` : "Unavailable",
        item.metrics.installed_capex_usd?.value ? `${(Number(item.metrics.installed_capex_usd.value) / 1_000_000).toFixed(2)} M USD` : "Unavailable",
        item.metrics.annual_opex_usd?.value ? `${(Number(item.metrics.annual_opex_usd.value) / 1_000_000).toFixed(2)} M USD/y` : "Unavailable",
        item.metrics.cost_per_tonne_captured_usd?.value ? `${Number(item.metrics.cost_per_tonne_captured_usd.value).toFixed(2)} USD/t` : "Unavailable",
      ])
    : demo.scenarios.map((item) => [
        item.name, `${item.capture}%`, `${item.captured} t/h`, `${formatNumber(item.annual)} t/y`,
        `${item.thermal} GJ/t`, `${item.capex} M USD`, `${item.opex} M USD/y`, `${item.cost} USD/t`,
      ]), [88, 52, 75, 83, 61, 58, 62, 37]);
  paragraph(liveStatus === "live"
    ? "The scenarios were recalculated independently through the common Phase 1–4 chain. Common-basis validity must be reviewed before a cross-scenario winner is inferred."
    : "Presentation fallback scenarios share the same feed basis. They are not independent live simulations or optimized operating points.");
  section("11 | Conclusions and Recommendations");
  bullet("The centralized demo dataset describes a coherent high-level MEA capture concept for a fictional cement plant.");
  bullet("The stated base-case capture rate and annualized flow are arithmetic summaries of illustrative feed, capture target, and operating hours.");
  bullet("The heat and cost figures are screening assumptions and are insufficient for process guarantees, investment decisions, or detailed engineering.");
  bullet("Obtain verified flue-gas flow/composition, contaminants, operating envelope, and site utility conditions before technology or equipment selection.");
  bullet("Develop a validated process simulation and heat/material balance; obtain vendor data, site layout, geotechnical inputs, and a traceable cost estimate.");

  startPage("Appendix");
  section("12 | Appendix: Nomenclature and Units");
  table(["Term", "Definition"], [
    ["CO2", "Carbon dioxide"],
    ["MEA", "Monoethanolamine"],
    ["CAPEX / OPEX", "Capital expenditure / operating expenditure"],
    ["Nm3/h", "Normal cubic metres per hour; reference state not defined in this demo"],
    ["GJ/t CO2", "Gigajoules of thermal energy per tonne of captured CO2"],
    ["t/h; t/y", "Metric tonnes per hour; metric tonnes per year"],
    ["bar(a)", "Absolute pressure in bar"],
  ], [130, 386]);
  section("13 | Appendix: Equations, Assumptions and Provenance");
  table(["Item", "Equation / value", "Classification"], [
    ["Capture rate", "Captured CO2 = CO2 feed x capture efficiency", "Arithmetic relationship"],
    ["Residual", "Residual CO2 = feed - captured CO2", "Arithmetic relationship"],
    ["Annual captured", "Captured rate x annual operating hours", "Arithmetic relationship"],
    ["Regeneration heat", "Captured rate x specific regeneration duty", "Illustrative duty check"],
    ...demo.assumptions.map((item) => [item.item, item.value, item.basis]),
  ], [126, 234, 156]);
  paragraph("Source classification: all values in this report are illustrative demo inputs or arithmetic derivatives of those inputs. No measured, independently sourced, vendor-confirmed, or verified plant data are represented.");
  section("Data gaps and limitations");
  [
    "Detailed equipment dimensions, pressure ratings, materials, nozzles, and vendor data.",
    "Validated process simulation, solvent loading, mass-transfer design, and hydraulic sizing.",
    "Cooling/reboiler heat balances, utility conditions, and utility emissions methodology.",
    "CO2 product purity, compression, transport, storage, and monitoring design.",
    "Site-specific CAPEX/OPEX estimate, cost year, financing, project schedule, and lifecycle boundary.",
    "Verified plant data and independent technical review.",
  ].forEach((item) => bullet(item));
  paragraph(DEMO_DISCLAIMER, 8.5);

  const objects: string[] = [];
  const pageObjectIds: number[] = [];
  objects.push("<< /Type /Catalog /Pages 2 0 R >>");
  objects.push("PAGES_PLACEHOLDER");
  objects.push("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>");
  objects.push("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>");
  pages.forEach((page, index) => {
    const footer = `BT /F1 7 Tf 0.392 0.455 0.545 rg 1 0 0 1 ${RIGHT - 20} 23 Tm (Page ${index + 1} of ${pages.length}) Tj ET`;
    const stream = [...page.commands, footer].join("\n");
    const contentId = objects.length + 1;
    objects.push(`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
    const pageId = objects.length + 1;
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_WIDTH} ${PAGE_HEIGHT}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${contentId} 0 R >>`);
    pageObjectIds.push(pageId);
  });
  objects[1] = `<< /Type /Pages /Kids [${pageObjectIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${pages.length} >>`;

  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((object, index) => {
    offsets.push(pdf.length);
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
  });
  const xrefOffset = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  offsets.slice(1).forEach((offset) => {
    pdf += `${String(offset).padStart(10, "0")} 00000 n \n`;
  });
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`;
  const encoded = new TextEncoder().encode(pdf);
  const buffer = new ArrayBuffer(encoded.length);
  new Uint8Array(buffer).set(encoded);
  return buffer;
}

type WorkbookCell = string | number;

function xmlEscape(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function columnName(index: number): string {
  let value = index + 1;
  let name = "";
  while (value > 0) {
    const remainder = (value - 1) % 26;
    name = String.fromCharCode(65 + remainder) + name;
    value = Math.floor((value - 1) / 26);
  }
  return name;
}

function worksheetXml(rows: WorkbookCell[][]): string {
  const content = rows.map((row, rowIndex) => {
    const cells = row.map((value, columnIndex) => {
      const reference = `${columnName(columnIndex)}${rowIndex + 1}`;
      if (typeof value === "number" && Number.isFinite(value)) {
        return `<c r="${reference}"><v>${value}</v></c>`;
      }
      return `<c r="${reference}" t="inlineStr"><is><t xml:space="preserve">${xmlEscape(String(value))}</t></is></c>`;
    }).join("");
    return `<row r="${rowIndex + 1}">${cells}</row>`;
  }).join("");
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${content}</sheetData></worksheet>`;
}

function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function zipFiles(files: Array<{ name: string; data: Uint8Array }>): ArrayBuffer {
  const encoder = new TextEncoder();
  const entries = files.map((file) => ({
    name: encoder.encode(file.name),
    data: file.data,
    crc: crc32(file.data),
    localOffset: 0,
  }));
  const localSize = entries.reduce((sum, entry) => sum + 30 + entry.name.length + entry.data.length, 0);
  const centralSize = entries.reduce((sum, entry) => sum + 46 + entry.name.length, 0);
  const output = new Uint8Array(localSize + centralSize + 22);
  const view = new DataView(output.buffer);
  const now = new Date();
  const zipTime = (now.getHours() << 11) | (now.getMinutes() << 5) | Math.floor(now.getSeconds() / 2);
  const zipDate = ((Math.max(1980, now.getFullYear()) - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();
  let offset = 0;

  entries.forEach((entry) => {
    const localOffset = offset;
    view.setUint32(offset, 0x04034b50, true);
    view.setUint16(offset + 4, 20, true);
    view.setUint16(offset + 6, 0x0800, true);
    view.setUint16(offset + 8, 0, true);
    view.setUint16(offset + 10, zipTime, true);
    view.setUint16(offset + 12, zipDate, true);
    view.setUint32(offset + 14, entry.crc, true);
    view.setUint32(offset + 18, entry.data.length, true);
    view.setUint32(offset + 22, entry.data.length, true);
    view.setUint16(offset + 26, entry.name.length, true);
    view.setUint16(offset + 28, 0, true);
    offset += 30;
    output.set(entry.name, offset);
    offset += entry.name.length;
    output.set(entry.data, offset);
    offset += entry.data.length;
    entry.localOffset = localOffset;
  });

  const centralOffset = offset;
  entries.forEach((entry) => {
    view.setUint32(offset, 0x02014b50, true);
    view.setUint16(offset + 4, 20, true);
    view.setUint16(offset + 6, 20, true);
    view.setUint16(offset + 8, 0x0800, true);
    view.setUint16(offset + 10, 0, true);
    view.setUint16(offset + 12, zipTime, true);
    view.setUint16(offset + 14, zipDate, true);
    view.setUint32(offset + 16, entry.crc, true);
    view.setUint32(offset + 20, entry.data.length, true);
    view.setUint32(offset + 24, entry.data.length, true);
    view.setUint16(offset + 28, entry.name.length, true);
    view.setUint16(offset + 30, 0, true);
    view.setUint16(offset + 32, 0, true);
    view.setUint16(offset + 34, 0, true);
    view.setUint16(offset + 36, 0, true);
    view.setUint32(offset + 38, 0, true);
    view.setUint32(offset + 42, entry.localOffset, true);
    offset += 46;
    output.set(entry.name, offset);
    offset += entry.name.length;
  });

  view.setUint32(offset, 0x06054b50, true);
  view.setUint16(offset + 4, 0, true);
  view.setUint16(offset + 6, 0, true);
  view.setUint16(offset + 8, entries.length, true);
  view.setUint16(offset + 10, entries.length, true);
  view.setUint32(offset + 12, centralSize, true);
  view.setUint32(offset + 16, centralOffset, true);
  view.setUint16(offset + 20, 0, true);
  return output.buffer;
}

export function createPresentationDemoXlsx(
  live: PresentationEngineeringEvaluation | null = null,
  liveStatus: LiveStatus = "fallback",
): ArrayBuffer {
  const liveCaptured = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "captured_co2_tonne_h")
    : null;
  const liveAnnual = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "annual_gross_capture_tonnes")
    : null;
  const liveDuty = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "reboiler_duty_gj_h")
    : null;
  const liveInstalled = liveStatus === "live"
    ? liveNumber(live, "phase4", "installed_capex_usd")
    : null;
  const liveOpex = liveStatus === "live"
    ? liveNumber(live, "phase4", "annual_opex_usd")
    : null;
  const liveCost = liveStatus === "live"
    ? liveNumber(live, "phase4", "cost_per_tonne_captured_usd")
    : null;
  const livePartialInstalled = liveStatus === "live"
    ? liveNumber(live, "phase4", "partial_installed_capex_available_scope_usd")
    : null;
  const livePartialCost = liveStatus === "live"
    ? liveNumber(live, "phase4", "partial_scope_cost_per_tonne_captured_usd")
    : null;
  const liveResidual = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "residual_co2_tonne_h")
    : null;
  const liveFeedKgS = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "co2_feed_mass_flow_kg_s")
    : null;
  const liveFeedTonneH = liveFeedKgS !== null ? liveFeedKgS * 3.6 : null;
  const liveNetAvoided = liveStatus === "live"
    ? liveNumber(live, "phase4", "net_avoided_tonnes_per_year")
    : null;
  const livePurchased = liveStatus === "live"
    ? liveNumber(live, "phase4", "purchased_equipment_cost_usd")
    : null;
  const liveSpecificDuty = liveStatus === "live"
    ? liveNumber(live, "phase1_phase2", "specific_regeneration_duty_gj_per_tonne")
    : null;
  const liveCompleteProjectXlsx =
    liveStatus === "live" && live
      ? ((((live.phase4 as Record<string, unknown> | undefined)?.results as Record<string, unknown> | undefined)?.complete_project as Record<string, unknown> | undefined) ?? null)
      : null;
  const liveAnnualCashFlow = liveStatus === "live"
    ? liveNumber(live, "phase4", "annual_cash_flow_usd")
    : null;
  const liveNpv = liveStatus === "live"
    ? liveNumber(live, "phase4", "npv_usd")
    : null;
  const liveIrr = liveStatus === "live"
    ? liveNumber(live, "phase4", "irr_fraction")
    : null;
  const liveSimplePayback = liveStatus === "live"
    ? liveNumber(live, "phase4", "simple_payback_years")
    : null;
  const liveDiscountedPayback = liveStatus === "live"
    ? liveNumber(live, "phase4", "discounted_payback_years")
    : null;
  const liveScenarioComparison = liveStatus === "live" && live?.scenarios
    ? live.scenarios as {
        common_basis?: { valid: boolean; invalid: string[] };
        scenarios?: Array<{
          name: string;
          metrics: Record<string, { value: string | null }>;
        }>;
      }
    : null;
  const sheets: Array<{ name: string; rows: WorkbookCell[][] }> = [
    {
      name: "Executive Summary",
      rows: [
        ["CARBONWISE DEMONSTRATION DATA"],
        ["Project", "Illustrative Cement Plant CO2 Capture Project"],
        ["Facility", demo.plant.name],
        ["Capture technology", "Aqueous MEA post-combustion absorption"],
        ["Cement capacity", demo.plant.cementCapacity.value, demo.plant.cementCapacity.unit],
        ["CO2 feed rate", liveFeedTonneH ?? demo.plant.co2Feed.value, liveStatus === "live" ? "t CO2/h CALCULATED" : demo.plant.co2Feed.unit],
        ["Capture target", demo.plant.captureEfficiency.value, demo.plant.captureEfficiency.unit],
        ["CO2 captured", liveCaptured ?? demo.plant.co2Captured.value, liveStatus === "live" ? "t CO2/h CALCULATED" : demo.plant.co2Captured.unit],
        ["Residual CO2", liveResidual ?? demo.plant.co2Residual.value, liveStatus === "live" ? "t CO2/h CALCULATED" : "t CO2/h presentation fallback"],
        ["Annual gross CO2 captured", liveAnnual ?? demo.plant.annualCaptured.value, liveStatus === "live" ? "t CO2/year CALCULATED" : demo.plant.annualCaptured.unit],
        ["Net CO2 avoided", liveNetAvoided ?? demo.plant.annualAvoided.value, liveStatus === "live" ? "t CO2/year EXPLICITLY SUPPLIED" : "t CO2/year presentation fallback"],
        ["Purchased equipment", liveStatus === "live" ? (livePurchased ?? "Unavailable") : demo.plant.capex.value * 1_000_000, liveStatus === "live" ? (livePurchased !== null ? "USD CALCULATED" : "USD BLOCKED") : "USD presentation fallback"],
        ["Installed CAPEX", liveStatus === "live" ? (liveInstalled ?? "Unavailable") : demo.plant.capex.value * 1_000_000, liveStatus === "live" ? (liveInstalled !== null ? "USD CALCULATED" : "USD BLOCKED") : "USD presentation fallback"],
        ["Available-scope installed CAPEX", liveStatus === "live" ? (livePartialInstalled ?? "Unavailable") : "Presentation fallback", liveStatus === "live" ? "USD PARTIAL · EXCLUDES REBOILER" : "USD presentation fallback"],
        ["Annual OPEX", liveStatus === "live" ? (liveOpex ?? "Unavailable") : demo.plant.opex.value * 1_000_000, liveStatus === "live" ? (liveOpex !== null ? "USD/year CALCULATED" : "USD/year BLOCKED") : "USD/year presentation fallback"],
        ["Cost of captured CO2", liveStatus === "live" ? (liveCost ?? "Unavailable") : demo.plant.costPerTonne.value, liveStatus === "live" ? (liveCost !== null ? "USD/t gross captured CALCULATED" : "USD/t BLOCKED") : demo.plant.costPerTonne.unit],
        ["Partial-scope cost per tonne", liveStatus === "live" ? (livePartialCost ?? "Unavailable") : "Presentation fallback", liveStatus === "live" ? "USD/t gross captured · EXCLUDES REBOILER" : "No live partial-scope cost"],
        ["CO2 cost breakdown", liveStatus === "live" ? (live?.phase4 && typeof (live.phase4 as Record<string, unknown>).results === "object" ? "See Economic Analysis breakdown" : "Blocked") : "Capture-island presentation fallback"],
        ["Revenue inputs", "CO2 sales and carbon credits remain separate and explicit; no values fabricated", "NOT SUPPLIED unless configured"],
        ["Sensitivity scenarios", "Conservative / Base / High", "Economic sensitivity · assumptions only"],
        ["Complete CCUS total installed CAPEX", liveCompleteProjectXlsx?.total_installed_capex_usd ?? "Unavailable", "USD · ASSUMED/SYNTHETIC complete-chain screening"],
        ["Complete CCUS annual OPEX", liveCompleteProjectXlsx?.annual_opex_usd ?? "Unavailable", "USD/year · ASSUMED/SYNTHETIC complete-chain screening"],
        ["Complete CCUS cost per tonne", liveCompleteProjectXlsx?.complete_ccus_cost_per_tonne_usd ?? "Unavailable", "USD/t gross captured · ASSUMED/SYNTHETIC"],
        ["Complete CCUS annual net cash flow", liveCompleteProjectXlsx?.annual_cash_flow_usd ?? "N/A", "USD/year · complete synthetic Base Case"],
        ["Complete CCUS NPV", liveCompleteProjectXlsx?.npv_usd ?? "N/A", "USD · 20 years · 8% discount"],
        ["Complete CCUS IRR", liveCompleteProjectXlsx?.irr_fraction ?? "N/A", "No sign-changing NPV profile"],
        ["Simple payback", liveCompleteProjectXlsx?.simple_payback_years ?? "N/A", "years · not achieved in 20 years"],
        ["Discounted payback", liveCompleteProjectXlsx?.discounted_payback_years ?? "N/A", "years · not achieved at 8%"],
        ["Data provenance", liveStatus === "live" ? "Live backend calculation plus classified illustrative assumptions" : "Fictional presentation fallback dataset"],
      ],
    },
    {
      name: "Design Basis",
      rows: [
        ["CARBONWISE DEMONSTRATION DATA"],
        ["Parameter", "Value", "Unit / basis"],
        ["Flue gas flow", demo.plant.flueGasFlow.value, demo.plant.flueGasFlow.unit],
        ["CO2 concentration", demo.plant.co2Fraction.value, demo.plant.co2Fraction.unit],
        ["Operating hours", demo.plant.operatingHours.value, demo.plant.operatingHours.unit],
        ["Solvent circulation", demo.plant.solventCirculation.value, demo.plant.solventCirculation.unit],
        ["MEA concentration", demo.plant.meaConcentration.value, demo.plant.meaConcentration.unit],
        ...demo.composition.map((item) => [item.component, item.value, item.unit]),
        ...demo.operating.map((item) => [item.parameter, item.value, item.unit]),
      ],
    },
    {
      name: "Equipment",
      rows: [
        ["CARBONWISE DEMONSTRATION DATA"],
        ["Tag", "Equipment", "Type", "Duty / basis", "Preliminary design status"],
        ...demo.equipment.map((item) => [item.tag, item.name, item.type, item.duty, item.design]),
      ],
    },
    {
      name: "Process Streams",
      rows: [
        ["CARBONWISE SYNTHETIC DEMO STREAM DATA"],
        ["Stream", "Description", "Phase", "Temperature", "Absolute pressure", "Composition", "Classification", "Rationale", "Uncertainty"],
        ...demo.processStreams.map((stream) => [
          stream.id,
          stream.name,
          stream.phase,
          stream.temperature,
          stream.pressure,
          stream.composition,
          stream.basis,
          stream.rationale,
          stream.uncertainty,
        ]),
      ],
    },
    {
      name: "Scenarios",
      rows: [
        ["CARBONWISE DEMONSTRATION DATA"],
        ["Scenario", "Capture (%)", "Captured CO2 (t/h)", "Annual captured (t/y)", "Duty (GJ/t)", "CAPEX (million USD)", "OPEX (million USD/year)", "Cost (USD/t)"],
        ...(liveScenarioComparison?.scenarios
          ? liveScenarioComparison.scenarios.map((item) => [
              item.name,
              "Independent",
              item.metrics.captured_co2_tonne_h?.value ?? "Unavailable",
              item.metrics.annual_gross_capture_tonnes?.value ?? "Unavailable",
              item.metrics.specific_regeneration_duty_gj_per_tonne?.value ?? "Unavailable",
              item.metrics.installed_capex_usd?.value ? Number(item.metrics.installed_capex_usd.value) / 1_000_000 : "Unavailable",
              item.metrics.annual_opex_usd?.value ? Number(item.metrics.annual_opex_usd.value) / 1_000_000 : "Unavailable",
              item.metrics.cost_per_tonne_captured_usd?.value ?? "Unavailable",
            ])
          : demo.scenarios.map((item) => [item.name, item.capture, item.captured, item.annual, item.thermal, item.capex, item.opex, item.cost]))
        ,
        ["Common-basis status", liveScenarioComparison?.common_basis?.valid ? "VALID" : liveScenarioComparison ? "INVALID" : "Presentation fallback", liveScenarioComparison?.common_basis?.invalid?.join("; ") ?? ""],
      ],
    },
    {
      name: "Utilities & Economics",
      rows: [
        ["CARBONWISE DEMONSTRATION DATA"],
        ["Metric", "Value", "Unit / basis"],
        ["Thermal duty", liveDuty ?? demo.plant.thermalDuty.value, liveStatus === "live" ? "GJ/h CALCULATED" : demo.plant.thermalDuty.unit],
        ["Specific regeneration duty", liveSpecificDuty ?? demo.plant.regenerationDuty.value, liveStatus === "live" ? "GJ/t CO2 ASSUMED" : demo.plant.regenerationDuty.unit],
        ["Electricity", demo.plant.electricity.value, demo.plant.electricity.unit],
        ["Cooling water", demo.plant.coolingWater.value, demo.plant.coolingWater.unit],
        ["CAPEX", demo.plant.capex.value, demo.plant.capex.unit],
        ["Annual OPEX", demo.plant.opex.value, demo.plant.opex.unit],
        ["Cost per tonne captured", demo.plant.costPerTonne.value, demo.plant.costPerTonne.unit],
        ["Capture / compression / dehydration", liveCompleteProject ? "Stage-by-stage breakdown available" : "Blocked", "USD and USD/t · ASSUMED/SYNTHETIC where applicable"],
        ["CO2 sales revenue", livePhase4Results.revenue_breakdown?.co2_sales?.value ? Number(livePhase4Results.revenue_breakdown.co2_sales.value).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD/year · $80/t · 50% eligible · ASSUMED/SYNTHETIC"],
        ["Carbon-credit revenue", livePhase4Results.revenue_breakdown?.carbon_credits?.value ? Number(livePhase4Results.revenue_breakdown.carbon_credits.value).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "Unavailable", "USD/year · $30/t net avoided · 50% eligible · no double count"],
        ["Plant lifetime", "20 years · ASSUMED", ""],
        ["Discount rate", "8% · ASSUMED", ""],
        ["Annual net cash flow", liveCompleteProjectXlsx?.annual_cash_flow_usd ?? "N/A", "USD/year · complete synthetic Base Case"],
        ["NPV", liveCompleteProjectXlsx?.npv_usd ?? "N/A", "USD · 20 years · 8% discount"],
        ["IRR", liveCompleteProjectXlsx?.irr_fraction ?? "N/A", "No sign-changing NPV profile"],
        ["Simple payback", liveCompleteProjectXlsx?.simple_payback_years ?? "N/A", "years · not achieved in 20 years"],
        ["Discounted payback", liveCompleteProjectXlsx?.discounted_payback_years ?? "N/A", "years · not achieved at 8%"],
        ...demo.costBreakdown.map((item) => [item.category, item.value, item.unit]),
      ],
    },
    {
      name: "Environmental",
      rows: [
        ["CARBONWISE DEMONSTRATION DATA"],
        ["Indicator", "Value", "Unit / boundary"],
        ...demo.emissions.map((item) => [item.category, item.value, item.unit]),
        ["Net emissions reduction", demo.plant.emissionsReduction.value, demo.plant.emissionsReduction.unit],
        ["Lifecycle boundaries", "Not available in current demo dataset"],
      ],
    },
  ];

  const encoder = new TextEncoder();
  const files: Array<{ name: string; data: Uint8Array }> = [];
  const sheetOverrides = sheets.map((_, index) =>
    `<Override PartName="/xl/worksheets/sheet${index + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`,
  ).join("");
  const sheetRecords = sheets.map((sheet, index) =>
    `<sheet name="${xmlEscape(sheet.name)}" sheetId="${index + 1}" r:id="rId${index + 1}"/>`,
  ).join("");
  const sheetRelationships = sheets.map((_, index) =>
    `<Relationship Id="rId${index + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${index + 1}.xml"/>`,
  ).join("");

  files.push(
    {
      name: "[Content_Types].xml",
      data: encoder.encode(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>${sheetOverrides}</Types>`),
    },
    {
      name: "_rels/.rels",
      data: encoder.encode(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`),
    },
    {
      name: "xl/workbook.xml",
      data: encoder.encode(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>${sheetRecords}</sheets></workbook>`),
    },
    {
      name: "xl/_rels/workbook.xml.rels",
      data: encoder.encode(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${sheetRelationships}</Relationships>`),
    },
    ...sheets.map((sheet, index) => ({
      name: `xl/worksheets/sheet${index + 1}.xml`,
      data: encoder.encode(worksheetXml(sheet.rows)),
    })),
  );
  return zipFiles(files);
}
