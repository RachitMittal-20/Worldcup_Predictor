"use client";

import { useEffect, useState } from "react";

/**
 * Ambient animated background of two slowly-trending line charts (green
 * uptrend, red counter-trend), used behind the /model and /validation pages
 * to visually echo "this page is about evaluating a predictive model"
 * without competing with the glass content panels in front of it.
 *
 * Each line has a small glowing dot that travels along its exact path via
 * SVG's animateMotion + mpath, like a chart's "current value" marker.
 *
 * This is a client component specifically so it can check
 * prefers-reduced-motion in JS: SMIL animations (animateMotion) are not
 * covered by the CSS `animation` shorthand, so the global reduced-motion
 * rule in globals.css can't pause them the way it pauses the drift/shimmer
 * keyframes elsewhere. When reduced motion is requested, the moving dots
 * are simply not rendered -- the static lines remain as a plain backdrop.
 */
export function ChartBackdrop() {
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  return (
    <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
      <div className="chart-line chart-line-green absolute inset-x-[-10%] bottom-[8%] h-[40%] opacity-[0.32] blur-[1.5px]">
        <svg viewBox="0 0 400 100" preserveAspectRatio="none" className="h-full w-full" overflow="visible">
          <path
            id="chart-path-green"
            d="M0,90 L20,85 L40,88 L60,70 L80,75 L100,55 L120,60 L140,40 L160,45 L180,30 L200,35 L220,20 L240,25 L260,12 L280,18 L300,8 L320,14 L340,5 L360,10 L380,2 L400,6"
            fill="none"
            stroke="#34d399"
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
          />
          {!reducedMotion && (
            <circle r="3.2" fill="#6ee7b7">
              <animateMotion dur="14s" repeatCount="indefinite" rotate="auto">
                <mpath href="#chart-path-green" />
              </animateMotion>
            </circle>
          )}
        </svg>
      </div>

      <div className="chart-line chart-line-red absolute inset-x-[-10%] top-[6%] h-[36%] opacity-[0.26] blur-[1.5px]">
        <svg viewBox="0 0 400 100" preserveAspectRatio="none" className="h-full w-full" overflow="visible">
          <path
            id="chart-path-red"
            d="M0,20 L20,25 L40,18 L60,30 L80,26 L100,38 L120,33 L140,44 L160,40 L180,50 L200,46 L220,58 L240,52 L260,62 L280,57 L300,68 L320,63 L340,72 L360,66 L380,76 L400,70"
            fill="none"
            stroke="#f87171"
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
          />
          {!reducedMotion && (
            <circle r="3.2" fill="#fca5a5">
              <animateMotion dur="17s" repeatCount="indefinite" rotate="auto">
                <mpath href="#chart-path-red" />
              </animateMotion>
            </circle>
          )}
        </svg>
      </div>
    </div>
  );
}
