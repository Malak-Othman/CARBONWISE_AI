import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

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
    if (object instanceof THREE.Mesh) geometries.add(object.geometry);
    if (!(object instanceof THREE.Mesh) && !(object instanceof THREE.Sprite)) return;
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
    scene.background = new THREE.Color("#0d1b36");
    scene.fog = new THREE.Fog("#0d1b36", 9, 16);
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
}: {
  selectedEquipment: string;
  onSelectEquipment: (equipment: string) => void;
  resetKey?: number;
  showEquipment?: boolean;
  showStreams?: boolean;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const frameRef = useRef<number | null>(null);
  const renderRef = useRef<(() => void) | null>(null);
  const selectedRef = useRef(selectedEquipment);
  const selectEquipmentRef = useRef(onSelectEquipment);
  const resetRef = useRef<(() => void) | null>(null);
  const showEquipmentRef = useRef(showEquipment);
  const showStreamsRef = useRef(showStreams);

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
    const host = hostRef.current;
    if (!host) return;
    const sceneHost: HTMLDivElement = host;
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
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#0d1b36");
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
    camera.position.set(8, 5.5, 9);
    const controls = new OrbitControls(camera, canvas);
    resetRef.current = () => {
      camera.position.set(8, 5.5, 9);
      controls.target.set(0, 0, 0);
      controls.update();
    };
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    controls.enableDamping = !reducedMotion;
    controls.listenToKeyEvents(canvas);
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", "Interactive schematic carbon capture process. Select equipment with the pointer or equipment buttons.");
    canvas.tabIndex = 0;
    scene.add(new THREE.HemisphereLight("#d9e8ff", "#172443", 2.4));
    const key = new THREE.DirectionalLight("#73a3ff", 3.2);
    key.position.set(8, 10, 8);
    scene.add(key);

    function addBox(name: string, position: THREE.Vector3, color: string) {
      const group = new THREE.Group();
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(2.1, 2.8, 1.5),
        new THREE.MeshPhysicalMaterial({ color, roughness: 0.32, metalness: 0.12 }),
      );
      group.add(mesh);
      group.position.copy(position);
      scene.add(group);
      const label = createTextSprite(name === "Adsorber" ? "ADS" : name === "Regenerator" ? "DES" : "HX");
      if (label) {
        label.position.set(0, 2.1, 0);
        group.add(label);
      }
      mesh.userData.equipment = name;
      mesh.userData.parentGroup = group;
    }
    addBox("Adsorber", new THREE.Vector3(-4, 0, 0), "#315ee8");
    addBox("Regenerator", new THREE.Vector3(4, 0, 0), "#5a76bd");
    const exchanger = new THREE.Mesh(
      new THREE.CylinderGeometry(0.7, 0.7, 3.2, 24),
      new THREE.MeshPhysicalMaterial({ color: "#aebedc", roughness: 0.26 }),
    );
    exchanger.position.set(0, -3.2, 0);
    exchanger.rotation.z = Math.PI / 2;
    exchanger.userData.equipment = "Heat Exchanger";
    scene.add(exchanger);

    const streamGeometry = new THREE.TorusGeometry(3.4, 0.055, 8, 80, Math.PI);
    const stream = new THREE.Mesh(
      streamGeometry,
      new THREE.MeshBasicMaterial({ color: "#65c9ff", transparent: true, opacity: 0.82 }),
    );
    stream.rotation.z = Math.PI;
    stream.position.y = 1.1;
    stream.userData.streamLayer = true;
    scene.add(stream);

    const particles: THREE.Mesh[] = [];
    for (let i = 0; i < 14; i += 1) {
      const particle = new THREE.Mesh(
        new THREE.SphereGeometry(0.08, 12, 12),
        new THREE.MeshBasicMaterial({ color: i % 2 ? "#aebeff" : "#69d3ff" }),
      );
      particle.userData.offset = i / 14;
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

    function updateParticles(elapsed: number) {
      particles.forEach((particle) => {
        const t = (particle.userData.offset + elapsed * 0.06) % 1;
        particle.position.set(-7 + t * 14, 1.1 + Math.sin(t * Math.PI) * 1.6, 0);
      });
    }

    function render() {
      scene.traverse((object) => {
        if (object.userData.streamLayer) object.visible = showStreamsRef.current;
        if (object instanceof THREE.Mesh && object.userData.equipment) {
          object.visible = showEquipmentRef.current;
        }
        if (object instanceof THREE.Mesh && particles.includes(object)) {
          object.visible = showStreamsRef.current;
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
      const elapsed = clock.getElapsedTime();
      updateParticles(elapsed);
      controls.update();
      render();
      frameRef.current = requestAnimationFrame(animate);
    }
    const onControlsChange = () => {
      if (reducedMotion) render();
    };
    controls.addEventListener("change", onControlsChange);
    updateParticles(0);
    if (reducedMotion) render();
    else animate();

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
      disposeSceneResources(scene);
      activeRenderer.dispose();
      canvas.remove();
    };
  }, []);

  return <div className="process-scene" ref={hostRef} />;
}
