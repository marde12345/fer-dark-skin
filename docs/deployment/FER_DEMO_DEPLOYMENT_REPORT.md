# FER expression demo: deployment report (2026-11-25)

- **URL:** https://fer.103-150-191-108.sslip.io/ , Caddy basic auth with the existing accounts `marde` and `demo` (existing hashes, no new credentials). No account for Pak Fadhil yet.
- **Backup before any change:** `/srv/backups/deploy/pre-fer-20261125-082645/` (Caddy config, portal/admin/library, Face Embedding and S2 Reviewer build and data, container/image/port state). 9/9 SHA-256 OK, all archives readable, 343 MB, root-only. A partial earlier attempt `pre-fer-20261125-082552` (no checksum file) is also present and can be deleted.
- **Service:** `/srv/fer-demo/build` (this folder's `Dockerfile`, `compose.yaml`), image `fer-demo:1`, container `fer-demo-fer-demo-1`, UID 10003, published on 127.0.0.1:8790 only, read-only root filesystem, all capabilities dropped, no-new-privileges, 1.5 CPU, 1.5 GiB memory. Models and the ArcFace + LR demo checkpoint are mounted read-only from `/srv/fer-demo/models` (750 root:10003), not in the image and not web-served. Server flags: `--no-reid --per-user`.
- **Configurations shown:** HSEmotion Original, HSEmotion Enhanced contrast (CLAHE), ArcFace Original (ArcFace + LR demo checkpoint fit on the 135 round-1 crops, labeled as such in the page). ArcFace + CLAHE disabled (never evaluated). Re-identification off.
- **Code changes (local, uncommitted):** `tools/expression_monitor/engine.py` (`reid_enabled` switch), `server.py` (`SessionPool` per authenticated user, `--host`, `--no-reid`, `--per-user`), `static/app.js` (shows re-ID status), `tests/test_expression_monitor.py` (updated and new tests). 48/48 tests pass.
- **Caddy:** one `fer.` site block appended to `/etc/caddy/Caddyfile.template`, rendered with `caddy-render`. Existing blocks byte-identical to the backup. Headers: HSTS, nosniff, no-referrer, `camera=(self)`. Request body limit 4 MB. `X-Remote-User` is overwritten by Caddy.

## Verification
| Check | Result |
|---|---|
| Unauthenticated, from the internet | 401 on `/`, static files, every API route, POST routes, unknown paths. Wrong password 401. Forged `X-Remote-User` 401 |
| TLS | Let's Encrypt `CN=fer.103-150-191-108.sslip.io`, valid to 2027-02-23. HTTP 308 to HTTPS |
| Ports | 8790, 8780, 8766, 2019 closed from outside |
| Authenticated through the public URL (temporary `fer-test` login, removed and shredded afterwards, 401 after removal) | Page 200, `/api/status` 200 with all three configurations loaded. POST `/api/frame` reached the app and was handled for that user. Impersonating `marde` with a valid login did not affect `marde`'s session |
| In container | Synthetic frame processed in 0.77 s, re-ID reported off, separate sessions per user |
| Existing services | Face Embedding and S2 Reviewer containers not restarted, healthy, still 401 unauthenticated. Portal 200 |
| Resources | fer-demo about 0.5 GiB of 1.5 GiB idle |

## Not done
- Real-camera test in a browser (needs a person with a camera and a login).
- An account for Pak Fadhil (create the bcrypt hash interactively, add a placeholder line and a user line, run `caddy-render`, reload).
- Label Studio is not deployed.
- Portal FER card still says "Coming later".
- Note for future template edits: do not run `caddy-render` under `umask 077`; the rendered file then becomes unreadable to the `caddy` user and validation fails.

## Update 2026-12-01: landmark display
- **Change:** the engine now also loads InsightFace `landmark_3d_68` and returns 68 normalised points per visible face (`tracks[].landmarks`). The page draws them, with a "Show landmarks" toggle for webcam and for video files. They are for display only and are not used by any expression model. Video-file input already existed and is unchanged.
- **Files:** `tools/expression_monitor/engine.py`, `static/index.html`, `static/app.js`, tests in `tests/test_expression_monitor.py` and `tests/test_expression_monitor_ui.py` (50/50 pass locally). Local backup: `docs/_backup_2026-12-01_landmark_demo/`.
- **Server:** backup `/srv/backups/deploy/pre-fer-landmark-20261201-012121/` (build tarball, old image id, model listing, SHA256SUMS). `1k3d68.onnx` added to `/srv/fer-demo/models/home/.insightface/models/buffalo_l/` (root:10003, 640). New image `fer-demo:2`; `fer-demo:1` kept for rollback (set `image: fer-demo:1` in `compose.yaml` and run `docker compose up -d`).
- **Checks:** container healthy, all three models plus `landmark_3d_68` load with no errors, the new page is served, the public URL still returns 401 without login, the other services were not restarted, memory 650 MiB of 1.5 GiB.
- **Not done:** a browser test through the public URL with a real camera or video.
