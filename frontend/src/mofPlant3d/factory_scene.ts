// Interactive 3D Factory Overview Scene (Stage 1 -> Stage 5)
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { createIndustrialMaterials, STREAM_COLORS, MODE_COLORS } from "./materials";
import type { ColumnSnapshot, ProcessSnapshot, SelectedEquipmentInfo } from "./types";

interface FlowStream {
  curve: THREE.CatmullRomCurve3;
  particles: Array<{ mesh: THREE.Mesh; t: number }>;
  streamKey: string;
  flowType: string;
  speed: number;
}

interface SceneLabel {
  key: string;
  matchIds: string[];
  text: string;
  pos: THREE.Vector3;
  el: HTMLDivElement;
}

interface ColumnVisual {
  group: THREE.Group;
  satBand: THREE.Mesh;
  satMat: THREE.MeshStandardMaterial;
  beaconMat: THREE.MeshBasicMaterial;
}

export class FactoryScene {
  private container: HTMLElement;
  private onSelectEquipment?: (eq: SelectedEquipmentInfo) => void;
  private mats = createIndustrialMaterials();
  private equipmentMeshes: THREE.Mesh[] = [];
  private flowStreams: FlowStream[] = [];
  private valveIndicators: Record<string, THREE.MeshStandardMaterial> = {};
  private labels: SceneLabel[] = [];
  private latestState: ProcessSnapshot | null = null;
  private selectedId: string | null = null;
  private hoveredEquipmentId: string | null = null;

  private scene!: THREE.Scene;
  private camera!: THREE.PerspectiveCamera;
  private renderer!: THREE.WebGLRenderer;
  private controls!: OrbitControls;
  private pad!: THREE.Mesh;
  private grid!: THREE.GridHelper;
  private raycaster!: THREE.Raycaster;
  private pointer!: THREE.Vector2;

  private colAVisual!: ColumnVisual;
  private colBVisual!: ColumnVisual;
  private heaterMat!: THREE.MeshStandardMaterial;
  private compDrum!: THREE.Mesh;
  private tankFillMat!: THREE.MeshStandardMaterial;
  private tankFillMesh!: THREE.Mesh;

  private rafId: number | null = null;
  private disposed = false;
  private resizeObserver: ResizeObserver | null = null;
  private onResizeHandler!: () => void;
  private onPointerMoveHandler!: (e: PointerEvent) => void;
  private onPointerLeaveHandler!: () => void;
  private onPointerDownHandler!: (e: PointerEvent) => void;

  constructor(container: HTMLElement, onSelectEquipment?: (eq: SelectedEquipmentInfo) => void) {
    this.container = container;
    this.onSelectEquipment = onSelectEquipment;

    this._initScene();
    this._buildFacility();
    this._buildLabels();
    this._bindEvents();
    this._animate();
  }

  private _initScene() {
    const w = this.container.clientWidth || 800;
    const h = this.container.clientHeight || 520;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b1120);
    this.scene.fog = new THREE.FogExp2(0x0b1120, 0.011);

