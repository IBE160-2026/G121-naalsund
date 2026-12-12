---
title: 'Story 2.4: Read a clip and print a versioned AnalysisResult from the CLI'
type: 'feature'
created: '2026-11-30'
status: 'done'
baseline_revision: '71bd286a8dff29bc7764e4b5a1aae51929e0fa66'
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

**Problem:** The engine has only the rule-table loader. There is no `AnalysisResult` contract, no video reader, no `analyse()` and no `aicoach-engine` command, so the app (Epic 3) and Stories 2.5–2.10 have nothing to fill or consume.

**Approach:** Add the typed, versioned `AnalysisResult` (every AD-9 field), the one display formatter, an OpenCV VideoReader adapter (median-PTS fps, rotation applied once, 0-based `frame_index` + PTS-based `t_ms`), an ingest step that rejects undecodable and < 30 fps clips and warns at 30–119 fps, `analyse()` with `on_step` progress, and an `aicoach-engine analyse` CLI that prints the result JSON. Sections later stories compute are emitted empty.

## Boundaries & Constraints

**Always:**
- Package lives in `backend/engine/src/aicoach_engine/` (the epics' `backend/engine/aicoach_engine/` path is the same package; the `src/` layout from Story 1.1 stays).
- Pydantic models with `extra="forbid"`, typed lists and `Literal` enums only; no `dict`/`Any` fields anywhere in `AnalysisResult` (OpenAPI-referencable, AD-21). `step_timings` is a list of `{step, ms}`.
- Enums: step IDs `STEP_IDS = ("pose","events","measurements","rules","explanation")`; step states `pending|running|done|skipped|stopped`; band `high|medium|low`; outcome `verified|possible|absent`; check outcome `pass|warn|fail`; check key `view|framing|fps|light|swing`; measurement unit `body_height_ratio|deg|ms|frames`; explanation source `llm|template|mock`; reason codes = `rules.REASON_CODES`.
- fps thresholds come from `rules.confidence.reject_below` (30) and `high_min` (120); labels, details, guide steps and the fps warning text come from `rules.yaml` (`reasons.*`, `coach.fps_warning`), formatted with the fps display number.
- Only `adapters/video_cv.py` imports `cv2`. It opens with `cv2.CAP_FFMPEG`, sets `CAP_PROP_ORIENTATION_AUTO` to 0 and rotates itself by `CAP_PROP_ORIENTATION_META` (clockwise degrees), so rotation is applied exactly once.
- `analyse()` writes only into `out_dir` (creates it if needed); the CLI's temp folder is created by the CLI, not the engine.
- `explanation` is always `null` in engine output; the engine never reports `explanation` as `running` or `done`.

**Never:**
- No pose, events, measurements, rule evaluation, evidence or key frames (Stories 2.5–2.10); no `eval`/`bench`/`tune` subcommands (2.11).
- No extension or duration checks (AD-15). No `ffprobe` call from the engine.
- No reading of `.env`; no writes to `EVAL_DATA_DIR` (D5); evaluation-split clips are never opened.
- No edits to `config/rules.yaml`, `eval/labels.yaml`, PRD/UX/architecture docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 120 fps, VFR start | 15 frames at 60 fps then 120 fps | `clip.fps` 120; fps check `pass` display "120 fps"; `fps_warning` null; `main_finding` null; `events/measurements/faults/evidence` `[]`, `observation` null; `film_better` `[]` | exit 0 |
| 60 fps | synthetic 60 fps clip | analysed; fps check `warn`; `fps_warning` "Filmed at 60 fps — nothing can be rated 'high'."; `film_better` `[{low_fps, frame-rate}]` | exit 0 |
| 24 fps | synthetic 24 fps clip | rejection: `main_finding` `cannot_analyse`; `reasons` `[{fps_below_30, frame-rate, "Filmed at 24 fps", detail}]`; fps check `fail`; `faults` `[]`; `explanation` null | exit 0 |
| Undecodable | random bytes, or a file with < 2 decodable frames | rejection with only reason `undecodable`; `clip` null; `clip_checks` `[]` | exit 0 |
| Portrait | coded 64×48 + 90° rotation metadata | frames 48×64 upright (marker lands where ffmpeg's own autorotate puts it); `clip.width/height` upright; `clip.rotation` = clockwise degrees applied | — |
| Bad rules | `--rules` points at an invalid file | `RulesError` message on stderr | exit 2 |
| Other error | clip path missing / unexpected exception | message on stderr | exit 1 |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/rules.py` -- `RuleTable`, `RulesError`, `REASON_CODES`, `ReasonCode`, `Band`, `SwingEvent`, `MeasurementKey` Literals to reuse; `rules.confidence.reject_below/high_min`, `rules.reasons[code].{guide_step,label,detail}`, `rules.coach.fps_warning` (`{fps}` placeholder), `rules.rules_hash`.
- `backend/engine/src/aicoach_engine/__init__.py` -- public exports; add `analyse`, `AnalysisResult`, `STEP_IDS`, `SCHEMA_VERSION`, `format_display`.
- `backend/engine/pyproject.toml` -- add `[project.scripts] aicoach-engine = "aicoach_engine.cli:main"`; deps already include `opencv-contrib-python-headless`, `pydantic`, `numpy`.
- `backend/pyproject.toml` -- add `[tool.importlinter]` (root packages `aicoach_engine`, `app`; `include_external_packages = true`) with one `forbidden` contract: `aicoach_engine` must not import `app`, `fastapi`, `starlette`, `uvicorn`, `sqlalchemy`, `asyncpg`, `alembic`, `pydantic_settings`, `jwt`, `httpx`, `pydantic_ai` (only installed packages; the subprocess test in `tests/test_engine_isolation.py` keeps the wider list). Story 1.2 extends this config with slice contracts.
- `backend/tests/test_engine_isolation.py` -- existing runtime isolation test; add the import-linter test next to it.
- `backend/tests/engine/test_rules.py` -- conventions: `REPO_ROOT = Path(__file__).parents[3]`, `RULES_PATH`.
- `backend/.env.example` / `.env.example` -- already has `POSE_BACKEND=mediapipe`, `RULES_PATH=config/rules.yaml`; no change.
- Spike evidence (`eval/spike/notes.md`): OpenCV 5.1 (prebuilt FFmpeg) `CAP_PROP_POS_MSEC` after `grab()` follows PTS (verified on a VFR synthetic clip and `tuning/ren/IMG_3373.MOV`: 204 frames, first intervals 8.33 ms → 120 fps); iPhone clips (ffprobe rotation −90) report `CAP_PROP_ORIENTATION_META` 90; `-display_rotation 90` clips report 270. Grab-only probing of a 1.7 s 4K HEVC clip takes ~4.7 s.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/formatting.py` -- new: `format_display(value, unit)` for `body_height_ratio` (whole percent + " of body height"), `deg` (whole degrees + "°"), `ms` (seconds, two decimals + " s"), `frames` ("1 frame"/"n frames"), `fps` (whole + " fps"); half-up rounding, no "-0"; `fps_number(fps)` helper for templates.
- `backend/engine/src/aicoach_engine/result.py` -- new: `SCHEMA_VERSION = 1`, `STEP_IDS`, `StepId`/`StepState` Literals, and models `ClipInfo`, `ClipCheck`, `SwingEventItem`, `ThresholdValue {value, display}`, `MeasurementThresholds`, `MeasurementItem`, `Exercise`, `ChainLink {role: cause|mechanism|fault, label, likely, evidence_ids}`, `FaultItem`, `ObservationItem (band: Literal["low"])`, `FilmBetter`, `ReasonItem`, `EvidenceItem {id ^E[1-9]\d*$, kind: key_frame|measurement, event?, measurement_key?, label, frame_index?, t_ms?, display?}`, overlay geometry `KeyFrame {event, image, width, height, overlay}` with `OverlayPoint/Segment/Arrow/Polyline` (normalised floats in [0,1], `style: solid|dashed`), `Explanation {text, source}`, `StepTiming {step, ms}`, and `AnalysisResult` (all AD-9 fields, `key_frames: list[KeyFrame]`, `main_finding: str | None`).
- `backend/engine/src/aicoach_engine/config.py` -- new: `EngineConfig` read from env once per `analyse()` call: `pose_backend` (`POSE_BACKEND`, default `mediapipe`, must be `mediapipe|rtmpose`), `models_dir`, `event_detector` (default `wrist`).
- `backend/engine/src/aicoach_engine/adapters/__init__.py`, `adapters/video_cv.py` -- new: `VideoReader(path)` with `probe() -> VideoProbe {fps, duration_ms, width, height, rotation, timestamps_ms, frame_count}` (grab loop, `t_ms` relative to first frame, fps = round(1000 / median interval), duration = last t_ms + median interval) and `frames(start=0, stop=None)` yielding `Frame {frame_index, t_ms, image}` upright; raises `UndecodableError` when it cannot open or reads < 2 frames.
- `backend/engine/src/aicoach_engine/ingest.py` -- new: `ingest(video_path, rules) -> IngestOutcome {probe | None, clip_checks, fps_warning, film_better, reasons}`: undecodable short-circuits; fps < reject_below → `fps_below_30` reason + `fail` check; fps < high_min → `warn` + warning + `low_fps` film_better; else `pass`.
- `backend/engine/src/aicoach_engine/pipeline.py` -- new: `analyse(video_path, rules, out_dir, on_step=None) -> AnalysisResult`: reports `pose` running → done (detail contains the fps display, e.g. "Read 204 frames at 120 fps") or stopped (detail = first reason label) and then every later step incl. `explanation` `skipped`; on success does not report later steps (they stay pending until their stories); records `step_timings` for `pose`, `rules_hash`, `pose_backend`.
- `backend/engine/src/aicoach_engine/cli.py` -- new: argparse `aicoach-engine analyse <clip> [--rules PATH] [--out DIR]`; rules precedence flag → `RULES_PATH` → `config/rules.yaml`; no `--out` → `tempfile.mkdtemp(prefix="aicoach-")`, path printed to stderr; prints `model_dump_json(indent=2)`; exit 0 / 2 (`RulesError`) / 1 (other).
- `backend/engine/src/aicoach_engine/__init__.py`, `backend/engine/pyproject.toml`, `backend/pyproject.toml` -- exports, script entry, import-linter contract (then `uv sync`).
- `backend/tests/engine/conftest.py` -- new: `make_clip` fixture building synthetic clips with the `ffmpeg` CLI (lavfi `testsrc`/`color`+`drawbox`, `setpts` for VFR, `-display_rotation` for rotation); tests needing it skip if `ffmpeg` is not on PATH.
- `backend/tests/engine/test_result.py`, `test_formatting.py`, `test_video.py`, `test_analyse.py`, `test_cli.py`; `backend/tests/test_engine_isolation.py` -- cover every AC and matrix row (round-trip, no dict/Any in JSON schema, displays equal formatter output, VFR fps/t_ms, portrait orientation, 24/60/120 fps, undecodable, rejection shape, on_step sequence and `on_step=None`, nothing outside `out_dir`, CLI stdout/stderr/exit codes, `RULES_PATH` precedence, import-linter contract).

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated tests skip).
- Given a tuning clip (read only), when `uv run aicoach-engine analyse "$EVAL_DATA_DIR/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` runs, then stdout is valid `AnalysisResult` JSON with `clip.fps` 120, upright `width` < `height`, fps check `pass`, exit 0, and the temp folder path on stderr.
- Given a fully populated sample result, when it is dumped to JSON and validated back, then it equals the original, and its JSON schema has no untyped object (no `additionalProperties: true`, no `object` without `properties`).

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 44 findings — high 0, medium 2, low 31, false 11, maybe-false 0
- findings:
  - `[medium]` `patch` (verification-gap) `test_import_linter_contract_is_kept` decodes `lint-imports` output as cp1252 on Windows, so `stdout` can be `None` and the test fails whether the contract holds or not — `subprocess.run(..., encoding="utf-8", errors="replace")`.
  - `[medium]` `patch` (verification-gap, other) suite red on Windows from the same encoding cause — same fix.
  - `[low]` `patch` (intent a) default `config/rules.yaml` resolves against the working directory while the `DEFAULT_RULES_PATH` comment says repository root — comment corrected (cwd-relative, same as `RULES_PATH=config/rules.yaml` in `.env.example`); behaviour unchanged.
  - `[low]` `reject` (intent 1) installed CLI exercised lightly — two installed-script tests plus in-process `main()` tests cover every exit path; no defect named.
  - `[false]` `reject` (intent 2) OpenAPI reference not exercised — no web app in this story by intent; schema walk asserts no untyped object.
  - `[false]` `reject` (intent 3) file layout differs from the epics slice — `src/` layout is the existing package (spec Boundaries); `pipeline.py`/`config.py` are in the spec.
  - `[false]` `reject` (intent 4) thresholds/copy come from `rules.yaml` — required by AR-17/AD-11 and the spec.
  - `[low]` `patch` (intent 5) argparse usage errors also exit 2 — CLI docstring now says so; AC only requires non-zero.
  - `[false]` `reject` (intent 6) `step_timings` only `pose` — only `pose` ran, as the AC says.
  - `[false]` `reject` (intent 7) undecodable gives `clip: null` — Design Notes decision; nothing was read.
  - `[low]` `patch` (blind) exit 2 means two things — same root cause as intent 5.
  - `[low]` `patch` (blind) `DEFAULT_RULES_PATH` comment wrong — same root cause as intent a.
  - `[low]` `reject` (blind) missing FFmpeg backend shows as undecodable — the pinned `opencv-contrib-python-headless` wheel ships FFmpeg (build info checked); a guard adds a branch for an unseen environment.
  - `[low]` `reject` (blind) truncated clip read as shorter — `CAP_PROP_FRAME_COUNT` is not reliable (IMG_3373 reports 231, decodes 204), so the proposed guard would reject good clips; the AC covers files OpenCV cannot decode.
  - `[low]` `reject` (blind) `probe()` decodes the whole clip — 4.6 s for a 1.7 s 4K clip, well inside NFR-1; already a Design Note for 2.5/2.6 and measured by 2.11 `bench`.
  - `[false]` `reject` (blind) 29.5–29.97 fps rounds to 30 — AD-15 defines fps as the rounded median rate.
  - `[false]` `reject` (blind) median can pick the slow rate when the slow head is the majority — that is the AD-15 rule as written.
  - `[low]` `reject` (blind) `schema_version` accepts any int — the app must parse old documents to answer `409 result_outdated` (AD-9); a `Literal[1]` would block that.
  - `[low]` `reject` (blind) no cross-field validators on `AnalysisResult` — the engine is the only producer; validators add surface before 2.9/2.10 define the filled shapes.
  - `[low]` `reject` (blind) `main_finding` open `str` — Design Notes: fault keys are an open rule-table set.
  - `[low]` `patch` (blind) `format_display` refuses NumPy scalars — accepts `numbers.Real` (not bool) and converts; new `test_numpy_scalars_are_formatted_like_python_numbers`.
  - `[low]` `reject` (blind) import-linter does not cover `mediapipe`/`rtmlib` — those packages are not installed yet; Story 2.5's slice owns that contract.
  - `[low]` `reject` (blind) `EngineConfigError` not tested through the CLI — tested at config level; CLI maps every non-rules error to exit 1, tested with an unexpected error.
  - `[low]` `patch` (blind) installed-script tests not isolated from `EVENT_DETECTOR`/`MODELS_DIR` — both subprocess tests now strip all four engine variables (`ENGINE_ENV`).
  - `[low]` `reject` (blind) bad-rules tests use `eval/labels.yaml` — read-only and stable (D5); cosmetic coupling.
  - `[low]` `patch` (blind) `VideoProbe.rotation` typed `int` with a `type: ignore` — typed `Rotation`, ignore removed.
  - `[low]` `reject` (blind) `frames()` edge arguments untested — no caller yet (2.5 adds one); guards add branches.
  - `[low]` `reject` (blind) `on_step` errors/aliasing undocumented — an exception from the callback aborting the run is the correct worker behaviour (AD-6 `failed`).
  - `[low]` `reject` (edge) truncated stream read as shorter — same as blind row.
  - `[low]` `reject` (edge) `CAP_PROP_ORIENTATION_AUTO` may not be honoured → double rotation — on the shipped wheel it is honoured (`test_rotation_is_applied_once`, marker test for 90/−90/180); guard for an unseen backend.
  - `[low]` `reject` (edge) no FFmpeg backend — same as blind row.
  - `[low]` `reject` (edge) non-monotonic PTS → negative duration → exit 1 — POS_MSEC is in presentation order; not seen on any clip; would fail loudly, not silently.
  - `[low]` `reject` (edge) `retrieve()` failure ends `frames()` early — no caller yet; 2.5 owns the frame loop.
  - `[low]` `reject` (edge) `start >= frame_count` / `stop <= start` yields nothing — no caller yet.
  - `[low]` `reject` (edge) empty temp folder left after a failed run — path is printed on stderr; harmless.
  - `[low]` `reject` (edge) `--out ""` becomes a temp folder — unlikely input; harmless.
  - `[low]` `reject` (edge) `BrokenPipeError` gives a traceback — unlikely in use (worker calls `analyse()` directly).
  - `[false]` `reject` (edge) `on_step` raising aborts the analysis — intended; the worker turns it into `failed`.
  - `[low]` `patch` (edge) NumPy scalars refused — same root cause as blind row.
  - `[low]` `reject` (edge) Decimal precision on 1e30 values — unreachable for real measurements; fails loudly.
  - `[low]` `patch` (edge) subprocess test env not isolated — same root cause as blind row.
  - `[false]` `reject` (edge claim) 29.97 fps accepted as 30 — AD-15 rounding rule.
  - `[false]` `reject` (edge claim) half-up vs banker's rounding at exact .5 — "rounded to a whole number" is met; half-up matches the formatter.
  - `[false]` `reject` (edge claim) stdout write outside `try` — only a broken pipe can raise there; same as the BrokenPipe row, counted false as a claim about the exit-code contract for analysis errors, which is met.

## Design Notes

- `clip_checks` holds only checks that have run; Story 2.4 runs only `fps`. `view`, `framing`, `light`, `swing` are added by Story 2.7. On `undecodable` nothing ran, so `clip` is `null` and `clip_checks` is `[]`.
- A 30–119 fps clip gets `film_better: [{code: low_fps, guide_step: frame-rate}]` (the `low_fps` reason in `rules.yaml` exists for this); a rejection carries `reasons`, not `film_better`.
- On a passing clip the engine reports only `pose`; `events`/`measurements`/`rules` stay pending because their stories add them (`skipped` is reserved for rejections, AD-6). `explanation` is never reported by the engine except `skipped` on a rejection.
- `clip.rotation` is the clockwise rotation applied at decode (0/90/180/270). A clip with fewer than two decodable frames has no median interval and is treated as `undecodable`.
- `main_finding` is `str | None` because fault keys are rule-table keys (open set); values are a fault key, `no_fault` or `cannot_analyse`.
- AD-1's import-linter contract did not exist yet (Story 1.1 deferred it to 1.2, which runs after Epic 2 per D9). Conservative reading: add the engine's `forbidden` contract now and run it in pytest; Story 1.2 adds slice contracts to the same config.
- NFR-1 note for 2.5/2.6: `probe()` decodes (grabs) the whole clip; later stories should reuse one decode pass rather than add a second full pass.
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv sync` -- expected: installs the `aicoach-engine` script.
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: contract kept.
- `cd backend && uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` -- expected: JSON with fps 120, exit 0.
- `cd backend && uv run aicoach-engine analyse x.mp4 --rules ../eval/labels.yaml; echo $?` -- expected: `RulesError` text, 2.

## Auto Run Result

Status: done

**Summary:** The engine now has its contract with the app. `AnalysisResult` (Pydantic, `schema_version` 1, every AD-9 field plus key-frame overlay geometry, no `dict`/`Any`), one display formatter, an OpenCV VideoReader (fps = rounded 1000 / median PTS interval, rotation applied once, 0-based `frame_index`, PTS-based `t_ms`), ingest checks (`undecodable`, `fps_below_30`, 30–119 fps warning with `low_fps` film-better hint), `analyse(video_path, rules, out_dir, on_step=None)` with AD-5/AD-6 step reporting, and the `aicoach-engine analyse <clip> [--rules] [--out]` command (exit 0 / 2 / 1). The AD-1 engine import-linter contract now exists and runs in pytest.

**Files changed:**
- `backend/engine/src/aicoach_engine/result.py` -- new: `AnalysisResult` and its parts, `STEP_IDS`, `SCHEMA_VERSION`.
- `backend/engine/src/aicoach_engine/formatting.py` -- new: `format_display`, `fps_number`.
- `backend/engine/src/aicoach_engine/adapters/video_cv.py`, `adapters/__init__.py` -- new: `VideoReader` (only `cv2` importer).
- `backend/engine/src/aicoach_engine/ingest.py`, `pipeline.py`, `cli.py`, `config.py` -- new: ingest checks, `analyse()`, CLI, engine env config.
- `backend/engine/src/aicoach_engine/__init__.py`, `rules.py` -- exports; `DEFAULT_RULES_PATH`.
- `backend/engine/pyproject.toml` -- `aicoach-engine` script entry.
- `backend/pyproject.toml` -- `[tool.importlinter]` engine `forbidden` contract.
- `backend/tests/engine/conftest.py`, `test_result.py`, `test_formatting.py`, `test_video.py`, `test_analyse.py`, `test_cli.py`; `backend/tests/test_engine_isolation.py` -- synthetic-clip fixtures (ffmpeg) and tests for every AC and matrix row.

**Review:** 44 findings (0 high, 2 medium, 31 low, 11 false). Patched: 1 medium entry (lint-imports test encoding) and 5 low entries (rules-path comment, exit-2 docstring, NumPy scalars in the formatter, subprocess test env isolation, `Rotation` typing). The orchestrator applied these itself because the implementer subagent could not be re-engaged synchronously. 0 deferred. All rejections with reasons are in the triage log. During verification the orchestrator also added the missing `partial_evidence` argument to `on_step` (AD-5 signature). Follow-up review recommended: no (no high patched, one medium patched).

**Verification:**
- `uv run pytest` (backend): 224 passed, 3 skipped (`EVAL_DATA_DIR` ×2, `TEST_DATABASE_URL`).
- `uv run lint-imports`: 1 kept, 0 broken.
- `aicoach-engine analyse .../tuning/ren/IMG_3373.MOV --rules ../config/rules.yaml`: exit 0, fps 120, 2160×3840 upright, rotation 90, fps check `pass`, temp folder on stderr (removed afterwards).
- `--rules ../eval/labels.yaml`: `RulesError` on stderr, exit 2; missing clip: exit 1.
- Browser check: not applicable (engine-only story, D12).

**Manual checks pending (D2):** none.

**Residual risks:** `probe()` decodes the whole clip (about 4.6 s for a 1.7 s 4K clip), so 2.5/2.6 should reuse one decode pass; the default rules path is relative to the working directory; clip tests skip without ffmpeg on PATH.
