"""Export saved labels from the annotation server's SQLite file to CSV (one row per annotator and case).
Usage: python tools/annotation_server/export_labels.py labels.sqlite out.csv   (refuses to overwrite out.csv)
"""
import csv, sqlite3, sys
from pathlib import Path

db, out = sys.argv[1], Path(sys.argv[2])
if out.exists():
    sys.exit(f"refusing: {out} exists")
rows = sqlite3.connect(db).execute("SELECT annotator, case_id, expression_label, monk_tone, technical_flag, confidence, note, "
                                   "updated_at, n_saves, protocol_version FROM labels ORDER BY annotator, case_id").fetchall()
with open(out, "x", newline="") as f:
    w = csv.writer(f)
    w.writerow(["annotator_id", "case_id", "expression_label", "monk_tone", "technical_flag", "confidence", "note",
                "updated_at", "n_saves", "protocol_version"])
    w.writerows(rows)
print(f"{len(rows)} rows -> {out}")
