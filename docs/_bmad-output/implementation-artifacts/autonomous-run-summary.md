# Autonomous build run — summary

Run: 2026-12-01 → 2026-12-08, orchestrated from `goal-prompt.md` under `planning-artifacts/autonomous-build-decisions.md` (D1–D12). Each story was built by one `bmad-build-auto` subagent; the orchestrator wrote no product code. Hand-in rehearsal record: `docs/evaluation/clean-run-2026-12-08.md`; results table: `docs/evaluation/results-sm1-sm13.md`.

## Stories

- **Done: 63 of 63.** Epic 1 (1.1–1.8), Epic 2 (2.1–2.12), Epic 3 (3.1–3.9), Epic 4 (4.1–4.11), Epic 5 (5.1–5.8), Epic 6 (6.1–6.6), Epic 7 (7.1–7.3), Epic 8 (8.1–8.6). Every spec has `status: done`; all eight epics are `done` in `sprint-status.yaml`. Retrospectives were skipped (D9).
- **Blocked stories: none.** The "Blocked" section of `manual-checks.md` is empty: the UJ-7 journey, blocked by BI-1 at first, passes since BI-1 was resolved (decision 3).
- **Pending manual checks:** about 140 lines in `manual-checks.md` → *Pending* (D2). They group into:
  - real-phone checks over Wi-Fi (filming guide, upload, result, sheets, chat, history), 200 % text and screen-reader checks;
  - watching each bundled sample clip for bystanders (8.1);
  - removing browser-check test accounts (`d12-*@example.com`) from the dev database;
  - removing the stopped rehearsal compose projects `aicoach-82`, `aicoach-83`, `aicoach-uj5`, `aicoach-clean` and the folder `D:/aicoach-clean-20261208-2001` (left in place because D8 forbids deleting Docker data);
  - re-running the clean-machine check on the merged `main` commit, ideally on a second machine;
  - freeing disk space on C: (it ran nearly full twice; Docker Desktop hung once and was restarted).

## User journey check (`user-journey-check.md`)

| Journey | Result |
|---|---|
| UJ-1 | pass, judged against current FR-9 behaviour (see needs-author below); full verified path seen at phone width with `ott-01` |
| UJ-2 | pass |
| UJ-3 | pass |
| UJ-4 | pass |
| UJ-5 | pass (fresh clone, `.env` from `.env.example`, README only; smoke test green) |
| UJ-6 | pass (`FEATURE_HISTORY=true`) |
| UJ-7 | pass, judged against current FR-9 behaviour and the approved refusal copy (was blocked by BI-1, resolved: drill next step and "feel" citation of measurement and impact frame, mock and real model) |

## Blocked issues (`blocked-issues.md`)

- **BI-1** — UJ-7: the real-model coach gave no drill as next step and cites no key frame on a "feel" question. **Status: resolved.** The drill next step is fixed (`7fa07c9`, 5 tests). Two prompt wordings for citing the measurement and impact frame both broke the SM-13 real-model check and were reverted; a third attempt fixed it after the model instead (`94a1e46`, 16 tests, **review**): on a verified result a "why / feel" answer's `based_on` always starts with the deciding measurement and the impact frame, in mock and real mode. SM-13 real 3 of 3 passed; UJ-7 re-walked and passes.

## Evaluation results (from `docs/evaluation/`)

- SM-1: over the top 3/3 pass; early extension 1/3 fail; loss of posture 0/3 fail → **FR-9 fallback applied** (both `possible_only`, rules_hash `78cc8311…` → `5c35c43e…`; no threshold changed).
- SM-2 pass (2/3), SM-3 **fail** (3/4; an under-plane swing read as over the top), SM-4 pass, SM-5 not testable (counts only), SM-6 pass (2/2).
- NFR-1 / SM-8 pass on the i7-4770 laptop: 10 s clip 27.2 s, 15 s clip 33.6 s (limits 120 / 180 s).
- SM-7 real model **fail** (2 of 5; Story 6.3 had 4 of 5); mock pass. SM-13 real model pass (21/21); mock pass.
- SM-9, SM-10, SM-11 pass; SM-12 pass with history off by default.

## Decisions marked needs author

