---
title: 'Story 5.3: See my recent swings in the rail'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: 'bc5596f1114b8b8d102405b861e3a5f19fd82c9f'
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

**Problem:** The Epic 1 shell has an empty recent-swings slot in the rail and the ≡ menu sheet, and the wordmark always opens `/swing/new`, so a player cannot jump back to a recent thread without opening the library.

**Approach:** Add a `RecentSwings` component to the library slice that reads `GET /api/clips` through the library's query key, lists the latest 5 rows that have an `analysis_id` as thread links, and passes it (plus the newest thread as the wordmark target) into the shell from the `src/app/(app)/` route layer. Frontend only; the shell gains a `homeHref` prop and a navigate callback for slot content.

## Boundaries & Constraints

**Always:**
- Data comes only from `GET /api/clips` with `queryKeys.clips` (the same query as `/library`); the component maps `state` / label / band / `thumbnail_url` straight to copy and tiles, never deriving a finding.
- Rows with `analysis_id === null` (`analysis_deleted`) are left out; the first 5 remaining rows (server order, newest first) are listed.
- Each row is one link to `/swing/{analysis_id}` (min height 44px; DESIGN.md rail-swing-row: `rounded-sm`, 60px, active row on `card` with a 1px `hairline` border), 38px thumbnail tile, title = local date, meta = finding line. The row for the current pathname has `aria-current="page"`.
- Polling about every 2 s while any listed row is `analysing` or has `playback_state="pending"` (reuse `libraryPollInterval` on the listed rows), stopping when none is left; a pathname change refetches the list once.
- The query runs only once `/api/me` has data (`useMe` from `@/shared/api`), so a signed-out visitor never sends `GET /api/clips` from the rail.
- `src/shared/layout/` imports nothing from `src/modules/` (ESLint boundary rule; a case is added to `src/eslint-boundaries.test.ts`). Only `src/app/` composes the slot.
- Copy exactly: heading "Swings", "Analysing…", "Cannot analyse", "Not analysed", "No verified fault found" comes from the server label.

