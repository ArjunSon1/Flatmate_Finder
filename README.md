# Flatmate Finder

A web app for finding rooms and compatible flatmates in Jaipur and Delhi.

Python 3.12, FastAPI, PostgreSQL, SQLAlchemy and Jinja2.

## Run it locally

To only use the app, open the live site. Follow these steps to change the code.

### 1. Install the tools

**Windows** (in PowerShell):

```
winget install Git.Git
winget install astral-sh.uv
winget install Docker.DockerDesktop
```

Restart the laptop, then open Docker Desktop and wait until it says it is running.

**Mac:** install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Docker Desktop](https://www.docker.com/products/docker-desktop/), or use PostgreSQL
[without Docker](#without-docker-mac).

uv installs the right Python version for you.

### 2. Get the code and the settings

```
git clone https://github.com/ArjunSon1/Flatmate_Finder.git
cd Flatmate_Finder
```

Copy the settings file. The values in it work as they are.

- Windows: `Copy-Item .env.example .env`
- Mac: `cp .env.example .env`

### 3. Prepare the database (first time only)

```
uv sync
docker compose up -d --wait
uv run alembic upgrade head
uv run python -m scripts.seed_locations
uv run python -m scripts.seed_admin
uv run python -m scripts.seed_demo
```

The last two are optional. They add an admin and [demo members](#demo-data), whose logins come from
`.env`.

### 4. Start the app

```
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop.

### Every day after that

Open Docker Desktop, then run:

```
git pull
uv sync
docker compose up -d --wait
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Your local database is separate from the live site. Accounts from one do not exist in the other.

### If something fails

| Problem | Fix |
|---|---|
| `uv` or `git` is not recognized | Close PowerShell and open it again |
| Docker cannot connect, or the daemon is not running | Open Docker Desktop and wait until it is running |
| Port 5432 is already in use | Another PostgreSQL is running. Stop it, on Windows in the Services app |
| Port 8000 is already in use | Add `--port 8001` to the last command and open that port instead |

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

Signups are limited to 5 an hour for each visitor and 20 for the whole site. An account whose
email is not verified within a day gives way to a new signup with the same email or phone.

The local admin logs in with `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`.

## Deploy

`render.yaml` describes the Render service. Migrations run each time the service starts.
Enter these in Render's dashboard, never in this repo:

| Setting | Value |
|---|---|
| `DATABASE_URL` | The Neon connection string. Use the direct one, without `-pooler` in its name: the app keeps its own small pool |
| `SECRET_KEY` | Render generates it. If it is missing, use at least 32 random characters |
| `INVITE_CODE` | At least 8 characters. Change it any time to stop new signups with the old one |
| `IMAGE_STORE`, `ID_STORE` and their keys | See [docs/storage-setup.md](docs/storage-setup.md) |
| `CONTACT_EMAIL` | Shown in the footer for people to write to. Leave empty to show none |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Creates the admin account at the next start. At least 8 characters. Remove the password afterwards |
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
