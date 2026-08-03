import fs from "node:fs";
import path from "node:path";
import Image from "next/image";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";

export const metadata = { title: "Validation — World Cup Match Predictor" };

interface YearResult {
  year: number;
  n_matches: number;
  dc_log_loss: number;
  dc_brier: number;
  dc_accuracy: number;
  dc_no_tau_log_loss: number;
  elo_only_log_loss: number;
  base_rate_log_loss: number;
}

interface BacktestData {
  year_results: Record<string, YearResult>;
  overall: {
    n_matches: number;
    dc_log_loss: number;
    dc_brier: number;
    dc_accuracy: number;
    calibration: { bin_low: number; bin_high: number; n: number; mean_predicted: number; observed_accuracy: number }[];
  };
}

function loadBacktest(): BacktestData {
  const filePath = path.join(process.cwd(), "data", "backtest.json");
  return JSON.parse(fs.readFileSync(filePath, "utf-8"));
}

function avg(values: number[]): number {
  return values.reduce((a, b) => a + b, 0) / values.length;
}

export default function ValidationPage() {
  const data = loadBacktest();
  const years = Object.values(data.year_results).sort((a, b) => a.year - b.year);

  const dcAvg = avg(years.map((y) => y.dc_log_loss));
  const noTauAvg = avg(years.map((y) => y.dc_no_tau_log_loss));
  const eloAvg = avg(years.map((y) => y.elo_only_log_loss));
  const baseAvg = avg(years.map((y) => y.base_rate_log_loss));

  return (
    <main className="flex flex-col gap-10 pb-16">
      <header className="flex flex-col gap-2 pt-4">
        <Link href="/" className="text-sm text-emerald-500 hover:text-emerald-400">
          &larr; Back to predictor
        </Link>
        <h1 className="text-2xl font-semibold text-neutral-50">Validation</h1>
        <p className="max-w-2xl text-sm text-neutral-400">
          Strict walk-forward backtest: for each year, the model is fit only on matches strictly
          before that year, then evaluated on that year&apos;s matches. {data.overall.n_matches.toLocaleString()} matches
          evaluated across {years.length} seasons ({years[0].year}&ndash;{years[years.length - 1].year}).
        </p>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>How to read this</CardTitle>
        </CardHeader>
        <CardContent className="text-sm leading-relaxed text-neutral-300">
          <p>
            <strong className="text-neutral-200">Log loss</strong> and{" "}
            <strong className="text-neutral-200">Brier score</strong> are proper scoring rules for
            probabilistic predictions &mdash; lower is better, and both reward calibrated confidence,
            not just picking the right side. A model that says &ldquo;60%&rdquo; and is right 60% of
            the time scores better than one that says &ldquo;95%&rdquo; and is right 60% of the time,
            even though both &ldquo;called it&rdquo; the same number of matches. Accuracy alone can&apos;t
            distinguish those two models; log loss can.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Results vs baselines</CardTitle>
          <CardDescription>Mean log loss across all {years.length} walk-forward years (lower is better)</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-neutral-800 text-left text-neutral-500">
                  <th className="py-2 pr-4 font-medium">Model</th>
                  <th className="py-2 pr-4 font-medium">Log loss</th>
                </tr>
              </thead>
              <tbody className="font-mono">
                <tr className="border-b border-neutral-900">
                  <td className="py-2 pr-4 text-emerald-400">Dixon-Coles (with tau correction)</td>
                  <td className="py-2 pr-4 font-semibold text-emerald-400">{dcAvg.toFixed(4)}</td>
                </tr>
                <tr className="border-b border-neutral-900 text-neutral-400">
                  <td className="py-2 pr-4">Dixon-Coles (independent Poisson, rho=0)</td>
                  <td className="py-2 pr-4">{noTauAvg.toFixed(4)}</td>
                </tr>
                <tr className="border-b border-neutral-900 text-neutral-400">
                  <td className="py-2 pr-4">Elo-only (logistic on rating difference)</td>
                  <td className="py-2 pr-4">{eloAvg.toFixed(4)}</td>
                </tr>
                <tr className="text-neutral-400">
                  <td className="py-2 pr-4">Base-rate (training-window outcome frequencies)</td>
                  <td className="py-2 pr-4">{baseAvg.toFixed(4)}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="mt-4 text-sm leading-relaxed text-neutral-400">
            Two honest findings: the model clearly beats both baselines &mdash; base-rate log loss of{" "}
            {baseAvg.toFixed(3)} reflects zero team information, versus {dcAvg.toFixed(3)} for the
            full model, a real and substantial improvement. But the tau correction&apos;s own
            contribution is small on this broad dataset ({dcAvg.toFixed(4)} vs {noTauAvg.toFixed(4)}) &mdash;
            a real but modest gain, reported honestly rather than oversold.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Calibration</CardTitle>
          <CardDescription>Predicted confidence vs observed accuracy, by bin</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="overflow-hidden rounded-lg border border-neutral-800">
            <Image src="/figures/calibration_curve.png" alt="Calibration curve" width={600} height={600} className="mx-auto w-full max-w-md" />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-neutral-800 text-left text-neutral-500">
                  <th className="py-2 pr-4 font-medium">Predicted</th>
                  <th className="py-2 pr-4 font-medium">Observed</th>
                  <th className="py-2 pr-4 font-medium">n</th>
                </tr>
              </thead>
              <tbody className="font-mono text-neutral-300">
                {data.overall.calibration.map((row) => (
                  <tr key={row.bin_low} className="border-b border-neutral-900">
                    <td className="py-1.5 pr-4">{row.mean_predicted.toFixed(3)}</td>
                    <td className="py-1.5 pr-4">{row.observed_accuracy.toFixed(3)}</td>
                    <td className="py-1.5 pr-4 text-neutral-500">{row.n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Log loss by year</CardTitle>
          <CardDescription>The model beats both baselines in every evaluated year, not just on average</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-hidden rounded-lg border border-neutral-800">
            <Image src="/figures/logloss_by_year.png" alt="Log loss by year" width={1200} height={600} className="w-full" />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Limitations</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-neutral-400">
            <li>
              <strong className="text-neutral-300">No squad or injury data.</strong> A team missing
              its top scorer looks identical to a full-strength team.
            </li>
            <li>
              <strong className="text-neutral-300">No player-level information at all.</strong> Team
              strength is a single fitted scalar per side.
            </li>
            <li>
              <strong className="text-neutral-300">Friendlies are noisy.</strong> Lineups and effort
              vary enormously in low-stakes fixtures.
            </li>
            <li>
              <strong className="text-neutral-300">Small/low-data nations are unstable.</strong> Few
              matches in the training window means a poorly estimated rating.
            </li>
          </ul>
        </CardContent>
      </Card>
    </main>
  );
}
