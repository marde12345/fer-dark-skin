# Exclusion and review flags for the three-group candidates (2026-11-26)

## Files
| File | Purpose |
|---|---|
| `exclusion_manifest.csv` | One row per flagged crop (93 rows): status `exclude` or `needs_review`, reason, related crop with time gap, box overlap and similarity, source, frame, time, brightness group, provenance |
| `exclusion_summary.json` | Pair counts, unique crop counts, remaining candidates, path and integrity checks |
| `../build_exclusion_manifest_3groups.py` | Script that produced both files |

## Method
The script rereads the two extraction manifests in `data/expansion_3groups_2026-11-26/` and recomputes the review of 26 November 2026 in memory. It compares crop pixels without displaying them. Similarity is the correlation of greyscale crops resized to 64×64. Box overlap is the IoU of the saved face boxes, which exists only for new crops because legacy crops have no saved boxes.

| Pair type | Category | Rule |
|---|---|---|
| Near duplicate | near_identical_repeat | similarity ≥ 0.90, IoU ≥ 0.5 and gap ≤ 4 s |
| Near duplicate | clearly different (not flagged) | similarity < 0.60 or IoU < 0.05 |
| Near duplicate | uncertain | everything else |
| Legacy overlap | same_frame_labeled_overlap | gap = 0 s |
| Legacy overlap | likely_adjacent_labeled_overlap | gap > 0 and similarity ≥ 0.85 |
| Legacy overlap | uncertain | similarity 0.60 to < 0.85 |
| Legacy overlap | clearly different (not flagged) | similarity < 0.60 |

In each pair the later, flagged crop is excluded or marked, and the earlier crop stays. The script stops without writing anything if its counts differ from the approved review. They matched: 60/12/18 for pesta_babi, 0/0/1 for Kuali and 4/5/5/6 for legacy overlaps.

These thresholds are review cut-offs. They are not validated identity or deduplication thresholds. No label from the 227 labeled crops was read.

## Counts
| Category | Pairs | Unique crops | Status |
|---|---|---|---|
| near_identical_repeat | 60 | 60 | exclude |
| same_frame_labeled_overlap | 4 | 4 | exclude |
| likely_adjacent_labeled_overlap | 5 | 5 | exclude |
| uncertain (19 near duplicate, 5 legacy) | 24 | 24 | needs_review, kept |

No crop has more than one flag. 14 excluded crops are paired with a crop that is also excluded, which happens in runs of three or more repeats. Each run keeps its first crop. Two `needs_review` crops (`pesta_babi_f0110100_face03`, `pesta_babi_f0115150_face01`) are paired with an excluded crop.

## Remaining candidates (2,410 − 69 = 2,341, including the 24 needs_review crops)
| Group | pesta_babi | Kuali | Total |
|---|---|---|---|
| Dark | 1,053 | 727 | 1,780 |
| Dark Medium | 315 | 189 | 504 |
| Light Medium | 35 | 22 | 57 |

These are crop counts, not counts of people. Person identities are not validated and `person_id` stays blank.

## Manual review of the 24 uncertain cases (2026-11-26)
The author reviewed each pair visually in the restricted review page and decided keep or exclude. The completed sheet is `data/expansion_review_2026-11-26_needs_review_24/review_cases_completed.csv` (SHA-256 `4f03907a…486e`). Its 24 cases, crop IDs, metadata and pairings were checked against `review_cases.csv` before applying.

| Pair type | Kept | Excluded |
|---|---|---|
| Near duplicate (19) | 1 (`kuali-merah-putih_f0006114_face03`) | 18 |
| Legacy overlap (5) | 2 (`pesta_babi_f0000150_face04`, `pesta_babi_f0000500_face01`) | 3 |
| Total | 3 | 21 |

Kept crops have status `keep_after_review`. `exclusion_manifest.csv` now has the columns `manual_review_decision` and `manual_review_provenance`. The pre-review files are kept as `exclusion_manifest_pre_review.csv` and `exclusion_summary_pre_review.json`. The review decided only whether two crops repeat the same image, not whether they show the same person.

## Final candidates after review (2,410 − 90 = 2,320)
| Group | pesta_babi | Kuali | Total |
|---|---|---|---|
| Dark | 1,042 | 727 | 1,769 |
| Dark Medium | 305 | 189 | 494 |
| Light Medium | 35 | 22 | 57 |
| Total | 1,382 | 938 | 2,320 |

These are crop counts, not counts of people.

## Limits
- Each crop is compared only with its single closest earlier crop (dHash within 4 bits) and, for legacy crops, only within 0.25 s. Repeats outside those windows are not flagged.
- Similarity and time closeness do not show whether two crops are the same person.
- Excluded crops remain on disk unchanged. The script only lists them.