**Never:** no backend change, migration or API regeneration; no spinner (render nothing while loading or on a load error); no delete or save controls; no change to `/library` behaviour; no edits to `docs/prd/`, the UX folder or `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Empty | `rows: []` | no "Swings" heading, no list; "New swing" is the only action; wordmark → `/swing/new` | — |
| Cap | 7 rows with `analysis_id` | heading + first 5 rows in server order | — |
| Result | `state=result`, label "Early extension", band "high", thumb url | 38px `<img>` thumbnail; title date; meta "Early extension · high" | band null → "Early extension"; label null → empty meta |
| No fault | `state=result`, label "No verified fault found", band null | meta "No verified fault found" | — |
| Rejection | `state=rejection` | dashed paper tile (dash 3 3) with ×, meta "Cannot analyse" | — |
| Analysing | `state=analysing` | dashed tile, meta "Analysing…"; polling every ~2 s | stops when none analysing/pending |
| Failed | `state=failed` | dashed tile, meta "Not analysed" | — |
| Clip deleted | `state=clip_deleted`, `analysis_id` set | listed; dashed tile; meta = label (· band) when set | label null → empty meta |
| Analysis deleted | `analysis_id=null` | not listed, does not count toward the 5 | — |
| Date | `created_at` today (local) / other day this year / other year | "today" / "11 Nov" / "11 Nov 2025" | — |
| Active | pathname `/swing/{analysis_id}` of a row | that row `aria-current="page"`, card fill + hairline border | — |
| Wordmark | ≥1 listed row | rail and top-bar wordmark → newest listed row's `/swing/{analysis_id}` | data not loaded → `/swing/new` |
| Load failure | `GET /api/clips` 5xx | rail shows no swings section; rest of the rail works | the `/library` page shows the error |

</intent-contract>

## Code Map

- `frontend/src/shared/layout/AppShell.tsx` -- shell with `recentSwings` slot rendered in the rail and the menu `Sheet` (`RailContent ... onNavigate={() => setMenuOpen(false)}`); menu already closes on pathname change. Add optional `homeHref?: string` prop, pass to `RailContent` and `TopBar`.
- `frontend/src/shared/layout/RailContent.tsx` -- wordmark `Link href={NEW_SWING_HREF}` (make it `homeHref ?? NEW_SWING_HREF`); renders `{recentSwings}` between "New swing" and the page links. Wrap the slot in a new `RailNavigateContext` provider carrying `onNavigate` so slot links can close the sheet even when the pathname does not change.
- `frontend/src/shared/layout/TopBar.tsx:~62` -- 768–1023px wordmark link to `NEW_SWING_HREF`; take `homeHref` prop.
- `frontend/src/shared/layout/shellContext.tsx` / `index.ts` -- place for `RailNavigateContext` + `useRailNavigate()` (export from index).
- `frontend/src/shared/layout/PublicOrShellFrame.tsx` -- the public guide's signed-in shell with empty slots (Story 3.1); unchanged.
- `frontend/src/app/(app)/layout.tsx` -- server layout, sole composer of slots, currently `recentSwings={null}`. Keep `export const instant = false`; render a new client component `frontend/src/app/(app)/SignedInShell.tsx` that calls the library slice's newest-thread hook and renders `AppShell` with `recentSwings={<RecentSwings />}`, `homeHref`, the Evidence chip and panel.
- `frontend/src/modules/library/useLibrary.ts` -- `useLibrary()`, `libraryPollInterval(data)`, `LIBRARY_POLL_MS`; extend with an options arg (`enabled`, custom interval source) or add a sibling hook `useRecentSwings` in a new file using the same `queryKeys.clips` and `apiGet("/api/clips")`.
- `frontend/src/modules/library/LibraryRow.tsx` -- reference for tiles/`Placeholder`/img thumbnail (object-contain on `bg-keyframe-ground`) and finding mapping; `libraryDate` (full date). Do not change library row behaviour.
- `frontend/src/modules/library/copy.ts` / `index.ts` -- add rail copy (`swings: "Swings"`, `today: "today"`); export `RecentSwings` and the wordmark hook from `index.ts`.
- `frontend/src/shared/ui/placeholder.tsx` -- dashed tile (dash 5 4); the rejection tile needs its own 3 3 dashed SVG with an × (lucide `X`, `ink-2`).
- `frontend/src/shared/api/{useMe.ts,queryKeys.ts,index.ts}` -- `useMe`, `queryKeys.clips`, `LibraryRow` type.
- `frontend/src/shared/layout/shell.test.tsx` -- existing shell tests (empty rail has no heading, wordmark → `/swing/new`); must stay green.
- `frontend/src/modules/library/library.test.tsx` -- test pattern (fetch stub, `next/navigation` mock, QueryClient wrapper, fake rows).
- `frontend/src/eslint-boundaries.test.ts` -- boundary cases; add `@/modules/library` import from `src/shared/layout/` → `no-restricted-imports`.
- Mockup `04-result.svg` rail: "Swings" 12.5px/600 ink-2 (≈ `type-label-sm text-ink-2`), rows 200×60 `rx 12`, title 14px/600 ink (`type-label` / `type-row-title`), meta 12.5px ink-2 (`type-meta`).

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/layout/RailContent.tsx`, `TopBar.tsx`, `AppShell.tsx`, `shellContext.tsx` (or new `railNavigate.tsx`), `index.ts` -- `homeHref` prop (default `NEW_SWING_HREF`), `RailNavigateContext`/`useRailNavigate`; no slice imports.
- `frontend/src/modules/library/useRecentSwings.ts` (new) -- query on `queryKeys.clips`, `enabled` once `useMe().data` exists, `refetchInterval` from `libraryPollInterval` over the listed rows, derived `rows` (filter `analysis_id !== null`, first 5) and `newestThreadHref` (`/swing/{id}` or `null`); refetch once on pathname change (skip first render, `cancelRefetch: false` so the rail and sheet copies do not cancel each other).
- `frontend/src/modules/library/RecentSwings.tsx` (new) -- heading + list of row links per the I/O matrix; date helper `railDate(iso, now)`; calls `useRailNavigate()` on click; renders nothing when empty, loading or failed.
- `frontend/src/modules/library/copy.ts`, `index.ts` -- copy and exports (`RecentSwings`, `useNewestThreadHref` or equivalent).
- `frontend/src/app/(app)/SignedInShell.tsx` (new, `"use client"`), `frontend/src/app/(app)/layout.tsx` -- compose the slot and the wordmark target.
- `frontend/src/modules/library/recentSwings.test.tsx` (new) -- Vitest: empty rail (no heading), cap 5 + `analysis_deleted` left out, active `aria-current` + card/hairline classes, "Analysing…" row and polling interval on/off, "Cannot analyse" tile (dash 3 3, ×), "Not analysed", result meta "Early extension · high", date "today"/"11 Nov", row href, onNavigate called on click, wordmark target (newest thread vs `/swing/new`) through `AppShell` + the hook, no `/api/clips` request before `/api/me` answers.
- `frontend/src/shared/layout/shell.test.tsx` -- add: `homeHref` reaches rail and top-bar wordmark; slot content gets `useRailNavigate` that closes the menu sheet.
- `frontend/src/eslint-boundaries.test.ts` -- add the `@/modules/library` from `src/shared/layout/` case.

