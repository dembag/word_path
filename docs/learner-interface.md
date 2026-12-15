# Run the learner interface locally

The learner interface is served by the FastAPI app; no separate frontend server or build step is needed.

## Start the app

From the project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` if you need to configure AI or tracing settings. The default database is SQLite at `data/word_path.db`; see [local-database.md](local-database.md) for database configuration and migration guidance. Set `OPENAI_API_KEY` and `OPENAI_MODEL` to enable question generation. The app can start without an OpenAI key, but it cannot create a new practice session.

Before starting the app, create or upgrade the database schema:

```powershell
python -m alembic upgrade head
```

## Optional Langfuse tracing

The app can send OpenAI model-call traces to Langfuse. To enable tracing, set `LANGFUSE_TRACING_ENABLED=true` in `.env` and configure your Langfuse public key, secret key, and project base URL. Keep real keys in `.env`; do not commit them or paste them into chat. Langfuse records the full prompts and model responses for question generation and session reviews, along with model, token usage, latency, and errors. Prompts include learner age bands and vocabulary, so use synthetic learner profiles while developing or comparing models. Tracing is off by default and remains off when Langfuse credentials are missing.

Start FastAPI:

```powershell
uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in Chrome. The first page lists profiles already in the database and has an **Add learner** button for creating a profile. The app does not change the database schema at startup. For a new database, run the optional seed ingestion script described in [local-database.md](local-database.md) to populate the shared symbol catalog; this does not create a learner profile or assign vocabulary automatically.

## Prepare a learner profile

To create a profile in the learner interface, choose **Add learner**, enter the learner's profile settings, and save. Open a learner and choose **Vocabulary** from setup or **Manage vocabulary** from profile settings to:

1. Browse the shared catalog or search by word, then choose a board section when adding a symbol.
2. Upload a custom PNG, JPEG, or WebP image with its word label; custom symbols are available only to that learner.
3. Drag symbols to reorder them or move them between Personal, Core, and General, and use **Remove** to take an assignment off the board.

The seed ingestion script can populate the symbol catalog and image files before assigning vocabulary. Run it from the project root with the database configured:

```powershell
python scripts/ingest_seed_symbols.py
```

## Use the interface

1. On the profile splash, select a learner.
2. Choose an enabled communication goal and start the practice session. The practice format is taken from the saved profile.
3. On each question, use **Hear again** to replay it. In choice mode, only the question's available symbols can be selected; other vocabulary remains visible but dimmed. Choice cues play at 10 and 20 seconds. In sentence mode, build a response from the vocabulary board and submit it.
4. Use **Next** to leave a question unanswered or advance after answering. On the final question, use **Finish** to complete the session and view the results, unanswered questions, and any generated review.
5. Return to profiles to select another learner. Profile settings are available before a session starts.

If question generation is unavailable, check that the app process can read the configured OpenAI key and model, then review the server log. The learner interface itself is served locally and can still be opened without a key.
