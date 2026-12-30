"use client";

import { useSyncExternalStore } from "react";

const QUERY = "(prefers-reduced-motion: reduce)";

// Tells React when the visitor changes the setting while the page is open.
function subscribe(onChange: () => void) {
  const mq = window.matchMedia(QUERY);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}

/**
 * True when the visitor has asked their system for less motion.
 * Used by ChartBackdrop and TrophyScene. The media query is an external
 * store, so React reads it directly instead of copying it into state inside
 * an effect. The server cannot know the setting and assumes false.
 */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(QUERY).matches,
    () => false,
  );
}
