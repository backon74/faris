# Faris Design Contract (Chapter V / Progress Report 4)

> Status: v4.4, 20 December 2026. v4.4 (proposed by Hamza; Hana to confirm): Faris reads AUBH's catalogs and guides, not only web pages; passages of one major; better follow-ups; the older student voice; partial answers that say what is missing; full lists; light talk (Sections 1, 2, 4, 5, 6, 11, 12). No table, column or API field changed. After the first run with real answers: 12 passages, the fees of each major, and a better wording of what is missing. v4.3 (proposed by Hamza; Hana to confirm): answers are laid out to be scanned, with a short direct answer, a list and bold words; Faris answers greetings and questions about himself; a referral says why; sources of one document are shown once (Sections 5 and 6). v4.2: passages are English only; Arabic questions are embedded as is for dense search and translated to English (`question_en`) for full-text search; `data/glossary.csv`; starting setting values (Sections 2, 4, 5, 6, 11, 12). v4.1: response details the web app had to assume (Section 5: error bodies, `/speech/transcribe` field name, `/me/profile` without a profile, `/me/conversations/{id}` body, fact `answer` without the headline, how the client numbers sources). v4: v3 + Hamza's review: audit trigger fixed, `conversation_id` and `headline` added to `final`, sources carry ids, stopped answers defined, saved chats keep referral and follow-up details, next-term facts, query logs keep the date only, guest rule merged, embedding model id fixed as `BAAI/bge-m3` on DeepInfra, reranker deferred to Semester 2, passages kept in English only with Arabic questions translated for search). Proposed by Hana; Hamza to confirm. Owner: both. Both agents read this file before any design, diagram, report or code task.
> Rule: never rename anything defined here. To change it, open a pull request that edits this file, and the other person reviews it.
> Where this file and an older report disagree, this file wins. Every change from Progress Report 2 or 3 is listed in Section 11 so it can be written up as a refinement in V.9.4.

---

## 1. Final technology stack

