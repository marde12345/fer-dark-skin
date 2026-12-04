# Audit: adding `kuali-merah-putih` toward a mixed skin-brightness FER dataset

Date: 2026-11-26. Status: **audit and proposal only, awaiting approval.** No frames were extracted to the repository, no faces were detected or scored, nothing was labeled, and no dataset, thesis, deck or delivery file was changed.

## Research goal
Build a FER dataset that **intentionally mixes skin-brightness groups**, so that group gaps can be measured beyond the two dark groups in the current data. This is a core goal of the dataset work, not a future-work note. Every step below is judged by whether it moves the dataset toward a verified, usable mixture.

## 1. Current baseline (verified from files)

| Set | Gelap | Gelap-Sedang | Gelap-Terang | Terang | Source |
|---|---|---|---|---|---|
| Labeled set, 227 crops (100 sampled frames of `pesta_babi.mp4`) | 159 | 65 | 3 | 0 | `data/1408-1010-intermediate/clahe_predictions.csv`, thesis Ch. I and Fig. III.3 |
| RQ1 to RQ3 analysis, 135 crops (5 classes, after QC) | 89 | 46 | 0 | 0 | `reports/fairness_135/skin_tone_groups.csv` |
| Validated grouping (RQ sensitivity), 78 of 135 | 46 | 32 | 0 | 0 | same file, `skin_tone` column |
| Relabeling sensitivity, 72 crops (4 classes) | 46 | 26 | 0 | 0 | `experiments/EXP-012-relabel/results/oof_predictions.csv` |
| Second extraction, 645 crops kept (668 passed QC of 3,413 detected, 1,390 frames) | not computed | not computed | not computed | not computed | thesis Fig. III.2b, `second_extraction_faces/` (645 files). Never grouped or evaluated |

- **Funnel to the 135 (thesis Fig. III.2a):** 227 labeled, then 144 non-Ambiguous, then 141 without rare classes, then 135 after ArcFace re-detection.
- **Grouping:** `landmark_analyzer._compute_skin_tone`. It is a weighted mean of the OpenCV 8-bit LAB L channel (scale 0 to 255, not true L*) over the whole crop, centre-weighted. Thresholds: below 100 Gelap, 100 to below 150 Gelap-Sedang, 150 and above Gelap-Terang (`Medium-Light`). There is no "Terang" threshold in code.
- **Labels:** one annotator, 8 options including Ambigu. Round 2 marked 148 of 227 as Ambigu.
- **Coverage:** absent from every analyzed set are Gelap-Terang and anything lighter. Medium-Dark is the smaller group (46 of 135).

## 2. Footage inspected

| File | SHA-256 | Resolution | FPS | Frames | Duration | Codec | Readable |
|---|---|---|---|---|---|---|---|
| `data/raw/videos/kuali-merah-putih.mp4` (byte-identical copy at `~/Downloads/kuali-merah-putih.mp4`) | `3e7a8b00…6816429` | 1920×1080 | 29.97 | 37,911 | 21.08 min | H.264 | yes, 120 of 120 probe frames |
| `data/raw/videos/pesta_babi.mp4` (existing source, for comparison) | `8c8b36fe…bd19e` | 1920×1080 | 25.00 | 144,084 | 96.06 min | H.264 | yes |

The repository copy of the new video is under git-ignored `data/`, so it is not tracked. Other videos in `~/Downloads` (a `.MOV` and multilingual "scripted/nonscripted" clips) are not clearly part of this task and were **not** audited.

### Known (from 20 low-resolution frames viewed in the session scratchpad and 120 brightness probes)
- **Edited production, not raw camera footage:** a channel logo watermark top right, burned-in Indonesian subtitles, a news-article screenshot insert (about 9 min), title-style shots, and very dark night segments (about 7.1, 20.5 and 20.8 min).
- **Content:** community activities in Papua (market, food distribution, communal cooking) with a small number of recurring hosts and visitors.
- **Faces:** many frontal and near-frontal faces in daylight, from close-ups to crowds. **Many are children.**
- **People appearing lighter:** some people look visually lighter in the frame. That is an impression only. It is not a brightness score, and nothing is inferred about anyone's ethnicity.

### Unknown until a pilot scan
- The number of detectable faces passing the existing QC, and their brightness-score distribution.
- **Number of distinct people per group.** If the lighter-scoring faces come mostly from a few recurring hosts, the effective lighter-group sample is a handful of identities, not many crops.
- How colour grading in this edited video shifts the brightness score relative to `pesta_babi.mp4`.
- Permission, source URL and licence (see blockers).

## 3. Blockers

