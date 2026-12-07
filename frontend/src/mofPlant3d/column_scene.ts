// Simultaneous Dual-Column 3D Cutaway View synchronized with FixedBedColumnModel (Column A & Column B)
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { createIndustrialMaterials, MODE_COLORS } from "./materials";
import type { ColumnSnapshot, ProcessSnapshot } from "./types";

interface PelletEntry {
  mesh: THREE.Mesh;
  mat: THREE.MeshStandardMaterial;
  zNorm: number;
}

interface MoleculeEntry {
  mesh: THREE.Mesh;
  idx: number;
  species: "CO2" | "N2" | "H2O";
  angle: number;
  radius: number;
  yNorm: number;
}

interface ColumnRig {
  colKey: "A" | "B";
  xOffset: number;
  group: THREE.Group;
  shellCutaway: THREE.Mesh;
  shellFull: THREE.Mesh;
  selectMat: THREE.MeshBasicMaterial;
  thermalMat: THREE.MeshBasicMaterial;
  coolMat: THREE.MeshBasicMaterial;
  pellets: PelletEntry[];
  frontRing: THREE.Mesh;
  molecules: MoleculeEntry[];
  mats: {
    co2Mat: THREE.MeshBasicMaterial;
    n2Mat: THREE.MeshBasicMaterial;
    h2oMat: THREE.MeshBasicMaterial;
  };
}

interface ColumnLabel {
  colKey: "A" | "B";
  pos: THREE.Vector3;
  el: HTMLDivElement;
}

export class ColumnScene {
  private container: HTMLElement;
  private onSelectColumn?: (colKey: "A" | "B") => void;
  private mats = createIndustrialMaterials();
  private latestState: ProcessSnapshot | null = null;
  selectedColumnKey: "A" | "B" = "A";
  private hoveredColumnKey: "A" | "B" | null = null;
  private focusMode: "both" | "A" | "B" = "both";
  private cutawayEnabled = true;

  private columns!: { A: ColumnRig; B: ColumnRig };
  private labels: ColumnLabel[] = [];

  private scene!: THREE.Scene;
  private camera!: THREE.PerspectiveCamera;
  private renderer!: THREE.WebGLRenderer;
  private controls!: OrbitControls;
  private raycaster!: THREE.Raycaster;
  private pointer!: THREE.Vector2;

  private rafId: number | null = null;
  private disposed = false;
  private resizeObserver: ResizeObserver | null = null;
  private onResizeHandler!: () => void;
  private onPointerMoveHandler!: (e: PointerEvent) => void;
  private onPointerLeaveHandler!: () => void;
  private onPointerDownHandler!: (e: PointerEvent) => void;

  constructor(container: HTMLElement, onSelectColumn?: (colKey: "A" | "B") => void) {
    this.container = container;
    this.onSelectColumn = onSelectColumn;

    this._initScene();
    this.columns = {
      A: this._buildColumnRig("A", -2.7),
      B: this._buildColumnRig("B", 2.7),
    };
    this._buildLabels();
    this._bindEvents();
    this._animate();
  }

  private _initScene() {
    const w = this.container.clientWidth || 800;
    const h = this.container.clientHeight || 520;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x090f1d);

