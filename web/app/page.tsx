"use client";

import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Swords, ArrowLeftRight } from "lucide-react";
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

  return (
    <main className="flex flex-col gap-8">
      <header className="flex flex-col gap-2 pt-4">
        <div className="flex items-center gap-2">
          <Swords className="h-6 w-6 text-emerald-500" />
          <h1 className="text-2xl font-semibold text-neutral-50">World Cup Match Predictor</h1>
        </div>
        <p className="max-w-2xl text-sm text-neutral-400">
          A time-weighted Dixon-Coles goal model with Elo-based team strength, validated with strict
          walk-forward backtesting across 17 seasons.{" "}
          <a href="/model" className="text-emerald-500 underline underline-offset-2 hover:text-emerald-400">
            How it works
          </a>{" "}
          &middot;{" "}
          <a href="/validation" className="text-emerald-500 underline underline-offset-2 hover:text-emerald-400">
            Validation results
          </a>
        </p>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>Simulate a match</CardTitle>
          <CardDescription>Pick two teams and simulate 10,000 matches using the fitted model.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-6">
          {teamsError && (
            <div className="rounded-md border border-red-900 bg-red-950/40 px-4 py-3 text-sm text-red-300">
              Couldn&apos;t load teams: {teamsError}. Confirm the API is running and{" "}
              <code className="rounded bg-neutral-800 px-1">NEXT_PUBLIC_API_URL</code> is set correctly.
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
              <Button variant="ghost" size="sm" onClick={swapTeams} aria-label="Swap teams" className="mb-0.5 justify-self-center">
                <ArrowLeftRight className="h-4 w-4" />
              </Button>
              <TeamCombobox teams={teams} value={awayTeam} onChange={setAwayTeam} excludeTeam={homeTeam} label="Away team" placeholder="Select away team" />
            </div>
          )}

          <label className="flex items-center gap-2 text-sm text-neutral-300">
            <input
              type="checkbox"
              checked={neutral}
              onChange={(e) => setNeutral(e.target.checked)}
              className="h-4 w-4 rounded border-neutral-700 bg-neutral-900 text-emerald-600 focus:ring-emerald-500"
            />
            Neutral venue (no home advantage applied)
          </label>

          <Button onClick={handlePredict} disabled={!homeTeam || !awayTeam || predicting} className="w-full sm:w-auto">
            {predicting ? "Simulating 10,000 matches..." : "Simulate match"}
          </Button>

          {predictError && (
            <div className="rounded-md border border-red-900 bg-red-950/40 px-4 py-3 text-sm text-red-300">
              {predictError}
            </div>
          )}
        </CardContent>
      </Card>

      <AnimatePresence>
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.4 }}
            className="grid grid-cols-1 gap-6 lg:grid-cols-2"
          >
            <Card>
              <CardHeader>
                <CardTitle>
                  {result.home_team} vs {result.away_team}
                </CardTitle>
                <CardDescription>
                  {result.neutral ? "Neutral venue" : `${result.home_team} at home`} &middot; {result.n_simulations.toLocaleString()} simulations
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-5">
                <ProbabilityBar label={`${result.home_team} win`} value={result.p_home} color="bg-emerald-500" delay={0} />
                <ProbabilityBar label="Draw" value={result.p_draw} color="bg-neutral-500" delay={0.1} />
                <ProbabilityBar label={`${result.away_team} win`} value={result.p_away} color="bg-sky-500" delay={0.2} />

                <div className="mt-2 grid grid-cols-2 gap-4 border-t border-neutral-800 pt-4 text-sm">
                  <div>
                    <div className="text-neutral-500">Expected goals</div>
                    <div className="font-mono text-neutral-100">
                      {result.expected_goals_home.toFixed(2)} - {result.expected_goals_away.toFixed(2)}
                    </div>
                  </div>
                  <div>
                    <div className="text-neutral-500">Elo rating</div>
                    <div className="font-mono text-neutral-100">
                      {Math.round(result.home_elo)} vs {Math.round(result.away_elo)}
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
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
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}
