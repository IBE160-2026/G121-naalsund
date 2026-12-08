# SM-1 to SM-6 on the evaluation set (summary for the course report)

Source: the one run of the held-back evaluation split on 2026-12-08, report
[`eval-evaluation-2026-12-08.txt`](eval-evaluation-2026-12-08.txt), run record
[`eval-evaluation-2026-12-08.run.md`](eval-evaluation-2026-12-08.run.md). Every figure below is
read from that report and given as `x of n`.

| Run fact | Value |
|---|---|
| Run date | 2026-12-08 (15:01–15:11 local, +01:00) |
| Commit | `44c305ff0f6128e1c7f9cf63e7b52aa29b100533` (branch `epic-8`) |
| `rules_hash` | `78cc83117e70b0e80cc39c4475ce8a36e8026520ed8f364e22a3281c84ecb70b` |
| `pose_backend` | `mediapipe` (MediaPipe Pose Landmarker Full) |
| `EVENT_DETECTOR` | `wrist` |
| Clips | 18 labelled (3 early extension, 3 loss of posture, 3 over the top, 3 clean, 2 sway, 1 short backswing, 1 under plane, 2 that must be rejected); 0 missing, 0 errors |

Thresholds were frozen: the split was run once, nothing was tuned on it, and no threshold, unit or
measurement was changed because of it. The `rules_hash` differs from the 2026-12-01 tuning report
(`d68f31f4…`) only because coach text sections were added to `config/rules.yaml` after Story 2.12
(Stories 4.1, 4.2, 4.7, 6.2, 6.6): `git diff fa0c215 44c305f -- config/rules.yaml` adds text
templates and chat topics and rewords one `no_fault` template; it changes no threshold, unit,
measurement or `status:` line. Over the top stays the third verified fault; the over the top vs
sway choice (D6) is not revisited.

## Results

| SM | Result | Status |
|---|---|---|
| SM-1 early extension | 1 of 3 verified | **fail** (needs 2 of 3) |
| SM-1 loss of posture | 0 of 3 verified | **fail** (needs 2 of 3) |
| SM-1 over the top | 3 of 3 verified | pass |
| SM-2 clean clips | 2 of 3 "No verified fault found" | pass (needs 2 of 3) |
| SM-3 no forced fit | 3 of 4 clips with no decided fault verified | **fail** |
| SM-4 complete early-extension result | 1 of 3 complete (IMG_3360) | pass (needs 1) |
| SM-5 band calibration | high 0 of 0, medium 3 of 5, low 1 of 1 correct | counts only (fewer than 3 high and 3 low) |
| SM-6 rejections | 2 of 2 rejected with reasons and filming tips | pass |
| Events (FR-6) | 9 of 16 clips with impact within ±1 and top within ±2 frames | described |

### SM-1: detection of verified faults

Verified of labelled; a "possible" outcome never counts as detected (FR-9). Pass at 2 of 3 or better.

- Early extension: **1 of 3**, fail. IMG_3360 verified (low); IMG_3361 possible (low); IMG_3363
  possible (medium).
- Loss of posture: **0 of 3**, fail. IMG_3364, IMG_3367 and IMG_3368 all possible (low).
- Over the top: **3 of 3**, pass. IMG_3354, IMG_3355 and IMG_3358 all verified (medium).

This follows the tuning set (2026-12-01: early extension 1 of 2, loss of posture 0 of 2, over the
top 2 of 2). Every fault had 3 clips, so none is "not testable".

### SM-2: clean swings

"No verified fault found" (`main_finding no_fault`) on **2 of 3** clean clips, pass (≥ 2 of 3).
IMG_3374 and IMG_3375 gave no verified fault (only possible outcomes). The long clip
`lang-demo-sving.MP4` gave over the top verified (medium): a false positive.

### SM-3: no forced fit

Clips labelled only with a fault the engine does not decide (short backswing, under plane, sway):
no decided fault may be verified on them. **3 of 4** pass, so SM-3 fails.

- `kort-sving.MOV` (short backswing): pass. Main finding `no_fault`; early extension possible
  (medium) and loss of posture possible (low) stay possible, not verified.
- `under-plan.MOV` (under plane): **fail**, over the top verified (medium). An under-plane
  downswing is read as an over-the-top hand path.
