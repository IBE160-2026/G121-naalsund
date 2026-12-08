---
title: "Story 8.1: Bundle the author's sample clips"
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_revision: '61fc9a3ac922c60e4e1721740071679c9f502ae1'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The examiner has no swing clip to drop on New swing, and Story 8.5 has no 10-s / 15-s clips for the speed bench; `samples/` holds only `.gitkeep`. The `APP_ENV=demo` "sample seeding" check from setup-guide §3.1 does not exist.

**Approach:** Cut the author's own clips from the read-only `EVAL_DATA_DIR` (tuning set + long demo, D7) into `samples/` as metadata-free, audio-free 1080p H.264 mp4 at the unchanged frame rate, small enough to commit as plain Git files; document them in `samples/README.md`; and add a startup check in the system slice that, with `APP_ENV=demo`, logs the sample files found in `/app/samples` (or a warning) and writes no rows.

## Boundaries & Constraints

**Always:**
- Clips (all from the author, never `ekstra/pro-referanse/`, never an `evaluering/` file): `ee-01.mp4` ← `tuning/early-extension/IMG_3359.MOV`; `clean-01.mp4` ← `tuning/ren/IMG_3373.MOV`; `lop-01.mp4` ← `tuning/loss-of-posture/IMG_3366.MOV`; `ott-01.mp4` ← `tuning/over-the-top/IMG_3356.MOV`; `speed-15s.mp4` ← `ekstra/lang-demo-14_5s.MP4` (14.0–15.0 s); `speed-10s.mp4` ← a 10-s cut (9.5–10.5 s) of `_originaler/IMG_3378 (1).MP4` that contains the whole swing and not the ~3 s pre-shot rehearsal.
- Encoding: `ffmpeg -i <src> -map 0:v:0 -map_metadata -1 -map_chapters -1 -an -vf scale=-2:1920:flags=lanczos -c:v libx264 -preset slow -pix_fmt yuv420p -fps_mode passthrough -movflags +faststart -fflags +bitexact` (cuts add `-ss <start> -t <len>` after `-i`, frame-accurate because the clip is re-encoded). CRF: `ee-01` 16 (its EE measurement sits close to the fault threshold, see Design Notes); others as high as keeps `samples/` total about 20 MB or less (start at 20 for short clips, 26 for speed clips).
- `ffprobe -show_format -show_streams` on every sample: one video stream, no audio stream, no `location`/`com.apple.quicktime.location.ISO6709`/`creation_time`/make/model tag; fps 120 (avg_frame_rate), duration < 15 s.
- Scratch work in `D:/tmp-aicoach` (deleted afterwards). `EVAL_DATA_DIR` is only read (D5). `.env` is never printed or changed (D3). Tests and the browser check run in mock mode.
- Startup check lives in `backend/app/modules/system/` (no import of swings/identity models), runs in the lifespan only when `settings.APP_ENV == "demo"`, never raises (missing/unreadable dir → warning line), lists only `*.mp4|*.mov` (case-insensitive), sorted, file names only.

