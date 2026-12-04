"""First analysis of the online annotation round collected on 2026-12-03 (finished annotators only).

A11 is excluded (author decision after review: median 2 s per face, 17% agreement, 61% Sad). Uses the other five
finished annotators. Agreement uses Krippendorff's alpha because each crop has a different number of raters
(nominal for expression, interval for Monk tone). Confidence intervals: 2,000 bootstrap resamples of crops
(seed 20261203); crops from nearby frames are not independent, so the intervals are optimistic.

Reads  data/expansion_annotation_720_2026-12-03/collected_2026-12-03/labels_finished.csv
Writes analysis_2026-12-03.md and analysis_tables.json next to it (refuses to overwrite).
Usage: .venv/bin/python -B docs/dataset_expansion/analyze_collected_2026-12-03.py [collected folder name]
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
COL = REPO / "data/expansion_annotation_720_2026-12-03" / (sys.argv[1] if len(sys.argv) > 1 else "collected_2026-12-03")
EXCLUDE = {"A11"}
GROUPS = ["Dark", "Dark Medium", "Light Medium"]
GNAME = {"Dark": "Kecerahan Rendah", "Dark Medium": "Kecerahan Sedang", "Light Medium": "Kecerahan Tinggi"}
EXPR = ["Angry", "Disgust", "Fear", "Happy", "Sad", "Surprise", "Neutral", "Ambiguous"]
EID = {"Angry": "Marah", "Disgust": "Jijik", "Fear": "Takut", "Happy": "Senang", "Sad": "Sedih",
       "Surprise": "Terkejut", "Neutral": "Netral", "Ambiguous": "Ambigu"}
SEED, BOOT = 20261203, 2000


def alpha(units: list[list], metric: str) -> float:
    """Krippendorff's alpha from per-unit value lists (units with fewer than 2 values are ignored)."""
    units = [u for u in units if len(u) >= 2]
    if not units:
        return float("nan")
    if metric == "nominal":
        vals = sorted({v for u in units for v in u})
        idx = {v: i for i, v in enumerate(vals)}
        o = np.zeros((len(vals), len(vals)))
        for u in units:
            c = np.bincount([idx[v] for v in u], minlength=len(vals)).astype(float)
            o += (np.outer(c, c) - np.diag(c)) / (len(u) - 1)
        n_c = o.sum(1)
        n = n_c.sum()
        d_o = n - np.trace(o)
        d_e = (n * n - (n_c ** 2).sum()) / (n - 1)
        return 1 - d_o / d_e if d_e else float("nan")
    num = den_pairs = 0.0
    allv = []
    for u in units:
        u = np.asarray(u, float)
        allv.append(u)
        diff = (u[:, None] - u[None, :]) ** 2
        num += diff.sum() / (len(u) - 1)
    allv = np.concatenate(allv)
    n = len(allv)
    d_o = num / n
    d_e = ((allv[:, None] - allv[None, :]) ** 2).sum() / (n * (n - 1))
    return 1 - d_o / d_e if d_e else float("nan")


def boot(units, metric, rng):
    units = [u for u in units if len(u) >= 2]
    est = alpha(units, metric)
    bs = [alpha([units[i] for i in rng.integers(0, len(units), len(units))], metric) for _ in range(BOOT)]
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    return {"alpha": round(float(est), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3), "n_crops": len(units)}


