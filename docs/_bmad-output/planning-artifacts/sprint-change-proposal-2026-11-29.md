---
status: approved
approved: 2026-11-29 (Christian Naalsund, with one amendment: over the top is kept, no swap to sway)
date: 2026-11-29
author: Christian Naalsund (with the Developer agent, bmad-correct-course)
mode: batch
scope: moderate
---

# Sprint Change Proposal — reduced test set and iPhone 4K120 clips

## 1. Issue summary

**Trigger.** Story 2.3 (Film and label the tuning and evaluation sets), non-code work. No story is in progress; all 63 stories are `backlog`.

**Type.** New constraint from the author's own capacity (solo course project, P1 deadline 2026-12-01), plus technical facts discovered in the real footage.

**Problem.** The author filmed a reduced test set on 2026-11-27 ("option B") instead of the set the PRD and Story 2.3 require. The PRD's success metrics SM-1 and SM-3 and Story 2.3's minimum counts cannot be met with it. Checking the footage also showed that the AD-15 fps assumption fails for the author's own phone, which would put every clip under the 120 fps line.

**Evidence** (clips in `EVAL_DATA_DIR` = `D:\IBE160 Prog m KI\AIcoach-eval-data\`, split recorded in `fordeling.md`):

| Set | Early ext. | Loss of posture | Over the top | Sway | Clean | Other fault | Face-on | Out of frame | Total |
|---|---|---|---|---|---|---|---|---|---|
| Tuning | 2 | 2 | 2 | 2 | 1 | – | – | – | 9 |
| Evaluation | 3 | 3 | 3 | 2 | 3 | 2 | 1 | 1 | 18 |
| PRD / Story 2.3 minimum (evaluation) | 4 | 4 | 4 | 4 | 3 | 3 | 1 | 1 | — |

- Split by seeded random draw within each series (`random.Random(20261129)`). The third clean evaluation clip is a swing-only cut (6.0 s) of the long demo recording.
- `ekstra/`: the 14.5 s long demo clip (Story 8.1) and a third-party pro swing (screen recording, slow-motion playback, 60 fps) kept for informal checks only, in no split.
- All own clips: iPhone 16 Pro, 3840×2160 HEVC, portrait (display rotation −90), nominal 120 fps, but the first 15–50 frames of each clip are at 60 fps, so `avg_frame_rate` is 101–119. Clip length 1.5–2.5 s, each holding the whole swing.
- AD-15 today: "fps is the stream's `avg_frame_rate`". Story 2.4: "`t_ms = frame_index × 1000 / fps`". Under these rules every clip would get the "under 120 fps" warning, could never be rated "high" (FR-7), and event times would drift by up to ~0.4 s.
- Original file metadata includes the GPS location (`com.apple.quicktime.location.ISO6709`). The repository is public.
- The own EE clips are about 2 s, and 4K120 HEVC is about 15 MB/s, which affects Story 8.1 (`ee-01` "about 10 s", sample size).

## 2. Impact analysis

**Epics.** Epic 2 (engine, eval) and Epic 8 (samples, evaluation, speed) change. No epic is added, removed or resequenced. `sprint-status.yaml` needs no change.

**Stories.** 2.1, 2.3, 2.4, 2.11, 2.12 (Epic 2) and 8.1, 8.4, 8.5 (Epic 8): acceptance criteria only.

**Artifacts.**
- PRD: revision note, §4.4 Notes (swap rule), §10 intro, SM-1, SM-3, the §10 note. SM-2 is **unchanged**: there are 3 clean evaluation clips.
- Architecture: AD-15 fps rule (resolves its `[ASSUMPTION]`), AD-14 `t_ms` source, deferred-items table, setup-guide §8 item 4, memlog.
- UX: none. The "Filmed at 60 fps — nothing can be rated 'high'" copy stays valid for real 60 fps clips.

**Technical.** No code exists yet. The fps/`t_ms` rule must be in place before Story 2.4 is built.

## 3. Recommended approach

**Direct adjustment (option 1)**, a hybrid with a small MVP-evidence reduction:
- Keep the rule-based engine, the three verified faults with sway as reserve, and the tuning/evaluation split.
- Size the metrics to the filmed set, and report them as counts (x of n) with the sample size stated next to each.
- Fix the fps and timing rule now, from real evidence, instead of waiting for the spike.

Rollback: N/A, nothing is built. A full MVP review is not needed: scope and features stay the same. Only the statistical strength of the evidence drops, and the course report states it openly.

Effort: low (document edits). Risk: medium. Two to three clips per fault is weak evidence, and the over the top vs sway call rests on 2 clips each. Timeline: no change. The 2026-12-01 checkpoint date is unchanged, but it still needs the engine (Epics 1–2), which is a separate schedule risk already logged.

## 4. Detailed change proposals

### 4.1 PRD (`docs/prd/prd.md`)

**PRD-1. Revision note (after the 2026-11-25 architecture note)**

NEW (added):
> **Revision 2026-11-29 (test set).** The labelled test set is the set filmed on 2026-11-27 (`sprint-change-proposal-2026-11-29.md`): 27 labelled clips, tuning 9 and evaluation 18. SM-1, SM-3 and the over the top vs sway checkpoint are sized to it (§4.4 Notes, §10).

Rationale: traceability.

**PRD-2. §4.4 Notes, over the top is kept (amended at approval)**

OLD:
> At the P1 checkpoint (2026-12-01), the author checks over the top against the SM-1 target on the **tuning set**; if it fails, it is replaced by **sway** as the third verified fault. … Until a swap, sway is a reserve …

NEW:
> Over the top stays a verified fault; sway is not swapped in (author decision 2026-11-29: sway is no adequate replacement). At the P1 checkpoint (2026-12-01), the author checks over the top on its two **tuning-set** clips. If it is detected on at least 1 of 2, its tuning stands. If it is detected on neither, the hand-path measurement and its thresholds are reworked on the tuning set only (for example the ~6 in alternative threshold, addendum §B) before thresholds are frozen. … Sway is a reserve row: it is not reported as a verified or possible fault, and its measurement is used only as an extra measurement (§4.5).

Rationale: the author wants to keep the over the top function as far as possible. The FR-9 fallback at evaluation is unchanged.

**PRD-2b. Follow-on wording (glossary, §4.4 table note, §4.5 Notes, §8.1, §11 OQ4 and OQ7)**

- Glossary: the active rule table is the three verified faults, with no "or sway after a swap"; sway is "a reserve row used only as an extra measurement".
- §4.4: sway's reserve row "could become a verified fault later by configuration alone; in the MVP it is used only as an extra measurement".
- §4.5 Notes and §8.1: "while it is the reserve" and "sway as reserve" become "sway" and "sway as an extra measurement only".
- §11: OQ4 and OQ7 are struck through and marked "Resolved 2026-11-29".

**PRD-3. §10 intro**

OLD:
> The clips are split into a **tuning set** and an **evaluation set**; SM-1 to SM-5 are measured only on the evaluation set, which is never used to adjust thresholds.

NEW:
> The clips are split into a **tuning set** and an **evaluation set**; SM-1 to SM-5 are measured only on the evaluation set, which is never used to adjust thresholds. The set is sized for a solo course project: the tuning set has 2 clips per fault (early extension, loss of posture, over the top, sway) and 1 clean clip; the evaluation set has 3 clips per verified fault, 2 sway, 3 clean, 2 with a main fault outside the three, 1 face-on and 1 out-of-frame clip. Results are reported as counts (x of n), with the sample size stated next to each.

**PRD-4. SM-1**

OLD:
> **SM-1 Detection:** with at least 4 evaluation-set swing clips per verified fault, the labelled fault is detected in at least 75 % of them. Validates FR-6, FR-9.

NEW:
> **SM-1 Detection:** with at least 3 evaluation-set swing clips per verified fault, the labelled fault is detected in at least two thirds of them (2 of 3). Validates FR-6, FR-9.

Rationale: with 3 clips, 75 % would mean 3 of 3. The author chose 2 of 3.

**PRD-5. SM-3**

OLD:
> **SM-3 No forced fit:** on at least 3 swing clips whose main fault is outside the three, none of the three is reported; any observation is labelled unverified.

NEW:
> **SM-3 No forced fit:** on at least 2 swing clips whose main fault is outside the three, none of the three is reported; any observation is labelled unverified.

Rationale: 2 such clips were filmed (under plane, short backswing). The rule itself stays strict.

**PRD-6. §10 note**

OLD:
> `[NOTE FOR PM]` With 4 evaluation clips per fault, 75 % means 3 of 4 — a fragile sample. The tuning set needs its own clips on top of that. Filming more clips per fault strengthens the evidence if time allows.

NEW:
> `[NOTE]` The set is small: 2 of 3 per fault is weak evidence, the over the top vs sway call rests on 2 tuning clips each, and SM-5 will most likely be reported descriptively (fewer than 3 verified faults per band). The course report states the sample size next to every SM figure. Filming more clips later strengthens the evidence.

SM-2, SM-5 and SM-6: unchanged.

### 4.2 Epics and stories (`planning-artifacts/epics.md`)

**EP-1. Verification targets (Requirements Inventory)**

OLD: `SM-1 detection ≥75 % with ≥4 clips per verified fault · … · SM-3 no forced fit on ≥3 clips outside the three faults`

NEW: `SM-1 detection on ≥2 of 3 clips per verified fault (counts, sample size stated) · … · SM-3 no forced fit on ≥2 clips outside the three faults`

**EP-2. AR-34**

OLD: `label separate tuning and evaluation sets (evaluation: ≥4 per fault, ≥3 clean, ≥3 outside the three faults) with swing-event frames`

NEW: `label separate tuning and evaluation sets as filmed 2026-11-27 (tuning: 2 per fault incl. sway, 1 clean; evaluation: 3 per verified fault, 2 sway, 3 clean, 2 outside the three, 1 face-on, 1 out-of-frame; split by seeded random draw recorded in EVAL_DATA_DIR/fordeling.md) with swing-event frames`

**EP-3. AR-20 (fps source)**

OLD: `fps single source = engine VideoReader (avg_frame_rate, recorded in the result; browser never shows fps before that)`

NEW: `fps single source = engine VideoReader (nominal fps = 1000 / median interval between presentation timestamps, rounded to a whole number; recorded in the result; browser never shows fps before that); t_ms comes from presentation timestamps`

**EP-4. Story 2.1, iPhone check**

OLD:
> **Given** an iPhone slow-motion clip exported through the phone's file picker
> **When** `ffprobe` reads the stream's `avg_frame_rate` and the container duration
> **Then** the notes record both values and whether they match the capture fps and the real-time length (AR-2, AD-15 `[ASSUMPTION]`)

NEW:
> **Given** the tuning clips (iPhone 16 Pro 4K120, portrait, first frames at 60 fps) and an iPhone slow-motion clip exported through the phone's file picker
> **When** the spike reads each clip's median frame interval, `avg_frame_rate`, rotation and container duration
> **Then** the notes confirm that the AD-15 rule gives 120 fps for the 4K120 clips, and record whether the slow-motion export reads as its capture fps and real-time length (AR-2, AD-15)

The following "if the clip reads as a slowed 30 fps file…" line is kept.

**EP-5. Story 2.3, test set**

5a. OLD:
> **Then** every clip is DTL at 120 or 240 fps, with the phone at hand height, on the hands line, 2.4–3.7 m away, one swing per clip, and shows only the author (AR-34, NFR-8)

NEW:
> **Then** every labelled clip is filmed at 120 or 240 fps, one swing per clip, and shows only the author; every clip except the face-on rejection clip is DTL, and every clip except the two rejection clips has the phone at hand height, on the hands line, 2.4–3.7 m away (AR-34, NFR-8)
> **And** clips under `EVAL_DATA_DIR/ekstra/` (the long demo clip and the third-party pro reference) are in neither split, and the pro reference never enters the repository or `samples/` (NFR-8)

Rationale: the old line contradicted the required face-on and out-of-frame clips.

5b. OLD:
> **Then** it has at least 4 clips per verified fault (`early_extension`, `loss_of_posture`, `over_the_top`), at least 3 clean clips, at least 3 clips whose main fault is outside the three, and at least 1 face-on and 1 out-of-frame clip (SM-1, SM-2, SM-3, SM-6, AR-34)
> **And** `[ASSUMPTION]` it also has at least 4 sway clips, in case the 2026-12-01 swap happens

NEW:
> **Then** it has at least 3 clips per verified fault (`early_extension`, `loss_of_posture`, `over_the_top`), at least 3 clean clips, at least 2 clips whose main fault is outside the three, and at least 1 face-on and 1 out-of-frame clip (SM-1, SM-2, SM-3, SM-6, AR-34)
> **And** it also has at least 2 sway clips, in case the 2026-12-01 swap happens

5c. OLD:
> **Then** none of its clips appear in the evaluation split, and `[ASSUMPTION]` it has at least 4 clips per fault including sway, plus at least 2 clean clips
> **And** `[ASSUMPTION]` it is filmed and labelled by 2026-11-28, so the 2026-12-01 checkpoint can run on it

NEW:
> **Then** none of its clips appear in the evaluation split, and it has at least 2 clips per fault including sway, plus at least 1 clean clip
> **And** the split is the seeded random draw recorded in `EVAL_DATA_DIR/fordeling.md` (`random.Random(20261129)`, drawn within each series), and `eval/labels.yaml` follows it
> **And** it was filmed on 2026-11-27 and is labelled before Story 2.12 starts tuning

**EP-6. Story 2.4, VideoReader**

OLD:
> **Then** fps is the stream's `avg_frame_rate` from `ffprobe` (or the rule recorded by Story 2.1 if AD-15 was amended), and the result records it in `clip` (AD-15)
> …
> **And** frames carry a 0-based `frame_index` into the full stream and `t_ms = frame_index × 1000 / fps` (AD-14)

NEW:
> **Then** fps is the nominal rate, 1000 / the median interval between presentation timestamps rounded to a whole number, and the result records it in `clip` (AD-15)
> …
> **And** frames carry a 0-based `frame_index` into the full stream and `t_ms` from the frame's presentation timestamp relative to the first frame, so variable-frame-rate clips keep real time (AD-14)
> **And** a pytest on a synthetic clip whose first 15 frames are at 60 fps and the rest at 120 fps reads fps 120 (`fps` check `pass`, no `fps_warning`) and `t_ms` from the timestamps

**EP-7. Story 2.11, eval report**

OLD: `- **SM-1:** per fault, verified ÷ labelled, flagged when fewer than 4 clips, against the 75 % target. A possible outcome does not count as detected (FR-9)`

NEW: `- **SM-1:** per fault, verified / labelled as a count, flagged when fewer than 3 clips, against the target of at least two thirds (2 of 3). A possible outcome does not count as detected (FR-9)`

SM-2 and SM-3 lines: unchanged. The SM-3 rule needs no count in the report.

**EP-8. Story 2.12, checkpoint (amended at approval)**

NEW:
> **When** over the top's detections on its 2 tuning clips are counted
> **Then** if it is detected on at least 1 of 2, over the top's tuning stands; over the top stays `active` and sway stays `reserve` in every case, since sway is not swapped in (OQ4, resolved 2026-11-29)
> **And** if it is detected on neither, the hand-path measurement and its thresholds are reworked on the tuning set only (for example the ~6 in alternative threshold, addendum §B) and re-run, and each attempt is recorded in the tuning report; the evaluation split is still never run

Requirements line: `AR-35 (OQ3, OQ4, OQ7)` becomes `AR-35 (OQ3, OQ4)`. The story title and its sprint-status key keep "decide over the top vs sway"; the decision is now "keep over the top".

**EP-8b. AR-35**

The checkpoint becomes "over the top checked on the tuning set by 2026-12-01 and kept as a verified fault (OQ4 and OQ7 resolved 2026-11-29: no swap to sway; if over the top is detected on neither tuning clip, its measurement is reworked on the tuning set)".

**EP-8c. Story 2.3, sway clips**

"at least 2 sway clips, in case the 2026-12-01 swap happens" becomes "at least 2 sway clips, to check the sway extra measurement (FR-13)".

**EP-9. Story 8.4, SM report**

OLD: `**Then** each verified fault shows detected / total evaluation clips, passes at 75 % or more with at least 4 clips, and is marked "not testable (n clips)" with fewer than 4 [SM-1]`

NEW: `**Then** each verified fault shows detected / total evaluation clips, passes when detected on at least two thirds (2 of 3), and is marked "not testable (n clips)" with fewer than 3 [SM-1]`, plus a new line: `**And** every SM figure in the summary states its sample size (PRD §10 note)`

**EP-10. Story 8.1, sample clips**

OLD:
> **Then** `samples/` contains `ee-01.mp4` (one swing, about 10 s, at most 15.0 s by `ffprobe`, filmed at 120 fps or higher) and one second clip whose `ffprobe` duration is between 14.0 and 15.0 s for the 15-s speed check, both mp4 or mov [FR-15, NFR-1] `[ASSUMPTION: two clips; the second clip's name is the author's choice]`
> **And** every person visible in the clips is the author [NFR-8]

NEW:
> **Then** `samples/` contains `ee-01.mp4` (one early-extension swing from the tuning set, filmed at 120 fps or higher), a 10-s clip (`ffprobe` duration 9.5–10.5 s) and a 15-s clip (14.0–15.0 s) for the speed checks, all mp4 or mov. The 10-s and 15-s clips are cut from the long demo recording (`EVAL_DATA_DIR/_originaler/`, the 15-s clip = `ekstra/lang-demo-14_5s.MP4`) [FR-15, NFR-1]
> **And** every person visible in the clips is the author, so the pro reference is never used [NFR-8]
> **And** every sample has its container metadata stripped (no GPS location, no audio), and `ffprobe -show_format` shows no location tag [NFR-8]
> **And** samples may be re-encoded to 1080p H.264 with the frame rate unchanged, to keep `samples/` small (the 4K120 originals are ~15 MB/s); the README table records the final size, fps and SHA-256

After "**And** the second clip also produces a result, not a rejection" (now "the speed clips also produce a result"), add:
> **And** if the 15-s clip is rejected as more than one swing because of the pre-shot rehearsal at about 3 s, a new 14–15 s clip without a rehearsal is filmed and used instead

Rationale: the own EE clips are ~2 s, so a separate 10-s clip is needed for NFR-1. GPS and file size come from the footage check.

**EP-11. Story 8.5, bench**

OLD: `the author runs docker compose run --rm backend aicoach-engine bench /app/samples/ee-01.mp4 --runs 5 and the same command on the 14–15 s sample`

NEW: `the author runs docker compose run --rm backend aicoach-engine bench on the 10-s sample with --runs 5 and the same command on the 15-s sample`

### 4.3 Architecture

**AR-1. AD-15 fps rule (`ARCHITECTURE-SPINE.md`)**

OLD:
> - `[ASSUMPTION]` fps is the stream's `avg_frame_rate`. The spike checks iPhone slow-motion and variable-frame-rate exports, and amends this AD before any upload stories start if they fail.

NEW:
> - **fps rule (amended 2026-11-29):** fps is the nominal rate, 1000 / the median interval between presentation timestamps, rounded to a whole number. Not `avg_frame_rate`: iPhone 4K120 clips start with 60 fps frames, so their average is 101–119. Frame times (`t_ms`) come from presentation timestamps, never from `frame_index / fps`. The spike still checks slow-motion exports through the file picker.

**AR-2. AD-14 (one clause)**

OLD: `Event frames are 0-based indices into the **full** decoded stream at the clip's own frame rate, plus `t_ms`, everywhere`

NEW: `Event frames are 0-based indices into the **full** decoded stream at the clip's own frame rate, plus `t_ms` taken from the frame's presentation timestamp (AD-15), everywhere`

**AR-3. Deferred-items table**

OLD row: `[ASSUMPTION] iPhone slow-motion and variable-frame-rate fps and duration | The spike checks them. AD-15 is amended before any upload stories start if they fail.`

NEW row: `iPhone slow-motion fps and duration | Variable frame rate resolved 2026-11-29 (AD-15 median-interval rule, from the author's 4K120 clips). The spike checks the slow-motion export.`

**AR-4. setup-guide §8 item 4**

OLD: `Check the ffprobe fps **and duration** on an iPhone slow-motion clip exported through the phone's file picker (the [ASSUMPTION] in AD-15).`

NEW: `Check the fps (AD-15 median-interval rule) **and duration** on the tuning clips and on an iPhone slow-motion clip exported through the phone's file picker.`

**AR-4b. AD-11 and deferred items, over the top**

"Swapping over the top for sway means editing the `status` fields." now says the swap "would mean editing the `status` fields. Not planned: over the top stays a verified fault (author decision 2026-11-29)". The deferred-items row "Over the top vs sway (OQ4), the replacement observation (OQ7)" now reads "Over the top (OQ4, OQ7) | Resolved 2026-11-29: over the top stays, no swap to sway …".

**AR-5. Memlog (`.memlog.md`)**, new line:
> - (decision) Test set and fps rule 2026-11-29 (user, sprint-change-proposal-2026-11-29.md): reduced test set (tuning 9 / evaluation 18), SM-1 2 of 3, SM-3 on 2 clips, swap on 1 of 2 tuning clips; AD-15 fps = median frame interval (iPhone 4K120 average 101–119), t_ms from timestamps.

## 5. Implementation handoff

**Scope: moderate.** These are document edits across the PRD, epics and architecture. There is no code yet and no change to the backlog structure.

| Who | What |
|---|---|
| Developer agent (now, after approval) | Apply PRD-1–6, EP-1–11 and AR-1–5 exactly as written; check that no other passage still says "at least 4" clips, "75 %" or `avg_frame_rate`. |
| Author | Label the clips in `eval/labels.yaml` (Story 2.3) by following `fordeling.md`; back up `AIcoach-eval-data` off the laptop. |
| Developer agent (Story 2.1, 2.4) | Build the VideoReader on the new fps/`t_ms` rule; the spike confirms it on the tuning clips. |

**Success criteria.**
- `grep` finds no "at least 4" clip count, no "75 %" SM-1 target and no `avg_frame_rate` rule left in the PRD, epics or spine.
- Story 2.3's test passes against the filmed set.
- Story 2.4's pytest reads the 4K120 pattern as 120 fps.

## 6. Approval and execution log

- 2026-11-29: approved by Christian Naalsund. One amendment: over the top is kept, and sway is never swapped in (PRD-2, PRD-2b, EP-8, EP-8b, EP-8c, AR-4b).
- 2026-11-29: the Developer agent applied every edit in one checked pass (each old text matched exactly once) to `docs/prd/prd.md`, `epics.md`, `ARCHITECTURE-SPINE.md`, `setup-guide.md` and `.memlog.md`. A grep finds no remaining "at least 4" clip count, 75 % SM-1 target or `avg_frame_rate` fps rule. The only `avg_frame_rate` left is as a value the spike records, in Story 2.1.
- `sprint-status.yaml`: no change (no story added, removed or renumbered).
- Scope: moderate. Next: the author labels `eval/labels.yaml` (Story 2.3); implementation starts with `bmad-build` on Story 1.1.