**Never:** no LFS unless the measured total is clearly above ~20 MB after re-encoding (then follow the AC's LFS branch exactly); no demo user, clip or analysis row; no new Settings field or `.env.example` variable; no change to engine thresholds, `config/rules.yaml` or `eval/labels.yaml`; no edits to `docs/prd/`, UX, brief or research; no change to the engine CLI.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Demo, samples present | `APP_ENV=demo`, dir holds `a.mp4`, `B.MOV`, `README.md` | one INFO line `event=samples_found count=2 files=B.MOV,a.mp4` (sorted) | — |
| Demo, none | `APP_ENV=demo`, dir empty / only `.gitkeep` / missing | one WARNING line `event=samples_missing dir=/app/samples` | missing/unreadable dir handled, start continues |
| Local | `APP_ENV=local` | no samples line | — |
| Rows | either value, app started | `users`, `clips`, `analyses` counts unchanged | — |

</intent-contract>

## Code Map

- `D:/IBE160 Prog m KI/AIcoach-eval-data/` (= `EVAL_DATA_DIR`, read-only) -- sources; clips are 4K HEVC 120 fps portrait (rotation -90; ffmpeg autorotates on re-encode, output 1080×1920 with no display matrix). `fordeling.md`: `evaluering/ren/lang-demo-sving.MP4` = 5.402–11.402 s of the original (swing without rehearsal: address 0–2.3 s, top ~2.8 s, impact ~3.3 s of that cut).
- `eval/reports/2026-12-01-eval-tuning-after.txt` -- engine results on the 4K originals: IMG_3359 EE verified (low), IMG_3373 no_fault, IMG_3366 no_fault (LoP possible), IMG_3356 OTT verified (medium).
- `backend/app/main.py` -- `make_lifespan`: call the new check right after `get_rule_table()` / before migrations (it reads no DB).
- `backend/app/modules/system/` -- add `samples.py` (`SAMPLES_DIR = Path("/app/samples")`, `log_bundled_samples(settings, samples_dir=SAMPLES_DIR) -> None`, logger `logging.getLogger("app")`, key=value style like `app/core/logging.py`).
- `backend/tests/conftest.py:100-130` -- `app_env` fixture and the `create_app(start_worker=False)` + `app.router.lifespan_context(app)` pattern; `backend/tests/test_health.py` shows starting the app inline.
- `backend/tests/test_repo_hygiene.py` -- already asserts committed clips only under `samples/`; extend, don't duplicate.
- `backend/tests/test_analysis_models.py` -- `real_clip` picks `sorted(samples)[0]` (= `clean-01.mp4`) for the `models` test; it must still end in `result`/`rejection`.
- `docker-compose.yml` -- already mounts `./samples:/app/samples:ro` and sets `APP_ENV: demo` (verify only). `.gitignore` already un-ignores `samples/*.mp4|MP4|mov|MOV` (verify only).
- Engine CLI: run from `backend/` with `MODELS_DIR=../eval/spike/.models` and `--rules ../config/rules.yaml` (relative defaults resolve against the cwd; precedent spec 2-10).

## Tasks & Acceptance

**Execution:**
- `samples/*.mp4` -- produce the six clips per Boundaries in `D:/tmp-aicoach`, check each with `ffprobe` and the engine CLI, then copy into `samples/`; remove `samples/.gitkeep` -- FR-15, NFR-8, AR-33.
- `samples/README.md` -- author + consent statement; table per clip: file, source (tuning set / long demo), duration and fps from the engine's `clip` output, expected main finding (the engine's `main_finding`; mock mode does not change it), size, SHA-256; total size and the plain-Git choice; encoding command; note that `lop-01` gives no verified fault (`no_fault`, loss of posture possible) and why it is still bundled -- AR-33, NFR-8.
- `backend/app/modules/system/samples.py`, `backend/app/main.py` -- the demo startup check -- AR-3.
- `backend/tests/system/__init__.py`, `backend/tests/system/test_samples_check.py` -- unit cases of the I/O matrix (caplog, tmp dir) + an app-start test per `APP_ENV` value (`create_app(start_worker=False)` lifespan, `SAMPLES_DIR` monkeypatched to a tmp dir with one clip) asserting the log line and unchanged `users`/`clips`/`analyses` counts -- AR-3.
- `backend/tests/test_repo_hygiene.py` -- add: `samples/ee-01.mp4` is tracked and not ignored, `data/x.mp4` is ignored; every committed sample is < 15 s and has no audio/location tag when `ffprobe` is on PATH (skip otherwise) -- NFR-8, AR-36.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- D2 lines (see Verification).

**Acceptance Criteria:**
- Given the samples, when `ffprobe` runs on each, then `ee-01.mp4` is 120 fps, `speed-10s.mp4` lasts 9.5–10.5 s, `speed-15s.mp4` 14.0–15.0 s, all < 15 s, no audio stream and no location tag.
- Given `cd backend` + the engine env, when `uv run aicoach-engine analyse ..\samples\ee-01.mp4 --out D:\tmp-aicoach\ee-01` runs, then the result is not a rejection and `main_finding` is `early_extension` with the fault `verified`; the two speed clips also give a result, not a rejection.
- Given the repo, when `git check-ignore -v samples/ee-01.mp4` / `data/x.mp4` and `git ls-files "*.mp4" "*.mov"` run, then the sample is not ignored, the data clip is, and only `samples/` paths are listed; total `samples/` size ≈ 20 MB or less, committed as plain Git files.
- Given the Compose stack, when `docker compose run --rm backend ls /app/samples` runs, then the six clips are listed, and the backend log holds one `event=samples_found` line and no new rows.
- Given the running app (mock mode, through Caddy on 8080), when a fresh account drops `samples/ee-01.mp4` on New swing, then the thread ends in a result with early extension as a verified fault and the "Mock mode" label.