    this.camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 200);
    this.camera.position.set(22, 16, 24);

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.container.appendChild(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.target.set(0, 3.0, 0);

    // Lighting
    const hemi = new THREE.HemisphereLight(0xdbeafe, 0x1e293b, 0.85);
    this.scene.add(hemi);

    const sun = new THREE.DirectionalLight(0xffffff, 1.45);
    sun.position.set(18, 28, 16);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.near = 2;
    sun.shadow.camera.far = 70;
    const d = 22;
    sun.shadow.camera.left = -d;
    sun.shadow.camera.right = d;
    sun.shadow.camera.top = d;
    sun.shadow.camera.bottom = -d;
    this.scene.add(sun);

    const rim = new THREE.DirectionalLight(0x38bdf8, 0.45);
    rim.position.set(-16, 10, -14);
    this.scene.add(rim);

    // Ground pad & subtle engineering grid
    this.pad = new THREE.Mesh(new THREE.BoxGeometry(34, 0.4, 22), this.mats.concrete);
    this.pad.position.set(0, -0.2, 0);
    this.pad.receiveShadow = true;
    this.scene.add(this.pad);

    this.grid = new THREE.GridHelper(34, 34, 0x334155, 0x1e293b);
    this.grid.position.y = 0.01;
    this.scene.add(this.grid);

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
  }

  private _registerEquipment(group: THREE.Group, id: string, name: string, role: string) {
    group.userData = { equipmentId: id, name, role };
    group.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) {
        const mesh = child as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.userData.equipmentId = id;
        mesh.userData.name = name;
        mesh.userData.role = role;
        this.equipmentMeshes.push(mesh);
      }
    });
    this.scene.add(group);
    return group;
  }

  private _createPipe(
    points: Array<[number, number, number]>,
    radius: number,
    material: THREE.Material,
  ) {
    const curve = new THREE.CatmullRomCurve3(
      points.map((p) => new THREE.Vector3(p[0], p[1], p[2])),
      false,
      "catmullrom",
      0.08,
    );
    const geom = new THREE.TubeGeometry(curve, 36, radius, 12, false);
    const mesh = new THREE.Mesh(geom, material);
    mesh.castShadow = true;
    this.scene.add(mesh);
    return curve;
  }

  private _buildValve(x: number, y: number, z: number, valveKey?: string) {
    const g = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.35, 12), this.mats.steelLight);
    const wheelMat = new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.45, roughness: 0.4 });
    const wheel = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.05, 8, 16), wheelMat);
    wheel.rotation.x = Math.PI / 2;
    wheel.position.y = 0.28;
    g.add(body, wheel);
    g.position.set(x, y, z);
    this.scene.add(g);
    if (valveKey) this.valveIndicators[valveKey] = wheelMat;
  }

  private _buildColumnUnit(id: string, name: string, x: number, z: number): ColumnVisual {
    const g = new THREE.Group();
    const skirt = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.25, 1.0, 24), this.mats.steelDark);
    skirt.position.y = 0.5;
    g.add(skirt);

    const shell = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.15, 6.2, 28), this.mats.vesselBody);
    shell.position.y = 4.1;
    g.add(shell);

    const topCap = new THREE.Mesh(
      new THREE.SphereGeometry(1.15, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2),
      this.mats.vesselBody,
    );
    topCap.position.y = 7.2;
    g.add(topCap);

    for (const fy of [1.1, 7.1]) {
      const flange = new THREE.Mesh(new THREE.CylinderGeometry(1.28, 1.28, 0.16, 28), this.mats.steelDark);
      flange.position.y = fy;
      g.add(flange);
    }

    const satMat = new THREE.MeshStandardMaterial({
      color: 0x22c55e,
      emissive: 0x22c55e,
      emissiveIntensity: 0.45,
      roughness: 0.3,
    });
    const satBand = new THREE.Mesh(new THREE.CylinderGeometry(1.22, 1.22, 0.2, 28), satMat);
    satBand.position.y = 1.3;
    g.add(satBand);

    const beaconMat = new THREE.MeshBasicMaterial({ color: 0x22c55e });
    const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.24, 16, 16), beaconMat);
    beacon.position.y = 8.55;
    g.add(beacon);

    g.position.set(x, 0, z);
    this._registerEquipment(g, id, name, "Fixed-Bed MOF Adsorption / TSA Vessel");
    return { group: g, satBand, satMat, beaconMat };
  }

  private _buildFacility() {
    // 1. Stage 1: Industrial Furnace & Exhaust Stack (x = -12)
    const furnace = new THREE.Group();
    const body = new THREE.Mesh(new THREE.BoxGeometry(4.2, 3.6, 4.4), this.mats.furnaceBrick);
    body.position.y = 1.8;
    const roof = new THREE.Mesh(new THREE.BoxGeometry(4.4, 0.4, 4.6), this.mats.steelDark);
    roof.position.y = 3.8;
    const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.72, 6.2, 20), this.mats.steelDark);
    stack.position.set(-0.8, 6.8, -0.8);
    furnace.add(body, roof, stack);
    furnace.position.set(-12.5, 0, 0);
    this._registerEquipment(furnace, "furnace", "Industrial Flue Gas Furnace", "Stage 1: Raw Flue Gas Source");

    // 2. Stage 2: Gas Pretreatment (Cooler + Particulate Filter, x = -6.5)
    const cooler = new THREE.Group();
    const hxBody = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.75, 3.2, 20), this.mats.copperHeat);
    hxBody.rotation.z = Math.PI / 2;
    hxBody.position.y = 2.0;
    const leg1 = new THREE.Mesh(new THREE.BoxGeometry(0.25, 1.8, 1.1), this.mats.steelDark);
    leg1.position.set(-0.9, 0.9, 0);
    const leg2 = leg1.clone();
    leg2.position.set(0.9, 0.9, 0);
    cooler.add(hxBody, leg1, leg2);
    cooler.position.set(-6.8, 0, 1.8);
    this._registerEquipment(cooler, "cooler", "Flue Gas Heat Exchanger", "Stage 2: Gas Cooling & Conditioning");

    const filter = new THREE.Group();
    const fVessel = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 0.85, 3.2, 20), this.mats.steelLight);
    fVessel.position.y = 2.0;
    const fCone = new THREE.Mesh(new THREE.ConeGeometry(0.85, 0.9, 20), this.mats.steelDark);
    fCone.rotation.x = Math.PI;
    fCone.position.y = 0.45;
    filter.add(fVessel, fCone);
    filter.position.set(-6.5, 0, -2.0);
    this._registerEquipment(filter, "filter", "Particulate & Moisture Separator", "Stage 2: Particulate Filtration & Knockout");

    // 3. Stage 3: Dual Fixed-Bed Columns (x = 0, z = -3.2 and +3.2)
    this.colAVisual = this._buildColumnUnit("column_a", "Adsorption Column A", 0, -3.2);
    this.colBVisual = this._buildColumnUnit("column_b", "Adsorption Column B", 0, 3.2);

    // 4. Stage 4: TSA Regeneration Heater & Cooling Skid (x = -0.5, z = 0)
    const regenHeater = new THREE.Group();
    this.heaterMat = new THREE.MeshStandardMaterial({
      color: 0xd97706,
      metalness: 0.85,
      roughness: 0.28,
      emissive: 0x000000,
    });
    const hBox = new THREE.Mesh(new THREE.BoxGeometry(1.8, 2.0, 1.8), this.heaterMat);
    hBox.position.y = 1.0;
    regenHeater.add(hBox);
    regenHeater.position.set(-0.2, 0, 0);
    this._registerEquipment(regenHeater, "regen_heater", "TSA Regeneration Heater Skid", "Stage 4: Thermal Desorption Heating");

    // 5. Stage 5: CO2 Conditioning, Compressor & Storage Tank (x = 6.5 -> 12)
    const compressor = new THREE.Group();
    const cBase = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.6, 1.8), this.mats.steelDark);
    cBase.position.y = 0.3;
    this.compDrum = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 1.8, 18), this.mats.steelLight);
    this.compDrum.rotation.z = Math.PI / 2;
    this.compDrum.position.y = 1.2;
    compressor.add(cBase, this.compDrum);
    compressor.position.set(6.5, 0, 2.6);
    this._registerEquipment(compressor, "compressor", "CO2 Conditioning & Compressor", "Stage 5: Drying & Multi-Stage Compression");

    // CO2 Storage Tank with visible fill level
    const tankGroup = new THREE.Group();
    const tankShell = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.5, 5.4, 28), this.mats.glassShell);
    tankShell.position.y = 3.0;
    const tankCap = new THREE.Mesh(
      new THREE.SphereGeometry(1.5, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2),
      this.mats.vesselBody,
    );
    tankCap.position.y = 5.7;
    const tankBase = new THREE.Mesh(new THREE.CylinderGeometry(1.55, 1.65, 0.5, 28), this.mats.steelDark);
    tankBase.position.y = 0.25;

    this.tankFillMat = new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0x991b1b,
      emissiveIntensity: 0.35,
      roughness: 0.25,
    });
    this.tankFillMesh = new THREE.Mesh(new THREE.CylinderGeometry(1.38, 1.38, 1.0, 24), this.tankFillMat);
    this.tankFillMesh.position.y = 0.55;
    this.tankFillMesh.scale.y = 0.05;

    tankGroup.add(tankBase, tankShell, tankCap, this.tankFillMesh);
    tankGroup.position.set(11.8, 0, 2.6);
    this._registerEquipment(tankGroup, "storage_tank", "Liquid/Compressed CO2 Storage Tank", "Stage 5: Final CO2 Product Storage");

    // Treated Gas Exhaust Stack (x = 7.5, z = -3.2)
    const treatedStack = new THREE.Group();
    const tsBase = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.9, 1.0, 18), this.mats.steelDark);
    tsBase.position.y = 0.5;
    const tsPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.55, 6.5, 18), this.mats.pipeTreated);
    tsPipe.position.y = 4.2;
    treatedStack.add(tsBase, tsPipe);
    treatedStack.position.set(7.5, 0, -3.2);
    this._registerEquipment(treatedStack, "treated_stack", "Treated Flue Gas Stack", "Clean Gas Vent (CO2-Depleted)");

    // --- Process Pipelines & Animated Streams ---
    const cFlueToCooler = this._createPipe([[-10.4, 2.0, 0], [-8.6, 2.0, 1.8], [-8.2, 2.0, 1.8]], 0.18, this.mats.pipeFlue);
    const cCoolerToFilter = this._createPipe([[-5.2, 2.0, 1.8], [-5.2, 2.0, -2.0], [-5.65, 2.0, -2.0]], 0.18, this.mats.pipeFlue);
    const cFilterToColA = this._createPipe([[-5.65, 2.5, -2.0], [-3.0, 2.5, -3.2], [-1.15, 1.8, -3.2]], 0.16, this.mats.pipeFlue);
    const cFilterToColB = this._createPipe([[-5.65, 2.5, -2.0], [-3.0, 2.5, 3.2], [-1.15, 1.8, 3.2]], 0.16, this.mats.pipeFlue);

    const cColAToTreated = this._createPipe([[0, 7.6, -3.2], [3.5, 7.6, -3.2], [7.5, 6.8, -3.2]], 0.16, this.mats.pipeTreated);
    const cColBToTreated = this._createPipe([[0, 7.6, 3.2], [3.5, 7.6, 1.0], [7.5, 6.8, -3.2]], 0.16, this.mats.pipeTreated);

    const cColAToComp = this._createPipe([[1.15, 2.2, -3.2], [3.6, 2.2, -0.5], [5.3, 1.2, 2.6]], 0.15, this.mats.pipeCO2);
    const cColBToComp = this._createPipe([[1.15, 2.2, 3.2], [3.6, 2.2, 2.6], [5.3, 1.2, 2.6]], 0.15, this.mats.pipeCO2);
    const cCompToTank = this._createPipe([[7.7, 1.2, 2.6], [9.5, 1.2, 2.6], [10.3, 4.8, 2.6]], 0.15, this.mats.pipeCO2);

    this._buildValve(-3.0, 2.5, -3.2, "colA_inlet");
    this._buildValve(-3.0, 2.5, 3.2, "colB_inlet");
    this._buildValve(3.6, 2.2, -0.5, "colA_regen");
    this._buildValve(3.6, 2.2, 2.6, "colB_regen");

    const cCoolA = this._createPipe([[-0.2, 1.5, 0], [-0.2, 1.5, -2.0], [0, 1.5, -3.2]], 0.11, this.mats.pipeCooling);
    const cCoolB = this._createPipe([[-0.2, 1.5, 0], [-0.2, 1.5, 2.0], [0, 1.5, 3.2]], 0.11, this.mats.pipeCooling);
    this._buildValve(-0.2, 1.5, -1.8, "colA_cool");
    this._buildValve(-0.2, 1.5, 1.8, "colB_cool");

    const purgeVent = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.18, 3.4, 12), this.mats.steelDark);
    purgeVent.position.set(5.6, 1.7, 0.4);
    this.scene.add(purgeVent);
    const cPurgeStream = this._createPipe([[5.3, 1.2, 2.6], [5.6, 1.5, 0.4], [5.6, 3.6, 0.4]], 0.09, this.mats.pipeFlue);

    this._addStreamParticles(cFlueToCooler, STREAM_COLORS.flueGas, 6, "always", "feed");
    this._addStreamParticles(cCoolerToFilter, STREAM_COLORS.flueGas, 6, "always", "feed");
    this._addStreamParticles(cFilterToColA, STREAM_COLORS.flueGas, 7, "colA_ads", "feed");
    this._addStreamParticles(cFilterToColB, STREAM_COLORS.flueGas, 7, "colB_ads", "feed");
    this._addStreamParticles(cColAToTreated, STREAM_COLORS.treatedGas, 8, "colA_ads", "feed");
    this._addStreamParticles(cColBToTreated, STREAM_COLORS.treatedGas, 8, "colB_ads", "feed");
    this._addStreamParticles(cColAToComp, STREAM_COLORS.co2Rich, 7, "colA_regen", "regen");
    this._addStreamParticles(cColBToComp, STREAM_COLORS.co2Rich, 7, "colB_regen", "regen");
    this._addStreamParticles(cCompToTank, STREAM_COLORS.co2Rich, 6, "any_regen", "regen");
    this._addStreamParticles(cPurgeStream, STREAM_COLORS.regenHeat, 4, "any_regen", "regen");
    this._addStreamParticles(cCoolA, STREAM_COLORS.cooling, 5, "colA_cool", "cool");
    this._addStreamParticles(cCoolB, STREAM_COLORS.cooling, 5, "colB_cool", "cool");
  }

  private _addStreamParticles(
    curve: THREE.CatmullRomCurve3,
    color: number,
    count: number,
    streamKey: string,
    flowType = "feed",
  ) {
    const geom = new THREE.SphereGeometry(0.13, 10, 10);
    const mat = new THREE.MeshBasicMaterial({ color });
    const particles: Array<{ mesh: THREE.Mesh; t: number }> = [];
    for (let i = 0; i < count; i++) {
      const m = new THREE.Mesh(geom, mat);
      this.scene.add(m);
      particles.push({ mesh: m, t: i / count });
    }
    this.flowStreams.push({ curve, particles, streamKey, flowType, speed: 0.22 });
  }

  private _buildLabels() {
    const defs = [
      { key: "furnace", matchIds: ["furnace"], text: "Furnace", pos: new THREE.Vector3(-12.5, 4.8, 0) },
      { key: "cooler", matchIds: ["cooler"], text: "Flue Gas Heat Exchanger", pos: new THREE.Vector3(-6.8, 3.4, 1.8) },
      { key: "filter", matchIds: ["filter"], text: "Particulate & Moisture Separator", pos: new THREE.Vector3(-6.5, 4.1, -2.0) },
      { key: "colA", matchIds: ["column_a"], text: "Column A", pos: new THREE.Vector3(0, 9.2, -3.2) },
      { key: "colB", matchIds: ["column_b"], text: "Column B", pos: new THREE.Vector3(0, 9.2, 3.2) },
      { key: "heater", matchIds: ["regen_heater"], text: "TSA Heater", pos: new THREE.Vector3(-0.2, 2.6, 0) },
      { key: "tank", matchIds: ["storage_tank"], text: "CO₂ Tank (0%)", pos: new THREE.Vector3(11.8, 7.2, 2.6) },
      { key: "stack", matchIds: ["treated_stack"], text: "Treated Stack", pos: new THREE.Vector3(7.5, 8.0, -3.2) },
    ];
    defs.forEach((d) => {
      const el = document.createElement("div");
      el.className = "scene-label";
      el.style.display = "none";
      el.textContent = d.text;
      this.container.appendChild(el);
      this.labels.push({ ...d, el });
    });
  }

  private _bindEvents() {
    this.onResizeHandler = () => this.resize();
    window.addEventListener("resize", this.onResizeHandler);

    if (typeof ResizeObserver !== "undefined") {
      this.resizeObserver = new ResizeObserver(() => this.resize());
      this.resizeObserver.observe(this.container);
    }

    this.onPointerMoveHandler = (e: PointerEvent) => {
      const rect = this.renderer.domElement.getBoundingClientRect();
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects(this.equipmentMeshes, false);
      this.hoveredEquipmentId = hits.length > 0 ? String(hits[0].object.userData.equipmentId) : null;
      this.renderer.domElement.style.cursor = this.hoveredEquipmentId ? "pointer" : "default";
    };

    this.onPointerLeaveHandler = () => {
      this.hoveredEquipmentId = null;
      this.renderer.domElement.style.cursor = "default";
    };

    this.onPointerDownHandler = (e: PointerEvent) => {
      const rect = this.renderer.domElement.getBoundingClientRect();
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects(this.equipmentMeshes, false);
      if (hits.length > 0) {
        const hit = hits[0].object;
        this.selectedId = String(hit.userData.equipmentId);
        if (this.onSelectEquipment) {
          this.onSelectEquipment({
            id: String(hit.userData.equipmentId),
            name: String(hit.userData.name),
            role: String(hit.userData.role),
          });
        }
      }
    };

    this.renderer.domElement.addEventListener("pointermove", this.onPointerMoveHandler);
    this.renderer.domElement.addEventListener("pointerleave", this.onPointerLeaveHandler);
    this.renderer.domElement.addEventListener("pointerdown", this.onPointerDownHandler);
  }

  updateState(snapshot: ProcessSnapshot | null) {
    this.latestState = snapshot;
    if (!snapshot) return;

    const updateCol = (vis: ColumnVisual, colSnap: ColumnSnapshot) => {
      const color = MODE_COLORS[colSnap.mode] ?? 0x64748b;
      vis.beaconMat.color.setHex(color);
      vis.satMat.color.setHex(color);
      vis.satMat.emissive.setHex(color);
      const frac = Math.max(0, Math.min(1, colSnap.saturation_pct / 100));
      vis.satBand.position.y = 1.3 + frac * 5.7;
    };

    updateCol(this.colAVisual, snapshot.column_a);
    updateCol(this.colBVisual, snapshot.column_b);

    const setValve = (key: string, isOpen?: boolean) => {
      const m = this.valveIndicators[key];
      if (m) m.color.setHex(isOpen ? 0x22c55e : 0xef4444);
    };
    setValve("colA_inlet", snapshot.column_a.valves?.inlet_flue);
    setValve("colB_inlet", snapshot.column_b.valves?.inlet_flue);
    setValve("colA_regen", snapshot.column_a.valves?.co2_recovery);
    setValve("colB_regen", snapshot.column_b.valves?.co2_recovery);
    setValve("colA_cool", snapshot.column_a.valves?.cooling_loop);
    setValve("colB_cool", snapshot.column_b.valves?.cooling_loop);

    const regenCol =
      snapshot.column_a.mode === "Regeneration"
        ? snapshot.column_a
        : snapshot.column_b.mode === "Regeneration"
          ? snapshot.column_b
          : null;
    if (regenCol) {
      const heatFrac = Math.max(0.1, Math.min(1, (regenCol.temperature_C - 35) / 110));
      this.heaterMat.emissive.setHex(0xf97316);
      this.heaterMat.emissiveIntensity = heatFrac * 0.7;
    } else {
      this.heaterMat.emissiveIntensity = 0.0;
    }

    const lblA = this.labels.find((l) => l.key === "colA");
    const lblB = this.labels.find((l) => l.key === "colB");
    const lblTank = this.labels.find((l) => l.key === "tank");
    if (lblA) lblA.el.textContent = `Col A: ${snapshot.column_a.mode} (${snapshot.column_a.saturation_pct}%)`;
    if (lblB) lblB.el.textContent = `Col B: ${snapshot.column_b.mode} (${snapshot.column_b.saturation_pct}%)`;
    if (lblTank) lblTank.el.textContent = `CO₂ Tank (${snapshot.storage_tank_fill_pct}%)`;

    const fillFrac = Math.max(0.02, Math.min(1, snapshot.storage_tank_fill_pct / 100));
    const maxH = 4.9;
    this.tankFillMesh.scale.y = fillFrac * maxH;
    this.tankFillMesh.position.y = 0.5 + (fillFrac * maxH) / 2;
  }

  setTheme(theme: string) {
    const isLight = theme === "light";
    const bgHex = isLight ? 0xf1f5f9 : 0x0b1120;
    (this.scene.background as THREE.Color).setHex(bgHex);
    if (this.scene.fog instanceof THREE.FogExp2) {
      this.scene.fog.color.setHex(bgHex);
    }
    this.mats.concrete.color.setHex(isLight ? 0xcbd5e1 : 0x1e293b);
  }

  resetCamera() {
    this.camera.position.set(22, 16, 24);
    this.controls.target.set(0, 3.0, 0);
    this.controls.update();
  }

  resize() {
    if (this.disposed) return;
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (!w || !h) return;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  }

  private _animate() {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(() => this._animate());
    this.controls.update();

    const s = this.latestState;
    const isRunning = Boolean(s && s.running && !s.paused);
    const modeA = s?.column_a?.mode;
    const modeB = s?.column_b?.mode;
    const speedMult = Math.min(4.0, Math.max(0.4, s?.speed_multiplier || 1.0));
    const feedScale = Math.min(2.5, Math.max(0.4, (s?.flue_flow_nm3_h || 1200) / 1200));
    const regenScale = Math.min(2.5, Math.max(0.4, (s?.co2_recovery_rate_kg_h || 150) / 250));

    if (isRunning && (s?.co2_recovery_rate_kg_h || 0) > 0.1 && this.compDrum) {
      this.compDrum.rotation.x += 0.06 * regenScale;
    }

    for (const stream of this.flowStreams) {
      let active = false;
      if (isRunning) {
        if (stream.streamKey === "always") active = true;
        else if (stream.streamKey === "colA_ads") active = modeA === "Adsorption";
        else if (stream.streamKey === "colB_ads") active = modeB === "Adsorption";
        else if (stream.streamKey === "colA_regen") active = modeA === "Regeneration";
        else if (stream.streamKey === "colB_regen") active = modeB === "Regeneration";
        else if (stream.streamKey === "colA_cool") active = modeA === "Cooling";
        else if (stream.streamKey === "colB_cool") active = modeB === "Cooling";
        else if (stream.streamKey === "any_regen") {
          active = modeA === "Regeneration" || modeB === "Regeneration";
        }
      }
      const flowFactor = stream.flowType === "regen" ? regenScale : stream.flowType === "cool" ? 1.0 : feedScale;
      for (const p of stream.particles) {
        p.mesh.visible = active;
        if (active) {
          p.t = (p.t + 0.006 * stream.speed * 4 * flowFactor * speedMult) % 1;
          const pos = stream.curve.getPointAt(p.t);
          p.mesh.position.copy(pos);
        }
      }
    }

    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (w && h) {
      for (const l of this.labels) {
        const isHovered = this.hoveredEquipmentId && l.matchIds.includes(this.hoveredEquipmentId);
        if (!isHovered) {
          l.el.style.display = "none";
          continue;
        }
        const v = l.pos.clone().project(this.camera);
        if (v.z > 1) {
          l.el.style.display = "none";
        } else {
          l.el.style.display = "block";
          l.el.style.left = `${(v.x * 0.5 + 0.5) * w}px`;
          l.el.style.top = `${(-v.y * 0.5 + 0.5) * h}px`;
        }
      }
    }

    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this.disposed = true;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    window.removeEventListener("resize", this.onResizeHandler);
    this.resizeObserver?.disconnect();
    this.renderer.domElement.removeEventListener("pointermove", this.onPointerMoveHandler);
    this.renderer.domElement.removeEventListener("pointerleave", this.onPointerLeaveHandler);
    this.renderer.domElement.removeEventListener("pointerdown", this.onPointerDownHandler);
    this.controls.dispose();

    const geometries = new Set<THREE.BufferGeometry>();
    const materials = new Set<THREE.Material>();
    this.scene.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        geometries.add(mesh.geometry);
        const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        mats.forEach((m) => materials.add(m));
      }
    });
    geometries.forEach((g) => g.dispose());
    materials.forEach((m) => m.dispose());

    this.renderer.dispose();
    this.renderer.domElement.remove();
    this.labels.forEach((l) => l.el.remove());
    this.labels = [];
  }
}
