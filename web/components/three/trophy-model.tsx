"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";

/**
 * Procedural World Cup-style trophy, built from primitive geometry rather
 * than an imported 3D asset (no model file to source/license). The cup is a
 * THREE.LatheGeometry -- a 2D silhouette revolved 360 degrees around the Y
 * axis, which is the standard technique for goblet/trophy/vase shapes and
 * avoids needing external model files entirely.
 */

const GOLD = "#e8c874";
const GOLD_DARK = "#a8822f";

function useTrophyGeometry() {
  return useMemo(() => {
    const profile = [
      new THREE.Vector2(0.0, 0.0),
      new THREE.Vector2(0.55, 0.0),
      new THREE.Vector2(0.6, 0.05),
      new THREE.Vector2(0.5, 0.12),
      new THREE.Vector2(0.22, 0.2),
      new THREE.Vector2(0.16, 0.55),
      new THREE.Vector2(0.16, 0.72),
      new THREE.Vector2(0.3, 0.86),
      new THREE.Vector2(0.55, 1.0),
      new THREE.Vector2(0.68, 1.22),
      new THREE.Vector2(0.6, 1.5),
      new THREE.Vector2(0.4, 1.62),
      new THREE.Vector2(0.0, 1.66),
    ];
    const cup = new THREE.LatheGeometry(profile, 48);
    cup.computeVertexNormals();
    return cup;
  }, []);
}

interface TrophyMeshProps {
  /** Increments each time a prediction is triggered. A change is detected
   * via a ref comparison (not the value itself) and kicks off a temporary
   * "celebration" spin -- faster rotation plus a scale pulse -- for about
   * 1.6 seconds before settling back to the ambient idle motion. */
  spinTrigger: number;
}

function TrophyMesh({ spinTrigger }: TrophyMeshProps) {
  const groupRef = useRef<THREE.Group>(null);
  const cupGeometry = useTrophyGeometry();
  const pointer = useRef({ x: 0, y: 0 });
  const boostEndTime = useRef(0);
  const lastTrigger = useRef(spinTrigger);
  const elapsed = useRef(0);

  useEffect(() => {
    if (spinTrigger !== lastTrigger.current) {
      lastTrigger.current = spinTrigger;
      boostEndTime.current = elapsed.current + 1.6;
    }
  }, [spinTrigger]);

  useFrame((state, delta) => {
    if (!groupRef.current) return;
    elapsed.current = state.clock.elapsedTime;

    const boosting = elapsed.current < boostEndTime.current;
    const timeLeft = boostEndTime.current - elapsed.current;
    const boostStrength = boosting ? Math.min(1, timeLeft / 0.5) : 0;

    const idleSpeed = 0.18;
    const boostSpeed = 5.5;
    groupRef.current.rotation.y += delta * (idleSpeed + boostStrength * boostSpeed);

    const bobAmount = boosting ? 0.03 : 0.08;
    groupRef.current.position.y = Math.sin(elapsed.current * 0.6) * bobAmount + boostStrength * 0.12;

    const targetScale = 1 + boostStrength * 0.15;
    const currentScale = groupRef.current.scale.x;
    const newScale = currentScale + (targetScale - currentScale) * 0.15;
    groupRef.current.scale.setScalar(newScale);

    pointer.current.x = state.pointer.x;
    pointer.current.y = state.pointer.y;
    const targetTiltX = boosting ? 0 : pointer.current.y * 0.12;
    const targetTiltZ = boosting ? 0 : -pointer.current.x * 0.12;
    groupRef.current.rotation.x += (targetTiltX - groupRef.current.rotation.x) * 0.05;
    groupRef.current.rotation.z += (targetTiltZ - groupRef.current.rotation.z) * 0.05;
  });

  const material = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: GOLD,
        metalness: 0.92,
        roughness: 0.22,
        emissive: new THREE.Color(GOLD_DARK),
        emissiveIntensity: 0.06,
      }),
    []
  );

  return (
    <group ref={groupRef} position={[0, 0, 0]} scale={1.3}>
      {/* Cup */}
      <mesh geometry={cupGeometry} material={material} position={[0, 0.55, 0]} />

      {/* Stem */}
      <mesh material={material} position={[0, -0.05, 0]}>
        <cylinderGeometry args={[0.08, 0.1, 0.5, 24]} />
      </mesh>

      {/* Base (two-tier pedestal) */}
      <mesh material={material} position={[0, -0.36, 0]}>
        <cylinderGeometry args={[0.32, 0.38, 0.16, 32]} />
      </mesh>
      <mesh material={material} position={[0, -0.48, 0]}>
        <cylinderGeometry args={[0.42, 0.46, 0.1, 32]} />
      </mesh>

      {/* Handles */}
      <mesh material={material} position={[0.62, 0.75, 0]} rotation={[0, 0, Math.PI / 2]}>
        <torusGeometry args={[0.22, 0.035, 16, 32, Math.PI]} />
      </mesh>
      <mesh material={material} position={[-0.62, 0.75, 0]} rotation={[0, Math.PI, -Math.PI / 2]}>
        <torusGeometry args={[0.22, 0.035, 16, 32, Math.PI]} />
      </mesh>
    </group>
  );
}

export function TrophyModel({ spinTrigger }: TrophyMeshProps) {
  return (
    <>
      <ambientLight intensity={0.35} />
      <directionalLight position={[3, 4, 2]} intensity={1.4} color="#fff4d6" />
      <directionalLight position={[-3, 1, -2]} intensity={0.5} color="#7dd3fc" />
      <pointLight position={[0, -1, 3]} intensity={0.4} color="#34d399" />
      <TrophyMesh spinTrigger={spinTrigger} />
    </>
  );
}
