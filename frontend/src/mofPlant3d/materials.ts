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
      color: 0x475569,
      metalness: 0.65,
      roughness: 0.38,
    }),
    steelLight: new THREE.MeshStandardMaterial({
      color: 0xaab6c4,
      metalness: 0.72,
      roughness: 0.28,
    }),
    vesselBody: new THREE.MeshPhysicalMaterial({
      color: 0xdce3e9,
      metalness: 0.45,
      roughness: 0.28,
    }),
    insulation: new THREE.MeshPhysicalMaterial({
      color: 0xf1f3ed,
      metalness: 0.08,
      roughness: 0.72,
    }),
    safetyYellow: new THREE.MeshStandardMaterial({
      color: 0xd9b53f,
      metalness: 0.16,
      roughness: 0.52,
    }),
    motorBlue: new THREE.MeshPhysicalMaterial({
      color: 0x315ee8,
      metalness: 0.28,
      roughness: 0.36,
    }),
    furnaceBrick: new THREE.MeshStandardMaterial({
      color: 0x5c6874,
      metalness: 0.38,
      roughness: 0.56,
    }),
    copperHeat: new THREE.MeshStandardMaterial({
      color: 0xd28a2e,
      metalness: 0.74,
      roughness: 0.3,
    }),
    plinth: new THREE.MeshStandardMaterial({
      color: 0x909aa2,
      metalness: 0.06,
      roughness: 0.86,
    }),
    concrete: new THREE.MeshStandardMaterial({
      color: 0xc2ccd6,
      metalness: 0.05,
      roughness: 0.88,
    }),
    glassShell: new THREE.MeshPhysicalMaterial({
      color: 0xe2e8f0,
      transparent: true,
      opacity: 0.26,
      roughness: 0.1,
      metalness: 0.08,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
    pipeFlue: new THREE.MeshStandardMaterial({
      color: 0x477faf,
      metalness: 0.58,
      roughness: 0.34,
    }),
    pipeCO2: new THREE.MeshStandardMaterial({
      color: 0x16856e,
      metalness: 0.55,
      roughness: 0.34,
    }),
    pipeTreated: new THREE.MeshStandardMaterial({
      color: 0x315ee8,
      metalness: 0.55,
      roughness: 0.34,
    }),
    pipeCooling: new THREE.MeshStandardMaterial({
      color: 0x0891b2,
      metalness: 0.55,
      roughness: 0.34,
    }),
    valveAccent: new THREE.MeshStandardMaterial({
      color: 0xeab308,
      metalness: 0.5,
      roughness: 0.4,
    }),
  };
}
