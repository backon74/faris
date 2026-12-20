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
./setup.sh        # once: packages, keys, database and knowledge base
./dev.sh          # backend on http://localhost:8000, web app on http://localhost:3000
./dev.sh --mock   # only the web app, on its mock API (no setup or keys needed)
```

`./setup.sh` needs Node 22 and Python 3.12 or newer. It asks for the values below, checks that they work, and saves them in `backend/.env` and `web/.env.local`, which git ignores. Run it again at any time: finished steps are skipped.

| Value | Where it comes from |
|---|---|
| Project URL, publishable key, database address | A [Supabase](https://supabase.com) project. Each team member can use their own free project |
| `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, or `DEEPINFRA_API_KEY` | The embeddings: [Cloudflare Workers AI](https://dash.cloudflare.com) (free, no card) or [DeepInfra](https://deepinfra.com) (needs a balance) |
| `ANTHROPIC_API_KEY` | [platform.claude.com](https://platform.claude.com), for understanding questions and writing answers |

`ELEVENLABS_*` in `backend/.env` is optional: without it the microphone is unavailable and answers are read with the browser's voice.

**Publish the facts.** Faris does not use drafts. Someone who reads Arabic checks them one by one with:

```bash
cd backend && .venv/bin/python -m scripts.check_facts "Your Name"
```

**Staff dashboard.** Create an account in the app, run `./setup.sh --admin your@email`, then sign out and in again and open http://localhost:3000/admin.

The steps by hand are in [backend/README.md](backend/README.md), [supabase/README.md](supabase/README.md) and [web/README.md](web/README.md).

### Put it online

```bash
./deploy.sh                 # backend on Render, web app on Vercel
./deploy.sh yourdomain.me   # the same, with your own domain
```

Every step, from the accounts to the domain, is in [docs/deployment.md](docs/deployment.md).

### Keys

`./setup.sh` turns on a check that stops a commit with a key or an `.env` file in it (`.githooks/pre-commit`). To turn it on without the script: `git config core.hooksPath .githooks`.

The web app keeps its mock API (`web/app/api/v1`, `web/mocks`) for `--mock`, the Playwright tests and demos without keys. `./dev.sh` points it at the backend through `NEXT_PUBLIC_API_BASE_URL`, so `.env.local` does not change.

## Team

| Member | Role |
|---|---|
| Hana Wahban | AI and backend |
| Hamza Alkhaldi | Frontend, mobile app and mascot |
