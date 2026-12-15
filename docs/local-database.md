# Local SQLite database

The app uses SQLite by default and stores its database at `data/word_path.db`. No database server is needed. `DATABASE_URL` can override this location; the example `.env` configuration uses the same local SQLite file.

## Create or upgrade the schema

Run migrations from the project root before starting the app:

```powershell
python -m alembic upgrade head
```

Alembic creates the schema for a new database and applies pending migrations to an existing versioned database. The app does not create or alter tables at startup.

For a database created by an older version of the app that has data but no Alembic revision, stop the app and make a backup first. Only use this baseline for a database that already has the current project tables, including `symbols.owner_user_id` with its user foreign key and the `user_symbols` primary key `(symbol_id, user_id)`. If the schema differs, do not stamp it; inspect and migrate that schema separately.

For a matching database, mark it at the baseline and apply later migrations:

```powershell
python -m alembic stamp 4663730c482f
python -m alembic upgrade head
```

Do not stamp a fresh database. Stamping records a revision without applying the baseline's table-creation operations.

## Populate the shared symbol catalog

Schema migrations do not download or seed catalog symbols. To populate the catalog and its image files, run the seed ingestion script from the project root:

```powershell
python scripts/ingest_seed_symbols.py
```

## Remove the local database

Stop the app, then delete `data/word_path.db` to remove local learner and session data. This permanently deletes that database's data.
