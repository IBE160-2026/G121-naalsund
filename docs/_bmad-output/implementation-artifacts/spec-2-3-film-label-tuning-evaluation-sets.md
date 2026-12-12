---
title: 'Story 2.3: Film and label the tuning and evaluation sets'
type: 'feature'
created: '2026-11-30'
status: 'done'
baseline_revision: '6241c1f5e79eda3f2824360997c09f9709fe74b5'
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

**Problem:** The clips are filmed, split (`EVAL_DATA_DIR/fordeling.md`) and labelled (`eval/labels.yaml`, author-reviewed 2026-11-30), but nothing checks the labels file. A broken schema, a clip in both splits, a typo in a fault key, a missing count or a clip that is not on disk would only surface in Story 2.11/2.12, after tuning has started.

**Approach:** Per decision D5, add only what is missing: `backend/tests/engine/test_labels.py`, which validates the committed `eval/labels.yaml` against every testable AC of Story 2.3 (schema, uniqueness, disjoint splits, minimum counts, rule-table keys via `load_rules`, `address < top < impact`, no clips in Git) and, when `EVAL_DATA_DIR` is set, that every clip exists and that the labels follow `fordeling.md`. Manual-only ACs (filming conditions, the off-laptop backup) go to `manual-checks.md`.

## Boundaries & Constraints

**Always:**
- `eval/labels.yaml` is read with `yaml.safe_load` and validated by a strict Pydantic model defined in the test module (`extra="forbid"`, `StrictInt` frame indices `>= 0`): top level exactly `{clips: [...]}`; each entry `clip_file` (non-empty, forward slashes, ends in `.mov`/`.mp4` case-insensitive), `split: Literal["tuning","evaluation"]`, `faults: list[str]` (snake_case strings, no duplicates), optional `events: {address, top, impact}`, optional `expect: Literal["rejection"]`. `events` is required unless `expect == "rejection"`.
- Rule-table keys come from `load_rules(REPO_ROOT / "config/rules.yaml").faults`. Any fault key that is not a rule-table key must be in an explicit `OUTSIDE_RULE_TABLE` set in the test (`short_backswing`, `under_plane`, `reverse_pivot`), so a misspelt rule-table key fails.
- Split follows the folder: `clip_file` starts with `tuning/` iff `split: tuning`, with `evaluering/` iff `split: evaluation`; nothing under `ekstra/` or `_originaler/`.
- `EVAL_DATA_DIR` is read from the process environment only (never from `.env`), and only with `os.path`/`pathlib` existence checks and a text read of `fordeling.md`. Without it, those tests are skipped with a clear reason.
- `EVAL_DATA_DIR` and `eval/labels.yaml` are read-only (D5).

**Never:**
- No re-labelling, re-splitting, moving or decoding of clips; no edits to `eval/labels.yaml` values (D5). No reading of evaluation clip contents (fordeling.md: evaluation is untouched until Story 8.4).
- No engine code, no CLI, no `eval` harness (Story 2.11).
- No `.env` reads, prints or writes.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Committed file | `eval/labels.yaml` as committed | all tests pass; `EVAL_DATA_DIR` tests skip when unset | No error expected |
| Bad schema | extra key, missing `events` on a non-rejection clip, `split: test`, `address: "5"` | the validation helper raises `ValidationError` | test asserts the failure |
| Duplicate / overlap | same `clip_file` twice, or once per split | uniqueness check fails | test asserts the failure |
| Event order | `address >= top` or `top >= impact` | order check fails | test asserts the failure |
| Unknown key | `faults: [early_extention]` | key check fails | test asserts the failure |
| Too few | evaluation with 2 `over_the_top` clips | count check fails naming the bucket | test asserts the failure |
| Clip missing | `EVAL_DATA_DIR` set, file absent | existence check fails listing missing files | skipped when unset |

</intent-contract>

## Code Map

- `eval/labels.yaml` -- 27 entries (9 tuning, 18 evaluation); header comment holds the backup note (`# Backup: ...`). Read-only.
- `D:\IBE160 Prog m KI\AIcoach-eval-data\fordeling.md` (= `EVAL_DATA_DIR`) -- markdown tables `| Sett | Serie | Fil | Opprinnelig navn |`; `Sett` is `tuning|evaluering|ekstra`, `Fil` in backticks, possibly with a subfolder (`pro-referanse/pro-referanse.MP4`). Label path = `<Sett>/<Serie>/<Fil>` for tuning/evaluering rows. Three tables (main + two addenda).
- `backend/tests/engine/test_rules.py` -- pattern to reuse: `REPO_ROOT = Path(__file__).parents[3]`, `load_rules(RULES_PATH)` module fixture, `yaml.safe_load`.
- `backend/engine/aicoach_engine/__init__.py` -- exports `load_rules`, `RuleTable` (`.faults` is an ordered mapping: `early_extension`, `loss_of_posture`, `over_the_top`, `sway`).
- `backend/pyproject.toml` -- pytest `testpaths = ["tests"]`; run from `backend/`.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- append Story 2.3 lines under `## Pending`.

## Tasks & Acceptance

