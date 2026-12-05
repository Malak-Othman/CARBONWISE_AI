import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { processTopologyFor } from "./processTopology";
import {
  createIndustrialEquipment,
  describeIndustrialEquipment,
} from "./IndustrialEquipment3D";
import type { IndustrialEquipmentDescriptor } from "./IndustrialEquipment3D";

function supportsWebGL(canvas: HTMLCanvasElement) {
  try {
    return Boolean(
      canvas.getContext("webgl2") ||
      canvas.getContext("webgl") ||
      canvas.getContext("experimental-webgl"),
    );
  } catch {
    return false;
  }
}

function createRenderer(canvas: HTMLCanvasElement) {
  try {
    return new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (error) {
    console.error("WebGL renderer initialization failed:", error);
    return null;
  }
}

function disposeSceneResources(scene: THREE.Scene) {
  const geometries = new Set<THREE.BufferGeometry>();
  const materials = new Set<THREE.Material>();
  const textures = new Set<THREE.Texture>();
  scene.traverse((object) => {
    if (
      object instanceof THREE.Mesh ||
      object instanceof THREE.Line ||
      object instanceof THREE.Points
    ) {
      geometries.add(object.geometry);
    }
    if (
      !(object instanceof THREE.Mesh) &&
      !(object instanceof THREE.Line) &&
      !(object instanceof THREE.Points) &&
      !(object instanceof THREE.Sprite)
    ) {
      return;
    }
    const objectMaterials = Array.isArray(object.material) ? object.material : [object.material];
    objectMaterials.forEach((material) => {
      materials.add(material);
      if (material instanceof THREE.SpriteMaterial && material.map) textures.add(material.map);
    });
  });
  textures.forEach((texture) => texture.dispose());
  materials.forEach((material) => material.dispose());
  geometries.forEach((geometry) => geometry.dispose());
}

function createTextSprite(text: string, color = "#b9ccff") {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 128;
  const context = canvas.getContext("2d");
  if (!context) return null;
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = "rgba(12, 25, 55, 0.92)";
  context.roundRect?.(14, 30, 228, 68, 16);
  context.fill();
  context.fillStyle = color;
  context.font = "700 48px Inter, sans-serif";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(text, 128, 64);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false }),
  );
  sprite.scale.set(1.2, 0.6, 1);
  return sprite;
}

export function MolecularScene({
  compact = false,
  mode = "explore",
}: {
  compact?: boolean;
  mode?: "explore" | "presentation";
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const animationRef = useRef<number | null>(null);
  const playingRef = useRef(true);
  const speedRef = useRef(1);
  const startAnimationRef = useRef<(() => void) | null>(null);
  const stopAnimationRef = useRef<(() => void) | null>(null);
  const restartAnimationRef = useRef<(() => void) | null>(null);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [fallback, setFallback] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    playingRef.current = playing;
    if (playing) startAnimationRef.current?.();
    else stopAnimationRef.current?.();
  }, [playing]);

  useEffect(() => {
    speedRef.current = speed;
  }, [speed]);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const sceneHost: HTMLDivElement = host;

    const canvas = document.createElement("canvas");
    canvas.className = "scientific-three-canvas";
    if (!supportsWebGL(canvas)) {
      setFallback(true);
      host.appendChild(canvas);
      return () => canvas.remove();
    }

    host.appendChild(canvas);
    const renderer = createRenderer(canvas);
    if (!renderer) {
      setFallback(true);
      canvas.remove();
      return;
    }
    const activeRenderer: THREE.WebGLRenderer = renderer;
    activeRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    activeRenderer.outputColorSpace = THREE.SRGBColorSpace;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#eef5fc");
    scene.fog = new THREE.Fog("#eef5fc", 9, 16);
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
    camera.position.set(5.4, 3.2, 7);

    const controls = new OrbitControls(camera, canvas);
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setReducedMotion(prefersReducedMotion);
    if (prefersReducedMotion) setPlaying(false);
    controls.enableDamping = !prefersReducedMotion;
    controls.dampingFactor = 0.06;
    controls.listenToKeyEvents(canvas);
    controls.target.set(0, 0, 0);
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", "Interactive linear carbon dioxide molecule. Use pointer controls or arrow keys to rotate.");
    canvas.tabIndex = 0;

    scene.add(new THREE.HemisphereLight("#cfe1ff", "#172443", 2.2));
    const key = new THREE.DirectionalLight("#69aaff", 3);
    key.position.set(5, 7, 6);
    scene.add(key);

    const molecule = new THREE.Group();
    const carbon = new THREE.Mesh(
      new THREE.SphereGeometry(0.48, 32, 32),
      new THREE.MeshPhysicalMaterial({ color: "#8f9fb8", roughness: 0.28, metalness: 0.08 }),
    );
    molecule.add(carbon);

    const oxygenMaterial = new THREE.MeshPhysicalMaterial({
      color: "#4f79d8",
      roughness: 0.24,
      metalness: 0.05,
    });
    const leftOxygen = new THREE.Mesh(new THREE.SphereGeometry(0.58, 32, 32), oxygenMaterial);
    const rightOxygen = leftOxygen.clone();
    leftOxygen.position.x = -1.85;
    rightOxygen.position.x = 1.85;
    molecule.add(leftOxygen, rightOxygen);

    function cylinderBetween(a: THREE.Vector3, b: THREE.Vector3, radius: number) {
      const direction = b.clone().sub(a);
      const geometry = new THREE.CylinderGeometry(radius, radius, direction.length(), 18);
      const mesh = new THREE.Mesh(
        geometry,
        new THREE.MeshPhysicalMaterial({ color: "#d9e4f8", roughness: 0.32 }),
      );
      mesh.position.copy(a.clone().add(b).multiplyScalar(0.5));
      mesh.quaternion.setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        direction.clone().normalize(),
      );
      return mesh;
    }
    [-0.13, 0.13].forEach((z) => {
      molecule.add(cylinderBetween(
        new THREE.Vector3(-1.85, 0, z),
        new THREE.Vector3(-0.48, 0, z),
        0.055,
      ));
      molecule.add(cylinderBetween(
        new THREE.Vector3(0.48, 0, z),
        new THREE.Vector3(1.85, 0, z),
        0.055,
      ));
    });

    const carbonLabel = createTextSprite("C");
    const leftLabel = createTextSprite("O");
    const rightLabel = createTextSprite("O");
    if (carbonLabel) carbonLabel.position.set(0, 1.05, 0);
    if (leftLabel) leftLabel.position.set(-1.85, 1.15, 0);
    if (rightLabel) rightLabel.position.set(1.85, 1.15, 0);
    [carbonLabel, leftLabel, rightLabel].forEach((label) => {
      if (label) molecule.add(label);
    });

    scene.add(molecule);

    const ringGeometry = new THREE.RingGeometry(3.4, 3.42, 96);
    const ringMaterial = new THREE.MeshBasicMaterial({
      color: "#315ee8",
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.34,
    });
    const ring = new THREE.Mesh(ringGeometry, ringMaterial);
    ring.rotation.x = Math.PI / 2;
    scene.add(ring);

    function resize() {
      const rect = sceneHost.getBoundingClientRect();
      activeRenderer.setSize(Math.max(1, rect.width), Math.max(1, rect.height), false);
      camera.aspect = rect.width / Math.max(1, rect.height);
      camera.updateProjectionMatrix();
      render();
    }
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(sceneHost);

    const clock = new THREE.Clock();
    let animationElapsed = 0;
    function render() {
      activeRenderer.render(scene, camera);
    }
    function animate() {
      if (!playingRef.current) {
        animationRef.current = null;
        render();
        return;
      }
      const delta = clock.getDelta();
      animationElapsed += delta * speedRef.current;
      molecule.rotation.y = animationElapsed * 0.22;
      molecule.rotation.x = Math.sin(animationElapsed * 0.35) * 0.08;
      ring.rotation.z = animationElapsed * 0.08;
      controls.update();
      render();
      animationRef.current = requestAnimationFrame(animate);
    }
    startAnimationRef.current = () => {
      if (prefersReducedMotion || animationRef.current !== null) return;
      clock.getDelta();
      animationRef.current = requestAnimationFrame(animate);
    };
    stopAnimationRef.current = () => {
      if (animationRef.current !== null) cancelAnimationFrame(animationRef.current);
      animationRef.current = null;
      render();
    };
    restartAnimationRef.current = () => {
      animationElapsed = 0;
      molecule.rotation.set(0, 0, 0);
      ring.rotation.set(Math.PI / 2, 0, 0);
      render();
    };
    const onControlsChange = () => {
      if (prefersReducedMotion || !playingRef.current) render();
    };
    controls.addEventListener("change", onControlsChange);
    if (prefersReducedMotion) render();
    else startAnimationRef.current();

    return () => {
      if (animationRef.current !== null) cancelAnimationFrame(animationRef.current);
      startAnimationRef.current = null;
      stopAnimationRef.current = null;
      restartAnimationRef.current = null;
      observer.disconnect();
      controls.removeEventListener("change", onControlsChange);
      controls.dispose();
      disposeSceneResources(scene);
      activeRenderer.dispose();
      canvas.remove();
    };
  }, [compact, mode]);

  return (
    <div className={`molecular-scene ${compact ? "molecular-scene--compact" : ""}`}>
      <div className="molecular-scene__canvas" ref={hostRef} />
      {fallback ? (
        <div className="scientific-fallback">
          <strong>CO₂ structure: O=C=O</strong>
          <p>WebGL is unavailable or could not be initialized. The linear 180° molecular structure is shown as a schematic fallback.</p>
        </div>
      ) : (
        <div className="molecular-scene__controls" aria-label="Molecular visualization controls">
          <button
            type="button"
            disabled={reducedMotion}
            aria-label={playing ? "Pause molecular animation" : "Play molecular animation"}
            onClick={() => setPlaying((value) => !value)}
          >
            {playing ? "Pause" : "Play"}
          </button>
          <button
            type="button"
            disabled={reducedMotion}
            aria-label="Restart molecular animation"
            onClick={() => {
              speedRef.current = 1;
              setSpeed(1);
              restartAnimationRef.current?.();
              setPlaying(true);
            }}
          >
            Restart
          </button>
          <label>
            Speed
            <select
              aria-label="Molecular animation speed"
              disabled={reducedMotion}
              value={speed}
              onChange={(event) => setSpeed(Number(event.target.value))}
            >
              <option value={0.5}>0.5×</option>
              <option value={1}>1×</option>
              <option value={1.5}>1.5×</option>
              <option value={2}>2×</option>
            </select>
          </label>
          {reducedMotion && <span className="molecular-scene__reduced-motion">Animation disabled by reduced-motion preference</span>}
        </div>
      )}
    </div>
  );
}

