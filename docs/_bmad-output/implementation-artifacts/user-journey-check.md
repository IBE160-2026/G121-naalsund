---
title: User journey check, UJ-1 to UJ-7
date: 2026-12-08
branch: epic-8
base_commit: f98f63d
method: D12 (autonomous-build-decisions.md), playwright-cli against the running app
---

# User journey check, UJ-1 to UJ-7

Every user journey in `docs/prd/prd.md` §2.3 walked end to end in a real browser (`playwright-cli`,
Chromium, session `uj`) against the running app.

## Set-up

- **Stack:** the full `docker compose` stack (db, backend, frontend, Caddy proxy) on
  `http://localhost:8080`, project `g121-naalsund`, the images already built for 8.4/8.5 (only tests
  changed since). The author's `.env` points the proxy at host dev servers, so an override file
  **outside the repo** (`D:/tmp-aicoach/override-mock.yml`) set the proxy upstreams back to
  `backend:8000` / `frontend:3000`.
- **Mode and flags:** the override set `LLM_MODE=mock`, `FEATURE_CHAT=true` and
  `FEATURE_HISTORY=true` (history is off by default; UJ-6 compares two swings). `/api/config`
  answered `mock_mode: true, chat_enabled: true, history_enabled: true`.
- **Real model (UJ-7 only):** a second override (`override-real.yml`, outside the repo) set
  `LLM_MODE=auto`; compose read `OPENROUTER_API_KEY` from `.env` itself. The key was only checked
  with a match count (1) and never printed or copied. `/api/config` answered `mock_mode: false`.
  Model `google/gemini-2.5-flash-lite`.
- **Widths:** phone 390 × 844 (UJ-1), desktop 1344 × 900 (the rest).
- **Clips:** `samples/` and the tuning set in `EVAL_DATA_DIR` (read only, D5). UJ-2 also used the
  evaluation set's `face-on/face-on.MP4` (read only; the evaluation run of 8.4 is finished and nothing
  was tuned) and two clips derived from it and from `samples/ott-01.mp4` with ffmpeg into
  `D:/tmp-aicoach` (crop of the lower 28 % = feet cut off, 30 fps).
- **Rule table state:** since Story 8.4 early extension and loss of posture are `possible_only`
  (FR-9 fallback, `docs/evaluation/`, spec-8-4); over the top is the only verifiable fault. No
  threshold or status was changed.
- **Console:** the only console errors seen were the expected signed-out `401` on `/api/me` and
  404s from my own probes of deleted items.

## Results

