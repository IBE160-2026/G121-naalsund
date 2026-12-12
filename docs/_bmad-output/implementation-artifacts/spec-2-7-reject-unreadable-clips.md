---
title: 'Story 2.7: Reject clips the engine cannot read honestly'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '9a7dca7672710b364eb1140dc280e724c173e5ca'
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

**Problem:** The engine rejects only `undecodable`, `fps_below_30` (which today short-circuits), `no_swing` and `multiple_swings`. A face-on clip, a clip with the feet, body or hands out of frame, or a dark or blurred clip is analysed as if it were fine, so AIcoach could report a fault it cannot support (FR-8, SM-6). `clip_checks` holds only `fps`.

**Approach:** Keep the pose step's structure from Story 2.6 (probe → coarse pose pass → swing finder → window pass), but run every clip check in `pose` on the coarse pass before the window pass: `view` (shoulder width vs torso length at address), `framing` (body joints and hands in frame), `fps` (unchanged, but no longer stops the other checks), `light` (mean luma and variance of the Laplacian of the coarse frames), and `swing` (the Story 2.6 count). Every check that fails adds its reason; only `undecodable` short-circuits. `clip_checks` always holds the five keys in that order with a formatter-made `display`.

## Boundaries & Constraints

**Always:**
- **Check order** (= order of `clip_checks` and of `reasons`): `view`, `framing`, `fps`, `light`, `swing`. Within `framing`: `body_out_of_frame` before `club_out_of_frame`. A later `no_swing` from the `events` step (Story 2.6 unorderable case) is appended last.
- **Only `undecodable` short-circuits** (no `clip_checks`, no model loaded, as today). Every other clip runs the coarse pose pass, the swing finder and all five checks, including an fps < 30 clip (coarse step = 1 there). The full-rate window pass runs only when no reason was found.
- **Spans** on the smoothed coarse track (`find_swings`' input): with exactly one swing candidate, the *check span* is the coarse samples with `start ≤ frame_index < stop` of `swing_window(...)` and the *address samples* are those span samples with `frame_index ≤ candidate.takeaway`; otherwise (0 or > 1 candidates) both are all coarse samples.
- **View check** (`not_dtl`): per address sample where both shoulders and both hips have visibility ≥ `VIEW_MIN_VISIBILITY = 0.5` and torso length > 0, ratio = pixel distance l_shoulder–r_shoulder / pixel distance mid-shoulder–mid-hip. Median ratio > `NOT_DTL_RATIO = 0.5` → fail with reason `not_dtl`; ≤ → pass; no usable sample → `warn` ("not checked"), no reason.
- **Framing check:** body joints = nose, both shoulders, hips, knees, ankles, heels, foot_index (13). A span sample is *body-cut* if any body joint has visibility < `FRAME_MIN_VISIBILITY = 0.15` or its point lies outside the upright frame (`x < 0`, `x > frame_w`, `y < 0`, `y > frame_h`, pixel coordinates from `probe.width/height`). Share of body-cut samples > `BODY_OUT_SHARE = 0.2` → `body_out_of_frame`. Hands (`events.hand_points`) give `club_out_of_frame` when, in any span sample with a person (max joint visibility > 0), the hand point lies outside the frame, or, with exactly one candidate and a body scale, the hand point at the candidate's `top` sample is within `CLUB_EDGE_MARGIN = 0.3` body heights (`body_scale_px`) of the top, left or right edge. Both reasons have guide step `framing` from `rules.yaml`. Outcome fail if either reason, else pass.
- **Fps check:** same values and copy as today (`fail` + `fps_below_30` below `confidence.reject_below`; `warn` + `fps_warning` + `film_better low_fps` below `high_min`; else `pass`); `display` stays `format_display(fps, "fps")`.
- **Light check:** per coarse frame, computed while the frame streams into pose (no second decode): mean luma of the grayscale image and variance of its Laplacian, both on the frame as fed to pose (scaled to `POSE_LONG_SIDE`). Over the check span: median luma < `MIN_LUMA = 40` or median Laplacian variance < `MIN_SHARPNESS = 40` → `too_dark_or_blurred` (guide step from `rules.yaml`, `one-swing-light`). The image statistics live in `adapters/video_cv.py` (still the only `cv2` importer), e.g. `frame_light(image) -> FrameLight(luma, sharpness)`.
- **Swing check:** 1 candidate → pass; > 1 → fail `multiple_swings`; 0 → fail `no_swing`, **except** when the coarse track has no body scale (`body_scale_px` is `None`) and the framing check already gave `body_out_of_frame`: then `warn` ("not checked") and no reason (the swing count needs the body scale, and the frame problem is the honest reason). When the `events` step later returns `None` (Story 2.6), the swing check becomes `fail` "No swing found" and `no_swing` is appended as today.
- **Displays** come from one new function in `formatting.py` (e.g. `format_check(key, variant)`), fixed English copy:
  view pass "Down the line view", fail "Face-on view", warn "View not checked"; framing pass "Whole body and hands in frame", fail "Body out of frame" / "Hands out of frame" / "Body and hands out of frame"; light pass "Good light, sharp frames", fail "Too dark or blurred"; swing pass "One swing found", fail "No swing found" / "More than one swing", warn "Swing not checked". `fps` keeps `format_display(fps, "fps")`.
- All cut-offs above are named module constants in `ingest.py` with the comment "tuned on the tuning split only".
- Rejection shape (unchanged from 2.6): `pose` stopped with detail = first reason's label, every later step skipped, `events`/`measurements`/`faults` empty, `main_finding: "cannot_analyse"`, each reason with `guide_step` from `rules.yaml`.

**Never:**
- No changes to `config/rules.yaml`, `eval/labels.yaml`, `AnalysisResult` fields or `schema_version` (`CheckKey` already holds the five keys), PRD/UX/architecture docs, `.env`, `sprint-status.yaml`.
- No opening of, or tuning on, evaluation-split clips (the face-on and out-of-frame clips are evaluation clips: SM-6 is scored in Story 2.11); `EVAL_DATA_DIR` read-only.
- No extra full decode of the clip for the checks; no buffering of whole-clip frames (keep only the two floats per coarse frame).
- No club tracking; no measurements, bands, evidence or key frames (Stories 2.8–2.10).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Clean DTL | full-body DTL fixture, one swing, 120 fps, testsrc clip | no reasons; `clip_checks` view/framing/fps/light/swing all `pass` in that order | — |
| Face-on | shoulder ratio ~0.8 at address | `not_dtl` (guide `view`), view `fail` | — |
| Feet cut | ankles/heels/foot_index at y > frame, visibility 0.05 | `body_out_of_frame` (guide `framing`); no body scale → swing `warn`, no `no_swing` | — |
| Hands out | hand point above the frame during the backswing | `club_out_of_frame` (guide `framing`) | — |
| Hands near top edge at top | hands 0.1 body heights below the top edge at top | `club_out_of_frame` | — |
| Dark | synthetic dark clip (mean luma < 40) | `too_dark_or_blurred` | — |
| Blurred | synthetic flat/heavily blurred clip (Laplacian var < 40) | `too_dark_or_blurred` | — |
| 24 fps face-on feet cut | 24 fps clip + face-on, feet-cut fixture | exactly `[not_dtl, body_out_of_frame, fps_below_30]` in check order; pose stopped, 4 later steps skipped | — |
| fps < 30 otherwise clean | 24 fps clean fixture with a swing | only `fps_below_30`; a model was loaded (coarse pass ran), no window pass | — |
| No person visible | every sample all-missing | `body_out_of_frame`, view `warn`, swing `warn`; no `no_swing` | — |
| Undecodable | random bytes | only `undecodable`, `clip_checks` empty, no estimator created | — |
| Unorderable events | detector returns None | swing check `fail` "No swing found", `no_swing` last, `events` stopped | — |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/ingest.py` -- `ingest()` returns `IngestOutcome(probe, clip_checks, fps_warning, film_better, reasons)`; today fps < 30 returns early with only the fps check. Keep `ingest()` for probe + fps (no early return besides `undecodable`), add the view/framing/light/swing check functions and constants here (`reason_item(rules, code)` builds reasons). `find_swings`, `swing_window`, `coarse_step` from Story 2.6 are reused unchanged. Update the module docstring.
- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse()`: today `if not reasons:` gates the coarse pass. New flow: undecodable → as today; else coarse pass (collect per-frame light stats via a wrapping generator around `reader.pose_frames(...)` inside `_pose_pass`, keyed by `frame_index`) → `find_swings` → five checks in order → reasons → window pass only when none. Build `clip_checks` from the five results; patch the swing check on the events-step `no_swing`. Keep `create_estimator`/`run_pose` referenced as module names (tests monkeypatch them). Update the docstring ("A clip rejected by ingest never loads a model" now holds only for `undecodable`).
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `Frame.image` is upright BGR uint8; add `FrameLight` + `frame_light(image)` (cv2 grayscale, `cv2.Laplacian(gray, cv2.CV_64F).var()`).
- `backend/engine/src/aicoach_engine/formatting.py` -- add the check-display function; extend `__all__` and the docstring; it must not import from `result.py` (keep it dependency-free).
- `backend/engine/src/aicoach_engine/events.py` -- reuse `hand_points(track)`, `body_scale_px(track)`; no change.
- `backend/engine/src/aicoach_engine/pose.py` -- `PixelTrack` (xy `(n,17,2)` upright full-res px, `visibility`, `frame_index`, `t_ms`), `JOINTS`, `Joint`; no change.
- `backend/engine/src/aicoach_engine/result.py` -- `ClipCheck{key, outcome, display}`, `CheckKey` already `view|framing|fps|light|swing`; only the docstring line "Story 2.4 fills ... clip_checks (fps only)" needs updating.
- `config/rules.yaml` (read only) -- reasons `not_dtl` (view), `body_out_of_frame`/`club_out_of_frame` (framing), `too_dark_or_blurred` (one-swing-light), `fps_below_30` label "Filmed at {fps} fps".
- `backend/tests/engine/conftest.py` -- `golfer_joints()` returns only nose, ankles and wrists, so every passing test would now fail framing/view. Give it a full DTL body: nose (0.5, 0.1), shoulders overlapping (e.g. l (0.49, 0.25), r (0.51, 0.25)), hips (0.49/0.51, 0.5), knees ~0.7, ankles 0.9, heels 0.92, foot_index 0.93, all visibility ≥ 0.9 except lead knee 0.4 (as measured), wrists as today. Add class attributes on `FakeEstimator` to switch shape (e.g. `face_on: bool`, `feet_cut: bool`, `hands_out: bool`) or a `pose_fn` override, defaulting to the clean DTL golfer. `make_clip` sources: `testsrc` (luma ~ mid, sharp) passes light; `marker=True` (black frame, small white box) would read as dark — any `analyse()` test that uses `marker=True` and expects a pass needs a light-passing source; add `make_clip(..., source="dark"|"flat")` options (e.g. `color=c=0x101010` for dark, `color=c=gray` for flat/blurred) for the light tests.
- `backend/tests/engine/test_analyse.py` -- tests at lines ~109–160 (`test_60_fps_clip_gets_the_warning`, `test_fps_thresholds`, `test_24_fps_clip_is_rejected` asserting `fake_estimator == []`), `_assert_rejected_in_pose` (~394), `test_rejection_loads_no_model_with_the_real_factory` (~303, probably uses a 24 fps clip: switch it to the undecodable case or a missing-model expectation) must be updated to the new behaviour (fps < 30 now runs the coarse pass; short clips also carry `no_swing`; `clip_checks` now has five entries).
- `backend/tests/engine/test_cli.py` -- may assert `clip_checks` length / rejection reasons; update.
- Measured on the 9 tuning clips (scratch run, MediaPipe Full, coarse pass, all DTL): address shoulder/torso ratio median 0.09–0.21; body joints never outside the frame, lowest visibility 0.30 (lead knee); hands at top ≥ 1.0 body heights from the top edge and ≥ 0.47 from the side edges; median luma 130–134, median Laplacian variance 484–514 (min 408) at 1280 px.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `FrameLight`, `frame_light()`.
- `backend/engine/src/aicoach_engine/formatting.py` -- check display function + docstring.
- `backend/engine/src/aicoach_engine/ingest.py` -- no fps short-circuit; constants; `view_check`, `framing_check`, `light_check`, `swing_check` (pure functions on a `PixelTrack`/light list returning the `ClipCheck` and its reasons); docstring.
- `backend/engine/src/aicoach_engine/pipeline.py` -- new flow, light collection in the coarse pass, ordered checks and reasons, swing-check patch on events `no_swing`; docstring.
- `backend/engine/src/aicoach_engine/result.py` -- docstring only.
- `backend/tests/engine/conftest.py` -- full DTL golfer + shape switches; `make_clip` dark/flat sources.
- `backend/tests/engine/test_clip_checks.py` -- new: unit tests on synthetic `PixelTrack`s (no video, no model) for every check and edge: clean DTL → all pass and no reasons; face-on → `not_dtl`; no usable shoulder/hip sample → view warn; feet cut (out of frame) → `body_out_of_frame`; low visibility below 0.15 in > 20 % of samples → `body_out_of_frame`, in ≤ 20 % → pass; lead knee at 0.3 → pass; hands outside the frame → `club_out_of_frame`; hands within 0.3 body heights of the top edge at top → `club_out_of_frame`; both framing reasons order; light: dark and blurred synthetic numpy frames through `frame_light` → reason, a textured mid-grey frame → none; swing warn rule; every reason's `guide_step` equals `rules.reasons[code].guide_step`; display strings from the formatter.
- `backend/tests/engine/test_analyse.py` -- update existing tests (Code Map); add: clean clip → five `clip_checks` in order, all pass; 24 fps face-on feet-cut clip → reasons exactly `["not_dtl", "body_out_of_frame", "fps_below_30"]`, pose stopped, the 4 later steps skipped, `events`/`measurements`/`faults` empty, `main_finding` `cannot_analyse`, each `guide_step` from `rules.yaml`; 24 fps clean clip with a swing → only `fps_below_30`, one estimator (coarse) created; dark clip and flat clip with a swing → `too_dark_or_blurred`; hands-out fixture → `club_out_of_frame`; unorderable events → swing check fail + `no_swing`; undecodable → no `clip_checks`, no estimator.
- `backend/tests/engine/test_formatting.py` -- the check displays.
- `backend/tests/engine/test_video.py` -- `frame_light` on a black, a flat grey and a `testsrc`-like frame.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated `pg`/`models`/`EVAL_DATA_DIR` tests skip) and `uv run lint-imports` keeps both contracts.
- Given `MODELS_DIR=../eval/spike/.models` and `EVAL_DATA_DIR`, when `uv run pytest -m models` runs, then it passes (every tuning clip still passes all checks and gets its events).
- Given the tuning clip `tuning/ren/IMG_3373.MOV`, when `aicoach-engine analyse` runs on it, then it exits 0 with no reasons, three events and `clip_checks` view/framing/fps/light/swing all `pass`.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 29 findings — high 0, medium 0, low 22, false 6, maybe-false 1
- findings:
  - `[low]` `reject` (blind) one off-frame hand sample rejects the clip (no share limit) — gating on hand visibility would hide hands that really leave the frame (MediaPipe lowers visibility off-frame); tuning hands stay >= 0.36 of the frame from every edge; a share limit adds a new constant for an unseen case.
  - `[low]` `reject` (blind) the top-edge margin ignores hand visibility — a no-person sample at the top is the Story 2.6 deferred (0, 0) fake peak; the check then rejects, which is the conservative outcome; skipping it would let a fake top through.
  - `[false]` `reject` (blind) framing can pass without running — the span is never empty for a decodable clip (one swing: the window holds the takeaway…impact samples; otherwise every sample), and a single candidate implies a body scale and a top row in the coarse track.
  - `[low]` `reject` (blind) address samples can be just one — the span starts at or before the takeaway sample, so at least one sample exists; a minimum-count fallback adds a branch for a clip that already starts mid-backswing.
  - `[low]` `patch` (blind) no test that the view reads only address samples — added `test_view_reads_only_the_address_samples` (DTL then face-on passes; face-on then DTL is `not_dtl`).
  - `[maybe-false]` `reject` (blind) Laplacian cut-off depends on resolution — frames are only scaled down; a source under 1280 px keeps its size, and smaller frames give higher per-pixel variance; would only be low if true; settle with a 720p clip in Story 2.12.
  - `[low]` `patch` (blind) `test_cli.py:50` checked index 0 (now `view`) — now asserts the five keys in order, all pass.
  - `[low]` `patch` (blind) "Light not checked" display untested — added to `test_formatting.py`.
  - `[low]` `patch` (blind) `result.py` docstring stale — now names `format_display` / `format_check` and check order.
  - `[low]` `reject` (blind) `CHECK_DISPLAYS` is a mutable public dict — same pattern as the module constants; no caller mutates it; no named harm.
  - `[low]` `patch` (blind) pipeline builds the events-step swing check inline — now `swing_check([], True, False, rules)` from `ingest`.
  - `[low]` `reject` (blind) `test_takeaway_before_the_clip_start` loosened without a reason — follows from the fixture's lower top (deviation 1 in the Auto Run Result); its other assertions are unchanged and the Story 2.6 tuning-clip models test still passes.
  - `[low]` `patch` (blind) `len(STEP_IDS[1:]) == 4` asserts nothing — removed.
  - `[low]` `reject` (blind) `make_clip` ignores `source` with `marker=True` — no test combines them; a guard is new test-only surface.
  - `[low]` `reject` (blind) "tuned on the tuning split only" vs "[ASSUMPTION]" wording — the label is the required convention, shared with the Story 2.6 constants.
  - `[low]` `reject` (blind) fps < 30 now needs the model and can raise `ModelFileError` — required by the AC (only `undecodable` short-circuits); the models are bundled in the image (AD-13); recorded in residual risks.
  - `[low]` `reject` (edge) hands at (0, 0) on the top row give a false `club_out_of_frame` — same as the blind top-edge row.
  - `[low]` `reject` (edge) low-visibility off-frame wrist guess rejects the clip — same as the blind one-sample row.
  - `[false]` `reject` (edge) NaN `FrameLight` passes silently — decoded frames are never empty, so the mean and variance are finite.
  - `[low]` `reject` (edge) ankles at 0.15–0.5 visibility give `no_swing` instead of a body reason — still an honest rejection with a guide step; a distinct reason needs a new `rules.yaml` code.
  - `[low]` `reject` (edge) sharpness depends on resolution — same as the blind resolution row.
  - `[low]` `reject` (edge) `make_clip` marker/source conflict — same as the blind row.
  - `[low]` `patch` (verification-gap) left-edge clause of the hands-at-top margin untested — added the left-edge case.
  - `[low]` `reject` (intent) checks are not exercised on real face-on / out-of-frame clips — those clips are evaluation-only (AD-24, D6); the AC asks for synthetic fixtures; SM-6 is scored in Story 2.11; tuning clips pass all five checks (models test).
  - `[false]` `reject` (intent) AC4 lists `fps_below_30` first — AC6 requires check order, and UX Flow 2 lists view, framing, fps.
  - `[low]` `reject` (intent) "window frames" are coarse samples (whole clip without one swing) — design decision in Design Notes; no window exists without one swing.
  - `[false]` `reject` (intent) undecodable has no `clip_checks` — an undecodable clip is not an analysed clip; it short-circuits by the AC.
  - `[false]` `reject` (intent) files changed outside the declared slice — the slice is guidance; the pipeline/formatting/video_cv changes are required by the checks.
  - `[false]` `reject` (intent) shared fixtures changed to fit the checks — the old fixture had no shoulders, hips or feet, so no clean clip could pass framing; changes recorded as deviations.

