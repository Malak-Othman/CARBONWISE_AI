import * as THREE from "three";

export type IndustrialEquipmentCategory =
  | "column"
  | "absorber"
  | "desorber"
  | "vessel"
  | "separator"
  | "tank"
  | "heat-exchanger"
  | "reboiler"
  | "cooler"
  | "heater"
  | "pump"
  | "compressor"
  | "blower"
  | "filter"
  | "membrane"
  | "valve"
  | "carbonator"
  | "calciner"
  | "fan"
  | "piping"
  | "unknown";

export interface IndustrialEquipmentDescriptor {
  tag: string;
  label: string;
  equipmentType: string;
  category: IndustrialEquipmentCategory;
  approximate: boolean;
  diameterM: number | null;
  heightM: number | null;
  dutyKw: number | null;
  powerKw: number | null;
  sizingStatus: string;
}

const stainless = () =>
  new THREE.MeshPhysicalMaterial({ color: "#b8c2c8", metalness: 0.36, roughness: 0.32 });
const carbonSteel = () =>
  new THREE.MeshPhysicalMaterial({ color: "#64717a", metalness: 0.32, roughness: 0.48 });
const insulation = () =>
  new THREE.MeshPhysicalMaterial({ color: "#eef0e9", metalness: 0.03, roughness: 0.82 });
const pipeSteel = () =>
  new THREE.MeshPhysicalMaterial({ color: "#80909a", metalness: 0.34, roughness: 0.38 });
const yellowSafety = () =>
  new THREE.MeshStandardMaterial({ color: "#d9b53f", metalness: 0.12, roughness: 0.58 });
const motorBlue = () =>
  new THREE.MeshPhysicalMaterial({ color: "#37658a", metalness: 0.20, roughness: 0.43 });

function numberValue(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim()) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) return parsed;
  }
  if (value && typeof value === "object") {
    const record = value as Record<string, unknown>;
    const nested = numberValue(record.value);
    if (nested !== null) return nested;
  }
  return null;
}

export function classifyIndustrialEquipment(
  typeValue: unknown,
  labelValue?: unknown,
): { category: IndustrialEquipmentCategory; approximate: boolean } {
  const text = `${String(typeValue ?? "")} ${String(labelValue ?? "")}`.toLowerCase();
  const exact: Array<[RegExp, IndustrialEquipmentCategory]> = [
    [/absorber|absorption/, "absorber"],
    [/desorber|stripper|desorption/, "desorber"],
    [/adsorption_bed|adsorber/, "absorber"],
    [/heat.exchanger|shell.*tube|exchanger/, "heat-exchanger"],
    [/reboiler/, "reboiler"],
    [/product_cooler|cooler/, "cooler"],
    [/heater/, "heater"],
    [/separator|co2_separator|knockout|flash/, "separator"],
    [/tank|storage/, "tank"],
    [/blower|fan/, "blower"],
    [/compressor/, "compressor"],
    [/pump/, "pump"],
    [/filter|scrubber/, "filter"],
    [/membrane/, "membrane"],
    [/valve/, "valve"],
    [/carbonator/, "carbonator"],
    [/calciner/, "calciner"],
    [/column|tower|vessel|drum/, "column"],
  ];
  for (const [pattern, category] of exact) {
    if (pattern.test(text)) return { category, approximate: false };
  }
  if (/conditioning|feed_blower|gas_cooling|pretreatment/.test(text)) {
    return { category: "blower", approximate: true };
  }
  return { category: "unknown", approximate: true };
}

export function describeIndustrialEquipment(record: Record<string, unknown>, index: number): IndustrialEquipmentDescriptor {
  const tag = String(record.tag ?? record.equipment_id ?? `E-${index + 1}`);
  const label = String(record.service ?? record.equipment_type ?? record.tag ?? "Equipment");
  const equipmentType = String(record.equipment_type ?? record.type ?? "");
  const classified = classifyIndustrialEquipment(equipmentType, label);
  const dimensions = record.preliminary_dimensions && typeof record.preliminary_dimensions === "object"
    ? record.preliminary_dimensions as Record<string, unknown>
    : {};
  const dutyRecord = record.design_duty && typeof record.design_duty === "object"
    ? record.design_duty as Record<string, unknown>
    : {};
  const powerRecord = record.design_power && typeof record.design_power === "object"
    ? record.design_power as Record<string, unknown>
    : {};
  return {
    tag,
    label,
    equipmentType,
    category: classified.category,
    approximate: classified.approximate,
    diameterM: numberValue(dimensions.diameter_m),
    heightM: numberValue(dimensions.height_m),
    dutyKw: numberValue(dutyRecord.value),
    powerKw: numberValue(powerRecord.value),
    sizingStatus: String(record.sizing_status ?? "unavailable"),
  };
}