def main():
    out_md, out_js = COL / "analysis_2026-12-03.md", COL / "analysis_tables.json"
    if out_md.exists() or out_js.exists():
        sys.exit("refusing: analysis files exist")
    rows = [r for r in csv.DictReader(open(COL / "labels_finished.csv")) if r["annotator_id"] not in EXCLUDE]
    anns = sorted({r["annotator_id"] for r in rows})
    group = {r["case_id"]: r["brightness_group"] for r in rows}
    expr, monk, tech = defaultdict(list), defaultdict(list), defaultdict(list)
    by_case_ann = {}
    for r in rows:
        c = r["case_id"]
        tech[c].append(bool(r["technical_flag"]))
        if r["technical_flag"]:
            continue
        expr[c].append(r["expression_label"])
        by_case_ann[(c, r["annotator_id"])] = r
        if r["monk_tone"].isdigit():
            monk[c].append(int(r["monk_tone"]))
    rng = np.random.default_rng(SEED)
    T = {"annotators": anns, "n_labels": len(rows), "n_crops": len(group)}

    T["alpha_expression"] = {"all": boot(list(expr.values()), "nominal", rng)}
    T["alpha_monk"] = {"all": boot(list(monk.values()), "interval", rng)}
    for g in GROUPS:
        T["alpha_expression"][g] = boot([v for c, v in expr.items() if group[c] == g], "nominal", rng)
        T["alpha_monk"][g] = boot([v for c, v in monk.items() if group[c] == g], "interval", rng)

    pair = {}
    for a, b in combinations(anns, 2):
        both = [c for c in expr if (c, a) in by_case_ann and (c, b) in by_case_ann]
        if both:
            agree = sum(by_case_ann[(c, a)]["expression_label"] == by_case_ann[(c, b)]["expression_label"] for c in both)
            pair[f"{a}-{b}"] = {"n": len(both), "agree": round(agree / len(both), 3)}
    T["pairwise_expression"] = pair

    T["monk_by_group"] = {}
    for g in GROUPS:
        m = [np.mean(v) for c, v in monk.items() if group[c] == g and v]
        T["monk_by_group"][g] = {"n_crops": len(m), "mean": round(float(np.mean(m)), 2),
                                 "median": round(float(np.median(m)), 2), "sd": round(float(np.std(m, ddof=1)), 2)}
    T["monk_by_annotator"] = {a: round(float(np.mean([int(r["monk_tone"]) for r in rows if r["annotator_id"] == a
                                                       and r["monk_tone"].isdigit()])), 2) for a in anns}

    T["technical_rate"] = {g: round(sum(sum(tech[c]) for c in tech if group[c] == g) /
                                    sum(len(tech[c]) for c in tech if group[c] == g), 3) for g in GROUPS}

    maj = {}
    for c, v in expr.items():
        cnt = Counter(v).most_common()
        if len(v) >= 2 and (len(cnt) == 1 or cnt[0][1] > cnt[1][1]):
            maj[c] = cnt[0][0]
    T["majority_by_group"] = {g: dict(Counter(maj[c] for c in maj if group[c] == g)) for g in GROUPS}
    T["majority_coverage"] = {g: f"{sum(1 for c in maj if group[c] == g)} of {sum(1 for c in group if group[c] == g)}"
                              for g in GROUPS}
    T["label_share_by_annotator"] = {a: dict(Counter(r["expression_label"] for r in rows
                                                     if r["annotator_id"] == a and not r["technical_flag"])) for a in anns}
    json.dump(T, open(out_js, "x"), indent=1)

    def ci(d):
        c = lambda x: f"{x:.2f}".replace(".", ",")
        return f"{c(d['alpha'])} ({c(d['lo'])} s.d. {c(d['hi'])}), {d['n_crops']} wajah"
    L = ["# Analisis awal anotasi daring (3 Desember 2026)", "",
         f"Anotator: {', '.join(anns)} (A11 dikeluarkan). {len(rows)} label pada {len(group)} wajah.", "",
         "## 1. Kesepakatan ekspresi (Krippendorff's alpha nominal, SK 95% bootstrap)", "",
         "| Kelompok | Alpha |", "|---|---|", f"| Semua | {ci(T['alpha_expression']['all'])} |"]
    L += [f"| {GNAME[g]} | {ci(T['alpha_expression'][g])} |" for g in GROUPS]
    L += ["", "## 2. Kesepakatan warna kulit Monk (Krippendorff's alpha interval)", "", "| Kelompok | Alpha |", "|---|---|",
          f"| Semua | {ci(T['alpha_monk']['all'])} |"] + [f"| {GNAME[g]} | {ci(T['alpha_monk'][g])} |" for g in GROUPS]
    L += ["", "## 3. Rata-rata Monk per kelompok kecerahan citra", "", "| Kelompok | Wajah | Rata-rata | Median | SD |", "|---|---|---|---|---|"]
    L += [f"| {GNAME[g]} | {d['n_crops']} | {d['mean']} | {d['median']} | {d['sd']} |" for g, d in T["monk_by_group"].items()]
    L += ["", "Rata-rata Monk per anotator: " + ", ".join(f"{a} {v}" for a, v in T["monk_by_annotator"].items()), "",
          "## 4. Kegagalan teknis per kelompok", "", ", ".join(f"{GNAME[g]} {v:.0%}" for g, v in T["technical_rate"].items()), "",
          "## 5. Ekspresi mayoritas per kelompok (wajah dengan mayoritas jelas)", "",
          "| Kelompok | Cakupan | " + " | ".join(EID[e] for e in EXPR) + " |", "|---|---|" + "---|" * len(EXPR)]
    L += [f"| {GNAME[g]} | {T['majority_coverage'][g]} | " + " | ".join(str(T['majority_by_group'][g].get(e, 0)) for e in EXPR) + " |" for g in GROUPS]
    L += ["", "## 6. Kesepakatan berpasangan (proporsi label sama)", ""]
    L += [f"- {k}: {v['agree']:.0%} dari {v['n']} wajah" for k, v in T["pairwise_expression"].items()]
    L += ["", "## 7. Sebaran label per anotator", "", "| Anotator | " + " | ".join(EID[e] for e in EXPR) + " |", "|---|" + "---|" * len(EXPR)]
    L += [f"| {a} | " + " | ".join(str(T['label_share_by_annotator'][a].get(e, 0)) for e in EXPR) + " |" for a in anns]
    open(out_md, "x").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
