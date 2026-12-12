---
title: 'Story 5.2: Browse my swing library'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '88861119888cc1b8cf35d60b7cc636205f8bbb34'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-5-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Every clip a player sends is kept (FR-18, FR-19), but there is no way to see them: `/library` (linked from the rail, the not-found view and the result header) does not exist, and there is no `GET /api/clips` list.

**Approach:** Add `GET /api/clips` in the `swings/library` sub-slice returning `{rows: [LibraryRow], count, limit}` with `state`, finding label and band worked out only on the server from the stored rows and `AnalysisResult` snapshot; add the `/library` page (new `frontend/src/modules/library/` slice) that maps each row's `state` / `playback_state` straight to the approved copy, polls while anything is still in progress, and links each row to its clip detail or analysis.

## Boundaries & Constraints

**Always:**
- `LibraryRow = {row_id, clip_id|null, analysis_id|null, created_at, state, main_finding_label|null, band|null, playback_state|null, thumbnail_url|null}` and `LibraryOut = {rows, count, limit}` are typed Pydantic models (`state: Literal[...]`, `band: Literal["high","medium","low"] | None`, `playback_state: Literal["pending","ready","failed"] | None`; no `dict`/`Any`), `operation_id="list_clips"`, `responses=error_responses(401, 422, 500)`.
- Rows newest first by `created_at` (serialised as UTC ISO 8601 with `Z`, like `AnalysisView.created_at`), tie-break `row_id` (descending, string order) so the order is deterministic.
- `count` = `repo.count_clips` (the same function the upload limit check uses); `limit` = `settings.MAX_CLIPS_PER_PLAYER`.
- Every new repo function takes keyword `user_id` and filters on it; another player's rows never appear; no session → `401`.
- The frontend never derives a state, finding or band: it maps fields to copy/tiles only. All copy as approved (UX-DR38, UX-DR45, EXPERIENCE.md); never a save control or the word "Saved"; no spinners.
- Library query key lives in `src/shared/api/queryKeys.ts` (`clips: ["clips"]`) so Story 5.3's rail reuses it.

