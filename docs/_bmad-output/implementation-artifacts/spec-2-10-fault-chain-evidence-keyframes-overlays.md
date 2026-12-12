---
title: 'Story 2.10: Build the fault chain, evidence IDs, key frames and overlays'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '7135517801cedfcc9c06afe88bf682fe4eae2875'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** After Story 2.9 a successful result decides each fault, but `evidence` and `key_frames` are empty, verified faults have no chain, drill or mobility, and `on_step` always passes an empty `partial_evidence`. FR-10/FR-11/AR-11–13/AD-5 need every claim to point to a numbered measurement and a key-frame still with overlay geometry.

**Approach:** A new `evidence.py` module assigns the stable evidence IDs, builds the key-frame overlays (normalised to the JPEG) and the verified faults' chain/drill/mobility from the rule table. The pipeline writes the three key-frame JPEGs during `events` (before `events` is reported done), passes `partial_evidence` through `on_step`, and fills `evidence`, `key_frames` and the faults at the end. `VideoReader` gains a one-pass read of the three event frames and a JPEG writer (cv2 stays in the adapter).

## Boundaries & Constraints

**Always:**
- **Evidence IDs** (AR-12, AD-10): `E1` = address key frame, `E2` = impact key frame, `E3 … E(2+n)` = one per item in `measurements` (all of `rules.faults` in order, reserve sway included → today E3 hip_toward_ball, E4 posture_angle_change, E5 hand_path_over_top, E6 trail_hip_sway), `E(3+n)` = top key frame (today E7). IDs are a pure function of the rule table, computed once; the `evidence` list is ordered by ID number. Key-frame items: `kind key_frame`, `event`, `label` "Address frame" / "Impact frame" / "Top frame", `frame_index`, `t_ms`. Measurement items: `kind measurement`, `measurement_key`, `label` = measurement label, `display` = measurement display.
- **Key frames** (AR-13, AD-17): `out_dir/keyframes/{address,top,impact}.jpg`, plain JPEG of the full upright frame scaled so the long side is ≤ 1280 px (same size as the pose frames: `_scaled_size(w, h, 1280)`), aspect kept, never cropped. Read in **one** extra pass over the stream (ffmpeg select of exactly those three indices; `frames()` fallback without ffmpeg). Written before `report("events","done")`. Only `adapters/video_cv.py` imports `cv2`.
- **`KeyFrame`** in `key_frames`, order address, top, impact: `image` "keyframes/<event>.jpg", JPEG `width`/`height`, `overlay`.
- **Overlay** (normalised to the JPEG: `x = px_x / clip.width`, `y = px_y / clip.height`, from the smoothed window track the measurements used; equal to JPEG pixel / JPEG size): on every key frame, a point per joint with visibility ≥ `measures.MIN_JOINT_VISIBILITY` carrying `joint` and `visibility`, and body-line segments (fixed skeleton pairs) between included joints; a `mid_hip` point with `ring: true` on address and impact; a dashed vertical segment `role address_line` at the address mid-hip x from y 0 to 1 on address and impact; on impact the address pose's body lines as dashed `role ghost` segments and a solid `arrow` `role dimension` from (address mid-hip x, impact mid-hip y) to the impact mid-hip, `label` = the `hip_toward_ball` measurement's `display` (verbatim, e.g. "7% of body height"); on top, the hand path (`events.hand_points`, usable rows) as two polylines `role backswing_path` (address…top, solid) and `role downswing_path` (top…impact, dashed) (`[ASSUMPTION]`, D1). No club geometry. Any item with a coordinate outside [0, 1] is dropped (never clamped); a polyline keeps only in-frame points and is dropped under 2.
- **Schema additions** (no `schema_version` bump: no result has been stored yet): every overlay item gets `role: Literal["pose","hip","address_line","ghost","dimension","backswing_path","downswing_path"]`; `OverlayPoint` gets `joint: str` (a `Joint` value or `"mid_hip"`), `visibility: Unit01`, `ring: bool = False`; `OverlayArrow` gets `label: Text | None = None`; `Exercise` gets `notice: Text | None = None`.
- **Chain** (FR-10), verified faults only: `[cause(label=fault.cause, likely=True), mechanism(label=fault.mechanism, likely=False), fault(label=fault.label, likely=False)]`; every link's `evidence_ids` = the deciding measurement's ID plus the IDs of exactly the fault's `key_frames` events, sorted by number (early extension: E1, E2, E3; over the top: E2, E5, E7).
- **Drill / mobility** (FR-11): verified faults only, copied from the fault's rules mapping (`name`, `dose`, `instructions`); `mobility.notice` = `coach.medical_notice`, `drill.notice` None. Possible and absent faults: `chain []`, `drill`/`mobility` None.
- **partial_evidence** (AD-5): `[]` on every report up to and including `events running`; from `events done` the key-frame items (E1, E2, E(3+n), by ID); from `measurements done` all items. Same objects/IDs as the final `evidence`. Rejection reports carry `[]`; rejections keep `evidence == []`, `key_frames == []`, no keyframes folder content required.
- The result snapshots its texts (AR-11): nothing references the rule table after `analyse()` returns.