function mesh(geometry: THREE.BufferGeometry, material: THREE.Material, cast = true) {
  const result = new THREE.Mesh(geometry, material);
  result.castShadow = cast;
  result.receiveShadow = true;
  return result;
}

function cylinderBetween(a: THREE.Vector3, b: THREE.Vector3, radius: number, material: THREE.Material) {
  const direction = b.clone().sub(a);
  const result = mesh(new THREE.CylinderGeometry(radius, radius, direction.length(), 16), material);
  result.position.copy(a.clone().add(b).multiplyScalar(0.5));
  result.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.clone().normalize());
  return result;
}

function addFoundation(group: THREE.Group, width: number, depth: number) {
  const foundation = mesh(
    new THREE.BoxGeometry(width, 0.10, depth),
    new THREE.MeshStandardMaterial({ color: "#7e8588", roughness: 0.82 }),
    false,
  );
  foundation.position.y = -1.02;
  foundation.receiveShadow = true;
  group.add(foundation);
}

function addSkirt(group: THREE.Group, radius: number, height = 0.60) {
  const shell = mesh(new THREE.CylinderGeometry(radius * 0.62, radius * 0.62, height, 20), carbonSteel());
  shell.position.y = -0.75;
  group.add(shell);
  for (const x of [-radius * 0.42, radius * 0.42]) {
    for (const z of [-radius * 0.42, radius * 0.42]) {
      const foot = mesh(new THREE.BoxGeometry(0.16, 0.10, 0.16), carbonSteel());
      foot.position.set(x, -1.05, z);
      group.add(foot);
    }
  }
}

function addPlatformAndLadder(group: THREE.Group, radius: number, height: number) {
  const platformLevels = [height * 0.18, height * 0.52, height * 0.82];
  platformLevels.forEach((deckY) => {
    const deck = mesh(new THREE.TorusGeometry(radius * 1.16, 0.045, 8, 36), yellowSafety());
    deck.rotation.x = Math.PI / 2;
    deck.position.y = deckY;
    group.add(deck);
    for (let index = 0; index < 12; index += 1) {
      const angle = (index / 12) * Math.PI * 2;
      const x = Math.cos(angle) * radius * 1.13;
      const z = Math.sin(angle) * radius * 1.13;
      const post = mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.38, 8), yellowSafety());
      post.position.set(x, deckY + 0.20, z);
      group.add(post);
    }
    for (const railY of [deckY + 0.10, deckY + 0.38]) {
      const rail = mesh(new THREE.TorusGeometry(radius * 1.13, 0.018, 6, 36), yellowSafety());
      rail.rotation.x = Math.PI / 2;
      rail.position.y = railY;
      group.add(rail);
    }
    for (const angle of [0, Math.PI / 2, Math.PI, Math.PI * 1.5]) {
      const beam = cylinderBetween(
        new THREE.Vector3(Math.cos(angle) * radius * 0.72, deckY, Math.sin(angle) * radius * 0.72),
        new THREE.Vector3(Math.cos(angle) * radius * 1.12, deckY, Math.sin(angle) * radius * 1.12),
        0.018,
        carbonSteel(),
      );
      group.add(beam);
    }
  });

  const ladderX = radius * 1.30;
  const ladderZ = radius * 0.82;
  const ladderBottom = -0.48;
  const ladderTop = platformLevels[2] + 0.18;
  const ladderMaterial = carbonSteel();
  group.add(
    cylinderBetween(new THREE.Vector3(ladderX, ladderBottom, ladderZ), new THREE.Vector3(ladderX, ladderTop, ladderZ), 0.022, ladderMaterial),
    cylinderBetween(new THREE.Vector3(ladderX, ladderBottom, ladderZ + 0.34), new THREE.Vector3(ladderX, ladderTop, ladderZ + 0.34), 0.022, ladderMaterial),
  );
  const rungCount = Math.ceil((ladderTop - ladderBottom) / 0.24);
  for (let rung = 0; rung <= rungCount; rung += 1) {
    const y = ladderBottom + (ladderTop - ladderBottom) * rung / rungCount;
    group.add(cylinderBetween(
      new THREE.Vector3(ladderX, y, ladderZ),
      new THREE.Vector3(ladderX, y, ladderZ + 0.34),
      0.016,
      ladderMaterial,
    ));
  }
  for (let level = ladderBottom + 0.65; level < ladderTop; level += 0.72) {
    const hoop = mesh(new THREE.TorusGeometry(0.30, 0.015, 6, 20), yellowSafety());
    hoop.rotation.x = Math.PI / 2;
    hoop.position.set(ladderX, level, ladderZ + 0.17);
    group.add(hoop);
  }
}

