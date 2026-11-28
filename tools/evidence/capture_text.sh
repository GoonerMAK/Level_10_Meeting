#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../env.sh"

RAW="$REPO_ROOT/tools/evidence/raw"
mkdir -p "$RAW"
PYTEST_FLAGS=(-v --no-header -p no:randomly -p no:cacheprovider --color=no)

capture_tests() {
  local file="$1"
  shift
  (
    cd "$SERVER_DIR"
    printf '$ uv run pytest'
    for arg in "$@"; do
      if [[ "$arg" == *" "* ]]; then printf ' "%s"' "$arg"; else printf ' %s' "$arg"; fi
    done
    echo
    uv run pytest "${PYTEST_FLAGS[@]}" "$@" 2>&1 | grep -E "PASSED|FAILED|ERROR|passed|failed"
  ) > "$RAW/$file"
}

capture_tests clock.txt tests/test_clock.py -k "counts_run_time or restarted_server or never_moves_back"
capture_tests autoend.txt tests/test_live.py -k "nobody or short_drop or anyone_connected"
capture_tests issues.txt tests/test_issues.py -k "clicks_at_once or mid_click"
capture_tests idem.txt tests/test_idempotency.py

psql_indexes() {
  echo "\$ psql -c '\\d $1'"
  docker compose -p "${COMPOSE_PROJECT:-level10-evidence}" exec -T db psql -U level10 -d level10 -c "\\d $1" | sed -n '/Indexes:/,/^[A-Z][a-z]/p' | grep -v -E "^(Check|Foreign|Referenced)"
}

{ psql_indexes issues; echo; psql_indexes meetings; } > "$RAW/index.txt"
