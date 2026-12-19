# Backend

FastAPI backend and answering pipeline (design contract, Sections 3 to 6). Built so far: the app base (config, database, auth, API models, health), the Ingestion Script and the embeddings service. The answering pipeline and the other endpoints come next.

## Set up

Needs Python 3.12 or newer.

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env   # then fill in the values
```

## Run the API

```bash
.venv/bin/uvicorn app.main:app --factory --reload --port 8000
```

- http://localhost:8000/api/v1/health and `/api/v1/health/db`
- http://localhost:8000/docs for the OpenAPI pages

The API connects to Postgres and then switches to `service_role`, so it has the rights the contract gives the service role key: it bypasses RLS but cannot change `audit_log`. Staff writes go through `db.staff_transaction(actor_id)`. Sign-in tokens are checked against the project's JWKS (ES256). Guests send no token; a token that fails the checks gets 401.

`Dockerfile` builds the image for Render: `docker build -t faris-api backend`.

## Load the knowledge base

```bash
.venv/bin/python -m scripts.collect   # fetch every source in data/sources/sources.csv
.venv/bin/python -m scripts.ingest    # load data/ into the database, with embeddings
```

`ingest` can run again at any time. It updates rows in place and embeds a text again only when it has changed. See `data/README.md` for the files it reads.

## Tests

```bash
.venv/bin/pytest
```

The database tests (ingest, `db`, `/health/db`) need `TEST_DATABASE_URL`: a local database with the migrations in `supabase/migrations` applied and no data loaded yet. They use fake embeddings and roll back everything they write. Without it, they are skipped.

| Path | Contents |
|---|---|
| `app/main.py` | App factory, CORS, routers under `/api/v1` |
| `app/config.py` | Settings from the environment or `backend/.env` |
| `app/models/api.py` | Request and response shapes of contract Section 5 |
| `app/api/health.py` | `/health`, `/health/db` |
| `app/services/db.py` | Connection pool, `staff_transaction`, cached `settings` table |
| `app/services/auth.py` | Token checks and the `optional_user`, `require_student`, `require_staff`, `require_admin` dependencies |
| `app/services/embeddings.py` | BGE-M3 on DeepInfra, and a fake embedder for tests |
| `scripts/collect.py` | Fetches the sources and saves their text in `data/sources/pages/` |
| `scripts/chunking.py` | Splits a saved page into passages of up to 300 words under one heading |
| `scripts/ingest.py` | Loads terms, offices, facts, question forms, documents and passages |