## Design Notes

- **Why the coarse pass:** the UX step log stops at Pose on a rejection (UX Flow 2) and the window pass is the expensive one, so the checks run on the ~30 Hz coarse samples already computed for the swing finder. "Window frames" in the AC are the coarse samples inside the swing window; with no single swing there is no window, so the whole clip is the span.
- **Not checked = `warn`:** `ClipCheck.outcome` is `pass|warn|fail`; a check that cannot be judged must not claim `pass`, and must not add a reason it cannot support. The swing exception keeps UX Flow 2's three reasons for a face-on, feet-cut, 24 fps clip (no body scale without the ankles).
- **Cut-offs:** `NOT_DTL_RATIO = 0.5` sits between DTL address medians (≤ 0.21) and the face-on geometry (shoulder width ≈ 0.23 × height vs torso ≈ 0.29 × height, ratio ≈ 0.8). `FRAME_MIN_VISIBILITY = 0.15` is below the DTL-hidden lead knee (0.30). Light cut-offs are ~30 % / ~10 % of the tuning medians. All are `[ASSUMPTION]` engine constants, adjusted only on the tuning split (Story 2.12).
- **fps < 30 now loads a model:** the AC requires the other checks to run on such a clip; only `undecodable` stays model-free.
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest -m models` -- expected: green.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` -- expected: exit 0, no reasons, five passing clip checks, three events.

