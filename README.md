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

- **Web app:** see [web/README.md](web/README.md). It runs on mock data, with no keys needed.

Instructions for the other parts will be added as they are built.

## Team

| Member | Role |
|---|---|
| Hana Wahban | AI and backend |
| Hamza Alkhaldi | Frontend, mobile app and mascot |
