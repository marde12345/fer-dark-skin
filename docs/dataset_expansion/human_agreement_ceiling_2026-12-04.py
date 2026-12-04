"""Human reference for model accuracy on the iteration-2/3 crops (2026-12-04).

For each of the 358 majority-label crops and each annotator who gave it an expression label, the label is compared with
the clear majority of the OTHER annotators on that crop (leave-one-annotator-out; at least two other expression labels,
one label with more votes than any other, not Ambiguous). The mean over these comparisons is how often one annotator
agrees with the rest, a practical ceiling for a model scored against majority labels. Per brightness group too.
Writes model_eval_human_ceiling/results.json (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/human_agreement_ceiling_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
OUT = ev.COL / "model_eval_human_ceiling"


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    rows = {r["case"]: r for r in csv.DictReader(open(ev.COL / "model_eval_iteration3/predictions.csv"))}
    labels = defaultdict(dict)
    for r in csv.DictReader(open(ev.COL / "labels_finished.csv")):
        if r["case_id"] in rows and r["expression_label"] and not r["technical_flag"]:
            labels[r["case_id"]][r["annotator_id"]] = r["expression_label"]
    hits, total, by_group = 0, 0, defaultdict(lambda: [0, 0])
    for case, votes in labels.items():
        for a, lab in votes.items():
            others = Counter(v for b, v in votes.items() if b != a)
            if sum(others.values()) < 2:
                continue
            (top, n1), *rest = others.most_common()
            if (rest and rest[0][1] == n1) or top == "Ambiguous":
                continue
            ok = lab == top
            hits += ok
            total += 1
            g = rows[case]["group"]
            by_group[g][0] += ok
            by_group[g][1] += 1
    res = {"comparisons": total, "agreement": round(hits / total, 3),
           "by_group": {g: {"agreement": round(h / n, 3), "comparisons": n} for g, (h, n) in by_group.items()}}
    OUT.mkdir()
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