**Execution:**
- `backend/tests/engine/test_labels.py` -- add: the strict models and a `parse_labels(data) -> Labels` helper; pure check helpers (`duplicate_clips`, `bad_event_order`, `unknown_fault_keys`, `count_shortfalls`, `split_folder_mismatches`) that return lists of problems; tests running them on the committed file (each asserts an empty list) and negative tests feeding small in-memory label sets that each make one helper report the expected problem; the git test (`git ls-files` in the repo, none ending `.mp4`/`.mov` case-insensitive; skip if git is unavailable or the folder is not a work tree); the header test (a leading comment line starting `# Backup:`); the `EVAL_DATA_DIR` tests (every `clip_file` exists; set of tuning/evaluering paths in `fordeling.md` equals the set of `clip_file`s with matching split; no `ekstra` path in the labels) -- covers every testable AC.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- add Story 2.3 lines (filming conditions; off-laptop backup of `EVAL_DATA_DIR`) -- D2.

**Acceptance Criteria:**
- Given the committed `eval/labels.yaml`, when `uv run pytest tests/engine/test_labels.py` runs in `backend/` without `EVAL_DATA_DIR`, then all checks pass and only the `EVAL_DATA_DIR` tests are skipped.
- Given `EVAL_DATA_DIR` set to the eval data folder, when the same command runs, then the existence and `fordeling.md` checks also pass.
- Given the evaluation split, when counted, then it has >= 3 clips for each of `early_extension`, `loss_of_posture`, `over_the_top`; >= 3 clean (`faults: []`, no `expect`); >= 2 whose first fault is outside the rule table; >= 2 `sway`; >= 1 `expect: rejection` clip under `evaluering/face-on/` and >= 1 under `evaluering/utenfor-bildet/`.
- Given the tuning split, when counted, then it has >= 2 clips for each rule-table fault including `sway` and >= 1 clean clip, and shares no `clip_file` with evaluation.
- Given the whole backend test suite, when `uv run pytest` runs in `backend/`, then it stays green.

## Spec Change Log

## Review Triage Log

### 2026-11-30 — Review pass
- verdicts: 30 findings — high 0, medium 3, low 16, false 11, maybe-false 0
- findings:
  - `[low]` `patch` (blind) Rejection clips not tied to folders; a rejection clip may carry faults — schema now refuses `expect: rejection` with non-empty `faults` (new `rejection-with-faults` case); reverse folder check rejected as rarely met and adds branches.
  - `[low]` `reject` (blind) "First fault" relies on list order — documented convention (Design Notes); committed data passes either way; guarding order adds a new schema rule.
  - `[medium]` `patch` (blind) `test_too_few_is_reported_by_bucket` depends on committed data — replaced by a synthetic `_minimal_set` and a test per bucket dropping one clip.
  - `[low]` `patch` (blind) rejection/sway count test proves less than its name — rewritten on the synthetic minimal set so only the clean and outside buckets fall short.
  - `[medium]` `patch` (blind) `# Backup:` test passes on a placeholder / stale header — header test now needs a date; `eval/labels.yaml` comment updated to the 2026-11-30 off-laptop copy recorded in the author log (comment only, no label values).
  - `[low]` `reject` (blind) Event frames not checked against clip length — needs decoding (evaluation clips reserved for 8.4); Story 2.11's eval run will surface out-of-range frames.
  - `[low]` `reject` (blind) Schema lives in a test module — Story 2.11 owns the eval loader; moving it now adds public surface.
  - `[low]` `patch` (blind) Hard-coded fault keys not checked against rule table — `VERIFIED_FAULTS` constant plus `test_counted_fault_keys_are_rule_keys`.
  - `[low]` `reject` (blind) Missing `fordeling.md` gives a raw `FileNotFoundError` — the test still fails loudly with the path; cosmetic.
  - `[low]` `patch` (blind) Parser drops unexpected rows silently — `test_labels_follow_fordeling` now asserts rows were parsed for tuning, evaluering and ekstra.
  - `[low]` `reject` (blind) Manual filming check has no record place — `manual-checks.md` is the D2 record; adding a field needs the author.
  - `[low]` `patch` (intent) Backup AC vs header — same root cause as the backup row above.
  - `[false]` `reject` (intent) Address definition of committed labels — labels are author-reviewed and D5 forbids re-labelling; header documents the `address: 0` convention.
  - `[false]` `reject` (intent) "Main fault outside the three" narrower — deliberate conservative reading (Design Notes); AC is met.
  - `[false]` `reject` (intent) Closed free-key list — intended typo guard per spec; AC's free keys are present.
  - `[false]` `reject` (intent) `fordeling.md` check only with env — clips and `fordeling.md` live outside Git by design (AC: "with EVAL_DATA_DIR set").
  - `[false]` `reject` (intent) Git check broader / env-dependent — broader is a superset of the AC; reviewers confirmed it runs in the work tree.
  - `[false]` `reject` (intent) Extras beyond AC — descriptive, no defect.
  - `[false]` `reject` (intent) Timing ACs untested — dates are historical facts recorded in the header; not code-testable.
  - `[false]` `reject` (intent) Diff implements code-slice reading — descriptive; D5 states the data work is done.
  - `[medium]` `patch` (verification-gap) Eval sway/early_extension/loss_of_posture minimums can be weakened silently — every bucket now has its own one-too-few test with the exact threshold.
  - `[low]` `patch` (verification-gap) Pending backup check out of date vs author log — `manual-checks.md` line reworded to a confirmation; header updated (same root cause as backup row).
  - `[low]` `patch` (edge) Duplicate YAML keys silently kept — test-local unique-key SafeLoader (`load_yaml`) and `test_duplicate_yaml_key_is_refused`.
  - `[low]` `patch` (edge) `..`/absolute/empty segments in `clip_file` — validator refuses them (three new schema cases).
  - `[low]` `patch` (edge) Duplicates differing only in case — `duplicate_clips` compares lower-cased paths; new test.
  - `[low]` `patch` (edge) Rejection clip constraints — same root cause as first blind row.
  - `[false]` `reject` (edge) UTF-8 BOM breaks header test — the file has no BOM and is ASCII; a BOM would fail loudly, not pass silently.
  - `[false]` `reject` (edge) Missing `fordeling.md` raw error — same as blind row; fails loudly (cosmetic, counted false for edge as no wrong pass).
  - `[low]` `patch` (edge) `Sett` formatting drops ekstra rows silently — covered by the non-empty rows assertion.
  - `[false]` `reject` (edge) `Fil` cell with set prefix — not the format of `fordeling.md`; would fail loudly as a mismatch, not pass.

