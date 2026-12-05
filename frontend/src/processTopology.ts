export type ProcessTechnologyFamily =
  | "adsorption"
  | "absorption"
  | "membrane"
  | "unspecified";

export type ProcessEquipmentKind =
  | "conditioning"
  | "tower"
  | "regenerator"
  | "heat-exchanger"
  | "membrane"
  | "generic";

export interface ProcessEquipmentSpec {
  id: string;
  label: string;
  abbreviation: string;
  kind: ProcessEquipmentKind;
}

export interface ProcessTopology {
  family: ProcessTechnologyFamily;
  captureUnitLabel: string;
  treatedGasLabel: string;
  recoveryEquipment: ProcessEquipmentSpec[];
  equipment: ProcessEquipmentSpec[];
}

const adsorptionEquipment: ProcessEquipmentSpec[] = [
  { id: "pretreatment", label: "Gas pretreatment", abbreviation: "PRE", kind: "conditioning" },
  { id: "capture", label: "Adsorber", abbreviation: "ADS", kind: "tower" },
  { id: "regeneration", label: "Regenerator", abbreviation: "REG", kind: "regenerator" },
  { id: "heat", label: "Heat exchanger", abbreviation: "HX", kind: "heat-exchanger" },
];

const absorptionEquipment: ProcessEquipmentSpec[] = [
  { id: "pretreatment", label: "Gas pretreatment", abbreviation: "PRE", kind: "conditioning" },
  { id: "capture", label: "Absorber", abbreviation: "ABS", kind: "tower" },
  { id: "regeneration", label: "Stripper", abbreviation: "STR", kind: "regenerator" },
  { id: "heat", label: "Reboiler", abbreviation: "REB", kind: "heat-exchanger" },
];

const membraneEquipment: ProcessEquipmentSpec[] = [
  { id: "pretreatment", label: "Gas pretreatment", abbreviation: "PRE", kind: "conditioning" },
  { id: "capture", label: "Membrane module", abbreviation: "MEM", kind: "membrane" },
];

export function processTopologyFor(technologyCode?: string | null): ProcessTopology {
  const code = technologyCode?.trim().toLowerCase() ?? "";

  if (/temperature.?swing|tsa|solid.?adsorbent|amine.?impregnated/.test(code)) {
    return {
      family: "adsorption",
      captureUnitLabel: "Adsorber",
      treatedGasLabel: "Treated gas",
      recoveryEquipment: adsorptionEquipment.filter(
        (equipment) => equipment.id === "regeneration" || equipment.id === "heat",
      ),
      equipment: adsorptionEquipment,
    };
  }

  if (/(adsorb|solid.?sorbent)/.test(code)) {
    return {
      family: "adsorption",
      captureUnitLabel: "Adsorber",
      treatedGasLabel: "Treated gas",
      recoveryEquipment: adsorptionEquipment.filter(
        (equipment) => equipment.id === "regeneration" || equipment.id === "heat",
      ),
      equipment: adsorptionEquipment,
    };
  }

  if (/(absorp|solvent)/.test(code)) {
    return {
      family: "absorption",
      captureUnitLabel: "Absorber",
      treatedGasLabel: "Treated gas",
      recoveryEquipment: absorptionEquipment.filter(
        (equipment) => equipment.id === "regeneration" || equipment.id === "heat",
      ),
      equipment: absorptionEquipment,
    };
  }

  if (/membrane/.test(code)) {
    return {
      family: "membrane",
      captureUnitLabel: "Membrane module",
      treatedGasLabel: "CO₂-lean retentate",
      recoveryEquipment: [],
      equipment: membraneEquipment,
    };
  }

  const genericCaptureUnit: ProcessEquipmentSpec = {
    id: "capture",
    label: "Capture unit",
    abbreviation: "CAP",
    kind: "generic",
  };
  return {
    family: "unspecified",
    captureUnitLabel: genericCaptureUnit.label,
    treatedGasLabel: "Treated gas",
    recoveryEquipment: [],
    equipment: [genericCaptureUnit],
  };
}