1. **Permission: approved for research use (recorded 2026-11-26, as stated by the author).** The written record and any conditions (for example, non-publication as for the original recording) should be filed with the project documents. Permission does not validate the brightness groups.
2. **Minors.** Many visible faces are children. This needs an explicit decision on consent and ethics coverage, or a rule to exclude minors, before any crop is stored.
3. **Brightness proxy validity.** The score averages the whole crop (background included) on a 0 to 255 scale and is sensitive to lighting and grading. A "lighter" group could be produced by lighting rather than skin. The protocol needs validation before it is used to define new groups.
4. **Identity concentration.** A few recurring hosts may dominate the lighter scores. Without identity grouping, splits leak and CIs are overconfident (the existing data already lacks identities).
5. **Annotation.** The existing labels come from one annotator. The two-annotator Label Studio setup in `tools/papuan_v2/` exists but its agreement data is not complete.
6. **Edited-video artefacts.** Inserts, subtitles over faces, slow motion and repeated shots inflate near-duplicates.

## 3a. Exclusion rule: children and uncertain age (decided 2026-11-26)
Applies to the pilot and to any future dataset built from this footage.

- **Rule.** A face is excluded if it appears to belong to a child or its age is uncertain.
  - "Uncertain" includes any face that cannot be assessed confidently without retaining or exposing identifiable material.
  - Excluded faces are never retained, exported, previewed, scored for brightness, grouped, labeled, or used for expressions.
  - Only their total count is reported.
- **Operationalization (pilot).** The screen runs first, in memory, before any QC, scoring or embedding is kept, using the project's existing InsightFace `buffalo_l` `genderage` model.
  - A face is **eligible** only if estimated age ≥ 25 (a 7-year margin above 18), the face's shorter side is ≥ 60 px, and detector score ≥ 0.5.
  - Everything else is excluded as "child or age uncertain".
- **Limitations.**
  - Automated age estimates have errors of several years and may be less accurate for groups underrepresented in their training data, which may include the people in this footage.
  - The margin lowers the risk of including minors but does not remove it. It also excludes some adults (especially young adults), which reduces counts and may skew the age and brightness mix of the eligible pool.
  - No human check of age is possible without viewing identifiable faces, so the rule is conservative by design. Any future extraction must re-apply it, and a person reviewing retained adult crops must remove any face that looks under 18.
- **Contact sheet.** The low-resolution contact sheet viewed during the first audit (session scratchpad only, never in the repository) showed children. It is deleted and not reused.

## 4. Proposed integration plan (not executed)

**Versioning.** The existing data stays immutable. The new data goes to a new versioned set (for example `data/fer_mixed_v1/`), built from a manifest that references the existing 227 crops by checksum, plus new crops. Nothing is overwritten.

**Sampling.** Sample by time, not frame index, because the frame rates differ (29.97 vs 25 fps). Use 0.5 frames per second (about 630 frames) and drop frames that are very dark, inserts, or near-identical to the previous kept frame (perceptual-hash distance). Record the dropped ranges.

**Extraction and QC.** Same as the existing pipeline: SCRFD detection with 20% padding, and the `tools/papuan_v2` frontality, visibility, blur and size QC with unchanged thresholds. Every crop row records the source video SHA-256, frame index, timestamp, bounding box, detector score and QC flags.

**Duplicates and identity.**
- Perceptual hash within and across both videos.
- ArcFace-embedding clustering to produce **identity clusters** (not identities by name).
- Cap crops per cluster.
- Use the clusters for grouped splits and cluster-level bootstrap.

**Grouping validation (before any group label is used).**
- Compute the existing score unchanged, and in parallel a skin-region-only score.
- Compare both across lighting conditions.
- Have a person check a stratified sample.
- Only then decide whether thresholds or the Gelap-Terang / Terang split need revising. Document any change as a protocol version.

**Annotation.** The same 8-option protocol, blind to model predictions and to brightness group. Two annotators on an overlap subset with agreement reported.

**Target composition.** **To be set after the pilot scan.** No counts are promised. The minimum useful bar to propose: enough distinct identity clusters per group to compute a cluster-level CI. Report which groups do **not** reach it rather than padding them.