## Spec Change Log

- 2026-12-08 — `backend/pyproject.toml` / `uv.lock`: `httpx>=0.29.0` moved from the dev group to the runtime dependencies. Found by the Compose browser check: the backend image (`uv sync --no-dev`) exited at import with `ModuleNotFoundError: No module named 'httpx'` (`app/modules/coach/llm.py` imports it since Story 6.1), so the examiner path in Compose could not start at all. Minimal fix outside the Code Map; no other dependency changed.

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 24 findings — high 0, medium 3, low 15, false 6, maybe-false 0
- findings:
  - `[low]` `[patch]` Blind: `samples/README.md` says `speed-10s` is "9.5–10.5 s of the uncut long demo" but the command is `-ss 5.4 -t 10` — patched: now "a 10 s cut (5.4–15.4 s) of the uncut long demo".
  - `[low]` `[reject]` Blind: no test checks the README table (SHA, size) against the files — the values were measured once and are documentation; a hash-parsing test adds complexity for a file that changes only with a re-encode.
  - `[medium]` `[patch]` Blind + Verification-gap: no test guards that `ee-01.mp4` gives a verified early extension, and it sits close to the threshold — patched: new `models`-marked `backend/tests/engine/test_samples_models.py` runs the real engine on `samples/ee-01.mp4` and asserts `main_finding == "early_extension"` with the fault `verified` (passed with `MODELS_DIR`).
  - `[low]` `[reject]` Blind: the ffprobe sample check skips without ffprobe; total size not enforced — same skip pattern as the existing ffmpeg tests; ffprobe is part of the dev setup and the image; size is recorded in the README.
  - `[false]` `[reject]` Blind: the lifespan test leaves the settings cache dirty — the `app_env` fixture calls `_reset_caches()` on teardown (`tests/conftest.py:100-110`).
  - `[low]` `[reject]` Blind: the `test_labels.py` exception allows any path under `samples/` — the same rule as `test_repo_hygiene.py` and the AC ("only paths under `samples/`"); listing six names would break on every sample change.
  - `[false]` `[reject]` Blind: `SAMPLES_DIR` hard-coded to `/app/samples` — deliberate (spec Boundaries: no new setting); the demo check only runs in Compose, where the mount exists (`docker-compose.yml`).
  - `[low]` `[patch]` Blind + Verification-gap: `httpx` listed in both runtime and dev deps, so no test sees the runtime dep go missing — patched: removed from the dev group (`uv lock` updated); the suite now imports `httpx` only through the runtime dependency.
  - `[false]` `[reject]` Blind: the reported suite run was not green after the fix — full suite re-run after the `test_labels` fix: 1870 passed, 52 skipped; `ott-01` band "medium" is in the spec's verification result.
  - `[low]` `[reject]` Blind + Edge: a comma/newline in a sample file name breaks the log line — the sample names are fixed repo files; escaping adds code for a case that does not occur.
  - `[low]` `[reject]` Blind: redundant `try/except Exception` around `find_samples` — it is the "never raises" guarantee for non-`OSError` failures; harmless.
  - `[low]` `[reject]` Blind: `import json` inside the test; substring tag matching — cosmetic; substring matching is the stricter choice.
  - `[medium]` `[patch]` Edge: `check-ignore -q samples/ee-01.mp4` on a tracked file always returns 1, so the ignore rule is not tested — patched: `--no-index` added (as in the existing `test_the_ignore_check_is_not_vacuous`).
  - `[false]` `[reject]` Edge: missing `duration` raises a bare KeyError — the test still fails loudly on that clip; no bad outcome.
  - `[false]` `[reject]` Edge: device data outside the tag dicts (`vendor_id`, side data) — `vendor_id=FFMP` is ffmpeg's own id, not the device; the clips were written with `-map_metadata -1 -fflags +bitexact` and ffprobe shows no Apple keys.
  - `[low]` `[reject]` Edge: hidden/AppleDouble files counted as samples — not present in the repo or the mount; would only add a filter for an unseen case.
  - `[low]` `[reject]` Edge: duplicate of the comma/newline log finding — see above.
  - `[medium]` `[patch]` Edge (claim): tracked-and-not-ignored check vacuous — same root cause as the `--no-index` patch above.
  - `[low]` `[reject]` Verification-gap other: `test_analysis_models` now uses `clean-01.mp4` instead of `testsrc` — intended by its docstring; it passed with the real sample.
  - `[low]` `[reject]` Intent: the 9.5–10.5 / 14.0–15.0 s windows and fps are not asserted by a test — verified with ffprobe in the Verification result (10.000 s, 14.508 s, 120 fps); the files are fixed, so a one-time check is enough.
  - `[false]` `[reject]` Intent: "only the author is visible" is unverified — it needs a person; recorded under D2 in `manual-checks.md` (D2: never blocks).
  - `[low]` `[reject]` Intent: `httpx` and `test_labels` changes outside the Slice — both are required for the AC (Compose start; "only `samples/` clips in Git") and logged in the Spec Change Log / Verification result.
  - `[low]` `[reject]` Intent: the examiner end-to-end path is checked once, not by a repeatable test — Story 8.3 owns the one Playwright smoke test; the D12 check covered it here.
  - `[low]` `[reject]` Intent: the "is tracked" check passes only after commit — it is committed with this story.