**Acceptance Criteria:**
- Given a signed-in page under `(app)`, when it renders, then the rail and the ≡ menu sheet contain the `RecentSwings` slot composed in `src/app/(app)/`, and ESLint reports `no-restricted-imports` for any `@/modules/` import in `src/shared/layout/`.
- Given a player with rows in every state, when the rail renders, then the I/O matrix holds: "Swings" heading, at most 5 rows, `analysis_deleted` omitted, 38px tiles, date titles and finding meta.
- Given a rail row, when it is activated, then the browser goes to `/swing/{analysis_id}`, the phone menu sheet closes, and on that page the row has `aria-current="page"` with the card fill and hairline border.
- Given the player sends a clip and lands on its thread, when the pathname changes, then the rail refetches and the new row shows "Analysing…", refreshing about every 2 s until it settles.
- Given no swings, when the rail renders, then there is no "Swings" heading and "New swing" is the only action; given at least one thread, when the wordmark is activated, then it opens the newest thread, otherwise `/swing/new`.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- verdicts: 24 findings — high 0, medium 0, low 12, false 12, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) The clips hook runs in 2–3 places, so one navigation fires several refetches — every path-change effect runs in the same commit; the first `refetch` sets the query to fetching synchronously and the others join it (`cancelRefetch: false`), so one request goes out (the new protected-layout test and the browser run show one).
  - `[low]` `[reject]` (blind) The rail and `/library` each run their own 2 s interval, so requests can double while both are mounted — real but harmless (one small GET per observer while something is busy); a fix needs observer coordination, more complexity than the cost.
  - `[false]` `[reject]` (blind) Refetch on every route change, not only threads — the AC says "When the pathname changes, then the rail refetches"; the behaviour is the requirement.
  - `[low]` `[reject]` (blind) Same-day rows read alike ("today") for screen readers — the AC fixes the title as the date only; a time would be new, unapproved copy.
  - `[low]` `[reject]` (blind) Broken image if the thumbnail request fails — rare (a 401 sends the player to sign in, deletes come with Stories 5.5/5.6 and invalidate the list); an error state adds state and branches; the library row has the same behaviour.
  - `[low]` `[patch]` (blind) Tile branches untested (result + pending, result without thumbnail, failed with a label) — added cases in `recentSwings.test.tsx`; the pending case also asserts polling continues.
  - `[low]` `[patch]` (blind) The real `SignedInShell` is never rendered with rows — same root as the verification-gap finding; fixed there.
  - `[low]` `[reject]` (blind) Wordmark points to `/swing/new` until the clips load — the spec's matrix sets this fallback; the window is one request long.
  - `[false]` `[reject]` (blind) `railDate` throws on a malformed `created_at` — the server always serialises `created_at` as UTC ISO 8601 with `Z` (`LibraryRow`, Story 5.2); the input cannot be malformed.
  - `[low]` `[patch]` (blind) `index.ts` exports `railDate`, `RECENT_SWINGS_LIMIT`, `useRecentSwings` only for tests — removed; tests import from the module files.
  - `[low]` `[reject]` (blind) Tests use short sleeps and the real clock ("today" fails across midnight) — a run crossing local midnight is rare and the fix rewrites the test timing harness.
  - `[false]` `[reject]` (blind) `aria-current` uses exact equality — thread URLs are exactly `/swing/{analysis_id}` (no sub-routes, Next strips trailing slashes).
  - `[false]` `[reject]` (blind) Screenshots orphaned, no story file in the diff — the spec was left out of the reviewed diff on purpose; it links the screenshots under the verification result and is committed with them.
  - `[false]` `[reject]` (edge) `railDate` on an invalid date — same as the blind finding.
  - `[low]` `[reject]` (edge) Broken image on a failed thumbnail — same as the blind finding.
  - `[false]` `[reject]` (edge) Stale `me.data` keeps polling after a 401 — the registered unauthorized handler calls `queryClient.clear()` and goes to sign in, so `me.data` is gone.
  - `[false]` `[reject]` (edge) Path change before `/api/me` answers is consumed without a refetch — enabling the query after `/api/me` fetches the list anyway; no stale state results.
  - `[false]` `[reject]` (edge) Thumbnail shown when `playback_state=failed` — `thumbnail_url` is non-null only when `thumb.jpg` exists; showing an existing thumbnail is correct and matches the library row.
  - `[low]` `[patch]` (intent) The production composition and upload-to-thread flow are not exercised by tests — composition: fixed by the new `protected.test.tsx` case; the upload → thread → "Analysing…" flow is covered by the D12 browser check (screenshots 02–03).
  - `[low]` `[patch]` (intent) Polling on pending playback untested — fixed by the result + pending case.
  - `[false]` `[reject]` (intent) Top-bar wordmark changed too, wider than the rail — UX-DR5 / EXPERIENCE.md: "Wordmark links … the latest thread when signed in" for every wordmark in the shell; one target for both is the consistent reading.
  - `[false]` `[reject]` (intent) Real backend states and rendering only seen in screenshots — the D12 run used the real backend (`analysing` → `result` with a 320 px thumbnail) and asserted DOM attributes, not only screenshots; backend states are tested in Story 5.2.
  - `[low]` `[patch]` (verification-gap) `SignedInShell` wiring never tested with rows — added "composes the rail's recent swings and points the wordmark at the newest thread" to `protected.test.tsx` (real `AppLayout`, rail rows and both wordmark hrefs).
  - `[false]` `[reject]` (verification-gap, other) `SwingThread.test.tsx` mirrors the old layout with `recentSwings={null}` — that harness tests thread content, which does not depend on the rail slot; no assertion there relies on the slot.

