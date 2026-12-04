# FER annotation protocol for the three-group candidates (DRAFT v2)

**Status:** draft v2, updated 2026-11-26. The label set and the decisions in section 2 are approved by the author. The **operational definitions in section 4 are proposed and need approval** before the pilot starts. The evaluation class subset (section 11) is unresolved. Annotation has not started.

**Scope:** 2,320 original crops (Dark 1,769, Dark Medium 494, Light Medium 57) from `pesta_babi.mp4` and `kuali-merah-putih.mp4`, after the exclusions in `exclusions_3groups_2026-11-26/`. These are crop counts, not people. One annotator. The 227 legacy crops and their labels are a separate set and are not reused.

## 1. Label sets found in the repository (for reference)

| Set | Labels | Source | Role |
|---|---|---|---|
| A. PAPUAN V2 Label Studio | Angry, Disgust, Fear, Happy, Sad, Surprise, Neutral; confidence High / Medium / Low | `tools/papuan_v2/label_studio_config.py:40-41` | Earlier interface, no "cannot determine" |
| **B. EXP-012 round 2 (approved)** | Angry, Disgust, Fear, Happy, Sad, Surprise, Neutral, **Ambiguous** | `tools/exp012/relabel_config.py:55-78`, `experiments/EXP-012-relabel/README.md:18-19` | Annotation set |
| C. Five evaluation classes | Fear, Happy, Neutral, Sad, Surprise | `tools/exp012/relabel_config.py:56`, `docs/R7_5_CLASS_DECISION.md` | Evaluation subset, not an annotation set |
| D. EXP-012 evaluated classes | 4 classes (`min_class_count: 5`) | commit `bc8df93`, `experiments/EXP-012-relabel/results/config.json` | Evaluation subset, not an annotation set |

## 2. Approved decisions (author, 2026-11-26)
1. **Label set B**, with exactly one required choice per crop: Angry, Disgust, Fear, Happy, Sad, Surprise, Neutral, Ambiguous. Confidence (High / Medium / Low) stays optional.
2. **The 50 pilot crops count toward the final dataset**, unless the protocol is materially revised after the pilot. A material revision means any of these: a change to the label set, a change to a definition that would change a pilot label, or a change to the Ambiguous or technical-failure rules. Pilot crops are then relabeled under the new version.
3. **Technical image failures are recorded separately** from emotion labels and are never an emotion class.
4. **Operational definitions are written before the pilot** (section 4, proposed).
5. **The evaluation class subset is not chosen here** (section 11).

## 3. What the annotator judges
Judge the **dominant facial expression visible in the original crop**. Judge the face's appearance only. Do not guess the person's real feeling, and do not use the scene, the event or other faces. The original crop is the only image shown. There is no landmark overlay and no CLAHE copy.

## 4. Operational definitions (PROPOSED, need approval)
These were written for this protocol. They are **not** taken from EXP-012 or any other repository source, which has class names only. They describe typical visible signs. A crop does not need every sign listed.

| Label | Choose it when the face mainly shows… |
|---|---|
| **Happy** | A smile: lip corners pulled up and back, often with raised cheeks and narrowed or "crinkled" eyes. A broad laugh counts. |
| **Sad** | Lip corners pulled down, inner ends of the eyebrows raised or drawn together, drooping upper eyelids or a downward gaze with a downturned mouth. |
| **Angry** | Eyebrows pulled down and together, a hard stare or narrowed eyes, lips pressed tightly together or mouth open and tense, as if shouting. |
| **Fear** | Eyebrows raised and drawn together, upper eyelids raised so more white of the eye shows, lips stretched sideways or mouth tense and slightly open. |
| **Surprise** | Eyebrows raised high and curved, eyes wide open, jaw dropped with the mouth open and relaxed. Usually brief. |
| **Disgust** | Nose wrinkled, upper lip raised, sometimes with lowered brows. |
| **Neutral** | A relaxed face with no clear expression: brows, eyes and mouth at rest. Talking with no other expressive sign is Neutral. |
| **Ambiguous** | The face is visible and readable, but no single expression is dominant, or the signs are too weak or conflicting to choose with reasonable confidence. |

Notes for the annotator:
- **Fear and Surprise** both raise the brows and open the eyes. Choose Fear when the brows are also drawn together or the lips stretched; choose Surprise when the mouth is open and relaxed.
- **Angry and Disgust:** choose Disgust only when the nose wrinkle or raised upper lip is visible.
- **Talking or chewing** moves the mouth. Use the eyes and brows to decide, and choose Neutral if nothing else shows.
- **Squinting into the sun** or other lighting effects alone are not Angry or Happy.

