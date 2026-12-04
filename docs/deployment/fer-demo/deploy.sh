#!/usr/bin/env bash
# Deploy the Expression Monitor demo (tools/expression_monitor) to tesis-vps.
#
# What it does, in order:
#   1. runs the demo tests locally and stops if any fail
#   2. backs up the current build folder, compose file and image id on the VPS
#   3. uploads the app files and the demo checkpoints (models stay outside the image, mounted read-only)
#   4. builds a new image tag, restarts the container, keeps the previous tag for rollback
#   5. waits for the health check and prints which model configurations loaded
#
# Usage (from the repository root):
#   bash docs/deployment/fer-demo/deploy.sh fer-demo:4
# Rollback (on the VPS):
#   cd /srv/fer-demo/build && sudo sed -i 's/image: fer-demo:.*/image: <old tag>/' compose.yaml && sudo docker compose up -d
set -euo pipefail

TAG="${1:?usage: deploy.sh <image tag, e.g. fer-demo:4>}"
HOST=tesis-vps
REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$REPO"

APP_FILES=(
  src/fer_dataset/__init__.py src/fer_dataset/shared/__init__.py src/fer_dataset/shared/clahe.py
  tools/expression_monitor/README.md tools/expression_monitor/configs.py tools/expression_monitor/engine.py
  tools/expression_monitor/history.py tools/expression_monitor/inclusive.py tools/expression_monitor/reid.py
  tools/expression_monitor/reid_calibration.json tools/expression_monitor/server.py
  tools/expression_monitor/summary.py tools/expression_monitor/tracker.py
  tools/expression_monitor/static/app.js tools/expression_monitor/static/index.html
  tools/expression_monitor/static/style.css
)
ARTIFACTS=(
  tools/realtime_demo/artifacts/arcface_lr_demo_model.joblib
  tools/realtime_demo/artifacts/arcface_lr_demo_model_metadata.json
  tools/realtime_demo/artifacts/inclusive_expression_head_demo.npz
  tools/realtime_demo/artifacts/inclusive_expression_head_demo.json
)

echo "== 1. local tests"
.venv/bin/python -m pytest -q tests/test_expression_monitor.py

echo "== 2-3. upload"
STAGE="fer-demo-stage-$(date +%Y%m%d-%H%M%S)"
tar -czf - "${APP_FILES[@]}" "${ARTIFACTS[@]}" | ssh "$HOST" "mkdir -p ~/$STAGE && tar -xzf - -C ~/$STAGE"

ssh "$HOST" bash -s -- "$STAGE" "$TAG" <<'REMOTE'
set -euo pipefail
STAGE="$HOME/$1"; TAG="$2"; BUILD=/srv/fer-demo/build; ART=/srv/fer-demo/models/artifacts
BK="/srv/backups/deploy/pre-fer-demo-$(date +%Y%m%d-%H%M%S)"
sudo -n mkdir -p "$BK"
sudo -n tar -czf "$BK/build.tgz" -C "$BUILD" .
sudo -n tar -czf "$BK/artifacts.tgz" -C "$ART" .
sudo -n docker inspect --format '{{.Config.Image}} {{.Image}}' fer-demo-fer-demo-1 | sudo -n tee "$BK/image.txt" >/dev/null
sudo -n sh -c "cd '$BK' && sha256sum *.tgz image.txt > SHA256SUMS"
sudo -n chmod -R go-rwx "$BK"
echo "backup: $BK"

sudo -n cp -r "$STAGE/src" "$STAGE/tools" "$BUILD/app/"
sudo -n rm -rf "$BUILD/app/tools/realtime_demo"            # checkpoints are mounted, never baked into the image
sudo -n install -o root -g 10003 -m 640 "$STAGE"/tools/realtime_demo/artifacts/* "$ART/"
rm -rf "$STAGE"

cd "$BUILD"
sudo -n sed -i "s/^    image: fer-demo:.*/    image: $TAG/" compose.yaml
sudo -n docker compose build -q
sudo -n docker compose up -d
for i in $(seq 1 40); do
  s=$(sudo -n docker inspect --format '{{.State.Health.Status}}' fer-demo-fer-demo-1)
  [ "$s" = healthy ] && break; sleep 5
done
echo "container: $s ($TAG)"
sudo -n docker exec fer-demo-fer-demo-1 python -c "
import json, urllib.request
d = json.load(urllib.request.urlopen('http://127.0.0.1:8790/api/status', timeout=10))
for c in d['configurations']: print(' ', c['id'], 'OK' if c['available'] else 'off: ' + str(c['unavailable_reason']))"
[ "$s" = healthy ]
REMOTE
echo "== done: $TAG"
