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

1. **Question Understanding** (`understand.py`): the small model (`small_model` setting) with structured output gives the language, the full question, `question_en`, the topic, the majors the question is about, whether it needs the student's major, details the student stated, a named term and a declined follow-up. A greeting, a thank you or a question about Faris gets its reply from `replies.py` and stops here. Light talk gets one to three sentences from the small model, with no facts about AUBH. If the call fails, the question is used as it is.
2. **Fact Matcher** (`fact_matcher.py`): `match_facts` on the question's embedding, one fact per `fact_key` (the next `event_date`, else the current term), then `fact_threshold` and `fact_margin`. A fact with a date answers only a question about time. Falls back to `match_facts_trgm` when the embeddings service fails.
3. **Hybrid Retriever** (`retriever.py`): `hybrid_search` (dense with the original question and with `question_en`, full text with `question_en`) for each major in the question, or once. A course code finds its course directly.
4. **Reranker** (`reranker.py`): Semester 1 pass-through of the top `passages_k`.
5. **Evidence Gate** (`evidence_gate.py`): rules (a) to (d). Legal, visa, personal and out-of-scope questions are referred before any search.
6. **Answer Generator** (`generator.py`): the larger model (`large_model`) streams a short direct answer, then a list when it helps, or the complete list when a student asks for courses. A line with facts ends with `[P<n>]` markers. At most two lines without facts end with `[chat]`, `[gap]` or `[office]`. When the passages do not help, the model writes `NO_ANSWER`. Server-side refusal fallback is on (`fallbacks: "default"`).
7. **Citation Checker** (`citation_checker.py`): a line without a valid marker, or with a course code, amount or email that is not in the passage it cites, is never sent. When it is the first one, the answer ends as a referral (contract Section 5, Stopped answers).
8. **Query Logger** (`services/logging.py`): `query_logs` (no user id, date only, contact details scrubbed), and `messages` rows for signed-in students.

The referral office is the fact's office, else the office of the top passage's document, else the AUBH main contact. An office with no contact details and no location is skipped. Follow-up questions and the referral and error texts are in `referral.py`, and what Faris says about himself is in `replies.py`; their Arabic needs checking by a team member.

## Admin API

Under `/api/v1/admin`, for the dashboard (contract Section 5). `staff_editor` and `admin` can use everything except settings and ingest, which are `admin` only. Every write runs in `staff_transaction`, so `audit_log` names the staff member.

- **Content:** `GET, POST, PATCH, DELETE` on `facts`, `documents`, `offices` and `terms`; `GET` and `PATCH` also by id (`/terms/{code}`). `PATCH` changes only the fields sent.
  - A fact is created with its `question_forms`, and these are embedded on save. Sending `question_forms` in a `PATCH` replaces the list, and only new texts are embedded.
  - A second published fact with the same `fact_key` and term gets 409. An unknown office or term, or deleting an office or term that is still used, gets 422.
- **`GET /review?status=open&limit&offset`:** referred, follow-up, error, low-rated and citation-stopped questions, newest day first. `PATCH /review/{log_id}` sets `review_status`.
- **`GET /stats?from&to`:** questions per day by path, ratings, citation stops and median times. It defaults to the last 30 days.
- **`GET, PUT /settings`:** model names and thresholds, checked against their ranges. Only the keys sent change.
- **`POST /ingest[?document_id=]`:** fetches every published document (or one) from its `source_url` again, rebuilds its passages, and embeds what changed, plus any fact question forms that have no embedding yet. It returns counts and the URLs that failed. It never changes facts.

**Two ways to load content.** `scripts/ingest.py` loads `data/` from a terminal. It archives a fact that is not in `data/facts/facts.csv`, except facts that staff added or changed in the dashboard, which it leaves as they are. To load only documents and offices, add `--skip-facts`. `POST /admin/ingest` refreshes the documents that are already there.

## Load the knowledge base

```bash
.venv/bin/python -m scripts.collect   # fetch every source in data/sources/sources.csv
.venv/bin/python -m scripts.ingest    # load data/ into the database, with embeddings
```

On a database that is already in use, run `.venv/bin/python -m scripts.ingest --skip-facts --tuned-settings`. It leaves the facts alone and writes the tuned values of `data/settings.csv`.

When AUBH publishes new catalogs, read their course tables again with `pip install -e ".[catalog]"` and `python -m scripts.catalog`, and check the difference in `data/catalog/` before you commit it.

`ingest` can run again at any time. It updates rows in place and embeds a text again only when it has changed. See `data/README.md` for the files it reads.

The embeddings use DeepInfra when `DEEPINFRA_API_KEY` has a value, and Cloudflare Workers AI otherwise. Both host BGE-M3. After changing from one to the other, run `.venv/bin/python -m scripts.ingest --embed-again`, so that the stored texts and the questions are embedded by the same service.

## The test questions

```bash
.venv/bin/python -m scripts.poc            # the 20 practice questions; needs ./dev.sh
.venv/bin/python -m scripts.poc --questions fresh   # 40 new questions
.venv/bin/python -m scripts.poc --summary ../data/test_questions/results-practice.csv
.venv/bin/python -m scripts.poc --no-llm   # only the search steps, without Claude
```

The first two say about how much Claude credit they use and ask before they start. They save every answer and its times in `data/test_questions/results-<set>.csv`. Read each answer, write `y` or `n` in the `correct` column, then run `--summary` for the results table. Publish the checked facts first: drafts are never matched. See `data/test_questions/README.md`.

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
| `scripts/collect.py` | Fetches the sources, leaves out what `data/sources/cuts.csv` lists, and saves their text in `data/sources/pages/` |
| `scripts/catalog.py` | Reads the course tables of the catalog PDFs into `data/catalog/` (only for new catalogs) |
| `scripts/courses.py` | Writes the passages about programs and courses from `data/catalog/` |
| `scripts/chunking.py` | Splits a saved page into passages of up to 300 words under one heading. A list or table stays together up to 380 words |
| `scripts/ingest.py` | Loads terms, offices, facts, question forms, documents and passages |
