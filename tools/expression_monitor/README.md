# Expression Monitor

A local camera app that tracks visible faces and shows how the project's
expression models read each one over time.

```bash
uv run python tools/expression_monitor/server.py   # http://localhost:8770
uv run pytest tests/test_expression_monitor.py
```

Choose **Webcam** or **Video file** above the preview.

- **Webcam:** press **Start camera** and allow access. Permission is requested only then.
- **Video file:** drop a file on the preview or choose one (MP4/H.264 and WebM; MOV only if the browser can decode it). The file is played by the browser from a local object URL and is never uploaded. Each sampled frame is sent as a JPEG to the analysis server on 127.0.0.1, analyzed in memory and discarded. Nothing is saved.

Both sources use the same pipeline: one detection pass, SORT tracking, returning-face recovery and every expression configuration.

## How it works

```
browser (static/)  --JPEG frame, one at a time-->  server.py
                                                     engine.Session.process()
                                                       1 detection pass (InsightFace SCRFD)
                                                       tracker.Tracker.update()   boxes -> track ids
                                                       per confirmed face: padded crop -> every configuration
                                                       history.History            bounded, per face
                   <--tracks, results, selected face's history--
```

- `configs.py`: the model configurations, checkpoint path and class mappings.
- `tracker.py`: SORT-style tracking that predicts boxes with constant velocity and matches them by IoU with the Hungarian algorithm. It uses no appearance features, so a face that leaves for longer than `max_missed` frames gets a new number when it returns.
- `engine.py`: loads the models, detects faces, tracks them and runs inference. One model failing never stops the others.
- `history.py`: a raw-score history for each face, holding the last 150 points.
- `server.py`: a standard-library HTTP server that serves `static/` and `/api/*`.
- `static/`: the page, written in plain HTML, CSS and JS with no framework.

## Configurations

| Shown as | Status | Evidence |
|---|---|---|
| Inclusive model · Expression features | active, shown on the picture | `tools/realtime_demo/artifacts/inclusive_expression_head_demo.npz`, thesis iteration 3 (adapted HSEmotion head) |
| HSEmotion · Original | active | `enet_b0_8_best_vgaf`, the same model as `src/fer_dataset/pipeline/emotion_classifier.py` (EXP-005/010) |
| HSEmotion · Enhanced contrast | active | EXP-006 Strategy B CLAHE (`fer_dataset.shared.clahe`), whose saved predictions were analyzed in EXP-011 |
| ArcFace · Original | active | `tools/realtime_demo/artifacts/arcface_lr_demo_model.joblib` |
| ArcFace · Enhanced contrast | disabled | no experiment evaluated ArcFace on CLAHE crops |

About the inclusive expression model (`inclusive.py`):

- Steps: dynamic CLAHE on the BGR crop, then RGB, then HSEmotion's raw 1280-d features (`onnx::Gemm_952`), then a 7-class head that starts at HSEmotion's own classifier and is adapted to the Papuan crops. These are the same steps as `docs/dataset_expansion/evaluate_head_adaptation_2026-12-04.py`.
- The head is built by `docs/dataset_expansion/build_inclusive_expression_head_demo_2026-12-04.py`, fit once on the 358 iteration-2 majority-label crops with lambda 0.1. Accuracy claims come only from the cross-validated iteration-3 results, never from this checkpoint.
- Checked on 40 iteration-2 crops: the live features equal the evaluation features exactly, and live predictions equal offline predictions 40 of 40.

About the ArcFace checkpoint:

- Its line in the score-over-time chart is almost flat for one person. This is expected, not a bug: the ArcFace embedding encodes identity, so it barely changes when the same person changes expression. On iteration-2 crops its mean P(Happy) is 0.161 on 40 Happy crops and 0.155 on 40 Neutral crops, against 0.774 and 0.131 for the inclusive expression model.

- It is a demo checkpoint, fit once on the 135 round-1 crops with 5 classes and the EXP-007/010 hyperparameters (see its metadata JSON).
- It is not the EXP-012 model.
- No research result was computed with it.

About EXP-012 (Protocol B: 72 crops, 4 classes, 61.1% out-of-fold accuracy):

- It saved no model. `tools/exp012/train_eval_round2.py` fits and discards one classifier per fold.
- Running it live would require retraining, so it is not offered.

Preprocessing matches the research pipeline:

- **Crop:** the detected box plus 20% padding, clipped to the frame, as in `face_detector.py`. HSEmotion receives the crop converted to RGB. The research scripts of iteration 1 passed BGR, a bug found in thesis iteration 2. Checked on 40 iteration-2 crops: live HSEmotion predictions match the iteration-2 RGB predictions 40 of 40.
- **ArcFace:** uses the embedding InsightFace computes from the same detection.
- **Class names:** HSEmotion's Anger, Happiness and Sadness become Angry, Happy and Sad.

