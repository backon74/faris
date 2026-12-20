#!/usr/bin/env bash
# Sets up Faris from a fresh copy of the repository: packages, keys and the
# database. Run it again at any time: finished steps are skipped.
#
#   ./setup.sh                        # everything, then start with ./dev.sh
#   ./setup.sh --admin you@mail.com   # give an account the admin role
set -euo pipefail
cd "$(dirname "$0")"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
stop() { printf '\n%s\n' "$*" >&2; exit 1; }

if [[ "${1:-}" == "--admin" ]]; then
  [[ -n "${2:-}" ]] || stop "Give the email of the account: ./setup.sh --admin you@mail.com"
  cd backend && exec .venv/bin/python -m scripts.setup_check admin "$2"
fi

say "1 of 5  Programs"
command -v node >/dev/null && [[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 22 ]] ||
  stop "Install Node 22 or newer from https://nodejs.org, then run ./setup.sh again."
python=""
for name in python3.12 python3.13 python3.14 python3; do
  if command -v "$name" >/dev/null && "$name" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then
    python="$name"
    break
  fi
done
[[ -n "$python" ]] || stop "Install Python 3.12 from https://www.python.org/downloads, then run ./setup.sh again."
echo "Node $(node -v), $("$python" --version)"

say "2 of 5  Packages"
[[ -x backend/.venv/bin/python ]] || "$python" -m venv backend/.venv
(cd backend && .venv/bin/pip install -q --disable-pip-version-check -e ".[dev]")
# npm ls fails when a package is missing or older than package.json asks for.
npm --prefix web ls --depth=0 >/dev/null 2>&1 || npm --prefix web ci --no-fund --no-audit
git config core.hooksPath .githooks 2>/dev/null || true   # stops commits that contain a key
echo "Done"

# ask FILE KEY "what it is": asks only when FILE has no value for KEY yet.
# What is typed is hidden and is written only to FILE, which git ignores.
ask() {
  local file="$1" key="$2" value
  touch "$file"
  chmod 600 "$file"
  if grep -qE "^$key=.+" "$file"; then
    echo "$key is set"
    return
  fi
  printf '%s\n  %s: ' "$3" "$key"
  read -rs value
  echo
  value="$(printf '%s' "$value" | tr -d '[:space:]')"
  [[ -n "$value" ]] || stop "$key is needed. Run ./setup.sh again when you have it."
  grep -vE "^$key=" "$file" >"$file.tmp" || true
  printf '%s=%s\n' "$key" "$value" >>"$file.tmp"
  mv "$file.tmp" "$file"
  chmod 600 "$file"
}

say "3 of 5  Keys (what you paste stays hidden, and is saved only on this computer)"
ask backend/.env SUPABASE_URL "Supabase > Project Settings > Data API: the project URL, https://....supabase.co (without /rest/v1/)"
ask web/.env.local NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY "Supabase > Project Settings > API Keys: the publishable key (sb_publishable_...)"
ask backend/.env DATABASE_URL "Supabase > Connect > Session pooler: the address, with your database password in place of [YOUR-PASSWORD]"
if ! grep -qE '^(DEEPINFRA_API_KEY|CLOUDFLARE_API_TOKEN)=.+' backend/.env; then
  echo "The search model runs on DeepInfra (needs a balance) or on Cloudflare (free, no card)."
  read -rp "  Type d for DeepInfra, or press Enter for Cloudflare: " host
  [[ "$host" != [dD]* ]] || ask backend/.env DEEPINFRA_API_KEY "deepinfra.com > API keys"
fi
if ! grep -qE '^DEEPINFRA_API_KEY=.+' backend/.env; then
  ask backend/.env CLOUDFLARE_API_TOKEN "dash.cloudflare.com > Workers AI > Use REST API > Create a Workers AI API Token"
  ask backend/.env CLOUDFLARE_ACCOUNT_ID "The same page: Account ID"
fi
ask backend/.env ANTHROPIC_API_KEY "platform.claude.com > API keys"
url="$(sed -n 's/^SUPABASE_URL=//p' backend/.env)"
grep -qE '^NEXT_PUBLIC_SUPABASE_URL=.+' web/.env.local || echo "NEXT_PUBLIC_SUPABASE_URL=$url" >>web/.env.local
(cd backend && .venv/bin/python -m scripts.setup_check keys)

say "4 of 5  Database"
if (cd backend && .venv/bin/python -m scripts.setup_check database); then
  echo "The tables are there already"
else
  npx --yes supabase@3 db push --db-url "$(sed -n 's/^DATABASE_URL=//p' backend/.env)" --include-seed --yes
fi

say "5 of 5  Knowledge base"
[[ -f data/sources/pages/course-descriptions.md ]] || (cd backend && .venv/bin/python -m scripts.collect)
(cd backend && .venv/bin/python -m scripts.ingest)
(cd backend && .venv/bin/python -m scripts.setup_check facts)

say "Ready. Start Faris with ./dev.sh, then open http://localhost:3000"
cat <<'TEXT'
Two settings to change once in the Supabase dashboard:
  - Authentication > Sign In / Providers > Email: turn off "Confirm email", so a new account works at once.
  - Authentication > Hooks > Customize Access Token: turn on public.custom_access_token_hook (staff roles).
To put Faris online: ./deploy.sh (docs/deployment.md).
For the staff dashboard: create an account in the app, then run ./setup.sh --admin your@email
and sign in again.
TEXT
