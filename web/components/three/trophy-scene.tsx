"use client";

import { Suspense } from "react";
import { Canvas } from "@react-three/fiber";
import { useReducedMotion } from "@/lib/use-reduced-motion";
import { TrophyModel } from "./trophy-model";

interface TrophySceneProps {
  spinTrigger: number;
}

/**
 * Client-only 3D canvas. Rendered via next/dynamic with ssr:false at the
 * call site (app/page.tsx) since WebGL has no meaning during server
 * rendering / static generation.
 *
 * Respects prefers-reduced-motion by not mounting the animated Canvas at
 * all -- the hero still reads fine with just the gradient/grid backdrop
 * behind it, which is the accessible fallback rather than a broken empty
 * box.
 */
export function TrophyScene({ spinTrigger }: TrophySceneProps) {
  const reducedMotion = useReducedMotion();

  if (reducedMotion) return null;

  return (
    <div
      className="pointer-events-none absolute inset-0 z-0 flex items-center justify-center opacity-90"
      style={{ maskImage: "radial-gradient(ellipse 65% 75% at 50% 50%, black 55%, transparent 100%)" }}
      aria-hidden="true"
    >
      <Canvas
        camera={{ position: [0, 0.2, 4.4], fov: 42 }}
        dpr={[1, 1.75]}
        gl={{ alpha: true, antialias: true }}
      >
        <Suspense fallback={null}>
          <TrophyModel spinTrigger={spinTrigger} />
        </Suspense>
      </Canvas>
    </div>
  );
}
