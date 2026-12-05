/**
 * Typed client for the World Cup Predictor API.
 *
 * Types are hand-written to match api/app/schemas.py exactly, rather than
 * generated from the live OpenAPI schema -- generation requires the API to
 * be running and reachable at build time, which adds a fragile step for a
 * project this size. Keeping the two in sync manually is a deliberate
 * tradeoff; see README for the note on why.
 *
 * Every request has a timeout. The API runs on a free Render instance that
 * sleeps when idle, so a first request can hang while it wakes up; without a
 * timeout the page would wait forever with nothing to show the user.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Default per-request timeout. Long enough for a warm API, short enough to retry a sleeping one. */
export const DEFAULT_TIMEOUT_MS = 15_000;

export interface TeamOut {
  name: string;
  elo: number;
  matches_played: number;
}

export interface ScorelineProb {
  home_goals: number;
  away_goals: number;
  probability: number;
}

export interface PredictRequest {
  home_team: string;
  away_team: string;
  neutral: boolean;
  n_simulations?: number;
}

export interface PredictResponse {
  home_team: string;
  away_team: string;
  neutral: boolean;
  p_home: number;
  p_draw: number;
  p_away: number;
  expected_goals_home: number;
  expected_goals_away: number;
  top_scorelines: ScorelineProb[];
  home_elo: number;
  away_elo: number;
  model_version: string;
  n_simulations: number;
}

export interface PredictionLogEntry {
  id: string;
  home_team: string;
  away_team: string;
  neutral: boolean;
  p_home: number;
  p_draw: number;
  p_away: number;
  created_at: string;
  resolved_at: string | null;
  actual_outcome: string | null;
}

export interface ModelInfoResponse {
  version: string;
  train_cutoff: string;
  n_train_matches: number;
  n_teams: number;
  rho: number;
  home_advantage: number;
  backtest_log_loss: number | null;
  backtest_brier: number | null;
  backtest_accuracy: number | null;
}

/**
 * status is the HTTP status, or 0 when no response arrived at all
 * (timeout, network failure, or a CORS rejection -- the browser hides which).
 */
export class ApiError extends Error {
  constructor(public status: number, message: string, public timedOut = false) {
    super(message);
    this.name = "ApiError";
  }

  /** True when the server never answered -- the usual sign of a sleeping free-tier API. */
  get unreachable(): boolean {
    return this.status === 0;
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  // AbortController cancels the fetch when the timer fires.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch (e) {
    const timedOut = e instanceof DOMException && e.name === "AbortError";
    throw new ApiError(0, timedOut ? "The server took too long to respond" : "Could not reach the server", timedOut);
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, body.detail ?? `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; model_version: string | null; uptime_seconds: number }>("/health"),
  teams: (q?: string) => request<TeamOut[]>(`/teams${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  // 10,000 simulations are fast on a warm API, but allow extra time in case it just woke up.
  predict: (body: PredictRequest) =>
    request<PredictResponse>("/predict", { method: "POST", body: JSON.stringify(body) }, 30_000),
  recentPredictions: (limit = 50) => request<PredictionLogEntry[]>(`/predictions/recent?limit=${limit}`),
  modelInfo: () => request<ModelInfoResponse>("/model/info"),
};
