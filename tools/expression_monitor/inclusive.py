"""Inclusive expression model (thesis iteration 3) for live inference.

Dynamic CLAHE on the BGR crop, then the raw 1280-d pooled features of HSEmotion
enet_b0_8_best_vgaf (tensor onnx::Gemm_952, RGB input), then a 7-class linear
head that was adapted from HSEmotion's own classifier. Same steps as
docs/dataset_expansion/evaluate_head_adaptation_2026-12-04.py; the head is
built by docs/dataset_expansion/build_inclusive_expression_head_demo_2026-12-04.py.
"""

from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np

from fer_dataset.shared.clahe import apply_strategy_b_clahe

FEATURE_TENSOR = "onnx::Gemm_952"
HSEMOTION_ONNX = Path(os.path.expanduser("~/.hsemotion/enet_b0_8_best_vgaf.onnx"))


def preprocess(img_rgb: np.ndarray) -> np.ndarray:
    """HSEmotion's own preprocessing (HSEmotionRecognizer.preprocess), 224 px."""
    x = cv2.resize(img_rgb, (224, 224)) / 255
    for c, (mu, sd) in enumerate(((0.485, 0.229), (0.456, 0.224), (0.406, 0.225))):
        x[..., c] = (x[..., c] - mu) / sd
    return x.transpose(2, 0, 1).astype("float32")[np.newaxis, ...]


class AdaptedHead:
    """Linear head theta (classes x 1281, last column is the bias) on raw features, softmax output."""

    def __init__(self, theta: np.ndarray, classes) -> None:
        self.theta = np.asarray(theta, dtype=np.float64)
        self.classes_ = [str(c) for c in classes]

    @classmethod
    def load(cls, path) -> "AdaptedHead":
        data = np.load(path)
        return cls(data["theta"], data["classes"])

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        z = np.hstack([np.asarray(x, dtype=np.float64), np.ones((len(x), 1))]) @ self.theta.T
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        return p / p.sum(1, keepdims=True)


class InclusiveExpressionModel:
    def __init__(self, classifier, onnx_path: Path = HSEMOTION_ONNX) -> None:
        import onnx
        import onnxruntime as ort

        graph = onnx.load(str(onnx_path))
        graph.graph.output.append(onnx.helper.make_tensor_value_info(FEATURE_TENSOR, onnx.TensorProto.FLOAT, None))
        self.session = ort.InferenceSession(graph.SerializeToString(), providers=["CPUExecutionProvider"])
        self.classifier = classifier

    def features(self, crop_bgr: np.ndarray) -> np.ndarray:
        enhanced = apply_strategy_b_clahe(crop_bgr)[0]
        return self.session.run([FEATURE_TENSOR], {"input": preprocess(cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB))})[0].flatten()

    def scores(self, crop_bgr: np.ndarray) -> dict[str, float]:
        probs = self.classifier.predict_proba(self.features(crop_bgr).reshape(1, -1))[0]
        return {str(name): float(p) for name, p in zip(self.classifier.classes_, probs, strict=True)}
