import Image from "next/image";
import Link from "next/link";
import { ChartBackdrop } from "@/components/layout/chart-backdrop";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";

export const metadata = { title: "Model methodology — World Cup Match Predictor" };

export default function ModelPage() {
  return (
    <>
      <ChartBackdrop />
      <main className="glass-page relative z-10 flex flex-col gap-10 pb-16">
      <header className="flex flex-col gap-2 pt-4">
        <h1 className="text-2xl font-semibold text-neutral-50">How the model works</h1>
        <p className="max-w-2xl text-sm text-neutral-400">
          A time-weighted Dixon-Coles goal model with Elo-based team strength. This page walks
          through each modeling decision and why it was made.
        </p>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>1. Elo ratings</CardTitle>
          <CardDescription>Team strength as a single evolving number</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 text-sm leading-relaxed text-neutral-300">
          <p>
            Every team has an Elo rating that updates after each match: win against a
            stronger opponent and you gain more; lose to a weaker one and you lose more. Three
            refinements matter for international football specifically:
          </p>
          <ul className="list-disc space-y-1.5 pl-5 text-neutral-400">
            <li>
              <strong className="text-neutral-300">Tournament tier scaling</strong> &mdash; a World Cup
              match moves ratings ~2x as much as a friendly of the same margin, since friendlies are
              routinely played with weakened squads.
            </li>
            <li>
              <strong className="text-neutral-300">Margin-of-victory scaling</strong> &mdash; a 4-0 win
              moves ratings more than a 1-0 win, following the World Football Elo Ratings formula.
            </li>
            <li>
              <strong className="text-neutral-300">Home advantage</strong> &mdash; applied only at
              non-neutral venues, so a World Cup final at a neutral site is scored fairly.
            </li>
          </ul>
          <p>
            Critically, ratings are stored as a full time series per team, not just a final number.
            Predicting a 2015 match uses the rating as it stood in 2015 &mdash; never a team&apos;s
            current rating applied retroactively, which would leak future information into the past.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>2. Why Poisson for goals</CardTitle>
        </CardHeader>
        <CardContent className="text-sm leading-relaxed text-neutral-300">
          <p>
            Goals in a match are a counting process &mdash; discrete events accumulating over 90
            minutes at some underlying rate. The Poisson distribution is the standard model for
            exactly this: given an expected number of goals (&lambda;), it gives the probability of
            observing 0, 1, 2, 3... goals.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>3. Why independent Poisson isn&apos;t enough</CardTitle>
          <CardDescription>The empirical gap that motivates the correction below</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 text-sm leading-relaxed text-neutral-300">
          <p>
            Modeling home and away goals as two independent Poisson variables assumes what happens
            for one side tells you nothing about the other. In practice, low-scoring matches break
            this assumption: teams sitting on a slim lead play more conservatively, and mutual
            caution produces more 0-0 and 1-1 results than independence predicts.
          </p>
          <div className="overflow-hidden rounded-lg border border-neutral-800">
            <Image
              src="/figures/goals_vs_poisson.png"
              alt="Empirical vs Poisson-fitted goal distributions for home and away teams"
              width={1200}
              height={500}
              className="w-full"
            />
          </div>
          <p>
            On 49,519 international matches, the observed 0-0 rate is <strong className="text-neutral-200">8.02%</strong>,
            while an independent-Poisson model fit to the same goal means implies only{" "}
            <strong className="text-neutral-200">5.29%</strong> &mdash; a 2.7 percentage-point gap that
            a plain Poisson model cannot represent.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>4. The Dixon-Coles correction</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 text-sm leading-relaxed text-neutral-300">
          <p>
            Dixon &amp; Coles (1997) fix this with a small multiplicative correction, tau (&tau;),
            applied only to the four low-scoring cells &mdash; (0-0), (1-0), (0-1), (1-1) &mdash;
            governed by a single correlation parameter rho (&rho;):
          </p>
          <pre className="overflow-x-auto rounded-md bg-neutral-900 p-4 font-mono text-xs text-emerald-400">
{`tau(0,0) = 1 - lambda_home * lambda_away * rho
tau(0,1) = 1 + lambda_home * rho
tau(1,0) = 1 + lambda_away * rho
tau(1,1) = 1 - rho
tau(x,y) = 1                          for all other (x, y)`}
          </pre>
          <p>
            Everywhere else, the model is plain independent Poisson &mdash; the correction is
            deliberately minimal and localized to exactly where the data shows independence breaks
            down, rather than a general-purpose fudge factor.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>5. Monte Carlo simulation</CardTitle>
          <CardDescription>Why simulate when there&apos;s a closed-form answer?</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 text-sm leading-relaxed text-neutral-300">
          <p>
            For a single match, the Dixon-Coles model already gives an exact scoreline probability
            matrix &mdash; simulation is redundant there, and the app uses the analytic answer
            directly. Monte Carlo earns its place for two reasons instead:
          </p>
          <ul className="list-disc space-y-1.5 pl-5 text-neutral-400">
            <li>
              <strong className="text-neutral-300">Cross-validation</strong> &mdash; 10,000 simulated
              matches should reproduce the analytic win/draw/loss split; the test suite asserts this
              agreement directly as a correctness check.
            </li>
            <li>
              <strong className="text-neutral-300">Knockout progression</strong> &mdash; chaining
              extra time and penalty shootouts onto a drawn result has no simple closed form once
              matches are linked together path-dependently, which is where simulation is actually
              necessary rather than just convenient.
            </li>
          </ul>
        </CardContent>
      </Card>

      <div className="flex justify-center">
        <Link href="/validation" className="text-sm text-emerald-500 underline underline-offset-2 hover:text-emerald-400">
          See validation results &rarr;
        </Link>
      </div>
      </main>
    </>
  );
}
