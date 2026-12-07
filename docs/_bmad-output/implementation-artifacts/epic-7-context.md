# Epic 7 Context: See my progress across swings (P3, stretch)

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Close the "practise a drill, film again next session" loop. A player can list every past analysis newest first (including analyses whose clip was deleted) and compare two analyses on the same measurement with both confidence bands shown. Where the bands differ, the comparison says so plainly so the player does not read a change into noise. All new behaviour sits behind `FEATURE_HISTORY` (default `false`). The P1 Account list (`GET /api/analyses`) stays ungated and unchanged. The epic builds only on Epics 1–5. It is in scope for the autonomous run and is built after Epic 6 on branch `epic-7`.

## Stories

- Story 7.1: Browse my analysis history
- Story 7.2: Compare two analyses side by side
- Story 7.3: Mark comparisons whose confidence bands differ

## Requirements & Constraints

- **History:** the list shows all of the player's analyses, newest first, and any of them can be opened. An analysis whose clip was deleted still appears, marked "clip deleted". Rows whose clip still exists are marked "clip in swing library".
- **Compare:** the player picks two analyses. The page shows each measurement the two have in common, side by side, each with its own confidence band. Measurements with different bands are visibly marked. Success criterion: at least one measurement comes back with both bands present.
- **Ownership:** a player never sees another player's analyses. A foreign or missing ID on any side of compare returns `404 not_found`, and the response carries no data from either analysis, the caller's own included.
- **Signed-in routes:** a signed-out visitor goes to `/signin?next=…` and returns to the page after signing in.
- **Flag off:**
  - `GET /api/config` reports `history_enabled: false`.
  - The "See all n analyses" link is hidden.
  - `/history` and `/history/compare` show the not-found state.
  - `GET /api/analyses/compare` returns `404 feature_disabled`.
- **Decisions file:** every `[ASSUMPTION]` in the epic's ACs is accepted as decided, and so is the approved copy. This covers:
  - field `history_enabled`
  - query parameters `a`/`b`, with the older analysis on the left
  - error codes `compare_same_analysis` (422) and `compare_not_available` (409)
  - link hidden when the count is 0
  - the copy "These two analyses have no measurement in common." and "Different confidence (high vs low) — this difference may be noise, not a change."
  - the selection UI
- **Gaps:** a gap the decisions do not cover is resolved by the most conservative reading and recorded in the story spec's Design Notes. It never halts the build.
- **Browser check:** user-facing stories need a `playwright-cli` check against the running app.
  - Run with `LLM_MODE=mock`.
  - Check at desktop width (1344×900) and phone width (390×844).
  - Save screenshots to `implementation-artifacts/screenshots/<story-key>/`.
  - Afterwards stop only the processes the story started, and never run `down -v`.
- **Manual checks:** checks that need a person go to `manual-checks.md` and do not block a story.
- **Off-limits files:** never edit the PRD, UX, brief or research docs.

## Technical Decisions

- **Backend slice:** `app/modules/swings/history/` with `routes.py`, `service.py` and `schemas.py`.
  - It shares the `swings` models and `repo.py`.
  - All lookups go through `repo.py` functions scoped by `user_id`. A row that isn't the caller's returns 404.
  - `history/` must never import `repo_system.py`. An existing test enforces this.
- **Route order:** `GET /api/analyses/compare` must be registered before `GET /api/analyses/{id}`, and a test must prove it.
- **The result document is the only source:**
  - Compare copies `label`, `display`, `band` and threshold `display` from each stored `AnalysisResult.measurements`. It does no recomputation and no reformatting.
  - The response model references the engine's Pydantic measurement model, with no `dict`/`Any`.
  - A stored result with an old `schema_version` returns `409 result_outdated`.
  - An analysis that is not in status `result` returns `409 compare_not_available`.
- **Band comparison:** `bands_differ` is computed in `swings/history/service.py`. The frontend never derives state, findings, bands or numbers itself.
- **Errors:**
  - Every error uses the envelope `{"error": {"code", "message"}}`, and 422 uses it too.
  - Codes come from the one list in `app/core/errors.py`.
  - Same IDs, a missing parameter or a value that is not a UUID returns 422.
