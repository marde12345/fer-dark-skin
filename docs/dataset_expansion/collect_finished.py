"""Collect the labels of finished annotators from the live annotation server into a new private local folder.

Takes a consistent SQLite snapshot of the server database (all accounts, with save history), then writes, for real
annotators with every assigned crop done: labels_finished.csv, annotators_finished.csv (no bank data),
reward_finished_RAHASIA.csv and case_summary_finished.csv. Test and no-PIN accounts are never included; excluded
annotators (author decision after review) are kept in the snapshot but left out of every derived file.

Usage: .venv/bin/python -B docs/dataset_expansion/collect_finished.py --name collected_2026-12-03_2330 --exclude A11
Refuses to overwrite an existing folder. The folder is created with mode 700 (personal and bank data).
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SET = REPO / "data/expansion_annotation_720_2026-12-03"
HOST, CONTAINER = "tesis-vps", "fer-annot-fer-annot-1"
COLS = ["name", "whatsapp", "email", "age", "gender", "origin", "occupation", "familiar"]


def remote(cmd: str) -> bytes:
    return subprocess.run(["ssh", "-o", "BatchMode=yes", HOST, cmd], check=True, capture_output=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--exclude", nargs="*", default=[])
    a = ap.parse_args()
    out = SET / a.name
    out.mkdir(mode=0o700)
    py = ("import sqlite3;d=sqlite3.connect('/var/annot/labels.sqlite');b=sqlite3.connect('/tmp/snap.sqlite');"
          "d.backup(b);b.close()")
    remote(f'sudo -n docker exec {CONTAINER} python -c "{py}"')
    (out / "labels_snapshot_raw.sqlite").write_bytes(
        remote(f"sudo -n docker exec {CONTAINER} cat /tmp/snap.sqlite && sudo -n docker exec {CONTAINER} rm /tmp/snap.sqlite"))
    meta_py = ("import os,sys,json;sys.path.insert(0,'/app');from pathlib import Path;import server;"
               "s=server.Store(Path(os.environ['ANNOT_DATA']),Path(os.environ['ANNOT_DB']));"
               "print(json.dumps({'progress':s.progress(),'assign':{k:[c['id'] for c in v] for k,v in s.assign.items()}}))")
    (out / "_meta.json").write_bytes(remote(f'sudo -n docker exec {CONTAINER} python -c "{meta_py}"'))
    meta = json.load(open(out / "_meta.json"))
    db = sqlite3.connect(out / "labels_snapshot_raw.sqlite")
    if db.execute("pragma integrity_check").fetchone()[0] != "ok":
        sys.exit("stop: snapshot integrity check failed")
    mp = {r["case_id"]: r for r in csv.DictReader(open(SET / "mapping.csv"))}
    prog = {p["annotator"]: p for p in meta["progress"]}
    fin = sorted(x for x, p in prog.items() if p["role"] == "annotator" and p["done"] == p["total"] and x not in a.exclude)
    people = {r[0]: r for r in db.execute("SELECT annotator, profile, consent_at, payout, payout_at FROM people")}
    rows = []
    for x in fin:
        mine = set(meta["assign"][x])
        for r in db.execute("SELECT case_id, expression_label, monk_tone, technical_flag, note, updated_at, n_saves "
                            "FROM labels WHERE annotator=? ORDER BY updated_at", (x,)):
            if r[0] in mine:
                m = mp[r[0]]
                rows.append([x, r[0], m["crop_id"], m["source_video"], m["brightness_group"],
                             "pilot" if m["set"] == "pilot" else "main", *r[1:]])
        if sum(1 for r in rows if r[0] == x) != len(mine):
            sys.exit(f"stop: {x} has fewer labels than assigned crops")
    with open(out / "labels_finished.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["annotator_id", "case_id", "crop_id", "source_video", "brightness_group", "set", "expression_label",
                    "monk_tone", "technical_flag", "note", "updated_at_utc", "n_saves"])
        w.writerows(rows)
    with open(out / "annotators_finished.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["annotator_id", *COLS, "consent_at_utc", "done", "risk_level", "risk_flags",
                    "median_seconds_per_face", "agreement_with_majority", "compared_faces"])
        for x in fin:
            pr, rk = json.loads(people[x][1]), prog[x]["risk"]
            w.writerow([x, *[pr.get(c, "") for c in COLS], people[x][2], prog[x]["done"], rk["level"], "; ".join(rk["flags"]),
                        rk.get("median_seconds"), rk.get("agreement"), rk.get("compared")])
    paid = sorted(x for x, p in prog.items() if p["role"] == "annotator" and p["done"] == p["total"] and not p["no_reward"])
    with open(out / "reward_finished_RAHASIA.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["annotator_id", "name", "whatsapp", "method", "bank", "account", "holder", "payout_at_utc",
                    "risk_level", "excluded_from_analysis", "status_bayar"])
        for x in paid:
            pr = json.loads(people[x][1])
            po = json.loads(people[x][3]) if people[x][3] else {}
            w.writerow([x, pr["name"], pr["whatsapp"], po.get("method", ""), po.get("bank", ""), po.get("account", ""),
                        po.get("holder", ""), people[x][4], prog[x]["risk"]["level"], x in a.exclude, "belum"])
    by = {}
    for r in rows:
        by.setdefault(r[1], []).append(r)
    with open(out / "case_summary_finished.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "crop_id", "source_video", "brightness_group", "n_annotators", "n_technical",
                    "majority_expression", "majority_share", "expression_votes", "monk_median", "monk_votes"])
        for c in sorted(by):
            rs = by[c]
            ex = Counter(r[6] for r in rs if not r[8])
            mk = sorted(int(r[7]) for r in rs if not r[8] and r[7].isdigit())
            top = ex.most_common(1)
            w.writerow([c, mp[c]["crop_id"], mp[c]["source_video"], mp[c]["brightness_group"], len(rs), sum(1 for r in rs if r[8]),
                        top[0][0] if top else "", round(top[0][1] / sum(ex.values()), 2) if top else 0, json.dumps(dict(ex)),
                        mk[len(mk) // 2] if mk else "", json.dumps(dict(Counter(r[7] for r in rs if not r[8])))])
    (out / "README.md").write_text(
        f"# Label anotator yang sudah selesai ({a.name})\n\nRAHASIA: data pribadi dan rekening. Jangan di-commit.\n\n"
        f"Masuk analisis: {', '.join(fin)}. Dikeluarkan setelah review: {', '.join(a.exclude) or 'tidak ada'}.\n"
        f"{len(rows)} label pada {len(by)} wajah. Dibuat oleh docs/dataset_expansion/collect_finished.py.\n")
    print({"finished_in_analysis": fin, "excluded": a.exclude, "labels": len(rows), "crops": len(by),
           "raters_per_crop": sorted(Counter(len(v) for v in by.values()).items()), "reward_rows": paid})


if __name__ == "__main__":
    main()
