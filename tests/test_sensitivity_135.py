"""Sensitivity checks (tools/analyze_sensitivity_135.py) reproduce the published group gaps from saved predictions."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import analyze_sensitivity_135 as sens  # noqa: E402

EVAL = REPO_ROOT / "reports/arcface_evaluation/evaluation_predictions.csv"
CLAHE = REPO_ROOT / "reports/clahe_fairness_135/per_crop_predictions.csv"
pytestmark = pytest.mark.skipif(not (EVAL.exists() and CLAHE.exists()), reason="saved predictions not available")


def test_same_crops_and_labels_across_conditions():
    df = sens.load(EVAL, CLAHE)
    assert len(df) == 135 and df.face_filename.is_unique
    assert df.skin_tone_all.value_counts().to_dict() == {"Dark": 89, "Medium-Dark": 46}
    assert df.block.nunique() == 16


def test_outputs_reproduce_published_values(tmp_path):
    sens.main(["--out-dir", str(tmp_path)])
    r = json.loads((tmp_path / "sensitivity_summary.json").read_text())
    assert all(r["consistency_checks"].values())
    full = r["full_sample"]["conditions"]
    assert full["HSEmotion"]["gap"] == pytest.approx(0.352711, abs=1e-6)
    assert full["CLAHE + HSEmotion"]["gap"] == pytest.approx(0.329507, abs=1e-6)
    assert full["ArcFace + LR"]["gap"] == pytest.approx(0.123351, abs=1e-6)
    w = r["within_frame"]
    assert (w["n"], w["frames"], w["group_counts"]["Dark"], w["group_counts"]["Medium-Dark"]) == (78, 20, 47, 31)
    assert w["conditions"]["HSEmotion"]["gap"] == pytest.approx(0.467399, abs=1e-6)
    assert len(r["leave_one_block_out"]["HSEmotion"]["per_excluded_block"]) == 16