## Design Notes

- Face-on and out-of-frame clips are told apart by their series folder (`face-on`, `utenfor-bildet`), which is the split record in `fordeling.md`; the AR-33 schema has no reason field and D5 forbids re-labelling.
- "Main fault outside the three" is read conservatively as a first fault outside the rule table (sway clips do not count), which the committed file meets with `short_backswing` and `under_plane`.
- Filming conditions (fps, DTL, distance, one person) cannot be checked without decoding evaluation clips, which fordeling.md reserves for Story 8.4; the tuning clips read 120 fps in the 2.1 spike. Recorded as a manual check.
- Backup: the header records the author's 2026-11-29 decision (originals stay on the iPhone). The trimmed clips and `fordeling.md` exist only in `EVAL_DATA_DIR`, so a manual check asks the author to copy the folder off the laptop and update the comment.
- Engine/test-only story: no browser check (D12).
- Review update: the author log (`.logs/christian-naalsund/issues.md`) records the off-laptop backup as done on 2026-11-30 ("copied to another disk"), so only the `# Backup:` comment line in `eval/labels.yaml` was updated; no label value changed.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/engine/test_labels.py -v` -- expected: pass, `EVAL_DATA_DIR` tests skipped.
- `cd backend && EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest tests/engine/test_labels.py -v` -- expected: all pass, none skipped (git test may skip only if git is missing).
- `cd backend && uv run pytest` -- expected: green.
- `uv run ruff check backend/tests/engine/test_labels.py` (if ruff is configured) -- expected: clean.

## Auto Run Result

Status: done

**Summary:** Added `backend/tests/engine/test_labels.py`, which validates the already committed, author-reviewed `eval/labels.yaml` against Story 2.3: strict schema (duplicate YAML keys refused), unique clip paths (case-insensitive) and disjoint splits, split-to-folder match, no `ekstra/` clips, minimum counts per split and bucket, fault keys via `load_rules` plus a closed list of outside keys, `address < top < impact`, a dated `# Backup:` header line, no video in Git, and (with `EVAL_DATA_DIR` set) clip existence and agreement with `fordeling.md`. No clip was opened, moved or re-labelled (D5).

**Files changed:**
- `backend/tests/engine/test_labels.py` -- new: label schema, checks and 65 tests (2 need `EVAL_DATA_DIR`).
- `eval/labels.yaml` -- `# Backup:` comment updated to the 2026-11-30 off-laptop copy (comment only).
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- two Story 2.3 lines (filming conditions; confirm the backup disk).
- this spec.

**Review:** 30 findings; patched 3 medium + 13 low rows (11 distinct fixes, applied by the orchestrator), 0 deferred, 14 rejected (3 low, 11 false) with reasons in the triage log. Follow-up review recommended: no (no high patched; the medium patches are test-strength fixes verified by the new per-bucket tests).

**Verification:**
- `uv run pytest tests/engine/test_labels.py` (backend): 63 passed, 2 skipped (`EVAL_DATA_DIR` unset).
- Same with `EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data"`: 65 passed.
- `uv run pytest` (backend): 121 passed, 3 skipped.
- Ruff is not configured in the repo; an ad-hoc default run only flags an unused `noqa: S506` that mirrors `aicoach_engine/rules.py`.
- Browser check: not applicable (test/data story, D12).

**Manual checks pending (D2):** filming conditions of the labelled clips; confirm the backup disk is off the laptop and complete (see `manual-checks.md`).

**Residual risks:** "main fault" is the first listed fault (convention); frame indices are not checked against clip length until Story 2.11 runs eval.
