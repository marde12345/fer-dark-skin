#!/usr/bin/env bash
# Double-click in Finder (or run in Terminal) to start the Expression Monitor on this laptop.
# Same models as the VPS demo. Builds the inclusive expression checkpoint first if it is missing
# (needs the restricted data folder). Opens http://localhost:8770 when the server is ready. Ctrl+C stops it.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO"
PORT="${1:-8770}"
if [ ! -f tools/realtime_demo/artifacts/inclusive_expression_demo_model.joblib ]; then
  .venv/bin/python -B docs/dataset_expansion/build_inclusive_expression_demo_2026-12-04.py collected_2026-12-03_2350
fi
( for i in $(seq 1 60); do curl -s -m 2 "http://localhost:$PORT/api/status" >/dev/null && { open "http://localhost:$PORT"; break; }; sleep 2; done ) &
exec .venv/bin/python -B tools/expression_monitor/server.py --port "$PORT"