## Design Notes

- **Why re-encode (D7 "no re-encode when possible"):** a stream copy keeps 4K HEVC at ~15 MB/s — about 500 MB for the six clips, which would force LFS and a large download for the examiner; the AC explicitly allows 1080p H.264 at the unchanged frame rate. Probe on IMG_3359: `hip_toward_ball` = 0.099 (copy), 0.0975 (1080p lanczos CRF 16), 0.0943 (CRF 18), 0.0927 (4K CRF 26 → only `possible`); fault threshold 0.094. Hence CRF 16 for `ee-01` and an end-to-end check in the Docker backend (Linux) by the browser check. If `ee-01` is not `verified` there, try a higher-quality encode (CRF 12, or keep 1440p); if none is verified, fall back to a stream copy of `ee-01` only and apply the LFS branch if the total is then clearly above ~20 MB.
- **10-s clip:** D7 lists the long demo but not a 10-s clip; the epic AC and Story 8.5 need one, so both are bundled (union, most conservative). It is the same swing as `lang-demo-sving.MP4` in the evaluation set; bundling it is publication, not tuning (D6 untouched).
- **15-s clip rejected** as more than one swing → drop it (D7), record "film a 14–15 s clip without rehearsal" under D2 in `manual-checks.md`, and do not block.
- **Seeding = log check only** (`[ASSUMPTION]` in the AC, D1). `/app/samples` is fixed (Compose mount); no Settings field so `.env.example` stays as is.

## Verification

**Commands:**
- `ffprobe -v error -show_format -show_streams samples/<clip>` per clip -- expected: per AC 1.
- Engine CLI on all six clips (one at a time) -- expected: `ee-01` EE verified; no rejection on the speed clips; record `clip` fps/duration and `main_finding` in `samples/README.md`.
- `cd backend; uv run pytest tests/system tests/test_repo_hygiene.py tests/test_health.py tests/test_architecture.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- `cd backend; MODELS_DIR=../eval/spike/.models uv run pytest tests/test_analysis_models.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass with `clean-01.mp4`.
- Full backend suite in the background (`uv run pytest -q --basetemp=D:/tmp-aicoach/pytest`, ~20 min) -- expected: pass.
- `cd backend; uv run lint-imports`; `uv run ruff check app tests` -- expected: clean.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print a match).