1. **FR-9 demotion** (8.4): accept that early extension and loss of posture are reported only as "possible" for the hand-in. — **Accepted by the author 2026-12-12.**
2. **Examiner path** (8.4): `ee-01` now gives "No verified fault found"; the README points to `ott-01` for a verified fault. Confirm, or change the path. — **Decided by the author 2026-12-12: examiner starts with ott-01** (README step 7, `samples/README.md` and the UJ-5 smoke test changed in commit `9b305dd`; `ee-01` is the optional second example).
3. **BI-1 / UJ-7** (user journey check): resolved by decision 3 (review it); open wording notes only — the approved grip refusal lacks "ask a coach about grip", and the real model's answer can run to four sentences. — **Accepted by the author 2026-12-12** (both wording notes stay as they are).
4. **PRD wording** of UJ-1 and UJ-7 (both set on an early-extension result, which is no longer verified since 8.4). D10 kept the PRD untouched. — **Decided by the author 2026-12-12:** the PRD stays as written; the gap is explained in the course report (§4.4 fallback rule covers it).
5. **SM-7 on the real model** (6.3, 8.5): whether to tighten the explanation instructions (the player sees the template text when the real explanation fails grounding). — **Accepted by the author 2026-12-12:** no change; SM-7 is reported as fail on the real model, pass in mock, with the template fallback as the safety net.
6. **Lenient real-model chat test** (6.3): approve that it accepts the fallback refusal for any question. — **Accepted by the author 2026-12-12** (SM-13 is the strict check).
7. **Delete-analysis sheet copy** (5.6): "The swing clip stays in your swing library." shows even when the clip is already deleted (approved copy, unchanged). — **Decided by the author 2026-12-12: fix it** — show the line only while the clip still exists (to be built in its own window).
8. **"New swing" right after a result** (8.6): drop area disabled until reload — try it by hand and decide whether to fix (deferred medium finding). — **Fixed 2026-12-12** in commit `9b305dd`: the New swing page resets its upload state when Next's `<Activity>` hides it (cause: `cacheComponents` keeps visited pages mounted); Vitest regression tests and a browser check (`screenshots/cr-2026-12-12/`).
9. **`speed-15s` band** (8.5): `samples/README.md` says low, the app shows medium. — **Decided by the author 2026-12-12:** correct `samples/README.md` to medium (done in the window that is already editing that file).
10. **Low-band edge case of UJ-1** was only seen on a modified response; no real clip gives a low band.

## Decisions marked review

- **Engine tuning (2.1, 2.8, 2.12):** MediaPipe Pose Full; early extension 0.094, loss of posture 29.5 (never verified on the tuning set), over the top 0.044 kept, impact +17 ms; second review recommended. `ee-01` sits just above threshold (0.0975 vs 0.094).
- **Agent-written copy in `config/rules.yaml`:**
  - 2.2: feel cues, drills, templates and mock answers.
  - 4.1: the no-fault explanation line.
  - 4.2: the mock explanation texts.
  - 4.7: the opening lines.
  - 6.2: chat refusal texts, templates and keyword lists.
  - 6.6: the suggested questions.
- **UI judgement calls:**
  - 1.7: the landing card date ("Tue 11 Nov 2026" is a Wednesday).
  - 3.1: the new guide reasons.
  - 3.4: the retry 409 copy.
  - 3.6: the too-long upload message; no upload timeout on stalled Wi-Fi.
  - 4.4: club line, ball and floor band not drawn.
  - 4.5: ruler labels from the engine.
  - 4.6: unknown citations stay raw.
  - 4.8–4.11: coach intro lines, "Also checked" row, jump chips, phone ordering.
  - 6.6: a coach message with an empty "based on" list is hidden.
  - 7.1: Account rows now show the confidence band.
- **Code and structure:**
  - 1.8: fixed the sign-out redirect regression.
  - 5.1: transcode capped at 1920 px / 60 fps.
  - 5.4 / 5.5: API 409/422 descriptions list codes a route never returns (pre-existing).
  - 7.1: a `shared/ui` ↔ `shared/evidence` import cycle.
  - 8.1: `httpx` moved to runtime dependencies (the Docker backend crashed on start since 6.1), and the Story 2.3 test was relaxed to allow `samples/`.
- **Follow-up reviews recommended:** 6.4 (a high finding was patched: chat routes were missing from the isolation tests), 6.5 (the chat-history append is the only path an answer appears; check it against a slow history load), 2.12.
- **OQ2 resolved** (6.1): `google/gemini-2.5-flash-lite`; measured about USD 0.00009 per chat question and USD 0.0002 per analysis.
- **Not run automatically:** the UJ-5 smoke test (8.3) needs a running stack; there is no CI.

## Orchestrator interventions

- **Stalled agents:** the build agents for 6.1, 6.2 and 7.2 stalled after verification. The 6.2 commit was made by the orchestrator, after the agent's review and verification were complete. Helpers were stopped or nudged in several other stories; no product code was written by the orchestrator.
- **Environment:**
  - Docker Desktop was restarted once (5.5).
  - About 1.2 GB of scratch files on C: were cleared (8.1).
  - `.env` `OPENROUTER_MODEL` was set to `google/gemini-2.5-flash-lite`. That line only; the key line was not read.
- **Usage limits:** the run paused on 5-hour, weekly and spend limits several times and was resumed each time.

## Branches in merge order

All pushed to `origin`, a linear stack, none merged (D9):

1. `epic-1-scaffold`
2. `epic-2`
3. `epic-1`
4. `epic-3`
5. `epic-4`
6. `epic-5`
7. `epic-6`
8. `epic-7`
9. `epic-8`
