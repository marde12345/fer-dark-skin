"""Assignment of the 720-crop set to 50 annotators (A01 to A50) plus test accounts A98 and A99 (2026-12-03).

Version 2 drops the 50 crops in identity_review/exclusions.csv (public figures and faces in printed photos, marked
by the author from identity clusters), leaving 670. Each annotator gets 360 crops, about one hour: the remaining
pilot crops (calibration batch B00, own order) and the rest taken in consecutive windows from the other crops,
shuffled once (seed 20261203), so every crop is labelled by about 25 annotators.
A01 to A20 keep the cases they had in version 2 (assignment_20_v2.csv); A21 to A50 were added later.
Account "dinda" (no reward) takes the next window, as if it were A51, and test account A97 copies dinda. Test accounts, never analysed: A99 gets the same cases as A01, and A98 only the
first 10 of them (a quick end-to-end test).

Reads mapping.csv of the 720 set and the exclusions; writes assignment_50_dinda.csv next to it (refuses to overwrite).
Usage: .venv/bin/python -B docs/dataset_expansion/make_assignment_20.py
"""

from __future__ import annotations

import csv
import random
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SET = REPO / "data/expansion_annotation_720_2026-12-03"
OUT = SET / "assignment_50_dinda.csv"
EXCL = SET / "identity_review" / "exclusions.csv"
SEED = 20261203
N_ANNOT, TOTAL = 50, 360


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    excluded = {r["case_id"] for r in csv.DictReader(open(EXCL))}
    rows = [r for r in csv.DictReader(open(SET / "mapping.csv")) if r["case_id"] not in excluded]
    pilot = [r["case_id"] for r in rows if r["set"] == "pilot"]
    rest = sorted(r["case_id"] for r in rows if r["set"] != "pilot")
    random.Random(SEED).shuffle(rest)
    PER_PERSON = TOTAL - len(pilot)
    seqs = {}
    for i in range(N_ANNOT):
        a = f"A{i + 1:02d}"
        body = [rest[(i * PER_PERSON + k) % len(rest)] for k in range(PER_PERSON)]
        random.Random(f"{SEED}-{a}").shuffle(body)
        seqs[a] = random.Random(f"{SEED}-{a}-pilot").sample(pilot, len(pilot)) + body
    body = [rest[(N_ANNOT * PER_PERSON + k) % len(rest)] for k in range(PER_PERSON)]
    random.Random(f"{SEED}-dinda").shuffle(body)
    seqs["dinda"] = random.Random(f"{SEED}-dinda-pilot").sample(pilot, len(pilot)) + body
    seqs["A97"] = list(seqs["dinda"])
    seqs["A99"] = list(seqs["A01"])
    seqs["A98"] = seqs["A01"][:10]
    with open(OUT, "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["annotator_id", "position", "batch_id", "case_id", "set"])
        for a, seq in seqs.items():
            for pos, c in enumerate(seq, 1):
                w.writerow([a, pos, "B00" if c in pilot else "B01", c, "pilot" if c in pilot else "main"])
    cover = Counter(c for a, s in seqs.items() if a not in ("A97", "A98", "A99") for c in s if c not in pilot)
    print({"annotators": len(seqs), "per_person": sorted({len(s) for s in seqs.values()}),
           "labels_per_nonpilot_crop": sorted(Counter(cover.values()).items()), "nonpilot_covered": len(cover)})


if __name__ == "__main__":
    main()
