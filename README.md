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

**API (Railway):**
1. Push this repo to GitHub (done).
2. In Railway, create a new project from the GitHub repo, add a Postgres
   plugin, and Railway will auto-detect `railway.json` / the `Dockerfile`.
3. Set the `DATABASE_URL` env var (Railway provides this automatically when
   you attach its Postgres plugin).
4. On first boot, `docker-entrypoint.sh` runs Alembic migrations, trains a
   model artifact if none exists, then starts `uvicorn`. Health check is
   `/health`.

**Frontend (Vercel):**
1. Import the repo into Vercel, set the root directory to `web/`.
2. Set `NEXT_PUBLIC_API_URL` to the Railway API's public URL.
3. Deploy.

**Local (Docker Compose):**
```
docker compose up --build
```
Starts Postgres + the API together; the API is reachable at
`http://localhost:8000`.