**Never:**
- No change to `config/rules.yaml`, `eval/labels.yaml`, thresholds, PRD/UX/architecture docs, `.env`, `sprint-status.yaml`; no writes outside `out_dir`; never open evaluation-split clips; `EVAL_DATA_DIR` read-only.
- No explanation text (Epic 4); no club tracking; no crop.
- No re-decode per key frame (three separate seeks to frame n would decode the stream three times).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Clean swing | default golfer | 7 evidence items E1…E7 (E7 top), 3 key frames + JPEGs, every fault absent with empty chain/drill/mobility | — |
| Clear early extension (SM-4) | `hip_shift` 0.12 | early_extension verified: band, chain cause/mechanism/fault with E1,E2,E3, drill + mobility with notice; arrow label = E3 display | — |
| Possible fault | `hip_shift` 0.07 | early_extension possible: chain [], drill/mobility None | — |
| Same input twice | identical clip | identical evidence IDs; sorting/shuffling the list changes no ID | — |
| Rejection | face-on / undecodable | `evidence []`, `key_frames []`, every partial_evidence `[]` | — |
| Rules edited after | serialised result, edited rules copy | result JSON, labels, chain, drill, mobility unchanged | — |
| Joint off frame | a joint x < 0 | its point and segments omitted, rest kept | — |
| Large clip | 1920×1080 | JPEG 1280×720; overlay = px / 1920, px / 1080 | — |
| Small clip | 64×48 | JPEG 64×48 (never upscaled) | — |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/result.py` -- `Exercise` (~line 133), `OverlayPoint/Segment/Arrow/Polyline` (~186-215), `KeyFrame`, `EvidenceItem`; add the fields above; update docstring (Story 2.10 fills evidence, key_frames, chain/drill/mobility).
- `backend/engine/src/aicoach_engine/evidence.py` -- **new**: `evidence_ids(rules) -> mapping` (event/measurement key → ID), `key_frame_items(events, ids)`, `measurement_items(measurements, ids)`, `with_practice(faults, rules, ids) -> list[FaultItem]` (chain/drill/mobility for verified), `overlays(track, events, measurements, jpeg sizes, clip size) -> dict[event, list[OverlayItem]]`, `SKELETON` pairs. Pure (no cv2).
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `VideoReader.pose_frames`/`_ffmpeg_frames(…, wanted: range)` (~line 230+): generalise or add `still_frames(indices, long_side)` returning the frames for a sorted set of indices in one pass; add `write_jpeg(path, image)` (`cv2.imwrite`); `_scaled_size` reusable for JPEG size.
- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse()`: `report()` gains a partial list; in `events` after detection: read stills, write `out/keyframes/*.jpg`, then `report("events","done")` with key-frame items; after measurements `done` with all items; after `rules`, fill faults via `with_practice`, `evidence`, `key_frames` (overlays built from `track` before `del track`). Docstring update.
- `backend/engine/src/aicoach_engine/events.py` -- `hand_points(track)` (visibility-weighted wrists) for the hand-path polylines.
- `backend/engine/src/aicoach_engine/measures.py` -- `MIN_JOINT_VISIBILITY` (0.3), `swing_for` (address mid-hip/ball); read only.
- `backend/engine/src/aicoach_engine/decide.py` -- `fault_items` builds faults with empty chain; docstring mentions Story 2.10 fills it.
- `backend/tests/engine/conftest.py` -- `make_clip(size=…)`, `FakeEstimator.hip_shift`, `golfer_joints`.
- `backend/tests/engine/test_analyse.py` -- `_run` asserts every partial_evidence is `[]` (~line 49) and `_assert_empty_later_sections` asserts `evidence == []`/`key_frames == []`/chain empty (~79-100): update for success vs rejection.
- `backend/tests/engine/test_result.py` -- schema round-trip/validation tests; extend for new fields.
- `config/rules.yaml` (read only) -- `cause`, `mechanism`, `drill`, `mobility`, `key_frames`, `coach.medical_notice`.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/result.py` -- schema additions + docstring.
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- one-pass stills reader, `write_jpeg`.
- `backend/engine/src/aicoach_engine/evidence.py` -- new module per Boundaries, module docstring.
- `backend/engine/src/aicoach_engine/pipeline.py` -- key frames in `events`, partial_evidence, final evidence/key_frames/faults; docstring.
- `backend/engine/src/aicoach_engine/decide.py` -- docstring only.
- `backend/tests/engine/test_evidence.py` -- new, no video: ID order/stability (same input → same IDs; shuffled/sorted list → same IDs), chain links/likely/evidence_ids per fault (key frames exactly the fault's `key_frames`), drill/mobility copied + notice, possible/absent carry none, overlay roles per frame, every coordinate in [0,1] and equal to px/size, off-frame joint dropped, arrow label = display, no club geometry.
- `backend/tests/engine/test_video.py` -- stills reader returns exactly the requested indices upright and scaled (incl. rotated clip) in one pass; `write_jpeg` writes a readable JPEG.
- `backend/tests/engine/test_analyse.py` -- success: JPEGs exist with the frame's aspect, exist when `events done` is reported (check in on_step), partial_evidence sequence, `evidence`/`key_frames` filled; SM-4 early-extension fixture (`hip_shift` 0.12) full result; snapshot test (serialise, edit a rules copy with `load_rules` on a tmp file, re-analyse unaffected/compare stored JSON); rejections unchanged.
- `backend/tests/engine/test_result.py` -- new fields validate and round-trip.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated tests skip) and `uv run lint-imports` keeps both contracts.
- Given `MODELS_DIR=../eval/spike/.models` and `EVAL_DATA_DIR`, when `uv run pytest -m models` runs, then it passes on the tuning clips only.
- Given `tuning/ren/IMG_3373.MOV`, when `aicoach-engine analyse --out <tmp>` runs, then it exits 0, `<tmp>/keyframes/{address,top,impact}.jpg` exist with the clip's aspect and long side ≤ 1280, `evidence` is E1…E7 and each verified fault has a three-link chain, drill and mobility with the notice; the run time stays within NFR-1 (recorded in the Auto Run Result).

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 14 findings — high 0, medium 0, low 11, false 3, maybe-false 0 (the intent-alignment layer was descriptive: it found the diff implements the engine-only reading, matching the story slice, and filed no defect)
- findings:
  - `[low]` `reject` (blind) a failure while reading/writing the key frames leaves `events` reported `running` — same as the Story 2.8/2.9 rows: an engine error is not a rejection and propagates; Epic 3's worker maps exceptions to `failed`. Not reachable for a clip that passed ingest except on I/O failure.
  - `[low]` `patch` (blind) overlay/`key_frames` built after `rules` done, outside every timing — moved inside the timed `rules` step, before `report("rules","done")` (pipeline.py; docstring updated).
  - `[low]` `reject` (blind) stale or orphan JPEGs in a reused `out_dir` / after `MeasurementError` — `analyse()` writes only into its `out_dir`; the CLI makes a fresh temp folder and Epic 3 gives each analysis its own folder; adding cleanup is new behaviour not asked for.
  - `[low]` `reject` (blind) key-frame path built in two places — both use the one `KEYFRAME_DIR` constant and the event name; cosmetic.
  - `[false]` `reject` (blind) `still_frames` does not stop ffmpeg after the last frame / `frame_count` is an OpenCV estimate — `_ffmpeg_frames` reads exactly `len(wanted)` frames then terminates the process (video_cv.py `finally`); `frame_count` is the number of grabbed frames from the probe, not a container estimate.
  - `[low]` `reject` (blind) `OverlayPoint.joint` is free text; new required fields break stored results — no result has ever been stored (Epic 3 not built; no consumer outside the engine, confirmed by the verification-gap layer's grep); `joint` stays open like `FaultItem.key`; tests pin the joint names.
  - `[false]` `reject` (blind) the arrow is drawn even when early extension is absent, label may be `None` — the spec requires the arrow on the impact frame as evidence for the E3 measurement whatever the outcome; `hip_toward_ball` is always measured (fixed `MeasurementKey` set, every rule-table fault is measured), so the label is set.
  - `[false]` `reject` (blind) event names and measurement keys share one ID namespace — `MeasurementKey` is a closed Literal (`hip_toward_ball`, `posture_angle_change`, `hand_path_over_top`, `trail_hip_sway`) that the loader enforces; no collision is possible. (`hand_points` computed twice: a few array ops per run, no named harm.)
  - `[low]` `reject` (blind) tests: tautological large-clip test, JPEG content not compared to the frame, a test name mentions "line", `Exercise.notice` not enforced on mobility — normalisation is now pinned end to end (patch below); the stills reader has its own frame-index test in test_video.py; the rest is cosmetic or a schema rule the spec did not ask for (`notice` is per-exercise data, set by `with_practice` and tested).
  - `[low]` `reject` (edge) uncaught stills/JPEG errors leave `events` running — same as the first blind row.
  - `[low]` `reject` (edge) orphan/stale JPEGs — same as the blind row.
  - `[low]` `reject` (edge) zero-length dimension arrow when the hips do not move — the arrow carries the measured display ("0% of body height"), which is the evidence for E3; the spec asks for it on every impact frame. The renderer can skip a zero-length shaft.
  - `[low]` `reject` (edge) arrow without a label if the table lacks `hip_toward_ball` — not reachable with the loader's fixed key set (see the namespace row).
  - `[low]` `patch` (verification-gap) no pipeline-level test pins overlay normalisation by the upright clip size — `test_key_frames_of_a_portrait_clip_keep_its_aspect` now asserts the foot joints are present and the nose and `r_foot_index` points equal the golfer's pixel position / upright size (1e-6).

## Design Notes

- **Top frame ID last:** keeps the UX pin numbering (1–2 key frames, 3+ measurements) and lets IDs be fixed before measuring. Over the top's chain therefore cites E2, E5, E7.
- **One stills pass:** `select='eq(n,a)+eq(n,t)+eq(n,i)'` decodes up to impact once; costs about one window-pass decode without pose, well inside NFR-1.
- **Normalisation:** the JPEG is a uniform scale of the upright frame, so `px / clip size` equals `jpeg px / jpeg size` up to rounding of the JPEG size; tests compare with `abs=1e-6` against `px / clip size` and `abs=1/jpeg size` against the JPEG pixels.
- **Arrow label:** the AC says "labelled with the measurement's `display`"; the "+7%" is an example, so the formatter's display is used verbatim (one formatter, AR-29).
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: 2 contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest -m models` -- expected: green.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml --out <scratch>` -- expected: exit 0, three JPEGs, E1…E7.

## Auto Run Result

Implemented 2026-12-01 on the Windows dev laptop (i7-4770). The implementation subagent was interrupted once by a usage limit and resumed from the saved tree.

**Summary:** Successful analyses now carry numbered evidence, key frames and practice items. `evidence.py` fixes the IDs from the rule table (E1 address, E2 impact, E3–E6 the four measurements in rule order, E7 top), builds the key-frame and measurement evidence items, the verified faults' three-link chain (cause likely, mechanism, fault; every link cites the deciding measurement and exactly the fault's key frames), drill and mobility (copied from `rules.yaml`, the mobility with `coach.medical_notice`), and the overlay geometry per key frame (pose points with visibility and body lines, ringed mid-hip and dashed address line on address/impact, dashed ghost and labelled dimension arrow on impact, backswing/downswing hand paths on top; normalised as px / upright clip size; off-frame items dropped, never clamped). `VideoReader.still_frames` reads the three event frames in one ffmpeg pass; `write_jpeg` saves them to `out_dir/keyframes/` before `events` is reported done. `on_step` now carries `partial_evidence` (key frames from `events` done, everything from `measurements` done). Possible and absent faults carry no chain, drill or mobility; rejections keep evidence and key frames empty.

**Files changed:**
- `backend/engine/src/aicoach_engine/evidence.py` (new) — IDs, evidence items, chain/drill/mobility, overlays.
- `backend/engine/src/aicoach_engine/result.py` — overlay `role`, point `joint`/`visibility`/`ring`, arrow `label`, `Exercise.notice`, `OverlayRole`; docstring.
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` — `still_frames()`, `write_jpeg()`, public `scaled_size()`.
- `backend/engine/src/aicoach_engine/pipeline.py` — key frames in `events`, partial evidence, evidence/key_frames/practice in the result; docstring.
- `backend/engine/src/aicoach_engine/decide.py` — docstring only.
- Tests: `test_evidence.py` (new), `test_analyse.py`, `test_video.py`, `test_result.py`.