**Browser check (D12, story key `8-1-bundle-authors-sample-clips`):** the full Compose path, because the story is about the examiner's Compose run and the mount: write a scratch override `D:/tmp-aicoach/mock.override.yml` (outside the repo) that sets `services.backend.environment.LLM_MODE: mock` and `services.proxy.environment` `BACKEND_UPSTREAM: backend:8000`, `FRONTEND_UPSTREAM: frontend:3000` (`.env` points the proxy at host dev servers), then `docker compose -f docker-compose.yml -f D:/tmp-aicoach/mock.override.yml up -d --build backend frontend proxy db` (no `BACKEND_UPSTREAM`/`FRONTEND_UPSTREAM` overrides in the shell); confirm `GET http://localhost:8080/api/config` returns `mock_mode: true` before uploading. Check `docker compose logs backend` for one `event=samples_found` line listing the six clips; `docker compose run --rm backend ls /app/samples`. `playwright-cli -s=8-1` at 1344×900 on `http://localhost:8080`: sign up `d12-8-1-…@example.com` with consent, New swing, upload `samples/ee-01.mp4`, wait (≤ 180 s) for the result; confirm "Verified fault", "Early extension" and "Mock mode" on the page; screenshot. Console: no app errors. Clean up: `playwright-cli -s=8-1 close`, `docker compose stop`, stop any host process started, reset dev clips the catch-up marked `failed` to `pending`, delete `D:/tmp-aicoach`.

**Manual checks (D2):** watch each sample once to confirm only the author is visible; remove D12 account `d12-8-1-*@example.com`.

**Verification result (2026-12-08):**
- Clips encoded per Boundaries (CRF 16 `ee-01`, 20 short, 26 speed; `speed-10s` = `-ss 5.4 -t 10` on the uncut original, start of the rehearsal-free cut in `fordeling.md`). `ffprobe`: each one h264 video stream 1080×1920, no audio, no location/creation_time/make/model tag, avg_frame_rate 120/1 (speed clips 1199/10 and 208800/1741 ≈ 120; r_frame_rate 120/1); durations 2.075, 1.700, 1.683, 2.342, 10.000, 14.508 s. Total 17 785 307 B (17.8 MB) → plain Git, no LFS.
- Engine CLI (MediaPipe Full, `../config/rules.yaml`): `ee-01` `early_extension` verified (low, hip 0.0975 vs 0.094); `clean-01` `no_fault`; `lop-01` `no_fault` (LoP possible); `ott-01` `over_the_top` verified (medium); `speed-10s` `no_fault`, `speed-15s` `over_the_top` verified (low) — both results with "One swing found", so the 15-s clip is kept (no D2 refilm line needed). Matches `2026-12-01-eval-tuning-after.txt` for the four tuning clips.
- `git check-ignore -q samples/ee-01.mp4` → 1 (not ignored), `data/x.mp4` → ignored; tracked clips only under `samples/`.
- pytest: `tests/system tests/test_repo_hygiene.py tests/test_health.py tests/test_architecture.py` 45 passed; `test_analysis_models.py` with `MODELS_DIR` 1 passed (`clean-01.mp4`); full suite 1869 passed, 52 skipped, 1 failed — `tests/engine/test_labels.py::test_no_clips_in_git` (Story 2.3) asserted no clip at all in Git, which contradicts this story's AC; changed to "no clip outside `samples/`" (same rule as `test_repo_hygiene.py`), then passes. `lint-imports` 5 kept; `uvx ruff check` clean on the changed files (ruff is not in the project env; one pre-existing RUF100 in `test_labels.py` line 123). Key regex `git grep`: no match.
- Compose (mock override in `D:/tmp-aicoach`): the backend first exited at import (`No module named 'httpx'`, see Spec Change Log); after the fix, `docker compose logs backend` holds `event=samples_found count=6 files=clean-01.mp4,ee-01.mp4,lop-01.mp4,ott-01.mp4,speed-10s.mp4,speed-15s.mp4` once per start; `docker compose run --rm backend ls /app/samples` lists `README.md` + the six clips; `users|clips|analyses` 39|45|46 before and after a backend restart. `GET /api/config` `mock_mode: true`.
- Browser (`playwright-cli -s=8-1`, 1344×900, `http://localhost:8080`): signed up `d12-8-1-041725@example.com` with consent, dropped `samples/ee-01.mp4` on New swing: "5 of 5" after ~20 s, "Verified fault", "Early extension", "confidence: low", drill + mobility with the medical notice, "Mock mode" ([ee-01-result-desktop.png](screenshots/8-1-bundle-authors-sample-clips/ee-01-result-desktop.png)). Console: one 401 on `/api/me` from the signed-out check before sign-up, no app errors.
- Cleanup: session closed, `docker compose stop`, the 28 catch-up `failed` dev clips set back to `pending`, `D:/tmp-aicoach` deleted.

