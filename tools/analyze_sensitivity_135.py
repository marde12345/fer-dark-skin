"""Sensitivity checks for the 135-crop group-gap analysis (scene confounding and block influence).

Exploratory. Re-analyzes saved predictions only: no model is trained or run, no input file is changed.
Reuses the grouping, temporal blocks and grouped bootstrap of tools/analyze_fairness_135.py (EXP-010).

Checks
- Full sample: gap per condition and the paired change in the gap against original HSEmotion.
- Within-frame subset: only frames that contain crops of both brightness groups, so both groups share
  the same scene and lighting at that moment. It does not remove lighting differences inside a frame.
- Leave-one-block-out: the gap recomputed with each temporal block removed in turn.

Gap = accuracy(Dark) - accuracy(Medium-Dark), full grouping (skin_tone_all, 89 / 46 crops).
Intervals: 95% percentile bootstrap over temporal blocks (frame_index // 3), 2,000 resamples, seed 42.
With 16 blocks these intervals are approximate.

Usage: uv run python tools/analyze_sensitivity_135.py [--out-dir reports/sensitivity_135]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import analyze_fairness_135 as exp010

LABEL_MAP = {"Anger": "Angry", "Happiness": "Happy", "Sadness": "Sad"}
CONDITIONS = {"HSEmotion": "hsemotion_original", "CLAHE + HSEmotion": "hsemotion_clahe", "ArcFace + LR": "arcface_predicted"}
BASELINE = "HSEmotion"
GROUPS = exp010.GROUPS


def load(eval_csv: Path, clahe_csv: Path) -> pd.DataFrame:
    e = pd.read_csv(eval_csv)
    c = pd.read_csv(clahe_csv)
    if set(e.face_filename) != set(c.face_filename) or len(e) != len(c) or e.face_filename.duplicated().any():
        raise ValueError("prediction files do not contain the same unique crops")
    df = e.merge(c[["face_filename", "gt_label", "skin_tone_all", "block", "hsemotion_original", "hsemotion_clahe"]],
                 on="face_filename", suffixes=("", "_clahe_file"))
    if not (df.gt_label == df.gt_label_clahe_file).all():
        raise ValueError("ground-truth labels differ between prediction files")
    if not (df.hsemotion_predicted_normalized == df.hsemotion_original.map(lambda x: LABEL_MAP.get(x, x))).all():
        raise ValueError("original HSEmotion predictions differ between prediction files")
    df["frame"] = df.face_filename.str.extract(r"frame_(\d+)")[0].astype(int)
    if not (df.block == df.frame // exp010.TEMPORAL_BLOCK_SIZE).all():
        raise ValueError("block column does not match frame_index // 3")
    for name, col in CONDITIONS.items():
        df[f"ok::{name}"] = (df[col].map(lambda x: LABEL_MAP.get(x, x)) == df.gt_label).astype(float)
    return df


def gap(df: pd.DataFrame, name: str) -> float:
    acc = df.groupby("skin_tone_all")[f"ok::{name}"].mean()
    return float(acc.get("Dark", np.nan) - acc.get("Medium-Dark", np.nan))


def group_acc(df: pd.DataFrame, name: str) -> dict:
    return {g: round(float(df.loc[df.skin_tone_all == g, f"ok::{name}"].mean()), 6) for g in GROUPS}


def summarize(df: pd.DataFrame) -> dict:
    out = {"n": int(len(df)), "frames": int(df.frame.nunique()), "blocks": int(df.block.nunique()),
           "group_counts": {g: int((df.skin_tone_all == g).sum()) for g in GROUPS}, "conditions": {}}
    for name in CONDITIONS:
        out["conditions"][name] = {
            "group_accuracy": group_acc(df, name),
            "gap": round(gap(df, name), 6),
            "gap_ci95": [round(v, 6) for v in exp010.bootstrap_ci(df, lambda d, n=name: gap(d, n))],
        }
        if name != BASELINE:
            out["conditions"][name]["gap_change_vs_hsemotion"] = round(gap(df, name) - gap(df, BASELINE), 6)
            out["conditions"][name]["gap_change_ci95"] = [round(v, 6) for v in exp010.bootstrap_ci(
                df, lambda d, n=name: gap(d, n) - gap(d, BASELINE))]
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--eval-predictions", type=Path, default=Path("reports/arcface_evaluation/evaluation_predictions.csv"))
    ap.add_argument("--clahe-predictions", type=Path, default=Path("reports/clahe_fairness_135/per_crop_predictions.csv"))
    ap.add_argument("--fairness-summary", type=Path, default=Path("reports/fairness_135/fairness_summary.json"))
    ap.add_argument("--clahe-summary", type=Path, default=Path("reports/clahe_fairness_135/clahe_fairness_summary.json"))
    ap.add_argument("--out-dir", type=Path, default=Path("reports/sensitivity_135"))
    a = ap.parse_args(argv)
    df = load(a.eval_predictions, a.clahe_predictions)

    full = summarize(df)
    # consistency with the published analyses (same data, same bootstrap)
    fs = json.loads(a.fairness_summary.read_text())["full_regroup_n135"]["models"]
    cs = json.loads(a.clahe_summary.read_text())
    checks = {
        "hsemotion_gap_matches_group_gap_analysis": abs(full["conditions"]["HSEmotion"]["gap"] - fs["HSEmotion"]["gap_dark_minus_medium_dark"]) < 1e-6,
        "arcface_gap_matches_group_gap_analysis": abs(full["conditions"]["ArcFace + LR"]["gap"] - fs["ArcFace+LR"]["gap_dark_minus_medium_dark"]) < 1e-6,
        "clahe_gap_matches_clahe_analysis": abs(full["conditions"]["CLAHE + HSEmotion"]["gap"] - cs["conditions"]["CLAHE"]["gap_dark_minus_medium_dark"]) < 1e-6,
        "hsemotion_gap_ci_matches": np.allclose(full["conditions"]["HSEmotion"]["gap_ci95"], fs["HSEmotion"]["gap_ci95"], atol=1e-6),
        "clahe_change_ci_matches": np.allclose(full["conditions"]["CLAHE + HSEmotion"]["gap_change_ci95"],
                                               cs["clahe_minus_original"]["gap_change_ci95"], atol=1e-6),
    }

    both = df.groupby("frame").skin_tone_all.transform("nunique") == 2
    within = summarize(df[both].reset_index(drop=True))

    lobo = {}
    for name in CONDITIONS:
        vals = {int(b): round(gap(df[df.block != b], name), 6) for b in sorted(df.block.unique())}
        lobo[name] = {"min": min(vals.values()), "max": max(vals.values()), "per_excluded_block": vals}

    result = {
        "description": "Exploratory sensitivity checks on saved predictions. No model trained or run.",
        "inputs": {"eval_predictions": str(a.eval_predictions), "clahe_predictions": str(a.clahe_predictions)},
        "gap_definition": "accuracy(Dark) - accuracy(Medium-Dark), full grouping skin_tone_all",
        "accuracy_definition": "prediction (HSEmotion names mapped Anger->Angry, Happiness->Happy, Sadness->Sad) equals round-1 label, 5 classes; Angry predictions count as errors",
        "bootstrap": {"unit": "temporal block (frame_index // 3)", "n": exp010.N_BOOTSTRAP, "seed": exp010.RANDOM_SEED,
                      "interval": "95% percentile", "note": "approximate: only 16 blocks"},
        "consistency_checks": checks,
        "full_sample": full,
        "within_frame": within,
        "leave_one_block_out": lobo,
    }
    if not all(checks.values()):
        raise SystemExit(f"consistency check failed: {checks}")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir / "sensitivity_summary.json").write_text(json.dumps(result, indent=2))
    lines = ["# Sensitivity checks, 135-crop group-gap analysis", "",
             "Exploratory re-analysis of saved predictions (`tools/analyze_sensitivity_135.py`). No model trained or run.",
             f"Gap = {result['gap_definition']}. Intervals: {result['bootstrap']['interval']} bootstrap over "
             f"{result['bootstrap']['unit']}, {exp010.N_BOOTSTRAP} resamples, seed {exp010.RANDOM_SEED}, approximate (16 blocks).", ""]
    for title, part in (("Full sample", full), ("Within-frame subset (frames with both groups)", within)):
        lines += [f"## {title}", f"{part['n']} crops, {part['frames']} frames, {part['blocks']} blocks, "
                  f"Dark {part['group_counts']['Dark']}, Medium-Dark {part['group_counts']['Medium-Dark']}.", "",
                  "| Condition | Dark | Medium-Dark | Gap [95% CI] | Change vs HSEmotion [95% CI] |", "|---|---|---|---|---|"]
        for name, r in part["conditions"].items():
            ch = (f"{r['gap_change_vs_hsemotion']:.3f} [{r['gap_change_ci95'][0]:.3f}, {r['gap_change_ci95'][1]:.3f}]"
                  if "gap_change_vs_hsemotion" in r else "")
            lines.append(f"| {name} | {r['group_accuracy']['Dark']:.3f} | {r['group_accuracy']['Medium-Dark']:.3f} | "
                         f"{r['gap']:.3f} [{r['gap_ci95'][0]:.3f}, {r['gap_ci95'][1]:.3f}] | {ch} |")
        lines.append("")
    lines += ["## Leave-one-block-out (16 exclusions)", "", "| Condition | Min gap | Max gap |", "|---|---|---|"]
    lines += [f"| {n} | {v['min']:.3f} | {v['max']:.3f} |" for n, v in lobo.items()]
    lines += ["", "Consistency with published analyses: " + ", ".join(f"{k}={v}" for k, v in checks.items()) + ".", "",
              "Limits: these checks do not remove lighting differences within a frame, subject overlap, or "
              "source-video effects. ArcFace + LR predictions come from cross-validation, HSEmotion is used as released."]
    (a.out_dir / "REPORT.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({"full": {k: v["gap"] for k, v in full["conditions"].items()},
                      "within": {k: v["gap"] for k, v in within["conditions"].items()}, "checks": checks}, indent=1))


if __name__ == "__main__":
    main()