## Design Notes

- **Wordmark target needs a hook**, and `(app)/layout.tsx` is a server component that also exports `instant`, so a small client component `SignedInShell.tsx` next to it does the composition (still the route layer, AR-28).
- **Date:** "today" (lowercase, as the AC writes it; the mockup's "Today" predates club removal) when the local calendar day matches; otherwise `en-GB` "11 Nov"; a different year adds the year ("11 Nov 2025") so old rows stay unambiguous.
- **Tile size:** 38px wide × 42px tall like the mockup (38 × 42.5), `rounded-thumb`.
- **Meta:** plain text `label · band` ("Early extension · high", the band word, not the `ConfidenceBand` component, as in the mockup).
- **Polling covers pending playback too**, so a row's thumbnail appears when the playback copy and thumb are ready; it still stops when nothing listed is analysing or pending.
- **Loading / failure:** the rail is secondary navigation; it renders nothing until data arrives (no heading flash for an empty player) and nothing on failure (the `/library` page shows the load-failure line).
- **Guide page:** the public filming guide keeps its empty-slot shell (Story 3.1, `PublicOrShellFrame` in `src/shared/`); "signed-in page" here means the `(app)` group.

## Verification

**Commands:**
- `cd frontend; npx tsc --noEmit` -- expected: clean.
- `cd frontend; npm test` -- expected: ESLint clean, all Vitest files pass.

**Browser check (D12, story key `5-3-see-my-recent-swings-in-the-rail`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in the session scratchpad; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-3` at 1344×900: sign up a fresh account; rail has no "Swings" heading, wordmark href `/swing/new`; screenshot. Send one tuning-set clip on `/swing/new` (read-only copy); on its thread the rail shows "Swings" and a row "today" / "Analysing…" with `aria-current="page"`; screenshot. Without reload the row turns into the finding meta with a thumbnail; wordmark href is that thread. `resize 390 844`, open ≡: the sheet lists the row; activate it → sheet closes; screenshot. Console: no app errors.
- Clean up: `playwright-cli -s=5-3 close`, stop uvicorn, `next dev` and any worker process, `docker compose stop` (never `down -v`); set the 28 older dev clips back to `pending` if the startup catch-up marked them `failed`.

**Manual checks (D2):** 200 % text in the rail and menu sheet on a real phone; remove the D12 test account from the dev database.

**Verification result (2026-12-06):**
- `npx tsc --noEmit` clean; `npm test`: ESLint clean, 61 files / 1154 tests pass (before review patches).
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams; uvicorn with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`), `playwright-cli -s=5-3` at 1344×900:
  - Fresh account `d12-53-a@example.com`: rail without a "Swings" heading, wordmark `/swing/new` ([01](screenshots/5-3-see-my-recent-swings-in-the-rail/01-empty-rail.png)).
  - Sent `tuning/early-extension/IMG_3359.MOV` (scratch copy): landed on `/swing/2c06505a-…`; the rail showed "Swings" and "today · Analysing…" with `aria-current="page"` ([02](screenshots/5-3-see-my-recent-swings-in-the-rail/02-analysing-row.png)); without reload the row became "Early extension · low" with the 320 px thumbnail, and the wordmark href became the thread ([03](screenshots/5-3-see-my-recent-swings-in-the-rail/03-result-row-active.png)).
  - At 390×844 on `/library`: ≡ opened the sheet with the row ([04](screenshots/5-3-see-my-recent-swings-in-the-rail/04-phone-menu-sheet.png)); activating it went to the thread and closed the sheet; on the thread, activating the current (`aria-current="page"`) row again also closed the sheet; `scrollWidth = 390`. Console: 0 errors. No file name in the backend log.
  - Cleaned up: browser closed, uvicorn and `next dev` stopped (a leftover `next` server process on :3000 was ended), `docker compose stop`. The startup catch-up again wrote the 28 older dev clips `failed`; they were set back to `pending`.

**Manual checks pending (D2):** 200 % text in the rail and menu sheet on a real phone; remove the D12 account `d12-53-a@example.com` from the dev database. Recorded in `manual-checks.md`.

## Auto Run Result

Status: done

**Summary:** The rail and the ≡ menu sheet now list the player's latest five threads from `GET /api/clips` (same query key as `/library`) under a "Swings" heading: 38px tile, local date ("today" / "11 Nov"), finding meta ("Early extension · high", "Analysing…", "Cannot analyse", "Not analysed"); `analysis_deleted` rows are left out; the current thread is `aria-current="page"` on card with a hairline border; the list refetches on each path change and polls about every 2 s while a listed row is analysing or preparing playback. The wordmark (rail and top bar) opens the newest thread, else `/swing/new`. The composition happens in `src/app/(app)/` (`SignedInShell`); `src/shared/layout/` imports no slice.

**Files changed:**
- `frontend/src/shared/layout/{AppShell,RailContent,TopBar,shellContext,index}.tsx|ts` -- `homeHref` prop; `RailNavigateProvider` / `useRailNavigate` so slot links close the menu sheet.
- `frontend/src/modules/library/useRecentSwings.ts` (new) -- query (after `/api/me`), row filter and cap, polling over listed rows, path-change refetch, newest-thread href.
- `frontend/src/modules/library/RecentSwings.tsx` (new) -- the rail list, tiles (thumbnail, dashed, 3 3 rejection tile with ×), `railDate`, `railMeta`.
- `frontend/src/modules/library/{copy,index}.ts` -- "Swings", "today"; exports `RecentSwings`, `useNewestThreadHref`.
- `frontend/src/app/(app)/SignedInShell.tsx` (new), `layout.tsx` -- slot composition.
- Tests: `modules/library/recentSwings.test.tsx` (new), `shared/layout/shell.test.tsx`, `app/protected.test.tsx`, `eslint-boundaries.test.ts`.
- `screenshots/5-3-see-my-recent-swings-in-the-rail/01–04` -- D12 evidence.

**Review:** 24 findings (0 high, 0 medium, 12 low, 12 false). Patched: 6 rows (3 fixes), all low — production layout test with rows, missing tile/polling cases, test-only exports removed from the slice index. Deferred: none. Rejected: listed with reasons in the Review Triage Log.

**Follow-up review recommended:** false (only low entries were patched).

**Verification after the patches:** `npx tsc --noEmit` clean; `npm test` ESLint clean, 61 files / 1157 tests pass. The patches touched tests and the slice index only (no UI change), so the browser check was not repeated.

**Residual risks:** the rail and `/library` each poll on their own interval while both are mounted (up to two small requests per 2 s while something is busy); a thumbnail that fails to load shows the browser's broken-image icon; rows from the same day are told apart only by their finding.
