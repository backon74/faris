#!/usr/bin/env bash
# Puts Faris online: the backend on Render and the web app on Vercel, with the
# database and the keys that ./setup.sh prepared. Run it again at any time to
# publish the newest version of main. The steps are in docs/deployment.md.
#
#   ./deploy.sh                 # free addresses: ....vercel.app and ....onrender.com
#   ./deploy.sh yourdomain.me   # the same, and your own domain
set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -x backend/.venv/bin/python || ! -f backend/.env || ! -f web/.env.local ]]; then
  echo "Run ./setup.sh first." >&2
  exit 1
fi
cd backend && exec .venv/bin/python -m scripts.deploy "$@"
