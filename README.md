# Warehouse Management System — API

Django REST Framework backend for the 5×5 automated warehouse management application.

## Supported Runtime
- **Python:** 3.12+ (tested with Python 3.12.3)

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Environment Variables
See `.env.example` for all supported variables:
- `SQLITE_PATH`: Path to the SQLite database file for local evaluation (defaults to `./db.sqlite3`).
- `DATABASE_URL`: PostgreSQL connection string for hosted deployment (overrides `SQLITE_PATH` when set).
- `DJANGO_SECRET_KEY`: Secret key for Django signing.
- `DJANGO_DEBUG`: `True` locally, `False` in production.
- `DJANGO_ALLOWED_HOSTS`: Comma-separated allowed hostnames (e.g. `127.0.0.1,localhost`).
- `CORS_ALLOWED_ORIGINS`: Comma-separated allowed UI origins (e.g. `http://127.0.0.1:5173`).
- `EVAL_ADMIN_USERNAME` / `EVAL_ADMIN_PASSWORD`
- `EVAL_AUDITOR_USERNAME` / `EVAL_AUDITOR_PASSWORD`
- `EVAL_TECHNICIAN_USERNAME` / `EVAL_TECHNICIAN_PASSWORD`

### Migrate, Seed, and Run

```bash
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000 --noreload
```

`seed_demo` is idempotent: it creates/updates the three demo accounts from `EVAL_*` environment variables, ensures all 25 grid locations (`A1`–`E5`), `SHUTTLE-01`, and 7-day historical snapshots exist, and seeds sample pallets only when the warehouse has no existing pallets or movement history.

### Readiness & Tests
- Unauthenticated readiness endpoint: `GET /health/`
- Run backend unit/API tests: `python manage.py test`

## Local vs. Hosted Differences
- **Database:** Local evaluation uses SQLite via `SQLITE_PATH`, while hosted production uses managed PostgreSQL via `DATABASE_URL` (`dj-database-url`) so state persists across container restarts.
- **Server:** Local evaluation uses Django's `runserver --noreload`; hosted deployment uses `gunicorn config.wsgi:application` with `whitenoise` for static assets.