**Never:** no migration; no edits to `worker.py`; no delete controls (trash icons come with Stories 5.5/5.6); no `GET /api/clips/{id}` (Story 5.4); no `/library/[clipId]` page (Story 5.4: rows link to it before it exists, like `LibraryStatus` already does); no rail list (Story 5.3); never log `original_filename`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Analysing | clip + analysis `queued`/`running` | `state=analysing`, label/band null | — |
| Result, fault | clip + `result`, `main_finding` = fault key | `state=result`, label = that fault's `label`, band = its `band` | fault key missing from `faults` → label null, band null |
| Result, no fault | `main_finding="no_fault"` | label "No verified fault found", band null | — |
| Rejection | `rejection` | `state=rejection`, label "Cannot analyse", band null | — |
| Failed | `failed` | `state=failed`, label/band null | — |
| Clip deleted | analysis with `clip_id` NULL | `row_id`=analysis id, `clip_id` null, `state=clip_deleted`, finding from its stored result by its status, `playback_state`/`thumbnail_url` null | — |
| Analysis deleted | clip with no analysis | `state=analysis_deleted`, `analysis_id` null, label/band null | — |
| Thumbnail | clip exists and `thumb.jpg` is a file | `thumbnail_url="/api/clips/{clip_id}/thumb"` | otherwise null |
| Old snapshot | stored `schema_version != SCHEMA_VERSION` or result fails validation | state from status, label/band null | list still `200` |
| Count | 3 clips + 1 clip_deleted analysis | 4 rows, `count=3`, `limit=50` | — |
| Signed out | no cookie | `401` envelope | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/models.py` -- `Clip` (`playback_state`, `created_at`), `Analysis` (`clip_id` nullable, `status`, `result` JSON, `created_at`), `AnalysisStatus`, `ClipPlayback`. Read only.
- `backend/app/modules/swings/repo.py` -- `count_clips` (reuse for `count`), `get_clip` style; add `list_clips_with_analysis(session, *, user_id) -> list[tuple[Clip, Analysis | None]]` (clips LEFT OUTER JOIN analyses ON `analyses.clip_id = clips.id`, `Clip.user_id == user_id`) and `list_clipless_analyses(session, *, user_id) -> list[Analysis]` (`clip_id IS NULL`). Each function keeps keyword `user_id` (a test enforces this).
- `backend/app/modules/swings/library/service.py` -- existing clip media service (Story 5.1); add `list_library(session, *, user_id) -> LibraryOut` here or in a new `library/rows.py` (keep media code untouched).
- `backend/app/modules/swings/library/routes.py` -- existing router (`prefix="/api"`, `tags=["library"]`), already included in `app/main.py`; add `GET /clips`. `POST /api/clips` (upload) lives in `swings/upload/routes.py` on the same path; methods differ, no clash.
- `backend/app/modules/swings/analysis/service.py:_result` -- pattern for the `schema_version` check (`aicoach_engine.SCHEMA_VERSION`, `AnalysisResult.model_validate`); do NOT reuse it (it raises 409).
- `backend/engine/src/aicoach_engine/result.py` -- `AnalysisResult.main_finding` (fault key, `"no_fault"`, `"cannot_analyse"`), `FaultItem.key/label/band`; `Band` = `Literal["high","medium","low"]` (`aicoach_engine/rules.py:96`).
- `backend/app/modules/swings/analysis/schemas.py` -- pattern for response models and the UTC `Z` datetime serialisation used by `AnalysisView`.
- `backend/app/core/files.py` -- `get_file_store().clip_thumb(user_id, clip_id)` for the thumb file check.
- `backend/app/core/settings.py:44` -- `MAX_CLIPS_PER_PLAYER`.
- `backend/app/modules/swings/upload/service.py:208-211` -- the upload limit check uses `repo.count_clips`.
- `backend/tests/test_clip_media.py:_clip` / `tests/conftest.py` (`player_client`, `clip_files`, `CSRF`) -- send clips through the upload route, then set states / write rows directly in the DB with `db.get_sessionmaker()`.
- `backend/tests/test_openapi.py`, `backend/tests/test_access.py`, `backend/tests/test_architecture.py` -- contract/auth/boundary tests that must stay green (a new route must appear in their tables if they list routes).
- `backend/app/export_openapi.py` -- `uv run python -m app.export_openapi` writes `frontend/openapi.json`; then `npm run gen:api`.
- `frontend/src/app/(app)/layout.tsx` -- protected group; the page goes at `frontend/src/app/(app)/library/page.tsx` (URL `/library`; the epic's `src/app/library/page.tsx` path predates the `(app)` group). Pattern: `(app)/account/page.tsx` (`metadata`, `export const instant = false`).
- `frontend/src/modules/account/AccountPage.tsx` -- page pattern: `PageHeader`, `Placeholder` loading layout, `LoadFailed` with `isSignedOutError`.
- `frontend/src/shared/api/{queryKeys.ts,index.ts,client.ts}` -- add `clips` key and `LibraryRow`/`LibraryOut` type exports; `apiGet`.
- `frontend/src/shared/ui/placeholder.tsx` (`Placeholder`, `rounded-thumb` = 6px), `load-failed.tsx`, `button.tsx`/`button-variants.ts` (link styled as button for "New swing").
- `frontend/src/shared/evidence/ConfidenceBand.tsx` -- shared band ("confidence: high"); exported from `@/shared/evidence`.
- `frontend/src/shared/layout/LibraryStatus.tsx:libraryClipHref` -- `/library/{clipId}`; `RailContent.tsx` already links "Swing library" to `/library`.
- `frontend/eslint.config.*` -- slices import other slices only via `@/modules/<name>` index; `src/shared` never imports a slice.
- DESIGN.md list-row: card fill, 1px hairline border, `rounded-sm` (12px), min height 56px, title `type-row-title`; chevron right. Mockup `05-other-pages.svg` library: title "Swing library", meta "5 swings · only you can see them", rows = date title + meta finding line with band.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/repo.py` -- add the two list functions above.
- `backend/app/modules/swings/library/schemas.py` (new) -- `LibraryRow`, `LibraryOut` (typed, `extra="forbid"`-style as other response models).
- `backend/app/modules/swings/library/service.py` (or new `rows.py`) -- `list_library`: build rows (I/O matrix), finding from the snapshot with a safe parse (`schema_version` check + `model_validate` in try/except → label/band null), thumb file check, sort, `count`, `limit`.
- `backend/app/modules/swings/library/routes.py` -- `GET /api/clips` (`response_model=LibraryOut`, `operation_id="list_clips"`).
- `backend/tests/test_library_list.py` (new) -- every I/O-matrix row; ordering + tie-break + `Z`; `count` equals `repo.count_clips` and the upload limit check (e.g. limit 3 clips via `MAX_CLIPS_PER_PLAYER` monkeypatch: with 3 clips + 1 clip_deleted, list `count==limit` and upload answers the limit error); isolation between two players; 401 without cookie; schema snapshot typed (OpenAPI component `LibraryRow` has no `additionalProperties`/untyped fields).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate; `src/shared/api/index.ts` export `LibraryRow`, `LibraryOut`; `queryKeys.ts` add `clips`.
- `frontend/src/modules/library/` (new) -- `copy.ts` (all copy), `useLibrary.ts` (TanStack query on `GET /api/clips`, `refetchInterval` 2000 while any row is `analysing` or `playback_state="pending"`, else false), `LibraryRow.tsx` (row view), `LibraryPage.tsx`, `index.ts` (exports `LibraryPage`, `useLibrary`, `LIBRARY_COPY`), `library.test.tsx`.
- `frontend/src/app/(app)/library/page.tsx` (new) -- route, `metadata.title = "Swing library · AIcoach"`, `instant = false`.

