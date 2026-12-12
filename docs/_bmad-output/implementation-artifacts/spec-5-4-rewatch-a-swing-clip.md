---
title: 'Story 5.4: Rewatch a swing clip'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '9c90137991725be83a2d3de8f04a16743d1516f5'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-5-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The 422 response of every route (now also GET /api/clips/{clip_id}) documents validation codes the route cannot return.
    evidence: |-
      error_responses(422) in app/core/errors lists the shared validation codes (email_invalid, consent_required, no_video_stream, ...) on every route; pre-existing, not caused by Story 5.4.
    location: >-
      backend/app/core/errors.py (error_responses)
    severity: low
---

<intent-contract>

## Intent

**Problem:** Library rows and the result header's "In your swing library ›" link go to `/library/{clipId}`, but that page does not exist and the API has no single-clip read, so a player cannot rewatch a clip or jump from it to its analysis.

**Approach:** Add `GET /api/clips/{clip_id}` returning that clip's `LibraryRow` (same builder as the list, owner only), regenerate the API types, and build the clip detail page in the library slice: header (local date + finding meta), the native video in a `rounded-md` frame on keyframe ground (cookie-authenticated, Range-capable `/api/clips/{id}/video` from Story 5.1), "Open analysis", and the pending / failed / browser-error / analysis-deleted / not-found states.

## Boundaries & Constraints

**Always:**
- Backend: the row is built by the same code as `GET /api/clips` (`rows._clip_row`), so `state`, label, band, `playback_state` and `thumbnail_url` match the list row exactly. Lookup by `clip_id` AND `user_id` (`repo` functions take `user_id`); unknown / another player's / an analysis ID (whose clip is gone, so no clip row) → `404 not_found` `{"error": {...}}`; no cookie → `401`. Typed `response_model=LibraryRow`, `operation_id="get_clip"`, `error_responses(401, 404, 422, 500)`. No migration.
- Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `src/shared/api/schema.d.ts` (`npm run gen:api`).
- Frontend: route `src/app/(app)/library/[clipId]/page.tsx` (server component, `instant = false`, metadata title "Swing clip · AIcoach", malformed UUID → `notFound()` before any fetch, lowercases the ID, renders `ClipDetail` from `@/modules/library`). The page only maps `state` / `playback_state` to copy; no finding logic.
- Query key `queryKeys.clip(id)` = `["clip", id]`; `apiGet("/api/clips/{clip_id}")`; poll every ~1000 ms while `playback_state === "pending"`, stop otherwise. A `404 not_found` error goes through `notFoundOnApi404` (Epic 1 not-found view: "This analysis doesn't exist or isn't yours." + "Go to your swings").
- Header: `PageHeader` title = `libraryDate(created_at)` (same "11 Nov 2026" as the row), meta = finding text as plain string (result: `label · band`, e.g. "Early extension · high"; band null → label; "Analysing…", "Cannot analyse", "Not analysed", "Analysis deleted"), `backHref="/library"`.
- Video: `<video controls playsInline preload="metadata" src="/api/clips/{id}/video" poster={thumbnail_url ?? undefined}>`, never `autoplay`, inside a `rounded-md overflow-hidden bg-keyframe-ground` frame. Video `error` event → frame replaced with "This clip can't play in this browser.".
- "Open analysis": a `Link` styled `buttonVariants({ variant: "primary" })` to `/swing/{analysis_id}`, present whenever `analysis_id` is set (also while pending, failed, or browser error); absent for `analysis_deleted`.
- Loading: dashed `Placeholder`s in the final layout (header lines, video frame, button), never a spinner; other load failure → `LoadFailed` ("Couldn't load this. Try again.").
- Copy exactly as written: "Preparing playback…", "This clip can't be played back.", "This clip can't play in this browser.", "Open analysis", "Analysis deleted".

