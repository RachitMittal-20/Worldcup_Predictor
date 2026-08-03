"use client";

import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ArrowLeftRight, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { TeamCombobox } from "@/components/ui/team-combobox";
import { ProbabilityBar } from "@/components/predictor/probability-bar";
import { ScorelineHeatmap } from "@/components/predictor/scoreline-heatmap";
import { api, ApiError, type TeamOut, type PredictResponse } from "@/lib/api";

export default function Home() {
  const [teams, setTeams] = useState<TeamOut[]>([]);
  const [teamsLoading, setTeamsLoading] = useState(true);
  const [teamsError, setTeamsError] = useState<string | null>(null);

  const [homeTeam, setHomeTeam] = useState<string | null>(null);
  const [awayTeam, setAwayTeam] = useState<string | null>(null);
  const [neutral, setNeutral] = useState(false);

  const [result, setResult] = useState<PredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  useEffect(() => {
    api
      .teams()
      .then((t) => setTeams(t.sort((a, b) => b.elo - a.elo)))
      .catch((e) => setTeamsError(e instanceof Error ? e.message : "Failed to load teams"))
      .finally(() => setTeamsLoading(false));
  }, []);

  async function handlePredict() {
    if (!homeTeam || !awayTeam) return;
    setPredicting(true);
    setPredictError(null);
    try {
      const res = await api.predict({ home_team: homeTeam, away_team: awayTeam, neutral, n_simulations: 10000 });
      setResult(res);
    } catch (e) {
      setPredictError(e instanceof ApiError ? e.message : "Prediction failed. Is the API running?");
      setResult(null);
    } finally {
      setPredicting(false);
    }
  }

  function swapTeams() {
    setHomeTeam(awayTeam);
    setAwayTeam(homeTeam);
    setResult(null);
  }

  const winner =
    result && (result.p_home > result.p_away && result.p_home > result.p_draw
      ? "home"
      : result.p_away > result.p_draw
      ? "away"
      : "draw");

  return (
    <main className="flex flex-col gap-10">
      <motion.header
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="flex flex-col items-center gap-4 py-6 text-center"
      >
        <Badge className="gap-1.5 border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-emerald-400">
          <Sparkles className="h-3 w-3" />
          Time-weighted Dixon-Coles &middot; Elo strength ratings
        </Badge>
        <h1 className="max-w-2xl text-4xl font-semibold tracking-tight text-neutral-50 sm:text-5xl">
          Who wins the{" "}
          <span className="bg-gradient-to-r from-emerald-400 to-sky-400 bg-clip-text text-transparent">
            match?
          </span>
        </h1>
        <p className="max-w-lg text-balance text-sm text-neutral-400 sm:text-base">
          Pick two national teams and simulate 10,000 matches with a model validated across 17 seasons
          of strict walk-forward backtesting &mdash; not just a backtest, an honest one.
        </p>
      </motion.header>

      <Card>
        <CardHeader>
          <CardTitle>Simulate a match</CardTitle>
          <CardDescription>Pick two teams and simulate 10,000 matches using the fitted model.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-6">
          {teamsError && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">
              Couldn&apos;t load teams: {teamsError}. Confirm the API is running and{" "}
              <code className="rounded bg-white/10 px-1">NEXT_PUBLIC_API_URL</code> is set correctly.
            </div>
          )}

          {teamsLoading ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : (
            <div className="grid grid-cols-1 items-end gap-4 sm:grid-cols-[1fr_auto_1fr]">
              <TeamCombobox teams={teams} value={homeTeam} onChange={setHomeTeam} excludeTeam={awayTeam} label="Home team" placeholder="Select home team" />
              <Button
                variant="outline"
                size="sm"
                onClick={swapTeams}
                aria-label="Swap teams"
                className="mb-0.5 justify-self-center rounded-full !p-0 h-9 w-9"
              >
                <ArrowLeftRight className="h-4 w-4" />
              </Button>
              <TeamCombobox teams={teams} value={awayTeam} onChange={setAwayTeam} excludeTeam={homeTeam} label="Away team" placeholder="Select away team" />
            </div>
          )}

          <label className="flex w-fit items-center gap-2 text-sm text-neutral-300">
            <input
              type="checkbox"
              checked={neutral}
              onChange={(e) => setNeutral(e.target.checked)}
              className="h-4 w-4 rounded border-neutral-700 bg-neutral-900 text-emerald-600 focus:ring-emerald-500"
            />
            Neutral venue (no home advantage applied)
          </label>

          <Button onClick={handlePredict} disabled={!homeTeam || !awayTeam || predicting} size="lg" className="w-full sm:w-auto">
            {predicting ? "Simulating 10,000 matches..." : "Simulate match"}
          </Button>

          {predictError && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">
              {predictError}
            </div>
          )}
        </CardContent>
      </Card>

      <AnimatePresence>
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
            className="flex flex-col gap-6"
          >
            <div className="flex items-center justify-center gap-4 sm:gap-8">
              <TeamResultHeading name={result.home_team} elo={result.home_elo} highlighted={winner === "home"} align="right" />
              <div className="flex flex-col items-center gap-1 text-neutral-600">
                <span className="font-mono text-xs">
                  {result.expected_goals_home.toFixed(1)} &ndash; {result.expected_goals_away.toFixed(1)}
                </span>
                <span className="text-[10px] uppercase tracking-widest text-neutral-700">xG</span>
              </div>
              <TeamResultHeading name={result.away_team} elo={result.away_elo} highlighted={winner === "away"} align="left" />
            </div>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Outcome probabilities</CardTitle>
                  <CardDescription>
                    {result.neutral ? "Neutral venue" : `${result.home_team} at home`} &middot; {result.n_simulations.toLocaleString()} simulations
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-5">
                  <ProbabilityBar label={`${result.home_team} win`} value={result.p_home} color="bg-gradient-to-r from-emerald-500 to-emerald-400" delay={0} />
                  <ProbabilityBar label="Draw" value={result.p_draw} color="bg-gradient-to-r from-neutral-500 to-neutral-400" delay={0.1} />
                  <ProbabilityBar label={`${result.away_team} win`} value={result.p_away} color="bg-gradient-to-r from-sky-500 to-sky-400" delay={0.2} />

                  <div className="mt-2 flex flex-wrap gap-2 border-t border-white/[0.06] pt-4">
                    {result.top_scorelines.slice(0, 5).map((s) => (
                      <Badge key={`${s.home_goals}-${s.away_goals}`} variant="outline">
                        {s.home_goals}-{s.away_goals} &middot; {(s.probability * 100).toFixed(1)}%
                      </Badge>
                    ))}
                  </div>

                  <Badge variant="muted" className="w-fit font-mono text-[10px]">
                    model {result.model_version}
                  </Badge>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Scoreline probabilities</CardTitle>
                  <CardDescription>Home goals (rows) vs away goals (columns)</CardDescription>
                </CardHeader>
                <CardContent>
                  <ScorelineHeatmap scorelines={result.top_scorelines} homeTeam={result.home_team} awayTeam={result.away_team} />
                </CardContent>
              </Card>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}

function TeamResultHeading({
  name,
  elo,
  highlighted,
  align,
}: {
  name: string;
  elo: number;
  highlighted: boolean;
  align: "left" | "right";
}) {
  return (
    <div className={`flex flex-1 flex-col ${align === "right" ? "items-end text-right" : "items-start text-left"}`}>
      <span className={`text-xl font-semibold tracking-tight sm:text-2xl ${highlighted ? "text-emerald-400" : "text-neutral-200"}`}>
        {name}
      </span>
      <span className="font-mono text-xs text-neutral-500">{Math.round(elo)} Elo</span>
    </div>
  );
}
