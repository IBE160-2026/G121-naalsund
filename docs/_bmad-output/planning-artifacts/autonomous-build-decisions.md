---
title: AIcoach — Decisions for the autonomous build run
status: final
created: 2026-11-30
decided_by: the author (Christian Naalsund), 2026-11-30
applies_to: every bmad-build-auto run and the orchestrator that dispatches it
---

# Decisions for the autonomous build run

The author approved these on 2026-11-30 so that the stories in `epics.md` can be built without a human in the loop. Where this file and an `[ASSUMPTION]` or Open Question in the PRD, `EXPERIENCE.md`, `DESIGN.md`, `ARCHITECTURE-SPINE.md` or `epics.md` meet, **this file wins**. A gap not covered here is resolved by the most conservative reading of the PRD + spine, recorded in the story spec's Design Notes, and is not a reason to halt.

## D1. Open questions and assumptions: accept as written

- Every `[ASSUMPTION]` tag in the PRD, epics, UX and architecture is accepted as the decision.
- `EXPERIENCE.md` Open Questions, accepted answers:
  1. Desktop sends on drop: yes, no ready-to-send step on desktop.
  2. Several verified faults: ordering and layout as assumed (UX-DR48: one verdict card, chain and exercise card per fault, ordered by confidence band).
  3. Spine-only surfaces are built from the spine and the existing mockups' patterns; no new mockups are needed.
  4. Breakpoints: 1344 px for the Evidence drawer, then 1024 / 768.
  5. UI language: English only (NFR-6).
  6. Mock-mode label: visible to the examiner (global label from `mock_mode`, per-result label from `explanation.source`).
  7. Copy: the wording in `EXPERIENCE.md`, `DESIGN.md` and the story ACs is approved as written.
- `DESIGN.md` Open Questions: light mode only; the "possible" chip uses the card fill with hairline border (5.6:1); fonts are self-hosted (no CDN, Story 1.3); landing on the phone follows the phone rules.
- PRD OQ2 (language model): Story 6.1 picks a small, cheap OpenRouter model, records the choice and the cost per analysis and per chat question, and sets `OPENROUTER_MODEL` in `.env.example`.

## D2. Manual checks never block a story

Acceptance criteria that need a person (a phone on the Wi-Fi, text at 200 %, a second machine, visual sign-off) are implemented as far as code allows, then recorded in the story spec under **Manual checks pending** and in `implementation-artifacts/manual-checks.md` (one line per check: story, what to check, how). The story can still reach `done`.

## D3. Language model key

`.env` (git-ignored) may hold `OPENROUTER_API_KEY`. Never print, log, copy or commit it, and never write it into any other file. All automated tests run in mock mode. Checks that need the real model (Stories 6.3, 8.5) run against it if the key is set; if it is empty they are recorded as **pending: needs OPENROUTER_API_KEY** under D2 and do not block.

`.env` is the author's dev file (setup-guide §6.2 values). Do not overwrite it; append new variables at the end if a story needs them. The examiner path is verified with a copy of `.env.example`, not with `.env`.

## D4. Story 2.1: slow-motion clip

There is no iPhone slow-motion file-picker export. Use `EVAL_DATA_DIR/ekstra/pro-referanse/pro-referanse.MP4` for the slow-motion check. Note in the spike notes that it is a slowed screen recording from social media (about 60 fps), not a file-picker export, so the AD-15 slow-motion question is only partly answered. Amend AD-15 only if this clip shows a concrete failure of the median-interval rule.

## D5. Story 2.3: test set already filmed and labelled

The clips are filmed, split (`EVAL_DATA_DIR/fordeling.md`) and labelled (`eval/labels.yaml`, author-reviewed 2026-11-30). Story 2.3 only adds what is missing (for example `backend/tests/engine/test_labels.py`). Do not re-label, re-split or move clips. `EVAL_DATA_DIR` is read-only for every story.

## D6. Story 2.12: over the top

Over the top stays as a verified fault; there is no swap to sway (decided 2026-11-29). If the hand-path measurement finds over the top in 0 of 2 tuning clips, rework the measurement on the tuning set only. Never tune on the evaluation set.

## D7. Story 8.1: sample clips