**Manual checks pending** (in `manual-checks.md`): watch each sample to confirm only the author is visible; remove `d12-8-1-*@example.com`.

**Review patches verification (2026-12-08):** full backend suite before the review patches (after the `test_labels` fix) 1870 passed, 52 skipped (21 min 17 s, mock mode). After the patches: `tests/test_repo_hygiene.py tests/engine/test_samples_models.py tests/test_analysis_models.py tests/engine/test_labels.py tests/system tests/test_architecture.py` with `MODELS_DIR=../eval/spike/.models` 103 passed, 2 skipped (`test_labels` EVAL_DATA_DIR gate); the new `ee-01` engine test ran and passed; `lint-imports` 5 kept; `uvx ruff check` clean on the new/changed files (one pre-existing BLE001 in `app/modules/system/routes.py`); key regex `git grep`: no match.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** `samples/` now holds six clips of the author, re-encoded from the read-only `EVAL_DATA_DIR` to 1080×1920 H.264 at 120 fps with no audio and no metadata: `ee-01` (verified early extension), `clean-01`, `lop-01`, `ott-01` (verified over the top) from the tuning set, and `speed-10s` (10.000 s) / `speed-15s` (14.508 s) from the long demo, 17.8 MB in total, so plain Git (no LFS). `samples/README.md` records consent, per-clip duration/fps/main finding/size/SHA-256 and the encoding. With `APP_ENV=demo` the backend logs `event=samples_found count=6 files=…` (or `event=samples_missing`) at startup and writes no rows; `APP_ENV=local` skips it. `httpx` became a runtime dependency (the Compose backend could not start without it).

**Files changed**
- `samples/*.mp4`, `samples/README.md` (`samples/.gitkeep` removed) -- the bundled clips and their record.
- `backend/app/modules/system/samples.py`, `backend/app/main.py` -- demo startup sample check.
- `backend/tests/system/test_samples_check.py` -- I/O matrix + lifespan test per `APP_ENV` with row counts.
- `backend/tests/test_repo_hygiene.py` -- sample tracked/not ignored (`--no-index`), `data/` ignored, samples < 15 s, video only, no location/device tags.
- `backend/tests/engine/test_samples_models.py` -- real engine on `ee-01.mp4` gives verified early extension.
- `backend/tests/engine/test_labels.py` -- "no clips in Git" now "no clips outside `samples/`".
- `backend/pyproject.toml`, `backend/uv.lock` -- `httpx` in runtime deps only.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/8-1-bundle-authors-sample-clips/` -- D2 lines, D12 evidence.

**Review findings.** 24 findings (medium 3, low 15, false 6). Patched: 4 entries — `ee-01` engine regression test (medium), `--no-index` on the tracked-sample ignore check (medium, 2 rows), README `speed-10s` cut window (low), `httpx` removed from the dev group (low). Deferred: none. Rejected: 18, each with its reason in the Review Triage Log.

**Follow-up review recommended:** false (patched: 0 high, 2 medium, 2 low; every patch was verified by the tests above, so no unverified risk can be named).

**Residual risks.** `ee-01`'s hip measurement (≈ 0.0975) sits close to the 0.094 fault threshold; a later rule-table or pose-model change can flip it, which the new `models` test now catches. Manual checks pending (D2): watch each sample to confirm only the author is visible; remove the D12 account `d12-8-1-*@example.com` from the Compose database.
