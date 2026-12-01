# Warehouse Management System — API

Django REST Framework backend for the 5×5 automated warehouse management application.

## Supported Runtime
- **Python:** `3.12+` (tested with Python `3.12.3`)

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Environment Variables
See `.env.example` for all supported variables (never commit `.env` or `.env.local`):
- `SQLITE_PATH`: Path to the SQLite database file for local evaluation (defaults to `./db.sqlite3`).
- `DATABASE_URL`: PostgreSQL connection string for hosted deployment (overrides `SQLITE_PATH` when set).
- `DJANGO_SECRET_KEY`: Secret key for Django cryptographic signing.
- `DJANGO_DEBUG`: `True` locally, `False` in production.
- `DJANGO_ALLOWED_HOSTS`: Comma-separated allowed hostnames (e.g. `127.0.0.1,localhost`).
- `CORS_ALLOWED_ORIGINS`: Comma-separated allowed UI origins (e.g. `http://127.0.0.1:5173`).
- `EVAL_ADMIN_USERNAME`, `EVAL_ADMIN_PASSWORD`
- `EVAL_AUDITOR_USERNAME`, `EVAL_AUDITOR_PASSWORD`
- `EVAL_TECHNICIAN_USERNAME`, `EVAL_TECHNICIAN_PASSWORD`

### Migrate, Seed, and Run

```bash
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000 --noreload
```

`seed_demo` is **idempotent**:
- Creates or updates the three demo users from `EVAL_*` environment variables without duplicating accounts.
- Ensures all 25 grid locations (`A1`–`E5`, with `A1` as transfer point) and `SHUTTLE-01` exist.
- Seeds 6 initial sample pallets **only** when `Pallet` and `MovementLog` are empty, so existing stock is never overwritten on re-runs.
- Seeds 6 prior days of `DailyOccupancySnapshot` and syncs today's snapshot to live occupancy.

### Evaluation Configuration (`evaluation.json`)
`evaluation.json` configures `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` (`{ui_url}`), `setup_commands` (`["python manage.py seed_demo"]`), and unauthenticated `ready_path` (`"/health/"`).

### Readiness & API Tests
- Readiness endpoint: `GET /health/` (unauthenticated, returns `200 {"status": "ok"}`)
- Run backend unit/API tests:
  ```bash
  python manage.py test
  ```
  (5 tests covering `/health/`, idempotent `seed_demo`, load/unload + `A1`/duplicate guards, RBAC enforcement, and admin user management — all passing.)

## Local vs. Hosted Differences
- **Database:** Local evaluation uses SQLite via `SQLITE_PATH`, whereas hosted production on Render uses managed **Neon PostgreSQL** via `DATABASE_URL` (`dj-database-url` + `psycopg`) so data persists across container restarts.
- **WSGI Server & Static Files:** Local evaluation uses Django's `runserver --noreload`; hosted production uses `gunicorn config.wsgi:application` with `whitenoise` via `build.sh` / `render.yaml`.