function addNozzle(group: THREE.Group, position: THREE.Vector3, direction: THREE.Vector3) {
  const nozzle = mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.28, 16), pipeSteel());
  nozzle.position.copy(position);
  nozzle.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.clone().normalize());
  group.add(nozzle);
  const flange = mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.055, 20), carbonSteel());
  flange.position.copy(position.clone().add(direction.clone().normalize().multiplyScalar(0.16)));
  flange.quaternion.copy(nozzle.quaternion);
  group.add(flange);
}

function addVessel(group: THREE.Group, descriptor: IndustrialEquipmentDescriptor, horizontal = false) {
  const radius = 0.48;
  const length = horizontal ? 1.55 : 2.35;
  const shell = mesh(new THREE.CylinderGeometry(radius, radius, length, 32), descriptor.category === "tank" ? carbonSteel() : insulation());
  if (horizontal) shell.rotation.z = Math.PI / 2;
  shell.position.y = horizontal ? 0.12 : 0.20;
  group.add(shell);
  for (const end of horizontal ? [-length / 2, length / 2] : [-length / 2, length / 2]) {
    const head = mesh(new THREE.SphereGeometry(radius, 24, 12), stainless());
    head.scale.set(1, 0.42, 1);
    if (horizontal) {
      head.rotation.z = end < 0 ? -Math.PI / 2 : Math.PI / 2;
      head.position.set(end, 0.12, 0);
    } else {
      head.position.set(0, end + 0.20, 0);
      if (end > 0) head.rotation.z = Math.PI;
    }
    group.add(head);
  }
  if (horizontal) {
    addFoundation(group, length * 1.12, 0.90);
    for (const x of [-0.48, 0.48]) {
      const saddle = mesh(new THREE.BoxGeometry(0.16, 0.58, 0.72), carbonSteel());
      saddle.position.set(x, -0.62, 0);
      group.add(saddle);
    }
  } else {
    addSkirt(group, radius);
  }
  addNozzle(group, new THREE.Vector3(0, horizontal ? 0.86 : 1.42, 0), new THREE.Vector3(0, 1, 0));
  addNozzle(group, new THREE.Vector3(horizontal ? length / 2 : radius, horizontal ? 0.12 : -0.50, 0), new THREE.Vector3(1, 0, 0));
}

