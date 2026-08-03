/**
 * Ambient animated background of two slowly-trending line charts (green
 * uptrend, red counter-trend), used behind the /model and /validation pages
 * to visually echo "this page is about evaluating a predictive model"
 * without competing with the glass content panels in front of it.
 *
 * Pure CSS + SVG, no JS animation loop -- cheaper than a canvas/WebGL
 * approach for something this decorative, and respects
 * prefers-reduced-motion globally via the stylesheet rule in globals.css.
 */
export function ChartBackdrop() {
  return (
    <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true">
      <div className="chart-line chart-line-green absolute inset-x-[-10%] bottom-[8%] h-[40%] opacity-[0.16] blur-[2px]">
        <svg viewBox="0 0 400 100" preserveAspectRatio="none" className="h-full w-full">
          <polyline
            points="0,90 20,85 40,88 60,70 80,75 100,55 120,60 140,40 160,45 180,30 200,35 220,20 240,25 260,12 280,18 300,8 320,14 340,5 360,10 380,2 400,6"
            fill="none"
            stroke="#34d399"
            strokeWidth="1.5"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      </div>

      <div className="chart-line chart-line-red absolute inset-x-[-10%] top-[6%] h-[36%] opacity-[0.12] blur-[2px]">
        <svg viewBox="0 0 400 100" preserveAspectRatio="none" className="h-full w-full">
          <polyline
            points="0,20 20,25 40,18 60,30 80,26 100,38 120,33 140,44 160,40 180,50 200,46 220,58 240,52 260,62 280,57 300,68 320,63 340,72 360,66 380,76 400,70"
            fill="none"
            stroke="#f87171"
            strokeWidth="1.5"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      </div>
    </div>
  );
}