## 5. Re-analysis impact if new data is accepted
Everything below must be recomputed on the new versioned dataset. **No existing metric may be reused as a result for it.**
- Group distribution, QC funnel, and label distribution (Fig. III.2, III.3, Ch. I counts).
- RQ1: HSEmotion per-group accuracy, gap and CI, now possibly with more than two groups (the gap definition must be extended and stated in advance).
- RQ2: CLAHE effect on each gap.
- RQ3: ArcFace + LR retrained with identity-grouped CV, its gap and McNemar comparisons.
- Bootstrap unit: identity cluster or source-video block instead of three-frame blocks only.
- Within-frame and leave-one-block-out sensitivity, relabeling sensitivity.
- Thesis Ch. I scope, Ch. III data, Ch. IV results and limitations, Ch. V conclusions, the abstracts, the deck (slides 4, 8, 9, 12, and 16 to 23) and the delivery package.

## 6. Execution checklist (each step needs approval)
- [x] A. Permission approved for research use (2026-11-26). Minors excluded under section 3a.
- [ ] B. Approve the read-only pilot scan. It reports aggregate counts only: faces, QC pass, brightness histogram, identity-cluster counts. No crops are kept.
- [ ] C. Review the pilot. Approve the grouping-validation method and target composition.
- [ ] D. Run versioned extraction into `data/fer_mixed_v1/` with a provenance manifest.
- [ ] E. Deduplicate and cluster identities. Freeze the manifest.
- [ ] F. Annotate with two annotators and report agreement.
- [ ] G. Write a pre-registered analysis plan (groups, gap definition, bootstrap unit), then re-run the analyses.
- [ ] H. Decide whether the thesis is revised or the expansion becomes follow-up work.

## 7. Pilot scan results (step B, totals only, 2026-11-26)
Script: `docs/dataset_expansion/pilot_scan_kuali.py`. Output: `docs/dataset_expansion/pilot_summary_kuali.json` (aggregates only). No frame, crop, embedding, age value or per-face row was saved. Exclusion rule from section 3a applied before anything else.

| Stage | Count |
|---|---|
| Frames sampled (0.5 per s) / scanned after dark-frame skip | 632 / 596 |
| Faces detected | 3,145 |
| **Excluded: child or age uncertain** (age < 25, face < 60 px, or det < 0.5) | **1,502 (47.8%)** |
| Eligible adult faces | 1,643 |
| Adult faces failing size/blur / frontality-visibility | 858 / 232 |
| **Adult faces passing all QC** | **553 (33.7% of eligible)** |

**Brightness score, adult QC-pass faces (existing score, 0 to 255):** median 79.2, 5th to 95th percentile 35.3 to 128.9.

| Group by existing threshold | Faces | Distinct-person estimate (clusters, cosine distance 0.5 / 0.6 / 0.7) |
|---|---|---|
| Gelap (< 100) | 384 | 144 / 118 / 88 |
| Gelap-Sedang (100 to < 150) | 152 | 12 / 8 / 6 |
| Gelap-Terang or lighter (≥ 150) | 17 | 1 / 0 / 0 |

A person-cluster is assigned to a group by its median score. Largest cluster: 111 to 131 faces (one recurring person). Clusters are an estimate from ArcFace similarity, not verified identities.

**Reading.**
- The footage adds mostly Gelap faces and a modest number of Gelap-Sedang faces from few people.
- **Corrected 2026-11-26 (see section 8):** **no reliable lighter group was identified under the current method.** This is **not** evidence that no lighter-skinned adults are present. The earlier statement that the 17 faces scoring ≥ 150 were "most likely lighting or grading effects" was an inference from person-cluster medians only and is withdrawn.
- Under the current proxy and scan, the Gelap-Sedang contribution is concentrated in an estimated 6 to 12 people. Whether the video can supply a lighter group is **undetermined** until the measure and the scan coverage are validated (section 8).
- The near-duplicate frame filter skipped 0 frames at 0.5 fps. Duplicates in this footage are mainly repeat appearances of the same person, handled by clustering.

## 8. Review of the pilot and proposed validation (2026-11-26, not executed)
The author watched the full video and reports adults who appear lighter than the current groups. That observation is a reason to test the method. It is not ground truth, and the pilot result is not proof of absence.

### 8.1 Limitations found in the pilot
1. **The 17 lighter-scored faces were never assessed individually.** The only evidence was that no person-cluster had a median score ≥ 150. That is equally consistent with:
   - lighting effects;
   - lighter people merged into larger clusters (one cluster holds 111 to 131 faces, which may combine several people under average-linkage clustering);
   - lighter people seen in only a few sampled frames, outvoted inside a mixed cluster.
2. **The score is not a skin measure.**
   - `_compute_skin_tone` averages a crop padded by 20%. It includes background, hair, headwear and clothing. The centre box (40% of the crop) contains eyes, brows and mouth.
   - It uses 8-bit OpenCV L (0 to 255), not CIE L*.
   - The thresholds 100 and 150 were set on the original recording and were never validated on another video.
   - Faces in shade, under tents, or backlit score lower whatever their skin, so lighter adults can be scored as Gelap-Sedang or Gelap. The bias runs **against** finding a lighter group.
