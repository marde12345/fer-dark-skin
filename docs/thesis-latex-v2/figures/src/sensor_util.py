"""Shared eye censoring for every manuscript figure that shows a real face (2026-12-04).

Two modes. "bar": a solid black bar along the line through both eyes, for faces without drawn landmarks.
"blur": a strong blur over the same eye band, used where landmarks are drawn on the face, so the landmark dots and
lines stay visible: inside the band, strongly coloured overlay pixels (and near-white text if asked) are put back
unblurred. Eye positions come from InsightFace (buffalo_l) keypoints, searched at several upscales, or are given.
"""

import cv2
import numpy as np

_APP = None


def detector():
    global _APP
    if _APP is None:
        import insightface
        _APP = insightface.app.FaceAnalysis(name="buffalo_l", allowed_modules=["detection"],
                                            providers=["CPUExecutionProvider"])
        _APP.prepare(ctx_id=0, det_size=(640, 640), det_thresh=0.3)
    return _APP


def detect_eyes(img, scales=(1, 2, 4), pad=True):
    """Eye keypoints of all faces. Tight crops are also tried with a 40% border, which the detector needs."""
    found = _detect(img, scales)
    if pad and not found:
        b = int(0.4 * max(img.shape[:2]))
        padded = cv2.copyMakeBorder(img, b, b, b, b, cv2.BORDER_REPLICATE)
        found = [k - b for k in _detect(padded, scales)]
    return found


def _detect(img, scales):
    found = []
    for scale in scales:
        big = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) if scale > 1 else img
        if max(big.shape[:2]) > 7000:
            continue
        for f in detector().get(big):
            k = f.kps[:2] / scale
            if all(np.linalg.norm(k[0] - g[0]) > 0.5 * np.linalg.norm(g[1] - g[0]) for g in found):
                found.append(k)
    return found


def eye_band(e1, e2):
    e1, e2 = np.asarray(e1, float), np.asarray(e2, float)
    d = np.linalg.norm(e2 - e1)
    u = (e2 - e1) / d
    n = np.array([-u[1], u[0]])
    a, b = e1 - 0.7 * d * u, e2 + 0.7 * d * u
    h = 0.36 * d
    return np.array([a + h * n, b + h * n, b - h * n, a - h * n]).astype(np.int32), d


def overlay_mask(img, keep_text=False):
    sat = img.max(2).astype(int) - img.min(2).astype(int)
    m = (sat > 110) & (img.max(2) > 100)
    if keep_text:
        m |= img.min(2) > 228
    return m


def censor_polygons(img, polys, mode="bar", sigma=None, keep_text=False):
    """Censor each polygon in place. polys: list of (int32 polygon, scale) where scale sets the blur strength."""
    if not polys:
        return img
    keep = overlay_mask(img, keep_text) if mode == "blur" else None
    orig = img.copy()
    for poly, scale in polys:
        mask = np.zeros(img.shape[:2], np.uint8)
        cv2.fillPoly(mask, [poly], 1)
        if mode == "bar":
            img[mask.astype(bool)] = 0
            continue
        s = sigma or max(3.0, 0.22 * scale)
        blurred = cv2.GaussianBlur(orig, (0, 0), s)
        blurred = cv2.GaussianBlur(blurred, (0, 0), s)
        sel = mask.astype(bool) & ~keep
        img[sel] = blurred[sel]
    return img


def censor(img, mode="bar", eyes=None, rects=(), keep_text=False, require=False):
    """Censor all faces in an image. eyes: list of (eye1, eye2) or None to detect. rects: (x0, y0, x1, y1) extra boxes."""
    eyes = detect_eyes(img) if eyes is None else eyes
    if require and not eyes and not rects:
        raise RuntimeError("no face found in an image that must be censored")
    polys = [eye_band(e1, e2) for e1, e2 in eyes]
    for x0, y0, x1, y1 in rects:
        polys.append((np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.int32), (x1 - x0) / 1.5))
    censor_polygons(img, polys, mode, keep_text=keep_text)
    return img, len(eyes)