**Never:** no "Delete clip" button or delete sheet (Story 5.5); no autoplay; no save control or "Saved"; no change to `/library` list or rail behaviour; no edits to `docs/prd/`, the UX folder or `sprint-status.yaml`; never log `original_filename`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| API own clip | `GET /api/clips/{own clip id}` | 200 `LibraryRow` equal to that clip's row in `GET /api/clips` | — |
| API others | other player's / unknown / an analysis ID | 404 `not_found` envelope, no data | no cookie → 401 |
| Ready | `state=result`, `playback_state=ready` | header date + "Early extension · high"; video with src, poster, controls, playsInline, preload=metadata, no autoplay; "Open analysis" → `/swing/{analysis_id}` | — |
| Pending | `playback_state=pending` | dashed poster tile "Preparing playback…", no `<video>`; poll 1 s; on `ready` the video appears in place without reload | polling stops at ready/failed |
| Failed playback | `playback_state=failed` | "This clip can't be played back." in place of video; "Open analysis" shown | — |
| Browser error | `<video>` fires `error` | "This clip can't play in this browser." replaces frame; "Open analysis" shown | — |
| Analysis deleted | `state=analysis_deleted`, `analysis_id=null` | meta "Analysis deleted"; no "Open analysis"; video still plays | — |
| Analysing | `state=analysing` | meta "Analysing…"; "Open analysis" shown (goes to the live thread) | — |
| Not found | API 404 | Epic 1 not-found view | malformed ID → not found before any fetch |
| Load failure | API 5xx / network | "Couldn't load this. Try again." with retry | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/library/routes.py` -- add `GET /clips/{clip_id}` (before or after `/clips/{clip_id}/video`; no path clash) calling a new `rows.get_library_row`.
- `backend/app/modules/swings/library/rows.py` -- `_clip_row(user_id, clip, analysis)` is the row builder to reuse; add `async def get_library_row(session, *, user_id, clip_id) -> LibraryRow` raising `not_found()` (`app.core.errors`) when the clip is missing.
- `backend/app/modules/swings/repo.py:116` -- `get_clip`; add `get_clip_with_analysis(session, *, user_id, clip_id) -> tuple[Clip, Analysis | None] | None` (outer join like `list_clips_with_analysis:134`).
- `backend/tests/test_library_list.py` -- helpers `_add`, `_user_id`, `PlayerClient`, stub results to reuse for the new tests (new file `backend/tests/test_clip_detail.py` importing them, or extend this file).
- `backend/tests/test_access.py` -- route-table deny-by-default test; the new route must pass it (uses `CurrentUser`).
- `backend/tests/test_openapi.py:227` -- `test_clip_media_is_in_the_contract` pattern; add a contract assertion for `get_clip`.
- `frontend/src/shared/api/queryKeys.ts` -- add `clip: (id: string) => ["clip", id] as const`.
- `frontend/src/modules/library/{copy.ts,index.ts,LibraryRow.tsx}` -- copy object, slice exports, `libraryDate` reuse.
- `frontend/src/modules/library/LibraryPage.tsx` -- reference for loading placeholders / `LoadFailed` / `isSignedOutError`.
- `frontend/src/modules/upload/SwingThread.tsx:124` / `useAnalysis.ts` -- `notFoundOnApi404(query.error)` and `refetchInterval` pattern.
- `frontend/src/app/(app)/swing/[analysisId]/page.tsx` + `page.test.tsx` -- UUID guard + route test pattern to copy.
- `frontend/src/shared/layout/{PageHeader.tsx,NotFoundView.tsx,LibraryStatus.tsx}` -- header with `backHref`; not-found copy; `libraryClipHref` used by "In your swing library ›" (unchanged).
- `frontend/src/shared/ui/{placeholder.tsx,load-failed.tsx,button-variants.ts}` -- dashed tile, load failure, `buttonVariants({variant:"primary"})`.
- `frontend/src/modules/library/library.test.tsx` -- Vitest pattern (fetch stub, `next/navigation` mock, QueryClient wrapper).

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/repo.py` -- add `get_clip_with_analysis`.
- `backend/app/modules/swings/library/rows.py` -- add `get_library_row`.
- `backend/app/modules/swings/library/routes.py` -- add the `get_clip` route; update the module docstring.
- `backend/tests/test_clip_detail.py` (new) -- own clip row equals its list row (result, pending, analysis_deleted states), other player's clip 404, unknown 404, an analysis ID of a clip-deleted analysis 404, no cookie 401, malformed ID 422 envelope; `test_openapi.py` contract assertion.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `frontend/src/shared/api/queryKeys.ts` -- `clip` key.
- `frontend/src/modules/library/useClip.ts` (new) -- query + `clipPollInterval`.
- `frontend/src/modules/library/ClipDetail.tsx` (new) -- page per matrix; `frontend/src/modules/library/copy.ts`, `index.ts` -- copy + export `ClipDetail`.
- `frontend/src/app/(app)/library/[clipId]/page.tsx` (new) + `page.test.tsx` (new) -- route + guard tests.
- `frontend/src/modules/library/clipDetail.test.tsx` (new) -- Vitest: ready (video attributes, no autoplay, poster, header, Open analysis href), pending (tile, no video, polls, swaps to video at ready and polling stops), failed, browser error (fire `error` on video), analysis deleted (meta, no Open analysis), not found (404 → `notFound` called), load failure line, loading placeholders without spinner.