3. **Coverage.**
   - 0.5 frames per second samples 632 of 37,911 frames (1.7%). People on screen for less than about 2 s, or only in fast cuts, can be missed entirely.
   - 36 frames (5.7%) were skipped as dark (mean grey < 30). Dark frames would lower scores, so skipping them is unlikely to hide lighter-scoring faces, but people seen only in those scenes were not counted.
   - The near-duplicate filter removed nothing.
4. **Detection and QC losses are not measured by group.**
   - Detection ran at 640×640 on 1080p frames, which loses small faces.
   - 66% of eligible adults failed blur/size or frontality.
   - Whether these losses differ between lighter and darker faces is unknown.
5. **The age screen may be uneven.**
   - It excluded 47.8% of faces. The age model may under- or over-estimate age differently across groups.
   - Under the exclusion rule this cannot be measured on excluded faces (they may not be scored). It stays a recorded limitation.
6. **Person counts are estimates.** Embedding clusters are not verified identities, and the three cut-offs give materially different counts.

### 8.2 Proposed brightness-validation protocol
- **Two measures per eligible adult face, computed in memory.**
  - **(a)** The existing whole-crop score, unchanged.
  - **(b)** A skin-region measure. A mask is built from the 68 landmarks: forehead band below the brows, both cheeks, nose bridge, excluding eyes, brows, lips and beard area. The mask is eroded, then pixels are dropped if they are specular (top 5% L*) or shadowed (bottom 10% L*) or have low saturation.
  - From the remaining pixels compute median **CIE L\*** (float conversion, 0 to 100) and **ITA°** = arctan((L\* − 50) / b\*). ITA is a dermatology measure, and its bands are published.
- **Exposure and illumination flags per face:**
  - share of clipped pixels;
  - face-to-frame luminance ratio;
  - shadow fraction inside the mask;
  - a frame white-balance estimate (grey-world), with a sensitivity variant after grey-world correction.
  - Faces failing exposure flags are reported separately, not grouped.
- **Reliability before validity.**
  - Within a tracked person (short-term tracks by bounding-box overlap across consecutive frames in one shot, which is more reliable than embedding clusters), the measure should be stable across frames and across scenes.
  - Target: intraclass correlation ≥ 0.75 and between-person spread larger than within-person spread. Report both for measures (a) and (b).
- **Reference check against human review, not as ground truth.**
  - Two reviewers independently rate a stratified sample of **adult, eligible** faces on the 10-point Monk Skin Tone scale.
  - The display is calibrated, and reviewers are blind to the scores.
  - Faces are shown in an ephemeral viewer that reads the frame from the video in memory and saves only (frame index, face index, rating). No image is written.
  - Report inter-rater agreement (weighted kappa) and rank correlation with each measure. Visual ratings are one imperfect reference. Disagreements are reported, not resolved toward either side.
- **Cross-video calibration.** Apply measure (b) to the existing 227 crops as an analysis copy. Existing results and groups stay unchanged. This shows whether the old thresholds map onto (b) consistently.
- **Thresholds.**
  - Before any new label, pre-register the group definition: either ITA bands, or L* cut-points derived from the reliability and reference checks.
  - Assign groups **per person** (median over accepted frames), with a margin band around each boundary where people are marked "boundary" and not assigned.
  - The existing thresholds and all reported results stay unchanged until this is approved.

### 8.3 Proposed scan-coverage review (totals only)
1. **Author-guided segments.** The author lists time ranges where lighter adults were seen. Only those ranges are scanned densely (every frame or 5 fps).
   - **Priority range 1: 11:00 to 11:59** (frames 19,780 to 21,577 at 29.97 fps; recorded 2026-11-26).
     - The author reports a woman who appears to have lighter skin. This is a visual impression only. No brightness group is assumed for her or anyone else in this range.
     - The range is scanned densely with the adult-only exclusion (section 3a) applied first. Results are reported as totals and track-level aggregates only, with no crops, previews or contact sheets.
     - **Not scanned yet:** it waits for approval of this protocol.
2. **Denser full scan.** Scan at 2 fps (about 2,500 frames), keeping dark frames but flagging them. Report how counts change from 0.5 to 1 to 2 fps (a coverage curve).
3. **Track-level summaries.** Per short-term track: length, QC pass share, median measure (a) and (b), exposure flags. Only aggregate tables and histograms leave memory. No crops, embeddings, previews or per-face files are kept.
4. **Exclusion rule unchanged.** Age is screened first. Excluded faces are counted only, never scored, grouped or labeled.
5. **Loss audit.** Report, by measure-(b) band, the share of eligible adult faces lost to blur/size and to frontality, to see whether QC removes lighter faces disproportionately.

