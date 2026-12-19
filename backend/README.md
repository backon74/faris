# Backend

FastAPI backend and answering pipeline (design contract, Sections 3 to 6). Built so far: the Ingestion Script and the embeddings service.

## Set up

Needs Python 3.12 or newer.

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env   # then fill in DATABASE_URL and DEEPINFRA_API_KEY
```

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

The ingest tests need `TEST_DATABASE_URL`: a local database with the migrations in `supabase/migrations` applied and no data loaded yet. They use fake embeddings and roll back everything they write. Without it, they are skipped.

| Path | Contents |
|---|---|
| `app/services/embeddings.py` | BGE-M3 on DeepInfra, and a fake embedder for tests |
| `scripts/collect.py` | Fetches the sources and saves their text in `data/sources/pages/` |
| `scripts/chunking.py` | Splits a saved page into passages of up to 300 words under one heading |
| `scripts/ingest.py` | Loads terms, offices, facts, question forms, documents and passages |
