/**
 * Typed client for the World Cup Predictor API.
 *
 * Types are hand-written to match api/app/schemas.py exactly, rather than
 * generated from the live OpenAPI schema -- generation requires the API to
 * be running and reachable at build time, which adds a fragile step for a
 * project this size. Keeping the two in sync manually is a deliberate
 * tradeoff; see README for the note on why.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, body.detail ?? `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; model_version: string | null; uptime_seconds: number }>("/health"),
  teams: (q?: string) => request<TeamOut[]>(`/teams${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  predict: (body: PredictRequest) =>
    request<PredictResponse>("/predict", { method: "POST", body: JSON.stringify(body) }),
  recentPredictions: (limit = 50) => request<PredictionLogEntry[]>(`/predictions/recent?limit=${limit}`),
  modelInfo: () => request<ModelInfoResponse>("/model/info"),
};
