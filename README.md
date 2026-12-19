# Faris

Faris is a bilingual AI assistant that answers AUBH students' questions in English and Arabic, including Gulf dialect and mixed Arabic-English. It answers from verified AUBH information, shows the source and last-verified date of every answer, and refers students to the right office when it is unsure.

This is our capstone project (COSC 499A/B) at the American University of Bahrain, supervised by Dr. Bara Alalawsh.

## How it works

- **Facts first:** exact facts that change often (office hours, fees, deadlines, opening times) are answered directly from a verified facts table, without a language model.
- **Grounded answers:** other questions are answered only from retrieved AUBH passages (retrieval-augmented generation), with a citation for every point.
- **Referral:** when the evidence is weak, or a question is out of scope, legal, visa-related or personal, Faris refers the student to the responsible office.
- **Optional profile:** students can add details such as nationality, residency or major to get personalized answers.
- **Staff dashboard:** office staff update facts and documents and review unanswered questions without writing code.
- **Faris the mascot:** an original young Arabian horse whose animation shows what the system is doing (idle, listening, thinking, answering, unsure).

## Repository structure

| Folder | Contents |
|---|---|
| `backend/` | FastAPI backend: answering pipeline, API, database access |
| `web/` | Next.js web app and admin dashboard |
| `mobile/` | React Native (Expo) app for Android and iOS |
| `shared/` | TypeScript shared by the web and mobile apps: API types, interface text, mascot states |
| `data/` | Source list, data loading scripts and the knowledge base build |
| `docs/` | Design documents, meeting log and report figures |

## Tech stack

| Area | Tool |
|---|---|
| Web app | Next.js (React) |
| Mobile app | React Native with Expo |
| Mascot animation | Rive |
| Backend | FastAPI (Python) |
| Database | PostgreSQL + pgvector |
| Embeddings | BGE-M3 |
| Language models | Cloud LLM API (a small model for rewriting questions, a larger model for answers) |
| Speech | Cloud speech-to-text and text-to-speech |
| Answer evaluation | RAGAS |
| Testing | Pytest, Playwright |
| CI and planning | GitHub Actions, GitHub Issues and Projects |

## Workflow

- Work is planned in two-week sprints. Every requirement (FR1 to FR17, NFR1 to NFR11) is an issue with a priority, an owner and a sprint milestone.
- Each feature is built on its own branch and merged into `main` only through a pull request that the other team member has reviewed and that passes all automated tests.
- `main` is tagged at the end of every sprint.
- Passwords and API keys are never committed. Use a local `.env` file (ignored by git).

## Setup

### Run the whole app on your computer

```bash
./dev.sh          # backend on http://localhost:8000, web app on http://localhost:3000
./dev.sh --mock   # only the web app, on its mock API (no keys needed)
```

`./dev.sh` needs, once:

1. **Backend:** `cd backend && python3.12 -m venv .venv && .venv/bin/pip install -e ".[dev]"`, then `cp .env.example .env` and fill in `DATABASE_URL`, `SUPABASE_URL`, `DEEPINFRA_API_KEY` and `ANTHROPIC_API_KEY`. `ELEVENLABS_*` is optional: without it the microphone is unavailable and answers are read with the browser's voice. See [backend/README.md](backend/README.md).
2. **Database:** the Supabase project with the migrations and data loaded. See [supabase/README.md](supabase/README.md) and "Load the knowledge base" in the backend README.
3. **Web app:** `cd web && npm install`, and `web/.env.local` with `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. See [web/README.md](web/README.md).

The web app keeps its mock API (`web/app/api/v1`, `web/mocks`) for `--mock`, the Playwright tests and demos without keys. `./dev.sh` points it at the backend through `NEXT_PUBLIC_API_BASE_URL`, so `.env.local` does not change.

To get an admin account: sign up in the app, then run in the Supabase SQL editor:

```sql
insert into public.user_roles (user_id, role)
select id, 'admin' from auth.users where email = 'your-email';
```

Sign out and in again so the token carries the role.

## Team

| Member | Role |
|---|---|
| Hana Wahban | AI and backend |
| Hamza Alkhaldi | Frontend, mobile app and mascot |