**Review findings:** 14 (high 0, medium 0, low 11, false 3). Patched 2 (low): overlay/key-frame building moved inside the timed `rules` step; end-to-end normalisation assertions on the portrait clip. Deferred 0. Rejected 12, each with its reason in the Review Triage Log.

**Follow-up review recommendation:** false — patched counts: high 0, medium 0, low 2.

**Verification:**
- `uv run pytest` (backend): 541 passed, 22 skipped (env-gated), after the review patches.
- `uv run lint-imports`: 2 contracts kept (cv2 stays in the video adapter; `evidence.py` is pure).
- `MODELS_DIR=../eval/spike/.models EVAL_DATA_DIR=... uv run pytest -m models`: 19 passed (tuning clips only). Run before the review patches, which only moved the overlay block inside the `rules` timing and added test assertions.
- `aicoach-engine analyse tuning/ren/IMG_3373.MOV --out <scratch>` after the patches: exit 0, about 27 s of step time (pose 21.6 s, events 5.3 s including the one-pass stills read, measurements and rules a few ms), well within NFR-1. `keyframes/{address,top,impact}.jpg` are 720×1280 (clip 2160×3840 upright: same aspect, long side 1280). Evidence E1…E7 (E7 top). Overlay roles: address {pose, hip, address_line}, top {pose, backswing_path, downswing_path}, impact {pose, hip, address_line, ghost, dimension}. loss_of_posture verified high with chain cause/mechanism/fault citing E1, E2, E4, the head drill and the mobility exercise with the medical notice; early_extension absent and over_the_top possible, both without chain, drill or mobility.
- Matrix audit: clean swing, SM-4 (`hip_shift` 0.12), possible (0.07), same input twice, rejections, rules edited after (snapshot), joint off frame, large clip (stills reader 1920×1080 → 1280×720 and the overlay test) and the small 64×48 clip are each covered by a test that ran and passed.
- Browser check: skipped. This is an engine-only story (D12).

**Residual risks:**
- A failure while reading or writing the key frames, after detection, propagates with `events` still reported `running`. This matches the existing engine-error handling; Epic 3 turns exceptions into `failed`.
- The known Story 2.12 tuning item stands: the clean tuning clip IMG_3373 is reported as a verified loss of posture. It now also gets a chain, drill and mobility.
- The new overlay fields have no consumer yet; the frontend renderer (Epic 5) is the first.

**Manual checks pending:** none for this story.
