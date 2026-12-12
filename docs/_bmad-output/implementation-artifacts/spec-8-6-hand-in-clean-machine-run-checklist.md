---
title: 'Story 8.6: Hand in: clean-machine run and the checklist'
type: 'chore'
created: '2026-12-08'
status: 'done'
baseline_revision: 'fd4f6337cc601115cfd595de9498f8cb0f369497'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Pressing New swing in the menu straight from a finished result shows the drop area with "choose a file" disabled until /swing/new is loaded again.
    evidence: |-
      Seen in the 8.6 browser check on the clean stack (clean-run-2026-12-08.md, observation under step 3); the second upload (ott-01) needed a reload. Pre-existing frontend behaviour from Epic 3, not caused by this story; the README's optional "drop ott-01 the same way" step can meet it. Settle by reproducing in a browser (result page -> New swing -> drop area state) and checking the New swing page's upload state reset on client-side navigation. Recorded in manual-checks.md for the author.
    location: >-
      frontend New swing page (/swing/new), client-side navigation from a result
    severity: medium
    resolution: >-
      Resolved 2026-12-12 in commit 9b305dd (spec-cr-2026-12-12-examiner-ott-01-and-new-swing-reset.md). Cause: cacheComponents keeps the visited page in React Activity, so NewSwing kept its sent state; a useLayoutEffect cleanup now resets the upload state when the page is hidden. Vitest regression tests and a browser check (screenshots/cr-2026-12-12/).
---

<intent-contract>

## Intent

**Problem:** The hand-in has no record that a fresh clone starts from an unchanged `.env.example` and gives a mock result by the README, no automated guard on `.env.example`, no full-suite record naming the SM-9 / SM-11 tests, and no SM-1–SM-13 results table.

**Approach:** Add `backend/tests/test_env_example.py` and the README touch-ups (SwingNet licence version, a pointer to the results), commit them so the tip of `epic-8` is the hand-in commit, then run the D8 rehearsal (fresh clone of that commit, `copy .env.example .env`, no-cache build in compose project `aicoach-clean`, follow only the README, browser check + smoke test), run every suite, the key search and the clip listing, and write the clean-run record and the results table under `docs/evaluation/`.

## Boundaries & Constraints

**Always:**
- D8: stop the dev stack with `docker compose stop` only; the clone goes to `D:/aicoach-clean-<yyyymmdd-hhmm>` (outside the repo), `copy .env.example .env` with no edits, `docker compose -p aicoach-clean build --no-cache --pull`, `docker compose -p aicoach-clean up -d`; afterwards `docker compose -p aicoach-clean stop`, leave containers, volumes and the clone folder, list them in `manual-checks.md`.
- Record date, machine, CPU, RAM, OS, the full commit hash and the exact words "rehearsal: same laptop, fresh clone, no-cache build in a separate compose project; not a never-built machine".
- Key search: `git log -p --all` with the regex `sk-or-v1-[0-9a-f]{64}`, print only the count. A match → HALT `blocked`.
- D3: `.env` is never printed, copied or committed. The rehearsal uses only `.env.example`. Mock mode throughout (no key in the clone).
- Heavy jobs one at a time (16 GB): build → browser check → smoke test → pg tests → full `uv run pytest` (background, ~20 min) → frontend `npm test`.
- Scratch data under `D:/tmp-aicoach` (deleted at the end). `EVAL_DATA_DIR` untouched (D5).
- Open author decisions (manual-checks / issues) are recorded in the checklist as **pending**, never decided here.

