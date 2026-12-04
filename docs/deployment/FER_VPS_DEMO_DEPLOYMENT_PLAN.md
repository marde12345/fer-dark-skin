# FER expression demo and review tool on the VPS: findings and proposal

Status: **proposal only. Nothing has been deployed, installed, or changed on the VPS.** Prepared 2026-11-25. Requires approval of the items in "Approvals needed" before implementation.

## 1. What is on the VPS now (read-only inspection, 2026-11-25)

| Item | Finding |
|---|---|
| Host | `tesis-vps` (103.150.191.108), 2 vCPU, 3.9 GiB RAM (1.2 GiB used, 2.7 GiB available), 2 GiB swap, 58 GB disk (8.1 GB used) |
| Reverse proxy | Caddy, Let's Encrypt certificates on `*.103-150-191-108.sslip.io` (no DNS management needed for new subdomains) |
| Public ports | 22, 80, 443 only. Apps listen on loopback: 8766 (S2 Reviewer), 8780 (Face Embedding), 2019 (Caddy admin) |
| Sites | `103-150-191-108.sslip.io` portal (public static, plus `/admin` and `/library` behind basic auth); `embedding.` Face Embedding (basic auth); `reviewer.` S2 Reviewer (basic auth + PIN, read-only); `apps.` redirect |
| Containers | `face-embedding:3` (healthy, about 0.5 GiB), `s2-reviewer:2` (healthy, about 15 MiB) |
| CVAT / Label Studio | **Neither is deployed.** No container, image or `/srv` directory for either |
| FER on the portal | Shown as "Coming later", no link |
| Conventions to follow | Docker Compose per app under `/srv/<app>/build`, bcrypt hashes in `/etc/caddy/*.bcrypt` (640 root:caddy), created interactively by the user, never printed; pre-change backups in `/srv/backups/deploy/` |

## 2. Which application is the "simulation demo"

`tools/expression_monitor/` (uncommitted; backed up in `~/FER-backups/`). It is a camera or video-file page that detects faces, tracks them and shows each expression configuration's scores over time. `tools/realtime_demo/` is an older dashboard-embedded version and uses port 8766, which the S2 Reviewer already occupies on the VPS.

**It is not production-ready as is:**

| Gap | Why it matters | Needed change |
|---|---|---|
| One global `Session` shared by every client (`server.py`) | Two visitors would see each other's tracks and score history, and either could reset the other's | One session per authenticated user, or a single-user lock with a clear "in use" message |
| Face re-identification is always on (`reid.py`) | Compares face embeddings across 30 s to restore track numbers: biometric processing of whoever is on camera | Make it configurable and **off** on the VPS (or keep it on only with documented consent of every person filmed) |
| ArcFace + LR configuration loads `tools/realtime_demo/artifacts/arcface_lr_demo_model.joblib` | The checkpoint was trained on the 135 research crops, so it is derived from the restricted dataset | **Disable on the VPS** unless the data owner approves deploying a model derived from the dataset. HSEmotion Original and HSEmotion + CLAHE use only public pretrained weights |
| No authentication; binds 127.0.0.1 | Correct for local use | Keep loopback binding; put Caddy `basic_auth` in front |
| Model weights downloaded at first run (InsightFace `buffalo_l`, HSEmotion) | Needs outbound network at runtime | Bake the weights into the image at build time and pin their checksums |
| No upload size limit | The API receives JPEG frames | Caddy `request_body max_size` (for example 2 MB) |
| Not committed to Git | Deployment would be from an untracked copy | Commit on a branch first (with approval) |

`reid_calibration.json` contains only aggregate statistics from the research video (no frames or embeddings), so shipping it is acceptable.

## 3. Which review tool is intended

**Label Studio.** All expression labeling in this project used Label Studio (the emotion-label pilot and the round-2 relabeling, `tools/exp012/`, `label-studio-sdk` 2.0.18 in `uv.lock`). CVAT was used only to review 68-point landmarks and was run locally.

CVAT is **not recommended** for this VPS: its stack runs many containers (database, cache, analytics, proxy), and its documented minimum resources exceed what is free here next to the two running apps. If landmark review is needed online later, it should go on a separate machine.

## 4. Proposed architecture

