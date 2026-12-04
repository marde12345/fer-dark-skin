# FER applications on the portal: deployment report (2026-11-25)

## Published
| Application | URL | Authentication | Container / files | Idle memory |
|---|---|---|---|---|
| FER Demo (already live) | https://fer.103-150-191-108.sslip.io/ | Caddy basic auth (`marde`, `demo`), per-user sessions | `fer-demo` (1.5 CPU, 1.5 GiB) | about 0.6 GiB |
| FER Experiment | https://exp.103-150-191-108.sslip.io/ | Caddy basic auth (`marde`, `demo`), static read-only | `/srv/fer-experiment` (root, 444), strict CSP | none (Caddy) |
| Label Studio Reviewer | https://labels.103-150-191-108.sslip.io/ | Caddy basic auth (`marde`, `demo`) **and** Label Studio login; signup disabled | `label-studio` 1.23.0 (1 CPU, 1 GiB), data `/srv/label-studio/data` (700, uid 1001) | about 0.3 GiB |

The portal (https://103-150-191-108.sslip.io/) links to all three. CVAT is not deployed and not linked.

- **FER Experiment** is `dashboard/` built by `tools/build_fer_experiment_site.py`: four figures showing research face crops removed (two replaced by coordinate-only diagrams), the localhost-only live demo replaced by a link to FER Demo, and the landmark classifier and its weights left out. The repository's `dashboard/` is unchanged. The page still shows the 227-crop Neutral to Angry rate as 18/76; the correct denominator on 227 crops is 80 (D-10). Not changed, flagged for the author.
- **Label Studio**: one account, `admin@labels.local`. Its random password is only in `/root/label-studio-admin.txt` on the VPS (600 root): read it with `ssh tesis-vps sudo cat /root/label-studio-admin.txt` and change it after the first sign-in. Caddy strips the browser's basic-auth header before Label Studio. Local file serving off, SSRF protection on, analytics off. No research data on the server. Label Studio Community has one shared organization: every Label Studio account sees every project, so add reviewer accounts only for people who may see all projects.

## Not published
**CVAT.** Its standard Docker deployment runs about 15 containers (server, UI, PostgreSQL, Redis and a disk-backed Redis-compatible store, ClickHouse, OPA, Traefik, several workers). With about 1.9 GiB RAM available and 2 vCPU shared by four applications, it cannot run safely here (estimate from the service list, not a trial run). Safe alternatives: keep running CVAT locally as before, or run it on a separate VM with at least 4 vCPU and 8 GB RAM behind the same kind of authentication, or use Label Studio's keypoint labeling for landmark review.

## Backup
`/srv/backups/deploy/pre-fer-apps-20261125-113909/` (Caddy, portal/admin/library, Face Embedding, S2 Reviewer, FER demo, container/image/port/memory state). 11/11 SHA-256 OK, all archives readable, 525 MB, root-only. Template copies before each Caddy edit: `/root/Caddyfile.template.pre-exp`, `/root/Caddyfile.template.pre-labels`.

## Tests (through the public URLs, temporary `fer-test` login added to the three new sites, then removed and shredded; 401 afterwards, no traces)
| Test | Result |
|---|---|
| Unauthenticated | 401 on fer., exp., labels. (and embedding., reviewer.); portal 200 |
| FER Experiment | page 200, assets 200, removed face image 404, classifier weights 404, no JavaScript errors (headless Chrome) |
| FER Demo | status 200 with login (frame workflow and per-user isolation verified at its deployment earlier today) |
| Label Studio, Caddy login without Label Studio login | API 401 |
| Label Studio signup | POST refused (403); the attempted account cannot log in; only `admin@labels.local` exists |
| Label Studio workflow | admin login, create project, import 2 synthetic text tasks, annotate, export JSON with the annotation, delete project: all succeeded |
| Another session without the admin login | project and export 401 |
| Existing services | Face Embedding, S2 Reviewer, FER Demo healthy, 0 restarts; Caddy config before this change is an unchanged prefix of the new one |
| Ports from outside | 8790, 8791, 8780, 8766, 2019, 8080, 5432 closed; only 22, 80, 443 |
| TLS | Let's Encrypt certificates for exp. and labels. |

## Resources after deployment
Memory used 2.05 of 3.9 GiB (1.86 GiB available, swap unused); disk 14 of 58 GB. CPU idle except the FER demo while processing frames.

## Update: CVAT deployed after the VPS upgrade (2026-11-25)
- **Verified resources (inside the OS):** 4 vCPU (Common KVM processor), 7.9 GiB RAM, 2 GiB swap, root filesystem 58 GB (the 60 GB disk; the partition was not grown). Before CVAT: 1.5 GiB used, 6.4 GiB available.
- **Backup:** `/srv/backups/deploy/pre-cvat-20261125-122125/` (Caddy, portal/admin/library, Face Embedding, S2 Reviewer, FER demo, FER experiment, Label Studio, container/image/port/memory/disk state). 14/14 SHA-256 OK, 7 archives readable, 525 MB.
- **CVAT:** v2.82.0 (released 2026-11-05), official compose in `/srv/cvat/src` plus `docker-compose.vps.yml` (Traefik published only on 127.0.0.1:8792; per-service CPU and memory limits). 18 containers. URL https://cvat.103-150-191-108.sslip.io/ , Caddy basic auth (`marde`, `demo`) then CVAT login. Caddy returns 403 for `/api/auth/register` and strips the browser's `Authorization` header (CVAT would otherwise try the Caddy credentials and reject them), so CVAT API tokens cannot be used through this hostname; the web UI uses session cookies. Only account: `cvat-admin`, password in `/root/cvat-admin.txt` (600 root); change after first sign-in. Logged-in users can list user names (standard CVAT behaviour).
- **Tests (public URL, temporary login and temporary non-admin user, both removed):** unauthenticated 401 on all paths; Caddy login without CVAT login 401 on data APIs; registration 403; admin login 200; task with a synthetic image created and processed; rectangle annotation saved and read back; export finished and contains the box; non-admin user gets 403 on the admin's task and annotations and sees 0 tasks; test task deleted.
- **Ports:** server listens only on loopback for 8766, 8780, 8790, 8791, 8792 and 2019; Docker port forwarding bound to 127.0.0.1; UFW active. A port scan from the author's network reports every port, including random ones, as "open" while HTTP gets no response, so that network intercepts TCP connections and the scan is not meaningful from there.
- **Resources with CVAT running (two samples three minutes apart):** 4.85 GiB used, 3.1 GiB available, swap 0, load 0.5 at idle, no OOM kills, no restarts. CVAT uses about 3.2 GiB. Highest relative use: `cvat_worker_webhooks` 184/256 MiB, `cvat_worker_chunks` 336/512 MiB.
- Existing services: healthy, 0 restarts since the provider reboot, logins unchanged; previous Caddy configuration is an unchanged prefix of the new one.