function addTower(group: THREE.Group, descriptor: IndustrialEquipmentDescriptor) {
  const radius = descriptor.category === "desorber" ? 0.50 : 0.58;
  const height = descriptor.category === "desorber" ? 3.65 : 4.25;
  const shell = mesh(new THREE.CylinderGeometry(radius, radius * 1.04, height, 36), insulation());
  shell.position.y = 0.18;
  group.add(shell);
  const top = mesh(new THREE.SphereGeometry(radius, 28, 14), insulation());
  top.scale.set(1, 0.38, 1);
  top.position.y = height / 2 + 0.18;
  group.add(top);
  const bottom = mesh(new THREE.SphereGeometry(radius * 1.04, 28, 14), stainless());
  bottom.scale.set(1, 0.38, 1);
  bottom.position.y = -height / 2 + 0.18;
  bottom.rotation.z = Math.PI;
  group.add(bottom);
  for (const y of [-height * 0.34, -height * 0.12, height * 0.12, height * 0.34]) {
    const band = mesh(new THREE.TorusGeometry(radius * 1.02, 0.035, 8, 32), carbonSteel());
    band.rotation.x = Math.PI / 2;
    band.position.y = y;
    group.add(band);
  }
  addSkirt(group, radius, 0.66);
  addPlatformAndLadder(group, radius, height);
  addNozzle(group, new THREE.Vector3(radius, 0.92, 0), new THREE.Vector3(1, 0, 0));
  addNozzle(group, new THREE.Vector3(-radius, -0.78, 0), new THREE.Vector3(-1, 0, 0));
  if (descriptor.category === "absorber" || descriptor.category === "desorber") {
    for (let index = 0; index < 7; index += 1) {
      const tray = mesh(new THREE.CylinderGeometry(radius * 0.82, radius * 0.82, 0.018, 24), carbonSteel());
      tray.position.y = -height * 0.34 + index * height * 0.11;
      group.add(tray);
    }
  }
    }

  function addHeatExchanger(group: THREE.Group, descriptor: IndustrialEquipmentDescriptor) {
    const horizontal = true;
    const shell = mesh(new THREE.CylinderGeometry(0.42, 0.42, 2.20, 32), stainless());
    shell.rotation.z = Math.PI / 2;
    shell.position.y = 0.18;
    group.add(shell);
    for (const x of [-1.10, 1.10]) {
      const channel = mesh(new THREE.SphereGeometry(0.42, 24, 12), carbonSteel());
      channel.scale.set(0.48, 1, 1);
      channel.position.set(x, 0.18, 0);
      group.add(channel);
    }
    for (const x of [-0.72, 0.72]) {
      const saddle = mesh(new THREE.BoxGeometry(0.18, 0.58, 0.64), carbonSteel());
      saddle.position.set(x, -0.52, 0);
      group.add(saddle);
    }
    addNozzle(group, new THREE.Vector3(-1.18, 0.60, 0.25), new THREE.Vector3(0, 1, 0));
    addNozzle(group, new THREE.Vector3(1.18, 0.60, 0.25), new THREE.Vector3(0, 1, 0));
    addFoundation(group, 2.55, 0.82);
    void horizontal;
    void descriptor;
  }

  function addRotatingEquipment(
    group: THREE.Group,
    descriptor: IndustrialEquipmentDescriptor,
    pump = false,
  ) {
    addFoundation(group, pump ? 1.80 : 2.20, 1.05);
    const base = mesh(new THREE.BoxGeometry(pump ? 1.55 : 1.90, 0.14, 0.72), carbonSteel());
    base.position.y = -0.82;
    group.add(base);
    const casing = pump
      ? mesh(new THREE.TorusGeometry(0.38, 0.16, 14, 30), carbonSteel())
      : mesh(new THREE.CylinderGeometry(0.44, 0.44, 1.22, 32), carbonSteel());
    if (!pump) casing.rotation.z = Math.PI / 2;
    casing.position.set(pump ? -0.38 : -0.20, -0.08, 0);
    group.add(casing);
    const motorLength = pump ? 0.86 : 1.05;
    const motor = mesh(new THREE.CylinderGeometry(0.30, 0.30, motorLength, 24), motorBlue());
    motor.rotation.z = Math.PI / 2;
    motor.position.set(pump ? 0.58 : 0.78, -0.08, 0);
    group.add(motor);
    const shaft = mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.52, 12), stainless());
    shaft.rotation.z = Math.PI / 2;
    shaft.position.set(pump ? 0.18 : 0.30, -0.08, 0);
    group.add(shaft);
    for (const end of [-motorLength / 2, motorLength / 2]) {
      const flange = mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.055, 20), carbonSteel());
      flange.rotation.z = Math.PI / 2;
      flange.position.set((pump ? 0.58 : 0.78) + end, -0.08, 0);
      group.add(flange);
    }
    addNozzle(group, new THREE.Vector3(-0.78, 0.28, 0), new THREE.Vector3(-1, 0, 0));
    addNozzle(group, new THREE.Vector3(pump ? 0.12 : 0.48, 0.35, 0), new THREE.Vector3(1, 0, 0));
    void descriptor;
  }

  function addFilter(group: THREE.Group) {
    addVessel(group, {
      tag: "",
      label: "",
      equipmentType: "filter",
      category: "filter",
      approximate: false,
      diameterM: null,
      heightM: null,
      dutyKw: null,
      powerKw: null,
      sizingStatus: "unavailable",
    }, true);
    const basket = mesh(new THREE.CylinderGeometry(0.32, 0.32, 1.12, 16), carbonSteel());
    basket.rotation.z = Math.PI / 2;
    basket.position.y = 0.12;
    group.add(basket);
  }

  function addMembrane(group: THREE.Group) {
    const frame = mesh(new THREE.BoxGeometry(1.70, 0.12, 1.20), carbonSteel());
    frame.position.y = -0.82;
    group.add(frame);
    for (const x of [-0.58, 0, 0.58]) {
      const module = mesh(new THREE.CylinderGeometry(0.24, 0.24, 1.75, 24), insulation());
      module.rotation.z = Math.PI / 2;
      module.position.set(x, 0.08, 0);
      group.add(module);
      const flange = mesh(new THREE.CylinderGeometry(0.30, 0.30, 0.055, 20), carbonSteel());
      flange.rotation.z = Math.PI / 2;
      flange.position.set(x - 0.88, 0.08, 0);
      group.add(flange);
    }
    addNozzle(group, new THREE.Vector3(-0.88, 0.42, 0.42), new THREE.Vector3(-1, 0, 0));
    addNozzle(group, new THREE.Vector3(0.88, 0.42, 0.42), new THREE.Vector3(1, 0, 0));
    addFoundation(group, 1.95, 1.28);
  }

  function addValve(group: THREE.Group) {
    const body = mesh(new THREE.SphereGeometry(0.25, 18, 12), carbonSteel());
    body.scale.set(1.25, 0.72, 0.72);
    group.add(body);
    const stem = mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.52, 10), stainless());
    stem.position.y = 0.38;
    group.add(stem);
    const wheel = mesh(new THREE.TorusGeometry(0.18, 0.025, 8, 18), yellowSafety());
    wheel.position.y = 0.70;
    group.add(wheel);
    for (const x of [-0.42, 0.42]) {
      const pipe = mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.34, 12), pipeSteel());
      pipe.rotation.z = Math.PI / 2;
      pipe.position.x = x;
      group.add(pipe);
    }
  }

  function addCarbonLoop(group: THREE.Group, descriptor: IndustrialEquipmentDescriptor) {
    addVessel(group, descriptor, true);
    for (const y of [-0.22, 0.12, 0.46]) {
      const port = mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.30, 12), pipeSteel());
      port.position.set(0.72, y, 0.32);
      group.add(port);
    }
  }

  function addUnknownVessel(group: THREE.Group, descriptor: IndustrialEquipmentDescriptor) {
    addVessel(group, descriptor, false);
    const marker = mesh(
      new THREE.TorusGeometry(0.12, 0.018, 8, 20),
      new THREE.MeshBasicMaterial({ color: "#2878F0" }),
    );
    marker.position.set(0.58, 1.48, 0);
    group.add(marker);
  }

  export function createIndustrialEquipment(
    descriptor: IndustrialEquipmentDescriptor,
  ): THREE.Group {
    const group = new THREE.Group();
    switch (descriptor.category) {
      case "absorber":
      case "desorber":
      case "column":
        addTower(group, descriptor);
        break;
      case "separator":
      case "tank":
      case "vessel":
        addVessel(group, descriptor, descriptor.category !== "vessel");
        break;
      case "heat-exchanger":
      case "reboiler":
      case "cooler":
      case "heater":
        addHeatExchanger(group, descriptor);
        break;
      case "pump":
        addRotatingEquipment(group, descriptor, true);
        break;
      case "compressor":
      case "blower":
      case "fan":
        addRotatingEquipment(group, descriptor, false);
        break;
      case "filter":
        addFilter(group);
        break;
      case "membrane":
        addMembrane(group);
        break;
      case "valve":
        addValve(group);
        break;
      case "carbonator":
      case "calciner":
        addCarbonLoop(group, descriptor);
        break;
      default:
        addUnknownVessel(group, descriptor);
        break;
    }

    const scaleX = descriptor.diameterM && descriptor.diameterM > 0
      ? Math.max(0.75, Math.min(1.45, descriptor.diameterM / 1.1))
      : 1;
    const scaleY = descriptor.heightM && descriptor.heightM > 0
      ? Math.max(0.75, Math.min(1.45, descriptor.heightM / 4.0))
      : 1;
    group.scale.set(scaleX, scaleY, scaleX);
    group.userData.dimensionBasis = descriptor.diameterM || descriptor.heightM
      ? "Available process dimensions applied as conceptual visual proportions"
      : "Conceptual proportions only";
    group.userData.approximate = descriptor.approximate;
    group.userData.category = descriptor.category;
    group.userData.equipmentDescriptor = descriptor;
    return group;
  }
