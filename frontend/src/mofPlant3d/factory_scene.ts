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
    this.scene.background = new THREE.Color(0xdce5eb);
    this.scene.fog = new THREE.FogExp2(0xdce5eb, 0.0085);

    this.camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 200);
    this.camera.position.set(22, 16, 24);

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.container.appendChild(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.target.set(0, 3.0, 0);

    // Lighting — balanced architectural engineering studio illumination
    const hemi = new THREE.HemisphereLight(0xf4f8fc, 0x64748b, 1.15);
    this.scene.add(hemi);

    const sun = new THREE.DirectionalLight(0xfffcf5, 1.55);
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

    const rim = new THREE.DirectionalLight(0x93c5fd, 0.55);
    rim.position.set(-16, 10, -14);
    this.scene.add(rim);

    // Ground pad & subtle engineering grid
    this.pad = new THREE.Mesh(new THREE.BoxGeometry(34, 0.36, 22), this.mats.concrete);
    this.pad.position.set(0, -0.18, 0);
    this.pad.receiveShadow = true;
    this.scene.add(this.pad);

    this.grid = new THREE.GridHelper(34, 34, 0x94a3b8, 0xcbd5e1);
    this.grid.position.y = 0.015;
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

  private _createTagSprite(text: string) {
    const canvas = document.createElement("canvas");
    canvas.width = 512;
    canvas.height = 128;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.fillStyle = "rgba(255, 255, 255, 0.96)";
    ctx.strokeStyle = "#315ee8";
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(18, 20, 476, 88, 20);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#172b4d";
    ctx.font = "700 58px Arial, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, 256, 65, 444);
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    const sprite = new THREE.Sprite(
      new THREE.SpriteMaterial({
        map: texture,
        transparent: true,
        depthTest: false,
        depthWrite: false,
      }),
    );
    sprite.scale.set(2.35, 0.72, 1);
    return sprite;
  }

  private _addFoundation(group: THREE.Group, width: number, depth: number) {
    const foundation = new THREE.Mesh(new THREE.BoxGeometry(width, 0.22, depth), this.mats.plinth);
    foundation.position.y = 0.11;
    foundation.receiveShadow = true;
    group.add(foundation);
  }

  private _addColumnPlatformAndLadder(group: THREE.Group, radius: number, height: number) {
    for (const deckY of [3.3, 6.2]) {
      const deck = new THREE.Mesh(new THREE.TorusGeometry(radius * 1.24, 0.055, 8, 36), this.mats.safetyYellow);
      deck.rotation.x = Math.PI / 2;
      deck.position.y = deckY;
      group.add(deck);
      for (const railY of [deckY + 0.18, deckY + 0.42]) {
        const rail = new THREE.Mesh(new THREE.TorusGeometry(radius * 1.22, 0.022, 6, 36), this.mats.safetyYellow);
        rail.rotation.x = Math.PI / 2;
        rail.position.y = railY;
        group.add(rail);
      }
      for (let i = 0; i < 8; i += 1) {
        const angle = (i / 8) * Math.PI * 2;
        const post = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.44, 8), this.mats.safetyYellow);
        post.position.set(Math.cos(angle) * radius * 1.22, deckY + 0.22, Math.sin(angle) * radius * 1.22);
        group.add(post);
      }
    }
    const lx = radius * 1.32;
    const lz = 0.22;
    for (const zOff of [-lz, lz]) {
      const rail = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, height - 0.8, 8), this.mats.steelDark);
      rail.position.set(lx, height / 2 + 0.4, zOff);
      group.add(rail);
    }
    const rungs = Math.floor((height - 1.0) / 0.45);
    for (let r = 0; r <= rungs; r += 1) {
      const rung = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, lz * 2, 8), this.mats.steelDark);
      rung.rotation.x = Math.PI / 2;
      rung.position.set(lx, 0.9 + r * 0.45, 0);
      group.add(rung);
    }
  }

  private _buildColumnUnit(id: string, name: string, tagText: string, x: number, z: number): ColumnVisual {
    const g = new THREE.Group();
    this._addFoundation(g, 2.8, 2.8);

    const skirt = new THREE.Mesh(new THREE.CylinderGeometry(1.16, 1.28, 1.0, 28), this.mats.steelDark);
    skirt.position.y = 0.7;
    g.add(skirt);

    const shell = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.15, 6.2, 32), this.mats.insulation);
    shell.position.y = 4.25;
    g.add(shell);

    const topCap = new THREE.Mesh(
      new THREE.SphereGeometry(1.15, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2),
      this.mats.vesselBody,
    );
    topCap.position.y = 7.35;
    g.add(topCap);

    for (const fy of [1.25, 3.2, 5.2, 7.25]) {
      const flange = new THREE.Mesh(new THREE.CylinderGeometry(1.25, 1.25, 0.14, 32), this.mats.steelDark);
      flange.position.y = fy;
      g.add(flange);
    }

    for (const [nx, ny, rot] of [[-1.24, 1.9, Math.PI / 2], [1.24, 2.2, Math.PI / 2]]) {
      const nozzle = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.36, 16), this.mats.steelLight);
      nozzle.rotation.z = rot;
      nozzle.position.set(nx, ny, 0);
      g.add(nozzle);
    }

    this._addColumnPlatformAndLadder(g, 1.15, 6.6);

    const satMat = new THREE.MeshStandardMaterial({
      color: 0x22c55e,
      emissive: 0x22c55e,
      emissiveIntensity: 0.45,
      roughness: 0.3,
    });
    const satBand = new THREE.Mesh(new THREE.CylinderGeometry(1.22, 1.22, 0.22, 32), satMat);
    satBand.position.y = 1.45;
    g.add(satBand);

    const beaconMat = new THREE.MeshBasicMaterial({ color: 0x22c55e });
    const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.24, 16, 16), beaconMat);
    beacon.position.y = 8.65;
    g.add(beacon);

    const tag = this._createTagSprite(tagText);
    if (tag) {
      tag.position.set(0, 9.55, 0);
      g.add(tag);
    }

    g.position.set(x, 0, z);
    this._registerEquipment(g, id, name, "Fixed-Bed MOF Adsorption / TSA Vessel");
    return { group: g, satBand, satMat, beaconMat };
  }

  private _buildFacility() {
    // 1. Stage 1: Rotary Kiln & Exhaust Stack (x = -12.5)
    const furnace = new THREE.Group();
    this._addFoundation(furnace, 5.2, 4.4);
    const kilnDrum = new THREE.Mesh(new THREE.CylinderGeometry(1.35, 1.35, 4.4, 28), this.mats.furnaceBrick);
    kilnDrum.rotation.z = Math.PI / 2;
    kilnDrum.position.set(0, 2.0, 0.4);
    furnace.add(kilnDrum);
    for (const rx of [-1.4, 0, 1.4]) {
      const tire = new THREE.Mesh(new THREE.TorusGeometry(1.42, 0.08, 10, 32), this.mats.steelDark);
      tire.rotation.y = Math.PI / 2;
      tire.position.set(rx, 2.0, 0.4);
      furnace.add(tire);
      const pier = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.9, 2.2), this.mats.plinth);
      pier.position.set(rx, 0.55, 0.4);
      furnace.add(pier);
    }
    const hood = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.35, 2.6, 20), this.mats.steelDark);
    hood.position.set(1.75, 1.5, -1.1);
    const burnerMotor = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.48, 1.1, 18), this.mats.motorBlue);
    burnerMotor.rotation.z = Math.PI / 2;
    burnerMotor.position.set(-2.55, 2.0, 0.4);
    const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.68, 6.2, 24), this.mats.steelLight);
    stack.position.set(-1.35, 5.1, -1.2);
    const stackBand = new THREE.Mesh(new THREE.CylinderGeometry(0.52, 0.54, 0.45, 24), this.mats.safetyYellow);
    stackBand.position.set(-1.35, 7.2, -1.2);
    const kilnTag = this._createTagSprite("KILN-101");
    if (kilnTag) {
      kilnTag.position.set(0, 4.6, 0.4);
      furnace.add(kilnTag);
    }
    furnace.add(hood, burnerMotor, stack, stackBand);
    furnace.position.set(-12.5, 0, 0);
    this._registerEquipment(furnace, "furnace", "Industrial Flue Gas Kiln", "Stage 1: Raw Flue Gas Source");

    // 2. Stage 2: Gas Pretreatment (Cooler HX-101 + Cyclone/Knockout SEP-101)
    const cooler = new THREE.Group();
    this._addFoundation(cooler, 3.6, 1.8);
    const hxBody = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.75, 3.1, 24), this.mats.insulation);
    hxBody.rotation.z = Math.PI / 2;
    hxBody.position.y = 1.95;
    const hxHeadLeft = new THREE.Mesh(new THREE.CylinderGeometry(0.82, 0.82, 0.45, 24), this.mats.copperHeat);
    hxHeadLeft.rotation.z = Math.PI / 2;
    hxHeadLeft.position.set(-1.65, 1.95, 0);
    const hxHeadRight = hxHeadLeft.clone();
    hxHeadRight.position.set(1.65, 1.95, 0);
    const leg1 = new THREE.Mesh(new THREE.BoxGeometry(0.28, 1.35, 1.15), this.mats.steelDark);
    leg1.position.set(-0.95, 0.85, 0);
    const leg2 = leg1.clone();
    leg2.position.set(0.95, 0.85, 0);
    const hxTag = this._createTagSprite("HX-101");
    if (hxTag) {
      hxTag.position.set(0, 3.35, 0);
      cooler.add(hxTag);
    }
    cooler.add(hxBody, hxHeadLeft, hxHeadRight, leg1, leg2);
    cooler.position.set(-6.8, 0, 1.8);
    this._registerEquipment(cooler, "cooler", "Flue Gas Heat Exchanger", "Stage 2: Gas Cooling & Conditioning");

    const filter = new THREE.Group();
    this._addFoundation(filter, 2.3, 2.3);
    const fVessel = new THREE.Mesh(new THREE.CylinderGeometry(0.88, 0.88, 2.9, 24), this.mats.vesselBody);
    fVessel.position.y = 2.45;
    const fTop = new THREE.Mesh(new THREE.SphereGeometry(0.88, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), this.mats.steelLight);
    fTop.position.y = 3.9;
    const fCone = new THREE.Mesh(new THREE.ConeGeometry(0.88, 1.0, 24), this.mats.steelDark);
    fCone.rotation.x = Math.PI;
    fCone.position.y = 0.55;
    const fRing = new THREE.Mesh(new THREE.TorusGeometry(0.98, 0.04, 8, 28), this.mats.safetyYellow);
    fRing.rotation.x = Math.PI / 2;
    fRing.position.y = 3.75;
    for (const [lx, lz] of [[-0.65, -0.65], [0.65, -0.65], [-0.65, 0.65], [0.65, 0.65]]) {
      const fLeg = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 1.4, 10), this.mats.steelDark);
      fLeg.position.set(lx, 0.85, lz);
      filter.add(fLeg);
    }
    const sepTag = this._createTagSprite("SEP-101");
    if (sepTag) {
      sepTag.position.set(0, 4.95, 0);
      filter.add(sepTag);
    }
    filter.add(fVessel, fTop, fCone, fRing);
    filter.position.set(-6.5, 0, -2.0);
    this._registerEquipment(filter, "filter", "Particulate & Moisture Separator", "Stage 2: Particulate Filtration & Knockout");

    // 3. Stage 3: Dual Fixed-Bed Columns (x = 0, z = -3.2 and +3.2)
    this.colAVisual = this._buildColumnUnit("column_a", "Adsorption Column A", "COL-A", 0, -3.2);
    this.colBVisual = this._buildColumnUnit("column_b", "Adsorption Column B", "COL-B", 0, 3.2);

    // 4. Stage 4: TSA Regeneration Heater Skid (HTR-201) — Horizontal Shell-and-Tube Heater Skid
    const regenHeater = new THREE.Group();
    this._addFoundation(regenHeater, 2.7, 2.1);
    const hSkid = new THREE.Mesh(new THREE.BoxGeometry(2.35, 0.24, 1.65), this.mats.steelDark);
    hSkid.position.y = 0.32;
    this.heaterMat = new THREE.MeshStandardMaterial({
      color: 0xd97706,
      metalness: 0.72,
      roughness: 0.28,
      emissive: 0x000000,
    });
    const hDrum = new THREE.Mesh(new THREE.CylinderGeometry(0.58, 0.58, 1.95, 24), this.heaterMat);
    hDrum.rotation.z = Math.PI / 2;
    hDrum.position.set(-0.1, 1.25, 0);
    const hFlangeL = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.66, 0.14, 24), this.mats.steelLight);
    hFlangeL.rotation.z = Math.PI / 2;
    hFlangeL.position.set(-1.05, 1.25, 0);
    const hFlangeR = hFlangeL.clone();
    hFlangeR.position.set(0.85, 1.25, 0);
    const hCabinet = new THREE.Mesh(new THREE.BoxGeometry(0.55, 1.15, 0.65), this.mats.motorBlue);
    hCabinet.position.set(0.85, 1.0, 0.45);
    const htrTag = this._createTagSprite("HTR-201");
    if (htrTag) {
      htrTag.position.set(0, 2.45, 0);
      regenHeater.add(htrTag);
    }
    regenHeater.add(hSkid, hDrum, hFlangeL, hFlangeR, hCabinet);
    regenHeater.position.set(-0.2, 0, 0);
    this._registerEquipment(regenHeater, "regen_heater", "TSA Regeneration Heater Skid", "Stage 4: Thermal Desorption Heating");

    // 5. Stage 5: CO2 Conditioning, Multi-Stage Compressor & Storage Tank
    const compressor = new THREE.Group();
    this._addFoundation(compressor, 3.0, 2.2);
    const cBase = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.45, 1.75), this.mats.steelDark);
    cBase.position.y = 0.42;
    this.compDrum = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.56, 1.55, 22), this.mats.steelLight);
    this.compDrum.rotation.z = Math.PI / 2;
    this.compDrum.position.set(-0.25, 1.25, 0);
    const cMotor = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.85, 18), this.mats.motorBlue);
    cMotor.rotation.z = Math.PI / 2;
    cMotor.position.set(0.85, 1.15, 0);
    const intercooler = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 1.35, 18), this.mats.vesselBody);
    intercooler.position.set(-0.25, 1.35, -0.58);
    const cmpTag = this._createTagSprite("CMP-301");
    if (cmpTag) {
      cmpTag.position.set(0, 2.45, 0);
      compressor.add(cmpTag);
    }
    compressor.add(cBase, this.compDrum, cMotor, intercooler);
    compressor.position.set(6.5, 0, 2.6);
    this._registerEquipment(compressor, "compressor", "CO2 Conditioning & Compressor", "Stage 5: Drying & Multi-Stage Compression");

    // CO2 Storage Tank with visible fill level & top railing
    const tankGroup = new THREE.Group();
    this._addFoundation(tankGroup, 3.6, 3.6);
    const tankShell = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.5, 5.4, 32), this.mats.glassShell);
    tankShell.position.y = 3.1;
    const tankCap = new THREE.Mesh(
      new THREE.SphereGeometry(1.5, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2),
      this.mats.vesselBody,
    );
    tankCap.position.y = 5.8;
    const tankBase = new THREE.Mesh(new THREE.CylinderGeometry(1.55, 1.65, 0.5, 32), this.mats.steelDark);
    tankBase.position.y = 0.42;
    const tankRail = new THREE.Mesh(new THREE.TorusGeometry(1.42, 0.04, 8, 32), this.mats.safetyYellow);
    tankRail.rotation.x = Math.PI / 2;
    tankRail.position.y = 6.05;

    this.tankFillMat = new THREE.MeshStandardMaterial({
      color: 0x16856e,
      emissive: 0x0f766e,
      emissiveIntensity: 0.28,
      roughness: 0.25,
    });
    this.tankFillMesh = new THREE.Mesh(new THREE.CylinderGeometry(1.38, 1.38, 1.0, 28), this.tankFillMat);
    this.tankFillMesh.position.y = 0.68;
    this.tankFillMesh.scale.y = 0.05;

    const tankTag = this._createTagSprite("TK-301");
    if (tankTag) {
      tankTag.position.set(0, 7.6, 0);
      tankGroup.add(tankTag);
    }
    tankGroup.add(tankBase, tankShell, tankCap, tankRail, this.tankFillMesh);
    tankGroup.position.set(11.8, 0, 2.6);
    this._registerEquipment(tankGroup, "storage_tank", "Liquid/Compressed CO2 Storage Tank", "Stage 5: Final CO2 Product Storage");

    // Treated Gas Exhaust Stack (x = 7.5, z = -3.2)
    const treatedStack = new THREE.Group();
    this._addFoundation(treatedStack, 2.2, 2.2);
    const tsBase = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.9, 1.0, 20), this.mats.steelDark);
    tsBase.position.y = 0.65;
    const tsPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.55, 6.5, 22), this.mats.pipeTreated);
    tsPipe.position.y = 4.35;
    const tsBand = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.49, 0.35, 22), this.mats.safetyYellow);
    tsBand.position.y = 6.9;
    const stkTag = this._createTagSprite("STK-101");
    if (stkTag) {
      stkTag.position.set(0, 8.2, 0);
      treatedStack.add(stkTag);
    }
    treatedStack.add(tsBase, tsPipe, tsBand);
    treatedStack.position.set(7.5, 0, -3.2);
    this._registerEquipment(treatedStack, "treated_stack", "Treated Flue Gas Stack", "Clean Gas Vent (CO2-Depleted)");

    // Structural Overhead Pipe Rack spanning across plant rear bay (z = -5.8)
    for (const bx of [-10, -5, 0, 5, 10]) {
      const colL = new THREE.Mesh(new THREE.BoxGeometry(0.16, 4.4, 0.16), this.mats.steelDark);
      colL.position.set(bx, 2.2, -5.5);
      const colR = colL.clone();
      colR.position.set(bx, 2.2, -6.4);
      const beam = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.16, 1.15), this.mats.steelDark);
      beam.position.set(bx, 4.35, -5.95);
      this.scene.add(colL, colR, beam);
    }
    for (const rz of [-5.5, -6.4]) {
      const stringer = new THREE.Mesh(new THREE.BoxGeometry(20.4, 0.16, 0.14), this.mats.steelDark);
      stringer.position.set(0, 4.35, rz);
      this.scene.add(stringer);
    }
    this._createPipe([[-10.2, 4.6, -5.75], [10.2, 4.6, -5.75]], 0.11, this.mats.pipeCooling);
    this._createPipe([[-10.2, 4.6, -6.15], [10.2, 4.6, -6.15]], 0.09, this.mats.copperHeat);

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
    const bgHex = isLight ? 0xdce5eb : 0x0b1120;
    (this.scene.background as THREE.Color).setHex(bgHex);
    if (this.scene.fog instanceof THREE.FogExp2) {
      this.scene.fog.color.setHex(bgHex);
    }
    this.mats.concrete.color.setHex(isLight ? 0xc2ccd6 : 0x1e293b);
    this.mats.plinth.color.setHex(isLight ? 0x909aa2 : 0x334155);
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
    const textures = new Set<THREE.Texture>();
    this.scene.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        geometries.add(mesh.geometry);
        const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        mats.forEach((m) => materials.add(m));
      } else if ((obj as THREE.Sprite).isSprite) {
        const sprite = obj as THREE.Sprite;
        if (sprite.material.map) textures.add(sprite.material.map);
        materials.add(sprite.material);
      }
    });
    geometries.forEach((g) => g.dispose());
    textures.forEach((t) => t.dispose());
    materials.forEach((m) => m.dispose());

    this.renderer.dispose();
    this.renderer.domElement.remove();
    this.labels.forEach((l) => l.el.remove());
    this.labels = [];
  }
}
