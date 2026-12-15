# Word Path

Word Path is a web application for AAC (augmentative and alternative communication) practice. Learners can build a symbol vocabulary and practice communication through AI-generated sessions. The app includes a browser-based learner interface served by FastAPI.

## Features

- Learner profiles with communication goals, preferred practice format, and saved locations.
- Personal vocabulary boards using shared catalog symbols and learner-owned custom symbols.
- Practice sessions with choice or sentence-building responses.
- Session summaries and generated review narratives.
- SQLite by default, with Alembic migrations for database schema changes.

## Requirements

- Python 3.11 or newer.
- An OpenAI API key and an API model available to your account for generating practice sessions. The app can start without AI credentials, but it cannot generate sessions or AI reviews.

## Setup on Windows

Run these commands from the project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY` and `OPENAI_MODEL` to values available to your API account. Keep `.env` private and do not commit it.

The app uses `sqlite:///./data/word_path.db` by default. You can set `DATABASE_URL` in `.env` to use a different database. See [docs/local-database.md](docs/local-database.md) for migration and database details.

## Prepare the database

From the project directory, create or upgrade the database schema:

```powershell
python -m alembic upgrade head
```

To populate the shared symbol catalog and its image files, run the optional ingestion script:

```powershell
python scripts/ingest_seed_symbols.py
```

The migration creates the schema; the ingestion script adds the catalog data. See [docs/local-database.md](docs/local-database.md) before applying migrations to an existing unversioned database.

## Run the application

```powershell
python -m uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in a browser. Uvicorn reloads the app when it detects code changes. If you change environment variables or install dependencies, restart the server.

## Run tests

```powershell
python -m pytest -p no:cacheprovider --basetemp .pytest-tmp-readme tests/
```

## Optional Langfuse tracing

Tracing is disabled by default. To enable it, set `LANGFUSE_TRACING_ENABLED=true` and configure the Langfuse keys and base URL in `.env`. Traces include prompts and model responses, which may contain learner profile information and vocabulary. Use synthetic profiles when developing or comparing models. More details are in [docs/ai-practice-sessions.md](docs/ai-practice-sessions.md).

## Project documentation

- [Run and use the learner interface](docs/learner-interface.md)
- [Database setup and migrations](docs/local-database.md)
- [AI practice sessions and session measures](docs/ai-practice-sessions.md)