| Layer | Choice | Notes |
|---|---|---|
| Student web app + staff dashboard | Next.js (App Router, TypeScript) in `web/`, hosted on Vercel | Dashboard lives under `/admin` in the same app |
| Mobile app | Expo (React Native, TypeScript) in `mobile/` | Android test build through EAS; iOS shown through Expo Go unless an Apple Developer account is bought |
| Shared code | `shared/` TypeScript package | API types generated from the backend OpenAPI schema, EN/AR strings, mascot state machine |
| Backend | FastAPI (Python 3.12) in `backend/`, Docker, hosted on Render (starter instance, always on) | `render.yaml` in the repo root |
| Database | Supabase Postgres 15+ with `pgvector`, `pg_trgm` | Migrations in `supabase/migrations/` |
| Auth | Supabase Auth (email + password, magic link optional) | Staff roles in `user_roles`, copied into the JWT by a Custom Access Token hook; FastAPI verifies the JWT on every request |
| Embeddings | BGE-M3 [20] through DeepInfra, model id `BAAI/bge-m3`, 1024 dimensions | OpenAI-compatible endpoint `https://api.deepinfra.com/v1/openai/embeddings`, called with the `openai` Python package; key in `DEEPINFRA_API_KEY`. Without this key, the same model on Cloudflare Workers AI (`@cf/baai/bge-m3`, free daily allowance), with `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. Not `BAAI/bge-m3-multi` (different output, shorter input). Model id in `settings` (`embedding_model`) |
| Reranker | **Deferred to Semester 2 (COSC 499B).** Planned: `bge-reranker-v2-m3` (multilingual cross-encoder) through Pinecone Inference | DeepInfra's public reranker list does not include this model (checked 19 December 2026). Alternative to decide in Semester 2: Qwen3-Reranker-0.6B on DeepInfra (one provider for embeddings and reranking). The Semester 1 proof of concept runs without reranking (Section 6, step 4); model name in `settings` |
| Language models | Claude API: small model for understanding and rewriting, larger model for answers | Model names in `settings`, never hard coded |
| Speech | ElevenLabs: Scribe for speech to text, Eleven TTS for text to speech | One Arabic voice (Gulf sounding) and one English voice, chosen after a 10-question Gulf Arabic test |
| Mascot | **Deferred to Semester 2 (COSC 499B).** The 5-state logic, API fields and an empty `MascotSlot` component are built now, so the character can be dropped in later without changing any other code | Look and technology (2D coded SVG or pre-rendered 3D loops) decided in Semester 2 |
| Design tools | Claude Design canvas (wireframes and high-fidelity mockups, EN and AR), draw.io (all diagrams) | Exports as PDF/PNG for the report; diagram sources saved as `.drawio` in `docs/diagrams/` |
| Clickable prototype | The real Next.js app running on a mock `/chat` stream, deployed to a Vercel preview | Replaces a separate Figma prototype |
| Testing | Pytest, Playwright, RAGAS [10] | Run in GitHub Actions on every pull request |
| Keep-alive | GitHub Actions cron every 3 days calling `GET /health/db` | Stops Supabase free-tier pausing |

Accounts the team creates (agents cannot): Supabase, Anthropic and DeepInfra now (needed for the Semester 1 proof of concept); Vercel, Render, ElevenLabs, Expo and the reranker provider when their features are built. Keys go in each platform's secret settings and in local `.env` files that are git-ignored. Never commit a key.

**Privacy notice (FR15) names every outside service that receives student text or audio:** Anthropic (Claude API), DeepInfra or Cloudflare (embeddings), the reranker provider once reranking is added (Pinecone as planned), ElevenLabs (speech), and the hosts Supabase, Render and Vercel. All process data outside Bahrain (PDPL [25]).

**Time zone:** every "today" in this contract (current term, `log_date`) is computed in `Asia/Bahrain`.

---

## 2. Repository layout

```
faris/
  backend/        FastAPI app
    app/
      api/        routers: chat.py, speech.py, me.py, admin.py, health.py
      pipeline/   understand.py, fact_matcher.py, retriever.py, reranker.py,
                  evidence_gate.py, generator.py, citation_checker.py, referral.py
      services/   db.py, auth.py, embeddings.py, llm.py, speech.py, logging.py
      models/     pydantic schemas (source of the OpenAPI types)
    tests/
    Dockerfile
  web/            Next.js app (student pages + /admin)
  mobile/         Expo app
  shared/         TS types, i18n strings (en.json, ar.json), mascot state machine
  supabase/       migrations/, seed.sql
  data/           sources/, catalog/ (course tables of the 13 undergraduate catalogs, CSV), facts/ (CSV),
                  glossary.csv, settings.csv (tuned values), test_questions/ (practice, documents, fresh; locked set)
  docs/           design-contract.md, diagrams/*.drawio, figures/*.pdf
  render.yaml
  .github/workflows/  ci.yml, keepalive.yml
```

---

## 3. Component names (use these exact names in text, diagrams and code)

| Component (report and diagrams) | Code module | Owner | Main FRs/NFRs |
|---|---|---|---|
| Student Web App | `web/` | Hamza | FR1, FR2, FR7, FR10, FR14, FR15 |
| Student Mobile App | `mobile/` | Hamza | same + FR6 |
| Admin Dashboard | `web/app/admin` | Hamza (screens), Hana (API) | FR8, FR9, FR16, FR17 |
| API Layer | `backend/app/api` | Hana | all |
| Auth and Access Control | Supabase Auth + `services/auth.py` | Both | FR15, FR16, NFR9 |
| Question Understanding | `pipeline/understand.py` | Hana | FR1, FR13 |
| Fact Matcher | `pipeline/fact_matcher.py` | Hana | FR11, NFR8 |
| Hybrid Retriever | `pipeline/retriever.py` | Hana | FR12 |
| Reranker | `pipeline/reranker.py` | Hana | FR12 |
| Evidence Gate | `pipeline/evidence_gate.py` | Hana | FR3, FR5 |
| Answer Generator | `pipeline/generator.py` | Hana | FR12 |
| Citation Checker | `pipeline/citation_checker.py` | Hana | FR12, NFR2 |
| Referral Service | `pipeline/referral.py` | Hana | FR3 |
| Speech Service | `services/speech.py` | Hamza | FR6 |
| Query Logger | `services/logging.py` | Hana | FR9, FR10, FR17, NFR5 |
| Knowledge Base | Supabase tables in Section 4 | Hana | O1 |
| Ingestion Script | `data/` + `backend/scripts/ingest.py` (with `collect.py`, `catalog.py`, `courses.py`, `chunking.py`) | Hana | O1, NFR7 |
| Mascot Controller | `shared/mascot.ts` (state machine) + `MascotSlot` component in `web/` and `mobile/` (renders nothing in Semester 1) | Hamza | FR7 (logic now, visuals in Semester 2) |

External systems (always drawn as external entities): Claude API, DeepInfra Embedding API, Reranker API, ElevenLabs API, Supabase, AUBH Website and PDFs.

---

## 4. Database schema (v1)

All primary keys are `uuid default gen_random_uuid()` unless noted. All tables have `created_at timestamptz default now()`, except `query_logs`, which keeps the date only (see NFR5 note). Content tables also have `updated_at` and `updated_by uuid references auth.users`.

**Enums**
- `app_role`: `staff_editor`, `admin`
- `content_status`: `draft`, `published`, `archived`
- `answer_path`: `fact`, `rag`, `followup`, `referral`, `error`
- `fact_category`: `office_hours`, `facility_hours`, `fees`, `deadlines`, `admissions`, `registration`, `advising`, `visa_residency`, `travel`, `general`
- `lang`: `en`, `ar`, `mixed`

**Tables**

| Table | Columns |
|---|---|
| `terms` | `code text PK` (e.g. `SP27`), `name_en`, `name_ar`, `starts_on date`, `ends_on date` (check `ends_on > starts_on`) |
| `offices` | `id`, `name_en`, `name_ar`, `email`, `phone`, `location_en`, `location_ar`, `hours_en`, `hours_ar`, `helpdesk_url` |
| `facts` | `id`, `fact_key text not null` (same key for the same fact in every term, e.g. `add_drop_end`), `category fact_category`, `term_code FK terms null` (null = valid until edited), `headline_en null`, `headline_ar null`, `answer_en`, `answer_ar`, `event_date date null`, `applies_to jsonb default '{}'`, `office_id FK offices`, `source_url`, `last_verified date`, `status content_status`. Unique `(fact_key, coalesce(term_code, ''))` where `status = 'published'` |
| `fact_question_forms` | `id`, `fact_id FK facts on delete cascade`, `language lang`, `text`, `embedding vector(1024)` |
| `documents` | `id`, `title_en`, `title_ar`, `doc_type text`, `source_url`, `office_id FK offices null`, `term_code FK terms null`, `last_verified date`, `status content_status` |
| `passages` | `id`, `document_id FK documents on delete cascade`, `position int`, `heading`, `text_en`, `applies_to jsonb`, `embedding_en vector(1024)`, `tsv_en tsvector generated (english)`. English only: AUBH publishes in English, and Arabic questions are searched against this text (Section 6, step 3) |
| `profiles` | `user_id uuid PK FK auth.users on delete cascade`, `nationality`, `residency`, `major`, `year smallint check 1..6`, `is_commuter bool`, `preferred_language lang`, `consent_at timestamptz not null` |
| `user_roles` | `user_id uuid PK FK auth.users on delete cascade`, `role app_role` |
| `conversations` | `id`, `user_id FK auth.users on delete cascade` (signed-in students only) |
| `messages` | `id`, `conversation_id FK conversations on delete cascade`, `sender text check in ('student','faris')`, `content`, `path answer_path null`, `headline text null`, `sources jsonb null`, `followup jsonb null` (`{question, field}`), `referral_office_id FK offices null`. No link to `query_logs` (see NFR5 note) |
| `query_logs` | `id`, `log_date date not null default (now() at time zone 'Asia/Bahrain')::date` (no time of day), `question_text` (scrubbed), `rewritten_question` (scrubbed), `language lang`, `answer_text`, `path answer_path`, `fact_id FK facts null`, `top_score real`, `citations jsonb` (passage ids), `citation_failed bool not null default false`, `referred_office_id FK offices null`, `first_token_ms int`, `total_ms int`, `model text`, `rating smallint check in (-1,1) null`, `review_status text default 'open' check in ('open','resolved','dismissed')`. **No user id, ever (NFR5).** |
| `settings` | `key text PK`, `value jsonb`, `updated_by` |
| `audit_log` | `id bigint generated always as identity PK`, `actor_id uuid FK auth.users null`, `table_name text`, `record_id text not null`, `action text check in ('insert','update','delete')`, `old_row jsonb`, `new_row jsonb`. Written only by trigger on `facts`, `documents`, `offices`, `terms`, `settings`, `user_roles`. Readable by `admin` only; nobody can update or delete rows. |

**NFR5 note:** no table may hold a foreign key between `query_logs` and `messages`, `conversations` or `auth.users`. Joining `messages → conversations → user_id → query_logs` would tie an anonymous log to a person. Ratings reach `query_logs` only through the `log_id` the client receives in the `final` event; the client keeps it in memory for the live chat only and never saves it, so a reopened chat cannot be rated. `query_logs` keeps `log_date` and no time of day, and its ids are random (`gen_random_uuid`, never a time-ordered UUID), so a log cannot be matched to a message by timestamp.

**Remaining risk (write up in V.8.3):** a signed-in student's `messages` row and its `query_logs` row still hold similar question text on the same day, so someone with direct database access could match some of them. Staff cannot: the dashboard has no endpoint that reads `messages`, and RLS lets students read only their own. We state this limit honestly rather than claim full unlinkability.

**`applies_to` format:** `{"nationality": ["saudi"], "residency": ["non_resident"], "is_commuter": true, "major": ["finance"]}`. Empty object means it applies to everyone. Every passage of a program's catalog or page has its `major`, so a question about Finance is searched among the passages of Finance and those for everyone.

**Fact text format (used by the fact card):**
- `headline_en` / `headline_ar`: the single value shown large on the card, such as a date, time, amount or place (`Sunday, 28 March 2027`, `BHD 150`). No full sentence and no full stop; aim for 40 characters or fewer. Null when the fact has no single value (for example a list of office hours); the card then shows only the answer.
- `answer_en` / `answer_ar`: one or two full sentences that make sense on their own and repeat the value, because they are also used for text to speech, screen readers and chat history. The Arabic (`answer_ar`, `headline_ar`, Arabic question forms) is written or checked by a team member using `data/glossary.csv`; raw machine translation is never published. Example: "Add/drop for Spring 2027 ends on Sunday, 28 March 2027."
- `event_date`: the date the fact is about, for deadline-type facts only; used to pick between terms (Section 6, step 2).

**Passages from documents:**
- `documents.doc_type` has three values of its own for the catalogs: `catalog` (the course lists of one program), `courses` (one passage for each course: credits, prerequisites, the courses that list it, the programs that use it) and `program` (the program's web page). `guide` is a PDF guide.
- The course tables of the catalogs are read once into `data/catalog/*.csv` by `scripts/catalog.py`, which checks that the credits add up, and passages are written from these tables (`scripts/courses.py`). A mistake in a catalog is listed in `corrections.csv`; the passage then says that the catalog looks wrong there, so Faris tells the student to check with an advisor.
- A catalog's first passage (`position` 1) is the overview: total credits and the credits of every group.
- Each row of the fee table is also a passage of its own with the `major`, because a search for one program does not find a long table well (`fee_passages` in `scripts/courses.py`). A page that fits in one passage is not split.
- Text on AUBH's pages that is wrong, old or a template ("Lorem ipsum") is left out through `data/sources/cuts.csv`, with the reason for each cut. When two sources disagree, the newest catalog wins.
- Facts and offices that staff changed in the dashboard (`updated_by` is set) are never archived or overwritten by `scripts/ingest.py`.

**Indexes:** HNSW (`vector_cosine_ops`) on `fact_question_forms.embedding`, `passages.embedding_en`; GIN on `passages.tsv_en`; GIN trigram on `fact_question_forms.text` (NFR8 fallback); B-tree on `facts(category, term_code, status)`, `query_logs(log_date)`, `query_logs(path)`; partial B-tree on `query_logs(log_date) where review_status = 'open' and (path in ('referral','followup','error') or rating = -1 or citation_failed)` for the review queue (FR9).

**Database functions and triggers (in migrations, not in Python):**
- `hybrid_search(query_embedding vector, query_text_en text, profile jsonb, match_count int, rrf_k int)`: dense search on `embedding_en` with the embedding of the original question, full-text search on `tsv_en` with `question_en`, and reciprocal rank fusion, in one SQL call; returns passage ids, RRF scores, ranks and each passage's dense cosine similarity (used by the Evidence Gate while there is no reranker). Called by `pipeline/retriever.py`.
- `match_facts(query_embedding vector, profile jsonb, term_code text, match_count int)`: published, profile-matching facts in the eligible terms (Section 6, step 2) by cosine similarity; `term_code` is null unless the question names a term. Called by `pipeline/fact_matcher.py`. `match_facts_trgm(query_text text, profile jsonb, term_code text, match_count int)` applies the same filters with `pg_trgm` similarity (NFR8 fallback).
- `normalize_ar(text) returns text immutable`: strips diacritics and unifies alef, ya and ta marbuta; used on Arabic fact question forms and on Arabic questions in `match_facts_trgm`.
- Trigger `set_updated_at` on all content tables: sets `updated_at = now()` and `updated_by` from the acting user (below).
- Trigger `write_audit_log(pk_column)` on the tables listed under `audit_log`, with the primary key column passed as the trigger argument: `'id'` for `facts`, `documents`, `offices`; `'code'` for `terms`; `'key'` for `settings`; `'user_id'` for `user_roles`. It stores that column's value as text in `record_id`, read from `to_jsonb(NEW)` or, for deletes, `to_jsonb(OLD)`.
- **Acting user:** FastAPI writes with the service role key, so `auth.uid()` is null. Every staff write goes through `services/db.py`'s `staff_transaction(actor_id)`, which opens a transaction, runs `select set_config('app.actor_id', <JWT user id>, true)`, does the write and commits. Both triggers read `coalesce(nullif(current_setting('app.actor_id', true), '')::uuid, auth.uid())`. This covers inserts, updates, deletes and `user_roles` alike, because it does not depend on `updated_by`. The setting is local to the transaction, so it works with the Supabase connection pooler. `POST /admin/ingest` passes the admin's id; `actor_id` is null only for migrations, `seed.sql` and ingestion run from a team member's terminal.
- Index choices are justified in V.5.4 with `EXPLAIN ANALYZE` timings before and after each index on the loaded knowledge base.

**Row level security:** on for every table. Students read and write only their own `profiles`, `conversations`, `messages`. Content tables are readable through the API only. Writes to content tables need `staff_editor` or `admin`. `user_roles` and `settings` writes need `admin`. The backend uses the service role key only inside FastAPI, never in a client.

Normal form: 3NF. In `facts`, `offices`, `terms` and `documents`, both languages sit in the same row on purpose, because an entry and its translation are one fact (O1 requires both). `passages` hold the English source text only; the Arabic answer is written from it at answer time. Saved messages keep `referral_office_id` rather than a copy of the office's contact details, so a reopened chat always shows the office's current email and phone.

---

## 5. API contract (FastAPI, base path `/api/v1`)

Auth: `Authorization: Bearer <Supabase JWT>`. Guests send no token.

**Response conventions**
- Every error has a JSON body `{"detail": "..."}` (the FastAPI default). Validation errors are 422; a `student` endpoint called without a valid token is 401; a staff endpoint called without the right role is 403.
- An error before the stream starts (for example 422 on an empty `question`) is an ordinary HTTP error. Once the stream has started, an error is sent as `final` with `path: "error"`. A stream that ends without `final` counts as an error on the client.
- Profile bodies (`GET` and `PUT /me/profile`) hold every field of `profiles` except `user_id`, plus `consent_at`. A field the student has not shared is `null`. `PUT` sends every field (`null` clears it) and returns the saved profile.
- CORS: the backend allows the web app's origins (localhost:3000 and the Vercel domains) with the headers `Authorization` and `Content-Type`.

| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/chat` | anyone | Ask a question. Server-Sent Events stream |
| POST | `/ratings` | anyone | `{log_id, rating: 1 or -1}`, returns 204. A second rating for the same `log_id` replaces the first |
| POST | `/speech/transcribe` | anyone | multipart form with the recording in the field `audio` (`audio/webm` or `audio/mp4`), returns `{text, language}` |
| POST | `/speech/synthesize` | anyone | `{text, language}`, returns `audio/mpeg` |
| GET, PUT, DELETE | `/me/profile` | student | Profile; PUT requires `consent: true` the first time. GET returns 404 when the student has no profile. DELETE returns 204 |
| GET | `/me/conversations` | student | Own conversations: `[{id, created_at, first_question}]`, newest first |
| GET | `/me/conversations/{id}` | student | One conversation's messages, oldest first, as a JSON array (shape below). 404 when the conversation does not exist or belongs to someone else |
| GET, POST, PATCH, DELETE | `/admin/facts`, `/admin/documents`, `/admin/offices`, `/admin/terms` | staff_editor, admin | Content management (FR8) |
| GET, PATCH | `/admin/review` | staff_editor, admin | Referred, unanswered, low-rated and citation-stopped questions (FR9) |
| GET | `/admin/stats?from&to` | staff_editor, admin | Usage summary by day (FR17) |
| GET, PUT | `/admin/settings` | admin | Model names, thresholds |
| POST | `/admin/ingest` | admin | Rerun ingestion |
| GET | `/health`, `/health/db` | public | Liveness, keep-alive |

**`POST /chat` request**
```json
{ "question": "string", "conversation_id": "uuid or null", "history": [{"sender":"student|faris","content":"..."}], "ui_language": "en|ar" }
```
A signed-in student sends `conversation_id: null` for the first question of a new chat; the server creates the conversation and returns its id in `final`. The client sends that id with every later question in the same chat. Guests always send `null`.

**`POST /chat` SSE events, in order**
1. `state` → `{"state": "thinking"}`
2. `meta` → `{"path": "fact|rag|followup|referral|error"}` (the path chosen so far; see "Stopped answers")
3. `token` (repeated, RAG only) → `{"text": "..."}` (one checked line at a time, with the line breaks before it and citation markers such as `[P1]` included; a line without facts has no marker, see Section 6, step 7)
4. `final` →
```json
{
  "log_id": "uuid",
  "conversation_id": "uuid or null",
  "path": "fact|rag|followup|referral|error",
  "language": "en|ar|mixed",
  "answer": "string",
  "headline": "string or null",
  "sources": [{"ref": "P1 or null", "kind": "passage|fact", "id": "uuid", "title": "string", "url": "string", "last_verified": "YYYY-MM-DD", "term": "Spring 2027 or null"}],
  "followup": {"question": "string", "field": "nationality|residency|major|year|is_commuter"},
  "referral": {"office": "string", "email": "string", "phone": "string", "location": "string", "helpdesk_url": "string"},
  "mascot_state": "answering|unsure"
}
```

**Field rules**
- `conversation_id`: the conversation this answer was saved in; `null` for guests.
- `headline`: the fact's headline in the answer's language on the `fact` path; `null` on every other path, and `null` for facts without one.
- `answer` on the `fact` path is the fact's `answer_en` or `answer_ar` only. It never starts with the headline; the client shows the headline from `headline`.
- `answer` uses three marks, on every path: `**` around important words, `- ` at the start of a list line, and an empty line between paragraphs. The client shows a short first paragraph larger. Voice and copy leave the marks out.
- `sources`: on the `rag` path, one entry per passage cited in `answer`, with `ref` equal to the marker in the text (`"P3"` for `[P3]`) and `id` the passage id. Markers keep the number the passage had in the Answer Generator's prompt, so `[P1]` and `[P3]` can appear without `[P2]`. On the `fact` path, one entry with `kind: "fact"`, `ref: null` and `id` the fact id. Several entries can share a `url` when two passages come from one document; the client groups them for display: one document is one source with one number, and when the whole answer comes from one document no numbers are shown. Citation markers are always `[P<n>]`, never a bare `[n]`. `sources` lists the passages in the order their markers first appear in `answer`, and the client numbers the documents on screen 1, 2, 3 in that order, mapping each marker to its entry through `ref`, so `[P1]` and `[P3]` from two documents show as 1 and 2. Numbers appear when `final` has arrived.
- A reply about Faris himself, and a reply to light talk (Section 6, step 1), has path `fact`, no sources and `headline: null`.
- Passage sources are always English pages. `title` is in the answer's language (`title_ar` for Arabic answers), and in an Arabic answer the client labels each passage source "English source" (i18n string `sources.english_source`).
- `followup` and `referral` are `null` when not used. A `rag` answer can carry a `referral`: Faris gave the part he knows, and the office can settle the rest. `path` stays `rag` and `mascot_state` stays `answering`. The client shows the card under the answer with `referral.partial_intro`.
- `answer`: on the `referral` path with nothing streamed, a short text from the Referral Service in the question's language saying why Faris does not answer (visa, legal, personal, out of scope, or no clear answer found) and who can help; the contact details are in `referral`.

**Stopped answers (Citation Checker).** `meta` can say `rag` and `final` can then say `referral`. This is the only case where the two differ. It happens when the first line with facts fails the check, or when the language model stops in the middle. In that case:
- `final.path` is `referral` and `final.mascot_state` is `unsure`;
- `final.answer` is exactly the sentences already sent as `token` events, with nothing added or removed;
- `final.sources` lists only the passages those sentences cite;
- `final.referral` is filled.

The screen keeps the streamed text, then shows the referral card under it with the i18n string `referral.partial_intro` ("For the rest of this answer, please contact:"). If no tokens were sent, this is an ordinary referral. A later line that fails is left out and the answer goes on (Section 6, step 7).

**Client rule for every path:** after `final`, show `final.answer` as the message text (for RAG it equals the streamed text), the headline above it if `headline` is not null, then the referral card if `referral` is not null, or the follow-up chips if `followup` is not null.

**Saved message shape** (`GET /me/conversations/{id}`), built so the same chat components render live and saved answers:
```json
{ "sender": "student|faris", "content": "string", "path": "fact|rag|followup|referral|error or null", "headline": "string or null", "sources": "[same as final] or null", "followup": "{question, field} or null", "referral": "{office, email, phone, location, helpdesk_url} or null", "created_at": "timestamp" }
```
`referral` is built from the office's current row, so contact details are never out of date. No `log_id` is returned.

The web chat can be built against these shapes with mock data before the backend exists.

---

## 6. Answering pipeline (authoritative order)

1. **Question Understanding:** small model detects language (`en`, `ar`, `mixed`) and rewrites follow-ups into a full question using the last 4 turns. It also outputs `question_en`, the full question in plain English (the question itself when it is already English), turning Gulf dialect and mixed Arabic-English into standard terms with the help of `data/glossary.csv`. It also extracts `session_details` (profile fields the student states in the conversation), `term_code` when the question names a term ("next semester", "Spring", "this summer"), and a flag when the student declined a follow-up. These are used for this request only and never stored. It also outputs `programs`, the majors the full question is about (so "and for Computer Science?" after a question on Finance electives becomes a full question about Computer Science), and `needs_major`, when the answer differs by major and the student did not say which one. The topic is `university`, `about_faris`, `greeting`, `thanks`, `chat`, `legal`, `visa`, `personal` or `out_of_scope`. For `about_faris`, `greeting` and `thanks` the pipeline stops here and returns a reply written by the team (`pipeline/replies.py`), in both languages, with no search and no language model writing it. It is logged with path `fact` and no `fact_id`. `chat` is light talk, nerves before an exam or general study advice: the small model writes one to three sentences with no facts about AUBH, a sentence that states one is removed, and it is logged the same way. Homework, news and general knowledge are `out_of_scope`.
   - **The major first:** when `needs_major` is true and no major is known, Faris asks for it here, before any search, with the same rules as any follow-up (step 5b).
2. **Fact Matcher:** embed the question, and also `question_en` when the question is not in English; cosine similarity against `fact_question_forms` for published facts whose `applies_to` fits the profile and whose term is eligible.
   - **Eligible terms:** facts with no term, plus the current term (the one whose dates include today) and the next term (the earliest `starts_on` after today). A term's facts count only once they are published, so the next term joins as soon as staff publish its facts. If the question names a term, only that term's facts (and facts with no term) are eligible.
   - **Same fact in two terms:** when the top results share a `fact_key` (for example Fall and Spring `add_drop_end`), keep one: the term the question names; otherwise the one with the earliest `event_date` that is today or later; otherwise (no `event_date`) the current term. So in December, "When does add/drop end?" returns Spring, while "When are finals?" still returns Fall until Fall's finals date has passed.
   - **Decision:** score ≥ `fact_threshold` and ahead of the next result with a different `fact_key` by at least `fact_margin` → return the fact in the question's language, with its headline. The answer always names the term, so the student can see which one it is. If the best fact needs a profile field the student has not given, hand over to the Evidence Gate for a follow-up. No language model call. A fact with an `event_date` answers only a question about time (words such as when, deadline, until, متى), because "Can I take a semester off?" is close to "When does the semester start?" for the embedding model. If the embedding API fails, use `match_facts_trgm` instead (NFR8).
3. **Hybrid Retriever:** passages are English only. Dense search on `embedding_en` runs with the embedding of the full question in its original language and, when that is not English, with the one of `question_en` as well, so a poor translation cannot hide a good passage. Full-text search on `tsv_en` uses `question_en`, because Arabic words cannot match English full text. Merge with reciprocal rank fusion, k = 60 [18]; filter by `applies_to` against the profile; keep top 20 of each search.
   - **Order:** the passages with the best fused rank and those closest in meaning take turns, so a common word such as "Finance" does not push out the passage with the answer.
   - **Courses by code:** a course code in the question ("FINC 231") finds that course's passage directly, because a code has no meaning for the embedding model. These come first (at most 3 codes).
   - **Majors:** each major in `programs` (at most 3), or else the student's own, gets its own search and the results take turns. The overview of each major named in the question comes first. Of the `passages_k`, 3 places are for pages that apply to everyone. They come from a search of their own without the name of the major, because the name pulls the search to the catalog.
   - **No major:** at most 3 passages of single majors stay, so that the 13 similar catalogs do not push out the page with the answer.
4. **Reranker:** keep top `passages_k` (12). **Semester 1:** `pipeline/reranker.py` exists but passes through the top `passages_k` by RRF rank with no API call, so the rest of the pipeline does not change when the real reranker is added in Semester 2.
5. **Evidence Gate:** rules in this order: (a) topic is legal, visa, personal, or out of scope → referral; (b) a needed profile field other than the major (asked in step 1) is missing from both the saved profile and `session_details` → one follow-up question, unless one was already asked for that field in this conversation or the student declined, in which case give the general answer covering every case if the passages allow it, otherwise a referral; (c) evidence score < `evidence_threshold` → referral (FR3: refer when unsure); (d) otherwise → Answer Generator. The evidence score is the best reranker score; in Semester 1 it is the best dense cosine similarity among the kept passages, and `evidence_threshold` is tuned again when the reranker is added.
6. **Answer Generator:** larger model, answers only from the passages, which are labeled `P1` to `Pk` in the order they were kept; cites each line as `[P1]`, `[P2]`. The first line is the direct answer in at most 18 words, then a list with bold labels when there are options, steps or amounts, at most seven lines in all. When a student asks for courses, requirements, electives or a study plan, the list is complete, grouped, with the credits and prerequisites. It also gets today's date and the last two turns, to understand the question; they are not a source.
   - **Voice:** an older student who knows AUBH. Warm, natural, to the point and professional, no slang and no emoji. He helps with what he knows before he sends anyone to an office.
   - **Partly sure:** he answers the part the passages cover, then says in one line what he could not find. He writes "I couldn't find ...", never that the documents do not say it, because he sees only a part of them, and he does not mention missing things that nobody asked for. Only when the passages do not help at all is the question referred. The office is the one of the page closest to the question, otherwise the AUBH main contact.
   - **Lines without facts:** at most two lines in an answer may stand without a source. The model marks them `[chat]` (a friendly word or the offer of a next step), `[gap]` (what he could not find) or `[office]` (the same, when an office can settle it; the referral card is added). The marks are removed before the line is sent.
   - **Language:** it reads the English passages and writes the answer in the question's language (Arabic answers in Modern Standard Arabic), using `data/glossary.csv` for AUBH terms and copying dates, amounts and names exactly. The Citation Checker checks the answer against the same English passages.
7. **Citation Checker:** runs on each line before it is streamed as a `token` event. Every cited id must be in the passage set, every line with facts must cite, and every course code, amount in BHD, email address, phone and account number in it must stand in a passage it cites. A list line under a cited heading takes the heading's markers. A line without a marker that only introduces a list (it ends with a colon) is left out and the answer goes on. A `[chat]`, `[gap]` or `[office]` line must not hold an amount, an email, a link or a number (a gap may name a year or a course), and a `[chat]` line no words that state a rule. A failing line is never sent. When it is the first line with facts, the answer ends as a referral, as defined under "Stopped answers" in Section 5; a later one is left out and the answer goes on, because one bad line is no reason to take away a good answer. In both cases the log gets `citation_failed = true`, so staff see it in the review queue. The check cannot tell whether a sentence says the same as its passage; the evaluation measures that (NFR2).
8. **Query Logger:** write `query_logs` (no user id, date only); signed-in students also get `messages` rows for the question and the answer, including `headline`, `sources`, `followup` and `referral_office_id`.

**Guest rule (core design principle):** every question and every step above works for a guest with no sign-in and no profile, and no endpoint used for answering may require a token. The profile used in steps 2, 3 and 5 is the saved profile for a signed-in student, otherwise `session_details`, otherwise empty. A follow-up is always optional, and not sharing a detail never blocks an answer. A guest's reply to a follow-up lives only in the `history` the client sends and is never stored. If the student skips or declines, Faris does not ask again for that field in that conversation: it gives a general answer listing the options for each case when the passages cover them, otherwise a referral. Question Understanding flags a declined follow-up so the Evidence Gate can apply this.

Settings keys: `small_model`, `large_model`, `embedding_model`, `reranker_model`, `fact_threshold`, `fact_margin`, `evidence_threshold`, `passages_k`, `rrf_k`. Starting values are set in the seed and tuned on the practice question set only:

| Key | Starting value | Notes |
|---|---|---|
| `embedding_model` | `BAAI/bge-m3` | Fixed |
| `fact_threshold` | 0.75 | Cosine similarity; tuned on the practice set |
| `fact_margin` | 0.05 | Gap to the next result with a different `fact_key`; tuned on the practice set |
| `evidence_threshold` | 0.50 (was 0.55) | Semester 1: dense cosine similarity. On the tuning questions, the lowest score of a question that the documents answer was 0.52. Retuned when the reranker is added |
| `passages_k` | 12 (was 5) | On the first 100 document questions, 5 reach the answer for 93, 8 for 98, 10 for 99 and 12 for 99. 12 leaves room for the pages for everyone in questions about a major |
| `rrf_k` | 60 | From [18]; not tuned |

The tuned values are in `data/settings.csv`; `python -m scripts.ingest --tuned-settings` writes them in the table. The report gives these as starting values. The tuned values, and how they were chosen, go in V.9.3 once the practice set has been run.

---

## 7. Mascot states (FR7)

| State | Entered when (event) |
|---|---|
| `idle` | app opens; 10 s after an answer finishes |
| `listening` | text box focused with input, or push-to-talk held |
| `thinking` | question sent, until the first `token` or `final` |
| `answering` | first token arrives, or text-to-speech is playing |
| `unsure` | `final.path` is `followup` or `referral` (including a stopped answer), or an error occurs |

**How the mascot is kept pluggable (Semester 1 rules):**
- `shared/mascot.ts` exports the type `MascotState = 'idle' | 'listening' | 'thinking' | 'answering' | 'unsure'` and a pure function `nextState(current, event)`; the chat screen calls it on every event above and keeps the current state in a React context (`MascotProvider`).
- Every chat screen places `<MascotSlot state={state} />` where Faris will appear. In Semester 1 it renders nothing and takes no space (or, optionally, a small text status such as "Thinking..." for screen readers, which also helps NFR6).
- The backend always sends the `state` event and `final.mascot_state`, so no API change is needed later.
- Semester 2: only the inside of `MascotSlot` changes (SVG, video loops or Rive). Nothing else may depend on how the mascot is drawn.
- In the report, the mascot is still fully designed (V.4.10 and the V.7.4 state machine), and V.9.1 marks FR7 as "designed; visuals in Semester 2".

---

## 8. Report: chapter outline, owners and LaTeX labels

Chapter V, sections numbered V.x. Figures and tables are referenced only by `\label` / `\ref`, so numbering is automatic in Overleaf.

| Section | Owner | Labels |
|---|---|---|
| V.1 Introduction | Hana (Hamza reviews) | none |
| V.2 System Overview | Hamza (Hana reviews) | `tab:modules`, `fig:overview-workflow` |
| V.3.1–V.3.4 Architecture, justification, diagram, API | Hana | `fig:architecture`, `tab:architecture-alternatives`, `tab:api-endpoints` |
| V.3.5 Deployment Design | Hamza | `fig:deployment` |
| V.4.1–V.4.6 Pipeline and knowledge base | Hana | `tab:pipeline-components`, `tab:settings` |
| V.4.7 Accounts, profiles, consent | Hamza (UI), Hana (RLS paragraph) | `fig:seq-profile-consent` |
| V.4.8 Query Logger | Hamza | none |
| V.4.9 Speech, V.4.10 Clients and mascot controller, V.4.11 Admin Dashboard | Hamza | `tab:client-components` |
| V.5 Database Design | Hana | `fig:er-diagram`, `tab:schema`, `tab:indexes`, `tab:index-benchmark` |
| V.6 Interface Design | Hamza | `fig:screen-flow`, `fig:wf-chat`, `fig:wf-dashboard`, `fig:hifi-chat-en`, `fig:hifi-chat-ar`, `fig:hifi-mobile`, `fig:hifi-dashboard`, `tab:heuristics-applied` |
| V.7.1 DFD level 0 and 1 | Hamza | `fig:dfd0`, `fig:dfd1` |
| V.7.2 Sequence diagrams | Hana: `fig:seq-fact`, `fig:seq-rag`, `fig:seq-referral`; Hamza: `fig:seq-staff-edit`, `fig:seq-profile-consent` | see left |
| V.7.3 Activity diagram | Hana | `fig:activity-pipeline` |
| V.7.4 Mascot state machine | Hamza | `fig:state-mascot` |
| V.8.1 Authentication and RBAC, V.8.3 Privacy by Design | Hamza | `tab:rbac-matrix` |
| V.8.2 LLM Security, V.8.4 Scalability/Performance/Reliability, V.8.5 Maintainability, V.8.6 Limitations and Future Work | Hana | `tab:security-controls` |
| V.9.1 Verification against requirements | Both (Hana: answering and backend rows; Hamza: student app and dashboard rows) | `tab:fr-verification`, `tab:nfr-verification` |
| V.9.2 Heuristic evaluation | Hamza | `tab:heuristic-eval` |
| V.9.3 Proof of concept results | Hana | `tab:poc-results` |
| V.9.4 Refinements | Both | `tab:refinements` |
| V.10 Technology and Design Tools | Hana | `tab:tools` |
| V.11 Summary | Hana (Hamza reviews) | none |
| V.12 Project Management and Teamwork | Hamza (Hana adds her rows) | `tab:milestones`, `fig:kanban`, `tab:contributions` |

V.4 (knowledge base) explains why passages are English only and Arabic questions are translated for search; V.8.6 lists it as a limitation with the Semester 2 fallback in Section 12. V.8.3 must include the remaining NFR5 risk from Section 4 and the full list of outside services from the privacy notice in Section 1. `fig:seq-staff-edit` shows `staff_transaction` setting `app.actor_id` before the write and the audit trigger reading it.

**Diagram rules:** draw.io, black and white only, Times New Roman, export as PDF (vector) plus a 300 dpi PNG, no title inside the image. UML 2.5 notation for sequence, activity, state and deployment diagrams; crow's foot for the ER diagram; Gane-Sarson for DFDs. Every name in a diagram must match Sections 3 to 7 exactly.

---

## 9. Writing style (all report text)

First-person plural ("we designed..."), simple natural sentences, no AI-style phrasing, no em dashes, American spelling. Counts with percentages for the survey ("18 of 26"). No invented numbers, dates or results; mark unknowns as **[confirm: ...]**. IEEE citations using the shared numbers [1] to [28] from the project context file; add new references from [29] upward and list them in Section 12 of this file so numbers never clash.

---

## 10. Work split and order

**Hamza's agent:** wireframes and high-fidelity mockups in the Design canvas (EN and AR, web, mobile, dashboard); Next.js student chat against the mock `/chat` stream, then the real one (this is the clickable prototype); Supabase Auth sign-in and the consent and profile screens; mascot state logic and the empty `MascotSlot`; ElevenLabs voice test and Speech Service; sections listed under Hamza in Section 8.

**Hana's agent:** Supabase migrations from Section 4; ingestion of the first facts and passages; FastAPI with `/chat` following Sections 5 and 6; 20-question proof of concept with accuracy and response times; the diagrams and sections listed under Hana in Section 8.

**Order:** (1) both accept this contract → (2) Hana: migrations + FastAPI skeleton with a mock `/chat`; Hamza: Design canvas wireframes → (3) Hamza: chat UI on the mock; Hana: real pipeline → (4) connect, run the 20 questions → (5) evaluation sections and refinements → (6) merge into Overleaf.

The mock `/chat` must cover all five paths, a fact with and without a headline, and one stopped RAG answer, so the screens are tested against every `final` shape in Section 5.

Git: one branch per task (`hana/<topic>`, `hamza/<topic>`), pull request reviewed by the other person, tests must pass. Commits are authored by the team member; no AI attribution lines anywhere in the repo.

---

## 11. Changes from Progress Reports 2 and 3 (write these up in V.9.4)

| Before | Now | Reason |
|---|---|---|
| Separate admin dashboard client | Dashboard is the `/admin` part of the web app | One deploy, shared components, same auth |
| BGE-M3 self-hosted, server needs 4 GB RAM | Same model through a hosted API | Smaller, cheaper backend; no model to run |
| Hosting "preferably in a Gulf region", provider open | Render (backend), Vercel (web), Supabase (data) | Simple GitHub-based deploys; the Gulf region preference is dropped for simplicity |
| Facts path works when the LLM is down | Also works when the embedding API is down (trigram fallback) | NFR8 had a hidden dependency on the embedding API |
| Speech provider open | ElevenLabs (subject to the Gulf Arabic test) | Most natural voices; one provider for both directions |
| iOS "test build" | iOS demonstrated through Expo Go unless an Apple Developer account is bought | TestFlight requires a paid account |
| FR15 notice mentions the cloud AI provider | Notice names every outside service: Anthropic, DeepInfra, Pinecone, ElevenLabs, and the hosts Supabase, Render and Vercel | Student text and voice audio are also processed by these services outside Bahrain (PDPL [25]) |
| Reranker not named | `bge-reranker-v2-m3` through Pinecone Inference, added in Semester 2; the Semester 1 proof of concept runs without reranking | Multilingual (Arabic and English), same model family as BGE-M3, no model to run on our server; DeepInfra does not offer this model. Deferring it keeps Semester 1 on the core path, and the proof of concept gives a baseline to measure the reranker against |
| Evidence gate in v2: weak evidence led to a follow-up question | Weak evidence leads to a referral; only a missing profile field leads to a follow-up | Matches FR3 and FR5 as written in Chapter IV |
| No audit trail of staff edits | `audit_log` table filled by database triggers, with the acting staff member passed from FastAPI in a transaction setting | Staff changes to answers can be traced and reversed, including deletes and role changes; supports NFR9 and the OWASP controls |
| Hybrid search done in Python | `hybrid_search()` SQL function | One database round trip instead of two; easier to test and to time with `EXPLAIN ANALYZE` |
| Passages stored in English and Arabic | Passages stored in English only; the Arabic question is embedded as is for dense search and translated to English (`question_en`) for full-text search; Arabic answers are written from the English text | AUBH publishes in English only. Machine-translated passages could carry wrong dates, amounts or terms into the evidence, and would need reviewing. Translating the question also turns Gulf dialect into standard terms. Facts, which are shown word for word, stay hand-written in both languages |
| `messages.query_log_id` linked chat history to the anonymous log | Link removed; ratings use the `log_id` from the `final` event; `query_logs` keeps the date only | The link, or an exact timestamp, would let a signed-in student's questions be traced in `query_logs`, breaking NFR5 |
| Facts matched only the current term | Facts from the current and next term, chosen by the term the student names or by the next upcoming date | Students ask about next term's deadlines before it starts (for example Spring add/drop in December) |
| Faris animated in Rive in Semester 1 | Mascot logic and API built now; visuals deferred to Semester 2 behind a `MascotSlot` component | Keeps Semester 1 on the core question-and-answer path; the character can be added without changing other code |
| Knowledge base from 8 web pages and PDFs | 67 documents: the 13 undergraduate catalogs with their course lists, the course descriptions, the policies, the guides and the main student pages | Students ask about courses, electives and prerequisites, and these are only in the catalogs. On 100 questions written from the documents, the search reached the answer for 31 before and 99 after; on 40 new questions, for 10 before and 37 after |
| Catalog PDFs read as plain text | Course tables read into checked CSV files, one passage for each group of courses and for each course | Plain text mixed up the columns of the tables, so credits and prerequisites stood next to the wrong course |
| One search for every major | Passages carry their major, and each major in the question gets its own search | The 13 catalogs say similar things in similar words |
| A question is answered in full or referred | Faris answers the part he knows and says what is missing, with an office when it can settle it | Students were sent to an office too often |
| Every line needs a source | At most two lines without facts may stand without one, and they are checked for claims | Room for a natural voice without room for invented facts |
| A line that fails the Citation Checker ends the answer | Only the first one does; later ones are left out and logged | One bad line in a list of 20 courses took the rest of the list away |
| Wireframes and prototype in Figma | Wireframes and mockups in the Design canvas; the clickable prototype is the real web app on mock data | Figma's free plan does not allow enough AI-assisted edits; building the prototype as the real app avoids doing every screen twice |

---

## 12. Open items

- R1 (Semester 2): reranker provider. Planned: `bge-reranker-v2-m3` through Pinecone Inference, since DeepInfra's public reranker list did not include it on 19 December 2026. Alternative: Qwen3-Reranker-0.6B on DeepInfra. Decide by comparing both on the practice question set against the Semester 1 baseline (Hana).
- Embeddings: `BAAI/bge-m3` on DeepInfra chosen; DeepInfra account and `DEEPINFRA_API_KEY` set up by Hana.
- Arabic retrieval: if the proof of concept shows Arabic or Gulf dialect questions clearly below the NFR1 targets because the right passage is not found, add reviewed Arabic passages in Semester 2 (Hana).
- `data/glossary.csv` (`term_en`, `term_ar`): first version with the AUBH terms used in the facts, before the Arabic facts are written (Hana).
- Section owners in Section 8 differ from the PR4 outline document for V.7.1, V.8.1, V.8.3 (now Hamza) and V.10, V.11 (now Hana). Both confirm before writing.
- Database backups: confirm what the Supabase plan includes; if none, add a scheduled `pg_dump` in GitHub Actions.
- PR4 due date: **[confirm]**.
- Catalog of the year a student entered: Faris uses the newest catalog (2026-2027; Accounting & Technology 2025-2026) and names its year. Older catalogs are not loaded.
- To ask AUBH: the prerequisites on page 74 and the study plan on page 76 of the Multimedia Design catalog, the student housing prices, and the most credits in a semester (18 or 19). See `data/README.md`.
- The reranker has little left to fix. Tested on 20 December 2026 with `bge-reranker-v2-m3` on the 40 fresh questions: with it the search reaches the answer for 35 (3 passages) and 38 (5 passages), without it for 32 and 37, and without it for 39 with 10 passages. Decide in Semester 2 whether it is worth its cost and waiting time (Hana).
- A limit on questions from guests, because every question costs credit.
- Arabic and English ElevenLabs voices (after the Gulf Arabic test).
- Apple Developer account: yes or no.
- Mascot look and technology (Semester 2).
- New references added after [28]: none yet.
- Multi-university support: out of scope for now (AUBH only, no `institution_id`). Mentioned as future work in V.8.6 for the ITEX pitch.