### 8.4 Evidence needed before calling the video useful for lighter groups
- Measure (b) is reliable within person (target above) and agrees reasonably with the blinded human reference.
- Under the pre-registered definition, at least a pre-set minimum of **distinct tracked adults** fall in a lighter band, outside the boundary margin. The minimum must be agreed before the run, for example enough to compute a person-level interval.
- Those people have enough QC-passing frames under acceptable exposure.
- Their lighter classification holds after grey-world correction and is not driven by one scene or one lighting condition.

If these hold, the video can contribute a small lighter group, likely few people. A group of a few people supports descriptive reporting, not a reliable gap estimate. If they do not hold, the conclusion stays "not identified under the validated method", with the limitations above.

### 8.5 Approvals needed before running anything
1. The skin-region measure (b), the exposure flags, and the reliability target.
2. The ephemeral human-rating viewer and two named reviewers (adult faces only, no image retained).
3. Applying measure (b) to the existing 227 crops as an analysis copy.
4. The author's list of time ranges, plus the 2 fps full scan.
5. The pre-registered group definition and the minimum number of distinct people for a usable lighter group.

## 9. Brightness-measure validation stage (approved 2026-11-26)
- **Reviewers.** Reviewer A and Reviewer B (names not recorded). The author confirmed on 2026-11-26 that both agreed to participate and were briefed on the procedure:
  - adult faces only, after the section 3a exclusion;
  - blind to every score;
  - 10-point Monk Skin Tone rating on a calibrated display;
  - faces shown from memory only, no image saved;
  - only sample id, frame index, face index and rating are recorded.
- **Frames.** The pilot's 0.5 fps frames plus the priority range 11:00 to 11:59 at 5 fps. No full-video scan.
- **Not in this stage:** dataset extraction, new group labels, expression labels, and changes to the existing dataset, thesis, deck or delivery package.

### 9.1 Results, automated part (2026-11-26)
Script `docs/dataset_expansion/validate_brightness_kuali.py prepare`. Outputs: `validation/prepare_summary.json` (aggregates) and `validation/sample_index.csv` (60 rows: sample id, frame index, face index). No image or per-face measure was written.

| Stage | Count |
|---|---|
| Frames read (pilot 0.5 fps + 11:00 to 11:59 at 5 fps) / dark-skipped | 931 / 36 |
| Faces detected | 5,777 |
| **Excluded: child or age uncertain** | **3,422 (59.2%)** |
| Eligible adults / passing QC / exposure acceptable | 2,355 / 869 / 662 |

- **Within-track reliability** (27 tracks in 11:00 to 11:59 with ≥ 3 acceptable faces): ICC 0.99 for the whole-crop score, skin L* and ITA. **This overstates reliability.** The tracks cover consecutive frames 0.2 s apart within one shot, so they test frame-to-frame stability only, not consistency across scenes or lighting. The 0.75 target is not yet tested in the intended sense.
- **Agreement between measures** (662 faces): Spearman ρ = 0.93 between the whole-crop score and skin ITA, and 0.92 between ITA with and without grey-world correction. The measures rank faces similarly, but agreement is not validity.
- **Skin ITA, published bands** (faces, not people, not groups, nothing assigned; **superseded by section 9.3**, which corrects the ITA formula):

  | Band | Faces |
  |---|---|
  | very light > 55° | 0 |
  | light 41° to 55° | 3 |
  | intermediate 28° to 41° | 11 |
  | tan 10° to 28° | 35 |
  | brown −30° to 10° | 163 |
  | dark ≤ −30° | 450 |

- **Rating sample (superseded by section 9.3).** 60 faces, one per track or sparse face, exposure acceptable, stratified into 6 ITA quantiles (7 from 11:00 to 11:59).
  - **Design gap:** the quantile strata follow the overall distribution, so the 14 faces at ITA > 28° may be barely represented, and the lighter end, the part in question, is under-sampled.
  - The sample has not been shown to anyone. A redraw that includes every acceptable face above 28° is proposed for approval.

### 9.2 Results, human reference: pending
Reviewer A and Reviewer B have not rated yet. Each runs `validate_brightness_kuali.py review --reviewer A` (or B) on a calibrated display, then `analyze` computes weighted kappa and the correlations. No agreement or validity result exists yet.

