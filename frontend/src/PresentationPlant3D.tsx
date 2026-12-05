import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { ProcessSynthesisRun } from "./api";
import { presentationDemo as demo } from "./presentationDemoData";
import {
  createIndustrialEquipment,
  describeIndustrialEquipment,
} from "./IndustrialEquipment3D";
import type { IndustrialEquipmentDescriptor } from "./IndustrialEquipment3D";

type PlantItem = {
  descriptor: IndustrialEquipmentDescriptor;
  position: THREE.Vector3;
};

const equipmentPositions: Record<string, [number, number, number]> = {
  "B-101": [-10.8, 0, 1.8],
  "E-101": [-7.8, 0, 1.8],
  "T-101": [-3.8, 0, 1.2],
  "E-102": [1.2, 0, 4.2],
  "P-101A/B": [4.5, 0, 4.2],
  "V-401": [7.4, 0, 4.2],
  "T-201": [1.2, 0, -3.6],
  "E-201": [1.2, -0.55, -6.4],
  "E-202": [5.0, 0, -3.6],
  "V-301": [8.2, 0, -3.6],
};
const fallbackCameraTarget: [number, number, number] = [-1, 0.35, 0];

function fallbackCameraPosition(aspect: number): [number, number, number] {
  const target = new THREE.Vector3(...fallbackCameraTarget);
  const direction = new THREE.Vector3(7.5, 7.75, 18.5).normalize();
  const widthFitDistance = (34 / (2 * Math.tan(Math.PI / 8) * Math.max(aspect, 0.5))) * 1.02;
  const distance = Math.max(21.4, widthFitDistance);
  direction.multiplyScalar(distance);
  return [target.x + direction.x, target.y + direction.y, target.z + direction.z];
}

const demoEquipmentRecords: Record<string, unknown>[] = demo.equipment.map((item) => ({
  tag: item.tag,
  service: item.name,
  equipment_type: item.type,
  sizing_status: item.design,
}));

function createTagSprite(text: string) {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 128;
  const context = canvas.getContext("2d");
  if (!context) return null;
  context.fillStyle = "rgba(255, 255, 255, 0.96)";
  context.strokeStyle = "#315ee8";
  context.lineWidth = 8;
  context.beginPath();
  context.roundRect(16, 20, 480, 88, 18);
  context.fill();
  context.stroke();
  context.fillStyle = "#183451";
  context.font = "700 64px Arial, sans-serif";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(text, 256, 65, 450);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
    map: texture,
    transparent: true,
    depthTest: false,
    depthWrite: false,
  }));
  sprite.scale.set(2.1, 0.75, 1);
  return sprite;
}

function createPipe(
  scene: THREE.Scene,
  points: Array<[number, number, number]>,
  color: string,
  radius: number,
) {
  const curve = new THREE.CatmullRomCurve3(
    points.map(([x, y, z]) => new THREE.Vector3(x, y, z)),
    false,
    "centripetal",
    0.15,
  );
  const material = new THREE.MeshStandardMaterial({
    color,
    metalness: 0.58,
    roughness: 0.32,
  });
  const pipe = new THREE.Mesh(new THREE.TubeGeometry(curve, 32, radius, 10, false), material);
  pipe.castShadow = true;
  pipe.receiveShadow = true;
  scene.add(pipe);
  return pipe;
}

function addPipeSupport(scene: THREE.Scene, x: number, z: number, y = -1.35) {
  const steel = new THREE.MeshStandardMaterial({ color: "#596875", metalness: 0.55, roughness: 0.45 });
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.8, 10), steel);
  post.position.set(x, y - 0.4, z);
  post.castShadow = true;
  scene.add(post);
  const shoe = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.08, 0.32), steel);
  shoe.position.set(x, y - 0.82, z);
  shoe.castShadow = true;
  scene.add(shoe);
}

function streamColor(stream: Record<string, unknown>) {
  const label = `${String(stream.tag ?? "")} ${String(stream.name ?? "")} ${String(stream.phase ?? "")}`.toLowerCase();
  if (/co2|product/.test(label)) return "#AB6B39";
  if (/cool|water|cw/.test(label)) return "#59A9C6";
  if (/steam|thermal|heating|stm/.test(label)) return "#D28B36";
  if (/solvent|amine|rich|lean|liquid/.test(label)) return "#19816F";
  return "#477FAF";
}

