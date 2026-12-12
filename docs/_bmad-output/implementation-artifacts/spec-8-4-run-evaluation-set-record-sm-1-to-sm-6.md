---
title: 'Story 8.4: Run the evaluation set and record SM-1 to SM-6'
type: 'chore'
created: '2026-12-08'
status: 'done'
baseline_revision: '724235393dbf9d2a93a6dcf1a7f99ffbffb93c4d'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The only real-clip checks of the sample outcomes (ee-01 possible, ott-01 verified) run only with the models marker and MODELS_DIR, so a plain uv run pytest skips them.
    evidence: |-
      backend/tests/conftest.py gates the models marker on MODELS_DIR holding the pose model; the repo has no CI; pre-existing setup, only the expected outcome is new.
    location: >-
      backend/tests/engine/test_samples_models.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** The held-back evaluation split (18 clips in `eval/labels.yaml`) has never been run, so the course report has no honest SM-1 to SM-6 numbers. The text report also prints only present/absent for SM-4 and pass/fail for SM-6, so it cannot show the engine's fault, measurement, chain, key frames, drill and mobility (SM-4) or the rejection reasons with filming tips (SM-6) that the summary must quote "from the report".

**Approach:** First make the eval text report print those details (and each clip's observation), commit that, rebuild the backend image, then run the evaluation split **exactly once** in the backend container with thresholds frozen, save stdout verbatim plus a run record and a short summary under `docs/evaluation/`, and apply the FR-9 status fallback only if its condition is met.

## Boundaries & Constraints

**Always:**
- Order is fixed: (1) report-detail code + tests, verified, committed; (2) `docker compose build backend` (cache allowed); (3) record `git rev-parse HEAD` (full hash) and the tree is clean; (4) the one run; (5) docs; (6) fallback only if its condition holds; (7) commit.
- **The run happens once.** If it fails before any clip is analysed (image/compose/labels/env error, no clip lines on stderr), fix the cause and start it again, and record that in the run record. Once a clip has been analysed, that output is final: never re-run, never re-run single evaluation clips, never tune on it, never change a threshold, unit or measurement because of it (D5/D6, AD-24).
- Run it from Git Bash with path conversion off, nothing else heavy running alongside (16 GB RAM):
  `cd <repo>; MSYS_NO_PATHCONV=1 docker compose run --rm -v "<EVAL_DATA_DIR>:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split evaluation > D:/tmp-aicoach/eval-stdout.txt 2> D:/tmp-aicoach/eval-stderr.txt; echo $?`
  where `<EVAL_DATA_DIR>` is the value of the `EVAL_DATA_DIR=` line in `.env` (read only that one line; `D:/IBE160 Prog m KI/AIcoach-eval-data`). This is the AC's PowerShell command with `${env:EVAL_DATA_DIR}` expanded; the run record names both forms.
- `docs/evaluation/eval-evaluation-2026-12-08.txt` = the stdout bytes unchanged (copy the file; no BOM, no edits). The report header already holds the run date, `rules_hash` and `pose_backend`.
- `docs/evaluation/eval-evaluation-2026-12-08.run.md` = run record: local date/time, full commit hash of HEAD at the run, branch, the command (both forms), backend image id (`docker compose images backend` / `docker image inspect`), exit code, SHA-256 of the report file, the stderr progress lines (clip names only; never env values), any restart before the first clip and why.
- `docs/evaluation/summary-sm1-sm6.md` = short summary for the course report. Every figure as `x of n` with its sample size. SM-1: per verified fault detected/total, pass at ≥ 2 of 3, "not testable (n clips)" below 3; possible never counts (FR-9). SM-2: "No verified fault found" (`main_finding no_fault`) on the clean clips, pass at ≥ 2 of ≥ 3. SM-3: no decided fault verified on the clips labelled with other faults (short backswing, under plane, sway), and any observation shown as an unverified observation (`band: low`; the app labels it "Unverified — confirm with a coach"/observation card). SM-4: the clear early-extension evaluation clip (the one the report marks complete; if none is complete, the one with most checks present, stated as such) with its fault outcome, measurement value, band, chain links, key-frame events, drill and mobility names from the report, and the explanation part cited to Story 8.3 (`frontend/e2e/uj5-smoke.spec.ts`, spec-8-3 verification result). SM-5: high vs low correct rates if each has ≥ 3, else counts described. SM-6: face-on and out-of-frame clips each with outcome, reason codes/labels and `guide_step`s. Also: the events (FR-6) line, the run date, full commit hash, `rules_hash`, `pose_backend`, `EVENT_DETECTOR`, a note that `rules_hash` differs from the 2026-12-01 tuning report (`d68f31f4…`) only because coach text sections were added after Story 2.12 (`git diff fa0c215 <run commit> -- config/rules.yaml` changes no threshold, unit, measurement or status line), the over the top vs sway choice is not revisited, and a "Shortfall" section whenever any fault fails SM-1.
- FR-9 fallback, decided only from the SM-1 lines of the run:
  - exactly two of the three active faults fail SM-1 → set `status: possible_only` on those two in `config/rules.yaml` (only those two lines change), record `rules_hash` before and after (`uv run python -c` with `aicoach_engine.rules` loader, or `sha256sum config/rules.yaml`, the loader hashes the raw bytes), state that the reported SM figures are those of the run before the edit, update tests that assert the old outcome only where the test encodes the old status (each change named in Design/Verification), run the full `uv run pytest` (background, ~20 min, `--basetemp=D:/tmp-aicoach/pytest`) to green. If `early_extension` is one of them: run `uv run aicoach-engine analyse ../samples/ee-01.mp4` to get the new outcome, update `samples/README.md` (every sample row whose expected outcome changes) and `frontend/e2e/uj5-smoke.spec.ts` assertions to the new rendered outcome, and the smoke test must pass against the rebuilt Compose stack (this is the D12 browser check).
  - exactly one fails, or all three fail → no status change; the shortfall is documented in the summary. (Three failing is not covered by the AC's two-fault rule; the conservative reading is no change, flagged **review** for the author in Design Notes and `manual-checks.md`.)
  - none fail → record as pass.
- After the run: `git diff <baseline> -- config/rules.yaml` shows nothing, or only the allowed `status:` lines. `aicoach-engine tune --split evaluation` still exits non-zero with "Tuning tools never read the evaluation split (AD-24)" (run it in the backend container or with `uv run`; it reads nothing).
- `.env` is never printed, copied or changed (D3); read only the `EVAL_DATA_DIR=` line. Scratch only in `D:/tmp-aicoach` (delete at the end). `docker compose stop` for anything started (the run starts `db`); never `down -v`, never delete containers/images/volumes/cache (D8).
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`: add a line for any **review** item (three-fault case or a demotion the author should see).

**Never:** no second run of the evaluation split or any evaluation clip; no tuning (`tune`) on it; no edit to thresholds, units, measurements, labels, `EVAL_DATA_DIR`, `docs/prd/`, UX docs; no sway swap; no change to how SM figures are scored (only what the report prints); no `.env` output in any file or log.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| SM-4 details | EE clip with verified fault | report line shows outcome, band, measurement display, chain labels, key-frame events, drill name, mobility name | missing parts print `-` / "none" |
| SM-4 no result | EE clip missing/errored | row prints "no result", checks absent | no crash |
| SM-6 details | rejected clip | report lists each reason `code: label — guide_step` | no reasons → "no reason" problem as today |
| Observation | clip with observation | per-clip row prints `observation: <measurement_key> (low, unverified): <text>` | none → no line |
| Tune refused | `tune --split evaluation` | exit ≠ 0, AD-24 message, nothing read | unchanged code |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/evaluation.py` -- `ClipRow` (~L238), `SM4Clip`/`_sm4` (~L285/L470), `SM6Clip`/`_sm6` (~L315/L525), `render` (~L600). Add detail fields to the report models (e.g. `ClipRow.observation`, `SM4Clip.details` with fault outcome/band, measurement `display`, chain labels, key-frame events, drill/mobility names; `SM6Clip.reasons` as `code`, `label`, `guide_step`) and print them. Scoring (`met`, ratios, verdicts) must not change. `score` stays pure.
- `backend/engine/src/aicoach_engine/result.py` -- `FaultItem`, `ChainLink.label`, `Exercise.name`, `MeasurementItem.display`, `ObservationItem` (`measurement_key`, `text`, `band: "low"`), `ReasonItem` (`code`, `label`, `guide_step`), `AnalysisResult.key_frames[].event`.
- `backend/engine/src/aicoach_engine/cli.py` -- `_eval` prints `render(report)` to stdout (UTF-8), progress per clip to stderr; `_tune` refuses `--split evaluation` before reading anything. No change expected.
- `backend/tests/engine/test_evaluation.py`, `test_eval_models.py`, `test_cli_eval.py` -- existing scoring/render tests built from synthetic `AnalysisResult`s; extend for the new lines (matrix rows). `test_cli_tune.py` covers the refusal.
- `eval/labels.yaml` -- evaluation split: EE ×3, LOP ×3, OTT ×3, clean ×3 (incl. `lang-demo-sving.MP4`), sway ×2, short backswing, under plane, 2 rejections (face-on, out of frame). Read only.
- `config/rules.yaml` -- `faults.<key>.status` at L26 (early_extension), L56 (loss_of_posture), L86 (over_the_top); `sway` reserve. Thresholds unchanged since `fa0c215` (Story 2.12).
- `eval/reports/2026-12-01-eval-tuning-after.txt` -- tuning baseline (EE 1 of 2, LOP 0 of 2, OTT 2 of 2; rules_hash d68f31f4…, mediapipe, wrist). Format reference for the summary.
- `docker-compose.yml` -- `backend` mounts `./config` and `./eval` read only, `env_file: .env` (`EVENT_DETECTOR=wrist`, `POSE_BACKEND` empty → default), `depends_on: db`. Current image `g121-naalsund-backend` predates Story 8.1, so rebuild first.
- `samples/README.md` L22 (ee-01 verified low), L25 (ott-01), L27 (speed-15s), L34 (lop-01); `frontend/e2e/uj5-smoke.spec.ts` L55–56 -- touched only under the EE-demotion branch.
- `backend/tests/engine/test_samples_models.py` -- asserts ee-01 verified early extension (`models` marker); would change only under EE demotion.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/evaluation.py` -- report detail fields and render lines (SM-4 details, SM-6 reasons, per-clip observation) -- the summary quotes the report (SM-4, SM-6, SM-3).
- `backend/tests/engine/test_evaluation.py` (and `test_eval_models.py` if models are asserted there) -- tests for each matrix row; existing expectations unchanged.
- Commit 1 ("Story 8.4: print SM-4 details, SM-6 reasons and observations in the eval report"), then rebuild the backend image and do the one run per Boundaries.
- `docs/evaluation/eval-evaluation-2026-12-08.txt`, `docs/evaluation/eval-evaluation-2026-12-08.run.md`, `docs/evaluation/summary-sm1-sm6.md` -- new.
- `config/rules.yaml`, tests, `samples/README.md`, `frontend/e2e/uj5-smoke.spec.ts` -- only under the FR-9 two-fault branch.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- review/D2 lines.
- This spec -- fill `## Verification Result` (commands, exit codes, SM figures, fallback branch taken, commits).

**Acceptance Criteria:**
- Given the committed code and rebuilt image, when the evaluation split is run once in the backend container, then `docs/evaluation/eval-evaluation-2026-12-08.txt` holds the verbatim report with SM-1 to SM-6 counts, `rules_hash` and `pose_backend`, and the run record holds the run date and the full commit hash.
- Given the summary, when it is read, then every SM figure has its sample size; SM-1 shows detected/total per fault with pass/fail or "not testable (n clips)"; possible faults are not counted; SM-2, SM-3, SM-5 and SM-6 are stated as in Boundaries; SM-4 lists the engine parts for the clear EE clip and cites Story 8.3 for the explanation.
- Given the run is done, when `git diff <baseline_revision> -- config/rules.yaml` is taken, then it is empty or holds only the allowed `status: possible_only` lines, and `tune --split evaluation` is still refused.
- Given the SM-1 result, when the fallback rule is applied, then the branch taken matches Boundaries and is documented (and, under the two-fault branch, `uv run pytest` passes and, if EE was demoted, the smoke test passes again).

## Spec Change Log

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 33 findings — high 0, medium 4, low 22, false 7, maybe-false 0
- findings:
  - `[low]` `[patch]` Blind: summary does not say SM-4 can no longer pass under the shipped rules — added a sentence in `summary-sm1-sm6.md` (SM-4): the evidence is historical and the figure is that of the run before the edit.
  - `[false]` `[reject]` Blind: Shortfall claims loss of posture was measured below the fault threshold without report evidence — the report shows all three LOP clips as `possible`, which by `rules.outcome` means past the potential threshold and not past the fault threshold.
  - `[medium]` `[patch]` Blind: e2e no longer checks the verified-fault view (chain, drill, mobility, notice) — grouped with the VG gap: new `models` test `test_ott_sample_is_a_verified_over_the_top` (verified, 3-link chain, drill, mobility); e2e on ott-01 waits for the author's review item on the examiner clip.
  - `[low]` `[patch]` Blind: smoke test title/comment still say "full mock result" — now "the mock result".
  - `[low]` `[patch]` Blind: SM-4 explanation evidence cites a test whose assertions this diff removed — summary now names the test file commit `0bfcf2f5c138e67e35882d1a9816c8ea84df1c19` and calls the evidence historical.
  - `[false]` `[reject]` Blind: `fault.pop("status")` stops catching status changes on over_the_top/sway — `test_fault_statuses_directions_units` (`test_rules.py:82`) asserts all four statuses explicitly.
  - `[low]` `[reject]` Blind: SM-4 test fixture gives drill and mobility the same name — shared `_exercise()` fixture; a swap is unlikely and the fix means new fixture parameters.
  - `[false]` `[reject]` Blind: `_sm4_detail_lines` can print `(None)` for the measurement band — `MeasurementItem.band` is a required `Band` (`result.py:153`), so a measurement always has a band.
  - `[low]` `[reject]` Blind: report models typed loosely (`ObservationRow.band: str`, `SM6Reason` copies `ReasonItem`), no new `test_eval_models` asserts — print-only models, covered by the render tests; retyping adds churn without a named failure.
  - `[low]` `[reject]` Blind: `.env` value (`EVAL_DATA_DIR` path) in committed docs — a non-secret local path the spec names on purpose for reproducibility; D3 protects the API key, which appears nowhere.
  - `[false]` `[reject]` Blind: sample table claims the new rules for clips not re-run — `possible_only` can only lower a verified outcome; the other rows were `no_fault`, `possible` or `over_the_top` (still active), so none changes.
  - `[low]` `[reject]` Blind: CRF 16 note on ee-01 is stale — still true as a record of why it was encoded that way.
  - `[low]` `[reject]` Blind: spec change/triage logs empty, status unclear — fix would edit this build's spec.
  - `[low]` `[patch]` Blind: SM-5 status "not testable" vs report "counts only" — summary table now says "counts only".
  - `[low]` `[reject]` Blind: manual-checks cleanup lines overlap; "tmp folder already deleted" — one line per story is the file's format; the folder is deleted at the end of this run.
  - `[low]` `[reject]` Blind: README sentence readability / internal story numbers — cosmetic; the story reference helps the author trace the change.
  - `[medium]` `[patch]` VG: no test pins `samples/ott-01.mp4` as a verified fault although the READMEs now send examiners there — `test_ott_sample_is_a_verified_over_the_top` added; `MODELS_DIR=D:/tmp-aicoach/models pytest -m models tests/engine/test_samples_models.py`: 2 passed.
  - `[low]` `[defer]` VG other: the sample model tests are skipped by a plain `uv run pytest` (models gate, no CI) — pre-existing setup; recorded in `deferred`.
  - `[false]` `[reject]` Edge: pinned-fixture status pop hides status changes — same refutation as above (`test_rules.py:82`).
  - `[low]` `[reject]` Edge: `UJ5_CLIP` override with a verified clip fails the new assertions — the override exists only for the fail-fast check (rejected clip); README does not document it for other clips.
  - `[low]` `[reject]` Edge: ee-01 could drop to absent on a borderline estimate — the engine is deterministic for a fixed clip and image; ee-01 measures about 0.097 against a potential threshold of about 0.047.
  - `[low]` `[reject]` Edge: chain printed in stored order, not sorted by role — the engine builds the chain cause → mechanism → fault; sorting adds code for an unseen order.
  - `[low]` `[reject]` Edge: blank `guide_step` prints a dangling dash — that clip already fails SM-6 with "a reason has no guide step"; cosmetic.
  - `[low]` `[reject]` Edge: newline in observation/reason text breaks a report line — rule-table texts are single-line; guard adds code for an unseen case.
  - `[medium]` `[patch]` Edge: deleted e2e assertions leave the verified-fault surface untested — grouped with the VG gap (ott-01 models test).
  - `[medium]` `[patch]` Edge: deleted verified assertion in `test_samples_models.py` leaves no verified-sample guard — grouped with the VG gap (ott-01 models test).
  - `[false]` `[reject]` Edge (claim): reviewers may think status parity is still checked — it is, by `test_rules.py:82`.
  - `[low]` `[reject]` Intent: nothing automated ties the saved report to a real run — a one-time run cannot be re-tested by design ("run once"); SHA-256, `cmp` and the run record document it; tune refusal is tested in `test_cli_tune.py`.
  - `[low]` `[reject]` Intent: changes outside the slice (`evaluation.py`, root README) — needed for the AC's "from the report" details and to keep the examiner README true; recorded in Design Notes.
  - `[low]` `[patch]` Intent: SM-4 citation points to assertions now removed — same patch as the Blind row (historical note + commit).
  - `[false]` `[reject]` Intent: SM-6 shows `guide_step` keys, not tip text — the AC asks for `reasons` with `guide_step`, which is what is shown.
  - `[low]` `[patch]` Intent: SM-5 labelled "not testable" — same patch as the Blind row.
  - `[low]` `[reject]` Intent: SM-4 "clear" clip read as the complete one — the labels do not mark a clear clip; the complete one is the only defensible pick and is stated in the summary.
  - `[low]` `[reject]` Intent: demotion conflicts with the Epic 8 expectation that ee-01 is verified — the 8.4 AC itself prescribes updating the sample README and smoke test to the new outcome; the examiner-clip question is a **review** item in `manual-checks.md`.

## Design Notes

- **Why touch code in an eval story.** The AC wants the summary to record SM-4's measurement, chain, key frame, drill and mobility and SM-6's reasons with filming tips "from the report". The report printed only present/absent; re-running clips to get the details would break "run once". So the render is enriched first, committed, and the commit that produced the report is the one recorded.
- **Exact command in Git Bash.** PowerShell 5.1 `>` writes UTF-16; Git Bash keeps the UTF-8 bytes. `MSYS_NO_PATHCONV=1` stops Git Bash from rewriting `/eval-data` into a Windows path.
- **Three faults failing.** PRD §4.4 only names the two-fault case; the AC licenses a `status` edit only there. Demoting all three would leave the MVP with no verified fault and break the examiner path; the conservative reading is no edit plus a documented shortfall marked **review**.
- **D12.** Eval/docs story: no browser check unless the EE demotion branch changes `ee-01`'s outcome; then the UJ-5 smoke test against the rebuilt Compose stack is the browser check (plus one playwright-cli screenshot to `screenshots/8-4/`).

- **Root README after the EE demotion (added during the build).** The spec lists `samples/README.md` and the smoke test for the EE-demotion branch, not the root README, but its examiner section promised a verified early extension with chain, drill and mobility for `ee-01.mp4`. Leaving it would make the examiner instructions false, so the section now describes the real ee-01 outcome and points to `ott-01.mp4` (still verified) for the full fault view; the README guard's required strings stay. Switching the examiner clip itself to `ott-01.mp4` was not done (not licensed by this spec) and is a **review** item.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/engine/test_evaluation.py tests/engine/test_eval_models.py tests/engine/test_cli_eval.py tests/engine/test_cli_tune.py tests/engine/test_labels.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass (before the run).
- `cd backend; uv run ruff check engine/src tests/engine` and `uv run ruff format --check` on the changed files (if ruff is available in the env) -- expected: clean.
- The one run (Boundaries) -- expected: exit code recorded; stdout non-empty and starts with "AIcoach evaluation report: split evaluation".
- `git diff <baseline_revision> -- config/rules.yaml` -- expected: empty, or only allowed `status:` lines.
- `MSYS_NO_PATHCONV=1 docker compose run --rm backend aicoach-engine tune --split evaluation; echo $?` -- expected: non-zero, AD-24 message.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print one).
- Two-fault branch only: full `uv run pytest` green; EE demotion: `npm run test:e2e` green against the rebuilt stack.

## Verification Result

Run 2026-12-08 on `epic-8`.

**Before the run**
- Report detail code (`evaluation.py`: `ClipRow.observation`, `SM4Clip.details`, `SM6Clip.reasons` and their render lines; scoring unchanged) + 4 new tests in `test_evaluation.py` (SM-4 details incl. "no result" and `-`, SM-6 reasons, observation line / none). Focused suite (`test_evaluation`, `test_eval_models`, `test_cli_eval`, `test_cli_tune`, `test_labels`): 149 passed, 3 skipped (EVAL_DATA_DIR not set). Ruff is not installed in the env (`uv run ruff` → program not found), so lint/format was not run; new lines are ≤ 120 chars.
- Commit 1: `44c305f` "Story 8.4: print SM-4 details, SM-6 reasons and observations in the eval report" (also adds this spec). `docker compose build backend` → exit 0, image `sha256:794bb517…`. HEAD at the run `44c305ff0f6128e1c7f9cf63e7b52aa29b100533`, tree clean.

**The one run** (Git Bash command from Boundaries, 15:01:30–15:10:58 +01:00): exit 0, all 18 clips analysed on the first start (no restart), 0 missing, 0 errors. stdout starts with "AIcoach evaluation report: split evaluation". Saved verbatim as `docs/evaluation/eval-evaluation-2026-12-08.txt` (SHA-256 `113e4dc5…ca38`; `cmp` against the committed blob: identical; `.gitattributes` marks `docs/evaluation/eval-*.txt -text` so a CRLF checkout cannot alter it). Run record and summary in `docs/evaluation/`.

**SM figures** (`rules_hash` 78cc8311…, mediapipe, wrist): SM-1 early extension 1 of 3 fail, loss of posture 0 of 3 fail, over the top 3 of 3 pass; SM-2 2 of 3 pass; SM-3 3 of 4 fail (under plane → over the top verified; both sway clips carry a low, unverified `trail_hip_sway` observation); SM-4 1 of 3 complete (IMG_3360: verified low, 10% of body height, Restricted hip rotation → Hips move toward the ball → Early extension, address/top/impact, Wall drill, 90/90 hip rotation); SM-5 counts only (high 0 of 0, medium 3 of 5, low 1 of 1); SM-6 2 of 2 pass; events 9 of 16.

**Fallback branch: two faults failed → FR-9 demotion.** `config/rules.yaml` L26 and L56 `status: active` → `status: possible_only`; `git diff 7242353 -- config/rules.yaml` shows only those two lines. `rules_hash` before `78cc83117e70b0e80cc39c4475ce8a36e8026520ed8f364e22a3281c84ecb70b`, after `5c35c43ea7e48d05b7a18868877d67a67dbee8265b1ece738e805cd6e65f28cb` (loader and `sha256sum` agree). Reported SM figures are those of the run before the edit.
- Tests that encoded the old status: `test_rules.py::test_fault_statuses_directions_units` (expected statuses now `possible_only, possible_only, active, reserve`), `test_rules.py::test_pinned_fixture_holds_the_patent_starting_values` (also pops `status` when comparing the pinned fixture with the committed file), `test_rules.py::test_committed_thresholds_are_consistent` (half-value invariant now checked for `active` and `possible_only`, so it still covers the same three faults), `test_samples_models.py` (renamed `test_ee_sample_is_a_possible_early_extension`: `no_fault`, early extension `possible`). With the pose model copied from the backend image (`MODELS_DIR=D:/tmp-aicoach/models`), `pytest -m models`: 3 passed, 18 skipped (EVAL_DATA_DIR).
- First full `uv run pytest` after the edit (before the test updates): 2 failed (the two `test_rules.py` status tests above), 1900 passed, 53 skipped.
- Full `uv run pytest --basetemp=D:/tmp-aicoach/pytest` after the test updates and README changes: **1902 passed, 53 skipped, exit 0** (20 min).
- ee-01 outcome: `uv run aicoach-engine analyse ../samples/ee-01.mp4` cannot run on the host (no pose model in `backend/models`), so it ran in the backend container (`docker compose run --rm backend aicoach-engine analyse /app/samples/ee-01.mp4`, new rules mounted): `main_finding no_fault`, early extension possible (low), loss of posture possible (medium), over the top absent. `ott-01.mp4` (same check on the rebuilt stack): over the top verified (medium) with 3-link chain, drill and mobility.
- `samples/README.md`: intro, the rule-table sentence, the `ee-01` row (`no_fault` (early extension possible, low band)) and a note on the demotion. No other sample row changes (`lop-01` was already possible; the rest have no verified early extension / loss of posture as main finding).
- `frontend/e2e/uj5-smoke.spec.ts`: asserts "No verified fault found", no "Verified fault", "Checked: … early extension (possible)", the confidence band text, a key frame alt text with its time, "Read my full explanation", "In your swing library", "Mock mode", chat as before; the verified-fault, "Early extension", "Likely cause", drill, mobility and notice assertions are removed (they no longer render for ee-01). `npx tsc --noEmit` and `npx eslint e2e`: clean.
- Root `README.md` (not in the spec's file list; changed so the examiner section stays true): "You then see" now describes the ee-01 outcome and points to `samples/ott-01.mp4` for the verified fault with chain, drill, mobility and notice; the test section's description of the smoke test follows. `tests/test_readme.py` + `tests/test_repo_hygiene.py`: 48 passed.
- D12 browser check on the rebuilt stack: fresh clone of `c11be11` in `D:/tmp-aicoach/clean-8-4`, `cp .env.example .env`, `docker compose -p aicoach-83 up --build -d` (`mock_mode: true`). `playwright-cli -s=8-4` (1344×900) signed up `d12-8-4-*`, sent `samples/ee-01.mp4`: "5 of 5", "No verified fault found", "Checked: early extension (possible) · loss of posture (possible) · over the top", key frames, `confidence: low`, "Mock mode". Screenshot: [ee-01-possible-only-desktop.png](screenshots/8-4/ee-01-possible-only-desktop.png). Console: only the expected 401 from `/api/me` before sign-in. Account deleted afterwards (204; `select count(*) from users` → 0).
- `npm run test:e2e` against that stack: chat on → 1 passed (19.3 s); `FEATURE_CHAT=false` appended to the clone's `.env`, `up -d` → 1 passed (26.1 s).

**After the run**
- `MSYS_NO_PATHCONV=1 docker compose run --rm backend aicoach-engine tune --split evaluation` → exit 2, "Tuning tools never read the evaluation split (AD-24)".
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` → no match.
- Cleanup: `docker compose stop` (dev project, after the run and the tune check), `docker compose -p aicoach-83 stop`, playwright session closed, `D:/tmp-aicoach` deleted. Nothing deleted in Docker.
- **Review** items in `manual-checks.md`: the demotion itself, and whether the examiner path should switch to `ott-01.mp4` now that `ee-01.mp4` no longer gives a verified fault (the Epic 8 AC "ee-01 analyses as early extension, verified" no longer holds; the spec only licensed updating the assertions to the new outcome).

## Auto Run Result

Status: done

**Summary.** The eval text report now prints SM-4 details, SM-6 reasons and per-clip observations (scoring unchanged). The held-back evaluation split was run once (18 clips, exit 0) at commit `44c305ff0f6128e1c7f9cf63e7b52aa29b100533`; report, run record and summary are in `docs/evaluation/`. SM-1: early extension 1 of 3 (fail), loss of posture 0 of 3 (fail), over the top 3 of 3 (pass); SM-2 2 of 3 pass; SM-3 3 of 4 fail; SM-4 1 of 3 complete (pass); SM-5 counts only; SM-6 2 of 2 pass. Two faults failed, so the FR-9 fallback set both to `possible_only` (rules_hash 78cc8311… → 5c35c43e…); ee-01 now gives "No verified fault found" with early extension possible, and the sample README, root README and smoke test follow that outcome.

**Files changed.**
- `backend/engine/src/aicoach_engine/evaluation.py` — report detail fields and render lines.
- `backend/tests/engine/test_evaluation.py` — 4 tests for the new report lines.
- `backend/tests/engine/test_rules.py` — expected statuses after FR-9; pinned-fixture comparison ignores status.
- `backend/tests/engine/test_samples_models.py` — ee-01 now possible; new ott-01 verified test.
- `config/rules.yaml` — `status: possible_only` for early extension and loss of posture (2 lines).
- `docs/evaluation/eval-evaluation-2026-12-08.txt` / `.run.md` / `summary-sm1-sm6.md` — verbatim report, run record, summary.
- `.gitattributes` — keep the verbatim report byte-exact.
- `samples/README.md`, `README.md`, `frontend/e2e/uj5-smoke.spec.ts` — follow the ee-01 demotion.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` — 2 review items + cleanup line.
- `docs/_bmad-output/implementation-artifacts/screenshots/8-4/ee-01-possible-only-desktop.png` — D12 evidence.

**Review.** 33 findings: 0 high, 4 medium, 22 low, 7 false. Patched: 1 medium entry (ott-01 verified models test; 4 medium rows grouped) and the low rows for the summary's SM-4 historical note + commit, the SM-5 label and the smoke-test title. Deferred: 1 (models-gated sample tests skipped by plain pytest). All other findings rejected with reasons in the triage log.

**Follow-up review:** false (one medium entry patched, no high).

**Verification.** Focused engine/readme tests 268 passed, 3 skipped; full backend suite 1902 passed, 53 skipped (before the review patches, which touch only a models-gated test, the summary and a test title); `pytest -m models tests/engine/test_samples_models.py` 2 passed; `tsc --noEmit` and `eslint e2e` clean; `tune --split evaluation` refused (exit 2); no API key pattern in the tree; D12: playwright-cli check of ee-01 on the rebuilt stack plus `npm run test:e2e` passed with chat on and chat off.

**Residual risks.** Over the top is the only fault the app can verify; SM-3 shows it also fires on an under-plane swing and on the long clean clip. Whether the examiner path should use `ott-01.mp4` is a review item for the author. Ruff was not run (not installed).

**Manual checks pending.** See `manual-checks.md`: review the FR-9 demotion; decide the examiner clip (ee-01 vs ott-01); remove the `aicoach-83` compose project when no longer needed.
