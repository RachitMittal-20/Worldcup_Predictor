# World Cup Match Predictor

[![CI](https://github.com/RachitMittal-20/Worldcup_Predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/RachitMittal-20/Worldcup_Predictor/actions/workflows/ci.yml)
[![Live API](https://img.shields.io/badge/API-live-brightgreen)](https://worldcup-predictor-api-j4ti.onrender.com/health)
[![Frontend](https://img.shields.io/badge/App-live-brightgreen)](https://worldcup-predictor-rachit.vercel.app)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

A production-deployed machine learning system that predicts international football
match outcomes — win/draw/loss probabilities and full scoreline distributions —
using a time-weighted **Dixon-Coles** goal model layered on top of **Elo** team
strength ratings. Trained and backtested on **49,519 international matches**
spanning 1872–2026.

**[Try it live →](https://worldcup-predictor-rachit.vercel.app)**

---

## Why this exists

Most "ML portfolio projects" fit a model once, report a single accuracy number,
and stop. This one is built the way an ML engineering role actually expects:

- **Walk-forward backtesting, not a random train/test split.** Every evaluation
  strictly respects time — the model is only ever tested on matches that happened
  *after* everything it was trained on. An explicit assertion in the backtest loop
  (`assert train_date_max < test_date_min`) makes temporal leakage a hard failure,
  not a silent bug.
- **Baselines, not just a headline metric.** The Dixon-Coles model is compared
  against an Elo-only baseline and a zero-information base-rate baseline on every
  one of 17 evaluated seasons — so the reported lift is real and honestly earned,
  not an artifact of a favorable split.
- **A CI pipeline that gates on model quality, not just code style.** Every pull
  request re-runs the backtest and fails the build if log loss or Brier score
  regress beyond a tolerance — the same idea as a performance regression test,
  applied to a statistical model instead of a benchmark suite.
- **Deployed, not just demoed locally.** A live FastAPI backend on Render and a
  Next.js frontend on Vercel, talking to each other over a real production CORS
  and network boundary — the kind of thing that looks trivial until you've
  actually debugged a container that trains a model on first boot.

## What it does

Pick any two international teams, and the model returns:

- **Match outcome probabilities** — home win / draw / away win
- **A full scoreline probability distribution** (0-0, 1-0, 2-1, ...), not just
  the three-way outcome
- **Live Elo ratings** for both teams at the time of prediction
- **Model transparency pages** in the app itself — methodology, backtest
  results, and calibration curves, so the numbers below aren't just claims in
  a README, they're the same numbers the live app shows

## Model performance

Evaluated with strict walk-forward validation across 17 seasons (2010–2026,
15,929 matches): for each year, the model is trained only on matches strictly
before that year, then scored on that year alone.

| Model | Log loss (↓ better) |
|---|---|
| **Dixon-Coles (time-weighted, tau-corrected)** | **0.8898** |
| Dixon-Coles (independent Poisson, no tau) | 0.8900 |
| Elo-only (logistic on rating difference) | 0.9173 |
| Base-rate (zero team information) | 1.0524 |

That's a real, substantial improvement over a model with no team information
at all — this one is actually learning team strength, not memorizing that
home teams win more often. It beats both baselines in **every single one**
of the 17 evaluated years, not just on average.

**Calibration** is where this model earns its keep: when it says a team has a
75% chance to win, that team wins about 77% of the time across the dataset.
When it says 93%, the true rate is about 94%. Predicted probabilities are
honest probabilities, not just confident-sounding numbers.

| Predicted | Observed |
|---|---|
| 0.373 | 0.376 |
| 0.499 | 0.489 |
| 0.632 | 0.646 |
| 0.766 | 0.775 |
| 0.898 | 0.863 |
| 0.972 | 0.935 |

Full methodology, the complete calibration table, per-year breakdowns, and
honestly-reported limitations live in [`docs/MODEL.md`](docs/MODEL.md) — including
*why* Dixon-Coles beats plain independent Poisson (home/away goals correlate at
low scores; the tau correction fixes exactly that) and where the model is
weakest (small-sample nations, friendlies, no squad/injury data).

## Live deployment

| Service | URL | Stack |
|---|---|---|
| Frontend | [worldcup-predictor-rachit.vercel.app](https://worldcup-predictor-rachit.vercel.app) | Next.js 16, Vercel |
| API | [worldcup-predictor-api-j4ti.onrender.com](https://worldcup-predictor-api-j4ti.onrender.com/docs) | FastAPI, Render |

The API's interactive Swagger docs are live at `/docs` — try `/predict` or
`/teams` directly with no setup.

> Both run on free-tier infrastructure and may take 30-60s to wake up after
> a period of inactivity. That's a hosting-tier tradeoff, not a reflection of
> the app's actual response time once warm (predictions typically return in
> under 20ms).

## Architecture

```
┌─────────────────┐      HTTPS       ┌──────────────────┐      SQL      ┌──────────────┐
│  Next.js (Vercel)│ ───────────────▶ │  FastAPI (Render) │ ────────────▶ │  Postgres     │
│  React + Three.js│ ◀─────────────── │  + Dixon-Coles /   │ ◀──────────── │  (Render)     │
│  Framer Motion    │    JSON          │    Elo model core   │               │  predictions  │
└─────────────────┘                  └──────────────────┘               │  log, teams   │
                                              │                          └──────────────┘
                                              │ trains on boot from
                                              ▼
                                    49,519-match international
                                    football dataset (ml/data)
```

- **`ml/`** — the actual ML core: data ingestion, Elo engine, Dixon-Coles fitting
  (with an analytically-derived gradient, not finite differences — this alone cut
  training time from a 40s+ timeout to under 1 second), Monte Carlo match
  simulation, and the walk-forward backtest harness.
- **`api/`** — FastAPI service exposing `/predict`, `/teams`, `/model/info`,
  `/health`, and `/predictions/recent`, backed by Postgres via SQLAlchemy +
  Alembic migrations.
- **`web/`** — Next.js frontend: the prediction interface, plus `/model` and
  `/validation` pages that render the methodology and backtest results shown
  above directly from the same artifacts.

## Tech stack

**ML core:** Python, NumPy, SciPy (L-BFGS-B with an analytic gradient),
pandas, scikit-learn-style walk-forward evaluation

**Backend:** FastAPI, SQLAlchemy, Alembic, Postgres, structlog, slowapi
(rate limiting), Docker (multi-stage build)

**Frontend:** Next.js 16 (App Router, Turbopack), TypeScript, Tailwind CSS v4,
Framer Motion, Three.js / React Three Fiber (procedural 3D trophy scene),
Recharts

**Infra & CI:** GitHub Actions (lint, test, model-regression gate, migration
smoke test against a real Postgres service container), Render (API + DB),
Vercel (frontend)

## Running locally

```bash
git clone https://github.com/RachitMittal-20/Worldcup_Predictor.git
cd Worldcup_Predictor
docker compose up --build
```

This starts Postgres and the API together (`http://localhost:8000`); the
container trains a model artifact on first boot if none exists yet.

For the frontend:

```bash
cd web
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000` in `web/.env.local` to point
it at your local API.

### Running the ML pipeline directly

```bash
pip install -e ".[dev]"
python -m ml.pipeline.train --cutoff 2026-08-03 --output ml/artifacts
python -m ml.evaluation.backtest   # full walk-forward backtest
pytest                              # unit + API tests
```

## Deployment

**API (Render):** this repo includes a `render.yaml` Blueprint for the API
web service, built from the root `Dockerfile`. The model is trained during
the image build, so the artifact ships inside the image and a cold start
only has to start uvicorn on Render's injected `$PORT`.

The hosted demo logs predictions to a SQLite file rather than Postgres:
free Render Postgres instances expire after 30 days, and the API is built so
that a missing or broken database never stops it serving predictions (see
`api/tests/test_db_resilience.py`). Point `DATABASE_URL` at a durable
Postgres to keep the log; Alembic migrations run against it on boot.

**Frontend (Vercel):** import the repo, set the project root to `web/`, and
set `NEXT_PUBLIC_API_URL` to the deployed API's URL.

## CI

Every push runs (see [`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

- Ruff lint + format check
- Full pytest suite with coverage, including a Postgres service container for
  real migration smoke tests
- **A model regression gate** — re-runs a bounded walk-forward backtest and
  fails the build if log loss or Brier score regress beyond a 2% tolerance
  against a committed baseline. This is the check that makes this a real ML
  CI pipeline rather than just a code-style gate with a model attached.

## Limitations (reported honestly, not hidden)

- No squad, lineup, or injury data — a team missing its top scorer looks
  identical to a full-strength one.
- No player-level modeling at all; team strength is a single fitted scalar
  per side.
- Friendlies are noisy — low-stakes fixtures have highly variable effort and
  lineups that tier-weighting only partially compensates for.
- Small nations with few historical matches have poorly estimated ratings;
  treat predictions involving them with more caution than the headline
  metrics suggest.

Full detail in [`docs/MODEL.md`](docs/MODEL.md).

## License

MIT
