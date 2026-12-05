# Coding-Agent

AI-powered application discovery and development platform.

## Stack

- Python 3.12
- FastAPI
- PostgreSQL 16
- SQLAlchemy 2.x (async)
- Pydantic 2
- Alembic (database migrations; added in the next implementation milestone)

## Quick start

```bash
cd coding-agent/backend
cp .env.example .env
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
docker compose up -d postgres
uvicorn app.main:app --reload --app-dir backend
```

Open http://127.0.0.1:8000/docs and check http://127.0.0.1:8000/health.

Run the server from the repository root so `.env` is loaded correctly.

## Safety

The credentials in `.env.example` are local-development credentials only. Do not use them in production.
