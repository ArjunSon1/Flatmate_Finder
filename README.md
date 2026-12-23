# Flatmate Finder

A web app for finding rooms and compatible flatmates in Jaipur and Delhi.

Python 3.12, FastAPI, PostgreSQL, SQLAlchemy, Jinja2 and HTMX.

## Run it locally

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Docker Desktop](https://www.docker.com/products/docker-desktop/).

1. Copy the settings file.
   - Mac: `cp .env.example .env`
   - Windows PowerShell: `Copy-Item .env.example .env`
2. Run these on either system:

```
uv sync
docker compose up -d --wait
uv run alembic upgrade head
uv run python -m scripts.seed_locations
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000.

## Checks

One command runs formatting, lint, types and tests. CI runs the same one.

```
uv run python -m scripts.check
```

Tests drop and recreate a separate database called `flatmate_test`. Your local data is safe.

## Deploy

`render.yaml` describes the Render service. Set `DATABASE_URL` in Render's dashboard, never in
this repo. Migrations run each time the service starts.

## Code style

See [CONTRIBUTING.md](CONTRIBUTING.md).
