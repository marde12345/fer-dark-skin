"""Exclusion / review manifest for the three-group expansion candidates, 2026-11-26.

Reproduces, in memory, the duplicate/overlap review given in conversation on 2026-11-26 and writes
its per-crop outcome. Reads only the two extraction manifests, their crop files (pixels, never shown)
and the legacy crop images in data/intermediate/faces (pixels only; no labels are read).

Review rules (review cut-offs, NOT validated identity or deduplication thresholds):
  similarity = Pearson correlation of greyscale crops resized to 64x64
  near-duplicate pair (flagged crop -> its proposed_near_duplicate_of):
    near_identical_repeat  similarity >= 0.90 and bbox IoU >= 0.5 and |dt| <= 4 s
    clearly_different      similarity < 0.60 or bbox IoU < 0.05
    uncertain              otherwise
  legacy overlap (flagged crop -> legacy_crop_id, |dt| <= 0.25 s already required by the flag):
    same_frame_labeled_overlap        |dt| == 0
    likely_adjacent_labeled_overlap   |dt| > 0 and similarity >= 0.85
    uncertain                         0.60 <= similarity < 0.85
    clearly_different                 similarity < 0.60
The flagged (later) crop of a pair is the one excluded or marked; the earlier crop stays.
Exclusion wins over needs_review when one crop has several reasons.

The script stops without writing anything unless the counts equal the approved review
(pesta 60/12/18, Kuali 0/0/1, legacy 4/5/5/6). Outputs are created exclusively (never overwritten).

Usage: .venv/bin/python -B docs/dataset_expansion/build_exclusion_manifest_3groups.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "data/expansion_3groups_2026-11-26"
LEGACY_FACES = REPO / "data/intermediate/faces"
OUT_DIR = Path(__file__).with_name("exclusions_3groups_2026-11-26")
SOURCES = ("pesta_babi", "kuali-merah-putih")
EXPECTED = {"pesta_babi": {"near_identical_repeat": 60, "clearly_different": 12, "uncertain": 18},
            "kuali-merah-putih": {"near_identical_repeat": 0, "clearly_different": 0, "uncertain": 1},
            "legacy": {"same_frame_labeled_overlap": 4, "likely_adjacent_labeled_overlap": 5,
                       "uncertain": 5, "clearly_different": 6}}
PROVENANCE = "review 2026-11-26 (conversation), approved by author; reproduced by build_exclusion_manifest_3groups.py"


def grey(p):
    return cv2.resize(cv2.imread(str(p), cv2.IMREAD_GRAYSCALE), (64, 64)).astype(np.float32)


def corr(a, b):
    a = (a - a.mean()) / (a.std() + 1e-6)
    b = (b - b.mean()) / (b.std() + 1e-6)
    return float((a * b).mean())


def iou(r, s):
    a = [float(r[k]) for k in ("bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2")]
    b = [float(s[k]) for k in ("bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2")]
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def hash_tree():
    return {str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest()
            for s in SOURCES for p in sorted((EXT / s / "faces").glob("*.jpg"))}


def main():
    if OUT_DIR.exists():
        sys.exit(f"refusing: {OUT_DIR} already exists")
    before = hash_tree()
    rows, pairs, got = {}, [], {s: Counter() for s in SOURCES}
    got["legacy"] = Counter()
    for s in SOURCES:
        man = list(csv.DictReader(open(EXT / s / "manifest.csv", newline="")))
        by = {r["crop_id"]: r for r in man}
        faces = EXT / s / "faces"
        for r in man:
            if r["in_analysis"] != "True":
                continue
            rows[r["crop_id"]] = r
            o = r["proposed_near_duplicate_of"]
            if o:
                q = by[o]
                dt = float(r["timestamp_s"]) - float(q["timestamp_s"])
                io, sim = iou(r, q), corr(grey(faces / f"{r['crop_id']}.jpg"), grey(faces / f"{o}.jpg"))
                v = ("near_identical_repeat" if sim >= 0.9 and io >= 0.5 and abs(dt) <= 4
                     else "clearly_different" if sim < 0.6 or io < 0.05 else "uncertain")
                got[s][v] += 1
                pairs.append((r["crop_id"], "near_duplicate", o, v, round(dt, 3), round(io, 3), round(sim, 3)))
            if r["legacy_overlap_flag"].startswith("possible"):
                dt = float(r["legacy_dt_s"])
                sim = corr(grey(faces / f"{r['crop_id']}.jpg"), grey(LEGACY_FACES / f"{r['legacy_crop_id']}.jpg"))
                v = ("same_frame_labeled_overlap" if dt == 0 else "clearly_different" if sim < 0.6
                     else "likely_adjacent_labeled_overlap" if sim >= 0.85 else "uncertain")
                got["legacy"][v] += 1
                pairs.append((r["crop_id"], "legacy_overlap", r["legacy_crop_id"], v, dt, "", round(sim, 3)))
    for k, exp in EXPECTED.items():
        if dict(got[k]) != {a: b for a, b in exp.items() if b}:
            sys.exit(f"stop: reproduced counts for {k} {dict(got[k])} differ from approved {exp}; nothing written")

    per = {}
    for cid, kind, other, v, dt, io, sim in pairs:
        if v == "clearly_different":
            continue
        reason = "uncertain" if v == "uncertain" else v
        e = per.setdefault(cid, {"reasons": [], "refs": []})
        e["reasons"].append(f"{kind}:{reason}")
        e["refs"].append(f"{other}(dt={dt};iou={io};sim={sim})")

    OUT_DIR.mkdir()
    fields = ["crop_id", "original_path", "source_video", "frame_index", "timestamp_s", "brightness_group",
              "status", "reason_categories", "related_crops", "n_flags", "provenance"]
    with open(OUT_DIR / "exclusion_manifest.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for cid, e in sorted(per.items()):
            r = rows[cid]
            excl = any(not x.endswith(":uncertain") for x in e["reasons"])
            w.writerow({"crop_id": cid, "original_path": r["original_path"], "source_video": r["source_video"],
                        "frame_index": r["frame_index"], "timestamp_s": r["timestamp_s"],
                        "brightness_group": r["brightness_group"], "status": "exclude" if excl else "needs_review",
                        "reason_categories": ";".join(sorted(set(x.split(":")[1] for x in e["reasons"]))),
                        "related_crops": " | ".join(e["refs"]), "n_flags": len(e["reasons"]),
                        "provenance": PROVENANCE})
            e["status"] = "exclude" if excl else "needs_review"

    remaining = {s: Counter() for s in SOURCES}
    for cid, r in rows.items():
        if per.get(cid, {}).get("status") != "exclude":
            remaining[r["source_video"]][r["brightness_group"]] += 1
    missing = [r["original_path"] for c, r in rows.items() if c in per and not (REPO / r["original_path"]).is_file()]
    after = hash_tree()
    summary = {"pair_counts": {k: dict(v) for k, v in got.items()},
               "unique_crops": {f"{st}|{rc}": n for (st, rc), n in Counter(
                   (e["status"], ";".join(sorted(set(x.split(":")[1] for x in e["reasons"])))) for e in per.values()).items()},
               "unique_status": dict(Counter(e["status"] for e in per.values())),
               "crops_with_multiple_flags": sorted(c for c, e in per.items() if len(e["reasons"]) > 1),
               "candidates_before": len(rows),
               "remaining_by_source_group": {s: dict(v) for s, v in remaining.items()},
               "remaining_total": sum(sum(v.values()) for v in remaining.values()),
               "missing_paths": missing,
               "source_crops_unchanged": before == after, "source_crop_files_hashed": len(before)}
    with open(OUT_DIR / "exclusion_summary.json", "x") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
