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

## Sign up locally

The invite code is `local-invite`. The email code is printed in the terminal that runs the app.

Create a local admin with `uv run python -m scripts.seed_admin`. It uses the values in `.env`.

## Deploy

`render.yaml` describes the Render service. Migrations run each time the service starts.
Enter these in Render's dashboard, never in this repo:

| Setting | Value |
|---|---|
| `DATABASE_URL` | The Neon connection string. Use the direct one, without `-pooler` in its name: the app keeps its own small pool |
| `SECRET_KEY` | Render generates it. If it is missing, use at least 32 random characters |
| `INVITE_CODE` | At least 8 characters. Change it any time to stop new signups with the old one |
| `IMAGE_STORE`, `ID_STORE` and their keys | See [docs/storage-setup.md](docs/storage-setup.md) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Creates the admin account at the next start. At least 10 characters. Remove the password afterwards |
| `EMAIL_PROVIDER` and the email keys | See [docs/email-setup.md](docs/email-setup.md). Use `disabled` until email is ready |

## Code style

See [CONTRIBUTING.md](CONTRIBUTING.md).
