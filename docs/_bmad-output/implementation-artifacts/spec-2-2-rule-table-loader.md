---
title: 'Story 2.2: Define the rule table in rules.yaml with one loader'
type: 'feature'
created: '2026-11-30'
status: 'done'
baseline_revision: '7d3c2a8acdaf56db9235a892b58943dbc2f66048'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Every threshold, fault mapping, guide step, rejection reason and piece of coaching copy must live in one validated `config/rules.yaml`, but there is no file and no loader yet. Without them, later stories would hard-code thresholds and copy, and a broken file could produce wrong verdicts instead of stopping the engine.

**Approach:** Write `config/rules.yaml` with the six sections from epics.md Story 2.2 (the story's ACs are the source of every value and text), and add `aicoach_engine.load_rules(path) -> RuleTable` in `rules.py`: strict Pydantic models (`extra="forbid"` at every level), cross-section validators, a `rules_hash` (SHA-256 of the file bytes), and one `RulesError` that names the file and the key path. Pytests in `backend/tests/engine/` prove every AC.

## Boundaries & Constraints

**Always:**
- `load_rules` is the only code that opens or YAML-parses `rules.yaml`; it uses `yaml.safe_load`. Every model sets `model_config = ConfigDict(extra="forbid")` (a shared base class is fine). Any failure (missing file, bad YAML, schema or cross-check error) raises `RulesError` whose message contains the file path and the dotted key path (e.g. `faults.sway.drill.dosee`).
- Top-level keys are exactly `faults`, `observations`, `confidence`, `coach`, `guide_steps`, `reasons` (missing or extra → `RulesError`).
- `faults` is a mapping kept in file order; the file lists `early_extension`, `loss_of_posture`, `over_the_top` (`status: active`) then `sway` (`status: reserve`). `status` is a `Literal["active","possible_only","reserve"]`; `direction` is `Literal["above","below"]`; `key_frames` is a non-empty list of `Literal["address","top","impact"]`. Measurement keys: `hip_toward_ball`, `posture_angle_change`, `hand_path_over_top`, `trail_hip_sway`, each with a `unit` (`body_height_ratio` or `degrees`). `drill`/`mobility` have `name`, `dose` and `instructions` of 2–3 non-empty lines.
- Thresholds per the AC: early extension 0.044 / 0.087 (above), loss of posture 5 / 10 (above, degrees), over the top 0.022 / 0.044 (above), sway 0 / -3 (below, degrees). A YAML comment names addendum §B (2026 Acushnet patent) and the `in × 2.54 / 175` conversion. Validator: for `above`, `potential < fault`; for `below`, `potential > fault`.
- `observations` initially holds only sway's measurement (`trail_hip_sway`) with `threshold: -3`, `direction: below` and the AC template. An observation whose measurement key belongs to a fault with status `active` or `possible_only` raises `RulesError`.
- `confidence`: `reject_below: 30`, `high_min: 120`, `caps: {over_the_top: medium}` (cap keys must be fault keys, values a band), and high/medium cut-offs for `visibility`, `margin`, `clarity` (each `high > medium`, both in 0–1).
- `coach` holds every text listed in the AC verbatim, plus feel cues per fault (early extension's verbatim from the AC). Band phrases are keyed `high|medium|low`. Refusals are keyed `not_measured`, `other_swings`, `pain`, `competition`, `off_topic`, `outside_rule_table`. Mock answers are keyed by the four suggested prompts.
- `guide_steps` is exactly the ordered list `view`, `position`, `distance`, `frame-rate`, `framing`, `one-swing-light`. `reasons` holds all 11 codes from the AC table, each `{guide_step, label, detail}` (non-empty); a `guide_step` not in `guide_steps` raises `RulesError`.
- Templates may use only the placeholders the schema allows (one `ALLOWED_PLACEHOLDERS` map in `rules.py`, checked with `string.Formatter().parse` at load). Unknown placeholder → `RulesError`.
- English only (NFR-6). `rules_hash` is a lowercase hex SHA-256 of the raw bytes.

**Never:**
- No other engine module reads the file; no thresholds or copy in Python beyond the placeholder whitelist and the fixed slug/key literals.
- No grounding check (Epic 4), no engine pipeline, no CLI, no `AnalysisResult` (Story 2.4).
- Do not touch `docs/prd/`, the UX folder, `.env`, `EVAL_DATA_DIR`, `eval/labels.yaml`, or `sprint-status.yaml`.
- No new runtime dependency (pydantic and pyyaml are already engine deps).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path | committed `config/rules.yaml` | `RuleTable` with 4 faults in order, 6 guide steps, 11 reasons, `rules_hash` 64 hex chars | none |
| Misspelt nested key | copy with `faults.sway.drill.dose` renamed `dosee` | refused | `RulesError` naming the file and `faults.sway.drill.dosee` |
| Unknown top-level section / missing section | add `extras:` / remove `coach:` | refused | `RulesError` with the section name |
| Bad status | `status: retired` | refused | `RulesError` with `faults.<key>.status` |
| Observation on active fault | sway `active`, still in `observations` | refused | `RulesError` naming the observation |
| Status swap | `over_the_top: reserve`, `sway: active`, sway removed from observations | loads | none |
| Unknown guide step | a reason with `guide_step: lighting` | refused | `RulesError` naming the reason |
| Unknown placeholder | `{player_name}` in a template | refused | `RulesError` naming the template path |
| Threshold order | `above` fault with potential ≥ fault | refused | `RulesError` |
| Missing file / invalid YAML | wrong path / broken YAML | refused | `RulesError` naming the file |
| One byte changed | file with an added space | `rules_hash` differs | none |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/__init__.py` -- package root (src layout, not `backend/engine/aicoach_engine`); re-export `load_rules`, `RuleTable`, `RulesError`; keep the AD-1 docstring.
- `backend/engine/src/aicoach_engine/rules.py` -- new: models, `ALLOWED_PLACEHOLDERS`, `RulesError`, `load_rules`.
- `config/rules.yaml` -- new (only `config/.gitkeep` exists; delete `.gitkeep`). `.env.example` already has `RULES_PATH=config/rules.yaml`.
- `backend/engine/pyproject.toml` -- deps already include `pydantic>=2.14.4`, `pyyaml>=6.0.4`; no change.
- `backend/pyproject.toml` -- pytest `testpaths = ["tests"]`, run from `backend/`; `backend/tests/conftest.py` imports `app` (fine for engine tests under `backend/tests/engine/`).
- `backend/tests/test_engine_isolation.py` -- existing AD-1 isolation test; must stay green (rules.py may import only stdlib, pydantic, yaml).
- `backend/tests/engine/` -- new folder (`__init__.py`, `test_rules.py`); tests locate the repo root via `Path(__file__).parents[3]`.
- Planning sources (read-only): epics.md Story 2.2 (line ~878, all values and copy), `ux-designs/ux-AIcoach-2026-11-11/EXPERIENCE.md` → AI Coach Chat (refusal texts), PRD §4.4 (drills/mobility table).

## Tasks & Acceptance

**Execution:**
- `config/rules.yaml` -- write all six sections per the AC and the Design Notes copy; comments name the threshold source and conversion -- single source of rules and copy.
- `backend/engine/src/aicoach_engine/rules.py` -- implement models, validators, placeholder check, error translation (Pydantic `ValidationError.errors()[*]["loc"]` → dotted path), `load_rules`, `rules_hash` -- the one loader (AD-11).
- `backend/engine/src/aicoach_engine/__init__.py` -- export the API.
- `backend/tests/engine/__init__.py`, `backend/tests/engine/test_rules.py` -- cover every matrix row and every AC below; mutate copies in `tmp_path` (load YAML into a dict with `yaml.safe_load`, mutate, `yaml.safe_dump` — test helpers may parse a copy, the "no other module" check is about `aicoach_engine`).
- `config/.gitkeep` -- delete.

**Acceptance Criteria:**
- Given the committed file, when loaded, then fault keys in order are `early_extension, loss_of_posture, over_the_top, sway` with statuses active×3 / reserve, and the thresholds, direction and units equal the values in Always.
- Given each fault, then `label`, `measurement {key,label,unit}`, `key_frames`, `cause`, `mechanism`, `feel_cue`, `drill` and `mobility` (names per PRD §4.4, 2–3 instruction lines, doses "3 × 10" wall drill, "2 × 8" 90/90) are present and non-empty.
- Given the `coach` section, then a test asserts every text listed in the Story 2.2 coach AC is present verbatim and non-empty, word limits are 150/80, and the blocklist contains the three phrases.
- Given every module file in `aicoach_engine` except `rules.py`, when its source is scanned, then none contains `rules.yaml`, `yaml.`, `import yaml` or `safe_load`.
- Given every model class in `rules.py`, then `model_config["extra"] == "forbid"`.
- Given the `faults` and `observations` mutations in the matrix, then the swap test proves configuration-only swapping (FR-9).

## Spec Change Log

## Review Triage Log

### 2026-11-30 — Review pass
- verdicts: 28 findings — high 0, medium 4, low 19, false 5, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) Duplicate YAML keys load silently (`safe_load` keeps the last value) — fixed: `_UniqueKeyLoader` (SafeLoader subclass) raises `RulesError` naming the key and line; test `test_duplicate_yaml_key_is_refused`.
  - `[medium]` `[patch]` (blind) `rules_hash` depends on line endings (core.autocrlf=true, no .gitattributes) — fixed: `.gitattributes` with `config/rules.yaml text eol=lf`; file verified LF.
  - `[low]` `[reject]` (blind) Required placeholders are not enforced — a missing placeholder gives worse copy, not a wrong verdict; the fix adds a second map and check; templates are run through the grounding check in Epic 4.
  - `[low]` `[reject]` (blind) A status swap leaves copy that names "three rules" — "None of my three rules fired…" is AC-verbatim copy, and the swap is not planned (D6); making copy dynamic adds placeholders beyond the AC.
  - `[low]` `[reject]` (blind) fps limits repeated in copy (`fps_below_30`, `low_fps` detail) — the code name is AC-mandated; tuning `high_min` is not expected; a placeholder adds surface.
  - `[low]` `[reject]` (blind) Observation threshold/direction not checked against the owning reserve fault — the AC gives the observation "its own threshold"; adding a cross-check adds complexity for a case not met in use.
  - `[low]` `[reject]` (blind) No per-unit range check on thresholds — adds bounds logic; values are tuned by the author on the tuning set and verified by eval (2.11).
  - `[low]` `[reject]` (blind) `reasons` has no kind field to tell rejections from film-better hints — the AC fixes the shape `{guide_step, label, detail}`; which codes reject is engine logic (2.7).
  - `[low]` `[reject]` (blind) Word limits not checked against mock answers/refusals — the AC places running texts through checks in Epic 4 (AR-27); current texts are well under 80 words.
  - `[false]` `[reject]` (blind) Single-loader guard scans only the engine package — the AC says "no other module in `aicoach_engine`", which the test covers exactly.
  - `[low]` `[reject]` (blind) `test_bad_values_are_refused` should be parametrised; magic `>= 15` — cosmetic developer convenience; each assertion message names the path.
  - `[low]` `[reject]` (blind) Unused guide steps and caps on reserve faults not checked — `position`/`distance` are guide steps without reasons by design (Epic 3); a cap on a reserve fault is harmless.
  - `[false]` `[reject]` (blind) `.gitkeep` → `__init__.py` rename hides intent — git rename detection between two empty files; no effect on content or history semantics.
  - `[medium]` `[patch]` (edge) Duplicate keys at rules.py safe_load — grouped with the blind duplicate-key finding; same fix.
  - `[low]` `[reject]` (edge) Nested fields in a format spec (`{fps:{width}}`) are not checked — not met in everyday editing; fix adds recursion.
  - `[low]` `[reject]` (edge) Invalid conversion/format spec (`{fps!x}`) accepted — not met in everyday editing; fix adds checks.
  - `[low]` `[reject]` (edge) All faults reserve gives "no fault" with nothing checked — a deliberate config edit nobody plans; adds a rule outside the AC.
  - `[low]` `[reject]` (edge) Observation direction can disagree with the owning fault — same as the blind finding above.
  - `[low]` `[reject]` (edge) Blank fault key accepted — YAML empty keys are not met in practice; key paths still name the file.
  - `[low]` `[reject]` (edge) Frozen models still hold mutable dicts/lists — callers in this repo never mutate the table; wrapping adds complexity.
  - `[low]` `[reject]` (edge) Mapping keys (mock-answer prompts) are not placeholder-checked — prompt keys are display strings, never formatted.
  - `[medium]` `[patch]` (edge, claim) "A broken file stops the engine" fails for a duplicated threshold block — grouped with the duplicate-key fix.
  - `[low]` `[patch]` (verification-gap) Four `_cross_check` refusals untested (shared measurement key, repeated key_frames, high_min < reject_below, repeated guide_steps) — added parametrised `test_cross_checks` asserting exact `key_path`.
  - `[low]` `[patch]` (verification-gap) Below-direction equality boundary not pinned — `test_below_threshold_order` parametrised over -5 and -3.
  - `[low]` `[reject]` (verification-gap, other) Refusal tests match key path as a substring that may sit in the "also" tail — no current case does; the key cases assert `err.key_path` exactly.
  - `[false]` `[reject]` (intent) Nothing calls `load_rules` at runtime, so "stops the engine" is only proven at the loader — the story's Slice is the loader; the app startup load is Epic 3 and the engine call is Story 2.4.
  - `[false]` `[reject]` (intent) Measurement keys, reason codes and placeholders are closed sets in Python — the AC calls the list closed (FR-13) and says templates use "only the placeholders the schema allows".
  - `[false]` `[reject]` (intent) Schema additions (`measurement.unit`, `confidence.caps`, `coach.ui_copy` grouping, src-layout path) — consistent with the AC and the existing package layout; descriptive only.

## Design Notes

- **Placeholders** (`ALLOWED_PLACEHOLDERS`, keyed by template path): `coach.fps_warning` and `reasons.fps_below_30.label` → `{fps}`; `coach.templates.verified_fault` → `{fault_label}`, `{cause}`, `{mechanism}`, `{display}`, `{band_phrase}`, `{drill_name}`, `{mobility_name}`, `{evidence_id}`; `coach.templates.no_fault` → `{checked_faults}`; everything else → none (literal braces are not used). Mock answers may use `{drill_name}`, `{evidence_id}` (they are filled from `CoachFacts` in Epic 4).
- **Copy written here** (accepted under D1 as the AC's "[ASSUMPTION] the author writes …" and the "—" rows; conservative, plain, first person, no blocklist words): the three other feel cues, all drill/mobility instructions, the two explanation templates, the four mock answers, and labels/details for the "—" reason rows (e.g. `body_out_of_frame`: "Body out of frame" · "I need to see you from head to feet."; `no_swing`: "No swing found" · "I couldn't find a full swing in this clip."). Refusals use EXPERIENCE.md wording: not_measured "I didn't measure that in this clip, so I can't tell you. Ask a coach.", other_swings "I can only see this swing. Your other swings are in your swing library.", pain = the medical notice, competition "AIcoach is a practice tool, not for use during a round.", off_topic "I can only talk about this swing."
- Error path format example: `RulesError: config/rules.yaml: faults.sway.drill.dosee: Extra inputs are not permitted`.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/engine -q` -- expected: all pass
- `cd backend && uv run pytest -q` -- expected: whole suite passes (pg tests skipped)
- `cd backend && uv run python -c "from aicoach_engine import load_rules; t=load_rules('../config/rules.yaml'); print(list(t.faults), t.rules_hash)"` -- expected: four keys in order and a 64-char hash
- Browser check (D12): skipped — pure engine/config story, nothing a user sees.

## Auto Run Result

Status: done

**Summary:** `config/rules.yaml` now holds the whole rule table (six sections: four faults in AC order with addendum §B starting thresholds, the sway observation, confidence floors/cap/cut-offs, all coach copy, six guide steps, 11 reasons). `aicoach_engine.load_rules(path) -> RuleTable` is the one loader: strict Pydantic models with `extra="forbid"` everywhere, duplicate-key-safe YAML parsing, cross-section checks (observation vs active/possible_only fault, guide-step membership, threshold order, cut-offs, caps), a placeholder whitelist, a SHA-256 `rules_hash`, and one `RulesError` naming the file and key path.

**Files changed:**
- `config/rules.yaml` -- new rule table (replaces `config/.gitkeep`)
- `backend/engine/src/aicoach_engine/rules.py` -- models, `ALLOWED_PLACEHOLDERS`, `RulesError`, `load_rules`
- `backend/engine/src/aicoach_engine/__init__.py` -- exports `load_rules`, `RuleTable`, `RulesError`
- `backend/tests/engine/__init__.py`, `backend/tests/engine/test_rules.py` -- 47 tests covering every AC and matrix row
- `.gitattributes` -- `config/rules.yaml text eol=lf` so `rules_hash` is the same on every checkout
- `implementation-artifacts/epic-2-context.md` -- recompiled (Story 2.1 pose decision added)

**Review findings:** 28 findings. Patched 4 entries: duplicate YAML keys refused (medium), LF line endings pinned for the hash (medium), four untested cross-checks now tested (low), below-direction equality boundary pinned (low). Deferred: none. Rejected: 17 low (fix adds complexity for cases not met in everyday use, or AC-mandated copy/shape) and 5 false (AC scope or AC-consistent schema), each with its reason in the Review Triage Log.

**Follow-up review recommended:** true. Patched by verdict: high 0, medium 2, low 2. Named risk: the duplicate-key `SafeLoader` subclass overrides `construct_mapping`; YAML merge keys/anchors (`<<:`) are not covered by a test, so a future file using them could be mis-parsed or refused.

**Verification:**
- `cd backend && uv run pytest tests/engine -q`: 47 passed.
- `cd backend && uv run pytest -q`: 58 passed, 1 skipped (pg).
- `load_rules('../config/rules.yaml')` prints the four fault keys in order and a 64-char hash.
- Matrix audit: every I/O row has a passing test.
- Browser check (D12): skipped — pure engine/config story, nothing a user sees.

**Manual checks pending (D2):** none.

**Residual risks:**
- Copy written under D1 (three feel cues, drill/mobility instructions, explanation templates, mock answers, "—" reason labels) has not been read by the author; Epic 4's grounding check will exercise the templates.
- Nothing calls `load_rules` at runtime yet (Story 2.4 / Epic 3 wire it).
