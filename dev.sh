#!/usr/bin/env bash
# Runs the whole app on this computer: the FastAPI backend on :8000 and the
# web app on :3000, connected to each other. Ctrl+C stops both.
#
#   ./dev.sh          # the real backend (needs backend/.env and web/.env.local)
#   ./dev.sh --mock   # only the web app, on its mock API (no keys needed)
set -euo pipefail
cd "$(dirname "$0")"

if [[ "${1:-}" == "--mock" ]]; then
  exec npm --prefix web run dev
fi

missing=()
[[ -x backend/.venv/bin/uvicorn ]] || missing+=("backend/.venv (see backend/README.md, Setup)")
[[ -f backend/.env ]] || missing+=("backend/.env (copy backend/.env.example)")
[[ -f web/.env.local ]] || missing+=("web/.env.local with the NEXT_PUBLIC_SUPABASE_ values (see web/.env.example)")
[[ -d web/node_modules ]] || missing+=("web/node_modules (run npm install in web/)")
if (( ${#missing[@]} )); then
  printf 'Missing:\n' >&2
  printf '  - %s\n' "${missing[@]}" >&2
  exit 1
fi

trap 'kill 0' EXIT INT TERM

(cd backend && .venv/bin/uvicorn app.main:app --factory --reload --port 8000) &
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npm --prefix web run dev -- -p 3000 &

if ! grep -qE '^ELEVENLABS_API_KEY=.+' backend/.env; then
  echo "Voice: no ElevenLabs key, so the browser's own voice reads the answers and the microphone is off."
  echo "       A 503 for /speech in this window is expected and breaks nothing."
fi
echo "Backend: http://localhost:8000/docs   Web app: http://localhost:3000"
wait