function makeProjectItems(model: ProcessSynthesisRun) {
  const count = model.equipment.length;
  return model.equipment.map((record, index) => {
    const descriptor = describeIndustrialEquipment(record, index);
    const spacing = 3.8;
    return {
      descriptor,
      record,
      position: new THREE.Vector3((index - (count - 1) / 2) * spacing, 0, 0),
    };
  });
}

export type EquipmentTooltipData = {
  tag: string;
  name: string;
  type: string;
  processFunction: string;
  temperature: string;
  pressure: string;
  flow: string;
  duty: string;
  power: string;
  dimensions: string;
  provenance: string;
  status: "ACTUAL" | "ASSUMED" | "REFERENCE-BASED" | "PRELIMINARY";
};

function formatUnknownNumber(value: unknown, unit: string): string | null {
  if (typeof value === "number" && Number.isFinite(value)) return `${value.toLocaleString(undefined, { maximumSignificantDigits: 7 })} ${unit}`;
  if (typeof value === "string" && value.trim()) return `${value} ${unit}`;
  return null;
}

export function buildEquipmentTooltipData(
  tag: string,
  liveSizing: Record<string, unknown> | null = null,
  model: ProcessSynthesisRun | null = null,
): EquipmentTooltipData {
  const demoRecord = demo.equipment.find((item) => item.tag === tag);
  if (model) {
    const record = model.equipment.find((item) => String(item.equipment_id ?? item.tag ?? "") === tag
      || String(item.tag ?? "") === tag);
    const sizing = record?.sizing_status ? String(record.sizing_status) : "Not available";
    return {
      tag,
      name: String(record?.name ?? record?.service ?? "Not available"),
      type: String(record?.equipment_type ?? record?.type ?? "Not available"),
      processFunction: String(record?.service ?? record?.process_function ?? "Not available"),
      temperature: "Not available",
      pressure: "Not available",
      flow: "Not available",
      duty: formatUnknownNumber(record?.design_duty ?? record?.duty, "kW") ?? "Not available",
      power: formatUnknownNumber(record?.design_power ?? record?.power, "kW") ?? "Not available",
      dimensions: record?.preliminary_dimensions && typeof record.preliminary_dimensions === "object"
        ? Object.entries(record.preliminary_dimensions as Record<string, unknown>)
            .filter(([, value]) => value !== null && value !== undefined)
            .map(([key, value]) => `${key.replace(/_/g, " ")}: ${String(value)}`)
            .join("; ") || "Not available"
        : "Not available",
      provenance: "Existing project synthesis/equipment model",
      status: /ready|preliminary|calculated/i.test(sizing) ? "PRELIMINARY" : "ASSUMED",
    };
  }

  const sizingKey = tag === "B-101"
    ? "flue_gas_blower"
    : tag === "T-101"
      ? "absorber"
      : tag === "T-201"
        ? "stripper"
        : tag === "E-102"
          ? "lean_rich_heat_exchanger"
          : tag === "E-201"
            ? "reboiler"
            : tag === "E-202"
              ? "condenser"
              : null;
  const block = sizingKey && liveSizing && typeof liveSizing[sizingKey] === "object"
    ? liveSizing[sizingKey] as Record<string, unknown>
    : null;
  const blockResults = block?.results && typeof block.results === "object"
    ? block.results as Record<string, unknown>
    : {};
  const dimensions = blockResults && Object.keys(blockResults).length
    ? Object.entries(blockResults)
        .filter(([key]) => /diameter|height|area|volume|packing/i.test(key))
        .map(([key, value]) => `${key.replace(/_/g, " ")}: ${String(value)}`)
        .join("; ") || "Not available"
    : "Not available";
  const duty = formatUnknownNumber(blockResults.duty_kw ?? blockResults.duty_gj_h, blockResults.duty_gj_h !== undefined ? "GJ/h" : "kW");
  const power = formatUnknownNumber(blockResults.shaft_power_kw_preliminary ?? blockResults.power_kw, "kW");
  const temperature = tag === "T-101"
    ? "40°C · absorber inlet"
    : tag === "T-201"
      ? "82°C rich solvent · 1.8 bar(a) stripper"
      : "Not available";
  const pressure = tag === "T-101"
    ? "1.05 bar(a)"
    : tag === "T-201"
      ? "1.8 bar(a)"
      : "Not available";
  const flow = tag === "B-101" || tag === "T-101" || tag === "E-101"
    ? "400,000 Nm³/h flue gas"
    : tag === "P-101A/B" || tag === "V-401"
      ? "3,200 m³/h solvent loop"
      : tag === "T-201" || tag === "V-301"
        ? "155.7 t CO₂/h captured"
        : "Not available";

  return {
    tag,
    name: demoRecord?.name ?? "Not available",
    type: demoRecord?.type ?? "Not available",
    processFunction: demoRecord?.name ?? "Not available",
    temperature,
    pressure,
    flow,
    duty: duty ?? "Not available",
    power: power ?? "Not available",
    dimensions: dimensions,
    provenance: block
      ? "Live Phase 3 sizing output; existing DEMO process basis"
      : "Northshore fictional presentation dataset",
    status: block?.status === "ready" ? "PRELIMINARY" : block ? "ASSUMED" : "ASSUMED",
  };
}