**Acceptance Criteria:**
- Given a signed-in player with clips in every state, when `GET /api/clips` is called, then the body matches the I/O matrix, rows are newest first with `row_id` tie-break, `limit` is 50 and `count` equals the clips row count the upload limit check uses.
- Given player A and player B with clips, when A lists, then only A's rows come back; without a session the response is `401`.
- Given `/library` is loading, when the request is pending, then dashed placeholders in the final row layout show and no spinner; when it fails, then "Couldn't load this. Try again." with "Try again" shows inline.
- Given rows in each of the six states plus a `pending` playback, when the page renders, then each row is one link target (card, chevron, visible focus ring, ≥44px) with a 46px tile and the local date ("11 Nov 2026"); `result` shows the thumbnail image and the label with `ConfidenceBand` ("confidence: high"); `rejection` a dashed "no thumbnail" tile and "Cannot analyse"; `analysing` "Analysing…"; `failed` "Not analysed"; `analysis_deleted` "Analysis deleted"; `clip_deleted` a dashed tile, title "date · main finding", meta "clip deleted", no play control; `pending` a dashed tile and "Preparing playback…" (Vitest covers all).
- Given a clip row, when activated, then it navigates to `/library/{clip_id}`; a `clip_deleted` row navigates to `/swing/{analysis_id}`.
- Given an `analysing` row or `pending` playback, when the page stays open, then `GET /api/clips` is refetched about every 2 s, and polling stops once none remain.
- Given no rows, when `/library` loads, then "No swings yet. Every clip you send lands here." and a "New swing" link to `/swing/new` show; the page never contains "Saved" or a save control, and at 390 px width there is no horizontal scroll.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- verdicts: 24 findings — high 0, medium 0, low 13, false 11, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) Header "n swings" uses `rows.length`, not `count` — the spec's Design Notes choose `rows.length` (mockup: 5 rows, "5 swings"); a fix edits the spec.
  - `[false]` `[reject]` (blind) `count`/`limit` never shown on the page — no AC asks for it; the limit message lives on the New swing drop zone (EXPERIENCE.md "Storage limit reached").
  - `[low]` `[reject]` (blind) A `result` row with null label/band shows an empty meta line — only for an outdated snapshot or a missing fault key (rare); a fallback needs new, unapproved copy.
  - `[low]` `[reject]` (blind) `clip_deleted` band computed but not rendered — the AC defines the row as "date · main finding" + "clip deleted"; the field is harmless contract data.
  - `[false]` `[reject]` (blind) Unknown status / playback value raises → 500 — `ck_analyses_status` and `ck_clips_playback_state` CHECK constraints make other values impossible.
  - `[false]` `[reject]` (blind) Clip with several analyses duplicates rows — `uq_analyses_clip_id` allows at most one analysis per clip.
  - `[low]` `[reject]` (blind) 422 declared on a parameterless GET — the spec's Always rule fixes `error_responses(401, 422, 500)`; a fix edits the spec.
  - `[low]` `[reject]` (blind) Polling never stops if playback stays pending — the transcode always ends `ready`/`failed` (120 s kill) and startup catch-up re-runs pending clips; the AC asks to poll until none is pending.
  - `[low]` `[reject]` (blind) Blocking `is_file()` per clip on the event loop — at most 50 stat calls (microseconds); same pattern as the existing key-frame reads.
  - `[low]` `[reject]` (blind) Clip-deleted rows unbounded, no paging — each needs a real upload first; not met in everyday use; paging is new surface.
  - `[low]` `[patch]` (blind) `count` from a separate query can disagree with the fetched rows — fixed: `count = len(clips)` from the fetched clip rows; the test against `repo.count_clips` is kept.
  - `[low]` `[patch]` (blind) Frontend test gaps — "empty" tile untested: fixed with fixture row c-8 (same root as the verification-gap finding); the `/swing/null` part is false (the server never sends both IDs null); sr-only text for the other tiles rejected (pending and clip-deleted rows have visible text, the empty tile is decorative).
  - `[low]` `[reject]` (blind) Tests hard-code `limit == 50` — the AC states the limit is 50 and the test env uses the default.
  - `[false]` `[reject]` (intent) `frontend/openapi.json` not regenerated — it is regenerated and committed; the reviewed diff left out the generated file for size.
  - `[low]` `[patch]` (intent) Old-snapshot behaviour untested for `rejection` — fixed: `test_a_rejection_with_an_outdated_snapshot_still_cannot_analyse` (with and without the clip).
  - `[false]` `[reject]` (intent) Player-facing surfaces (route, shell, row navigation, phone width) only tested in jsdom — the D12 browser check exercised them in the running app (screenshots 01–04); the focus ring comes from the global `:focus-visible` rule; 200 % text is a D2 manual check.
  - `[false]` `[reject]` (intent) Tie-break, pending poster and clip_deleted band ambiguities — each is settled by the spec's Boundaries and Design Notes and implemented as written.
  - `[low]` `[patch]` (verification-gap) Plain dashed "empty" tile never tested — fixed: row c-8 asserts `data-tile="empty"`, no `<img>`, "Not analysed".
  - `[low]` `[reject]` (edge) Polling forever on a stuck pending clip — same as the blind polling finding.
  - `[false]` `[reject]` (edge) Clip deleted while its analysis is queued/running gives a stale `clip_deleted` row — no delete endpoint exists yet, and Story 5.5 answers 409 `analysis_in_progress` for that case.
  - `[low]` `[reject]` (edge) Result row with null label shows only a date — same as the blind empty-meta finding.
  - `[false]` `[reject]` (edge) `clip_id` and `analysis_id` both null gives `/swing/null` — the server never builds such a row (clip rows always carry `clip_id`, clip-deleted rows always `analysis_id`).
  - `[low]` `[patch]` (edge) `count` vs rows race between queries — fixed with the blind count finding.
  - `[false]` `[reject]` (edge) Blocking `is_file()` in the async handler — same as the blind finding; negligible cost.

