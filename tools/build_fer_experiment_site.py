"""Build the web-safe "FER experiment" site from dashboard/ (the repository copy is not changed).

The research dashboard is meant for local use. Before it can be served from the VPS:
- four landmark figures that show identifiable face crops from the research video are removed
  (two are replaced by coordinate-only diagrams, two by a text note);
- the embedded live demo, which only talks to localhost servers, is replaced by a link to the
  deployed FER demo;
- the in-browser landmark expression classifier and its weights (trained on research landmark
  features) are left out.

Usage: .venv/bin/python tools/build_fer_experiment_site.py OUT_DIR
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "dashboard"
FIG = REPO / "docs/thesis-latex/figures"

FACE_IMAGES = {"landmark_fig1_reviewed_example.png", "landmark_fig2_proposal_vs_reviewed.png",
               "landmark_fig3_groundtruth_vs_ridge.png", "landmark_fig5_original_clahe_pair.png"}
DROP_FILES = {"realtime_demo.js", "realtime_landmark_demo.js", "appearance_simulation.js",
              "landmark_expression_classifier.js", "assets/landmark_classifier_weights.json"}
DEMO_URL = "https://fer.103-150-191-108.sslip.io/"


def build(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SRC, out, ignore=shutil.ignore_patterns(".DS_Store", "__pycache__"))
    for name in FACE_IMAGES:
        (out / "assets" / name).unlink()
    for rel in DROP_FILES:
        (out / rel).unlink()
    # coordinate-only replacements (no image pixels)
    shutil.copy2(FIG / "landmark-diperiksa-manusia.png", out / "assets/landmark_reviewed_coordinates.png")
    shutil.copy2(FIG / "landmark-usulan-vs-diperiksa.png", out / "assets/landmark_proposal_vs_reviewed_coordinates.png")

    html = (out / "index.html").read_text(encoding="utf-8")
    start = html.index('    <section id="live-demo">')
    end = html.index('    <section id="overview">')
    html = html[:start] + f'''    <section id="live-demo">
      <h2>Live demo</h2>
      <div class="card">
        <p>The live comparison of HSEmotion and ArcFace + Logistic Regression runs as a separate,
        password-protected application: <a href="{DEMO_URL}">FER Demo</a>. Re-identification is disabled there.</p>
      </div>
    </section>

''' + html[end:]
    note = ('<p class="img-caption"><em>Removed from the web version: this figure shows identifiable face crops '
            'from the research video, which may not be published.</em></p>')
    html = html.replace('<img class="evidence" src="assets/landmark_fig1_reviewed_example.png"',
                        '<img class="evidence" src="assets/landmark_reviewed_coordinates.png"')
    html = html.replace('<img class="evidence" src="assets/landmark_fig2_proposal_vs_reviewed.png"',
                        '<img class="evidence" src="assets/landmark_proposal_vs_reviewed_coordinates.png"')
    html = re.sub(r'<img class="evidence" src="assets/landmark_fig3_groundtruth_vs_ridge.png"[^>]*/>', note, html)
    html = re.sub(r'<img class="evidence" src="assets/landmark_fig5_original_clahe_pair.png"[^>]*/>', note, html)
    html = html.replace("One human-reviewed image with all 68 landmarks, color-coded by facial region.",
                        "One human-reviewed image with all 68 landmarks, drawn from coordinates only.")
    for js in ("realtime_demo.js", "realtime_landmark_demo.js", "appearance_simulation.js",
               "landmark_expression_classifier.js"):
        html = html.replace(f'<script src="{js}"></script>\n', "")
    (out / "index.html").write_text(html, encoding="utf-8")

    # safety assertions
    text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in out.rglob("*") if p.suffix in {".html", ".js"})
    assert not any((out / "assets" / n).exists() for n in FACE_IMAGES)
    assert not re.search(r"localhost|127\.0\.0\.1", text), "localhost reference left"
    assert not any(n in text for n in FACE_IMAGES), "reference to a removed face image left"
    for m in re.findall(r'src="([^"]+)"', html):
        assert (out / m).exists() or m.startswith("http"), f"missing asset {m}"
    print(f"built {out} ({sum(1 for p in out.rglob('*') if p.is_file())} files)")


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