export function ProcessScene({
  selectedEquipment,
  onSelectEquipment,
  resetKey = 0,
  showEquipment = true,
  showStreams = true,
  technologyCode,
  configurationLabel,
  equipmentRecords,
  streamRecords,
}: {
  selectedEquipment: string;
  onSelectEquipment: (equipment: string) => void;
  resetKey?: number;
  showEquipment?: boolean;
  showStreams?: boolean;
  technologyCode?: string | null;
  configurationLabel?: string | null;
  equipmentRecords?: Array<Record<string, unknown>>;
  streamRecords?: Array<Record<string, unknown>>;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const frameRef = useRef<number | null>(null);
  const renderRef = useRef<(() => void) | null>(null);
  const selectedRef = useRef(selectedEquipment);
  const selectEquipmentRef = useRef(onSelectEquipment);
  const resetRef = useRef<(() => void) | null>(null);
  const showEquipmentRef = useRef(showEquipment);
  const showStreamsRef = useRef(showStreams);
  const playingRef = useRef(false);
  const startAnimationRef = useRef<(() => void) | null>(null);
  const stopAnimationRef = useRef<(() => void) | null>(null);
  const [playing, setPlaying] = useState(false);
  const [detailLevel, setDetailLevel] = useState<"simplified" | "detailed">("simplified");
  const [reducedMotion, setReducedMotion] = useState(false);
  const topology = useMemo(() => processTopologyFor(technologyCode), [technologyCode]);

  useEffect(() => {
    showEquipmentRef.current = showEquipment;
    renderRef.current?.();
  }, [showEquipment]);

  useEffect(() => {
    showStreamsRef.current = showStreams;
    renderRef.current?.();
  }, [showStreams]);

  useEffect(() => {
    resetRef.current?.();
  }, [resetKey]);

  useEffect(() => {
    selectedRef.current = selectedEquipment;
    renderRef.current?.();
  }, [selectedEquipment]);

  useEffect(() => {
    selectEquipmentRef.current = onSelectEquipment;
  }, [onSelectEquipment]);

  useEffect(() => {
    playingRef.current = playing;
    if (playing) startAnimationRef.current?.();
    else stopAnimationRef.current?.();
  }, [playing]);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const sceneHost: HTMLDivElement = host;
    const equipmentSpecs = equipmentRecords && equipmentRecords.length > 0
      ? equipmentRecords.map((record, index) => ({
          id: String(record.equipment_id ?? record.tag ?? `equipment-${index}`),
          label: String(record.service ?? record.equipment_type ?? record.tag ?? "Equipment"),
          abbreviation: String(record.tag ?? `E-${index + 1}`),
          kind: String(record.equipment_type ?? "").includes("bed")
            ? "tower"
            : String(record.equipment_type ?? "").includes("heater")
              ? "heat-exchanger"
              : String(record.equipment_type ?? "").includes("compress")
                ? "conditioning"
                : "generic",
        } as typeof topology.equipment[number]))
      : [...topology.equipment];

    const recordText = [
      ...(equipmentRecords ?? []).map((record) =>
        `${String(record.service ?? "")} ${String(record.equipment_type ?? "")}`),
      ...equipmentSpecs.map((spec) => `${spec.label} ${spec.abbreviation}`),
    ].join(" ").toLowerCase();
    const hasPumpRecord = /\bpump\b|^p-/i.test(recordText);
    if (
      !hasPumpRecord
      && (topology.family === "absorption" || topology.family === "adsorption")
    ) {
      const pumpIndex = equipmentSpecs.findIndex((spec) =>
        spec.kind === "tower" || spec.kind === "regenerator");
      const pumpSpec = {
        id: "assumed-solvent-pump",
        label: "Solvent circulation pump (assumed)",
        abbreviation: "P-ASS",
        kind: "generic",
      } as typeof topology.equipment[number];
      equipmentSpecs.splice(pumpIndex >= 0 ? pumpIndex + 1 : equipmentSpecs.length, 0, pumpSpec);
    }
    const canvas = document.createElement("canvas");
    canvas.className = "scientific-three-canvas";
    if (!supportsWebGL(canvas)) {
      host.appendChild(canvas);
      const fallback = document.createElement("div");
      fallback.className = "scientific-fallback";
      fallback.innerHTML =
        "<strong>Process schematic unavailable in 3D</strong><p>WebGL is unavailable. Equipment and stream roles remain described in the information panel.</p>";
      host.appendChild(fallback);
      return () => {
        canvas.remove();
        fallback.remove();
      };
    }
    host.appendChild(canvas);
    const renderer = createRenderer(canvas);
    if (!renderer) {
      const fallback = document.createElement("div");
      fallback.className = "scientific-fallback";
      fallback.innerHTML =
        "<strong>Process schematic unavailable in 3D</strong><p>WebGL could not be initialized. Equipment and stream roles remain described in the information panel.</p>";
      host.appendChild(fallback);
      canvas.remove();
      return () => fallback.remove();
    }
    const activeRenderer: THREE.WebGLRenderer = renderer;
    activeRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    activeRenderer.outputColorSpace = THREE.SRGBColorSpace;
    activeRenderer.shadowMap.enabled = true;
    activeRenderer.shadowMap.type = THREE.PCFSoftShadowMap;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#e8eef5");
    scene.fog = new THREE.Fog("#e8eef5", 18, 38);
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
    camera.position.set(10, 7.2, Math.max(10, equipmentSpecs.length * 2.25));
    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    resetRef.current = () => {
      camera.position.set(10, 7.2, Math.max(10, equipmentSpecs.length * 2.25));
      controls.target.set(0, 0, 0);
      controls.update();
    };
    const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(reducedMotionQuery.matches);
    if (reducedMotionQuery.matches) setPlaying(false);
    const onReducedMotionChange = (event: MediaQueryListEvent) => {
      setReducedMotion(event.matches);
      if (event.matches) setPlaying(false);
    };
    reducedMotionQuery.addEventListener("change", onReducedMotionChange);
    controls.listenToKeyEvents(canvas);
    canvas.setAttribute("role", "img");
    canvas.setAttribute(
      "aria-label",
      `Illustrative ${topology.family} process equipment arrangement. Select equipment with the pointer or equipment buttons.`,
    );
    canvas.tabIndex = 0;
    scene.add(new THREE.HemisphereLight("#dcecff", "#465466", 2.1));
    const key = new THREE.DirectionalLight("#fff4de", 3.6);
    key.position.set(9, 14, 11);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.camera.left = -12;
    key.shadow.camera.right = 12;
    key.shadow.camera.top = 12;
    key.shadow.camera.bottom = -12;
    scene.add(key);
    const fill = new THREE.DirectionalLight("#a9c8ff", 1.2);
    fill.position.set(-10, 8, -8);
    scene.add(fill);

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(28, 16),
      new THREE.MeshStandardMaterial({ color: "#aab2b8", roughness: 0.82, metalness: 0.08 }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -1.62;
    ground.receiveShadow = true;
    scene.add(ground);
    scene.add(new THREE.GridHelper(28, 28, "#7f8991", "#c5ccd2"));

    function addEquipmentLegacy(
      spec: (typeof equipmentSpecs)[number],
      position: THREE.Vector3,
    ) {
      const group = new THREE.Group();
      const meshes: THREE.Mesh[] = [];
      const tag = spec.abbreviation.toUpperCase();
      const labelText = spec.label.toLowerCase();
      const stainless = new THREE.MeshPhysicalMaterial({ color: "#b9c1c7", metalness: 0.82, roughness: 0.24 });
      const carbonSteel = new THREE.MeshPhysicalMaterial({ color: "#68737c", metalness: 0.66, roughness: 0.32 });
      const whiteInsulation = new THREE.MeshPhysicalMaterial({ color: "#f1f3ef", metalness: 0.05, roughness: 0.78 });
      const flangeMaterial = new THREE.MeshStandardMaterial({ color: "#4f5b64", metalness: 0.72, roughness: 0.34 });
      const greenValve = new THREE.MeshStandardMaterial({ color: "#6f7a72", metalness: 0.2, roughness: 0.5 });

      function mesh(geometry: THREE.BufferGeometry, material: THREE.Material, cast = true) {
        const result = new THREE.Mesh(geometry, material);
        result.castShadow = cast;
        result.receiveShadow = true;
        return result;
      }

      function flangeAlongZ(y: number, z = 0.68, radius = 0.18) {
        const flange = mesh(new THREE.CylinderGeometry(radius, radius, 0.08, 20), flangeMaterial);
        flange.rotation.x = Math.PI / 2;
        flange.position.set(0, y, z);
        group.add(flange);
      }

      function addCircularPlatform(radius: number, y: number) {
        if (detailLevel !== "detailed") return;
        const deck = mesh(new THREE.CylinderGeometry(radius, radius, 0.07, 32), carbonSteel);
        deck.position.y = y;
        group.add(deck);
        for (let i = 0; i < 8; i += 1) {
          const angle = (i / 8) * Math.PI * 2;
          const rail = mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.38, 8), carbonSteel);
          rail.position.set(Math.cos(angle) * radius * 0.88, y + 0.22, Math.sin(angle) * radius * 0.88);
          group.add(rail);
        }
      }

      function addSkirtAndFeet(height = 0.72) {
        for (const x of [-0.42, 0.42]) {
          for (const z of [-0.22, 0.22]) {
            const leg = mesh(new THREE.CylinderGeometry(0.07, 0.09, height, 12), carbonSteel);
            leg.position.set(x, -height / 2 - 0.28, z);
            group.add(leg);
          }
        }
        const base = mesh(new THREE.CylinderGeometry(0.58, 0.58, 0.12, 24), carbonSteel);
        base.position.y = -0.92;
        group.add(base);
      }

      const isTower = tag.startsWith("C-") || tag.startsWith("V-") ||
        labelText.includes("absorber") || labelText.includes("desorber") ||
        labelText.includes("column") || spec.kind === "tower" || spec.kind === "regenerator";
      const isExchanger = tag.startsWith("E-") || labelText.includes("heat exchanger") ||
        labelText.includes("heater") || labelText.includes("cooler") || spec.kind === "heat-exchanger";
      const isSeparator = tag.startsWith("S-") || labelText.includes("separator") ||
        labelText.includes("tank") || labelText.includes("vessel") || labelText.includes("drum");
      const isRotating = tag.includes("C-") || labelText.includes("blower") ||
        labelText.includes("compressor") || labelText.includes("fan");
      const isPump = labelText.includes("pump") || tag.startsWith("P-");

      if (isTower) {
        const towerHeight = labelText.includes("desorber") ? 3.05 : 2.85;
        const shell = mesh(new THREE.CylinderGeometry(0.58, 0.68, towerHeight, 32), whiteInsulation);
        shell.position.y = 0.18;
        group.add(shell);
        meshes.push(shell);
        const topHead = mesh(new THREE.SphereGeometry(0.58, 28, 16, 0, Math.PI * 2, 0, Math.PI / 2), whiteInsulation);
        topHead.scale.y = 0.42;
        topHead.position.y = 1.62;
        group.add(topHead);
        const bottomHead = mesh(new THREE.SphereGeometry(0.68, 28, 16, 0, Math.PI * 2, 0, Math.PI / 2), stainless);
        bottomHead.scale.y = 0.38;
        bottomHead.rotation.z = Math.PI;
        bottomHead.position.y = -1.24;
        group.add(bottomHead);
        addSkirtAndFeet(0.72);
        for (const y of [-0.75, -0.1, 0.55, 1.18]) {
          const band = mesh(new THREE.TorusGeometry(0.64, 0.035, 8, 32), carbonSteel);
          band.rotation.x = Math.PI / 2;
          band.position.y = y;
          group.add(band);
        }
        flangeAlongZ(1.02, 0.62, 0.12);
        flangeAlongZ(-0.78, 0.68, 0.13);
        addCircularPlatform(0.82, 1.05);
        if (detailLevel === "detailed") {
          for (const y of [0.95, 1.18, 1.41]) {
            const tray = mesh(new THREE.CylinderGeometry(0.52, 0.52, 0.025, 24), carbonSteel);
            tray.position.y = y - 0.95;
            group.add(tray);
          }
          for (let rung = 0; rung < 7; rung += 1) {
            const rungBar = mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.36, 8), carbonSteel);
            rungBar.rotation.z = Math.PI / 2;
            rungBar.position.set(0.84, -0.78 + rung * 0.34, 0.18);
            group.add(rungBar);
          }
        }
      } else if (isExchanger) {
        const shell = mesh(new THREE.CylinderGeometry(0.46, 0.46, 2.2, 32), stainless);
        shell.rotation.z = Math.PI / 2;
        shell.position.y = 0.22;
        group.add(shell);
        meshes.push(shell);
        for (const x of [-1.12, 1.12]) {
          const head = mesh(new THREE.SphereGeometry(0.46, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), carbonSteel);
          head.scale.y = 0.5;
          head.rotation.z = x < 0 ? -Math.PI / 2 : Math.PI / 2;
          head.position.set(x, 0.22, 0);
          group.add(head);
        }
        for (const x of [-0.72, 0.72]) {
          for (const z of [-0.34, 0.34]) {
            const saddle = mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.58, 12), carbonSteel);
            saddle.position.set(x, -0.48, z);
            group.add(saddle);
          }
        }
        for (const x of [-1.15, 1.15]) {
          const nozzle = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.38, 16), flangeMaterial);
          nozzle.position.set(x, 0.62, 0.28);
          group.add(nozzle);
        }
      } else if (isSeparator) {
        const separator = mesh(new THREE.CylinderGeometry(0.62, 0.62, 1.55, 32), carbonSteel);
        separator.rotation.z = Math.PI / 2;
        separator.position.y = 0.12;
        group.add(separator);
        meshes.push(separator);
        for (const x of [-0.82, 0.82]) {
          const dish = mesh(new THREE.SphereGeometry(0.62, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), carbonSteel);
          dish.scale.y = 0.38;
          dish.rotation.z = x < 0 ? -Math.PI / 2 : Math.PI / 2;
          dish.position.set(x, 0.12, 0);
          group.add(dish);
        }
        for (const x of [-0.5, 0.5]) {
          const saddle = mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.48, 12), carbonSteel);
          saddle.position.set(x, -0.66, 0);
          group.add(saddle);
        }
        const nozzle = mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.42, 16), flangeMaterial);
        nozzle.position.set(0, 0.88, 0);
        group.add(nozzle);
      } else if (isPump) {
        const base = mesh(new THREE.CylinderGeometry(0.66, 0.66, 0.12, 24), carbonSteel);
        base.position.y = -0.72;
        group.add(base);
        const casing = mesh(new THREE.TorusGeometry(0.38, 0.16, 12, 28), carbonSteel);
        casing.position.y = -0.12;
        casing.rotation.y = Math.PI / 2;
        group.add(casing);
        meshes.push(casing);
        const motor = mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.95, 24), greenValve);
        motor.rotation.z = Math.PI / 2;
        motor.position.set(0.82, -0.12, 0);
        group.add(motor);
        const shaft = mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.42, 12), stainless);
        shaft.rotation.z = Math.PI / 2;
        shaft.position.set(0.24, -0.12, 0);
        group.add(shaft);
      } else if (isRotating) {
        const casing = mesh(new THREE.CylinderGeometry(0.48, 0.48, 1.28, 32), carbonSteel);
        casing.rotation.z = Math.PI / 2;
        casing.position.y = -0.05;
        group.add(casing);
        meshes.push(casing);
        for (const x of [-0.64, 0.64]) {
          const flange = mesh(new THREE.CylinderGeometry(0.62, 0.62, 0.08, 28), flangeMaterial);
          flange.rotation.z = Math.PI / 2;
          flange.position.set(x, -0.05, 0);
          group.add(flange);
        }
        const motor = mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.86, 24), greenValve);
        motor.rotation.z = Math.PI / 2;
        motor.position.set(1.02, -0.05, 0);
        group.add(motor);
        const impeller = mesh(new THREE.TorusGeometry(0.34, 0.075, 10, 24), stainless);
        impeller.rotation.y = Math.PI / 2;
        impeller.position.set(-0.58, -0.05, 0);
        group.add(impeller);
        const base = mesh(new THREE.CylinderGeometry(0.74, 0.74, 0.11, 24), carbonSteel);
        base.position.y = -0.69;
        group.add(base);
      } else {
        const tank = mesh(new THREE.CylinderGeometry(0.62, 0.62, 1.35, 32), stainless);
        tank.position.y = -0.05;
        group.add(tank);
        meshes.push(tank);
        for (const y of [-0.72, 0.62]) {
          const head = mesh(new THREE.SphereGeometry(0.62, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), stainless);
          head.scale.y = 0.36;
          head.rotation.z = y < 0 ? Math.PI : 0;
          head.position.y = y;
          group.add(head);
        }
        addSkirtAndFeet(0.46);
      }

      group.position.copy(position);
      group.userData.equipment = spec.label;
      scene.add(group);
      const label = createTextSprite(spec.abbreviation);
      if (label) {
        label.position.set(0, 2.3, 0);
        group.add(label);
      }
      meshes.forEach((mesh) => {
        mesh.userData.equipment = spec.label;
        mesh.userData.parentGroup = group;
      });
    }

    function addEquipment(
      spec: (typeof equipmentSpecs)[number],
      position: THREE.Vector3,
      index: number,
    ) {
      const record = spec.id === "assumed-solvent-pump"
        ? {
            tag: "P-ASS",
            equipment_type: "pump",
            service: "Solvent circulation pump",
            sizing_status: "assumed",
          }
        : equipmentRecords?.[index];
      const descriptorRecord: Record<string, unknown> = record
        ? record
        : {
            tag: spec.abbreviation,
            equipment_type: spec.label,
            service: spec.label,
            sizing_status: "illustrative",
          };
      const descriptor = describeIndustrialEquipment(descriptorRecord, index);
      const group = createIndustrialEquipment(descriptor);
      group.position.copy(position);
      group.userData.equipment = spec.label;
      scene.add(group);

      group.traverse((object: THREE.Object3D) => {
        if (object instanceof THREE.Mesh || object instanceof THREE.Line) {
          object.userData.equipment = spec.label;
          object.userData.parentGroup = group;
        }
      });

      const labelText = descriptor.approximate
        ? `${descriptor.tag} approximate`
        : descriptor.tag;
      const label = createTextSprite(labelText);
      if (label) {
        label.position.set(0, 2.55, 0);
        group.add(label);
      }
    }

    const spacing = equipmentSpecs.length > 1 ? 3.1 : 0;
    const startX = -((equipmentSpecs.length - 1) * spacing) / 2;
    equipmentSpecs.forEach((spec, index) => {
      addEquipment(
        spec,
        new THREE.Vector3(startX + index * spacing, 0, 0),
        index,
      );
    });

    const equipmentPositionById = new Map<string, THREE.Vector3>();
    const equipmentDescriptorById = new Map<string, IndustrialEquipmentDescriptor>();
    const equipmentDescriptorByTag = new Map<string, IndustrialEquipmentDescriptor>();
    equipmentSpecs.forEach((spec, index) => {
      const record = spec.id === "assumed-solvent-pump"
        ? {
            tag: "P-ASS",
            equipment_type: "pump",
            service: "Solvent circulation pump",
            sizing_status: "assumed",
          }
        : equipmentRecords?.[index];
      const position = new THREE.Vector3(startX + index * spacing, 0, 0);
      const descriptor = describeIndustrialEquipment(
        record
          ?? {
              tag: spec.abbreviation,
              equipment_type: spec.label,
              service: spec.label,
              sizing_status: "conceptual",
            },
        index,
      );
      const candidates = [
        String(record?.equipment_id ?? ""),
        String(record?.tag ?? ""),
        spec.id,
        spec.abbreviation,
      ].filter(Boolean);
      candidates.forEach((candidate) => {
        equipmentPositionById.set(candidate.toUpperCase(), position);
        const normalized = candidate.toUpperCase().replace(/^U-/, "E-");
        equipmentPositionById.set(normalized, position);
      });
      const tag = String(record?.tag ?? spec.abbreviation).toUpperCase();
      equipmentDescriptorByTag.set(tag, descriptor);
      if (record?.equipment_id != null) {
        equipmentDescriptorById.set(String(record.equipment_id).toUpperCase(), descriptor);
      }
    });

    const pipeMaterial = (color: string) => new THREE.MeshPhysicalMaterial({
      color,
      metalness: 0.62,
      roughness: 0.28,
    });
    const carbonPipe = pipeMaterial("#6f7f88");
    const solventPipe = pipeMaterial("#4d8dca");
    const coolingPipe = pipeMaterial("#7fa7be");
    const hotPipe = pipeMaterial("#9a7b52");
    const flangeMaterial = new THREE.MeshStandardMaterial({
      color: "#53636d",
      metalness: 0.72,
      roughness: 0.30,
    });
    const structuralMaterial = new THREE.MeshStandardMaterial({
      color: "#697a86",
      metalness: 0.38,
      roughness: 0.48,
    });
    const safetyMaterial = new THREE.MeshStandardMaterial({
      color: "#d3b44e",
      metalness: 0.22,
      roughness: 0.58,
    });

    function cylinderBetween(
      a: THREE.Vector3,
      b: THREE.Vector3,
      radius: number,
      material: THREE.Material,
    ) {
      const direction = b.clone().sub(a);
      if (direction.lengthSq() < 0.0001) return null;
      const part = new THREE.Mesh(
        new THREE.CylinderGeometry(radius, radius, direction.length(), 14),
        material,
      );
      part.position.copy(a.clone().add(b).multiplyScalar(0.5));
      part.quaternion.setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        direction.clone().normalize(),
      );
      part.castShadow = true;
      part.receiveShadow = true;
      part.userData.streamLayer = true;
      scene.add(part);
      return part;
    }

    function addFlange(point: THREE.Vector3, direction: THREE.Vector3) {
      const flange = new THREE.Mesh(
        new THREE.CylinderGeometry(0.095, 0.095, 0.055, 18),
        flangeMaterial,
      );
      flange.position.copy(point);
      flange.quaternion.setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        direction.clone().normalize(),
      );
      flange.castShadow = true;
      flange.userData.streamLayer = true;
      scene.add(flange);
    }

    function routedPipe(points: THREE.Vector3[], material: THREE.Material, radius = 0.055) {
      for (let index = 0; index < points.length - 1; index += 1) {
        const a = points[index];
        const b = points[index + 1];
        cylinderBetween(a, b, radius, material);
        if (index > 0) {
          const elbow = new THREE.Mesh(
            new THREE.SphereGeometry(radius * 1.20, 12, 8),
            material,
          );
          elbow.position.copy(a);
          elbow.castShadow = true;
          elbow.userData.streamLayer = true;
          scene.add(elbow);
        }
        if (index === 0 || index === points.length - 2) {
          addFlange(a, b.clone().sub(a));
        }
        if (index === points.length - 2) addFlange(b, b.clone().sub(a));
      }
    }

    function addPipeSupport(point: THREE.Vector3, direction: THREE.Vector3, width = 0.46) {
      const support = new THREE.Mesh(
        new THREE.BoxGeometry(
          direction.x !== 0 ? 0.12 : width,
          0.42,
          direction.z !== 0 ? 0.12 : width,
        ),
        structuralMaterial,
      );
      support.position.set(point.x, Math.min(point.y - 0.20, -0.92), point.z);
      support.castShadow = true;
      support.receiveShadow = true;
      support.userData.streamLayer = true;
      scene.add(support);
    }

    function addValve(
      position: THREE.Vector3,
      type: "gate" | "globe" | "ball" | "check" | "control",
      rotationY = 0,
    ) {
      const group = new THREE.Group();
      group.position.copy(position);
      group.rotation.y = rotationY;
      const body = new THREE.Mesh(
        type === "globe"
          ? new THREE.SphereGeometry(0.17, 18, 12)
          : type === "ball"
            ? new THREE.SphereGeometry(0.15, 18, 12)
            : new THREE.CylinderGeometry(0.14, 0.14, 0.24, 16),
        new THREE.MeshPhysicalMaterial({
          color: type === "control" ? "#2878f0" : "#8a989f",
          metalness: 0.72,
          roughness: 0.30,
        }),
      );
      body.rotation.z = Math.PI / 2;
      body.castShadow = true;
      group.add(body);
      const stem = new THREE.Mesh(
        new THREE.CylinderGeometry(0.025, 0.025, 0.34, 10),
        flangeMaterial,
      );
      stem.position.y = 0.23;
      stem.castShadow = true;
      group.add(stem);
      if (type === "globe" || type === "control") {
        const actuator = new THREE.Mesh(
          new THREE.CylinderGeometry(type === "control" ? 0.11 : 0.08, 0.11, 0.18, 14),
          type === "control" ? new THREE.MeshStandardMaterial({ color: "#2878f0", roughness: 0.38 }) : flangeMaterial,
        );
        actuator.position.y = 0.46;
        group.add(actuator);
      } else if (type === "gate" || type === "check") {
        const wheel = new THREE.Mesh(
          new THREE.TorusGeometry(type === "gate" ? 0.14 : 0.10, 0.018, 8, 18),
          safetyMaterial,
        );
        wheel.position.y = 0.48;
        wheel.rotation.x = Math.PI / 2;
        group.add(wheel);
      } else {
        const lever = new THREE.Mesh(
          new THREE.BoxGeometry(0.36, 0.025, 0.025),
          safetyMaterial,
        );
        lever.position.set(0.10, 0.42, 0);
        group.add(lever);
      }
      group.userData.streamLayer = true;
      scene.add(group);
    }

    function addInstrument(position: THREE.Vector3, label: string) {
      const group = new THREE.Group();
      group.position.copy(position);
      const pole = new THREE.Mesh(
        new THREE.CylinderGeometry(0.018, 0.018, 0.62, 8),
        structuralMaterial,
      );
      pole.position.y = 0.31;
      group.add(pole);
      const sensor = new THREE.Mesh(
        new THREE.CylinderGeometry(0.075, 0.075, 0.12, 16),
        new THREE.MeshPhysicalMaterial({ color: "#dbe4ea", metalness: 0.48, roughness: 0.30 }),
      );
      sensor.position.y = 0.68;
      group.add(sensor);
      const screen = new THREE.Mesh(
        new THREE.BoxGeometry(0.16, 0.11, 0.035),
        new THREE.MeshStandardMaterial({ color: "#1d4e89", roughness: 0.42 }),
      );
      screen.position.set(0, 0.68, 0.08);
      group.add(screen);
      const tag = createTextSprite(label);
      if (tag) {
        tag.position.set(0, 0.98, 0);
        tag.scale.set(0.75, 0.38, 1);
        group.add(tag);
      }
      group.userData.streamLayer = true;
      scene.add(group);
    }

    function addStructuralSteelAroundEquipment(position: THREE.Vector3, radius: number) {
      const deckY = 1.12;
      const platform = new THREE.Mesh(
        new THREE.BoxGeometry(radius * 2.35, 0.055, radius * 1.05),
        structuralMaterial,
      );
      platform.position.set(position.x, deckY, position.z);
      platform.castShadow = true;
      platform.receiveShadow = true;
      scene.add(platform);
      for (const xOffset of [-radius * 1.05, radius * 1.05]) {
        for (const zOffset of [-radius * 0.48, radius * 0.48]) {
          const support = new THREE.Mesh(
            new THREE.BoxGeometry(0.08, deckY + 0.82, 0.08),
            structuralMaterial,
          );
          support.position.set(position.x + xOffset, deckY / 2 - 0.18, position.z + zOffset);
          support.castShadow = true;
          scene.add(support);
        }
      }
      for (let index = 0; index < 5; index += 1) {
        const rail = new THREE.Mesh(
          new THREE.CylinderGeometry(0.018, 0.018, 0.34, 8),
          safetyMaterial,
        );
        rail.position.set(position.x - radius + index * (radius * 0.50), deckY + 0.20, position.z + radius * 0.50);
        scene.add(rail);
      }
      const ladderOffset = radius * 0.72;
      for (const side of [-0.18, 0.18]) {
        const rail = new THREE.Mesh(
          new THREE.CylinderGeometry(0.018, 0.018, deckY + 0.18, 8),
          safetyMaterial,
        );
        rail.position.set(position.x + ladderOffset + side, deckY / 2 - 0.12, position.z - radius * 0.60);
        scene.add(rail);
      }
      for (let rung = 0; rung < 5; rung += 1) {
        const bar = new THREE.Mesh(
          new THREE.CylinderGeometry(0.014, 0.014, 0.36, 8),
          safetyMaterial,
        );
        bar.rotation.z = Math.PI / 2;
        bar.position.set(position.x + ladderOffset, 0.12 + rung * 0.24, position.z - radius * 0.60);
        scene.add(bar);
      }
    }

    const unresolvedStreams = streamRecords
      ?.filter((stream) => stream.from_unit_id == null || stream.to_unit_id == null)
      .map((stream, index) => String(stream.stream_id ?? stream.tag ?? `stream-${index + 1}`))
      ?? [];
    const actualStreams = streamRecords?.filter((stream) =>
      stream.from_unit_id != null && stream.to_unit_id != null
    ) ?? [];
    const flowSegments: Array<[THREE.Vector3, THREE.Vector3]> = [];
    const resolvedActualPairs = new Set<string>();

    function resolveEquipmentPosition(id: string): THREE.Vector3 | null {
      const normalized = id.toUpperCase();
      return equipmentPositionById.get(normalized)
        ?? equipmentPositionById.get(normalized.replace(/^U-/, "E-"))
        ?? null;
    }

    function getNozzlePoints(
      id: string,
      position: THREE.Vector3,
      peerPosition: THREE.Vector3,
      suctionOrDischarge: "suction" | "discharge",
    ): THREE.Vector3[] {
      const normalized = id.toUpperCase();
      const descriptor = equipmentDescriptorById.get(normalized)
        ?? equipmentDescriptorByTag.get(normalized)
        ?? equipmentDescriptorById.get(normalized.replace(/^U-/, "E-"))
        ?? equipmentDescriptorByTag.get(normalized.replace(/^U-/, "E-"));
      if (!descriptor) {
        const side = peerPosition.x >= position.x ? 0.72 : -0.72;
        return [position.clone().add(new THREE.Vector3(side, 0.42, 0))];
      }
      switch (descriptor.category) {
        case "pump":
          return [position.clone().add(new THREE.Vector3(
            suctionOrDischarge === "suction" ? -0.78 : 0.12,
            suctionOrDischarge === "suction" ? 0.28 : 0.35,
            0,
          ))];
        case "absorber":
        case "desorber":
        case "column":
          return [
            position.clone().add(new THREE.Vector3(
              peerPosition.x >= position.x ? 0.58 : -0.58,
              peerPosition.x >= position.x ? 0.92 : -0.78,
              0,
            )),
          ];
        case "heat-exchanger":
        case "reboiler":
        case "cooler":
        case "heater":
          return [position.clone().add(new THREE.Vector3(
            peerPosition.x >= position.x ? 1.18 : -1.18,
            0.60,
            0.25,
          ))];
        case "separator":
        case "tank":
        case "vessel":
          return [position.clone().add(new THREE.Vector3(
            peerPosition.x >= position.x ? 0.78 : -0.78,
            0.12,
            0,
          ))];
        default: {
          const side = peerPosition.x >= position.x ? 0.72 : -0.72;
          return [position.clone().add(new THREE.Vector3(side, 0.42, 0))];
        }
      }
    }

    actualStreams.forEach((stream, index) => {
      const fromId = String(stream.from_unit_id ?? "").toUpperCase();
      const toId = String(stream.to_unit_id ?? "").toUpperCase();
      const from = resolveEquipmentPosition(fromId);
      const to = resolveEquipmentPosition(toId);
      if (!from || !to) {
        unresolvedStreams.push(String(stream.stream_id ?? stream.tag ?? `stream-${index + 1}`));
        return;
      }
      const fromDescriptor = equipmentDescriptorById.get(fromId)
        ?? equipmentDescriptorByTag.get(fromId)
        ?? equipmentDescriptorById.get(fromId.replace(/^U-/, "E-"))
        ?? equipmentDescriptorByTag.get(fromId.replace(/^U-/, "E-"));
      const toDescriptor = equipmentDescriptorById.get(toId)
        ?? equipmentDescriptorByTag.get(toId)
        ?? equipmentDescriptorById.get(toId.replace(/^U-/, "E-"))
        ?? equipmentDescriptorByTag.get(toId.replace(/^U-/, "E-"));
      const fromSuction = fromDescriptor?.category === "pump" ? "discharge" : "discharge";
      const toSuction = toDescriptor?.category === "pump" ? "suction" : "discharge";
      const a = getNozzlePoints(fromId, from, to, fromSuction)[0];
      const b = getNozzlePoints(toId, to, from, toSuction)[0];
      if (a.distanceTo(b) < 0.05) return;
      resolvedActualPairs.add(`${fromId}>${toId}`);
      const phase = String(stream.phase ?? "").toLowerCase();
      const material = phase === "utility"
        ? coolingPipe
        : phase === "hot" || phase === "thermal"
          ? hotPipe
          : index % 2 === 0 ? solventPipe : carbonPipe;
      const route = [
        a,
        new THREE.Vector3(a.x + (b.x - a.x) * 0.35, 0.42, a.z - 0.18 - index * 0.08),
        new THREE.Vector3(b.x - (b.x - a.x) * 0.35, 0.42, b.z - 0.18 - index * 0.08),
        b,
      ];
      routedPipe(route, material);
      route.forEach((point, routeIndex) => {
        if (routeIndex > 0 && routeIndex < route.length - 1) {
          addPipeSupport(point, route[routeIndex + 1].clone().sub(point));
        }
      });
      const valveTypes: Array<"gate" | "globe" | "ball" | "check" | "control"> =
        ["gate", "globe", "ball", "check", "control"];
      const midpoint = route[1].clone().lerp(route[2], 0.5);
      addValve(midpoint, valveTypes[index % valveTypes.length], 0);
      addInstrument(
        route[1].clone().add(new THREE.Vector3(0.18, 0.18, 0)),
        String(stream.stream_id ?? stream.tag ?? `S-${index + 1}`),
      );
      const streamTag = String(stream.stream_id ?? stream.tag ?? "");
      if (streamTag) {
        const label = createTextSprite(streamTag);
        if (label) {
          label.position.copy(midpoint.clone().add(new THREE.Vector3(0, 0.38, 0)));
          label.scale.set(0.82, 0.41, 1);
          scene.add(label);
        }
      }
      const direction = b.clone().sub(a).normalize();
      const arrow = new THREE.ArrowHelper(direction, midpoint, 0.42, "#2878F0", 0.18, 0.12);
      arrow.userData.streamLayer = true;
      scene.add(arrow);
      flowSegments.push([route[0], route[route.length - 1]]);
    });

    for (let index = 0; index < equipmentSpecs.length - 1; index += 1) {
      const fromSpec = equipmentSpecs[index];
      const toSpec = equipmentSpecs[index + 1];
      const fromRecord = equipmentRecords?.[index];
      const toRecord = equipmentRecords?.[index + 1];
      const fromCandidates = [
        String(fromRecord?.equipment_id ?? ""),
        String(fromRecord?.tag ?? ""),
        fromSpec.id,
        fromSpec.abbreviation,
      ].filter(Boolean).map((value) => value.toUpperCase());
      const toCandidates = [
        String(toRecord?.equipment_id ?? ""),
        String(toRecord?.tag ?? ""),
        toSpec.id,
        toSpec.abbreviation,
      ].filter(Boolean).map((value) => value.toUpperCase());
      const alreadyResolved = fromCandidates.some((fromCandidate) =>
        toCandidates.some((toCandidate) =>
          resolvedActualPairs.has(`${fromCandidate}>${toCandidate}`)
          || resolvedActualPairs.has(`${fromCandidate.replace(/^U-/, "E-")}>${toCandidate.replace(/^U-/, "E-")}`)
        ));
      if (alreadyResolved) continue;

      const from = equipmentPositionById.get(fromCandidates.find((candidate) =>
        equipmentPositionById.has(candidate)) ?? "")
        ?? null;
      const to = equipmentPositionById.get(toCandidates.find((candidate) =>
        equipmentPositionById.has(candidate)) ?? "")
        ?? null;
      if (!from || !to) continue;

      const a = getNozzlePoints(fromCandidates[0] || fromSpec.abbreviation, from, to, "discharge")[0];
      const b = getNozzlePoints(toCandidates[0] || toSpec.abbreviation, to, from,
        toSpec.label.toLowerCase().includes("pump") ? "suction" : "discharge")[0];
      if (a.distanceTo(b) < 0.05) continue;

      const route = [
        a,
        new THREE.Vector3(a.x + (b.x - a.x) * 0.35, 0.48, 1.15 + index * 0.10),
        new THREE.Vector3(b.x - (b.x - a.x) * 0.35, 0.48, 1.15 + index * 0.10),
        b,
      ];
      routedPipe(route, index % 2 === 0 ? solventPipe : carbonPipe, 0.065);
      route.forEach((point, routeIndex) => {
        if (routeIndex > 0 && routeIndex < route.length - 1) {
          addPipeSupport(point, route[routeIndex + 1].clone().sub(point));
        }
      });
      const valvePoint = route[1].clone().lerp(route[2], 0.5);
      addValve(valvePoint, index % 2 === 0 ? "gate" : "control", 0);
      addInstrument(
        route[1].clone().add(new THREE.Vector3(0.18, 0.20, 0)),
        `ASSUMED-${index + 1}`,
      );
      const assumedLabel = createTextSprite(`ASSUMED: ${fromSpec.abbreviation}-${toSpec.abbreviation}`);
      if (assumedLabel) {
        assumedLabel.position.copy(valvePoint.clone().add(new THREE.Vector3(0, 0.42, 0)));
        assumedLabel.scale.set(1.05, 0.52, 1);
        scene.add(assumedLabel);
      }
      const direction = b.clone().sub(a).normalize();
      const arrow = new THREE.ArrowHelper(direction, valvePoint, 0.42, "#2878F0", 0.18, 0.12);
      arrow.userData.streamLayer = true;
      scene.add(arrow);
      flowSegments.push([route[0], route[route.length - 1]]);
    }

    const unresolvedList = Array.from(new Set(unresolvedStreams));
    sceneHost.dataset.unresolvedProcessConnections = unresolvedList.join(",");
    if (unresolvedList.length > 0) {
      console.warn(
        "[CARBONWISE 3D] Unresolved process connections:",
        unresolvedList.join(", "),
      );
    }

    equipmentSpecs.forEach((spec, index) => {
      const record = equipmentRecords?.[index];
      const diameter = record?.preliminary_dimensions && typeof record.preliminary_dimensions === "object"
        ? Number((record.preliminary_dimensions as Record<string, unknown>).diameter_m) || 0.58
        : 0.58;
      addStructuralSteelAroundEquipment(
        new THREE.Vector3(startX + index * spacing, 0, 0),
        Math.max(0.62, diameter),
      );
    });


    const particles: THREE.Mesh[] = [];
    for (let i = 0; i < 10; i += 1) {
      const particle = new THREE.Mesh(
        new THREE.SphereGeometry(0.07, 10, 10),
        new THREE.MeshBasicMaterial({ color: i % 2 ? "#d7e8ff" : "#79c8ff" }),
      );
      particle.userData.offset = i / 10;
      particle.userData.streamLayer = true;
      scene.add(particle);
      particles.push(particle);
    }

    function resize() {
      const rect = sceneHost.getBoundingClientRect();
      activeRenderer.setSize(Math.max(1, rect.width), Math.max(1, rect.height), false);
      camera.aspect = rect.width / Math.max(1, rect.height);
      camera.updateProjectionMatrix();
      render();
    }
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(sceneHost);
    const clock = new THREE.Clock();
    let elapsed = 0;

    function updateParticles() {
      particles.forEach((particle) => {
        if (flowSegments.length === 0) {
          particle.visible = false;
          return;
        }
        particle.visible = showStreamsRef.current;
        const segmentIndex = Math.floor(particle.userData.offset * flowSegments.length) % flowSegments.length;
        const segment = flowSegments[segmentIndex];
        const t = (particle.userData.offset * 4 + elapsed * 0.075) % 1;
        particle.position.copy(segment[0].clone().lerp(segment[1], t));
      });
    }

    function render() {
      scene.traverse((object) => {
        if (object.userData.streamLayer) object.visible = showStreamsRef.current;
        if (object.userData.equipment) {
          object.visible = showEquipmentRef.current;
        }
        if (!(object instanceof THREE.Mesh) || !object.userData.equipment) return;
        const materials = Array.isArray(object.material) ? object.material : [object.material];
        materials.forEach((material) => {
          if (material instanceof THREE.MeshStandardMaterial) {
            material.emissive.set(object.userData.equipment === selectedRef.current ? "#294d9b" : "#000000");
          }
        });
      });
      activeRenderer.render(scene, camera);
    }
    renderRef.current = render;

    function animate() {
      if (!playingRef.current || reducedMotionQuery.matches) {
        frameRef.current = null;
        render();
        return;
      }
      elapsed += clock.getDelta();
      updateParticles();
      controls.update();
      render();
      frameRef.current = requestAnimationFrame(animate);
    }
    startAnimationRef.current = () => {
      if (reducedMotionQuery.matches || frameRef.current !== null) return;
      clock.getDelta();
      frameRef.current = requestAnimationFrame(animate);
    };
    stopAnimationRef.current = () => {
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
      frameRef.current = null;
      render();
    };
    const onControlsChange = () => {
      if (!playingRef.current || reducedMotionQuery.matches) render();
    };
    controls.addEventListener("change", onControlsChange);
    updateParticles();
    render();
    if (playingRef.current && !reducedMotionQuery.matches) {
      startAnimationRef.current();
    }

    function onClick(event: MouseEvent) {
      const rect = canvas.getBoundingClientRect();
      const x = event.offsetX;
      const y = event.offsetY;
      const width = rect?.width ?? canvas.clientWidth;
      const height = rect?.height ?? canvas.clientHeight;
      const pointer = new THREE.Vector2((x / width) * 2 - 1, -(y / height) * 2 + 1);
      const raycaster = new THREE.Raycaster();
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(scene.children, true);
      const hit = hits.find((item) => item.object.userData.equipment);
      if (hit) selectEquipmentRef.current(String(hit.object.userData.equipment));
    }
    canvas.addEventListener("click", onClick);

    return () => {
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
      renderRef.current = null;
      observer.disconnect();
      controls.removeEventListener("change", onControlsChange);
      controls.dispose();
      canvas.removeEventListener("click", onClick);
      reducedMotionQuery.removeEventListener("change", onReducedMotionChange);
      disposeSceneResources(scene);
      activeRenderer.dispose();
      canvas.remove();
      startAnimationRef.current = null;
      stopAnimationRef.current = null;
    };
  }, [detailLevel, technologyCode, topology, equipmentRecords, streamRecords]);

  return (
    <div className="process-scene-shell">
      <div className="process-scene__toolbar" role="group" aria-label="3D process view controls">
        <button
          type="button"
          className="button button--secondary"
          onClick={() => setPlaying((current) => !current)}
          disabled={reducedMotion}
          aria-pressed={playing && !reducedMotion}
        >
          {reducedMotion ? "Motion reduced" : playing ? "Pause flow" : "Animate flow"}
        </button>
        <button
          type="button"
          className="button button--secondary"
          onClick={() => setDetailLevel((current) => current === "simplified" ? "detailed" : "simplified")}
          aria-pressed={detailLevel === "detailed"}
        >
          {detailLevel === "detailed" ? "Simplified view" : "Detailed view"}
        </button>
        <span>
          {configurationLabel?.trim()
            || (topology.family === "unspecified" ? "Generic capture unit" : `${topology.family} configuration`)}
        </span>
      </div>
      <div className="process-scene" ref={hostRef} />
      <p className="process-scene__caption">
        Illustrative arrangement · equipment follows the selected technology · not to scale
      </p>
    </div>
  );
}
