# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Execution scope

The standalone SDK and CLI support host Python 3.12+ with `.[sdk-dev]`. Keep their
imports independent of the application and preserve honest missing-data metrics.
The API, dashboard, databases and Prometheus remain Docker-first. Service defaults
continue to use Compose hostnames, and stack Make targets use `_docker-check`.
Public contributions are welcome; follow AGENTS.md and pyproject.toml.

## Build, lint, test (all run inside Docker)

```bash
make build              # build all images
make up / make down     # start / stop the prod stack
make dev-up / make dev-down  # start / stop the dev stack (hot reload)
make migrate            # alembic upgrade head inside the api container
make test               # pytest inside the api container
make test-unit          # tests/unit only
make test-integration   # tests/integration only
make lint               # ruff check
make format             # ruff format
make typecheck          # mypy
```

## Tech stack

- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic
- Frontend: Next.js 16 (App Router), React 19, TypeScript, Tailwind
- Data: PostgreSQL 16, Redis 7
- Observability: Prometheus, structured JSON logging
- Tooling: Docker Compose v2, pytest, ruff, mypy

## Layout

- `apps/api` — FastAPI app, routers, settings, DB wiring, middleware, metrics
- `apps/dashboard` — Next.js dashboard
- `apps/worker` — async worker service (scaffolding)
- `packages/` — shared libraries (`serving`, `benchmarks`, `scheduler`,
  `metrics`, `schemas`, `clients`)
- `configs/` — benchmark suites and model profiles (YAML)
- `infra/` — `docker-compose.yaml`, `docker-compose.dev.yaml`, Dockerfiles
  under `infra/docker/`, Prometheus config
- `alembic/` — DB migrations
- `tests/` — `unit/`, `integration/`, `eval/`