**Never:**
- `down -v`, prune, or remove any Docker container, image, volume or build cache (D8).
- Edit `docs/prd/`, the UX folder, the brief or the research (D10); change thresholds, rule status or evaluation figures; re-run the evaluation split.
- Change the examiner sample (`ee-01.mp4`) or the smoke test to `ott-01.mp4` — that is a pending author decision (manual-checks 8.4 **review**).
- Push.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Clean run, ee-01 | fresh clone, unchanged `.env.example`, upload `samples/ee-01.mp4` | "5 of 5", "No verified fault found" with early extension possible, key frames, template explanation, "Mock mode" (the README's stated outcome) | a rejection or "Not analysed" → verification failed, fix or HALT |
| Clean run, ott-01 | same stack, `samples/ott-01.mp4` (README's verified-fault path) | Over the top verified, band, "Likely cause", drill, mobility + notice, "Mock mode" | as above |
| `.env.example` drift | a settings field or setup-guide §3 variable missing, or a secret filled | `test_env_example.py` fails naming the key | — |
| Key found in history | regex count > 0 | report commit + file only, never the value | HALT `blocked` |

</intent-contract>

## Code Map

- `.env.example` -- the examiner config; already has every §3 variable and `FEATURE_CHAT=true`, `FEATURE_HISTORY=false`, `LLM_MODE=auto`, `EVENT_DETECTOR=wrist`, empty `JWT_SECRET` / `OPENROUTER_API_KEY`. Change only if the new test finds a gap.
- `backend/app/core/settings.py` -- `Settings` (every field = a §3 variable), `ENV_FILES[0].parent` = repo root, `is_mock_mode`. Read only.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md` §3 (L48–97) -- tables with `` | `VAR` `` rows; some rows hold several names (`` `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` ``). §9 (L246–) is the hand-in checklist. Read only.
- `backend/tests/test_settings.py` L68–87 -- existing `.env.example` mock-mode test; reuse its pattern (`Settings(_env_file=repo / ".env.example")`, `clean_env` fixture).
- `backend/tests/test_readme.py` -- `SECTIONS` order and `REQUIRED` strings; link/anchor checker. A new README section would need `SECTIONS` updated; prefer no new section.
- `backend/tests/test_repo_hygiene.py` L33 -- `git ls-files` only `samples/` clips (AR-36 guard exists).
- `backend/tests/test_isolation.py` (SM-9), `backend/tests/test_retention.py` (SM-11), `backend/tests/history/test_history.py`, `test_compare.py` (Epic 7, SM-12) -- the tests to name with pass status.
- `README.md` -- Licences L173–189 (SwingNet written "CC BY-NC"; AC says CC BY-NC 4.0), Next phase L191–194 (links `.docs/planning-artifacts/architecture/technology.md`, exists), §6.1/§6.3 links exist (L58, L78).
- `frontend/e2e/uj5-smoke.spec.ts`, `npm run test:e2e` (`PLAYWRIGHT_BASE_URL`, default `http://localhost:8080`) -- the smoke test; ee-01 asserts the "possible" outcome since 8.4.
- `docs/evaluation/summary-sm1-sm6.md`, `speed-bench-2026-12-08.md`, `grounding-sm7-sm13-2026-12-08.md` -- sources of SM-1–SM-8, SM-13 statuses.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- open author items (8.4 review ×2, BI-1, UJ-1/UJ-7 rewording, 4.2 SM-7 prompt, speed-15s band, leftover compose projects).

## Tasks & Acceptance

**Execution:**
1. `backend/tests/test_env_example.py` -- new: parse `.env.example` (`KEY=value` lines); assert the key set equals `Settings.model_fields` and contains every name in setup-guide §3 tables; `JWT_SECRET`, `OPENROUTER_API_KEY` empty; `LLM_MODE=auto`, `EVENT_DETECTOR=wrist`, `FEATURE_HISTORY=false`, `FEATURE_CHAT=true`; `Settings(_env_file=.env.example)` loads; no duplicate keys; no value matches `sk-or-v1-[0-9a-f]{64}` -- AC automated check.
2. `README.md` -- SwingNet "CC BY-NC 4.0"; one line in "Engine and evaluation" linking `docs/evaluation/results-sm1-sm13.md` -- NFR-7 wording; examiner finds the numbers.
3. Commit 1+2 (and the spec). Hand-in commit = `git rev-parse HEAD` after this commit.
4. Rehearsal (D8): `docker compose stop` in the repo; clone; `copy .env.example .env`; no-cache build; `up -d`; wait for `/api/health`; browser check (D12) following README steps 4–7 with `playwright-cli -s=8-6`: sign up with consent, New swing, `samples/ee-01.mp4` → result; then `samples/ott-01.mp4`; screenshots to `screenshots/8-6/`; console checked; delete the account (`DELETE /api/me`).
5. Smoke test against the clean stack: `cd frontend; npm run test:e2e` (base URL 8080).
6. `docker compose -p aicoach-clean exec db createdb -U aicoach aicoach_test`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q --basetemp=D:/tmp-aicoach/pytest-pg`.
7. `docker compose -p aicoach-clean stop`. Then `cd backend; uv run pytest` (background, record counts and `test_isolation.py` / `test_retention.py` / history tests); `cd frontend; npm test` (ESLint + Vitest).
8. `git ls-files "*.mp4" "*.mov"`; `git log -p --all | grep -cE "sk-or-v1-[0-9a-f]{64}"` (count only).
9. `docs/evaluation/clean-run-2026-12-08.md` -- rehearsal record: date, machine, OS, commit, the D8 sentence, commands, outcomes, suites with counts, SM-9/SM-11 tests named, clip listing, key search, the setup-guide §9 checklist ticked, and **pending** author items.
10. `docs/evaluation/results-sm1-sm13.md` -- one status + evidence pointer per SM-1…SM-13.
11. `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- add: `aicoach-clean` leftovers (containers, volumes, images, clone folder); re-run the clean check on the merged `main` commit (ideally a second machine).

**Acceptance Criteria:**
- Given a fresh clone of the hand-in commit with `.env` copied unchanged from `.env.example` and a no-cache build in project `aicoach-clean`, when the README steps are followed, then `samples/ee-01.mp4` gives a complete mock-mode result as the README describes, and the smoke test passes against that stack.
- Given the hand-in commit, when `git ls-files "*.mp4" "*.mov"` runs, then only `samples/` paths are listed.
- Given `.env.example`, when `uv run pytest tests/test_env_example.py` runs in `backend/`, then it passes; and the history key search finds 0 matches.
- Given the README, when read, then Licences lists MediaPipe Apache-2.0, YOLO-pose not used, SwingNet CC BY-NC 4.0 off by default for removal, FFmpeg/x264 GPL CLI, RTMPose review; and it links setup-guide §6.1, §6.3 and has the one-line Next phase pointer.
- Given the hand-in commit, when `uv run pytest`, `uv run pytest -m pg`, Vitest, ESLint and the smoke test run, then all pass and the record names the SM-9 and SM-11 tests with their status.
- Given `docs/evaluation/results-sm1-sm13.md`, when read, then SM-1…SM-13 each have one status and an evidence pointer, SM-12 per the Design Notes.

## Spec Change Log

- 2026-12-08 (implementation): `results-sm1-sm13.md` was committed in the hand-in commit as a stub (the README link test needs the target to exist) and filled in the records commit. The `-m pg` run used the clean stack's db with a scratch database `aicoach_test`, and `--basetemp` under `D:/tmp-aicoach` (deleted afterwards). No intent change.

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 36 findings — high 0, medium 2, low 17, false 17, maybe-false 0
- findings:
  - `[false]` `[reject]` (verification-gap) setup-guide §3 FEATURE_CHAT note "Set to false at the cut" contradicts chat shipping — the row's default is `true`; the note describes what the cut would do, D8 records the decision (chat ships). Planning doc, not part of this diff.
  - `[medium]` `[patch]` (blind) SM-10 "pass" for both samples contradicts the "New swing" observation; step 3 hides the reload — step 3 now says the drop area needed a reload; SM-10 is judged on the README's ee-01 path with the ott-01 reload caveat stated (record + results table).
  - `[low]` `[patch]` (blind) pg command uses POSIX `VAR=` syntax in a section labelled PowerShell — rewritten as `$env:TEST_DATABASE_URL='…'; uv run pytest …`.
  - `[false]` `[reject]` (blind) `D:/tmp-aicoach` recreated by `--basetemp` and not listed for cleanup — the folder does not exist after the run (checked `ls D:/`); the record now says it was deleted.
  - `[low]` `[patch]` (blind) full pytest / npm test ran in the dev working tree, not the clean clone — record now states the tree differed from the commit only by this story's uncommitted docs/screenshots and that backend tests run in mock mode regardless of `.env`.
  - `[low]` `[patch]` (blind) 22 `models` tests skipped with no compensating evidence — record now says the bundled model ran end to end in the clean stack (both uploads + smoke test).
  - `[low]` `[patch]` (blind) Status column uses qualified statuses outside the allowed set (SM-7, SM-12) — statuses are now plain `fail` / `pass`, qualifiers moved to the Result column.
  - `[low]` `[patch]` (blind) SM-3, SM-4, SM-6 rows give no criterion — criteria added in the "What it checks" column; SM-4 already states its pre-FR-9 basis.
  - `[medium]` `[defer]` (blind) "New swing" disabled-drop-area bug only recorded as a manual check — pre-existing frontend behaviour (Epic 3), not caused by this story; deferred with what would settle it; manual-checks line kept.
  - `[low]` `[patch]` (blind) manual-checks cleanup sentence garbled ("holds no user accounts … and an extra empty database") — reworded.
  - `[low]` `[patch]` (blind) `test_no_real_openrouter_key_anywhere` only scans `.env.example` — renamed `test_env_example_has_no_openrouter_key`; the history search is the recorded `git log -p --all` check (0).
  - `[low]` `[reject]` (blind) `_pairs()` ignores quotes / inline comments / `export` — such an edit makes the test fail loudly, not pass wrongly; `.env.example` uses plain `KEY=value`; adding a dotenv parser is more than a direct fix.
  - `[low]` `[reject]` (blind) `REPO_ROOT = ENV_FILES[0].parent` depends on tuple order — `test_settings.py::test_env_files_order_root_then_backend` asserts that order, so a reorder fails loudly there.
  - `[low]` `[patch]` (blind) the 53 guard tests are not broken down — record now says 13 + 40.
  - `[low]` `[reject]` (blind) hand-in commit not pushed, so not reachable — D9: the branch is pushed by the orchestrator, never by this story; the pending re-run on the merged `main` commit covers the GitHub path.
  - `[false]` `[reject]` (intent) same-laptop rehearsal instead of a never-built machine — D8 (author decision, wins over the AC assumption) prescribes exactly this; the record carries the D8 sentence and the main re-run is pending.
  - `[false]` `[reject]` (intent) records committed on top of the verified commit — Design Notes: the records commit adds docs and one test-function rename only; named in the record.
  - `[low]` `[reject]` (intent) "safe default" tested only for six keys — every key is loaded through `Settings` (types valid) and the secrets are asserted empty; per-key value rules would add new policy, not a direct fix.
  - `[false]` `[reject]` (intent) key-search test scans only `.env.example` — duplicate of the rename row; history search recorded (0).
  - `[false]` `[reject]` (intent) `git ls-files` clip check has no test — `backend/tests/test_repo_hygiene.py::test_only_samples_hold_committed_clips` covers it.
  - `[false]` `[reject]` (intent) checklist ticked in the record rather than in the README / setup-guide §9 — the AC's Then is about README content (§6.1/§6.3 links, Next phase line), present and guarded by `test_readme.py`; the ticked §9 list lives in the hand-in record.
  - `[low]` `[reject]` (intent) first checklist item `[x]` while the never-built run is pending — the item states the qualification inline and the pending line repeats it; no harm.
  - `[false]` `[reject]` (intent) full suites in the working tree — duplicate of the blind row (patched there).
  - `[false]` `[reject]` (intent) SM-12 "pass" under reading D1 — Design Notes record the conservative reading (Epic 7 built, behind the flag); "not built" would be false.
  - `[false]` `[reject]` (intent) SM-4 status describes the pre-FR-9 state — the AC takes SM-1–SM-6 from Story 8.4; the row says so.
  - `[false]` `[reject]` (intent) SM-10 rests on the rehearsal — D8; stated in the row.
  - `[false]` `[reject]` (intent) SM-7/SM-13 real-model status — consistent with the PRD mode rule; no defect named.
  - `[false]` `[reject]` (intent) Licences AC has no test — `test_readme.py` REQUIRED holds Apache-2.0, CC BY-NC, GPL, YOLO-pose.
  - `[false]` `[reject]` (intent) extras (ott-01 check, observation, pending list) — descriptive, no harm named.
  - `[false]` `[reject]` (intent) README split `build --no-cache` + `up -d` instead of `up --build` — D8 prescribes it; the record notes it.
  - `[low]` `[reject]` (edge) `_pairs` vs dotenv parsing — duplicate of the blind row.
  - `[low]` `[reject]` (edge) lowercase env names leak on Linux — same `clean_env` pattern as `test_settings.py`; a lowercase `llm_mode` in a CI env is unlikely; fix adds a branch.
  - `[low]` `[reject]` (edge) §3 rows in another format would be skipped — the verification-gap layer checked every current row matches; `test_setup_guide_section_3_is_parsed` guards the parse; a row-count guard is new complexity.
  - `[low]` `[patch]` (edge) pg command not runnable in PowerShell — duplicate of the blind row (patched there).
  - `[false]` `[reject]` (edge) `D:/tmp-aicoach` left behind — duplicate; the folder is gone.
  - `[false]` `[reject]` (edge) claim "key set equals model_fields" vs superset check — equality is impossible (POSTGRES_* are §3 variables, not settings fields); the code checks the right thing; the fix would edit the spec.

## Design Notes

- **SM-10 with the FR-9 fallback.** Since 8.4, `ee-01.mp4` gives "No verified fault found" (early extension possible). The README states that outcome and sends the examiner to `ott-01.mp4` for a verified fault. The rehearsal checks both; SM-10 is judged on "a complete result in mock mode following only the README". Whether the examiner path should move to `ott-01` stays a pending author decision.
- **SM-12.** Epic 7 was built and ships behind `FEATURE_HISTORY=false` (the AC's required default). Conservative reading: the feature is in the hand-in, so SM-12 is "pass" naming the Epic 7 tests, with the note that it is off by default; not "not built", which would be false.
- **SM-7.** A key was configured, and the PRD says SM-7 runs against the real model then: the status is "fail (real model, 2 of 5)", with mock pass noted.
- **SM-1.** Two of three faults failed on the evaluation run → "fail", with the FR-9 fallback noted.
- **Hand-in commit vs records.** The code/test changes are committed before the clone, so the rehearsal runs the hand-in code; the records are a docs-only commit after it, named in the record.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_env_example.py tests/test_readme.py -q` -- expected: pass.
- `git ls-files "*.mp4" "*.mov"` -- expected: only `samples/`.
- `git log -p --all | grep -cE "sk-or-v1-[0-9a-f]{64}"` -- expected: `0`.
- full suites as in task 5–7 -- expected: all pass.

**Browser check (D12):** clean stack `aicoach-clean` on `http://localhost:8080`; `playwright-cli -s=8-6`: open, Create account (consent ticked), New swing, upload `samples/ee-01.mp4`, wait for "5 of 5", see "No verified fault found", "Mock mode", key frames; upload `samples/ott-01.mp4`, see "Over the top", "Likely cause", the medical notice; desktop 1344 × 900; `console` errors checked; screenshots to `screenshots/8-6/`; `DELETE /api/me`; `playwright-cli -s=8-6 close`.

**Verification result (2026-12-08):**
- Hand-in commit `bf91ef8352a476cbbb288861002ecf2e63371168`; clone `D:/aicoach-clean-20261208-2001`, `.env` = `.env.example` byte for byte; `docker compose -p aicoach-clean build --no-cache --pull` exit 0, `up -d`, `/api/health` ok, `mock_mode: true`, `chat_enabled: true`.
- Browser check (D12, `playwright-cli -s=8-6`, 1344 × 900): sign-up with consent → New swing → `ee-01.mp4` 5 of 5, "No verified fault found", early extension possible, key frames, "Mock mode"; `ott-01.mp4` (after a reload of `/swing/new`, see deferred item) 5 of 5, Over the top verified, "Likely cause", drill + mobility + notice, "Mock mode". Console: only the signed-out `401` on `/api/me`. Account deleted (204). Screenshots: [`01-ee-01-clean-stack-desktop.png`](screenshots/8-6/01-ee-01-clean-stack-desktop.png), [`02-ott-01-clean-stack-desktop.png`](screenshots/8-6/02-ott-01-clean-stack-desktop.png).
- Smoke test against the clean stack: 1 passed. `-m pg`: 23 passed. Full `uv run pytest`: 1922 passed, 54 skipped, 0 failed (SM-9 `test_isolation.py` 29 passed, SM-11 `test_retention.py` 5 passed, Epic 7 history 5 + compare 33 passed). `npm test`: ESLint clean, Vitest 1371 passed.
- After review patches: `uv run pytest tests/test_env_example.py tests/test_readme.py -q` 53 passed. `git ls-files "*.mp4" "*.mov"`: 6 paths, all `samples/`. `git log -p --all | grep -cE "sk-or-v1-[0-9a-f]{64}"`: 0.
- Clean stack stopped (`docker compose -p aicoach-clean stop`), `playwright-cli -s=8-6 close`; nothing deleted in Docker; `D:/tmp-aicoach` removed.

**Manual checks pending:** re-run on the merged `main` commit, ideally on a second machine; the pending author decisions listed in the clean-run record; the "New swing" drop-area observation; removal of the `aicoach-clean` leftovers and the clone folder (all in `manual-checks.md`).

## Auto Run Result

- **Summary:** hand-in rehearsal per D8 on commit `bf91ef8352a476cbbb288861002ecf2e63371168`: fresh clone, unchanged `.env.example`, no-cache build in compose project `aicoach-clean`, README followed in a browser (ee-01 and ott-01 complete in mock mode), smoke test, `-m pg`, full pytest, ESLint + Vitest all green; clip listing only `samples/`; key search 0. Added the `.env.example` guard test, the README SwingNet "CC BY-NC 4.0" and a results pointer, the clean-run record (with the setup-guide §9 checklist and the pending author items) and the SM-1–SM-13 results table.
- **Files:**
  - `backend/tests/test_env_example.py` -- new guard: every settings field and setup-guide §3 variable, required values, empty secrets, mock-mode load, no real key.
  - `README.md` -- SwingNet licence version; link to the results table.
  - `docs/evaluation/clean-run-2026-12-08.md` -- rehearsal record, suites, SM-9/SM-11/SM-12 tests by name, repo checks, §9 checklist, pending items.
  - `docs/evaluation/results-sm1-sm13.md` -- one status + evidence per SM.
  - `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- main re-run, `aicoach-clean` leftovers, "New swing" observation.
  - `docs/_bmad-output/implementation-artifacts/screenshots/8-6/` -- 2 screenshots.
- **Review:** 36 findings: 10 patched (1 medium: SM-10 reload caveat; 9 low incl. one duplicate), 1 deferred (medium: New swing drop area disabled after a result, pre-existing), 25 rejected (17 false, 8 low; reasons in the triage log). Patches applied by the orchestrating run, docs plus one test-function rename.
- **Follow-up review recommended:** false (patched: 0 high, 1 medium, 9 low).
- **Verification:** see Verification result above.
- **Residual risks:** the rehearsal is not a never-built machine and the hand-in commit is not yet pushed or merged (author re-runs on `main`); the "New swing" drop-area issue can meet an examiner who tries `ott-01` right after `ee-01` without a reload; SM-1, SM-3 and SM-7 (real model) are recorded fails; the examiner-sample decision (ee-01 vs ott-01) is pending with the author.