Checked on a research frame (`frame_000008`): the live crops have the same size as the saved crops, and the HSEmotion scores differ from those on the saved crops by at most 0.01, because of JPEG re-encoding.

## Faces that return (re-identification)

This feature is always on for every webcam or video session; there is no toggle. A note under the controls explains it. The app assumes the operator has consent from everyone recorded.

It works in two stages:

1. **Normal tracking (`tracker.py`):** IoU/SORT matching keeps track ids whenever it can. The tracker's only additions are a hook that delays handing out new numbers until recovery has had a chance, and `adopt()`, which gives a new track an old face's identity.
2. **Recovery (`reid.py`):** a new track that has not received a number yet is compared with faces that are temporarily lost. This covers faces that are briefly missed and faces dropped within the last 30 s. A new track takes over an old face's id and number only if all of the following hold:
   - its cosine similarity to that face's reference is at least **0.55**;
   - it beats every other candidate in both directions (other old faces for this detection, and other detections for this old face) by at least **0.15**;
   - the pairing is one-to-one (Hungarian assignment).

   Otherwise it gets a new number. Faces that are visible are never reassigned by appearance.

Inputs and storage:

- **Embedding:** the L2-normalized ArcFace `normed_embedding` (buffalo_l `w600k_r50`, a face-recognition model). InsightFace already computes it in the single detection pass, so recovery runs no extra model. The expression classifier and its outputs are not used for recovery.
- **Reference:** the mean of each face's last 5 embeddings, renormalized.
- **Gallery contents:** in memory only, per face: number, embeddings, one 64 px thumbnail, last-seen time, last box and state. At most 16 lost faces are held.
- **Deletion:** entries are removed 30 s after a face was last seen (`Gallery.window_s`; candidates older than that are never matched, even if the tracker still holds the face). Everything is also cleared when a session ends: stopping the camera, choosing another video, switching source, or seeking. Nothing is written to disk or to logs.

### Where 0.55 / 0.15 come from

`calibrate_reid.py` ran the live detector on 40 segments of 20 s, sampled across `data/raw/videos/pesta_babi.mp4` at 2 frames per second. Frames were resized to 640 px wide, the size the page sends. That gave 1,600 frames and 3,096 faces, processed in memory. The output is `reid_calibration.json`, which holds aggregate numbers only. An earlier run at full 1080p resolution gave nearly identical distributions: different-person 99.9th percentile 0.530 instead of 0.538, and 0 instead of 3 wrong restores.

There are no identity labels, so the script relies on two facts:

- **Different people:** two faces in the same frame are always different people. There were 12,073 such pairs. Their similarity has a 99th percentile of 0.40, a 99.9th percentile of 0.538, and a maximum of 0.69.
- **Same person:** a face linked unambiguously to the next frame (IoU ≥ 0.5) is the same person. There were 618 pairs at least 2 s apart. Their similarity has a 5th percentile of 0.60 and a median of 0.91.

The decision rule was then simulated: each later face from a chain was matched against all chains in its segment. With no margin, about 8% of decisions went to the wrong chain at any threshold. Many of these are probably the same person split into two chains, so 8% is an upper bound. A margin of 0.15 brought wrong restores down to 3 of 618 (0.5%). Those 3 remain at every threshold up to 0.70 and beat the true chain by at least 0.15, which fits one person split into two chains rather than two people confused.

**0.55** was chosen because it is just above the 99.9th percentile of different-person similarity. At 0.55 / 0.15, 74% of genuine returns are restored and the rest get a new number. The margin does not help when a newcomer is compared with a gallery that does not contain them. In that case, 0.075% of different-person pairs reach 0.55, roughly 1 in 1,300 comparisons with each held face. `tests/test_expression_monitor.py` checks that the defaults still match the calibration file.

Limits of this evidence:

- The footage is one source video with small, dark faces, sampled at 2 fps.
- "Same person" pairs come from continuous tracking, which is easier than a person leaving and coming back.
- No consented webcam footage was available, so live performance on a laptop camera is untested.
- Nobody in this footage was asked for consent (see `docs/thesis-latex/TODO.md`). It was processed only to produce aggregate statistics.

## Duplicate face numbers (investigated)

The real `Session` was replayed on 10 minutes of the source video (5 segments of 120 s at 0.4 s steps, 640 px frames). For every new face number, the replay recorded what the recovery stage saw.

**Root cause:** face numbers were handed out after only 2 consecutive detections (`min_hits=2`). Small or partial background faces that flicker in and out each got a number:

- 172 of 385 numbers (45%) were seen for at most 2 samples (≤0.8 s).
- **Fix:** `min_hits=3`, which reduced this to 252 numbers, 77 of them that short.
- New tracks also get 3 chances to be recovered before they are numbered, instead of 2.

**Not the cause** (measured over 340 new numbers in 3 of the segments):

- **Matching rules:** for 325 of the 340, nothing similar enough existed anywhere earlier in the segment, including faces that had expired or been dropped. These look like genuinely different people; the footage has crowd scenes.
- **Margin:** ambiguity blocked only 5.
- **Window and cap:** the 30 s window blocked 2, and the 16-face lost cap blocked 1. Raising the cap to 64 changed nothing measurable (385 → 389 numbers), so it stays at 16.
- **Scene cuts:** 35 detected cuts produced 3 overlap links across a cut, 1 of them probably a wrong merge.
  - Frame-to-frame color-histogram correlation shows no gap that separates cuts from camera moves: 93% of values are above 0.9, and the rest spread evenly between 0 and 0.9.
  - A false cut would create duplicates. So there is no scene-cut reset; spatial tracking is unchanged.

**Also fixed:** while a face was missed, the tracker kept adding its last velocity to all four box corners, so lost boxes drifted and grew without limit. This was visible as huge dashed boxes after scene cuts.

- Lost boxes now coast on center motion only, keeping their size, and the velocity halves on each miss.
- Matched tracks predict exactly as before.
- Replay after the fix: 257 numbers instead of 253 and 82 recoveries instead of 81, so no regression.

**Not added:** a face-size gate on embeddings. Same-face similarity is less reliable for small faces: 13–24% fall below 0.55 for faces under about 40 px in the 640 px frame, versus about 5% for larger faces. There is no clear cutoff, so no threshold was invented.

**Unchanged:** the threshold (0.55), margin (0.15), 30 s window, SORT matching, and one-to-one assignment.

## Tracked faces panel

- **Layout:** the list scrolls on its own (max 300 px), so the page and the preview don't move as it grows.
- **Order:** faces in view come first, then temporarily lost faces, each group sorted by face number. The selected face stays highlighted, and the scroll position is kept between updates.
- **Size:** the list is bounded by the server: active tracks plus at most 16 lost faces. Faces gone longer than 30 s disappear.

## Expression summary

- **Counting:** session time (video time for files, clock time for the webcam) is cut into 1 s intervals. For each face and each model, an interval counts once, using the latest prediction that model made in it. Frame rate therefore doesn't weight the result, and seconds with no valid reading are left out, never filled in.
- **Separation:** each model configuration is counted on its own, and the page shows the model it is using.
- **Whole session:** face numbers issued, session length, the most frequently predicted expression, and the distribution across all faces.
- **Selected face:** seconds with a reading, the most frequently predicted expression, the distribution, the number of expression changes, and a timeline strip.
- **Memory:** totals are small counters. Per-face timelines are run-length encoded and bounded (300 segments for each of at most 200 faces).
- **Clearing:** the summary is cleared with the session (stop, seek, switching source, or choosing another video). It is not updated while a video is paused, because no frames are sent.

## Sessions, video time and seeking

- **Ending a session:** `POST /api/reset` ends the session. It clears tracks, history and the gallery, and returns a new `epoch`. Every frame carries that epoch, and the server refuses frames from an earlier one (HTTP 409), so a frame still in flight from before a seek can never leak into the new session.
- **Video time:** video frames also carry `t`, the position in the video in seconds. The server uses it instead of the clock, so face durations, the 30 s recovery window and the graph all follow video time. The graph axis shows video timestamps.
- **No repeated frames:** a frame whose `t` is not later than the previous one is refused, so the same video frame is never processed twice. A paused or seeking video sends nothing.
- **Seeking:** jumping to another position starts a new session, so faces in unrelated parts of the video are never linked. Face numbering restarts at Face 01.
- **Webcam frames:** these have no `t` and use the server clock.
- **Frame sampling:** the page sends one frame at a time, the next as soon as the previous answer arrives. Video is therefore sampled at whatever rate the computer can analyze, roughly 2–4 frames per second of video on a laptop CPU. It is not analyzed frame by frame.

## Limits

- Confidence scores are model outputs. They are not calibrated against each other and are not the probability that someone feels an emotion.
- The thesis accuracy figures describe fixed evaluation sets. They do not describe accuracy on live video.
- On a laptop CPU, a frame with three faces takes about 0.3–0.7 s, so labels update roughly twice a second. At most 4 faces are analyzed per frame, largest first.
- Live ArcFace embeddings come from alignment on the full frame. The research embeddings were computed by detecting faces again on the saved crops.