- `IMG_3369.MOV` (sway): pass. Main finding `no_fault`, with the observation
  `trail_hip_sway (low, unverified)`: "Your hips appear to move away from the target in the
  backswing." It is an unverified observation (band low; the app shows it on the observation card
  labelled "Unverified — confirm with a coach"), not a fault.
- `IMG_3370.MOV` (sway): pass. Main finding `no_fault`, with the same unverified `trail_hip_sway`
  observation.

### SM-4: a complete early-extension result

**1 of 3** early-extension clips gave a complete result, pass (at least one needed). The clear
clip is `evaluering/early-extension/IMG_3360.MOV`, the one the report marks complete. From the report:

- Fault: early extension **verified**, band **low**.
- Measurement: `hip_toward_ball` **10% of body height** (band low).
- Fault chain: Restricted hip rotation → Hips move toward the ball → Early extension.
- Key frames: address, top, impact.
- Drill: **Wall drill**. Mobility exercise: **90/90 hip rotation**.

The other two clips (IMG_3361: 9% of body height, IMG_3363: 8% of body height) stopped at
"possible", so they have no chain, drill or mobility exercise, by design.

The explanation part is filled by the app (Epic 4), not the engine, so the engine report cannot
show it. It is covered by Story 8.3: the UJ-5 smoke test `frontend/e2e/uj5-smoke.spec.ts`
checked, against a stack started from an unchanged `.env.example`, the template explanation
("Read my full explanation"), the "Mock mode" label, the chain's "Likely cause", the drill and the
mobility exercise with its medical notice, and passed with chat on and with chat off (spec-8-3
Verification Result, 2026-12-08, on `samples/ee-01.mp4` with the rule table before the FR-9 edit,
test file as of commit `0bfcf2f5c138e67e35882d1a9816c8ea84df1c19`). That evidence is historical: after
the FR-9 edit below, early extension is reported at most as "possible", so no early-extension clip
can show a verified fault with chain, drill and mobility any more, and the current smoke test checks
the "possible" outcome instead. The SM-4 figure above is that of the run before the edit.

### SM-5: confidence bands

Correct of verified, per band: high **0 of 0**, medium **3 of 5**, low **1 of 1**. Neither high
nor low has 3 or more verified faults, so the "high is more often right than low" test cannot be
made; the counts are only described. The 5 medium verifications are the 3 correct over-the-top
clips plus 2 wrong ones (under plane, the clean long clip). The 1 low verification is the correct
early extension on IMG_3360.

### SM-6: rejections with filming tips

**2 of 2** clips that must be rejected were rejected with a reason and a filming tip (guide step),
pass. Neither shows a fault.

- `evaluering/face-on/face-on.MP4`: `cannot_analyse`. Reason `not_dtl` "Face-on view detected",
  guide step `view`.
- `evaluering/utenfor-bildet/IMG_3380.MP4`: `cannot_analyse`. Reasons `body_out_of_frame` "Body out
  of frame", guide step `framing`; `club_out_of_frame` "Club out of frame", guide step `framing`.

### Events (FR-6)

Impact within ±1 frame and top within ±2 frames on **9 of 16** clips with detected events (the 2
rejected clips have none). Address is described only: over 15 clips (labelled address 0 left out),
median |error| 6 frames, max 32 frames.

## Shortfall

Two of the three verified faults miss SM-1 on the evaluation set: early extension (1 of 3) and
loss of posture (0 of 3). In both cases the engine measured the movement but kept it below the
fault threshold, so the outcome was "possible" (shown to the user, never counted as detected).
Loss of posture was not detected on any tuning clip either. SM-3 also fails on one clip (under
plane read as over the top), and SM-2 has one false positive (over the top on the long clean clip).

**FR-9 fallback applied.** Exactly two of the three active faults failed SM-1, so, as PRD §4.4 and
the Story 8.4 acceptance criteria allow, `config/rules.yaml` now sets `status: possible_only` on
`early_extension` and `loss_of_posture`; no other line changed. `rules_hash` before the edit:
`78cc83117e70b0e80cc39c4475ce8a36e8026520ed8f364e22a3281c84ecb70b`; after:
`5c35c43ea7e48d05b7a18868877d67a67dbee8265b1ece738e805cd6e65f28cb`. **All SM figures above are
those of the run before the edit**; the evaluation split was not run again. From now on the app
reports early extension and loss of posture at most as "possible"; over the top is the only fault
it can verify. The demo sample `samples/ee-01.mp4` therefore no longer gives a verified early
extension (see `samples/README.md`).