## Auto Run Result

Implemented 2026-12-01 on the Windows dev laptop (i7-4770).

**Summary:** Only `undecodable` short-circuits now. Every other clip runs the coarse pose pass (with per-frame luma and Laplacian sharpness recorded while frames stream into pose), the swing finder, and five clip checks in the order view, framing, fps, light, swing. Every failing check adds its reason with its `rules.yaml` guide step, and the full-rate window pass runs only when there is no reason. `clip_checks` always holds the five keys with displays from `formatting.format_check` (fps keeps `format_display`).

**Files changed:**
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` — `FrameLight`, `frame_light()`.
- `backend/engine/src/aicoach_engine/formatting.py` — `CHECK_DISPLAYS`, `format_check()`.
- `backend/engine/src/aicoach_engine/ingest.py` — no fps short-circuit (`IngestOutcome.fps`), named cut-offs, `check_spans`, `view_check`, `framing_check`, `light_check`, `swing_check`, `clip_checks`.
- `backend/engine/src/aicoach_engine/pipeline.py` — light collection in the coarse pass, ordered checks and reasons, window pass only without reasons, events-step `no_swing` through `swing_check`.
- `backend/engine/src/aicoach_engine/result.py` — docstring.
- Tests: `tests/engine/test_clip_checks.py` (new); `conftest.py`, `test_analyse.py`, `test_cli.py`, `test_events.py`, `test_formatting.py`, `test_video.py`.

**Implementation deviations (from the implementer's report):**
1. Fake golfer top y 0.2 → 0.3 (at 0.2 the hands were 0.125 body heights from the top edge and failed the 0.3 margin).
2. Fake golfer hand x slope 0.25 → 0.02 (the old sweep came within 0.3 body heights of the right edge in portrait).
3. Face-on fixture spread ±0.2 / ±0.15 (ratio about 0.9 in portrait, 2.1 at 64×48).
4. `test_events.py::test_takeaway_before_the_clip_start` allows the takeaway within 2 coarse samples of the start (follows from 1).
5. `test_rejection_loads_no_model_with_the_real_factory` became `test_undecodable_loads_no_model_with_the_real_factory`; new `test_fps_below_30_loads_the_model_with_the_real_factory` expects `ModelFileError`.
6. `test_installed_script_prints_utf8_json` uses an undecodable clip with an em dash in a temporary rules copy (a 24 fps clip now needs a model in the subprocess); `config/rules.yaml` is untouched.
7. Extra display "Light not checked" (light `warn`, unreachable in practice).
8. `IngestOutcome.clip_checks` replaced by `IngestOutcome.fps` (only `pipeline.py` used it); helper names `CheckResult`, `CheckSpans`.

**Review findings:** 29 (high 0, medium 0, low 22, false 6, maybe-false 1). Patched 7 (all low: tests, a docstring and one pipeline call). Deferred 0. Rejected 22, each with its reason in the Review Triage Log.

**Follow-up review recommendation:** false — patched counts: high 0, medium 0, low 7.

**Verification (after the review patches):**
- `uv run pytest` (backend): 389 passed, 13 skipped (pg / models / EVAL_DATA_DIR gates). `uv run lint-imports`: 2 contracts kept.
- `MODELS_DIR=../eval/spike/.models EVAL_DATA_DIR=... uv run pytest -m models`: 10 passed (every tuning clip passes all five checks and gets its events).
- CLI on `tuning/ren/IMG_3373.MOV`: exit 0, no reasons; clip_checks view "Down the line view", framing "Whole body and hands in frame", fps "120 fps", light "Good light, sharp frames", swing "One swing found", all pass; events 34 / 109 / 140; pose 20.6 s.
- Browser check: skipped — engine-only story (D12).
- Evaluation-split clips (face-on, out-of-frame) were not opened (AD-24); SM-6 is scored in Story 2.11.

**Residual risks:**
- All cut-offs are untuned assumptions calibrated only against DTL tuning clips; behaviour on real face-on, cropped, dark or blurred clips is unmeasured until Story 2.11 (SM-6) / 2.12.
- A clip under 30 fps now loads the pose model and runs the coarse pass (slower; needs `MODELS_DIR`).
- One off-frame hand sample anywhere in the check span rejects the clip as `club_out_of_frame`.

**Manual checks pending:** none for this story.