| Journey | Result | Notes |
|---|---|---|
| UJ-1 | **pass** (against current FR-9 behaviour) | needs-author note: the early-extension climax of the PRD cannot happen since 8.4 |
| UJ-2 | **pass** | |
| UJ-3 | **pass** | |
| UJ-4 | **pass** | |
| UJ-5 | **pass** | fresh clone, `.env` from `.env.example`, README only; smoke test green |
| UJ-6 | **pass** | `FEATURE_HISTORY=true` for the compare step |
| UJ-7 | **pass** (against current FR-9 behaviour and the approved refusal copy; was blocked by [BI-1](blocked-issues.md#bi-1--user-journey-check-uj-7-the-real-model-coach-never-points-to-the-drill-and-cites-nothing-on-a-feel-question), resolved) | on the verified over-the-top result the "feel" answer cites the hand-path measurement [5] and the impact frame [2] in mock and real mode (BI-1 decision 3); the grip refusal names the Pump drill; needs-author notes below |

No journey depends on a blocked story (no story is blocked), so none is recorded as blocked.

Fix commits: `7fa07c9` and `94a1e46` (BI-1).

## UJ-1 — Rory finds out why he keeps hitting it thin (phone width)

**Steps (390 × 844).** Signed up `uj-rory@example.com` (consent ticked) → opened **Filming guide**
(6 steps) → **I'm ready to film** → **New swing** → *choose a file* → tuning clip
`tuning/early-extension/IMG_3359.MOV` → the phone shows a ready-to-send step (file name, "2.1 s of
15 s") → **Send to the coach** → progress thread ("Pose started.", steps ticking 1–5 of 5) → result
after 38 s.

**Climax, early-extension clip (FR-9 behaviour).** "**No verified fault found** — None of my three
rules fired, and nothing else stood out that I can measure." "Checked: early extension (possible) ·
loss of posture (possible) · over the top". The Evidence tray shows *Hip movement toward the ball*
**10 % of body height, rule 9 %, confidence: low**, the address and impact key frames, posture change
18° (rule 30°, medium), hand path 2 % (rule 4 %), trail-hip line 1° (rule −3°). No drill, no mobility
exercise, no feel cue: correct for a possible fault (FR-9).

**Climax, over-the-top clip (the full verified path).** `samples/ott-01.mp4` at phone width:
"Your hands start the downswing out and over the backswing path. That's over the top, I'm fairly
sure." **Verified fault · Over the top · confidence: medium**; *Hand path above the backswing path*
**10 % of body height, rule 4 %**; top frame 1.24 s and impact frame 1.55 s with body lines (hand path
solid/dashed, hip ringed, dashed address line); feel cue "It may feel like you swing from the inside,
but your hands start the downswing out and over." with "check it in the impact frame [2]"; **Pump
drill** 3 × 5; **Open books** 2 × 8 each side with the medical notice; *Also checked* early extension
(not found, low) and loss of posture (possible, low); fault chain *Upper body starts the downswing →
Hands move out above the backswing path → Over the top* (each link medium, pins 2 5 7); full
explanation (55 words, "Mock mode").

**Resolution.** On the early-extension result, asked "Why does it feel like I'm staying down when
I'm not?". Mock answer: "No verified fault found in this swing. Early extension: possible. Loss of
posture: possible. Over the top: not found.", based on [3] hip movement toward the ball, [4], [5] and
the rule table. It points to the hip measurement, not to the impact frame.

**Edge case (low confidence + what to film better).** No real clip gave a low band on a verified
fault (`ott-01`, `IMG_3356`, `speed-15s` all give medium for over the top, which is capped at medium).
The rendering was checked by rewriting the real `ott-01` analysis response in the browser only
(`page.route`: band `low`, `film_better: low_visibility → framing`): the verdict reads "That's over
the top, but I can't be sure from this clip." with the link **Filming guide · step 5 ›**, which opens
*Whole body + club in frame*. The screenshot name ends in `-routed` to mark the modified response.

**Seen besides.** `samples/README.md` says `speed-15s.mp4` gives over the top at the **low** band;
the app gave **medium** today (README drift, not a journey failure).

**Needs author.** The PRD's UJ-1 climax ("**Early extension** … confidence: high … the wall drill and
the 90/90 hip rotation exercise") cannot happen since Story 8.4 made early extension
`possible_only` (a recorded decision, not a bug). Either the PRD journey is reworded to the FR-9
behaviour or early extension is re-verified after more tuning data; both are author decisions
(D10: `docs/prd/` is not edited by the run).

Screenshots (`screenshots/uj-1/`): `01-filming-guide-phone.png`, `02-ee-progress-phone.png`,
`03-ee-no-verified-fault-phone.png`, `04-ee-evidence-tray-phone.png`,
`05-ee-coach-answer-phone.png`, `06-ott-verified-result-phone.png`,
`07-ott-evidence-keyframes-phone.png`, `08-edge-low-band-film-better-phone-routed.png`.

## UJ-2 — Rory's video is rejected, and he learns how to film

**Steps (desktop, sends on choose).** Uploaded three clips:

1. `evaluering/face-on/face-on.MP4` → "**Cannot analyse** — I won't guess from this clip. One thing
   got in the way: *Face-on view detected* — I read only down the line, from behind. **Filming guide ·
   step 1 ›**"; Pose *stopped*, the other four steps *skipped*.
2. `ott-01.mp4` cropped (feet cut off) at 30 fps → *Body out of frame* — "I need to see you from head
   to feet." **Filming guide · step 5 ›**.
3. The UJ-2 clip itself, `face-on.MP4` at 30 fps with the feet cut off → "Two things got in the way:"
   *Face-on view detected* (step 1) and *Body out of frame* (step 5).

No fault, measurement, band or drill on any of them. "No result was made. The clip is in your swing
library; delete it there if you don't need it." **Filming guide · step 1 ›** opened `/guide/view`;
**Film again** opened **New swing** ("He re-films and UJ-1 follows").

30 fps alone is not a rejection reason (`reject_below: 30`); the PRD journey names only the angle and
the framing as reasons, and both were shown.

Screenshots (`screenshots/uj-2/`): `01-face-on-cannot-analyse-desktop.png`,
`02-feet-cut-body-out-of-frame-desktop.png`, `03-faceon-30fps-feet-cut-two-reasons-desktop.png`.

## UJ-3 — Nelly's swing has a fault AIcoach does not cover

**Steps.** Uploaded tuning clip `tuning/sway/IMG_3371.MOV` (hips slide away from the target; not
one of the three faults).

**Climax.** "**No verified fault found** — None of my three rules fired. That's a real answer, so I
won't invent a drill." "Checked: early extension · loss of posture (possible) · over the top
(possible)". One observation card: "**Unverified — confirm with a coach** · Your hips appear to move
away from the target in the backswing. · confidence: low · No drill: this is not in my rule table."
The suggested question "What did you check in my swing?" answered with the three measurements.

**Edge case (no extra measurement past its threshold → no observation).** `samples/clean-01.mp4`
and the UJ-1 early-extension clip (trail-hip line 1°, threshold −3°): "No verified fault found …
nothing else stood out that I can measure", no observation card.

Screenshots (`screenshots/uj-3/`): `01-sway-no-verified-fault-observation-desktop.png`,
`02-clean-no-observation-desktop.png`.

## UJ-4 — Rory deletes his data

**Steps.** As `uj-rory@example.com` (10 clips, 9 analyses after UJ-6): **Account** lists "Your
analyses" with **Delete analysis** on each → deleted one analysis ("Delete this analysis? Its result
and key frames are removed. The swing clip stays in your swing library.") → `GET
/api/analyses/{id}` and its `keyframes/impact` went from 200 to **404**; the account list no longer
shows it → **Delete account** ("This removes 9 analyses with their results and key frames, and 10
swing clips. It cannot be undone, and you will not be able to sign in again.") → **Delete
everything** → landed on the landing page, signed out.

**Resolution.** In the database the user, its clips, analyses and chat messages are **0**;
`/data/users/<uid>/` no longer exists in the container. Signing in again with the same email and
password: "That email and password don't match."

Screenshots (`screenshots/uj-4/`): `01-account-page-desktop.png`,
`02-delete-analysis-dialog-desktop.png`, `03-account-after-delete-analysis-desktop.png`,
`04-delete-account-dialog-desktop.png`, `05-after-delete-account-desktop.png`,
`06-sign-in-refused-desktop.png`.

## UJ-6 — Rory keeps his swings to watch his progress

**Steps (`FEATURE_HISTORY=true`).** **Swing library**: "9 swings · only you can see them", each with
date, outcome and band, rejections with "No thumbnail". Opened the first swing (the UJ-1
early-extension clip) → the video plays (`currentTime` 0.81 s after 1.2 s, not paused) → **Open
analysis** opens its result. Same for the newest swing (`clean-01.mp4`, plays, opens its result).
**Your analyses** (history) → ticked the first and the newest → **Compare these two**: the four
measurements side by side, hip movement **10 % → 5 %** of body height. Opened the badly filmed
face-on clip → **Delete clip** → dialog *Delete clip, keep analysis* / **Delete clip and analysis**
→ chose the second → back in the library, "8 swings"; the analysis and the clip video both return
404. A rejected clip with "No thumbnail" still plays.

**Seen besides.** After the delete, the next clip page holds a second, hidden `<video>` of the
deleted clip (Next.js keeps the previous route's tree hidden, `cacheComponents`); it is not visible
and the player cannot reach it. Not a journey failure; noted for the author.

Screenshots (`screenshots/uj-6/`): `01-library-desktop.png`, `02-first-clip-playing-desktop.png`,
`03-compare-first-and-new-desktop.png`, `04-delete-clip-dialog-desktop.png`,
`05-library-after-delete-desktop.png`.

## UJ-5 — The examiner runs AIcoach from the README

**Steps (only the README "Run AIcoach (examiner, mock mode)" section).** Stopped the dev stack
(`docker compose stop`) so port 8080 was free → `git clone --branch epic-8` of this repository into
`D:/tmp-aicoach/uj5-clone` (commit `7fa07c9`, which includes the BI-1 fix) → `cp .env.example .env`
with no edits → README step 3, `docker compose up --build`, run as
`docker compose -p aicoach-uj5 up --build -d` (own compose project so nothing of the author's is
touched; `-d` only so the terminal returns) → `/api/health` `{"status":"ok"}` once the backend had
started (about 40 s after the containers) → `/api/config`: `mock_mode: true`, `chat_enabled: true`,
`history_enabled: false`, no key, no paid account → step 4–7 in a fresh browser: landing →
**Create account** (email, password, consent) → lands on **New swing** → chose
`samples/ee-01.mp4` from the clone.

**Climax (what the README promises).** After 17 s, "5 of 5": **No verified fault found**, "Checked:
early extension (possible) · loss of posture (possible) · over the top"; three key frames; *Hip
movement toward the ball* 9 % of body height, rule 9 %, **confidence: low**; template explanation
and the **Mock mode** label. `samples/ott-01.mp4`: **Verified fault · Over the top · confidence:
medium**, chain with **Likely cause** *Upper body starts the downswing*, feel cue, **Pump drill**,
**Open books** and "Generic guidance, not medical advice — see a physiotherapist if you feel pain."
In the chat, "Should I change my grip as well?" → "I didn't measure that in this clip, so I can't
tell you. Keep practising the Pump drill." (the BI-1 fix in a fresh build). Console: no errors.

**Automated.** `PLAYWRIGHT_BASE_URL=http://localhost:8080 npm run test:e2e` (the `uj5-smoke.spec.ts`
of the same commit, run from the main checkout's `frontend/` so no second `npm install` was needed
on the full C: drive; the clone's copy differs only in line endings): **1 passed** (17.3 s).

**Resolution.** The examiner account was deleted in the app (0 users left) and the project stopped
with `docker compose -p aicoach-uj5 stop`. Its containers and volumes stay (D8: never deleted by the
run) and are listed in `manual-checks.md`; the clone folder was in `D:/tmp-aicoach`, which is
deleted.

Screenshots (`screenshots/uj-5/`): `01-landing-fresh-clone-desktop.png`,
`02-ee-01-result-desktop.png`, `03-ott-01-verified-result-desktop.png`.

**Update 2026-12-12 (change request, commit `9b305dd`).** The author decided that the examiner starts
with `samples/ott-01.mp4`: README step 7 and the UJ-5 smoke test now send ott-01 and check the full
verified result (Verified fault · Over the top, confidence band, Likely cause, key frames, feel cue,
drill, mobility exercise with the medical notice, Mock mode); `ee-01.mp4` is the optional second
example. Re-run on the dev compose stack in mock mode: `npm run test:e2e` **1 passed** (17.3 s) with `ott-01.mp4`. The **New swing** reset after a
result is fixed in the same commit, so the second example works without a reload. The result above
(ee-01 first, commit `7fa07c9`) is left as recorded.

## UJ-7 — Rory asks the coach about his result

**Mock mode (`LLM_MODE=mock`, `FEATURE_CHAT=true`).**

- Early-extension result (no verified fault, EE possible): "Why does it feel like I'm staying down
  when I'm not?" → "No verified fault found in this swing. Early extension: possible. Loss of
  posture: possible. Over the top: not found." based on [3] hip movement, [4], [5], rule table.
  "Should I change my grip as well?" → "I didn't measure that in this clip, so I can't tell you. Ask a
  coach." (no verified fault, so no drill to point to).
- Over-the-top result (verified): "Why does it feel like I'm swinging from the inside when I'm not?"
  → "Verified fault: Over the top, with medium confidence. I measured 10% of body height [5].
  Practise the Pump drill, 3 × 5." (two sentences, the measurement cited). Grip → "I didn't measure
  that in this clip, so I can't tell you. Keep practising the Pump drill." Clicking **[5]** in the
  answer highlights pin 5 in the Evidence panel.

**Real model (`LLM_MODE=auto`, `google/gemini-2.5-flash-lite`), first walk.** On the verified
over-the-top result the grip question got "… Ask a coach." with **no drill** (the Mock names the
Pump drill), and the feel question got "Your hands move outside the ideal path because your upper
body starts the downswing. This is a medium issue. Try the Pump drill and the Open books exercise to
help." with **no measurement and no frame** cited. On the no-fault result the explanation was only
"No verified fault found" (4 words, `source: llm`, passed the check) and the feel answer only listed
the three outcomes. → **fail**, opened **BI-1**.

**Fix (BI-1, commit `7fa07c9`).** Cause (a): the real model's instructions only carry the plain
`not_measured` text; the drill variant existed only in the Mock. A `not_measured` refusal with the
plain text now gets the shared `not_measured_text` (drill as next step on a verified result) in the
chat service, with tests. Cause (b): two prompt wordings asking for the deciding measurement and the
impact frame on "why / feel" questions were tried; both broke SM-13 on the real model (3 of 3 and 2
of 2 runs) and were reverted.

**Re-walk with the real model (rebuilt backend).** Over-the-top result: grip → "I didn't measure
that in this clip, so I can't tell you. **Keep practising the Pump drill.**" ✔; feel → "Your
downswing started with your upper body, causing an "over the top" swing. This means your hands moved
outside your backswing path. The "Pump drill" can help. You also have a possible "Loss of posture"."
based on Pump drill, rule table, **[5] hand path**, explanation — the measurement is listed but no
key frame. No-fault result: grip → "… Ask a coach." (correct, no drill exists); feel → the outcome
list only (based on "drill · mobility exercise" although no drill exists there, which the check
accepts).

**Verdict: blocked — BI-1 (partly fixed; two fix attempts used; the rest needs the author).** Fixed: the grip question now ends on the drill in both modes.
Open, for the author (BI-1, **needs author**): (1) neither mode cites the **impact frame** in the
"feel" answer (the result card itself has "Feel cue · check it in the impact frame [2]"); (2) the
real model's "feel" answer cites the measurement only sometimes, and on a no-fault result does not
answer the question; (3) the approved `not_measured_with_drill` copy says "Keep practising the …"
but not "ask a coach about grip" as the PRD journey has it; (4) the PRD's UJ-7 is set on an
early-extension result, which since 8.4 is never verified, so the wall-drill part cannot happen.

Screenshots (`screenshots/uj-7/`): `01-mock-chat-ee-result-desktop.png`,
`02-mock-chat-ott-result-desktop.png`, `03-mock-citation-to-evidence-desktop.png`,
`04-real-model-chat-ee-result-desktop.png`, `05-real-model-chat-ott-after-fix-desktop.png`,
`06-real-model-chat-ee-after-fix-desktop.png`.

### Re-walk after BI-1 decision 3 (2026-12-08)

Third resolution attempt (requested by the author): a fix after the model, no prompt change. On a
verified result an answer to a "why / feel" question now rests on the main fault's deciding
measurement and the impact key frame (`based_on`, shown as the "Based on" footnote), in mock and
real mode (`94a1e46`, BI-1 decision 3). Real-model SM-13 3 of 3 passed with it. Same set-up as above
(full compose stack on :8080 with the rebuilt backend image, override files outside the repo in
`D:/tmp-aicoach`, `FEATURE_CHAT=true`; key checked with a match count only), new account
`uj7-rory@example.com`, desktop 1344 × 900, fresh analyses of `samples/ott-01.mp4` (verified over
the top, medium) and `samples/ee-01.mp4` (no verified fault) in each mode.

- **Climax, mock.** "Why does it feel like I'm swinging from the inside when I'm not?" →
  "Verified fault: Over the top, with medium confidence. I measured 10% of body height [5]. Practise
  the Pump drill, 3 × 5." **Based on: [5] hand path above the backswing path · [2] impact frame ·
  Pump drill.** Clicking `[2]` makes "Evidence 2, impact frame, 1.55 s" current in the Evidence panel. ✔
- **Climax, real model.** Same question → "The feeling of swinging from the inside is misleading
  because your hands move out above the backswing path [5]. This is called "Over the top" and is a
  medium band fault. The likely cause is that your upper body starts the downswing [7]. To fix this,
  practice the Pump drill and Open books mobility exercise." **Based on: [5] hand path above the
  backswing path · [2] impact frame · Pump drill · Open books · [7] top frame.** `[2]` selects the
  impact frame. ✔ (four sentences, not the PRD's two or three — see needs author.)
- **Resolution.** "Should I change my grip as well?" → "I didn't measure that in this clip, so I
  can't tell you. Keep practising the Pump drill." in both modes. ✔
- **Edge case (no verified fault).** On the `ee-01` result the feel question gets the outcome list
  ("Early extension: possible. Loss of posture: possible. Over the top: not found.") with the three
  measurements and the rule table under "Based on" — no impact frame or fault evidence is forced in
  — and the grip question gets "… Ask a coach." (no drill to point to), in both modes. ✔
- Console: no errors on the result pages (one expected signed-out `401` on `/api/me` before sign-up).

**Verdict: pass** (against current FR-9 behaviour and the approved refusal copy; BI-1 resolved).
Still for the author (**needs author**, review notes, not blockers): the PRD's UJ-7 is set on an
early-extension result, which since 8.4 is never verified (walked on over the top instead); the
approved `not_measured_with_drill` copy says "Keep practising the …" but not "ask a coach about
grip"; the real model's answer can run to four sentences.

Screenshots (`screenshots/uj-7/`): `07-mock-feel-answer-cites-measurement-and-impact-frame-desktop.png`,
`08-mock-impact-frame-citation-to-evidence-desktop.png`, `09-mock-edge-no-fault-feel-and-grip-desktop.png`,
`10-real-model-feel-answer-cites-measurement-and-impact-frame-desktop.png`,
`11-real-model-edge-no-fault-feel-and-grip-desktop.png`.

Cleaned up: browser session `uj7` closed; account `uj7-rory@example.com` deleted through **Delete
account** (0 left); `docker compose stop` (backend first); the 28 older dev clips the start-up
catch-up set to `failed` set back to `pending`; `D:/tmp-aicoach` deleted. No container, volume or
image deleted; the rebuilt `g121-naalsund-backend` image replaced the tag.

## Manual checks (D2)

Added to `manual-checks.md`:

- UJ-1 — the whole journey on a real phone on the Wi-Fi: open `http://<laptop-ip>:8080`, sign in,
  open the filming guide, film a swing at 120 fps, send it from the phone browser (camera roll /
  file picker), watch the progress and read the result; check the Evidence tray, the key frames and
  the chat at phone size. Only a 390 × 844 browser viewport was checked here.
- UJ-1 — a real low-band verified fault with the "what to film better" link: only checked on a
  modified response (`-routed` screenshot); film a clip with the hips partly hidden at impact.
- UJ-6 — play two clips from the swing library on the phone (the browser check played them with
  `video.play()` on the laptop).
- UJ-7 — review BI-1 decision 3 (the "Based on" footnote of a verified "why / feel" answer now
  always lists the measurement and the impact frame) and the remaining UJ-7 wording notes (needs author).
- UJ-5 — remove compose project `aicoach-uj5` when no longer needed.

## Stopped and cleaned up

- Browser sessions `uj` and `uj5` closed.
- `docker compose stop` on the dev project `g121-naalsund` (backend first; the 28 older dev clips the
  earlier catch-ups had set to `failed` were set back to `pending` in between) and
  `docker compose -p aicoach-uj5 stop`. No container, volume or image was deleted; the rebuilt
  `g121-naalsund-backend` image (BI-1) replaced the tag, the old image layers stay in Docker.
- Test accounts `uj-rory@example.com` (deleted in UJ-4), `uj-rory-real@example.com` and
  `uj5-examiner@example.com` deleted through **Delete account**; no `uj-*` user is left.
- `D:/tmp-aicoach` (overrides, derived clips, clone, logs) deleted.
