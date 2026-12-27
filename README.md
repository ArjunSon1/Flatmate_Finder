# Flatmate Finder

A web app for finding rooms and compatible flatmates in Jaipur and Delhi.

Python 3.12, FastAPI, PostgreSQL, SQLAlchemy and Jinja2.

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

### Without Docker (Mac)

Use PostgreSQL from Homebrew instead of the `docker compose` line:

```
brew install postgresql@17
brew services start postgresql@17
psql -d postgres -c "create role flatmate login createdb password 'flatmate'"
psql -d postgres -c "create database flatmate owner flatmate"
```

### Demo data

`uv run python -m scripts.seed_demo` adds three seekers (`sana`, `rohan`, `priya`) and three listers
with a room each (`meera`, `kabir`, `arnav`), all `@example.com`. They share `DEMO_PASSWORD`.

To add them to the live site, set `DEMO_PASSWORD` in Render. Everyone can see them, so before real
members join, remove that setting and run this in Neon's SQL editor to hide them and their rooms:
`UPDATE users SET is_active = false WHERE email LIKE '%@example.com';`

## Checks

One command runs formatting, lint, types and tests. CI runs the same one.

```
uv run python -m scripts.check
```

Three journeys run in a real browser:

```
uv run playwright install chromium-headless-shell
uv run pytest -m browser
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

### Change the invite code

Change `INVITE_CODE` on the service's Environment page in Render and save. The service restarts,
and the old code stops working. Existing members are not affected.

### Good to know

- The free plans sleep. The first visit after a break takes about a minute, so open the site two
  minutes before a demo.
- Render does not ask for settings that were added to `render.yaml` later. Add those by hand.
- To shut off an account, run this in Neon's SQL editor:
  `UPDATE users SET is_active = false WHERE email = 'name@example.com';`

## Code style

See [CONTRIBUTING.md](CONTRIBUTING.md).
