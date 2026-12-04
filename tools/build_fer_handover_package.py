"""Build the FER Drive handover package in docs/deliverables/ by copying files.

Mirrors the category layout of the Face Embedding handover package
(01_MANUSCRIPT ... 07_ADMINISTRATION). Unlike that package, it copies NO raw
video, face crops, per-crop labels or per-crop predictions: use of the source
video is permitted only on the condition that the dataset is not published.
Dataset files are hashed in place and listed in 02_DATA/DATASET_MANIFEST.csv.

Never moves or deletes repository files. Writes only inside docs/deliverables/.

Usage (from the repository root):
    .venv/bin/python tools/build_fer_handover_package.py copy \
        --thesis-review PDF --thesis-clean PDF --paper-review PDF --paper-clean PDF
    .venv/bin/python tools/build_fer_handover_package.py manifest
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PKG = REPO / "docs/deliverables"

THESIS_SRC = [
    "main.tex", "config.tex", "structure.tex", "frontmatter.tex", "chapters.tex", "bibliography.tex",
    "itb-thesis.sty", "itb-sps.bst", "references.bib", "latexmkrc",
    "chapters/01-introduction.tex", "chapters/02-literature-review.tex", "chapters/03-research-methodology.tex",
    "chapters/04-results-and-discussion.tex", "chapters/05-conclusion.tex",
    "frontmatter/title-page.tex", "frontmatter/pengesahan.tex", "frontmatter/pernyataan-orisinalitas.tex",
    "frontmatter/pernyataan-ai.tex", "frontmatter/abstract-id.tex", "frontmatter/abstract-en.tex",
    "frontmatter/pedoman-penggunaan-tesis.tex", "frontmatter/acknowledgements.tex",
    "frontmatter/abbreviations.tex", "frontmatter/review-note.tex", "frontmatter/daftar-lampiran.tex",
    "appendices.tex",
    "figures/logo_itb.png", "figures/landmark-usulan-68-titik.pdf", "figures/landmark-diperiksa-manusia.pdf",
    "figures/landmark-usulan-vs-diperiksa.pdf", "figures/src/make_landmark_diagrams.py",
] + [f"figures/naskah/{n}.pdf" for n in ("fig_pipeline", "fig_label_rounds", "fig_landmark_errors",
                                          "fig_clahe_change", "fig_group_accuracy_lines", "fig_gap_forest",
                                          "fig_relabel", "fig_app_brightness", "fig_app_cliplimit",
                                          "fig_app_cm227", "fig_app_confidence", "fig_app_cm135",
                                          "fig_app_neutral", "fig_app_funnel", "fig_app_ambiguous")]

PAPER_SKIP_SUFFIX = {".aux", ".log", ".bbl", ".blg", ".fls", ".fdb_latexmk", ".out", ".pdf", ".gz"}

# (destination folder, repository path, status, description)
COPIES = [
    # 01 manuscript figure sources
    ("01_MANUSCRIPT/figures/source", "docs/figures/manuscript/make_manuscript_figures.py", "current",
     "Generator of every manuscript chart and the pipeline diagram (reads saved outputs only)"),
    ("01_MANUSCRIPT/figures/source", "docs/figures/manuscript/check_manuscript_text.py", "current",
     "Checker for semicolons, dashes, experiment IDs and prohibited wording in rendered PDFs"),
    # 01 manuscript table sources (aggregate outputs behind the thesis and paper tables)
    ("01_MANUSCRIPT/tables", "reports/fairness_135/fairness_summary.json", "current", "Group-gap tables"),
    ("01_MANUSCRIPT/tables", "reports/fairness_135/within_class_recall.csv", "current", "Within-class recall table"),
    ("01_MANUSCRIPT/tables", "reports/clahe_fairness_135/clahe_fairness_summary.json", "current", "CLAHE table"),
    ("01_MANUSCRIPT/tables", "reports/preprocessing_experiment_summary.csv", "current", "CLAHE on 227 crops table"),
    ("01_MANUSCRIPT/tables", "reports/arcface_evaluation/per_class_metrics.csv", "current", "Per-class metrics table"),
    ("01_MANUSCRIPT/tables", "reports/arcface_evaluation/statistical_tests.csv", "current", "Statistical tests table"),
    ("01_MANUSCRIPT/tables", "experiments/EXP-012-relabel/results/metrics.json", "current", "Protocol B tables"),
    ("01_MANUSCRIPT/tables", "experiments/EXP-012-relabel/results/per_class_metrics.csv", "current",
     "Protocol B per-class table"),
    # 03 experiments: aggregate outputs and reports only
    ("03_EXPERIMENTS/main_study_group_gap", "reports/fairness_135/fairness_summary.json", "current",
     "Group-gap analysis (RQ1, RQ3), aggregate metrics, both groupings"),
    ("03_EXPERIMENTS/main_study_group_gap", "reports/fairness_135/within_class_recall.csv", "current",
     "Within-class recall per group (aggregate)"),
    ("03_EXPERIMENTS/main_study_group_gap", "docs/EXP-010_FAIRNESS_135.md", "current", "Report"),
    ("03_EXPERIMENTS/main_study_clahe", "reports/clahe_fairness_135/clahe_fairness_summary.json", "current",
     "CLAHE gap analysis (RQ2), aggregate metrics"),
    ("03_EXPERIMENTS/main_study_clahe", "reports/clahe_fairness_135/within_class_recall.csv", "current",
     "Within-class recall per group and condition (aggregate)"),
    ("03_EXPERIMENTS/main_study_clahe", "docs/EXP-011_CLAHE_FAIRNESS_135.md", "current", "Report"),
    ("03_EXPERIMENTS/classifier_comparison", "reports/arcface_evaluation/comparison_metrics.csv", "current",
     "HSEmotion vs ArcFace + LR, overall metrics"),
    ("03_EXPERIMENTS/classifier_comparison", "reports/arcface_evaluation/statistical_tests.csv", "current",
     "McNemar, bootstrap and Fisher results"),
    ("03_EXPERIMENTS/classifier_comparison", "reports/arcface_evaluation/per_class_metrics.csv", "current",
     "Per-class metrics"),
    ("03_EXPERIMENTS/classifier_comparison", "docs/EXP-007_ARCFACE_EVALUATION.md", "current", "Report"),
    ("03_EXPERIMENTS/classifier_comparison", "reports/arcface_evaluation/confusion_matrix_hsemotion.csv", "current",
     "Confusion matrix counts, HSEmotion"),
    ("03_EXPERIMENTS/classifier_comparison", "reports/arcface_evaluation/confusion_matrix_arcface.csv", "current",
     "Confusion matrix counts, ArcFace + LR"),
    ("03_EXPERIMENTS/classifier_comparison", "reports/arcface_error_analysis/neutral_error_analysis.csv", "current",
     "Where Neutral crops were predicted"),
    ("03_EXPERIMENTS/baseline_and_clahe_227", "reports/audit_summary_metrics.csv", "supporting",
     "HSEmotion on 227 crops, summary"),
    ("03_EXPERIMENTS/baseline_and_clahe_227", "reports/preprocessing_experiment_summary.csv", "supporting",
     "CLAHE on 227 crops, summary"),
    ("03_EXPERIMENTS/sensitivity_relabeling", "experiments/EXP-012-relabel/results/metrics.json", "current",
     "Relabeling sensitivity analysis metrics (see 03_EXPERIMENTS/README.md for the 101 vs 148 field)"),
    ("03_EXPERIMENTS/sensitivity_relabeling", "experiments/EXP-012-relabel/results/per_class_metrics.csv",
     "current", "Per-class metrics of the retrained classifier"),
    ("03_EXPERIMENTS/sensitivity_relabeling", "experiments/EXP-012-relabel/results/confusion_matrix.csv",
     "current", "Confusion matrix of the retrained classifier (counts)"),
    ("03_EXPERIMENTS/sensitivity_relabeling", "experiments/EXP-012-relabel/results/config.json", "current",
     "Settings and input hashes"),
    ("03_EXPERIMENTS/sensitivity_relabeling", "experiments/EXP-012-relabel/results/REPORT.md", "current", "Report"),
    ("03_EXPERIMENTS/validation_reports", "docs/R9_FINAL_STATISTICAL_VALIDATION.md", "supporting",
     "Statistical re-verification of the earlier comparison"),
    ("03_EXPERIMENTS/validation_reports", "docs/RESEARCH_FINDINGS.md", "supporting",
     "Earlier consolidated findings (pre-fairness framing)"),
    # 04 source code
    ("04_SOURCE_CODE/pipeline", "src/fer_dataset", "current", "Extraction, detection, classification and grouping"),
    ("04_SOURCE_CODE/analysis", "tools/analyze_fairness_135.py", "current", "Group-gap analysis"),
    ("04_SOURCE_CODE/analysis", "tools/analyze_clahe_fairness_135.py", "current", "CLAHE gap analysis"),
    ("04_SOURCE_CODE/analysis", "tools/evaluate_arcface_vs_hsemotion.py", "current", "Classifier comparison"),
    ("04_SOURCE_CODE/analysis", "tools/analyze_arcface_errors.py", "supporting", "Error analysis"),
    ("04_SOURCE_CODE/embedding", "tools/extract_arcface_embeddings.py", "current", "ArcFace embedding extraction"),
    ("04_SOURCE_CODE/embedding", "tools/train_arcface_classifier.py", "current", "Logistic regression training"),
    ("04_SOURCE_CODE/relabeling", "tools/exp012", "current", "Relabeling project setup, export and retraining"),
    ("04_SOURCE_CODE/visualization", "docs/figures/manuscript/make_manuscript_figures.py", "current",
     "Manuscript figures"),
    ("04_SOURCE_CODE/visualization", "docs/thesis-latex/figures/src/make_landmark_diagrams.py", "current",
     "Coordinate-only landmark diagrams"),
    ("04_SOURCE_CODE/validation", "tools/build_fer_handover_package.py", "current", "Built this package"),
    ("04_SOURCE_CODE/environment", "pyproject.toml", "current", "Dependencies"),
    ("04_SOURCE_CODE/environment", "uv.lock", "current", "Locked dependency versions"),
    ("04_SOURCE_CODE/environment", "config/config.yaml", "current", "Pipeline configuration"),
    # 05 research documentation
    ("05_RESEARCH_DOCUMENTATION", "docs/thesis-latex/RESEARCH_DECISIONS.md", "current", "Confirmed decisions"),
    ("05_RESEARCH_DOCUMENTATION", "docs/thesis-latex/EVIDENCE_MAP.md", "supporting", "Claim to source map"),
    ("05_RESEARCH_DOCUMENTATION", "docs/thesis-latex/REPRODUCIBILITY.md", "supporting", "Reproducibility notes"),
    ("05_RESEARCH_DOCUMENTATION/research_audit", "docs/thesis-latex/research-audit", "supporting",
     "Timeline, inventory, lineage, data dictionary, discrepancies"),
    ("05_RESEARCH_DOCUMENTATION/literature", "docs/proposal/research/STATE_OF_ART_AND_GAP.md", "supporting",
     "State of the art and research gap notes"),
    # 06 annotation
    ("06_ANNOTATION/annotation_protocol", "experiments/EXP-012-relabel/README.md", "current",
     "Round-2 labeling protocol and setup"),
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_any(src: Path, dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst_dir / src.name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
                        dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst_dir / src.name)


def cmd_copy(a) -> None:
    thesis = REPO / "docs/thesis-latex"
    for rel in THESIS_SRC:
        d = PKG / "01_MANUSCRIPT/thesis/source" / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(thesis / rel, d)
    paper = REPO / "docs/ieee-paper-latex"
    for p in paper.rglob("*"):
        is_build_output = p.parent == paper and p.suffix in PAPER_SKIP_SUFFIX
        if p.is_file() and not is_build_output and p.name != ".DS_Store":
            d = PKG / "01_MANUSCRIPT/ieee_paper/source" / p.relative_to(paper)
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, d)
    for pdf in (paper / "figures").glob("*.pdf"):
        copy_any(pdf, PKG / "01_MANUSCRIPT/figures/ieee_paper")
    for pdf in (thesis / "figures/naskah").glob("*.pdf"):
        copy_any(pdf, PKG / "01_MANUSCRIPT/figures/thesis")
    for name, src in [("FER_thesis_review_highlighted.pdf", a.thesis_review), ("FER_thesis_clean.pdf", a.thesis_clean),
                      ("FER_ieee_paper_DRAFT_review_highlighted.pdf", a.paper_review),
                      ("FER_ieee_paper_DRAFT_clean.pdf", a.paper_clean)]:
        sub = "thesis" if "thesis" in name else "ieee_paper"
        (PKG / "01_MANUSCRIPT" / sub).mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, PKG / "01_MANUSCRIPT" / sub / name)
    for dst, rel, _s, _d in COPIES:
        copy_any(REPO / rel, PKG / dst)
    write_inventory()


# Restricted dataset assets. They are inventoried (counts, sizes, checksums) but NOT copied into
# docs/deliverables/: the documented permission allows research use on the condition that the
# dataset is not published, and does not state that sharing through a Drive folder is allowed.
DATASET_GROUPS = [
    ("source_video", "data/raw/videos/pesta_babi.mp4", "Source recording (1920x1080, ~96 min)"),
    ("sampled_frames", "data/1408-1010-intermediate/frames", "100 sampled frames of the evaluated run"),
    ("face_crops", "data/1408-1010-intermediate/faces", "227 face crops (evaluated set)"),
    ("labels_round1", "data/1408-1010-intermediate/manual_labels_export.csv", "Round-1 labels with HSEmotion predictions"),
    ("labels_round2", "experiments/EXP-012-relabel/labels_round2.csv", "Round-2 labels (all annotations)"),
    ("dataset_round2", "experiments/EXP-012-relabel/results/round2_dataset.csv", "Round-2 frozen dataset and exclusions"),
    ("predictions_clahe_227", "data/1408-1010-intermediate/clahe_predictions.csv", "HSEmotion on original and CLAHE crops, brightness scores"),
    ("predictions_135", "reports/arcface_evaluation/evaluation_predictions.csv", "Per-crop predictions of both models, 135 crops"),
    ("predictions_clahe_135", "reports/clahe_fairness_135/per_crop_predictions.csv", "Per-crop CLAHE predictions, 135 crops"),
    ("groups_135", "reports/fairness_135/skin_tone_groups.csv", "Per-crop brightness groups, 135 crops"),
    ("predictions_oof_round2", "experiments/EXP-012-relabel/results/oof_predictions.csv", "Out-of-fold predictions, Protocol B"),
    ("arcface_embeddings", "data/intermediate/arcface_embeddings", "ArcFace embeddings and classifier predictions"),
    ("landmarks_468", "data/1408-1010-intermediate/landmarks_468", "MediaPipe 468-point landmarks (85 crops)"),
    ("landmarks_vis", "data/1408-1010-intermediate/landmarks", "Landmark arrays and visualizations"),
    ("landmark_features", "data/1408-1010-intermediate/landmark_features.csv", "Geometric features and brightness (85 crops)"),
    ("relabel_overlays", "data/exp012/overlays", "Landmark overlay images shown during relabeling"),
    ("second_extraction_faces", "data/papuan_v2/faces", "Second extraction, 645 crops (supporting)"),
    ("second_extraction_clahe", "data/papuan_v2/clahe", "Second extraction, CLAHE copies (supporting)"),
    ("landmark_review", "experiments/EXP-PAP-005", "Reviewed 68-point landmark annotations and baselines (supporting)"),
]


def _files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(f for f in path.rglob("*") if f.is_file() and f.name != ".DS_Store" and "__pycache__" not in f.parts)


def _group_hash(path: Path, files: list[Path]) -> str:
    base = path if path.is_dir() else path.parent
    lines = "".join(f"{f.relative_to(base).as_posix()}:{sha256(f)}\n" for f in files)
    return hashlib.sha256(lines.encode()).hexdigest()


def write_inventory() -> None:
    (PKG / "02_DATA").mkdir(parents=True, exist_ok=True)
    with (PKG / "02_DATA/DATASET_INVENTORY.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["asset", "repository_path", "description", "file_count", "total_bytes", "group_sha256",
                    "included_in_this_package"])
        for name, rel, desc in DATASET_GROUPS:
            p = REPO / rel
            files = _files(p) if p.exists() else []
            w.writerow([name, rel, desc, len(files), sum(x.stat().st_size for x in files),
                        _group_hash(p, files) if files else "MISSING", "no (staged separately in the restricted handover folder)"])
    old = PKG / "02_DATA/DATASET_MANIFEST.csv"
    if old.exists():
        old.unlink()  # superseded by DATASET_INVENTORY.csv (written by this script, not a repository file)


def cmd_stage_restricted(a) -> None:
    """Copy the restricted dataset to DEST (outside docs/deliverables) and verify every checksum.

    Run only after the data owner has confirmed that controlled sharing with the named recipients
    is allowed. DEST should be an access-controlled location, never a public or link-shared folder.
    """
    dest = Path(a.dest).resolve()
    if PKG.resolve() in dest.parents or dest == PKG.resolve():
        raise SystemExit("refusing to stage restricted data inside docs/deliverables/")
    rows = []
    for name, rel, _desc in DATASET_GROUPS:
        src = REPO / rel
        for f in _files(src):
            rel_f = f.relative_to(REPO)
            out = dest / name / (f.name if src.is_file() else f.relative_to(src))
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, out)
            h = sha256(f)
            if sha256(out) != h:
                raise SystemExit(f"checksum mismatch after copy: {rel_f}")
            rows.append([out.relative_to(dest).as_posix(), rel_f.as_posix(), f.stat().st_size, h])
    with (dest / "SHA256SUMS.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["path", "repository_path", "bytes", "sha256"])
        w.writerows(rows)
    print(f"staged and verified {len(rows)} files in {dest}")


def cmd_manifest(_a) -> None:
    desc = {(dst, Path(rel).name): (s, d) for dst, rel, s, d in COPIES}
    rows = []
    for p in sorted(PKG.rglob("*")):
        if not p.is_file() or p.name in {".DS_Store", "FILE_MANIFEST.csv"}:
            continue
        rel = p.relative_to(PKG).as_posix()
        status, d = "current", ""
        for (dst, name), (s, dd) in desc.items():
            if rel.startswith(dst + "/") and name in rel:
                status, d = s, dd
        if rel.startswith("99_ARCHIVE/"):
            status = "archived"
        rows.append([rel, rel.split("/")[0], d, p.stat().st_size, sha256(p), status])
    with (PKG / "FILE_MANIFEST.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["relative_path", "category", "description", "file_size_bytes", "sha256", "status"])
        w.writerows(rows)
    print(f"{len(rows)} files in manifest")


def main() -> None:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("copy")
    for k in ("--thesis-review", "--thesis-clean", "--paper-review", "--paper-clean"):
        c.add_argument(k, required=True)
    sp.add_parser("manifest")
    sp.add_parser("inventory")
    r = sp.add_parser("stage-restricted")
    r.add_argument("--dest", required=True)
    a = ap.parse_args()
    {"copy": cmd_copy, "manifest": cmd_manifest, "inventory": lambda _a: write_inventory(),
     "stage-restricted": cmd_stage_restricted}[a.cmd](a)


if __name__ == "__main__":
    main()