### 9.3 Count reconciliation and repaired rating sample (2026-11-26)
**Reconciliation.** In the first run (section 9.1):
- The ITA band table summed to **662**, equal to the faces with acceptable exposure. 14 of them were above 28°.
- The ITA histogram summed to **647**.
- The figure 630 does not appear in the summary or the code and could not be reproduced.
- **Cause of the 662 vs 647 gap: a formula error.** ITA was computed as `atan2(L* − 50, b*)` instead of the published `arctan((L* − 50) / b*)`.
  - For 15 faces whose skin-region median b\* was ≤ 0 (not a plausible skin chroma: a colour cast or mask error), `atan2` returned angles beyond −90°.
  - Those faces fell outside the histogram (−90° to 90°) but were counted in the "dark" band.
- **Fix.**
  - ITA now uses `arctan((L* − 50) / b*)` and is left undefined when b\* ≤ 0.
  - Those faces are counted as `chroma_invalid`, never banded, sampled or used in reliability.
  - The same rule applies to the grey-world variant (31 faces undefined there).

**Corrected counts** (same frames, same exclusion; rerun in memory):

| | Faces |
|---|---|
| Detected / excluded child or age uncertain / eligible adults / passing QC | 5,777 / 3,422 / 2,355 / 869 |
| Exposure flagged | 207 |
| Exposure acceptable but chroma invalid (b\* ≤ 0) | 15 |
| **Exposure acceptable, chroma valid (analysis pool)** | **647** |
| ITA > 55° / 41° to 55° / 28° to 41° | 0 / 3 / 11 (**14 above 28°**, unchanged) |
| ITA 10° to 28° / −30° to 10° / ≤ −30° | 35 / 163 / 435 |

The band table and the histogram now both sum to 647. Agreement with the whole-crop score is ρ = 0.945, with grey-world ITA ρ = 0.945. Within-track ICC 0.99 is unchanged and still tests frame-to-frame stability only.

**Repaired sampling procedure** (`draw_sample`, seed 42, Python `random.Random`):
1. Include **every** pool face with ITA > 28°: 14 faces, from 14 distinct tracks or sparse frames. These are not verified as 14 distinct people.
2. Split the remaining 46 slots equally over the lower bands (10° to 28°, −30° to 10°, ≤ −30°): 16 / 15 / 15.
3. Inside each band, form cells of time segment × lighting tercile:
   - Time segments: four equal quarters of the video, with 11:00 to 11:59 as its own segment.
   - Lighting terciles: frame mean grey, edges 67.7 and 86.0.
4. Shuffle the cell order randomly and visit cells round-robin, taking one random face per visit and at most one face per track.
5. Selection uses only band, segment, lighting tercile, track and seed, **never appearance**. The final order is shuffled.

**Final composition (60 faces):**
- **By band:** above 28° 14, 10° to 28° 16, −30° to 10° 15, ≤ −30° 15.
- **By time:** first quarter 11, second quarter 26, third quarter 6, fourth quarter 8, and 11:00 to 11:59 9.
- **By lighting tercile:** low 20, mid 21, high 19.
- **Time imbalance:** the second quarter is over-represented because the pool itself is concentrated there. The 14 faces above 28° are included regardless of segment.

`validation/sample_index.csv` holds only sample id, frame index and face index. The previous sample index was replaced. It had never been shown to anyone.

**Status: reviewer rating has not started. No agreement or validity result is available.**

### 9.4 Rating analysis review (2026-11-26, no code or ratings changed)
**Results** (`validation/analysis_summary.json`): rated A 59, rated B 57, paired 57.

| Metric | Value |
|---|---|
| Weighted kappa A vs B (quadratic) | 0.932 |
| Exact agreement / within one MST step | 0.649 / 0.912 |
| Spearman, mean MST vs whole-crop score (a) | −0.555 |
| Spearman, mean MST vs skin L\* | −0.524 |
| Spearman, mean MST vs skin ITA | −0.531 |

**What the agreement shows.** The two reviewers order these 57 faces very consistently (kappa 0.93). They often differ by one step (only 65% exact), and quadratic weighting forgives one-step differences. This shows the **human reference is reproducible between two raters** on this sample. It does not show that the ratings are correct skin tone: both reviewers saw the same padded crop under the same scene lighting, so they may share the same lighting bias.

