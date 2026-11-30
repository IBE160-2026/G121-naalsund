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

## D8. Story 8.6: out of scope for the run

The author runs the clean-machine hand-in check personally. The run never deletes Docker containers, images, volumes or build cache, and does not dispatch Story 8.6.

## D9. Scope, order and branches

- Scope: every story in `sprint-status.yaml` (Epics 1–8, Epic 7 included) except Story 8.6.
- Order, with the engine early: **1.1 → 2.1 … 2.12 → 1.2 … 1.8 → Epic 3 → 4 → 5 → 6 → 7 → 8.1 … 8.5**.
- Branches form one linear stack, each created from the tip of the previous one, never from `main`:
  `epic-1-scaffold` (Story 1.1) → `epic-2` (2.1–2.12) → `epic-1` (1.2–1.8) → `epic-3` → `epic-4` → `epic-5` → `epic-6` → `epic-7` → `epic-8`.
  A story is on the right branch when the branch name carries its epic number.
- Each branch is pushed to `origin` when its last story is done. Never push to `main`, never force-push, and never merge. The author merges.

## D10. Housekeeping

- The working tree is clean before each story. The orchestrator commits `sprint-status.yaml` updates and `manual-checks.md` on the current branch.
- Story status in `sprint-status.yaml`: `in-progress` when it is dispatched, `done` when `bmad-build-auto` HALTs with `done`. A `blocked` story keeps its spec, gets the blocking condition in `manual-checks.md` under **Blocked**, and the run continues with the next story that does not depend on it.
- Never touch `docs/prd/`, the UX folder, the brief or the research, apart from the amendments a story's AC names explicitly (for example the AD-15 amendment in Story 2.1).