## Design Notes

- **Route path:** `src/app/(app)/library/page.tsx` keeps `/library` inside the sign-in guard and shell (conservative reading of the slice line).
- **Header:** `PageHeader` title "Swing library", meta from the mockup: "{n} swings · only you can see them" (`1 swing` singular), `n = rows.length`; omitted while loading/empty.
- **Row layout (from mockup):** row title = date (`type-row-title`), meta line below = finding. `clip_deleted` title = "{date} · {label}" (label null → date only), meta "clip deleted". Result meta = label + `ConfidenceBand` when `band` is set; `no_fault` shows the label only.
- **Tiles (46×46, `rounded-thumb`):** rejection → dashed tile with sr-only "No thumbnail"; clip_deleted → dashed tile; else `playback_state="pending"` → dashed tile and a second meta line "Preparing playback…" (46px is too small for readable text inside, so the text sits in the row; recorded choice); else `thumbnail_url` → `<img alt="">` object-contain on the keyframe ground; else plain dashed tile.
- **Date:** `new Intl.DateTimeFormat("en-GB", {day: "numeric", month: "short", year: "numeric"})` in the browser's local zone.
- **Finding parse:** label/band come only from `result.faults[key == main_finding]`; `"no_fault"` → "No verified fault found"; `"cannot_analyse"`/rejection → "Cannot analyse". A snapshot that fails `schema_version` or validation logs nothing with file names and gives null label/band.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval/llm skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `cd backend; uv run python -m app.export_openapi; cd ../frontend; npm run gen:api; npx tsc --noEmit; npm test` -- expected: clean, schema-fresh test passes.

