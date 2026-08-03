# World Cup Match Predictor

[![CI](https://github.com/RachitMittal-20/Worldcup_Predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/RachitMittal-20/Worldcup_Predictor/actions/workflows/ci.yml)

A time-weighted Dixon-Coles goal model with Elo-based team strength ratings, predicting
win/draw/loss probabilities and scoreline distributions for international football matches.

**Status:** In development. See commit history for build progress.

## Overview

_TODO: filled in once the model and API are built and validated._

## Architecture

_TODO: architecture diagram._

## Model

_TODO: model summary and results table._

## Running Locally

_TODO._

## Deployment

**API (Render):**
1. Push this repo to GitHub (done).
2. In Render, create a new Blueprint from the repo -- it auto-detects
   `render.yaml`, which provisions both the API web service (built from
   the root `Dockerfile`) and a Postgres database together.
3. `DATABASE_URL` is wired automatically from the blueprint (Render injects
   the Postgres connection string as an env var on the web service).
4. On first boot, `docker-entrypoint.sh` runs Alembic migrations, trains a
   model artifact if none exists, then starts `uvicorn` on Render's
   injected `$PORT`. Health check is `/health`.
5. Render's free-tier web services spin down after inactivity and take
   ~30-60s to wake on the next request -- expect a slow first request after
   idle periods.

**Frontend (Vercel):**
1. Import the repo into Vercel, set the root directory to `web/`.
2. Set `NEXT_PUBLIC_API_URL` to the Render API's public URL.
3. Deploy.

**Local (Docker Compose):**
```
docker compose up --build
```
Starts Postgres + the API together; the API is reachable at
`http://localhost:8000`.
