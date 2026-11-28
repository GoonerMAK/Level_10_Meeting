#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

export COMPOSE_PROJECT=level10-evidence
export WEB_PORT="${EVIDENCE_WEB_PORT:-3010}"
export API_PORT="${EVIDENCE_API_PORT:-8010}"
compose=(docker compose -p "$COMPOSE_PROJECT")

trap '"${compose[@]}" down --volumes --remove-orphans' EXIT

"${compose[@]}" up --build --detach
curl --fail --silent --retry 30 --retry-delay 2 --retry-all-errors "http://localhost:$API_PORT/docs" > /dev/null
curl --fail --silent --retry 30 --retry-delay 2 --retry-all-errors "http://localhost:$WEB_PORT/sign-in" > /dev/null

bash tools/evidence/capture_text.sh
pnpm --dir web install --frozen-lockfile > /dev/null
API_URL="http://localhost:$API_PORT" WEB_URL="http://localhost:$WEB_PORT" NODE_PATH="$PWD/web/node_modules" \
  node tools/evidence/make_cards.cjs "$@"