**What the correlations show.** MST runs from 1 (lightest) to 10 (darkest), while L\* and ITA increase with lightness, so a **negative** sign is the expected direction. The magnitudes are moderate (about −0.52 to −0.56).
- The skin-region measures (L\*, ITA) do **not** agree better with reviewers than the old whole-crop score (−0.555). The skin mask has not shown an advantage here.
- The sample was stratified to include the extremes (all 14 faces above 28° ITA). That widens the range and tends to inflate rank correlations compared with the full pool.
- n = 57, no confidence intervals computed, and the reviewers saw background like measure (a), so the two are not independent.
- **Neither measure is validated by these results**, for this sample or the full video, and **no lighter group is established**. It is not known how the 14 high-ITA faces were rated, because per-face measures are deliberately not stored. That needs an approved analysis (see below).

**The three incomplete pairs** (indices only, no image viewed or saved):

| Sample | Frame | Face index | Reviewer A | Reviewer B |
|---|---|---|---|---|
| S011 | 30210 | 12 | skipped | skipped |
| S047 | 480 | 2 | 8 | skipped |
| S060 | 0 | 2 | 8 | skipped |

All three are deliberate skips (`s` key), not lost records. Every sample id appears exactly once in both rating files. The viewer did not record a skip reason.

**Recommendation.** Treat the skips as "not ratable by that reviewer" and keep them **out of the paired analysis**, as now. Do not ask reviewers to re-rate, because re-rating after a deliberate skip would change the protocol. If you want the reason, ask Reviewer B only whether the two skips were deliberate and why. Record it with no image shown again.

**Analysis-code findings** (`validate_brightness_kuali.py`):
1. **Why `analyze` loads InsightFace.** Per-face measures are never stored (privacy rule), so `analyze` calls `faces_for()`. That function:
   - loads all five `buffalo_l` models (detection, 3D and 2D landmarks, genderage, ArcFace recognition);
   - decodes the video sequentially, grabbing all 37,911 frames and retrieving the 59 sampled frames;
   - re-runs detection, alignment and every model on **every face in those frames**, including faces of children excluded in `prepare`. They are processed in memory only and not scored or written.

   Recomputing the measures is necessary under the current rule. The 2D-landmark and recognition models are not used.
2. **Files.**
   - `analyze` reads `sample_index.csv`, `ratings_A.csv`, `ratings_B.csv` and the video, and writes only `analysis_summary.json`.
   - `review` reads `sample_index.csv` and the video, and appends only to `ratings_<A|B>.csv`. No image is written by either.
3. **No identity guard (most important).** `review` and `analyze` take `faces[face_index]` from a fresh detection without re-checking that it is still the same eligible, QC-passing adult face. Detection is deterministic on the same CPU, model and frame, so a mismatch is unlikely, but it is **unverified**. A mismatch could have shown a reviewer a different face, which could be a child, or measured the wrong face.
4. `analyze` computes `measure_b` twice per face. Harmless but wasteful.

**Proposed minimal fix** (not applied):
- Initialise `FaceAnalysis` with `allowed_modules=["detection", "landmark_3d_68", "genderage"]`.
- In `review` and `analyze`, re-apply `eligible()`, `passes_qc()`, the exposure check and the chroma check to the selected face. If any fails, skip it without displaying it, and report the count of mismatches.
- Compute `measure_b` once.
- **Verification before relying on the current ratings:** rerun `analyze` with the guard and confirm 0 mismatches. A non-zero count would mean some ratings may refer to different faces.

**Still unknown.**
- **Cross-scene consistency:** ICC 0.99 covers frames 0.2 s apart within one shot only.
- **Distinct people:** the 14 high-ITA faces come from 14 tracks or frames, not verified as different people.
- **Lighting sensitivity:** reviewers and measure (a) both see background and scene light. Grey-world correction barely changed rankings.
- **Full-video coverage:** 0.5 fps plus one dense minute.

**Smallest next step** before deciding on a denser or full-video scan:
1. Apply the guard fix and rerun `analyze` to confirm 0 face mismatches.
2. With approval, add to `analyze` an aggregate-only breakdown: mean and spread of reviewer MST for the 14 high-ITA faces versus each lower band, with bootstrap CIs on the correlations.

That shows whether reviewers also place the high-ITA faces at the light end (MST 1 to 4), which is the minimum evidence that a lighter group might exist at all.

### 9.5 Guard fix and aggregate analysis (2026-11-26)
**Code change** (`validate_brightness_kuali.py`; `prepare` and the sampling protocol unchanged):
- `review` and `analyze` now load only detection, `landmark_3d_68` and `genderage`. The 2D landmarks and ArcFace recognition are not loaded.
- Both pass every sampled face through `guarded_face`. It re-detects the frame and requires the stored face index to exist and to point at an eligible adult that passes QC, has acceptable exposure and has valid chroma.
  - On failure the face is skipped, never displayed, scored or replaced, and the reason is counted.
  - `analyze` stops without interpreting ratings if any face fails.
  - Passing is necessary for a match. It cannot prove identity, because no identifying reference is stored.