**Acceptance Criteria:**
- Given a signed-in player, when `GET /api/clips/{id}` is called for their clip, then the body equals that clip's `LibraryRow` from `GET /api/clips`; for another player's clip, an unknown ID or an analysis ID it is `404 not_found`, and `401` without a cookie; `test_access.py` and `test_openapi.py` pass with no migration added.
- Given a library row or the result header's "In your swing library ›" link, when the player follows it, then `/library/{clipId}` shows the clip detail and the clip plays through `/api/clips/{id}/video` (Range, Story 5.1) in the browser.
- Given each state in the I/O matrix, when the page renders, then the matrix output holds, and "Open analysis" goes to `/swing/{analysis_id}` whenever an analysis exists.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- verdicts: 28 findings — high 0, medium 0, low 15, false 13, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) Detail page stops polling while the analysis still runs with `playback_state=ready` — reachable only after a retry of a failed analysis whose clip already has a playback copy (a new upload is `pending` until the analysis ends, so it polls); the AC fixes polling to pending playback; rare, and a reload shows the new state.
  - `[low]` `[reject]` (blind) Polling has no cap while playback stays pending — the AC says poll until `ready` or `failed`; the transcode has a 120 s kill timeout and the startup catch-up settles leftovers, so an endless `pending` needs a dead worker; a cap adds state and new copy.
  - `[low]` `[reject]` (blind) `["clip", id]` and `["clips"]` caches are not linked (no initial data from the list, list not invalidated by detail polls) — the library and rail poll on their own while a row is pending, so they settle by themselves; seeding/invalidating adds coupling for a one-request loading flash. Story 5.5 owns delete invalidation.
  - `[false]` `[reject]` (blind) `get_clip_with_analysis` may pick an arbitrary analysis — `uq_analyses_clip_id` (migration 0002) makes `analyses.clip_id` unique, so at most one row joins.
  - `[low]` `[reject]` (blind) No retry after the browser error — the AC fixes the replacement line; a retry control is new, unapproved UI, and a reload retries.
  - `[low]` `[reject]` (blind) `<video>` has no accessible name — native controls are labelled by the browser and the page `<h1>` names the page; a label would be new copy not in the approved set.
  - `[low]` `[patch]` (blind) `rounded-md` repeated on the pending placeholder — removed; the placeholder now uses `FRAME` only.
  - `[low]` `[defer]` (blind) The 422 description lists codes this route cannot return — pre-existing: `error_responses(422)` documents the shared validation codes on every route; not caused by this story.
  - `[low]` `[reject]` (blind) New tests import private helpers from `test_library_list.py`; the filename test depends on `_add` — `_add` writes `original_filename="Private Name.mp4"` (line 64), so the assertion is meaningful; moving helpers is churn with no defect.
  - `[false]` `[reject]` (blind) `shell.test.tsx` change unexplained and weakens the test — the `<a href="/library/c1">` became a lint error (`@next/next/no-html-link-for-pages`) once the page exists; the test's assertions (hidden action, library status href) are unchanged.
  - `[low]` `[reject]` (blind) Refetch failing after data is loaded is untested (404 → not-found, 500 → stale) — refetches only happen while pending; a 404 then means the clip is gone, and not-found is the right view; a 500 keeps the last row and the next poll retries.
  - `[low]` `[reject]` (blind) Loading always reserves the "Open analysis" placeholder — most clips have an analysis; a one-frame layout shift on `analysis_deleted` only.
  - `[low]` `[reject]` (blind) `libraryDate` imported from the row component file — same slice, no boundary issue; moving it is churn.
  - `[low]` `[reject]` (edge) Endless pending polling — same as the blind finding.
  - `[low]` `[reject]` (edge) A 401/404 on the video shows the browser copy — a 401 sends the player to sign in through the API calls; a missing file is `409` only after a delete (Story 5.5) or disk loss; rare and the AC's two lines cover the cases.
  - `[low]` `[reject]` (edge) No retry after a transient video error — same as the blind finding.
  - `[false]` `[reject]` (edge) `playback_state` null falls through to the video — the endpoint only returns clip rows (`_clip_row`), whose `playback_state` is the non-null column; null exists only on clip-deleted list rows.
  - `[low]` `[reject]` (edge) Background poll fails with a 500 while the row is shown — same as the blind refetch finding.
  - `[low]` `[reject]` (edge) Non-hyphenated UUID forms are not found on the page — every link the app builds uses the canonical hyphenated ID; same guard as `/swing/[analysisId]`.
  - `[low]` `[patch]` (verification-gap) No test for a signed-out 401 on the clip read — added "signed out (401)" to `clipDetail.test.tsx`: handler runs, no failure line, placeholders stay.
  - `[false]` `[reject]` (intent) Real playback in a browser not exercised — the D12 browser check played the clip to 1.4 s over `206 Partial Content`.
  - `[low]` `[reject]` (intent) The browser error is a synthetic `error` event — a real decode failure cannot be produced in jsdom; the handler is the same code path.
  - `[low]` `[reject]` (intent) Header meta is plain "label · band" while the row shows the band chip — `PageHeader.meta` is one string (also shown in the phone top bar); the words match the row; recorded in Design Notes like the rail (Story 5.3).
  - `[false]` `[reject]` (intent) Not-found copy and link not rendered in these tests — the Epic 1 `notFound.test.tsx` covers the view, and D12 saw the copy (screenshot clip-detail-not-found).
  - `[false]` `[reject]` (intent) "In your swing library ›" → detail never tested together — D12 followed that exact link from a result header to `/library/{clipId}`; the href is tested in Epic 4 and the route here.
  - `[false]` `[reject]` (intent) Polling stop at `failed` only unit-tested — `clipPollInterval(failed) === false` is the same function the query uses as `refetchInterval`; the ready case is also tested end to end.
  - `[false]` `[reject]` (intent) The analysis-deleted test asserts the video still shows, beyond the story — the spec matrix states it; a clip without analysis is still playable.
  - `[false]` `[reject]` (intent) Signed-out frontend behaviour not tested here — fixed through the verification-gap patch above.

