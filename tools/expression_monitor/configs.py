"""Model configurations and class mappings for the Expression Monitor.

Only configurations backed by an existing model artifact and an existing
experiment are enabled. See tools/expression_monitor/README.md for the
evidence behind each entry.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

HSEMOTION_MODEL_NAME = "enet_b0_8_best_vgaf"  # same as src/fer_dataset/pipeline/emotion_classifier.py
ARCFACE_LR_PATH = REPO_ROOT / "tools" / "realtime_demo" / "artifacts" / "arcface_lr_demo_model.joblib"
INCLUSIVE_EXPRESSION_PATH = REPO_ROOT / "tools" / "realtime_demo" / "artifacts" / "inclusive_expression_head_demo.npz"
# Index order of the classifier's predict_proba columns, from
# arcface_lr_demo_model_metadata.json "class_order".
ARCFACE_LR_CLASSES = ["Fear", "Happy", "Neutral", "Sad", "Surprise"]

# HSEmotion's own names -> the names used everywhere else in this project
# (same mapping as tools/exp012/train_eval_round2.py "hsemotion_label_map").
HSEMOTION_LABEL_MAP = {"Anger": "Angry", "Happiness": "Happy", "Sadness": "Sad"}

# Display order of expressions in the UI.
EXPRESSIONS = ["Neutral", "Happy", "Sad", "Surprise", "Angry", "Fear", "Disgust", "Contempt"]

CROP_PADDING = 0.2  # src/fer_dataset/pipeline/face_detector.py


@dataclass(frozen=True)
class Configuration:
    id: str
    label: str
    model: str
    preprocessing: str
    evidence: str
    enabled: bool = True
    disabled_reason: str = ""


CONFIGURATIONS = [
    Configuration(
        id="inc_expression",
        label="Inclusive model · Expression features",
        model=(
            "HSEmotion enet_b0_8_best_vgaf 1280-d features + HSEmotion's own head adapted to the Papuan crops "
            "(demo checkpoint fit once on the 358 iteration-2 majority-label crops, 7 classes, lambda 0.1)"
        ),
        preprocessing="Face crop with 20% padding, adaptive CLAHE on LAB lightness, RGB input",
        evidence="Thesis iteration 3 (cross-validated on the same 358 crops); the checkpoint itself was never evaluated",
    ),
    Configuration(
        id="hse_original",
        label="HSEmotion · Original",
        model="HSEmotion enet_b0_8_best_vgaf (pretrained, 8 classes)",
        preprocessing="Face crop with 20% padding, RGB input",
        evidence="EXP-005 / EXP-010 (Protocol A); thesis iteration 2 (RGB input)",
    ),
    Configuration(
        id="hse_clahe",
        label="HSEmotion · Enhanced contrast",
        model="HSEmotion enet_b0_8_best_vgaf (pretrained, 8 classes)",
        preprocessing="Face crop with 20% padding, adaptive CLAHE on LAB lightness (EXP-006 Strategy B), RGB input",
        evidence="EXP-006 / EXP-011 (Protocol A)",
    ),
    Configuration(
        id="arc_original",
        label="ArcFace · Original",
        model=(
            "ArcFace buffalo_l/w600k_r50 embedding + Logistic Regression "
            "(demo checkpoint fit once on the 135 round-1 crops, 5 classes; not the EXP-012 model)"
        ),
        preprocessing="InsightFace 5-point alignment from the shared detection",
        evidence="EXP-007 / EXP-010 training setup (Protocol A); the checkpoint itself was never evaluated",
    ),
    Configuration(
        id="arc_clahe",
        label="ArcFace · Enhanced contrast",
        model="ArcFace + Logistic Regression",
        preprocessing="CLAHE before alignment",
        evidence="none",
        enabled=False,
        disabled_reason="No experiment evaluated ArcFace on contrast-enhanced faces.",
    ),
]

EXP012_NOTE = (
    "EXP-012 (Protocol B, 72 crops, 4 classes, 61.1% out-of-fold accuracy) did not save a "
    "trained model: each cross-validation fold was fit and discarded. It cannot run live "
    "without retraining, so it is not offered here."
)


def hsemotion_scores(idx_to_class: dict[int, str], probabilities) -> dict[str, float]:
    return {
        HSEMOTION_LABEL_MAP.get(idx_to_class[i], idx_to_class[i]): float(p)
        for i, p in enumerate(probabilities)
    }


def arcface_scores(probabilities) -> dict[str, float]:
    return {name: float(p) for name, p in zip(ARCFACE_LR_CLASSES, probabilities, strict=True)}