The author allows their own clips in the public repo. Pick them from the **tuning** set: 1 clean swing plus 1 clip for each verified fault (early extension, loss of posture, over the top), plus the long demo `ekstra/lang-demo-14_5s.MP4` if it is not rejected as more than one swing. Strip all metadata and GPS and drop the audio (`ffmpeg -map_metadata -1 -an`, no re-encode when possible), and keep each under 15 s.

## D8. Story 8.6: run as a hand-in rehearsal, without deleting anything

Story 8.6 is part of the run (changed by the author on 2026-11-30). It is dispatched last, after the user journey check, so it records the final state of the code. There is no second machine, and the run never deletes Docker containers, images, volumes or build cache, so the clean-machine AC is met like this:

- **Clean machine = fresh clone + no-cache build in its own compose project.** Stop the author's dev stack first (`docker compose stop`, never `down -v`) so port 8080 is free. Clone the repository into a new folder outside the repo (for example `D:/aicoach-clean-<yyyymmdd-hhmm>`), check out the tip of the last branch, run `copy .env.example .env` with no edits, and run `docker compose -p aicoach-clean build --no-cache --pull` then `docker compose -p aicoach-clean up -d`. Then follow only the README. This project has its own containers and volumes, so nothing of the author's is touched. Afterwards `docker compose -p aicoach-clean stop`; leave its containers, volumes and the clone folder in place and list them in `manual-checks.md` so the author can remove them.
- **Hand-in commit = the tip of the last branch (`epic-8`)** at the time of the check. `docs/evaluation/` records the date, machine, OS, the commit hash and the words "rehearsal: same laptop, fresh clone, no-cache build in a separate compose project; not a never-built machine".
- **The final check stays with the author:** after merging to `main`, re-run the clean-machine check on the merged commit (ideally a second machine) and update the record. This goes into `manual-checks.md` and does not block 8.6.
- **`FEATURE_CHAT`:** the 2026-12-08 decision is taken now: chat ships in the MVP, so `.env.example` keeps `FEATURE_CHAT=true`.
- **Key search:** `git log -p --all` is searched for the real key format, the regex `sk-or-v1-[0-9a-f]{64}`, not the bare prefix `sk-or-`, which the planning documents mention as text. Never print a match; report only the commit and file if one is found, and then HALT `blocked` (a leaked key needs the author).

## D9. Scope, order and branches

- Scope: every story in `sprint-status.yaml` (Epics 1–8, Epic 7 included), Story 8.6 included (D8).
- Order, with the engine early: **1.1 → 2.1 … 2.12 → 1.2 … 1.8 → Epic 3 → 4 → 5 → 6 → 7 → 8.1 … 8.5 → user journey check → 8.6**.
- Branches form one linear stack, each created from the tip of the previous one, never from `main`:
  `epic-1-scaffold` (Story 1.1) → `epic-2` (2.1–2.12) → `epic-1` (1.2–1.8) → `epic-3` → `epic-4` → `epic-5` → `epic-6` → `epic-7` → `epic-8`.
  A story is on the right branch when the branch name carries its epic number.
- Each branch is pushed to `origin` when its last story is done. Never push to `main`, never force-push, and never merge. The author merges.

## D10. Housekeeping

- The working tree is clean before each story. The orchestrator commits `sprint-status.yaml` updates and `manual-checks.md` on the current branch.
- Story status in `sprint-status.yaml`: `in-progress` when it is dispatched, `done` when `bmad-build-auto` HALTs with `done`. A `blocked` story is first resolved under D11. Only if that fails does it get the blocking condition in `manual-checks.md` under **Blocked**, and the run continues with the next story that does not depend on it.
- Never touch `docs/prd/`, the UX folder, the brief or the research, apart from the amendments a story's AC names explicitly (for example the AD-15 amendment in Story 2.1).

## D11. A blocked story is resolved, not skipped, and tracked as an issue

When `bmad-build-auto` HALTs `blocked` (unclear requirement, tests that will not go green, a conflict between documents, a missing dependency), the run tries to solve the problem as well as it can before moving on, and records every decision it takes.

