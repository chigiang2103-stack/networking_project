#!/bin/sh
# Run from anywhere; loads server/.env, migrates, serves on 127.0.0.1:8000 (Caddy fronts it).
cd "$(dirname "$0")" || exit 1
PATH="$PWD/../.venv/bin:$PATH"  # use the repo venv when present
_origin=$OGK_ORIGIN  # an OGK_ORIGIN given on the command line wins over .env (dev: http://localhost:3000)
set -a; . ./.env; set +a
[ -n "$_origin" ] && OGK_ORIGIN=$_origin
: "${OGK_ORIGIN:=https://ogk.lab}"; export OGK_ORIGIN
alembic upgrade head && exec uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
