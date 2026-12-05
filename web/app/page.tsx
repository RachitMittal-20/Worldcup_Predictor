"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { motion, AnimatePresence, type Variants } from "framer-motion";
import { ArrowLeftRight, Moon, RotateCw, Sparkles } from "lucide-react";

const TrophyScene = dynamic(() => import("@/components/three/trophy-scene").then((m) => m.TrophyScene), {
  ssr: false,
});

const heroContainer: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.12, delayChildren: 0.05 } },
};
const heroItem: Variants = {
  hidden: { opacity: 0, y: 14 },
  show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: "easeOut" } },
};
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { LoadingDots } from "@/components/ui/loading-dots";
import { TeamCombobox } from "@/components/ui/team-combobox";
import { ProbabilityBar } from "@/components/predictor/probability-bar";
import { ScorelineHeatmap } from "@/components/predictor/scoreline-heatmap";
import { api, ApiError, type PredictResponse } from "@/lib/api";
import { useTeams } from "@/lib/use-teams";

export default function Home() {
  // Team list, with retries while the free-tier API wakes up (see lib/use-teams.ts).
  const { teams, status: teamsStatus, error: teamsError, retry: retryTeams } = useTeams();

  const [homeTeam, setHomeTeam] = useState<string | null>(null);
  const [awayTeam, setAwayTeam] = useState<string | null>(null);
  const [neutral, setNeutral] = useState(false);
  const [swapCount, setSwapCount] = useState(0);
  const [spinTrigger, setSpinTrigger] = useState(0);

  const [result, setResult] = useState<PredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  async function handlePredict() {
    if (!homeTeam || !awayTeam) return;
    setPredicting(true);
    setPredictError(null);
    setSpinTrigger((n) => n + 1);
    try {
      const res = await api.predict({ home_team: homeTeam, away_team: awayTeam, neutral, n_simulations: 10000 });
      setResult(res);
    } catch (e) {
      setPredictError(
        e instanceof ApiError && e.unreachable
          ? "The prediction server didn't respond. It may still be waking up. Please try again in a few seconds."
          : e instanceof ApiError
          ? e.message
          : "Prediction failed. Please try again."
      );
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
        variants={heroContainer}
        initial="hidden"
        animate="show"
        className="relative flex flex-col items-center gap-4 py-6 text-center"
      >
        <div className="pointer-events-none absolute inset-x-0 -top-28 h-[34rem] sm:-top-36 sm:h-[42rem]">
          <TrophyScene spinTrigger={spinTrigger} />
        </div>
        <motion.div variants={heroItem} className="relative z-10">
          <Badge className="gap-1.5 border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-emerald-400">
            <motion.span
              animate={{ rotate: [0, 15, -10, 0] }}
              transition={{ duration: 2.4, repeat: Infinity, repeatDelay: 1.6, ease: "easeInOut" }}
            >
              <Sparkles className="h-3 w-3" />
            </motion.span>
            Time-weighted Dixon-Coles &middot; Elo strength ratings
          </Badge>
        </motion.div>
        <motion.h1 variants={heroItem} className="relative z-10 max-w-2xl text-4xl font-semibold tracking-tight text-neutral-50 sm:text-5xl">
          Who wins the{" "}
          <span className="hero-gradient-text bg-gradient-to-r from-emerald-400 via-sky-400 to-emerald-400 bg-clip-text text-transparent">
            match?
          </span>
        </motion.h1>
        <motion.p variants={heroItem} className="relative z-10 max-w-lg text-balance text-sm text-neutral-400 sm:text-base">
          Pick two national teams and simulate 10,000 matches with a model validated across 17 seasons
          of strict walk-forward backtesting &mdash; not just a backtest, an honest one.
        </motion.p>
      </motion.header>

      <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay: 0.35, ease: "easeOut" }}>
      <Card>
        <CardHeader>
          <CardTitle>Simulate a match</CardTitle>
          <CardDescription>Pick two teams and simulate 10,000 matches using the fitted model.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-6">
          {/* Free hosting sleeps when idle: explain the wait instead of showing silent placeholders. */}
          {teamsStatus === "waking" && (
            <div role="status" className="flex items-start gap-3 rounded-lg border border-amber-900/40 bg-amber-950/20 px-4 py-3 text-sm text-amber-200">
              <Moon className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                The prediction server is waking up. It runs on free hosting that sleeps when nobody is using it, so
                the first visit can take up to a minute. Retrying automatically<LoadingDots className="ml-1 align-middle" />
              </span>
            </div>
          )}

          {teamsStatus === "error" && (
            <div role="alert" className="flex flex-col gap-3 rounded-lg border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300 sm:flex-row sm:items-center sm:justify-between">
              <span>Couldn&apos;t load the teams: {teamsError}.</span>
              <Button variant="outline" size="sm" onClick={retryTeams} className="w-fit gap-1.5">
                <RotateCw className="h-3.5 w-3.5" />
                Try again
              </Button>
            </div>
          )}

          {teamsStatus !== "ready" ? (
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
                onClick={() => {
                  setSwapCount((c) => c + 1);
                  swapTeams();
                }}
                aria-label="Swap teams"
                className="mb-0.5 justify-self-center rounded-full !p-0 h-9 w-9"
              >
                <motion.span animate={{ rotate: swapCount * 180 }} transition={{ duration: 0.35, ease: "easeInOut" }}>
                  <ArrowLeftRight className="h-4 w-4" />
                </motion.span>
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
            {predicting ? (
              <span className="flex items-center gap-2">
                Simulating 10,000 matches
                <LoadingDots />
              </span>
            ) : (
              "Simulate match"
            )}
          </Button>

          {predictError && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">
              {predictError}
            </div>
          )}
        </CardContent>
      </Card>
      </motion.div>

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
