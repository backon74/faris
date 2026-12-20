# Web app

Next.js app for students, with the staff dashboard under `/admin`.

## Run it

Needs Node 22 or newer.

```bash
cd web
npm install
npm run dev
```

Open http://localhost:3000. No keys or settings are needed: the app uses the mock API in `app/api/v1`.

| Command | What it does |
|---|---|
| `npm run dev` | Starts the app and reloads on every change |
| `npm run build` | Production build |
| `npm run lint`, `npm run typecheck` | Code checks |
| `npm test` | Playwright tests (run `npx playwright install chromium` once first) |

## What works

Everything runs on the mock API, in English and Arabic (right to left).

| Part | What to try |
|---|---|
| Notice | Shown before the first question (FR15). Read it again with "About this AI" in the chats panel |
| Fact answer | "When does add/drop end?" |
| Answer from documents | "How can I pay my tuition?" The text is streamed. With two or more documents, each number leads to its source |
| Who Faris is | "Who is Faris?" |
| Follow-up question | "How many credits do I need to graduate?" Tap a major, type one, or skip |
| Referral | "Can I work part time on my student visa?" |
| Error | Stop the server and ask a question |
| Voice | Hold the microphone button or Space, or tap once to start and once to finish. "Listen" reads an answer aloud |
| Account | Sign in with any email and password to see saved chats and the profile. The mock has no real accounts |

The mock knows only the answers in `mocks/answers.ts`. For any other question it gives a referral.

## Connect the backend

`./dev.sh` in the repository root starts the backend and this app together, already connected (see [docs/setup.md](../docs/setup.md)). To connect by hand:

1. Set `NEXT_PUBLIC_API_BASE_URL` in `.env.local`, for example `http://localhost:8000/api/v1`, and restart.
2. Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (see `.env.example`). With the real API, `lib/session.ts` signs in with Supabase Auth (email and password) and sends the access token to the backend; with the mock it signs in locally. No other file knows how sign-in works.
3. The backend allows requests from `localhost:3000` and the Vercel addresses (CORS), with the headers `Authorization` and `Content-Type`.

"Create an account" on the sign-in screen calls Supabase sign-up. When the project requires email confirmation, the student confirms by email, then signs in. The sign-in screen says what went wrong, and the full error is in the browser console. `NEXT_PUBLIC_SUPABASE_URL` is the project address; `/rest/v1/` at its end is ignored.

The app follows Section 5 of the design contract (v4.1), and `tests/chat.spec.ts` checks it:

- A fact card shows `final.headline` large, then `final.answer`.
- Citation markers are `[P1]`, `[P3]`. On screen they are numbered 1, 2, 3 in the order they first appear, which is the order of `final.sources`.
- When the Citation Checker stops an answer, `final.answer` equals the streamed text, and the referral card starts with "For the rest of this answer, please contact:".
- The `conversation_id` of the first `final` is sent with every later question of the chat.
- The chats panel lists `GET /me/conversations` and opens a chat with `GET /me/conversations/{id}`.

## Where things are

| Path | Contents |
|---|---|
| `app/api/v1/` | Mock API with the events and fields of contract Section 5 |
| `mocks/` | Answers of the mock, checked on aubh.edu.bh, and saved chats |
| `lib/` | API client, chat, recorder, speech and motion helpers |
| `components/chat/` | Chat screens |
| `components/account/` | Notice, sign-in and profile |
| `components/stage/` | The canopy and the star, drawn with three.js. `star.ts` holds the movement for each mascot state |
| `components/mascot/` | `MascotProvider` (state) and `MascotSlot` (empty until Semester 2) |
| `public/scene/` | The canopy from two places, modeled in Blender from photos of the campus |
| `../shared/` | API types, interface text and the mascot state machine |

## Motion

The page moves only to show a change. The star opens and closes slowly, behind a soft blur, while Faris thinks, moves with the voice while the student or Faris talks, and flies to the answer when it is ready. With "reduce motion" turned on in the system settings, things fade instead of move. Without WebGL, the page shows a still picture and the flat logo.