## Design Notes

- **Back target:** `backHref="/library"` so the phone top bar shows a back chevron to the library (the page is reached from the library or a result header; the library is the conservative parent).
- **Meta as plain text:** the header meta is one string (`PageHeader.meta` is a string, also shown in the phone top bar), so the band is the word ("Early extension · high"), as in the rail (Story 5.3).
- **Poster:** `thumbnail_url` when non-null; the video tag still works without it.
- **Video src** is fixed per clip ID; when pending turns ready the `<video>` mounts fresh, so no reload is needed. The browser-error state is local component state keyed to the clip.
- **Not a pending video:** while pending, no `<video>` element exists (so no play control) — the tile is the dashed `Placeholder` at the frame's 16:9-ish size with the copy centred.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg-marked tests per existing config).
- `cd backend; uv run ruff check . && uv run mypy app` (or the project's configured lint/type commands) -- expected: clean.
- `cd frontend; npx tsc --noEmit` -- expected: clean.
- `cd frontend; npm test` -- expected: ESLint clean, all Vitest files pass.

**Browser check (D12, story key `5-4-rewatch-a-swing-clip`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in the session scratchpad; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-4` at 1344×900: sign up a fresh account; send one tuning-set clip (scratch copy) on `/swing/new`; follow "In your swing library ›" from the result header → `/library/{clipId}`. If still preparing, "Preparing playback…" shows and swaps to the video without reload. Check `<video>` has `controls`, `playsinline`, `preload="metadata"`, no `autoplay`, poster set; play it via eval (`video.play()` then `currentTime > 0`) to prove the Range endpoint serves it; screenshot. "Open analysis" → `/swing/{id}`. Open `/library/<random uuid>` → not-found copy; screenshot. `resize 390 844` on the clip detail; screenshot; no horizontal scroll. Console: no app errors.
- Clean up: `playwright-cli -s=5-4 close`, stop uvicorn, `next dev` and any worker process, `docker compose stop` (never `down -v`); set the 28 older dev clips back to `pending` if the startup catch-up marked them `failed`.

**Manual checks (D2):** play a clip on a real iPhone Safari and Android Chrome on the Wi-Fi (NFR-5); 200 % text on the clip detail; remove the D12 test account from the dev database.

**Verification result (2026-12-06):**
- `uv run pytest -q`: 1409 passed, 39 skipped. `lint-imports`: 5 kept. `npx tsc --noEmit`: clean. `npm test`: ESLint clean, 1177 Vitest tests pass.
- Ruff/mypy are not project dev dependencies (`uvx ruff check .` reports 75 pre-existing findings repo-wide); the changed files add none.
- Browser (D12, mock mode, 1344×900 and 390×844): result header "In your swing library ›" → `/library/{clipId}` with header "6 Dec 2026" / "Early extension · low"; `<video>` attributes exactly `controls playsinline preload=metadata src poster class` (no autoplay); `video.play()` reached `currentTime` 1.4 s via `206 Partial Content`; "Open analysis" → `/swing/{id}`. A second upload opened from `/library` showed "Analysing…" + the dashed "Preparing playback…" tile and swapped to the video without reload. Random UUID and `not-a-uuid` → "This analysis doesn't exist or isn't yours."; phone width has no horizontal scroll and a back chevron; console: 0 errors.
- Screenshots: [desktop](screenshots/5-4-rewatch-a-swing-clip/clip-detail-desktop.png), [pending](screenshots/5-4-rewatch-a-swing-clip/clip-detail-pending.png), [phone](screenshots/5-4-rewatch-a-swing-clip/clip-detail-phone.png), [not found](screenshots/5-4-rewatch-a-swing-clip/clip-detail-not-found.png).
- Deviation: C: had ~5 MB free, so uploads to a scratchpad `DATA_DIR` failed with `OSError`; the check ran with the dev `DATA_DIR` (D:) from `.env`. The first scratchpad start marked the 28 older dev clips `failed`; they were set back to `pending`.

**Manual checks pending (D2):** real iPhone Safari and Android Chrome playback on the Wi-Fi (NFR-5); 200 % text on the clip detail; remove the two D12 test accounts (`d12-5-4-*@example.com`: one empty, one with two clips) from the dev database.

**Manual checks pending (D2), recorded in `manual-checks.md`:** real-phone playback (NFR-5); 200 % text and focus ring on the clip detail; remove the D12 accounts `d12-5-4-*@example.com`, whose files are in the dev `DATA_DIR` on D: (drive C: was full); free space on C:.

## Auto Run Result

Status: done

**Summary:** `GET /api/clips/{clip_id}` returns one of the player's clips as its `LibraryRow`, built by the same `_clip_row` as the list (404 `not_found` for another player's clip, an unknown ID or an analysis ID; 401 without a session; no migration). `/library/{clipId}` shows the clip detail: header with the local date and finding meta, a native `<video controls playsInline preload="metadata">` (thumbnail poster, no autoplay) in a `rounded-md` frame on keyframe ground served by the Range endpoint from Story 5.1, and "Open analysis" whenever an analysis exists. Pending playback shows the dashed "Preparing playbackâ€¦" tile and polls about once a second until the video swaps in; failed playback and a browser `error` show their lines; `analysis_deleted` hides "Open analysis"; unknown or foreign IDs show the Epic 1 not-found view.

**Files changed:**
- `backend/app/modules/swings/repo.py` -- `get_clip_with_analysis` (owner-scoped outer join).
- `backend/app/modules/swings/library/rows.py` -- `get_library_row` reusing `_clip_row`.
- `backend/app/modules/swings/library/routes.py` -- `GET /api/clips/{clip_id}` (`get_clip`).
- `backend/tests/test_clip_detail.py` (new), `backend/tests/test_openapi.py` -- endpoint and contract tests.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated; `frontend/src/shared/api/queryKeys.ts` -- `clip` key.
- `frontend/src/modules/library/{useClip.ts,ClipDetail.tsx}` (new), `copy.ts`, `index.ts` -- the clip detail.
- `frontend/src/app/(app)/library/[clipId]/{page.tsx,page.test.tsx}` (new) -- route with UUID guard.
- `frontend/src/modules/library/clipDetail.test.tsx` (new) -- Vitest for every state.
- `frontend/src/shared/layout/shell.test.tsx` -- an `<a href="/library/c1">` in a test prop became a `<span>` (Next lint rule once the page exists); assertions unchanged.
- `screenshots/5-4-rewatch-a-swing-clip/` -- D12 evidence.

**Review:** 28 findings (0 high, 0 medium, 15 low, 13 false). Patched: 2 low (duplicate `rounded-md`; signed-out 401 test). Deferred: 1 low (pre-existing 422 code list). Rejected: listed with reasons in the Review Triage Log.

**Follow-up review recommended:** false (only low entries were patched: 2 low, 0 medium, 0 high).

**Verification:** `uv run pytest -q` 1409 passed, 39 skipped; `lint-imports` 5 contracts kept; `npx tsc --noEmit` clean; `npm test` ESLint clean, 63 files / 1178 tests pass (after the patches). D12 browser check passed (see Verification result); the patches touched a class name and a test only, so it was not repeated.

**Residual risks:** a clip whose playback copy never settles keeps the page polling once a second; a transient network error during playback shows "This clip can't play in this browser." until reload; after a retry of a failed analysis the header can show "Analysingâ€¦" until reload (polling follows playback only).