**Browser check (D12, story key `5-2-browse-my-swing-library`):**
- Start: `docker compose up -d db proxy` (host upstreams as in Story 5.1); backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in the session scratchpad; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-2` at 1344×900: sign up a fresh account; `/library` shows the empty state and "New swing"; screenshot. Send one tuning-set clip (read only copy) on `/swing/new`; open `/library`: an "Analysing…" row appears and turns into the result row with thumbnail, date, finding and band without reload; screenshot. Activate the row → URL `/library/{clipId}`. `resize 390 844`: no horizontal scroll (`document.documentElement.scrollWidth <= 390`); screenshot. Console: no app errors. No "Saved" text.
- Clean up: `playwright-cli -s=5-2 close`, stop uvicorn and `next dev` (and any leftover `next`/worker process), `docker compose stop` (never `down -v`).

**Manual checks (D2):** 200 % text size on a real phone without horizontal scroll; remove the D12 test account from the dev database.

**Verification result (2026-12-05):**
- `uv run pytest -q`: 1392 passed, 39 skipped. `uv run lint-imports`: 5 kept. `export_openapi` + `gen:api`, `tsc --noEmit` clean, `npm test`: 60 files / 1131 tests pass.
- Browser check (D12) on :8080, `playwright-cli -s=5-2` at 1344×900: fresh account `d12-52-a@example.com`; empty `/library` with "New swing" ([01](screenshots/5-2-browse-my-swing-library/01-empty-library.png)); sent `tuning/early-extension/IMG_3359.MOV` (scratch copy); `/library` showed "Analysing…" ([02](screenshots/5-2-browse-my-swing-library/02-analysing-row.png)), then without reload `result|pending` → `result|thumbnail`, "Early extension · confidence: low", 320 px thumb loaded ([03](screenshots/5-2-browse-my-swing-library/03-result-row.png)); row click → `/library/9d2acca5-…`; at 390×844 `scrollWidth = 390` ([04](screenshots/5-2-browse-my-swing-library/04-phone-390.png)); no "Saved"; console only the expected pre-sign-up `/api/me` 401; no file name in the backend log. Cleaned up (browser closed, uvicorn/next stopped, `docker compose stop`).
- Recorded choices: a `rejection` gets "Cannot analyse" from its status even when the snapshot is outdated; "Preparing playback…" is not shown on `analysing` rows (every analysing clip is `pending`; the tile is still dashed).

**Manual checks pending (D2):** 200 % text on a real phone; remove the D12 account `d12-52-a@example.com` from the dev database.

## Auto Run Result

Status: done

**Summary:** `GET /api/clips` returns the player's swing library (`{rows: [LibraryRow], count, limit}`), with state, finding label and band worked out only on the server. The new `/library` page maps each row to the approved copy and tiles, polls every 2 s while something is analysing or preparing playback, and links rows to `/library/{clip_id}` or `/swing/{analysis_id}`.

**Files changed:**
- `backend/app/modules/swings/repo.py` -- `list_clips_with_analysis`, `list_clipless_analyses` (keyword `user_id`).
- `backend/app/modules/swings/library/schemas.py` (new) -- typed `LibraryRow`, `LibraryOut`.
- `backend/app/modules/swings/library/rows.py` (new) -- row building, safe snapshot parse, sort, count from the fetched clips, limit.
- `backend/app/modules/swings/library/routes.py` -- `GET /api/clips` (`list_clips`).
- `backend/tests/test_library_list.py` (new), `backend/tests/test_openapi.py` -- API tests; the contract expects GET and POST on `/api/clips`.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `index.ts`, `queryKeys.ts` -- regenerated contract, types, `clips` key.
- `frontend/src/modules/library/*` (new) -- copy, hook, row, page, tests; `frontend/src/app/(app)/library/page.tsx` (new) -- route.
- `screenshots/5-2-browse-my-swing-library/01–04` -- D12 evidence.

**Review:** 24 findings (0 high, 0 medium, 13 low, 11 false). Patched: 4 rows, all low (count from the fetched rows, empty-tile test, rejection outdated-snapshot test). Deferred: none. Rejected: listed with reasons in the Review Triage Log.

**Follow-up review recommended:** false (only low entries were patched).

**Verification after the patches:** `uv run pytest -q` 1394 passed, 39 skipped; `uv run lint-imports` 5 kept; `npx tsc --noEmit` clean; ESLint clean; `npx vitest run` 60 files, 1132 passed. Routes and UI were unchanged by the patches (the count value is the same), so the browser check was not repeated. The D12 run's startup catch-up again wrote the 28 older dev clips `failed` (their originals are not in the scratch `DATA_DIR`); they were set back to `pending` afterwards and the db container was stopped.

**Residual risks:** a `result` row with an outdated snapshot shows the date only (no approved fallback copy); polling continues while any clip stays `pending`.