- **Config:** `FEATURE_HISTORY` lives in settings, and `GET /api/config` exposes it. There are no `NEXT_PUBLIC_` flags.
- **Contract regeneration:** after any change to the API schema, run `uv run python -m app.export_openapi`, then `npm run gen:api` (which regenerates `src/shared/api/schema.d.ts`). The stale-`openapi.json` test must pass.
- **Frontend:**
  - The module is `src/modules/history/`, with routes `src/app/(app)/history/page.tsx` and `src/app/(app)/history/compare/page.tsx` (inside the `(app)` sign-in guard).
  - All data comes through TanStack Query from `/api`. Next.js has no data handlers.
  - The analysis row moves from `src/modules/account/` to `src/shared/ui/` because a second module now uses it. Neither module may import the other, and the ESLint boundary rules must pass.
  - Confidence bands use the `shared/evidence` band component. The inline warning reuses the inline message from `shared/ui`.
- **History list order and count:**
  - The list uses `GET /api/analyses` exactly as returned, newest first by `created_at`, with no client-side re-sort.
  - The count shown in "See all n analyses" comes from `analyses_count` in `GET /api/me`, never from counting rows.
- **Bands under 120 fps:** bands are never `high` for clips filmed under 120 fps. A band difference caused by this gets the same warning as any other.
- **Tests:**
  - Backend tests go in `backend/tests/history/`, and Vitest tests in `frontend/src/modules/history/*.test.tsx`.
  - Everything runs in mock mode.

## UX & Interaction Patterns

- **Account page:** when the flag is on and the count is above 0, Account shows the link "See all n analyses" under "Your analyses".
- **History rows:**
  - Each row shows the local date and the main finding label plus band, the same as the Account row.
  - The band is shown as a word plus bars, never colour alone.
  - The meta line reads "clip deleted" or "clip in swing library".
  - The whole row is the target and opens `/swing/[analysisId]`. For a deleted clip, the result header reads "Clip deleted" and is not a link.
- **Page states:**
  - Loading shows dashed placeholder rows, with no spinner.
  - An error shows inline: "Couldn't load this. Try again."
  - An empty list shows "No analyses yet."
  - Not found or not yours shows "This analysis doesn't exist or isn't yours." with a link to the swings.
- **Compare selection:**
  - Only rows with a result get a "Compare" tick, with a 44×44 px hit area and the accessible name "Compare analysis of {date}".
  - Once two are ticked, the other ticks are disabled.
  - The primary button "Compare these two" is enabled only when exactly two are ticked. It opens `/history/compare?a=…&b=…`.
- **Compare page:**
  - Each side's header shows its date and main finding, and links to the analysis.
  - Each measurement shows its label once and the two `display` values in teal mono, each with its own band.
  - No delta, percentage, arrow, score or chart, and no claim about which swing is better.
  - At 375 px width both columns stay side by side, with wrapping text and no horizontal scroll.
- **Different-band warning:**
  - It shows the medium-coloured `!` with one line of ink text and is linked to the row through `aria-describedby`.
  - It adds no new hue, no red fill, no modal and no banner.
- **General:** every target is at least 44×44 px, there is no horizontal scroll at 375 px, and the UI is light mode only and English only.

## Cross-Story Dependencies

- **Earlier epics:**
  - Epic 5: the Account list (`GET /api/analyses`), `analyses_count` in `/api/me`, the account analysis row, and "Delete clip, keep analysis".
  - Epic 1: auth with the `next` redirect, `/api/config`, the error envelope and the OpenAPI pipeline.
  - Epics 2–4: the engine's `AnalysisResult` and measurement model, `shared/evidence` bands, and the result page.
- **Story 7.1:** adds the flag to config, moves the row to `shared/ui`, and creates `/history`.
- **Story 7.2:** builds the compare endpoint and the selection on top of 7.1.
- **Story 7.3:** extends the 7.2 response with `bands_differ` and adds the warning UI.
- **Epic 8:** must still work if Epic 7 is never built or the flag is off.