```
Internet ──HTTPS──► Caddy (80/443, existing)
   ├─ 103-150-191-108.sslip.io           portal (unchanged; FER card links to fer.)
   ├─ embedding.…                       unchanged
   ├─ reviewer.…                        unchanged
   ├─ fer.103-150-191-108.sslip.io      basic_auth ─► 127.0.0.1:8790  expression-monitor container
   └─ labels.103-150-191-108.sslip.io   basic_auth ─► 127.0.0.1:8791  label-studio container
                                         (+ Label Studio's own login)
```

**Expression demo (`fer.`)**
- Container built from the committed `tools/expression_monitor/` with weights baked in. Limits: 1.5 CPU, 1.5 GiB. Read-only root filesystem, no volumes, runs as non-root.
- Configurations enabled: HSEmotion Original and HSEmotion + CLAHE. ArcFace + LR off. Re-identification off.
- Input: the visitor's own webcam (the browser needs HTTPS, which Caddy provides) or a local video file played in the browser. Frames are processed in memory and discarded, and nothing is written to disk.
- Test data: the demo operator's own webcam with consent, or synthetic or explicitly approved test videos. **Never the research video, frames or face crops.**
- Caddy: basic auth for named accounts, security headers as on the existing sites, `Permissions-Policy: camera=(self)`, `request_body max_size 2MB`.

**Label Studio (`labels.`)**
- Official image at a pinned version, SQLite data in `/srv/label-studio/data` (owner-only), limits 1 CPU, 1 GiB.
- `LABEL_STUDIO_DISABLE_SIGNUP_WITHOUT_LINK=true`, local file serving disabled, accounts created by the user. Outer Caddy basic auth plus Label Studio's own login, so tasks, media and exports are never reachable without both.
- Content: only a synthetic or approved demonstration project. The research crops, overlays, labels and exports stay off the VPS.
- Daily backup of `/srv/label-studio/data` to `/srv/backups/label-studio/`, matching the Face Embedding pattern.

**Estimated resources (to be measured after deployment):** about 1.2 GiB now plus about 0.8 to 1 GiB for the demo and 0.5 to 0.8 GiB for Label Studio, roughly 2.5 to 3 GiB of 3.9 GiB with 2 GiB swap. This is workable but tight. CPU is the bigger constraint: the Face Embedding app measured about 2.3 s per frame for three methods on this CPU, so the expression demo should expect roughly 1 to 2 s per frame with two configurations, about 0.5 to 1 frames per second, and slower when both apps are busy.

## 5. Risks

1. **Biometric processing of live camera input** on a server reachable from the internet. Mitigated by auth, in-memory processing, re-ID off, and use only with consenting people.
2. **Derived model from restricted data.** Mitigated by not deploying the ArcFace + LR checkpoint without approval.
3. **Shared-session leakage** between users. Must be fixed before deployment.
4. **Resource contention** with the Face Embedding app (same 2 vCPU). Mitigated with container limits. Latency will be visible.
5. **Label Studio misconfiguration** (open signup, public media URLs, exports). Mitigated by the settings above and by testing unauthenticated access to every route.
6. **Credential handling.** Hashes created interactively by the user, as for the existing sites.

## 6. Approvals needed before implementation

1. Deploy two new services (`fer.` and `labels.` subdomains). No DNS change is needed with sslip.io. No new public ports (all through 443).
2. Code changes to `tools/expression_monitor/`: per-user or locked session, re-ID switch, configuration switch, Dockerfile. Commit them on a branch.
3. Which configurations go online. Recommended: HSEmotion only. ArcFace + LR needs the data owner's approval because the checkpoint is derived from the dataset.
4. Account list for each service. The user creates the passwords interactively, as before.
5. Test data for the demo and the Label Studio demonstration project (synthetic or approved).
6. Updating the portal's FER card (in `Paper-4-Face-Recognition-Papuan/deploy/portal/`) to link to `fer.`.
7. A pre-change backup of the Caddy configuration and both running apps, as done for the earlier deployments.

## 7. Acceptance tests (to run before calling it deployed)

- From outside: 401 on every path and method of `fer.` and `labels.` without credentials, and with wrong credentials. HTTPS certificate valid, HTTP redirects to HTTPS.
- Port scan unchanged (22, 80, 443 only).
- Label Studio: signup blocked, media, task, export and API URLs return 401 without login.
- Demo: two browsers with different accounts do not see each other's tracks. Re-ID reported off. ArcFace + LR absent if not approved. A synthetic test video runs end to end from the public URL.
- Existing services unchanged: Caddy blocks for the portal, `embedding.` and `reviewer.` byte-identical to the backup, containers not restarted, health checks green.
- Resource usage measured with both new services idle and under load.