export default function PresentationPlant3D({
  model,
  liveSizing,
}: {
  model?: ProcessSynthesisRun | null;
  liveSizing?: Record<string, unknown> | null;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [selectedTag, setSelectedTag] = useState(
    () => model?.equipment[0] ? describeIndustrialEquipment(model.equipment[0], 0).tag : "T-101",
  );
  const [cameraPreset, setCameraPreset] = useState("overall");
  const [sceneError, setSceneError] = useState<string | null>(null);
  const [hoverTag, setHoverTag] = useState<string | null>(null);
  const [tooltipPosition, setTooltipPosition] = useState({ x: 12, y: 12 });

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const canvas = document.createElement("canvas");
    canvas.className = "scientific-three-canvas";
    canvas.setAttribute("role", "img");
    canvas.setAttribute(
      "aria-label",
      `${model ? "Interactive project-specific" : "Interactive conceptual"} 3D carbon capture plant. Drag to rotate, scroll to zoom, and right-drag to pan.`,
    );
    canvas.tabIndex = 0;
    host.appendChild(canvas);
    canvasRef.current = canvas;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
    } catch (error) {
      console.error("Presentation Plant 3D WebGL initialization failed:", error);
      host.removeChild(canvas);
      canvasRef.current = null;
      setSceneError("WebGL is unavailable. The interactive plant model could not be initialized in this browser.");
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.0;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#dce5eb");
    scene.fog = new THREE.Fog("#dce5eb", 48, 100);
    const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 120);
    const projectLength = Math.max(0, (model?.equipment.length ?? 1) - 1) * 3.8;
    const aspect = host.clientWidth / Math.max(host.clientHeight, 1);
    if (model) camera.position.set(0, 9.3, Math.max(22, projectLength * 1.35));
    else camera.position.set(...fallbackCameraPosition(aspect));
    cameraRef.current = camera;

    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.07;
    controls.minDistance = 7;
    controls.maxDistance = 50;
    controls.maxPolarAngle = Math.PI * 0.49;
    controls.target.set(model ? 0 : -1, 0.35, 0);
    controlsRef.current = controls;

    scene.add(new THREE.HemisphereLight("#e7f1ff", "#4d5860", 1.55));
    const keyLight = new THREE.DirectionalLight("#fff5e8", 2.45);
    keyLight.position.set(-8, 18, 12);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(2048, 2048);
    keyLight.shadow.camera.left = -22;
    keyLight.shadow.camera.right = 22;
    keyLight.shadow.camera.top = 22;
    keyLight.shadow.camera.bottom = -22;
    scene.add(keyLight);
    const fillLight = new THREE.DirectionalLight("#b5d1ef", 0.85);
    fillLight.position.set(12, 8, -9);
    scene.add(fillLight);

    const plantWidth = model ? Math.max(38, projectLength + 16) : 31;
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(plantWidth, 22),
      new THREE.MeshStandardMaterial({ color: "#929da3", roughness: 0.92, metalness: 0.03 }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -1.84;
    ground.receiveShadow = true;
    scene.add(ground);
    const grid = new THREE.GridHelper(plantWidth - 2, Math.ceil((plantWidth - 2) / 2), "#75838a", "#aeb9be");
    const gridMaterials = Array.isArray(grid.material) ? grid.material : [grid.material];
    gridMaterials.forEach((material) => {
      material.transparent = true;
      material.opacity = 0.18;
    });
    grid.position.y = -1.82;
    scene.add(grid);
    if (!model) {
      const accessRoad = new THREE.Mesh(
        new THREE.BoxGeometry(32, 0.035, 1.5),
        new THREE.MeshStandardMaterial({ color: "#858d91", roughness: 0.92 }),
      );
      accessRoad.position.set(-0.5, -1.80, 8.6);
      scene.add(accessRoad);
      const stack = new THREE.Mesh(
        new THREE.CylinderGeometry(0.3, 0.38, 5.5, 24),
        new THREE.MeshStandardMaterial({ color: "#757e83", metalness: 0.52, roughness: 0.42 }),
      );
      stack.position.set(-2.7, 0.91, 0);
      stack.castShadow = true;
      scene.add(stack);
      const stackTag = createTagSprite("STACK");
      if (stackTag) {
        stackTag.position.set(-2.7, 4.0, 0);
        scene.add(stackTag);
      }
    }

    const positions = new Map<string, THREE.Vector3>();
    const itemGroups: THREE.Group[] = [];
    const liveEquipment = liveSizing ?? null;
    const records = model?.equipment ?? demoEquipmentRecords.map((record) => {
      const tag = String(record.tag ?? "");
      const key = tag === "B-101"
        ? "flue_gas_blower"
        : tag === "T-101"
          ? "absorber"
          : tag === "T-201"
            ? "stripper"
            : tag === "E-102"
              ? "lean_rich_heat_exchanger"
              : tag === "E-201"
                ? "reboiler"
                : tag === "E-202"
                  ? "condenser"
                  : null;
      const block = key && liveEquipment && typeof liveEquipment[key] === "object"
        ? liveEquipment[key] as Record<string, unknown>
        : null;
      const blockResults = block?.results && typeof block.results === "object"
        ? block.results as Record<string, unknown>
        : {};
      const diameter = blockResults.diameter_m_preliminary
        ?? blockResults.heat_transfer_area_m2
        ?? null;
      return {
        ...record,
        sizing_status: block?.status === "ready" ? "preliminary_calculated" : "missing_or_blocked",
        preliminary_dimensions: diameter !== null
          ? {
              diameter_m: blockResults.diameter_m_preliminary ?? null,
              height_m: blockResults.packing_height_m ?? null,
              heat_transfer_area_m2: blockResults.heat_transfer_area_m2 ?? null,
            }
          : {},
        design_power: blockResults.shaft_power_kw_preliminary !== undefined
          ? { value: blockResults.shaft_power_kw_preliminary, unit: "kW" }
          : {},
        design_duty: blockResults.duty_kw !== undefined
          ? { value: blockResults.duty_kw, unit: "kW" }
          : {},
      };
    });
    const items: PlantItem[] = model
      ? makeProjectItems(model)
      : demo.equipment.map((row, index) => {
        const position = equipmentPositions[row.tag] ?? [index * 2.4, 0, 0];
        return {
          descriptor: describeIndustrialEquipment(records[index] ?? {}, index),
          position: new THREE.Vector3(...position),
        };
      });

    items.forEach((item) => {
      const group = createIndustrialEquipment(item.descriptor);
      group.position.copy(item.position);
      group.userData.equipmentTag = item.descriptor.tag;
      group.userData.equipmentLabel = item.descriptor.label;
      if (!model) {
        const category = item.descriptor.category;
        if (category === "absorber" || category === "desorber") {
          group.scale.set(1.55, 1.85, 1.55);
        } else if (category === "heat-exchanger" || category === "reboiler" || category === "cooler") {
          group.scale.set(1.45, 1.45, 1.45);
        } else if (category === "blower" || category === "pump") {
          group.scale.set(1.40, 1.40, 1.40);
        } else if (category === "separator" || category === "tank" || category === "vessel") {
          group.scale.set(1.45, 1.45, 1.45);
        } else {
          group.scale.set(1.30, 1.30, 1.30);
        }
      }
      const tag = createTagSprite(item.descriptor.tag);
      if (tag) {
        const baseLabelHeight = item.descriptor.category === "absorber" || item.descriptor.category === "desorber" ? 3.3 : 1.9;
        const labelLift = !model && (item.descriptor.tag === "E-101" || item.descriptor.tag === "V-401") ? 1 : 0;
        tag.position.set(0, baseLabelHeight + labelLift, 0);
        group.add(tag);
      }
      group.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.userData.equipmentTag = item.descriptor.tag;
          child.userData.parentEquipment = group;
        }
      });
      scene.add(group);
      itemGroups.push(group);
      positions.set(item.descriptor.tag, item.position);
    });

    if (model) {
      const unitPositions = new Map<string, THREE.Vector3>();
      model.unit_operations.forEach((unit) => {
        const unitId = typeof unit.id === "string" ? unit.id : "";
        const equipmentId = unitId.replace(/^U-/, "E-");
        const record = model.equipment.find((item) => item.equipment_id === equipmentId);
        const position = record ? positions.get(String(record.tag ?? "")) : undefined;
        if (unitId && position) unitPositions.set(unitId, position);
      });
      model.streams.forEach((stream) => {
        const fromId = typeof stream.from_unit_id === "string" ? stream.from_unit_id : null;
        const toId = typeof stream.to_unit_id === "string" ? stream.to_unit_id : null;
        const fromPosition = fromId ? unitPositions.get(fromId) : undefined;
        const toPosition = toId ? unitPositions.get(toId) : undefined;
        if ((!fromPosition && !toPosition) || (fromId && !fromPosition) || (toId && !toPosition)) return;
        const start = fromPosition ?? new THREE.Vector3((toPosition?.x ?? 0) - 2, 0.65, 0);
        const end = toPosition ?? new THREE.Vector3((fromPosition?.x ?? 0) + 2, 0.65, 0);
        createPipe(
          scene,
          [[start.x, 0.85, start.z], [(start.x + end.x) / 2, 1.35, (start.z + end.z) / 2], [end.x, 0.85, end.z]],
          streamColor(stream),
          0.065,
        );
      });
    } else {
      const gas = "#477FAF";
      const solvent = "#19816F";
      const cooling = "#59A9C6";
      const steam = "#D28B36";
      const co2 = "#AB6B39";
      createPipe(scene, [[-13.2, 0.65, 1.8], [-10.8, 0.65, 1.8]], gas, 0.075);
      createPipe(scene, [[-10.8, 0.65, 1.8], [-9.4, 0.65, 1.8], [-9.4, 0.65, 1.8], [-7.8, 0.65, 1.8]], gas, 0.075);
      createPipe(scene, [[-7.8, 0.65, 1.8], [-6.2, 0.65, 1.8], [-6.2, 1.1, 1.2], [-3.8, 1.1, 1.2]], gas, 0.075);
      createPipe(scene, [[-3.8, 3.8, 1.2], [-1.4, 3.8, 1.2], [0.4, 3.8, 1.2], [11.2, 3.8, 1.2]], gas, 0.075);

      createPipe(scene, [[-3.8, 0.05, 0.2], [-2.5, 0.05, -0.8], [-0.2, 0.05, -2.2], [1.2, 0.05, -3.6]], solvent, 0.072);
      createPipe(scene, [[1.2, 0.05, -3.6], [1.2, 0.05, -1.0], [1.2, 0.05, 4.2], [1.2, 0.05, 4.2]], solvent, 0.072);
      createPipe(scene, [[1.2, 0.05, 4.2], [2.2, 0.05, 4.2], [3.2, 0.05, 4.2], [4.5, 0.05, 4.2]], solvent, 0.072);
      createPipe(scene, [[4.5, 0.05, 4.2], [5.6, 0.05, 4.2], [6.5, 0.05, 4.2], [7.4, 0.05, 4.2]], solvent, 0.072);
      createPipe(scene, [[7.4, 0.05, 4.2], [7.4, 2.4, 4.2], [7.4, 2.4, 1.2], [-3.8, 2.4, 1.2]], solvent, 0.072);

      createPipe(scene, [[1.2, 2.8, -3.6], [2.8, 2.8, -3.6], [2.8, 2.8, -3.6], [5.0, 2.8, -3.6]], co2, 0.075);
      createPipe(scene, [[5.0, 2.8, -3.6], [6.2, 2.8, -3.6], [6.8, 1.2, -3.6], [8.2, 1.2, -3.6]], co2, 0.075);
      createPipe(scene, [[8.2, 1.2, -3.6], [9.6, 1.2, -3.6], [11.0, 1.2, -3.6], [11.0, 1.2, -3.6]], co2, 0.075);

      createPipe(scene, [[1.2, -0.4, -6.4], [1.2, 1.0, -6.4], [1.2, 1.0, -4.8], [1.2, 2.0, -3.6]], steam, 0.065);
      createPipe(scene, [[-1.2, -0.8, -6.4], [-0.2, -0.8, -6.4], [0.4, -0.8, -6.4], [1.2, -0.8, -6.4]], steam, 0.055);

      createPipe(scene, [[5.0, 1.4, -3.6], [5.0, 3.2, -3.6], [5.0, 3.2, -1.2], [5.0, 3.2, 1.2]], cooling, 0.055);
      createPipe(scene, [[8.2, 0.2, -3.6], [9.2, 0.2, -3.6], [9.2, 0.2, -1.0], [9.2, 0.2, 1.2]], cooling, 0.055);
      [-10.8, -7.8, -3.8, 1.2, 4.5, 7.4, 5.0, 8.2].forEach((x) => {
        const z = x < -6 || x > 6 ? (x > 6 ? -3.6 : 1.8) : (x === 1.2 ? -3.6 : 4.2);
        const foundation = new THREE.Mesh(
          new THREE.BoxGeometry(2.2, 0.12, 1.8),
          new THREE.MeshStandardMaterial({ color: "#7d898f", roughness: 0.86, metalness: 0.08 }),
        );
        foundation.position.set(x, -1.76, z);
        foundation.receiveShadow = true;
        scene.add(foundation);
      });

      [
        [-3.8, 1.2, 4.8, 1.2],
        [1.2, -3.6, 1.2, 4.8],
        [5.0, -3.6, 1.2, 4.8],
      ].forEach(([x, z, width, depth]) => {
        const steel = new THREE.MeshStandardMaterial({ color: "#63717a", metalness: 0.62, roughness: 0.38 });
        [-width / 2, width / 2].forEach((offsetX) => {
          [-depth / 2, depth / 2].forEach((offsetZ) => {
            const post = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 1.6, 12), steel);
            post.position.set(x + offsetX, -0.95, z + offsetZ);
            post.castShadow = true;
            scene.add(post);
          });
        });
      });

      const rackSteel = new THREE.MeshStandardMaterial({ color: "#71808a", metalness: 0.58, roughness: 0.42 });
      [-10.8, -7.8, -3.8, 1.2, 4.5, 7.4].forEach((x) => {
        const support = new THREE.Mesh(new THREE.BoxGeometry(0.12, 2.1, 0.12), rackSteel);
        support.position.set(x, -0.75, 6.2);
        support.castShadow = true;
        scene.add(support);
      });
      const rack = new THREE.Mesh(new THREE.BoxGeometry(20.0, 0.16, 0.16), rackSteel);
      rack.position.set(-1.7, 0.30, 6.2);
      rack.castShadow = true;
      scene.add(rack);
      const rackPipe = new THREE.Mesh(
        new THREE.TubeGeometry(
          new THREE.LineCurve3(
            new THREE.Vector3(-10.8, 0.64, 6.2),
            new THREE.Vector3(7.4, 0.64, 6.2),
          ),
          1,
          0.035,
          8,
          false,
        ),
        new THREE.MeshStandardMaterial({ color: "#19816F", metalness: 0.55, roughness: 0.35 }),
      );
      rackPipe.castShadow = true;
      scene.add(rackPipe);
    }

    const selectionRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.9, 0.035, 8, 48),
      new THREE.MeshBasicMaterial({ color: "#315ee8" }),
    );
    selectionRing.rotation.x = Math.PI / 2;
    selectionRing.position.y = -1.72;
    scene.add(selectionRing);
    const hoverRing = new THREE.Mesh(
      new THREE.TorusGeometry(1.18, 0.055, 10, 56),
      new THREE.MeshBasicMaterial({ color: "#f0c65c", transparent: true, opacity: 0.95 }),
    );
    hoverRing.rotation.x = Math.PI / 2;
    hoverRing.position.y = -1.68;
    hoverRing.visible = false;
    scene.add(hoverRing);
    const updateSelectionRing = (tag: string) => {
      const position = positions.get(tag);
      if (position) selectionRing.position.set(position.x, -1.72, position.z);
    };
    updateSelectionRing(selectedTag);

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const locateTag = (event: PointerEvent) => {
      const bounds = canvas.getBoundingClientRect();
      pointer.set(
        ((event.clientX - bounds.left) / bounds.width) * 2 - 1,
        -((event.clientY - bounds.top) / bounds.height) * 2 + 1,
      );
      raycaster.setFromCamera(pointer, camera);
      const hit = raycaster.intersectObjects(itemGroups, true).find((intersection) => intersection.object.userData.equipmentTag);
      return typeof hit?.object.userData.equipmentTag === "string"
        ? String(hit.object.userData.equipmentTag)
        : null;
    };
    const positionTooltip = (event: PointerEvent) => {
      const bounds = host.getBoundingClientRect();
      const width = 294;
      const height = 238;
      const localX = event.clientX - bounds.left;
      const localY = event.clientY - bounds.top;
      setTooltipPosition({
        x: Math.max(8, Math.min(localX + 14, bounds.width - width - 8)),
        y: Math.max(8, Math.min(localY + 14, bounds.height - height - 8)),
      });
    };
    const onPointerMove = (event: PointerEvent) => {
      const tag = locateTag(event);
      setHoverTag(tag);
      if (tag) {
        const position = positions.get(tag);
        if (position) hoverRing.position.set(position.x, -1.68, position.z);
        hoverRing.visible = true;
        positionTooltip(event);
      } else {
        hoverRing.visible = false;
      }
    };
    const onPointerLeave = () => {
      setHoverTag(null);
      hoverRing.visible = false;
    };
    let pointerDown: { x: number; y: number } | null = null;
    const onPointerDown = (event: PointerEvent) => {
      pointerDown = { x: event.clientX, y: event.clientY };
    };
    const onPointerUp = (event: PointerEvent) => {
      if (!pointerDown || Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y) > 5) {
        pointerDown = null;
        return;
      }
      pointerDown = null;
      const tag = locateTag(event);
      if (typeof tag === "string") {
        setSelectedTag(tag);
        setHoverTag(tag);
        positionTooltip(event);
        updateSelectionRing(tag);
        const position = positions.get(tag);
        if (position) hoverRing.position.set(position.x, -1.68, position.z);
        hoverRing.visible = true;
      }
    };
    canvas.addEventListener("pointerdown", onPointerDown);
    canvas.addEventListener("pointerup", onPointerUp);
    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerleave", onPointerLeave);

    const resizeObserver = new ResizeObserver(() => {
      const width = Math.max(host.clientWidth, 1);
      const height = Math.max(host.clientHeight, 1);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    });
    resizeObserver.observe(host);
    const render = () => {
      controls.update();
      renderer.render(scene, camera);
      animationId = requestAnimationFrame(render);
    };
    let animationId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(animationId);
      resizeObserver.disconnect();
      controls.dispose();
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointerup", onPointerUp);
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerleave", onPointerLeave);
      renderer.dispose();
      scene.traverse((object) => {
        if (
          object instanceof THREE.Mesh
          || object instanceof THREE.Line
          || object instanceof THREE.Points
          || object instanceof THREE.Sprite
        ) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          materials.forEach((material) => {
            if (material instanceof THREE.SpriteMaterial && material.map) material.map.dispose();
            material.dispose();
          });
        }
      });
      canvas.remove();
      canvasRef.current = null;
      controlsRef.current = null;
      cameraRef.current = null;
    };
  }, [model, liveSizing]);

  function setPreset(preset: "overall" | "front" | "side" | "top") {
    const camera = cameraRef.current;
    const controls = controlsRef.current;
    if (!camera || !controls) return;
    const length = Math.max(0, (model?.equipment.length ?? 1) - 1) * 3.8;
    const distance = model ? Math.max(22, length * 1.35) : 31;
    const host = hostRef.current;
    const aspect = host ? host.clientWidth / Math.max(host.clientHeight, 1) : 1.8;
    const poses: Record<typeof preset, [number, number, number]> = model
      ? {
        overall: [0, 11, distance],
        front: [0, 5, distance],
        side: [distance, 5, 0.01],
        top: [0, distance, 0.01],
      }
      : {
        overall: fallbackCameraPosition(aspect),
        front: [0, 7, 25],
        side: [25, 7, 0.01],
        top: [0, 25, 0.01],
      };
    camera.position.set(...poses[preset]);
    controls.target.set(model ? 0 : -1, 0.35, 0);
    controls.update();
    setCameraPreset(preset);
  }

  function resetCamera() {
    setPreset("overall");
  }

  const selectedRecord = (model?.equipment ?? demoEquipmentRecords)
    .find((record) => String(record.tag ?? "") === selectedTag);
  const selectedDescription = selectedRecord
    ? [
      String(selectedRecord.service ?? selectedRecord.name ?? "Equipment"),
      String(selectedRecord.equipment_type ?? selectedRecord.type ?? "Type not available"),
      String(selectedRecord.sizing_status ?? selectedRecord.design ?? "Sizing status unavailable"),
      ...(["preliminary_dimensions", "design_duty", "design_power"] as const)
        .flatMap((key) => selectedRecord[key] === undefined || selectedRecord[key] === null
          ? []
          : [`${key.replace(/_/g, " ")}: ${JSON.stringify(selectedRecord[key])}`]),
    ].join(" | ")
    : `${selectedTag} | Design parameters not available in the selected process synthesis.`;
  const tooltipData = hoverTag
    ? buildEquipmentTooltipData(hoverTag, liveSizing ?? null, model ?? null)
    : null;

  return (
    <div className="demo-plant">
      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8, padding: "10px 12px", background: "#142640" }}>
        <strong style={{ color: "#fff", fontSize: 11, letterSpacing: ".05em", marginRight: "auto" }}>
          {model ? "PROJECT PROCESS-SYNTHESIS MODEL" : "CONCEPTUAL PLANT MODEL"}
        </strong>
        {(["overall", "front", "side", "top"] as const).map((preset) => (
          <button
            key={preset}
            type="button"
            aria-pressed={cameraPreset === preset}
            onClick={() => setPreset(preset)}
            style={{
              border: "1px solid #536781",
              borderRadius: 4,
              background: cameraPreset === preset ? "#315ee8" : "#263b57",
              color: "#fff",
              padding: "6px 9px",
              cursor: "pointer",
              fontSize: 10,
              textTransform: "capitalize",
            }}
          >
            {preset === "overall" ? "Overall plant" : preset}
          </button>
        ))}
        <button type="button" onClick={resetCamera} style={{ border: 0, borderRadius: 4, background: "#f0c65c", color: "#142640", padding: "6px 9px", cursor: "pointer", fontSize: 10, fontWeight: 700 }}>
          Reset camera
        </button>
      </div>
      <div ref={hostRef} style={{ width: "100%", height: "min(64vh, 590px)", minHeight: 390, position: "relative", background: "#e9eff5" }}>
        {sceneError && <p role="alert" style={{ padding: 18, color: "#8A3B22" }}>{sceneError}</p>}
        {tooltipData && (
          <div
            className="demo-plant__tooltip"
            role="tooltip"
            style={{ left: tooltipPosition.x, top: tooltipPosition.y }}
          >
            <div className="demo-plant__tooltip-header">
              <span>{tooltipData.tag}</span>
              <strong>{tooltipData.status}</strong>
            </div>
            <dl>
              <div><dt>Name</dt><dd>{tooltipData.name}</dd></div>
              <div><dt>Type</dt><dd>{tooltipData.type}</dd></div>
              <div><dt>Function</dt><dd>{tooltipData.processFunction}</dd></div>
              <div><dt>Temperature</dt><dd>{tooltipData.temperature}</dd></div>
              <div><dt>Pressure</dt><dd>{tooltipData.pressure}</dd></div>
              <div><dt>Flow</dt><dd>{tooltipData.flow}</dd></div>
              <div><dt>Duty</dt><dd>{tooltipData.duty}</dd></div>
              <div><dt>Power</dt><dd>{tooltipData.power}</dd></div>
              <div><dt>Dimensions</dt><dd>{tooltipData.dimensions}</dd></div>
              <div><dt>Source</dt><dd>{tooltipData.provenance}</dd></div>
            </dl>
          </div>
        )}
      </div>
      <div className="demo-plant__inspector" style={{ background: "#f8fafc" }}>
        <strong>Selected equipment</strong>
        <span>{selectedTag}</span>
        <small>
          {selectedDescription}
        </small>
      </div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 14, padding: "8px 12px", color: "#53657d", fontSize: 10 }}>
        <span><i style={{ display: "inline-block", width: 10, height: 4, background: "#477FAF", marginRight: 5 }} />Flue gas / treated gas</span>
        <span><i style={{ display: "inline-block", width: 10, height: 4, background: "#19816F", marginRight: 5 }} />MEA solvent</span>
        <span><i style={{ display: "inline-block", width: 10, height: 4, background: "#59A9C6", marginRight: 5 }} />Cooling water</span>
        <span><i style={{ display: "inline-block", width: 10, height: 4, background: "#D28B36", marginRight: 5 }} />Steam / thermal utility</span>
        <span><i style={{ display: "inline-block", width: 10, height: 4, background: "#AB6B39", marginRight: 5 }} />CO2 product</span>
      </div>
    </div>
  );
}
