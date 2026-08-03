"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import type { ScorelineProb } from "@/lib/api";

interface ScorelineHeatmapProps {
  scorelines: ScorelineProb[];
  homeTeam: string;
  awayTeam: string;
  maxGoals?: number;
}

/**
 * Renders a home-goals x away-goals probability grid. The API only returns
 * the top 5 scorelines (keeps the response small), so cells not in that set
 * are shown at zero -- this is a deliberate simplification documented in
 * the UI itself (see the caption) rather than silently misleading users
 * into thinking every cell is a precise probability.
 */
export function ScorelineHeatmap({ scorelines, homeTeam, awayTeam, maxGoals = 5 }: ScorelineHeatmapProps) {
  const [hovered, setHovered] = useState<{ h: number; a: number } | null>(null);
  const lookup = new Map(scorelines.map((s) => [`${s.home_goals}-${s.away_goals}`, s.probability]));
  const maxProb = Math.max(...scorelines.map((s) => s.probability), 0.01);

  const rows = Array.from({ length: maxGoals + 1 }, (_, i) => i);
  const cols = Array.from({ length: maxGoals + 1 }, (_, i) => i);

  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-1" style={{ gridTemplateColumns: `auto repeat(${cols.length}, minmax(2.5rem, 1fr))` }}>
        <div />
        {cols.map((c) => (
          <div key={c} className="text-center text-xs text-neutral-500">{c}</div>
        ))}
        {rows.map((r) => (
          <div key={r} className="contents">
            <div className="flex items-center text-xs text-neutral-500">{r}</div>
            {cols.map((c) => {
              const prob = lookup.get(`${r}-${c}`) ?? 0;
              const intensity = prob / maxProb;
              const isDraw = r === c;
              return (
                <motion.button
                  key={c}
                  type="button"
                  onMouseEnter={() => setHovered({ h: r, a: c })}
                  onMouseLeave={() => setHovered(null)}
                  initial={{ opacity: 0, scale: 0.8 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: (r * cols.length + c) * 0.01 }}
                  className="relative aspect-square rounded-sm border border-neutral-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                  style={{
                    backgroundColor: `rgba(16, 185, 129, ${0.08 + intensity * 0.75})`,
                    outline: isDraw ? "1px dashed rgba(163,163,163,0.4)" : undefined,
                  }}
                  aria-label={`${r}-${c}: ${(prob * 100).toFixed(1)}% probability`}
                />
              );
            })}
          </div>
        ))}
      </div>
      <div className="flex items-center justify-between text-xs text-neutral-500">
        <span>
          {homeTeam} goals (rows) vs {awayTeam} goals (columns)
        </span>
        {hovered && (
          <span className="font-mono text-neutral-300">
            {hovered.h}-{hovered.a}: {((lookup.get(`${hovered.h}-${hovered.a}`) ?? 0) * 100).toFixed(1)}%
          </span>
        )}
      </div>
      <p className="text-xs text-neutral-600">
        Showing the model&apos;s 5 most likely scorelines; other cells are not drawn to scale.
      </p>
    </div>
  );
}
