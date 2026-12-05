"use client";

/**
 * Loads the team list, riding out a cold start of the free-tier API.
 *
 * The API sleeps after ~15 idle minutes, and the first request after that can
 * take tens of seconds. Instead of showing empty pickers forever, this hook:
 *  - retries unreachable/timed-out/5xx requests a few times, with a short pause
 *  - switches to a "waking" status (so the page can explain the wait) once the
 *    first attempt fails or has been pending for a few seconds
 *  - gives up with an error after MAX_ATTEMPTS, and exposes retry() for a button
 * 4xx errors are not retried: those are real bugs, and retrying won't fix them.
 */

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type TeamOut } from "@/lib/api";

export type TeamsStatus = "loading" | "waking" | "ready" | "error";

const MAX_ATTEMPTS = 6; // 6 x 15 s timeout + pauses ~ 1.5-2 min worst case
const RETRY_PAUSE_MS = 3_000;
const WAKING_HINT_AFTER_MS = 4_000; // a warm API answers well before this

function isRetryable(e: unknown): boolean {
  if (!(e instanceof ApiError)) return true;
  return e.unreachable || e.status >= 500; // no answer, or a server-side error while starting
}

export function useTeams() {
  const [teams, setTeams] = useState<TeamOut[]>([]);
  const [status, setStatus] = useState<TeamsStatus>("loading");
  const [error, setError] = useState<string | null>(null);
  const [run, setRun] = useState(0); // bumping this restarts the loading loop

  useEffect(() => {
    // Local to this run, so a restarted run can never be confused with an old one still awaiting.
    let cancelled = false;

    // If nothing has come back after a few seconds, tell the user why.
    const hint = setTimeout(() => {
      if (!cancelled) setStatus((s) => (s === "loading" ? "waking" : s));
    }, WAKING_HINT_AFTER_MS);

    (async () => {
      for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        try {
          const t = await api.teams();
          if (cancelled) return;
          setTeams([...t].sort((a, b) => b.elo - a.elo)); // strongest teams first
          setStatus("ready");
          return;
        } catch (e) {
          if (cancelled) return;
          const last = attempt === MAX_ATTEMPTS || !isRetryable(e);
          if (last) {
            setError(e instanceof Error ? e.message : "Failed to load teams");
            setStatus("error");
            return;
          }
          setStatus("waking");
          await new Promise((r) => setTimeout(r, RETRY_PAUSE_MS));
        }
      }
    })();

    return () => {
      cancelled = true; // ignore results from an unmounted/restarted run
      clearTimeout(hint);
    };
  }, [run]);

  // Reset to "loading" here rather than inside the effect, then restart the loop.
  const retry = useCallback(() => {
    setStatus("loading");
    setError(null);
    setRun((n) => n + 1);
  }, []);

  return { teams, status, error, retry };
}
