# Backend

FastAPI backend and answering pipeline (design contract, Sections 3 to 6). Built so far: the app base (config, database, auth, API models, health), the answering pipeline with `POST /chat`, `POST /ratings`, `/me/profile` and `/me/conversations`, the admin API, speech (ElevenLabs), the Ingestion Script and the embeddings service.

## Set up

`./setup.sh` in the repository root does all of this. By hand:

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

`Dockerfile` builds the image for Render: `docker build -f backend/Dockerfile -t faris-api .` from the repository root (the image needs `data/glossary.csv`). `./deploy.sh` creates and updates the Render service, see [docs/deployment.md](../docs/deployment.md).

## The answering pipeline

`POST /api/v1/chat` runs the steps of contract Section 6 in `app/pipeline/answer.py` and streams `state`, `meta`, `token` and `final` events.

1. **Question Understanding** (`understand.py`): the small model (`small_model` setting) with structured output gives the language, the full question, `question_en`, the topic, details the student stated, a named term and a declined follow-up. A greeting, a thank you or a question about Faris gets its reply from `replies.py` and stops here. If the call fails, the question is used as it is.
2. **Fact Matcher** (`fact_matcher.py`): `match_facts` on the question's embedding, one fact per `fact_key` (the next `event_date`, else the current term), then `fact_threshold` and `fact_margin`. Falls back to `match_facts_trgm` when the embeddings service fails.
3. **Hybrid Retriever** (`retriever.py`): one `hybrid_search` call (dense with the original question, full text with `question_en`).
4. **Reranker** (`reranker.py`): Semester 1 pass-through of the top `passages_k`.
5. **Evidence Gate** (`evidence_gate.py`): rules (a) to (d). Legal, visa, personal and out-of-scope questions are referred before any search.
6. **Answer Generator** (`generator.py`): the larger model (`large_model`) streams a short direct answer, then a list with bold labels when it helps. Each line ends with `[P<n>]` markers, or the model writes `NO_ANSWER`. Server-side refusal fallback is on (`fallbacks: "default"`).
7. **Citation Checker** (`citation_checker.py`): a line without a valid marker is never sent; the answer stops and ends as a referral (contract Section 5, Stopped answers).
8. **Query Logger** (`services/logging.py`): `query_logs` (no user id, date only, contact details scrubbed), and `messages` rows for signed-in students.

The referral office is the fact's office, else the office of the top passage's document, else the AUBH main contact. An office with no email, phone or helpdesk form is skipped. Follow-up questions and the referral and error texts are in `referral.py`, and what Faris says about himself is in `replies.py`; their Arabic needs checking by a team member.

## Admin API

Under `/api/v1/admin`, for the dashboard (contract Section 5). `staff_editor` and `admin` can use everything except settings and ingest, which are `admin` only. Every write runs in `staff_transaction`, so `audit_log` names the staff member.

- **Content:** `GET, POST, PATCH, DELETE` on `facts`, `documents`, `offices` and `terms`; `GET` and `PATCH` also by id (`/terms/{code}`). `PATCH` changes only the fields sent.
  - A fact is created with its `question_forms`, and these are embedded on save. Sending `question_forms` in a `PATCH` replaces the list, and only new texts are embedded.
  - A second published fact with the same `fact_key` and term gets 409. An unknown office or term, or deleting an office or term that is still used, gets 422.
- **`GET /review?status=open&limit&offset`:** referred, follow-up, error, low-rated and citation-stopped questions, newest day first. `PATCH /review/{log_id}` sets `review_status`.
- **`GET /stats?from&to`:** questions per day by path, ratings, citation stops and median times. It defaults to the last 30 days.
- **`GET, PUT /settings`:** model names and thresholds, checked against their ranges. Only the keys sent change.
- **`POST /ingest[?document_id=]`:** fetches every published document (or one) from its `source_url` again, rebuilds its passages, and embeds what changed, plus any fact question forms that have no embedding yet. It returns counts and the URLs that failed. It never changes facts.

**Two ways to load content.** `scripts/ingest.py` loads `data/` from a terminal for the first load, and it archives any fact that is not in `data/facts/facts.csv`. Once staff manage facts in the dashboard, don't run it again with facts, or their facts will be archived. Use `POST /admin/ingest` to refresh documents instead.

## Load the knowledge base

```bash
.venv/bin/python -m scripts.collect   # fetch every source in data/sources/sources.csv
.venv/bin/python -m scripts.ingest    # load data/ into the database, with embeddings
```

`ingest` can run again at any time. It updates rows in place and embeds a text again only when it has changed. See `data/README.md` for the files it reads.

The embeddings use DeepInfra when `DEEPINFRA_API_KEY` has a value, and Cloudflare Workers AI otherwise. Both host BGE-M3. After changing from one to the other, run `.venv/bin/python -m scripts.ingest --embed-again`, so that the stored texts and the questions are embedded by the same service.

## The 20-question proof of concept

```bash
.venv/bin/python -m scripts.poc            # asks the running API; needs ./dev.sh
.venv/bin/python -m scripts.poc --summary ../data/test_questions/results.csv
.venv/bin/python -m scripts.poc --no-llm   # only the search steps, without Claude
```

The first command saves every answer and its times in `data/test_questions/results.csv`. Read each answer, write `y` or `n` in the `correct` column, then run the second command for the results table. Publish the checked facts first: drafts are never matched. See `data/test_questions/README.md`.

## Tests

```bash
.venv/bin/pytest
```

The database tests (ingest, pipeline, `db`, `/health/db`) need `TEST_DATABASE_URL`: a local database with the migrations in `supabase/migrations` applied and no data loaded yet. They use fake embeddings and roll back everything they write. Without it, they are skipped.

| Path | Contents |
|---|---|
| `app/main.py` | App factory, CORS, routers under `/api/v1` |
| `app/config.py` | Settings from the environment or `backend/.env` |
| `app/models/api.py` | Request and response shapes of contract Section 5 |
| `app/api/health.py` | `/health`, `/health/db` |
| `app/api/chat.py` | `POST /chat` (SSE) |
| `app/api/ratings.py` | `POST /ratings` (anyone, by `log_id`) |
| `app/api/admin.py` | Admin API (below) |
| `app/api/speech.py`, `app/services/speech.py` | `/speech/transcribe` and `/speech/synthesize` through ElevenLabs; 503 without `ELEVENLABS_API_KEY` |
| `app/services/refresh.py` | `POST /admin/ingest`: fetch published documents again and rebuild their passages |
| `app/api/me.py` | `/me/profile` (GET, PUT with first-time consent, DELETE) and `/me/conversations` |
| `app/pipeline/` | The answering pipeline (above) |
| `app/services/logging.py` | Query Logger |
| `app/services/db.py` | Connection pool, `staff_transaction`, cached `settings` table |
| `app/services/auth.py` | Token checks and the `optional_user`, `require_student`, `require_staff`, `require_admin` dependencies |
| `app/services/embeddings.py` | BGE-M3 on DeepInfra or Cloudflare, and a fake embedder for tests |
| `scripts/collect.py` | Fetches the sources and saves their text in `data/sources/pages/` |
| `scripts/chunking.py` | Splits a saved page into passages of up to 300 words under one heading |
| `scripts/ingest.py` | Loads terms, offices, facts, question forms, documents and passages |
