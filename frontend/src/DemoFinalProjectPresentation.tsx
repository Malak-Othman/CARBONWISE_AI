import { useEffect, useRef, useState, type ReactNode } from "react";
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
import { DEMO_DISCLAIMER, presentationDemo as demo } from "./presentationDemoData";
import PresentationPlant3D from "./PresentationPlant3D";
import { ProcessFlowDiagram } from "./PresentationDemo";

const colors = ["#9aabc4", "#315ee8", "#2c9b82"];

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
            <tr key={`${String(row[0])}-${index}`}>
              {row.map((cell, cellIndex) => <td key={`${cellIndex}-${String(cell)}`}>{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Metric({
  label,
  value,
  unit,
}: {
  label: string;
  value: string;
  unit: string;
}) {
  return (
    <div className="demo-presentation__metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{unit}</small>
    </div>
  );
}

function ChartFrame({ children }: { children: ReactNode }) {
  return <div className="demo-presentation__chart">{children}</div>;
}

function Slides() {
  return [
    {
      eyebrow: "CARBONWISE · ENGINEERING DEMONSTRATION",
      title: "Illustrative Cement Plant CO₂ Capture Project",
      content: (
        <div className="demo-presentation__cover">
          <div className="demo-presentation__cover-copy">
            <span>PRELIMINARY CCUS ENGINEERING DESIGN & TECHNO-ECONOMIC ASSESSMENT</span>
            <h2>Illustrative Cement Plant CO₂ Capture Project</h2>
            <p>{demo.plant.name} · {demo.plant.basis}</p>
            <strong>DEMONSTRATION DATA — NOT VERIFIED PLANT MEASUREMENTS</strong>
            <small>Presentation date: {new Date().toLocaleDateString()}</small>
          </div>
          <div className="demo-presentation__cover-mark" aria-hidden="true">
            <i /><i /><i /><span>CO₂</span>
          </div>
        </div>
      ),
    },
    {
      eyebrow: "01 · EXECUTIVE SUMMARY",
      title: "A conceptual amine capture case",
      content: (
        <>
          <p className="demo-presentation__lead">Explore a cement-plant post-combustion capture concept. All values below are illustrative inputs or arithmetic derivatives, not verified engineering results.</p>
          <div className="demo-presentation__metrics">
            <Metric label="Capture target" value={`${demo.plant.captureEfficiency.value}`} unit="%" />
            <Metric label="CO₂ captured" value={`${demo.plant.co2Captured.value}`} unit={demo.plant.co2Captured.unit} />
            <Metric label="Annual captured" value={demo.plant.annualCaptured.value.toLocaleString()} unit={demo.plant.annualCaptured.unit} />
            <Metric label="Capture cost indicator" value={`${demo.plant.costPerTonne.value}`} unit={demo.plant.costPerTonne.unit} />
          </div>
          <div className="demo-presentation__note">Main design concept: aqueous MEA absorption with thermal solvent regeneration. Site validation, detailed simulation, equipment sizing, and vendor estimates are not available in this demo.</div>
        </>
      ),
    },
    {
      eyebrow: "02 · INDUSTRIAL FACILITY & DESIGN BASIS",
      title: "Illustrative plant basis",
      content: (
        <div className="demo-presentation__split">
          <Table headers={["Design parameter", "Demonstration value"]} rows={[
            ["Facility / application", demo.plant.name],
            ["Cement capacity", `${demo.plant.cementCapacity.value.toLocaleString()} ${demo.plant.cementCapacity.unit}`],
            ["Flue-gas flow", `${demo.plant.flueGasFlow.value.toLocaleString()} ${demo.plant.flueGasFlow.unit}`],
            ["CO₂ feed rate", `${demo.plant.co2Feed.value} ${demo.plant.co2Feed.unit}`],
            ["CO₂ concentration", `${demo.plant.co2Fraction.value} ${demo.plant.co2Fraction.unit}`],
            ["Operating hours", `${demo.plant.operatingHours.value.toLocaleString()} ${demo.plant.operatingHours.unit}`],
            ["Data provenance", "Fictional, internally curated demo dataset"],
          ]} />
          <Table headers={["Flue-gas component", "Value", "Basis"]} rows={demo.composition.map((item) => [item.component, item.value, item.unit])} />
        </div>
      ),
    },
    {
      eyebrow: "03 · TECHNOLOGY SELECTION",
      title: "Aqueous MEA post-combustion absorption",
      content: (
        <>
          <p className="demo-presentation__lead">MEA is used as the demonstration basis for a conventional solvent-capture process. This selection is not a site-specific technology qualification.</p>
          <div className="demo-presentation__metrics demo-presentation__metrics--three">
            <Metric label="Selected solvent" value="MEA" unit={`${demo.plant.meaConcentration.value} wt% aqueous solution`} />
            <Metric label="Capture configuration" value="Absorption" unit="Post-combustion flue gas" />
            <Metric label="Selection status" value="Illustrative" unit="Not a technology-screening result" />
          </div>
          <Table headers={["Alternative", "Readiness context", "Fit", "Basis / limitation"]} rows={demo.technology.map((item) => [item.option, item.readiness, item.fit, item.note])} />
        </>
      ),
    },
    {
      eyebrow: "04 · PROCESS DESCRIPTION",
      title: "Connected capture and solvent-regeneration loop",
      content: (
        <>
          <p className="demo-presentation__lead">Flue gas is conditioned and cooled, contacts lean MEA in the absorber, then exits to the stack. Rich solvent is heated and regenerated in the stripper; overhead CO₂ is condensed and separated before product handling, while lean solvent returns to the absorber.</p>
          <div className="demo-presentation__pfd"><ProcessFlowDiagram /></div>
          <p className="demo-presentation__caption">Conceptual PFD from the same demonstration case shown elsewhere in CARBONWISE. Detailed stream compositions, pressures, and equipment sizing are unavailable.</p>
        </>
      ),
    },
    {
      eyebrow: "05 · PLANT 3D",
      title: "Interactive conceptual plant model",
      content: <PresentationPlant3D />,
    },
    {
      eyebrow: "06 · EQUIPMENT DESIGN",
      title: "Major equipment and design status",
      content: (
        <Table headers={["Tag", "Equipment / function", "Type", "Design basis / status"]} rows={demo.equipment.map((item) => [item.tag, item.name, item.type, `${item.duty}; ${item.design}`])} />
      ),
    },
    {
      eyebrow: "07 · CAPTURE PERFORMANCE",
      title: "Base-case capture and scenario envelope",
      content: (
        <>
          <div className="demo-presentation__metrics">
            <Metric label="CO₂ feed" value={`${demo.plant.co2Feed.value}`} unit={demo.plant.co2Feed.unit} />
            <Metric label="Capture target" value={`${demo.plant.captureEfficiency.value}`} unit="%" />
            <Metric label="Captured flow" value={`${demo.plant.co2Captured.value}`} unit={demo.plant.co2Captured.unit} />
            <Metric label="Residual flow" value={`${demo.plant.co2Residual.value}`} unit={demo.plant.co2Residual.unit} />
          </div>
          <div className="demo-presentation__split">
            <ChartFrame><ResponsiveContainer width="100%" height="100%"><BarChart data={demo.scenarios.map((row) => ({ ...row }))}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="name" /><YAxis unit=" t/h" /><Tooltip /><Bar dataKey="captured" name="Captured CO₂" radius={[5, 5, 0, 0]}>{demo.scenarios.map((scenario, index) => <Cell key={scenario.name} fill={colors[index]} />)}</Bar></BarChart></ResponsiveContainer></ChartFrame>
            <Table headers={["Case", "Capture", "Captured", "Annual captured"]} rows={demo.scenarios.map((item) => [item.name, `${item.capture}%`, `${item.captured} t/h`, `${item.annual.toLocaleString()} t/year`])} />
          </div>
        </>
      ),
    },
    {
      eyebrow: "08 · ENERGY & UTILITIES",
      title: "Indicative utility requirements",
      content: (
        <>
          <div className="demo-presentation__metrics">
            <Metric label="Thermal duty" value={`${demo.plant.thermalDuty.value}`} unit={demo.plant.thermalDuty.unit} />
            <Metric label="Regeneration duty" value={`${demo.plant.regenerationDuty.value}`} unit={demo.plant.regenerationDuty.unit} />
            <Metric label="Electricity" value={demo.plant.electricity.value.toLocaleString()} unit={demo.plant.electricity.unit} />
            <Metric label="Cooling water" value={demo.plant.coolingWater.value.toLocaleString()} unit={demo.plant.coolingWater.unit} />
          </div>
          <div className="demo-presentation__split">
            <ChartFrame><ResponsiveContainer width="100%" height="100%"><BarChart data={demo.scenarios.map((row) => ({ ...row }))}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="name" /><YAxis unit=" GJ/t" /><Tooltip /><Bar dataKey="thermal" name="Regeneration duty (GJ/t CO₂)" fill="#d28a2e" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></ChartFrame>
            <Table headers={["Utility", "Value", "Basis / status"]} rows={[
              ["Thermal regeneration", `${demo.plant.thermalDuty.value} GJ/h`, `${demo.plant.regenerationDuty.value} GJ/t captured`],
              ["Electricity", `${demo.plant.electricity.value.toLocaleString()} kWh/h`, "Illustrative load; breakdown unavailable"],
              ["Cooling water", `${demo.plant.coolingWater.value.toLocaleString()} m³/h`, "Illustrative circulation; temperatures unavailable"],
              ["Specific electricity", "Not available", "Specific value not supplied in demo dataset"],
            ]} />
          </div>
        </>
      ),
    },
    {
      eyebrow: "09 · ECONOMIC ASSESSMENT",
      title: "Conceptual cost indicators",
      content: (
        <>
          <div className="demo-presentation__metrics demo-presentation__metrics--three">
            <Metric label="CAPEX" value={`${demo.plant.capex.value}`} unit={demo.plant.capex.unit} />
            <Metric label="Annual OPEX" value={`${demo.plant.opex.value}`} unit={demo.plant.opex.unit} />
            <Metric label="Cost of captured CO₂" value={`${demo.plant.costPerTonne.value}`} unit={demo.plant.costPerTonne.unit} />
          </div>
          <div className="demo-presentation__split">
            <ChartFrame><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={demo.costBreakdown.map((row) => ({ ...row }))} dataKey="value" nameKey="category" innerRadius={62} outerRadius={112} paddingAngle={3}>{demo.costBreakdown.map((item, index) => <Cell key={item.category} fill={colors[index % colors.length]} />)}</Pie><Tooltip /><Legend /></PieChart></ResponsiveContainer></ChartFrame>
            <Table headers={["CAPEX category", "Illustrative allocation"]} rows={demo.costBreakdown.map((item) => [item.category, `${item.value} ${item.unit}`])} />
          </div>
          <p className="demo-presentation__caption">Conceptual screening only. No cost year, estimate class, quotation, financing, or cash-flow model is available.</p>
        </>
      ),
    },
    {
      eyebrow: "10 · ENVIRONMENTAL IMPACT",
      title: "Illustrative annual carbon balance",
      content: (
        <>
          <div className="demo-presentation__split">
            <ChartFrame><ResponsiveContainer width="100%" height="100%"><BarChart data={demo.emissions.map((row) => ({ ...row }))} margin={{ bottom: 30 }}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="category" interval={0} angle={-12} textAnchor="end" /><YAxis unit=" Mt/y" /><Tooltip /><Bar dataKey="value" name="CO₂ balance" fill="#2c9b82" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></ChartFrame>
            <Table headers={["Indicator", "Value", "Boundary"]} rows={demo.emissions.map((item) => [item.category, item.value, item.unit])} />
          </div>
          <p className="demo-presentation__caption">Net avoided emissions are demonstration indicators only. Lifecycle boundaries, transport/storage permanence, and upstream impacts are not available.</p>
        </>
      ),
    },
    {
      eyebrow: "11 · SCENARIO COMPARISON",
      title: "Conservative, base, and high-capture cases",
      content: (
        <>
          <ChartFrame><ResponsiveContainer width="100%" height="100%"><LineChart data={demo.scenarios.map((row) => ({ ...row }))}><CartesianGrid stroke="#e9eef5" vertical={false} /><XAxis dataKey="name" /><YAxis yAxisId="capture" unit=" t/h" /><YAxis yAxisId="cost" orientation="right" unit=" USD/t" /><Tooltip /><Legend /><Line yAxisId="capture" type="monotone" dataKey="captured" name="Captured CO₂ (t/h)" stroke="#315ee8" strokeWidth={3} /><Line yAxisId="cost" type="monotone" dataKey="cost" name="Capture cost (USD/t)" stroke="#d28a2e" strokeWidth={3} /></LineChart></ResponsiveContainer></ChartFrame>
          <Table headers={["Scenario", "Capture", "Captured", "Annual", "Duty", "CAPEX", "OPEX", "Cost"]} rows={demo.scenarios.map((item) => [item.name, `${item.capture}%`, `${item.captured} t/h`, `${item.annual.toLocaleString()} t/y`, `${item.thermal} GJ/t`, `${item.capex} M USD`, `${item.opex} M USD/y`, `${item.cost} USD/t`])} />
          <p className="demo-presentation__caption">Cases share a common illustrative feed basis; they are not independent simulations or optimized operating points.</p>
        </>
      ),
    },
    {
      eyebrow: "12 · ENGINEERING CONCLUSIONS",
      title: "Concept feasibility is not detailed design",
      content: (
        <div className="demo-presentation__conclusions">
          <h3>What this demonstration shows</h3>
          <ul>
            <li>A conventional MEA post-combustion capture concept can be represented as a connected solvent loop.</li>
            <li>Illustrative feed, capture target, and annual hours provide a transparent arithmetic capture basis.</li>
            <li>Thermal, economic, environmental, and equipment indicators are screening-level only.</li>
          </ul>
          <h3>Critical gaps before project decisions</h3>
          <ul>
            <li>Verified flue-gas flow, composition, contaminants, operating envelope, and site utility conditions.</li>
            <li>Validated process simulation, heat/material balance, hydraulics, and vendor-backed equipment sizing.</li>
            <li>Site layout, CO₂ product specification, transport/storage design, and traceable cost estimate.</li>
          </ul>
        </div>
      ),
    },
    {
      eyebrow: "13 · CARBONWISE",
      title: "Thank you",
      content: (
        <div className="demo-presentation__closing">
          <span>ILLUSTRATIVE DEMONSTRATION DATA</span>
          <h2>Illustrative Cement Plant CO₂ Capture Project</h2>
          <p>{demo.plant.captureEfficiency.value}% capture target · {demo.plant.annualCaptured.value.toLocaleString()} t CO₂/year illustrative capture</p>
          <strong>CARBONWISE</strong>
        </div>
      ),
    },
  ];
}

export default function DemoFinalProjectPresentation({ onClose }: { onClose: () => void }) {
  const rootRef = useRef<HTMLElement>(null);
  const [activeSlide, setActiveSlide] = useState(0);
  const [showOverview, setShowOverview] = useState(false);
  const [fullScreen, setFullScreen] = useState(false);
  const [fullScreenError, setFullScreenError] = useState<string | null>(null);
  const slides = Slides();
  const current = slides[activeSlide];

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        if (document.fullscreenElement) void document.exitFullscreen();
        onClose();
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        setActiveSlide((index) => Math.min(index + 1, slides.length - 1));
        setShowOverview(false);
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        setActiveSlide((index) => Math.max(index - 1, 0));
        setShowOverview(false);
      }
    };
    const handleFullscreenChange = () => setFullScreen(Boolean(document.fullscreenElement));
    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("fullscreenchange", handleFullscreenChange);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
    };
  }, [onClose, slides.length]);

  async function toggleFullScreen() {
    setFullScreenError(null);
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen();
      } else {
        await rootRef.current?.requestFullscreen();
      }
    } catch (error) {
      console.error("Demo project presentation fullscreen request failed:", error);
      setFullScreenError("Fullscreen is unavailable in this browser; the presentation remains open.");
    }
  }

  return (
    <section className="demo-presentation" ref={rootRef} aria-label="Final project presentation">
      <header className="demo-presentation__header">
        <div>
          <strong>CARBONWISE</strong>
          <span>FINAL PROJECT PRESENTATION · DEMONSTRATION DATA</span>
        </div>
        <div className="demo-presentation__header-actions">
          <button type="button" onClick={() => setShowOverview((visible) => !visible)} aria-expanded={showOverview}>
            {showOverview ? "Close overview" : "Slide overview"}
          </button>
          <button type="button" onClick={() => void toggleFullScreen()}>{fullScreen ? "Exit fullscreen" : "Enter fullscreen"}</button>
          <button type="button" onClick={onClose}>Exit presentation</button>
        </div>
      </header>
      <div className="demo-presentation__disclaimer">{DEMO_DISCLAIMER}</div>
      {fullScreenError && <p className="demo-presentation__error" role="status">{fullScreenError}</p>}
      {showOverview ? (
        <nav className="demo-presentation__overview" aria-label="Presentation slide overview">
          {slides.map((slide, index) => (
            <button
              type="button"
              key={slide.title}
              className={index === activeSlide ? "is-active" : ""}
              onClick={() => { setActiveSlide(index); setShowOverview(false); }}
            >
              <span>{String(index + 1).padStart(2, "0")}</span>
              <strong>{slide.title}</strong>
              <small>{slide.eyebrow}</small>
            </button>
          ))}
        </nav>
      ) : (
        <main className="demo-presentation__main" key={activeSlide}>
          <div className="demo-presentation__slide-heading">
            <span>{current.eyebrow}</span>
            <h1>{current.title}</h1>
          </div>
          <div className="demo-presentation__slide-content">{current.content}</div>
        </main>
      )}
      <footer className="demo-presentation__footer">
        <button type="button" onClick={() => setActiveSlide((index) => Math.max(index - 1, 0))} disabled={activeSlide === 0}>← Previous</button>
        <div className="demo-presentation__progress" aria-label={`Slide ${activeSlide + 1} of ${slides.length}`}>
          <span style={{ width: `${((activeSlide + 1) / slides.length) * 100}%` }} />
        </div>
        <span className="demo-presentation__counter">{activeSlide + 1} / {slides.length}</span>
        <button type="button" onClick={() => setActiveSlide((index) => Math.min(index + 1, slides.length - 1))} disabled={activeSlide === slides.length - 1}>Next →</button>
      </footer>
    </section>
  );
}
