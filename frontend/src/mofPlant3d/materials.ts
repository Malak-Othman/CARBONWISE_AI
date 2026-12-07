// Shared industrial PBR materials and stream color constants for Three.js scenes
import * as THREE from "three";

export const STREAM_COLORS = {
  flueGas: 0xf59e0b,     // Light gray / amber-orange
  co2Rich: 0xef4444,     // Red
  treatedGas: 0x3b82f6,  // Blue
  regenHeat: 0xf97316,   // Orange
  cooling: 0x06b6d4,     // Cyan
};

export const MODE_COLORS: Record<string, number> = {
  Adsorption: 0x22c55e,
  Regeneration: 0xef4444,
  Cooling: 0x06b6d4,
  Standby: 0x64748b,
};

export function createIndustrialMaterials() {
  return {
    steelDark: new THREE.MeshStandardMaterial({
      color: 0x334155,
      metalness: 0.78,
      roughness: 0.36,
    }),
    steelLight: new THREE.MeshStandardMaterial({
      color: 0x94a3b8,
      metalness: 0.85,
      roughness: 0.25,
    }),
    vesselBody: new THREE.MeshStandardMaterial({
      color: 0xcbd5e1,
      metalness: 0.82,
      roughness: 0.22,
    }),
    furnaceBrick: new THREE.MeshStandardMaterial({
      color: 0x475569,
      metalness: 0.35,
      roughness: 0.72,
    }),
    copperHeat: new THREE.MeshStandardMaterial({
      color: 0xd97706,
      metalness: 0.85,
      roughness: 0.28,
    }),
    concrete: new THREE.MeshStandardMaterial({
      color: 0x1e293b,
      metalness: 0.08,
      roughness: 0.9,
    }),
    glassShell: new THREE.MeshPhysicalMaterial({
      color: 0xe2e8f0,
      transparent: true,
      opacity: 0.22,
      roughness: 0.1,
      metalness: 0.05,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
    pipeFlue: new THREE.MeshStandardMaterial({
      color: 0x64748b,
      metalness: 0.7,
      roughness: 0.35,
    }),
    pipeCO2: new THREE.MeshStandardMaterial({
      color: 0x991b1b,
      metalness: 0.65,
      roughness: 0.35,
    }),
    pipeTreated: new THREE.MeshStandardMaterial({
      color: 0x1d4ed8,
      metalness: 0.65,
      roughness: 0.35,
    }),
    pipeCooling: new THREE.MeshStandardMaterial({
      color: 0x0e7490,
      metalness: 0.65,
      roughness: 0.35,
    }),
    valveAccent: new THREE.MeshStandardMaterial({
      color: 0xeab308,
      metalness: 0.5,
      roughness: 0.4,
    }),
  };
}