    this.camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 100);
    this.camera.position.set(0, 4.8, 11.2);

    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.container.appendChild(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.target.set(0, 3.2, 0);

    this.scene.add(new THREE.HemisphereLight(0xf4f8fc, 0x64748b, 1.15));
    const dir = new THREE.DirectionalLight(0xfffcf5, 1.45);
    dir.position.set(7, 11, 9);
    this.scene.add(dir);

    const floor = new THREE.GridHelper(16, 16, 0x94a3b8, 0xcbd5e1);
    this.scene.add(floor);

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
  }

  private _buildColumnRig(colKey: "A" | "B", xOffset: number): ColumnRig {
    const group = new THREE.Group();
    group.position.x = xOffset;

    const shellMat = new THREE.MeshPhysicalMaterial({
      color: 0x94a3b8,
      transparent: true,
      opacity: 0.25,
      roughness: 0.12,
      metalness: 0.35,
      side: THREE.DoubleSide,
      depthWrite: false,
    });

    const shellCutaway = new THREE.Mesh(
      new THREE.CylinderGeometry(1.45, 1.45, 5.8, 36, 1, true, Math.PI * 0.25, Math.PI * 1.5),
      shellMat,
    );
    shellCutaway.position.y = 3.2;

    const shellFull = new THREE.Mesh(
      new THREE.CylinderGeometry(1.45, 1.45, 5.8, 36, 1, true),
      shellMat,
    );
    shellFull.position.y = 3.2;
    shellFull.visible = false;

    const botFlange = new THREE.Mesh(new THREE.CylinderGeometry(1.55, 1.55, 0.18, 32), this.mats.steelDark);
    botFlange.position.y = 0.3;
    const topFlange = botFlange.clone();
    topFlange.position.y = 6.1;

    const inletNozzle = new THREE.Mesh(new THREE.CylinderGeometry(0.30, 0.30, 0.9, 20), this.mats.pipeFlue);
    inletNozzle.position.y = -0.15;
    const outletNozzle = new THREE.Mesh(new THREE.CylinderGeometry(0.30, 0.30, 0.9, 20), this.mats.pipeTreated);
    outletNozzle.position.y = 6.55;
    const regenNozzle = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 1.0, 16), this.mats.pipeCO2);
    regenNozzle.rotation.z = Math.PI / 2;
    regenNozzle.position.set(xOffset < 0 ? -1.75 : 1.75, 5.4, 0);

    const selectMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: colKey === "A" ? 0.9 : 0.2 });
    const selectRing = new THREE.Mesh(new THREE.RingGeometry(1.62, 1.76, 36), selectMat);
    selectRing.rotation.x = -Math.PI / 2;
    selectRing.position.y = 0.03;

    const distributor = new THREE.Mesh(new THREE.CylinderGeometry(1.38, 1.38, 0.1, 28), this.mats.steelLight);
    distributor.position.y = 0.85;
    const topRetainer = distributor.clone();
    topRetainer.position.y = 5.55;
    const probe = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 4.9, 10), this.mats.valveAccent);
    probe.position.set(1.05, 3.2, 0);

    const thermalMat = new THREE.MeshBasicMaterial({
      color: 0xf97316,
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
    });
    const thermalCore = new THREE.Mesh(new THREE.CylinderGeometry(1.36, 1.36, 4.6, 24), thermalMat);
    thermalCore.position.y = 3.2;

    const coolMat = new THREE.MeshBasicMaterial({
      color: 0x06b6d4,
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
    });
    const coolRing = new THREE.Mesh(new THREE.CylinderGeometry(1.48, 1.48, 4.6, 24, 1, true), coolMat);
    coolRing.position.y = 3.2;

    const pellets: PelletEntry[] = [];
    const pelletGeom = new THREE.SphereGeometry(0.14, 10, 10);
    const layers = 14;
    for (let ly = 0; ly < layers; ly++) {
      const y = 1.05 + (ly / (layers - 1)) * 4.3;
      const zNorm = ly / (layers - 1);
      for (let r = 0.25; r <= 1.15; r += 0.38) {
        const count = Math.max(4, Math.round((2 * Math.PI * r) / 0.38));
        for (let k = 0; k < count; k++) {
          const ang = (k / count) * Math.PI * 2 + ly * 0.4;
          const x = Math.cos(ang) * r;
          const z = Math.sin(ang) * r;
          const mat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.45, metalness: 0.2 });
          const mesh = new THREE.Mesh(pelletGeom, mat);
          mesh.position.set(x, y, z);
          group.add(mesh);
          pellets.push({ mesh, mat, zNorm });
        }
      }
    }

    const frontRing = new THREE.Mesh(
      new THREE.TorusGeometry(1.42, 0.038, 10, 36),
      new THREE.MeshBasicMaterial({ color: 0xfef08a }),
    );
    frontRing.rotation.x = Math.PI / 2;
    frontRing.position.y = 1.05;

    const molecules: MoleculeEntry[] = [];
    const molGeom = new THREE.SphereGeometry(0.06, 8, 8);
    const co2Mat = new THREE.MeshBasicMaterial({ color: 0xef4444 });
    const n2Mat = new THREE.MeshBasicMaterial({ color: 0x3b82f6 });
    const h2oMat = new THREE.MeshBasicMaterial({ color: 0x22d3ee });

    for (let i = 0; i < 64; i++) {
      const mesh = new THREE.Mesh(molGeom, n2Mat);
      const angle = (i * 2.39996) % (Math.PI * 2);
      const radius = 0.2 + ((i * 17) % 100) / 100 * 1.0;
      mesh.position.set(Math.cos(angle) * radius, 0.2 + ((i * 7) % 60) / 10, Math.sin(angle) * radius);
      group.add(mesh);
      molecules.push({
        mesh,
        idx: i,
        species: "N2",
        angle,
        radius,
        yNorm: ((i * 13) % 100) / 100,
      });
    }

    group.add(
      shellCutaway, shellFull, botFlange, topFlange,
      inletNozzle, outletNozzle, regenNozzle, selectRing,
      distributor, topRetainer, probe, thermalCore, coolRing, frontRing,
    );

    group.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        obj.userData.colKey = colKey;
      }
    });

    this.scene.add(group);
    return {
      colKey,
      xOffset,
      group,
      shellCutaway,
      shellFull,
      selectMat,
      thermalMat,
      coolMat,
      pellets,
      frontRing,
      molecules,
      mats: { co2Mat, n2Mat, h2oMat },
    };
  }

  private _buildLabels() {
    (["A", "B"] as const).forEach((k) => {
      const el = document.createElement("div");
      el.className = "scene-label" + (k === this.selectedColumnKey ? " selected-col" : "");
      el.style.display = "none";
      el.textContent = `Column ${k}`;
      this.container.appendChild(el);
      this.labels.push({
        colKey: k,
        pos: new THREE.Vector3(k === "A" ? -2.7 : 2.7, 7.35, 0),
        el,
      });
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
      const hits = this.raycaster.intersectObjects([this.columns.A.group, this.columns.B.group], true);
      this.hoveredColumnKey = hits.length > 0 ? (hits[0].object.userData.colKey as "A" | "B") : null;
      this.renderer.domElement.style.cursor = this.hoveredColumnKey ? "pointer" : "default";
    };

    this.onPointerLeaveHandler = () => {
      this.hoveredColumnKey = null;
      this.renderer.domElement.style.cursor = "default";
    };

    this.onPointerDownHandler = (e: PointerEvent) => {
      const rect = this.renderer.domElement.getBoundingClientRect();
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects([this.columns.A.group, this.columns.B.group], true);
      if (hits.length > 0 && hits[0].object.userData.colKey) {
        this.selectColumn(hits[0].object.userData.colKey as "A" | "B");
      }
    };

    this.renderer.domElement.addEventListener("pointermove", this.onPointerMoveHandler);
    this.renderer.domElement.addEventListener("pointerleave", this.onPointerLeaveHandler);
    this.renderer.domElement.addEventListener("pointerdown", this.onPointerDownHandler);
  }

  selectColumn(colKey: "A" | "B") {
    this.selectedColumnKey = colKey;
    Object.values(this.columns).forEach((rig) => {
      rig.selectMat.opacity = rig.colKey === colKey ? 0.9 : 0.2;
    });
    this.labels.forEach((l) => {
      l.el.classList.toggle("selected-col", l.colKey === colKey);
    });
    if (this.onSelectColumn) this.onSelectColumn(colKey);
  }

  setFocusMode(mode: "both" | "A" | "B") {
    this.focusMode = mode;
    if (mode === "A") {
      this.camera.position.set(-2.7, 4.4, 7.6);
      this.controls.target.set(-2.7, 3.2, 0);
      this.selectColumn("A");
    } else if (mode === "B") {
      this.camera.position.set(2.7, 4.4, 7.6);
      this.controls.target.set(2.7, 3.2, 0);
      this.selectColumn("B");
    } else {
      this.camera.position.set(0, 4.8, 11.2);
      this.controls.target.set(0, 3.2, 0);
    }
    this.controls.update();
  }

  toggleCutaway() {
    this.cutawayEnabled = !this.cutawayEnabled;
    Object.values(this.columns).forEach((rig) => {
      rig.shellCutaway.visible = this.cutawayEnabled;
      rig.shellFull.visible = !this.cutawayEnabled;
    });
    return this.cutawayEnabled;
  }

  setTheme(theme: string) {
    const isLight = theme === "light";
    (this.scene.background as THREE.Color).setHex(isLight ? 0xdce5eb : 0x090f1d);
  }

  resetCamera() {
    this.setFocusMode(this.focusMode);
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

  private _updateRigState(rig: ColumnRig, colSnap: ColumnSnapshot, snapshot: ProcessSnapshot) {
    const qArr = colSnap.axial_q_norm || [];
    const cEmpty = new THREE.Color(0x0ea5e9);
    const cFull = new THREE.Color(0xef4444);

    for (const p of rig.pellets) {
      let load = 0;
      if (qArr.length > 0) {
        const idx = Math.min(qArr.length - 1, Math.floor(p.zNorm * qArr.length));
        load = qArr[idx];
      }
      p.mat.color.copy(cEmpty).lerp(cFull, load);
    }

    rig.frontRing.position.y = 1.05 + (colSnap.front_position_norm || 0) * 4.3;
    (rig.frontRing.material as THREE.MeshBasicMaterial).color.setHex(MODE_COLORS[colSnap.mode] ?? 0xfef08a);

    if (colSnap.mode === "Regeneration") {
      const heatFrac = Math.max(0, Math.min(1, (colSnap.temperature_C - 35) / 110));
      rig.thermalMat.opacity = 0.08 + heatFrac * 0.24;
      rig.coolMat.opacity = 0.0;
    } else if (colSnap.mode === "Cooling") {
      const heatFrac = Math.max(0, Math.min(1, (colSnap.temperature_C - 35) / 110));
      rig.thermalMat.opacity = heatFrac * 0.12;
      rig.coolMat.opacity = 0.12;
    } else {
      rig.thermalMat.opacity = 0.0;
      rig.coolMat.opacity = 0.0;
    }

    const co2Frac = Math.max(0.02, Math.min(0.9, (snapshot.pretreated_co2_mol_pct || 15) / 100));
    const h2oFrac = Math.max(0.0, Math.min(0.2, (snapshot.pretreated_h2o_mol_pct || 1) / 100));
    const nTotal = rig.molecules.length;
    const nCo2 = Math.max(1, Math.round(nTotal * co2Frac));
    const nH2o = Math.round(nTotal * h2oFrac);

    for (let i = 0; i < nTotal; i++) {
      const m = rig.molecules[i];
      if (i < nCo2) {
        m.species = "CO2";
        m.mesh.material = rig.mats.co2Mat;
      } else if (i < nCo2 + nH2o) {
        m.species = "H2O";
        m.mesh.material = rig.mats.h2oMat;
      } else {
        m.species = "N2";
        m.mesh.material = rig.mats.n2Mat;
      }
    }

    const lbl = this.labels.find((l) => l.colKey === rig.colKey);
    if (lbl) {
      const readyTag = colSnap.mode === "Standby" ? (colSnap.ready_for_adsorption ? " • Ready" : " • Cooling") : "";
      lbl.el.textContent = `Col ${rig.colKey}: ${colSnap.mode}${readyTag} | ${colSnap.saturation_pct}% | ${colSnap.temperature_C}°C | q=${colSnap.mean_q_mmol_g}`;
    }
  }

  updateState(snapshot: ProcessSnapshot | null) {
    this.latestState = snapshot;
    if (!snapshot) return;
    this._updateRigState(this.columns.A, snapshot.column_a, snapshot);
    this._updateRigState(this.columns.B, snapshot.column_b, snapshot);
  }

  private _animateRig(rig: ColumnRig, colSnap: ColumnSnapshot, speedFactor: number) {
    const mode = colSnap.mode;
    const frontY = colSnap.front_position_norm || 0;
    const coutRatio = colSnap.cout_cin_ratio || 0;

    for (const m of rig.molecules) {
      if (mode === "Adsorption") {
        m.mesh.visible = true;
        m.yNorm += 0.007 * speedFactor;
        if (m.yNorm > 1.0) m.yNorm = 0.0;

        if (m.species === "CO2" && m.yNorm > Math.max(0.12, frontY) && m.idx / rig.molecules.length > coutRatio) {
          m.yNorm = 0.0;
        }
        m.mesh.position.set(Math.cos(m.angle) * m.radius, 0.2 + m.yNorm * 6.2, Math.sin(m.angle) * m.radius);
      } else if (mode === "Regeneration") {
        m.mesh.visible = m.species === "CO2";
        if (m.mesh.visible) {
          m.yNorm += 0.01 * speedFactor;
          if (m.yNorm > 1.0) m.yNorm = 0.12;
          const yPos = 0.8 + m.yNorm * 4.7;
          const exitPull = m.yNorm > 0.82 ? (m.yNorm - 0.82) * 5.0 : 0.0;
          const dirSign = rig.xOffset < 0 ? -1 : 1;
          m.mesh.position.set(
            Math.cos(m.angle) * m.radius * (1 - exitPull * 0.5) + dirSign * exitPull * 1.6,
            yPos,
            Math.sin(m.angle) * m.radius * (1 - exitPull * 0.5),
          );
        }
      } else {
        m.mesh.visible = false;
      }
    }
  }

  private _animate() {
    if (this.disposed) return;
    this.rafId = requestAnimationFrame(() => this._animate());
    this.controls.update();

    const s = this.latestState;
    const isRunning = Boolean(s && s.running && !s.paused);
    const speedFactor = isRunning
      ? Math.min(3.0, Math.max(0.4, ((s?.flue_flow_nm3_h || 1200) / 1200) * (s?.speed_multiplier || 1.0)))
      : 0;

    if (s && isRunning) {
      this._animateRig(this.columns.A, s.column_a, speedFactor);
      this._animateRig(this.columns.B, s.column_b, speedFactor);
    }

    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (w && h) {
      for (const l of this.labels) {
        if (l.colKey !== this.hoveredColumnKey) {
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
