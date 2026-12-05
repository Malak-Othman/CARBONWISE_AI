export const DEMO_DISCLAIMER =
  "ILLUSTRATIVE DEMO DATA — NOT VERIFIED PLANT MEASUREMENTS";

export const presentationDemo = {
  plant: {
    name: "Northshore Cement Works",
    basis: "Fictional cement plant · MEA post-combustion capture",
    cementCapacity: { value: 1_000_000, unit: "t cement/year" },
    operatingHours: { value: 8_000, unit: "h/year" },
    flueGasFlow: { value: 400_000, unit: "Nm³/h" },
    co2Fraction: { value: 22, unit: "vol% dry" },
    co2Feed: { value: 173, unit: "t CO₂/h" },
    captureEfficiency: { value: 90, unit: "%" },
    co2Captured: { value: 155.7, unit: "t CO₂/h" },
    co2Residual: { value: 17.3, unit: "t CO₂/h" },
    annualCaptured: { value: 1_245_600, unit: "t CO₂/year" },
    annualAvoided: { value: 1_080_000, unit: "t CO₂/year" },
    solventCirculation: { value: 3_200, unit: "m³/h" },
    meaConcentration: { value: 30, unit: "wt% MEA" },
    regenerationDuty: { value: 3.6, unit: "GJ/t CO₂ captured" },
    thermalDuty: { value: 560.5, unit: "GJ/h" },
    electricity: { value: 17_127, unit: "kWh/h" },
    coolingWater: { value: 4_300, unit: "m³/h" },
    capex: { value: 410, unit: "million USD" },
    opex: { value: 50, unit: "million USD/year" },
    costPerTonne: { value: 74, unit: "USD/t CO₂ captured" },
    emissionsReduction: { value: 78, unit: "% net avoided vs. baseline" },
    pilotDuration: { value: 24, unit: "h" },
  },
  composition: [
    { component: "CO₂", value: 22, unit: "vol% dry" },
    { component: "N₂", value: 68, unit: "vol% dry" },
    { component: "O₂", value: 5, unit: "vol% dry" },
    { component: "Ar", value: 5, unit: "vol% dry" },
    { component: "H₂O", value: 5, unit: "vol% wet basis" },
    { component: "SOₓ", value: 35, unit: "mg/Nm³" },
    { component: "NOₓ", value: 420, unit: "mg/Nm³" },
    { component: "Particulates", value: 10, unit: "mg/Nm³" },
  ],
  processStreams: [
    { id: "S-101", name: "Flue gas from conditioning", phase: "gas", temperature: "110°C", pressure: "1.01325 bar(a)", composition: "22 vol% CO2 dry; 68% N2; 5% O2; 5% Ar; 5 vol% H2O wet-basis", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Cement flue-gas inlet near atmospheric pressure with 110°C conditioning assumption.", uncertainty: "±0.02 bar(a); ±10°C" },
    { id: "S-102", name: "Flue gas blower discharge", phase: "gas", temperature: "112°C", pressure: "1.19325 bar(a)", composition: "22 vol% CO2 dry; 68% N2; 5% O2; 5% Ar; 5 vol% H2O wet-basis", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "P_out(abs) = 1.01325 bar(a) + 18 kPa; 0.18 bar rise.", uncertainty: "±0.05 bar(a); ±12°C" },
    { id: "S-103", name: "Cooled gas to absorber", phase: "gas", temperature: "40°C", pressure: "1.05 bar(a)", composition: "22 vol% CO2 dry; 68% N2; 5% O2; 5% Ar; water condensed before absorber", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Absorber inlet at 1.05 bar(a); net drop from S-102 is 0.14325 bar absolute across the cooler and piping.", uncertainty: "±0.03 bar(a); ±3°C" },
    { id: "S-104", name: "Treated gas to stack", phase: "gas", temperature: "40°C", pressure: "1.03 bar(a)", composition: "2.2 vol% CO2 dry; balance N2/O2/Ar at 90% CO2 removal", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Absorber packing pressure drop of approximately 0.02 bar absolute.", uncertainty: "±0.03 bar(a); ±5°C" },
    { id: "S-201", name: "Rich MEA absorber bottoms", phase: "liquid", temperature: "82°C", pressure: "1.05 bar(a)", composition: "Approx. 30 wt% aqueous MEA; CO2-rich loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Rich solvent at absorber operating pressure and representative absorber discharge temperature.", uncertainty: "±0.03 bar(a); ±5°C" },
    { id: "S-202", name: "Heated rich MEA to stripper", phase: "liquid", temperature: "105°C", pressure: "1.80 bar(a)", composition: "Approx. 30 wt% aqueous MEA; CO2-rich loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Rich/lean exchanger outlet, pumped to stripper pressure of 1.80 bar(a).", uncertainty: "±0.05 bar(a); ±8°C" },
    { id: "S-203", name: "Lean MEA stripper bottoms", phase: "liquid", temperature: "120°C", pressure: "1.80 bar(a)", composition: "Approx. 30 wt% aqueous MEA; reduced CO2 loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Stripper sump/reboiler operating condition at 1.80 bar(a).", uncertainty: "±0.05 bar(a); ±8°C" },
    { id: "S-204", name: "Cooled regenerated lean MEA", phase: "liquid", temperature: "82°C", pressure: "1.78 bar(a)", composition: "Approx. 30 wt% aqueous MEA; lean loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Lean/rich exchanger outlet after exchanger pressure loss.", uncertainty: "±0.05 bar(a); ±5°C" },
    { id: "S-205", name: "Lean solvent pump discharge", phase: "liquid", temperature: "40°C", pressure: "2.00 bar(a)", composition: "Approx. 30 wt% aqueous MEA; lean loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Pump discharge selected to overcome exchanger, piping and absorber static pressure losses.", uncertainty: "±0.10 bar(a); ±3°C" },
    { id: "S-206", name: "Lean solvent recycle to absorber", phase: "liquid", temperature: "40°C", pressure: "1.05 bar(a)", composition: "Approx. 30 wt% aqueous MEA; lean loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Lean solvent delivered to absorber at 1.05 bar(a) through surge tank and control valve.", uncertainty: "±0.03 bar(a); ±3°C" },
    { id: "S-301", name: "Stripper overhead vapor", phase: "vapor", temperature: "120°C", pressure: "1.80 bar(a)", composition: "CO2-rich water vapor; phase equilibrium not modeled", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Stripper overhead at the same absolute pressure as the stripper.", uncertainty: "±0.05 bar(a); ±8°C" },
    { id: "S-302", name: "CO2 condenser outlet", phase: "two-phase", temperature: "40°C", pressure: "1.78 bar(a)", composition: "CO2-rich vapor with condensed water", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Condenser discharge after cooling and 0.02 bar absolute pressure loss.", uncertainty: "±0.05 bar(a); ±3°C" },
    { id: "S-303", name: "CO2 product drum outlet", phase: "gas", temperature: "25°C", pressure: "1.75 bar(a)", composition: "CO2-rich product; 98 mol% CO2 target not chemically validated", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Product conditioning assumption after the separator; pressure retained for low-pressure product export.", uncertainty: "±0.05 bar(a); ±5°C" },
    { id: "S-304", name: "Stripper bottoms to reboiler", phase: "liquid", temperature: "120°C", pressure: "1.80 bar(a)", composition: "Approx. 30 wt% aqueous MEA; reduced CO2 loading", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Hydraulic connection to kettle reboiler at stripper pressure.", uncertainty: "±0.05 bar(a); ±8°C" },
    { id: "S-305", name: "Reboiler vapor return", phase: "vapor", temperature: "120°C", pressure: "1.80 bar(a)", composition: "Steam/CO2 vapor return to stripper; detailed phase split not modeled", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Short reboiler return with no assumed pressure drop.", uncertainty: "±0.05 bar(a); ±8°C" },
    { id: "U-101", name: "Steam supply to reboiler", phase: "saturated vapor", temperature: "138.9°C", pressure: "3.00 bar(a)", composition: "Utility steam; 100% water vapor for screening", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Nominal saturated steam supply sufficient for 120°C process temperature.", uncertainty: "±0.20 bar(a); ±5°C" },
    { id: "U-102", name: "Cooling-water supply", phase: "liquid", temperature: "25°C", pressure: "3.00 bar(a)", composition: "Utility cooling water; composition not evaluated", basis: "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION", rationale: "Closed-loop cooling-water supply pressure above condenser service pressure.", uncertainty: "±0.20 bar(a); ±3°C" },
  ],
  operating: [
    { parameter: "Flue gas inlet temperature", value: 110, unit: "°C" },
    { parameter: "Absorber inlet temperature", value: 40, unit: "°C" },
    { parameter: "Absorber pressure", value: 1.05, unit: "bar(a)" },
    { parameter: "Lean solvent temperature", value: 40, unit: "°C" },
    { parameter: "Rich solvent temperature", value: 82, unit: "°C" },
    { parameter: "Stripper pressure", value: 1.8, unit: "bar(a)" },
    { parameter: "MEA concentration", value: 30, unit: "wt%" },
  ],
  assumptions: [
    { item: "Plant operating schedule", value: "8,000 h/year", basis: "Illustrative design assumption" },
    { item: "Capture technology", value: "Aqueous MEA, post-combustion", basis: "Selected demo configuration" },
    { item: "Capture efficiency", value: "90%", basis: "Illustrative target; not measured" },
    { item: "Regeneration duty", value: "3.6 GJ/t CO₂", basis: "Indicative literature-range assumption" },
    { item: "Cost basis", value: "USD, conceptual screening", basis: "Not a vendor quotation or estimate" },
  ],
  equipment: [
    { tag: "T-101", name: "Flue-gas absorber", type: "Packed absorber column", duty: "400,000 Nm³/h gas", design: "Conceptual packed section · 40°C inlet" },
    { tag: "T-201", name: "Solvent stripper", type: "Packed desorber column", duty: "155.7 t CO₂/h captured", design: "1.8 bar(a) · 3.6 GJ/t regeneration" },
    { tag: "E-101", name: "Flue-gas cooler", type: "Shell-and-tube gas cooler", duty: "Flue-gas cooling upstream of absorber", design: "Conceptual service; exchanger duty unavailable" },
    { tag: "E-102", name: "Lean / rich exchanger", type: "Shell-and-tube exchanger", duty: "Solvent heat-recovery service", design: "Conceptual service; exchanger duty unavailable" },
    { tag: "E-201", name: "Solvent reboiler", type: "Kettle reboiler", duty: "560.5 GJ/h thermal input", design: "Duty derived from illustrative specific duty" },
    { tag: "P-101A/B", name: "Lean solvent pumps", type: "Centrifugal pump set", duty: "3,200 m³/h circulation", design: "Preliminary; head and motor sizing unavailable" },
    { tag: "B-101", name: "Flue-gas blower", type: "Centrifugal blower", duty: "400,000 Nm³/h gas", design: "Preliminary; pressure-rise sizing unavailable" },
    { tag: "V-301", name: "CO₂ product drum", type: "Vertical separator vessel", duty: "Captured CO₂ product", design: "Conceptual; design pressure unavailable" },
    { tag: "E-202", name: "Stripper overhead condenser", type: "Shell-and-tube condenser", duty: "CO₂-rich overhead cooling", design: "Conceptual service; duty and cooling conditions unavailable" },
    { tag: "V-401", name: "Lean-solvent surge tank", type: "Horizontal solvent storage tank", duty: "Solvent inventory buffer", design: "Conceptual only; capacity, dimensions and design pressure unavailable" },
  ],
  scenarios: [
    { name: "Conservative", capture: 85, captured: 147.05, annual: 1_176_400, thermal: 3.9, capex: 385, opex: 47, cost: 78 },
    { name: "Base Case", capture: 90, captured: 155.7, annual: 1_245_600, thermal: 3.6, capex: 410, opex: 50, cost: 74 },
    { name: "High Capture", capture: 95, captured: 164.35, annual: 1_314_800, thermal: 3.8, capex: 438, opex: 54, cost: 77 },
  ],
  materials: [
    { material: "316L stainless steel", service: "Absorber / solvent wetted areas", corrosion: 4.4, temperature: 4.2, cost: 2.8 },
    { material: "Duplex 2205", service: "Selected high-chloride locations", corrosion: 4.8, temperature: 4.5, cost: 3.6 },
    { material: "Carbon steel + allowance", service: "Dry flue-gas and structural service", corrosion: 3.0, temperature: 4.0, cost: 1.4 },
  ],
  technology: [
    { option: "MEA absorption", readiness: "Commercial", fit: "Strong", capture: "85–95% (illustrative range)", note: "Selected demo basis" },
    { option: "Membrane separation", readiness: "Developing", fit: "Conditional", capture: "Feed-dependent", note: "Not evaluated in this process basis" },
    { option: "Chilled ammonia", readiness: "Demonstration", fit: "Conditional", capture: "Site-specific", note: "Requires separate process design" },
  ],
  emissions: [
    { category: "Baseline CO₂", value: 1.384, unit: "Mt/year" },
    { category: "Residual stack CO₂", value: 0.138, unit: "Mt/year" },
    { category: "Capture utility emissions", value: 0.166, unit: "Mt/year" },
    { category: "Net CO₂ avoided", value: 1.08, unit: "Mt/year" },
  ],
  costBreakdown: [
    { category: "Absorption & regeneration", value: 164, unit: "million USD" },
    { category: "Flue-gas pretreatment", value: 54, unit: "million USD" },
    { category: "CO₂ conditioning", value: 61, unit: "million USD" },
    { category: "Utilities & balance of plant", value: 78, unit: "million USD" },
    { category: "Contingency & indirects", value: 53, unit: "million USD" },
  ],
  pilotTrend: [
    { hour: "00:00", capture: 88.4, solvent: 3_120 },
    { hour: "04:00", capture: 89.2, solvent: 3_170 },
    { hour: "08:00", capture: 90.1, solvent: 3_205 },
    { hour: "12:00", capture: 90.4, solvent: 3_230 },
    { hour: "16:00", capture: 89.8, solvent: 3_190 },
    { hour: "20:00", capture: 90.0, solvent: 3_200 },
  ],
} as const;

export type PresentationPage =
  | "projects"
  | "overview"
  | "dataset"
  | "technology"
  | "materials"
  | "foundation"
  | "process"
  | "equipment"
  | "pilot"
  | "optimizer"
  | "impact"
  | "investment"
  | "scenarios"
  | "reports"
  | "visualization";

export function createPresentationDemoSnapshot(
  captureFraction = 0.90,
  specificDuty = 3.6,
): Record<string, unknown> {
  return {
    process_streams: presentationDemo.processStreams.map((stream) => ({
      ...stream,
      pressure_basis: "absolute",
    })),
    gas_stream: {
      composition_basis: "dry",
      components: [
        { component_code: "co2", value: "22", unit: "vol%" },
        { component_code: "n2", value: "68", unit: "vol%" },
        { component_code: "o2", value: "5", unit: "vol%" },
        { component_code: "ar", value: "5", unit: "vol%" },
      ],
      conditions: {
        gas_flow_rate: {
          value: "400000",
          unit: "Nm3/h",
          source_classification: "ASSUMED",
          source_reference: "Northshore fictional presentation basis",
        },
        flow_reference_temperature: {
          value: "0",
          unit: "C",
          source_classification: "ASSUMED",
          source_reference: "Illustrative normal reference state",
        },
        flow_reference_pressure: {
          value: "1.01325",
          unit: "bar(a)",
          source_classification: "ASSUMED",
          source_reference: "Illustrative normal reference state",
        },
      },
    },
    operating_overrides: {
      co2_capture_fraction: {
        value: String(captureFraction),
        unit: "fraction",
        source_classification: "ASSUMED",
        source_reference: "Northshore fictional presentation basis",
      },
      specific_regeneration_duty_gj_per_tonne: {
        value: String(specificDuty),
        unit: "GJ/t",
        source_classification: "ASSUMED",
        source_reference: "Illustrative MEA regeneration-duty assumption",
      },
      operating_hours_per_year: {
        value: "8000",
        unit: "h/year",
        source_classification: "ASSUMED",
        source_reference: "Northshore fictional presentation basis",
      },
    },
    analysis_inputs: {
      equipment: {
        scope: "core_amine_capture",
        items: {
          flue_gas_blower: {
            actual_volumetric_flow: { value: "100", unit: "m3/s" },
            pressure_rise: { value: "18", unit: "kPa" },
            efficiency: { value: "80", unit: "percent" },
            gas_density: { value: "1.12", unit: "kg/m3" },
          },
          absorber: {
            num_units: "2",
            volumetric_flow: { value: "111.111", unit: "m3/s" },
            superficial_gas_velocity: { value: "2", unit: "m/s" },
            flooding_velocity: { value: "2.5", unit: "m/s" },
            packing_height: { value: "12", unit: "m" },
          },
          stripper: {
            num_units: "1",
            volumetric_flow: { value: "0.889", unit: "m3/s" },
            superficial_gas_velocity: { value: "1", unit: "m/s" },
            packing_height: { value: "10", unit: "m" },
          },
          lean_rich_heat_exchanger: {
            num_units: "4",
            duty: { value: "19550", unit: "kW" },
            overall_heat_transfer_coefficient: { value: "1100", unit: "W/m2 K" },
            hot_in_temperature: { value: "120", unit: "C" },
            hot_out_temperature: { value: "82", unit: "C" },
            cold_in_temperature: { value: "40", unit: "C" },
            cold_out_temperature: { value: "110", unit: "C" },
          },
          reboiler: {
            num_units: "4",
            overall_heat_transfer_coefficient: { value: "1000", unit: "W/m2 K" },
            steam_temperature: { value: "138.9", unit: "C" },
            process_temperature: { value: "120", unit: "C" },
          },
          condenser: {
            num_units: "2",
            duty: { value: "50000", unit: "kW" },
            overall_heat_transfer_coefficient: { value: "800", unit: "W/m2 K" },
            hot_in_temperature: { value: "120", unit: "C" },
            hot_out_temperature: { value: "40", unit: "C" },
            cooling_in_temperature: { value: "25", unit: "C" },
            cooling_out_temperature: { value: "35", unit: "C" },
          },
        },
      },
      economics: {
        currency: "USD",
        cost_year: "2024",
        target_cost_index: { value: "800.3", unit: "CEPCI", source: "Economic_Cost_Correlations-v3-full.xlsx" },
        base_cost_index: { value: "397", unit: "CEPCI", source: "Economic_Cost_Correlations-v3-full.xlsx" },
        annual_co2_feed_tonnes_per_year: { value: "1384000", unit: "t/year", source: "ASSUMED/SYNTHETIC: DEMO Base Case feed basis" },
        gross_captured_tonnes_per_year: { value: "1245600", unit: "t/year", source: "ASSUMED/SYNTHETIC: 90% of 1.384 Mt/year annual CO2 feed" },
        co2_sales_price_usd_per_tonne: { value: "80", unit: "USD/t captured", source: "ASSUMED/SYNTHETIC: requested Base Case CO2 sales price" },
        co2_sales_eligible_fraction: { value: "0.50", unit: "fraction", source: "ASSUMED/SYNTHETIC: no double counting; 50% of gross captured tonnes eligible for sales" },
        carbon_credit_price_usd_per_tonne: { value: "30", unit: "USD/t net avoided", source: "ASSUMED/SYNTHETIC: requested Base Case carbon-credit price" },
        carbon_credit_eligible_fraction: { value: "0.50", unit: "fraction", source: "ASSUMED/SYNTHETIC: no double counting; 50% of net avoided tonnes eligible for credits" },
        plant_lifetime_years: "20",
        discount_rate_fraction: "0.08",
        installation_factor: { value: "0.40", source: "Illustrative presentation assumption" },
        indirect_cost_factor: { value: "0.20", source: "Illustrative presentation assumption" },
        contingency_factor: { value: "0.10", source: "Illustrative presentation assumption" },
        electricity_price_usd_per_kwh: { value: "0.10", unit: "USD/kWh", source: "Illustrative presentation utility assumption" },
        heating_price_usd_per_gj: { value: "5", unit: "USD/GJ", source: "Illustrative presentation utility assumption" },
        cooling_water_price_usd_per_m3: { value: "0.04", unit: "USD/m3", source: "Illustrative presentation utility assumption" },
        cooling_water_flow_m3_h: { value: "4300", unit: "m3/h", source: "Calculated from 50 MW condenser duty, 25-35°C cooling-water rise, and Cp=4.186 kJ/kg K" },
        solvent_makeup_cost_usd: { value: "1000000", unit: "USD/year", source: "Illustrative presentation OPEX assumption" },
        maintenance_cost_usd: { value: "5000000", unit: "USD/year", source: "Illustrative presentation OPEX assumption" },
        labor_cost_usd: { value: "3000000", unit: "USD/year", source: "Illustrative presentation OPEX assumption" },
        net_avoided_co2_tonnes_per_year: { value: "1080000", unit: "t/year", source: "Illustrative presentation carbon boundary" },
      },
    },
  };
}

export function createPresentationDemoScenarioList() {
  return [
    {
      id: "demo-conservative",
      name: "Conservative",
      snapshot: createPresentationDemoSnapshot(0.85, 3.9),
    },
    {
      id: "demo-base",
      name: "Base Case",
      snapshot: createPresentationDemoSnapshot(0.90, 3.6),
    },
    {
      id: "demo-high",
      name: "High Capture",
      snapshot: createPresentationDemoSnapshot(0.95, 3.8),
    },
  ];
}

export type DemoPfdStreamKind = "gas" | "liquid" | "product" | "utility";

export type DemoPfdEquipment = {
  tag: string;
  name: string;
  symbol: "blower" | "cooler" | "absorber" | "heat-exchanger" | "pump" | "stripper" | "reboiler" | "condenser" | "separator" | "tank";
  zone: "feed" | "capture" | "solvent" | "regeneration" | "product";
  x: number;
  y: number;
  width: number;
  height: number;
};

export type DemoPfdStream = {
  id: string;
  name: string;
  kind: DemoPfdStreamKind;
  from: string | "INLET";
  to: string | "STACK" | "OUTLET";
  route: string;
  labelX: number;
  labelY: number;
};

export const demoPfdTopology: {
  viewBox: [number, number, number, number];
  equipment: DemoPfdEquipment[];
  streams: DemoPfdStream[];
} = {
  viewBox: [0, 0, 1500, 860],
  equipment: [
    { tag: "B-101", name: "Flue-gas blower", symbol: "blower", zone: "feed", x: 120, y: 220, width: 120, height: 100 },
    { tag: "E-101", name: "Flue-gas cooler", symbol: "cooler", zone: "feed", x: 330, y: 220, width: 150, height: 100 },
    { tag: "T-101", name: "Flue-gas absorber", symbol: "absorber", zone: "capture", x: 560, y: 150, width: 170, height: 270 },
    { tag: "E-102", name: "Lean/rich exchanger", symbol: "heat-exchanger", zone: "solvent", x: 820, y: 310, width: 180, height: 100 },
    { tag: "P-101A/B", name: "Lean solvent pumps", symbol: "pump", zone: "solvent", x: 1060, y: 310, width: 150, height: 100 },
    { tag: "V-401", name: "Lean-solvent surge tank", symbol: "tank", zone: "solvent", x: 1260, y: 300, width: 150, height: 120 },
    { tag: "T-201", name: "Solvent stripper", symbol: "stripper", zone: "regeneration", x: 560, y: 500, width: 170, height: 220 },
    { tag: "E-201", name: "Solvent reboiler", symbol: "reboiler", zone: "regeneration", x: 560, y: 760, width: 170, height: 70 },
    { tag: "E-202", name: "Stripper condenser", symbol: "condenser", zone: "product", x: 820, y: 500, width: 180, height: 100 },
    { tag: "V-301", name: "CO2 product drum", symbol: "separator", zone: "product", x: 1080, y: 500, width: 190, height: 100 },
  ],
  streams: [
    { id: "S-101", name: "Flue gas", kind: "gas", from: "INLET", to: "B-101", route: "M30 270H120", labelX: 55, labelY: 255 },
    { id: "S-102", name: "Cooled gas", kind: "gas", from: "B-101", to: "E-101", route: "M240 270H330", labelX: 270, labelY: 255 },
    { id: "S-103", name: "Gas to absorber", kind: "gas", from: "E-101", to: "T-101", route: "M480 270H560", labelX: 500, labelY: 255 },
    { id: "S-104", name: "Treated gas", kind: "gas", from: "T-101", to: "STACK", route: "M730 210H780V130H1450", labelX: 1100, labelY: 115 },
    { id: "S-201", name: "Rich solvent", kind: "liquid", from: "T-101", to: "E-102", route: "M645 420V450H820V390", labelX: 710, labelY: 438 },
    { id: "S-202", name: "Lean/rich solvent", kind: "liquid", from: "E-102", to: "T-201", route: "M820 390H760V520H730", labelX: 770, labelY: 440 },
    { id: "S-203", name: "Lean solvent", kind: "liquid", from: "T-201", to: "E-102", route: "M645 720V650H820V410", labelX: 720, labelY: 650 },
    { id: "S-204", name: "Regenerated lean solvent", kind: "liquid", from: "E-102", to: "P-101A/B", route: "M1000 360H1060", labelX: 1015, labelY: 345 },
    { id: "S-205", name: "Lean solvent to buffer", kind: "liquid", from: "P-101A/B", to: "V-401", route: "M1210 360H1260", labelX: 1225, labelY: 345 },
    { id: "S-206", name: "Lean solvent recycle", kind: "liquid", from: "V-401", to: "T-101", route: "M1335 300V120H645V150", labelX: 970, labelY: 105 },
    { id: "S-301", name: "Stripper overhead", kind: "product", from: "T-201", to: "E-202", route: "M730 520H820", labelX: 760, labelY: 505 },
    { id: "S-302", name: "Condensed overhead", kind: "product", from: "E-202", to: "V-301", route: "M1000 550H1080", labelX: 1025, labelY: 535 },
    { id: "S-303", name: "CO2 product", kind: "product", from: "V-301", to: "OUTLET", route: "M1270 550H1450", labelX: 1320, labelY: 535 },
    { id: "S-304", name: "Stripper bottoms", kind: "liquid", from: "T-201", to: "E-201", route: "M645 720V760", labelX: 680, labelY: 742 },
    { id: "S-305", name: "Reboiler vapor", kind: "utility", from: "E-201", to: "T-201", route: "M560 760V720H560", labelX: 520, labelY: 740 },
    { id: "U-101", name: "Steam to reboiler", kind: "utility", from: "INLET", to: "E-201", route: "M30 795H560", labelX: 280, labelY: 780 },
    { id: "U-102", name: "Cooling water", kind: "utility", from: "INLET", to: "E-202", route: "M30 620H820V600", labelX: 300, labelY: 605 },
  ],
};