- `measure_b` is computed once per face.
- No tests existed for this script. The guard was exercised with stub faces (missing frame, index out of range, child, failing QC) in a one-off check. Importing the script for that check created the Python bytecode cache `docs/dataset_expansion/__pycache__/validate_brightness_kuali.cpython-312.pyc`. It contains no face data, and no other file was written.

**Guard result:** 60 of 60 sample rows passed. **Mismatches 0, skips 0**: none missing, out of range, ineligible, failing QC, failing exposure, failing the mask, or chroma invalid. Ratings files and sample index unchanged.

**Timing and what the guard can show.** The guard was implemented and run **after** both reviewer sessions. Ratings were collected with the earlier, unguarded `review` (`ratings_A.csv` 08:46, `ratings_B.csv` 08:53; guard work from 08:58).
- What the guard checks: at each stored frame and face index, a face exists and is an eligible adult that passes QC, the skin mask, exposure and chroma.
- What it cannot prove: that this is the identical face the reviewers saw, because no identity reference (bounding box, embedding or fingerprint) was stored.
- The only support for that is the assumption of **deterministic re-detection**: same detector model, same video and frames, same CPU execution, giving the same faces in the same order.

**Paired sample:** 57 faces rated by both reviewers. The 3 deliberate skips (S011, S047, S060) are excluded as before.

**Agreement and correlations** (95% CIs: percentile bootstrap, 2,000 resamples, seed 42. **Resampling unit: the individual face**, drawn with replacement from the 57 paired faces. Faces are **not** assumed to be independent people: several faces may show the same person, so the CIs may be too narrow, and no person-level or cluster bootstrap was possible without identities):

| | Value | 95% CI |
|---|---|---|
| Weighted kappa A vs B | 0.932 | 0.884 to 0.963 |
| Spearman, mean MST vs whole-crop score | −0.555 | −0.745 to −0.314 |
| Spearman, mean MST vs skin L\* | −0.524 | −0.725 to −0.284 |
| Spearman, mean MST vs skin ITA | −0.531 | −0.743 to −0.275 |

**Reviewer-mean MST by skin-ITA band** (1 = lightest, 10 = darkest):

| ITA band | n paired | Mean MST (95% CI) | Median | Range | Share MST ≤ 4 |
|---|---|---|---|---|---|
| above 28° | 14 | 4.04 (3.18 to 4.93) | 4.0 | 2 to 8 | 0.64 |
| 10° to 28° | 15 | 4.10 (3.43 to 4.80) | 4.0 | 2 to 7 | 0.67 |
| −30° to 10° | 14 | 5.07 (4.39 to 5.75) | 5.0 | 3 to 7.5 | 0.29 |
| ≤ −30° | 14 | 7.25 (6.11 to 8.25) | 8.0 | 3 to 10 | 0.14 |

Above 28° minus all lower bands: −1.41 MST (95% CI −2.46 to −0.30).

Band CIs resample faces **within each band** separately. The difference CI resamples the above-28° faces and the lower-band faces separately, then differences the two means. Same resampling unit (face), resample count and seed, and the same limitation: faces in a band may repeat the same person.

**Reading.**
- Reviewer ratings follow the ITA ordering across the lower bands. The darkest ITA band is rated clearly darker.
- **The 14 high-ITA faces are rated no lighter than the 10° to 28° band** (4.04 vs 4.10, overlapping CIs). Their spread is wide (MST 2 to 8). The difference from "all lower" is driven mainly by the darkest band.
- So the reviewers do **not** separate the high-ITA faces from the adjacent band. That is no support yet for a distinct lighter group defined by ITA > 28°.
- It also does not show that lighter-skinned adults are absent: n is small, the sample over-represents high ITA by design (which affects the correlations), and reviewer agreement is not evidence of measurement validity.
- The moderate correlations (CIs roughly −0.75 to −0.28) and the high-ITA faces rated up to MST 8 suggest lighting or mask effects remain in the measures.

**Validation outcome (recorded 2026-11-26): inconclusive regarding a distinct lighter group.**
- Against the **adjacent** 10° to 28° band, the high-ITA faces are not rated lighter (4.04 vs 4.10, overlapping CIs).
- Against **all lower bands combined**, they are rated lighter (−1.41, CI −2.46 to −0.30), but that contrast is driven mainly by the darkest band.
- Neither brightness measure is validated by this stage.
- The result does not show that lighter-skinned adults are absent from the video.
