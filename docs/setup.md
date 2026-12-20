# Set up Faris on your computer

## Run the whole app on your computer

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

The steps by hand are in [backend/README.md](../backend/README.md), [supabase/README.md](../supabase/README.md) and [web/README.md](../web/README.md).

## Put it online

```bash
./deploy.sh                 # backend on Render, web app on Vercel
./deploy.sh yourdomain.me   # the same, with your own domain
```

Every step, from the accounts to the domain, is in [deployment.md](deployment.md).

## Run the tests

```bash
(cd backend && .venv/bin/pytest)   # the database tests also need TEST_DATABASE_URL, see ../backend/README.md
(cd web && npm run typecheck && npm run lint && npm test)
(cd shared && npm test)
```

The database tests are in [supabase/README.md](../supabase/README.md).

## Keys

`./setup.sh` turns on a check that stops a commit with a key or an `.env` file in it (`.githooks/pre-commit`). To turn it on without the script: `git config core.hooksPath .githooks`.

The web app keeps its mock API (`web/app/api/v1`, `web/mocks`) for `--mock`, the Playwright tests and demos without keys. `./dev.sh` points it at the backend through `NEXT_PUBLIC_API_BASE_URL`, so `.env.local` does not change.
