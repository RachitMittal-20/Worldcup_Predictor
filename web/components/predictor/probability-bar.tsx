"use client";

import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

interface ProbabilityBarProps {
  label: string;
  value: number; // 0..1
  color: string;
  delay?: number;
}

export function ProbabilityBar({ label, value, color, delay = 0 }: ProbabilityBarProps) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-baseline justify-between text-sm">
        <span className="text-neutral-300">{label}</span>
        <motion.span
          className="font-mono font-semibold text-neutral-100"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay, duration: 0.3 }}
        >
          {pct}%
        </motion.span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-neutral-800" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        <motion.div
          className={cn("h-full rounded-full", color)}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ delay, duration: 0.6, ease: "easeOut" }}
        />
      </div>
    </div>
  );
}