1. **Open an issue** in `implementation-artifacts/blocked-issues.md` with the next id (`BI-1`, `BI-2`, …): story, branch, spec file, the blocking condition word for word, and status `open`.
2. **Resolve.** A resolver subagent investigates the cause (spec, ACs, PRD, spine, UX, the failing test output, the code) and decides. Ranking when sources disagree: this file → the story's ACs → PRD → `ARCHITECTURE-SPINE.md` → UX docs → the most conservative reading. Every decision goes into the issue with what was decided, why, the alternatives that were rejected, and which files it touches.
3. **Rebuild.** The resolver runs `bmad-build-auto` again for the same story and passes the issue's decisions in the args. The decisions in `blocked-issues.md` win over open questions in the same way as this file.
4. **At most two resolve-and-rebuild attempts per story.** If it is `done`, set the issue to `resolved` (with the commits). If it is still `blocked`, set the issue to `unresolved`, add the story to `manual-checks.md` under **Blocked** with a link to the issue, and continue with the next story that does not depend on it.

Rules for the resolver:
- It may change code, tests and the story spec. It must not weaken a test only to make it pass: a test is changed only when the test itself is wrong against the AC, and that is a decision in the issue. Skipping or marking a test `xfail` is a last resort, always recorded as a decision with the reason, and the issue stays `resolved-with-caveat`.
- It never tunes on the evaluation set (D6), never writes to `EVAL_DATA_DIR` (D5), never touches `.env` beyond appending (D3), and never edits `docs/prd/`, the UX folder, the brief or the research (D10). A decision that would need such a change is recorded in the issue as **needs author** and the resolver picks the closest solution that does not need it.
- A decision that changes behaviour the author will see (scope, UX copy, a threshold, a dropped AC) is marked **review** in the issue, so the author can find it after the run.
- The working tree is clean when the resolver finishes (commit on the current branch, including `blocked-issues.md`).

Issue format:

```markdown
## BI-<n> — Story <X.Y>: <title>
- Status: open | resolved | resolved-with-caveat | unresolved
- Branch / spec: <branch> / <spec path>
- Blocking condition: <verbatim from the HALT>
- Cause: <what was actually wrong>
- Decisions:
  1. <decision> — why: <reason>; rejected: <alternatives>; files: <paths> [review] [needs author]
- Attempts: <n>, result per attempt
- Commits: <sha list>
```

## D12. Browser check of the running app with playwright-cli

Unit tests alone do not make a user-facing story `done`. Every story from 1.2 on that changes something a user sees or a flow through the API (a page, a component on a page, an upload, an analysis result, auth, chat, library) is also checked in a real browser against the running app with `playwright-cli` (installed globally; usage in the `playwright-cli` skill). Pure engine, eval, config or docs stories (for example most of Epic 2) skip it and say so in the spec.

1. **Plan.** The spec's `## Verification` section lists the browser check: how to start the stack, the URL(s), and for each AC that a browser can observe, the steps and what must be on the page. ACs that need a person stay manual under D2.
2. **Start the stack.** `docker compose up -d db` (or the full stack once compose exists), the backend (`uv run uvicorn …` on port 8000) and the frontend (`npm run dev` on port 3000), or Caddy on 8080 when the story is about the compose path. Run with `LLM_MODE=mock` set in the process environment for the check, unless the story is about the real model (6.3, 8.5), so the browser checks cost nothing. Wait until the health endpoint and the page answer.
3. **Check.** Use a named session (`playwright-cli -s=<story-key> …`): open the page, take a `snapshot`, act on element refs (click, fill, upload a clip), and confirm the expected text or state with `find` / `snapshot`. Also check the browser `console` for errors. Check desktop width (1344 × 900) and, where the story has phone rules, phone width (`resize 390 844`). Clips for upload are taken from the tuning set in `EVAL_DATA_DIR` (read only, D5) or from `samples/` once it exists.
4. **Evidence.** Save 1–3 screenshots of the key states to `docs/_bmad-output/implementation-artifacts/screenshots/<story-key>/` and link them in the spec under the verification result. Commit them with the story. Never screenshot a page that shows the contents of `.env`.
5. **Fail = verification failed.** A browser check that does not show what the AC says is a failed verification: fix it in the story. If it cannot be fixed, the story HALTs `blocked` and is resolved under D11.
6. **Clean up.** `playwright-cli -s=<story-key> close`, then stop every process the story started (the dev servers on ports 8000 and 3000, any `docker compose` services it started, with `docker compose stop`, never `down -v`). Never delete Docker volumes, images or data (D8). Run `playwright-cli` from the repository root; its `.playwright-cli/` folder is git-ignored, so the tree stays clean.