## 5. Mixed, ambiguous, occluded and unrecognisable expressions
| Case | Rule |
|---|---|
| Mixed, but one expression clearly dominates | The dominant expression, with confidence Medium or Low if wanted |
| Mixed with no dominant expression, or very weak or conflicting signs | **Ambiguous** |
| Partly occluded (hand, object, hair, another person) but the brows, eyes and mouth needed to decide are visible | Judge normally |
| Occlusion hides the regions needed to decide | **Ambiguous** if the face is otherwise fine. Use the technical flag only if the crop itself is unusable (section 6) |
| The face cannot be read at all because of the image | **Technical failure flag** (section 6), no emotion label |

Ambiguous is about the **expression**. The technical flag is about the **image**.

## 6. Technical-failure flag (separate from emotion labels)
Set it only when the crop cannot be judged because of the image itself. When it is set, no emotion label is recorded for that crop.

| Flag | Use when |
|---|---|
| `not_a_face` | The crop shows something other than a human face (false detection) |
| `face_cut_off` | Most of the face is outside the crop |
| `too_blurred_or_small` | Too blurred, small or compressed to see the brows, eyes or mouth |
| `too_dark_or_bright` | Lighting makes the face unreadable |
| `other_technical` | Any other image problem; describe it in the note |

Candidates already passed automatic QC, so this flag should be rare. Frequent use in the pilot would mean the QC needs review.

## 7. Blinding
- The annotator sees only the **case ID and the original crop**.
- No model prediction, model name, previous label, brightness score or group, source video, frame, timestamp or identity information is shown.
- No model is run on these crops before labels are frozen.
- Case order is a seeded shuffle (seed 20261126). The mapping in `pilot_manifest.csv` is not opened during annotation.

*Limit:* skin brightness and scene are visible in the crops themselves, so full blinding is not possible.

## 8. Recording
Per crop, record:
- case ID
- one of: emotion label, or technical flag (exactly one is required)
- optional confidence
- optional note
- annotator role ("annotator 1", no name)
- timestamp
- protocol version `draft-v2`
- label set `B`

The output is a new file in the restricted pilot folder. It never overwrites an existing file and is kept separate from the candidate manifest. Group and source are joined only after annotation is complete.

## 9. Tool
`data/expansion_pilot50_2026-11-26/annotation_tool.html` is a local page with no network access. Unlocked for the pilot on 2026-11-26 (`LOCKED = false`). It shows neutral copies `crops/P01.jpg` to `crops/P50.jpg` (byte-identical to the originals, mapping in `pilot_neutral_crops.csv`). It does not autosave: export before closing the page.

## 10. Pilot
50 crops chosen by `docs/dataset_expansion/select_pilot_50.py`, seed `20261126`. Per source (pesta_babi and Kuali): Dark 10, Dark Medium 8, Light Medium 7. Allocation is by crop, not by person. After the pilot, review: the label distribution, how often Ambiguous and the technical flag were used, and any definition that was hard to apply. Then decide whether the protocol changed materially (section 2, item 2).

## 11. Unresolved: evaluation class subset
Annotation uses all 8 options. Which classes will be **evaluated** is not decided. The options in the repository are:
- the fixed five classes (C)
- a minimum class-count rule like EXP-012's `min_class_count: 5`, which gave 4 classes there (D)
- another rule

This must be fixed **before** any model is evaluated on the new labels, not after looking at results.

## 12. Other open items
1. Approval of the definitions in section 4.
2. Whether confidence becomes required.
3. Near-repeat crops: only flagged pairs were excluded, so similar crops of the same face a few seconds apart may still appear.
4. Annotation tool for the full 2,320 crops: this local page or Label Studio (as in EXP-012).

## 13. Changes in draft-v3 (2026-11-30)
These additions do not change the expression label set, the definitions or the Ambiguous and technical-failure rules, so the pilot labels stay valid for expression.
- **Monk skin tone** (1 lightest to 10 darkest, or `?`) is recorded for every crop, judged from the cheeks and forehead. It is required unless a technical failure is set. A 60-face check on 2026-11-30 gave ICC(2,1) = 0.93 across three raters.
- **Three annotators** (A1, A2, A3), no names recorded.
  - Batch B00 is the 50 pilot crops, labelled by all three first as calibration.
  - Of the other 2,270 crops, 25% (568) are labelled by all three, for agreement. The rest are split evenly.
  - Each annotator gets about 1,135 crops in batches of 100, each in their own order.
- Pages: `data/expansion_annotation_2026-11-30/pages/<annotator>_<batch>.html`. Mapping and assignment are in the same folder and are not opened by annotators.
- Built by `docs/dataset_expansion/make_annotation_batches.py` from `annotation_page_template.html`.
