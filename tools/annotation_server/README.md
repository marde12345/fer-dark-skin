# Online annotation server (720-crop set, 2026-12-03)

Annotators label expression (8 labels), Monk skin tone (1 to 10 or ?) and a technical flag. Every choice is saved
at once (SQLite on the VPS, with a full history table). Each annotator sees only their own 360 crops. After the first login they must fill a profile with consent and the
reward transfer details (Rp50.000), then read a short brief; a finish page appears when all crops are done. Only the admin sees these (progress page and CSV download).

- Data: `data/expansion_annotation_720_2026-12-03/` (built by `docs/dataset_expansion/make_annotation_set_720.py`);
  live assignment `assignment_50_dinda.csv` (`make_assignment_20.py`, env `ANNOT_ASSIGN`), 50 crops excluded in
  `identity_review/exclusions.csv`; `case_meta.csv` (case_id, brightness_group) feeds the admin distribution only
- URL: https://annot.103-150-191-108.sslip.io (open page; login in the app with username + 6-digit PIN, users
  A01 to A50, `dinda` (no reward), testers A97 (no reward, same cases as dinda), A98 (10 crops) and A99 (labels never analysed) and `admin` for the progress page; PINs in `data/expansion_annotation_720_2026-12-03/AKUN_ANOTATOR_RAHASIA.txt`,
  never commit). 5 wrong PINs lock a username for 15 minutes.
- Reset a PIN: `ssh tesis-vps 'sudo docker exec fer-annot-fer-annot-1 python /app/server.py --set-pin A1'`
- VPS: `/srv/fer-annot/{app,data,var}`, container `fer-annot` on 127.0.0.1:8795; Caddy block in
  `/etc/caddy/Caddyfile.template` (no basic auth), backups `*.pre-annot-20261203` and `*.pre-pin-20261203`
- Local test: `ANNOT_DATA=data/expansion_annotation_720_2026-12-03 ANNOT_DB=/tmp/l.sqlite python tools/annotation_server/server.py --dev-user A1`
- Tests: `.venv/bin/python -m pytest tests/test_annotation_server.py`

Export labels:

    ssh tesis-vps 'sudo docker exec fer-annot-fer-annot-1 python /app/export_labels.py /var/annot/labels.sqlite /tmp/labels.csv && sudo docker cp fer-annot-fer-annot-1:/tmp/labels.csv -' | tar -xO > labels_export.csv

Stop after annotation: `ssh tesis-vps 'cd /srv/fer-annot/app && sudo docker compose down'` (the data and labels stay).

Admin page: progress, risk level per account (after 20 crops: median seconds per crop under 3, one expression or
Monk value over 80%, technical flags over 30%, agreement with the other annotators' majority under 30%), per-account
labels with thumbnails and distributions, overall expression by brightness group (real annotators only), CSV downloads.
Accounts created with `--no-reward` never see reward text or the payout form. Shareable QR poster:
`data/expansion_annotation_720_2026-12-03/QR_anotasi.png`.
