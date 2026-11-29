#!/usr/bin/env bash
#
# Daily incremental update and validation.
#
# The lock prevents two cron runs from writing DuckDB at the same time.
# Logs are written by cron redirection; this script prints to stdout/stderr.

set -uo pipefail

export TZ="${TZ:-Asia/Shanghai}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f "$ROOT/.venv/bin/activate" ]; then
    # shellcheck disable=SC1091
    source "$ROOT/.venv/bin/activate"
fi

mkdir -p "$ROOT/workspace/logs"
LOCK_FILE="$ROOT/workspace/logs/update.lock"

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] another update is running; exit" >&2
    exit 1
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] update start"
python -m ashare.cli update "$@"
update_rc=$?

echo "[$(date '+%Y-%m-%d %H:%M:%S')] validate start"
python -m ashare.cli validate
validate_rc=$?

echo "[$(date '+%Y-%m-%d %H:%M:%S')] update_rc=$update_rc validate_rc=$validate_rc"

if [ "$update_rc" -ne 0 ]; then
    exit "$update_rc"
fi
exit "$validate_rc"
