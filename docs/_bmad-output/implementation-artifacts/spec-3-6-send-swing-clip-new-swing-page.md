---
title: 'Story 3.6: Send a swing clip from the New swing page, on desktop or phone'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: '14cbfc7f897fd3d3c1620fd44677d1b3c2a2b67b'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred:
  - summary: >-
      A stalled upload (Wi-Fi gone mid-send) may never end: `xhr.timeout` is unset, so the echo can freeze with the drop zone disabled.
    evidence: |-
      upload.ts sets `ontimeout` but never `xhr.timeout`. Unverified whether browsers fire `error` when the phone leaves the Wi-Fi; settle by dropping Wi-Fi mid-upload on a real phone. A fix needs a stall watchdog the spec does not define.
    location: >-
      frontend/src/shared/api/upload.ts
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** `/swing/new` is still a dashed "Drop zone" placeholder: a signed-in player cannot send a clip from the web app, although `POST /api/clips` (3.2) and the thread at `/swing/{id}` (3.5) exist. `/api/config` also does not expose the upload limits the frontend must read (AR-24).

**Approach:** Add the upload limits to `ConfigOut`; add one XHR upload helper in `shared/api/` and a disabled-composer line in `shared/conversation/`; build the New swing view in `src/modules/upload/` (coach request + checklist, drop zone, advisory client pre-checks, upload echo with thumbnail and progress, inline refusals, library-full state, phone ready-to-send preview); on `201` replace the URL with `/swing/{analysis_id}`.

## Boundaries & Constraints

**Always:**
- Limits (formats, 15 s, 300 MB, 50 clips) come only from `/api/config` `upload` and `GET /api/me` `clips_count`; no limit literal in frontend code (copy is built from config values).
- `ConfigOut.upload = {formats, max_clip_seconds, max_upload_mb, max_clips_per_player}` built from `Settings` and `app.core.files.CLIP_EXTENSIONS` (order `["mp4","mov"]`).
- Client pre-checks are advisory and run in order: extension (case-insensitive, from the file name) → length (browser-read; unknown length passes) → size (`> max_upload_mb × 1,000,000` bytes, decimal). The server decides everything else.
- Desktop (≥768 px, `matchMedia("(min-width: 768px)")`): a valid dropped or chosen clip sends at once. Phone (<768 px): a valid chosen clip goes to the ready-to-send preview; "Send to the coach" starts the same upload.
- One clip at a time: while an upload runs the drop zone and its file input are disabled; a drop is ignored.
- Upload only through the one XHR helper in `shared/api/` (multipart field `file`, header `X-Requested-With: aicoach`, same origin); a 401 signed-out answer runs the registered unauthorized handler like `apiRequest`.
- Copy exactly (D1), in `src/modules/upload/copy.ts`: drop title "Drop your swing clip here"; drop line "or " + link-styled "choose a file" + " · mp4 or mov · max 15 s" (formats and seconds from config); library note "Goes into your swing library" + "Stored on the AIcoach server until you delete it. Only you can see it."; checklist link "Open the full filming guide" → `/guide`; refusals: format "I read mp4 or mov files."; too long known "That clip is {n} s. I can read up to 15 s — trim it and send it again." (n = whole seconds, `Math.round`); too long unknown "That clip is longer than 15 s. Trim it and send it again."; no video "I couldn't find a video in that file. Send an mp4 or mov clip."; too large "That file is over 300 MB. Trim it and send it again."; library full "Your swing library is full (50 clips). Delete a clip before sending a new one." + link "Go to your swing library" → `/library`; network = `UPLOAD_COPY.network` + "Try again"; unknown/other error = "Couldn't send that clip. Try again." with "Try again"; preview "{n} s of 15 s", "Looks right. Send it when you're ready.", "Send to the coach", "Choose a different clip"; composer "You can ask the coach once the result is ready."
- The checklist is the six `GUIDE_STEP_COPY[slug].rule` lines in `GUIDE_STEPS` order, imported from `@/modules/guide` (index only).
- Inline messages sit under the drop zone (shared `InlineMessage`), clear when a new file is chosen or dropped or on Try again; never a modal or banner.
- Upload echo: `PlayerMessage` echo gains optional `thumbnailUrl` and `progress` (0–1): first-frame thumbnail, file name, browser length in mono (omitted if unknown), 4 px clay bar along the bubble's bottom edge with `role="progressbar"`; never fps.
- On `201`: invalidate `queryKeys.me`, then `router.replace("/swing/{analysis_id}")`.
- Tokens/utility classes only; no word "save"; 44 px touch targets; phone: no horizontal scroll at 390 px; primary button 56 px on phone (existing `Button`).

**Never:**
- No Evidence panel/drawer/tray (3.7), no outcome views (3.8/3.9), no live composer (Epic 6), no save toggle anywhere, no fps shown before the server reports it.
- No new env variable, no `.env` edit, no change to upload validation order or error codes in the backend; no `sprint-status.yaml` edit; no PRD/UX edits.
- No hand-written API types (regenerate `openapi.json` + `schema.d.ts`).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Desktop valid | 1344 px, `swing.MOV` 3.8 s | echo (thumb, name, "3.8 s", bar fills), drop zone disabled; 201 → URL `/swing/{id}` | — |
| Wrong format | `clip.avi` / `notes.txt` | nothing uploaded; "I read mp4 or mov files." | next choice clears it |
| Too long (browser) | 22.4 s mp4 | nothing uploaded; "That clip is 22 s. …" | — |
| Unknown length | HEVC `.mov` metadata unreadable | check passes; uploads; server decides | — |
| Server 415/422/409/413 | codes listed | matching inline message; drop zone usable again (except library full) | bare 413 (non-envelope) → `upload_too_large` |
| `clip_too_long` from server | browser length known / unknown | 15 s line with n / "longer than 15 s" line | — |
| Network drop | XHR `error`/`abort`-less failure | network line + "Try again" re-sends the same file | — |
| Library full | `clips_count >= max_clips_per_player` or 409 | drop zone disabled (paper-2 fill, ink-2 text), full message + `/library` link | — |
| Phone valid | 390 px, chosen 3.8 s mp4 | ready-to-send preview; "Send to the coach" uploads; "Choose a different clip" reopens the picker | — |
| Loading | config or me pending | dashed placeholders in final layout, no spinner | config/me failure → `LoadFailed` |

</intent-contract>

## Code Map

- `backend/app/modules/system/schemas.py:ConfigOut` -- add `upload: UploadLimitsOut`; `service.py:get_config` fills it from `Settings` (`MAX_CLIP_SECONDS`, `MAX_UPLOAD_MB`, `MAX_CLIPS_PER_PLAYER`) and `app/core/files.py:22 CLIP_EXTENSIONS`.
- `backend/tests/test_config.py` -- exact-dict assertions at the mock-mode test and `test_config_is_public…` (field set) must include `upload`.
- `backend/app/modules/swings/upload/service.py` -- read-only: check order and codes (`library_full` 409, `unsupported_format` 415, `no_video_stream`/`clip_too_long` 422, `upload_too_large` 413). Route `POST /api/clips` returns `201 {analysis_id, clip_id}`.
- `Caddyfile` -- `request_body max_size 300MB` → bare 413 (non-JSON body).
- `frontend/openapi.json`, `src/shared/api/schema.d.ts` -- regenerate (`cd backend; uv run python -m app.export_openapi`; `cd frontend; npm run gen:api`).
- `frontend/src/shared/api/client.ts` -- `ApiError`, `CSRF_HEADER/VALUE`, `isEnvelope`, private `unauthorizedHandler` (expose a small internal hook for the XHR helper); `index.ts` exports.
- `frontend/src/shared/api/useConfig.ts`, `useMe.ts`, `queryKeys.ts` -- config (`staleTime: Infinity`), me (`clips_count`), keys.
- `frontend/src/shared/conversation/PlayerMessage.tsx` -- extend echo (`thumbnailUrl?`, `progress?`); `index.ts`, `copy.ts` -- add `DisabledComposer` + its copy.
- `frontend/src/modules/upload/{copy.ts,index.ts,SwingThread.tsx}` -- slice from 3.5; reuse `UPLOAD_COPY.request`, `.network`, `.retry`; `format.ts` clock time.
- `frontend/src/modules/guide/index.ts` -- `GUIDE_STEP_COPY`, `GUIDE_STEPS`, `GUIDE_HREF`.
- `frontend/src/shared/ui/` -- `Button` (primary 56 px on phone), `InlineMessage` (role=alert), `LoadFailed`, `Placeholder`.
- `frontend/src/shared/layout/PageHeader.tsx` -- page title "New swing" (also phone top bar).
- `frontend/src/app/(app)/swing/new/page.tsx` + `page.test.tsx` -- replace placeholder with `<NewSwing />`; keep `metadata`/`instant`.
- `frontend/src/modules/upload/SwingThread.test.tsx` -- test pattern (fetch stub, own `QueryClient`, `vi.mock("next/navigation")`).
- `frontend/src/app/globals.css` -- tokens (`keyframe-ground`, `paper-2`, `clay`, `hairline`, `ink-2`, `rounded-lg`, `max-w-thread-width`); numeric spacing 7 = 32 px, 8 = 64 px (prefer arbitrary px).
- `frontend/src/style-rules.test.ts`, `src/eslint-boundaries.test.ts` -- must stay green.
- Mockups `ux-designs/ux-AIcoach-2026-11-11/mockups/02-upload.svg` (waiting frame), `03-upload-mobile.svg` (choose clip + ready to send) -- visual reference.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/system/schemas.py`, `service.py` -- `UploadLimitsOut` + `ConfigOut.upload` -- AR-24.
- `backend/tests/test_config.py` -- update exact dicts and field set; assert `upload == {"formats": ["mp4","mov"], "max_clip_seconds": 15, "max_upload_mb": 300, "max_clips_per_player": 50}` and that it follows settings overrides.
- `frontend/openapi.json`, `src/shared/api/schema.d.ts`, `src/shared/api/index.ts` -- regenerate; export `UploadLimits`, `ClipUploadOut` types.
- `frontend/src/shared/api/upload.ts` (+ `client.ts` tweak) -- `uploadClip(file, { onProgress })` → `Promise<{analysis_id, clip_id}>` with `abort()`-capable handle optional; errors: envelope → `ApiError(status, code)`; non-envelope 413 → `ApiError(413, "upload_too_large")`; other non-envelope → `ApiError(status, "unknown_error")`; network `error`/`timeout` → `UploadNetworkError`; signed-out 401 runs the unauthorized handler.
- `frontend/src/shared/api/upload.test.ts` -- fake `XMLHttpRequest`: header + field name, progress callback, 201 parse, envelope codes, bare 413 mapping, network error, 401 handler.
- `frontend/src/shared/conversation/{PlayerMessage,DisabledComposer,copy,index}.tsx` + `conversation.test.tsx` -- echo thumbnail/progress bar (no fps), disabled composer line.
- `frontend/src/modules/upload/precheck.ts` + `precheck.test.ts` -- pure `precheckClip({name, size, durationS|null}, limits)` → `null | {kind: "format"|"too_long"|"too_large", seconds?}`; tests: extension case-insensitive (`.MOV`, `.Mp4`), no extension, 14.9/15.0/15.4/22.4 s, unknown length passes, size boundary.
- `frontend/src/modules/upload/uploadMessages.ts` + test -- `refusalMessage(refusal | code, {browserSeconds, limits})` for every code incl. bare-413 mapping result, `library_full`, unknown.
- `frontend/src/modules/upload/clipInfo.ts` -- browser `readClipInfo(file)` → `{durationS|null, thumbnailUrl|null}` via `<video>` metadata + first frame to canvas (JPEG data URL); 4 s timeout; never throws; revokes the object URL.
- `frontend/src/modules/upload/useIsDesktop.ts` -- `useSyncExternalStore` on `matchMedia("(min-width: 768px)")`, server snapshot desktop.
- `frontend/src/modules/upload/{NewSwing,DropZone,ReadyToSend,Checklist}.tsx`, `copy.ts`, `index.ts` -- the view: PageHeader "New swing"; coach message (request line + checklist + guide link); upload echo while sending; drop zone (or ready-to-send on phone); inline message; `DisabledComposer`. Drop zone is a `<label>`/button that opens a hidden `<input type="file" accept="video/mp4,video/quicktime,.mp4,.mov">`, with drag-over/drop handlers on desktop.
- `frontend/src/modules/upload/NewSwing.test.tsx` -- fetch stub for config/me, mocked `readClipInfo`, fake XHR: renders copy/checklist/guide link/composer; desktop valid file → upload starts, echo + progress, drop zone disabled, 201 → `router.replace`; format and too-long refusals (no XHR); unknown length uploads; each server code → message; network → Try again re-sends same file; library full from `/api/me` disables; phone (`matchMedia` false) → preview → Send uploads, Choose a different clip clicks the input.
- `frontend/src/app/(app)/swing/new/page.tsx`, `page.test.tsx` -- render `NewSwing`; test metadata/instant and that the module view mounts.

**Acceptance Criteria:**
- Given a signed-in player with fewer than the limit opens `/swing/new` in a browser, when the page renders, then the coach message with six checklist rules and a `/guide` link, the drop zone with the library note (no toggle) and the disabled composer line are visible, and no text in the page source contradicts config limits.
- Given a desktop browser, when a valid tuning clip is chosen, then a `POST /api/clips` with `X-Requested-With: aicoach` is made, the echo shows the thumbnail, file name and length with a progress bar, and the URL becomes `/swing/{analysis_id}` showing the 3.5 thread.
- Given a 390×844 viewport, when a valid clip is chosen, then the ready-to-send preview appears and "Send to the coach" uploads it; `document.documentElement.scrollWidth <= 390`.
- Given `npm test`, then ESLint boundaries, style rules and the new Vitest tests pass.

## Design Notes

- **Config shape.** The spine says `/api/config` returns the app limits but names no fields; a nested `upload` object keeps them grouped and typed. `formats` lists lowercase extensions; the UI joins them with " or ".
- **Size pre-check.** Not named in the AC but the 300 MB limit is in the same list and the server refuses after streaming 300 MB; refusing early with the approved `upload_too_large` copy is the conservative reading (advisory like the others).
- **Unknown error.** The AC lists only the five codes; any other failure (5xx, unknown) needs a line so the player is never stuck: "Couldn't send that clip. Try again." follows the approved load-failure pattern and re-sends the same file.
- **Phone picker.** The drop zone stays the same card on the phone (AC: "taps 'choose a file'"); drag-and-drop handlers are inert there. "Choose a different clip" clicks the same hidden input.
- **Thumbnail.** Captured in the browser only for the echo/preview; nothing is uploaded besides the clip. If the browser cannot decode the clip (HEVC), the echo shows a keyframe-ground box without an image.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass.
- `cd backend; uv run lint-imports` -- expected: contracts kept.
- `cd frontend; npm run gen:api; npm test; npx tsc --noEmit; npm run build` -- expected: clean, schema fresh.

**Browser check (D12, story key `3-6-send-swing-clip-new-swing-page`):**
- Start: `docker compose up -d db proxy` (host upstreams `host.docker.internal:8000/3000`), backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=3-6` at 1344×900: sign up `d12-36-…@example.com`; `/swing/new` shows coach message + checklist + guide link, drop zone copy, library note, disabled composer line; choose a `.txt` → "I read mp4 or mov files."; choose a generated 20 s mp4 (ffmpeg in scratch) → "That clip is 20 s. …"; choose a tuning clip (read only) → echo with thumbnail and progress, then URL `/swing/{id}` and thread. Screenshot the waiting state and a refusal.
- 390×844: `/swing/new` → choose a tuning clip → ready-to-send preview ("n s of 15 s", coach line, buttons); screenshot; "Send to the coach" → thread; no horizontal scroll.
- Console: no app errors. Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-6-send-swing-clip-new-swing-page/`.
- Clean up: `playwright-cli -s=3-6 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Phone on the same Wi-Fi via `http://<laptop-ip>:8080` sends a clip and opens the thread (setup-guide §6.3); native Photos/Files picker; HEVC `.mov` from an iPhone passes the client check; library-full state with 50 real clips; remove the `d12-36-…` test account.

## Verification Result

- Backend `uv run pytest -q`: 976 passed, 34 skipped, 1 failed on the first run (`test_openapi.py::test_system_routes_are_in_the_contract` listed the exact `ConfigOut` fields); that test now also expects `upload` and the `UploadLimitsOut` fields, and passes. `uv run lint-imports`: 4 kept, 0 broken.
- Frontend: `npm run gen:api` (schema fresh), `npm test` (ESLint + 639 Vitest tests, 41 files) passed, `npx tsc --noEmit` clean, `npm run build` compiled.
- Browser check (D12) on :8080 (`docker compose up -d db proxy`, uvicorn with `LLM_MODE=mock`, scratch `DATA_DIR`, `npm run dev`), `playwright-cli -s=3-6`:
  - 1344×900: signed up `d12-36-…@example.com` → `/swing/new` shows the request line, the six checklist rules, "Open the full filming guide" → `/guide`, the drop zone copy "or choose a file · mp4 or mov · max 15 s", the library note and the disabled composer line. `.txt` → "I read mp4 or mov files."; generated 20 s mp4 → "That clip is 20 s. I can read up to 15 s — trim it and send it again." (no upload). Tuning clip `IMG_3373.MOV` (HEVC, 1.7 s) → echo with thumbnail, name, "1.7 s", clay bar, drop zone disabled; then `/swing/{id}` with the 3.5 thread.
  - The check caught a black thumbnail: Chromium reads back an all-black frame just after `seeked` for a hardware-decoded clip; `readClipInfo` now retries the draw every 100 ms for up to 1.5 s while the frame is all black.
  - 390×844: chosen clip → ready-to-send preview ("1.7 s of 15 s", coach line, library note, 56 px "Send to the coach", "Choose a different clip"); Send → thread; `scrollWidth` 390.
  - Console: no errors. Screenshots: [desktop refusal](screenshots/3-6-send-swing-clip-new-swing-page/desktop-refusal.png), [desktop sending](screenshots/3-6-send-swing-clip-new-swing-page/desktop-sending.png), [phone ready to send](screenshots/3-6-send-swing-clip-new-swing-page/phone-ready-to-send.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Design decisions taken while building:** a non-envelope 502/503/504 from the upload (proxy answering for a stopped backend) shows the network line, like the 3.5 thread; leaving the page mid-upload aborts the XHR; the picker `accept` is built from the config formats.

**Manual checks pending (D2):** real phone on Wi-Fi with the native picker; iPhone HEVC `.mov` passes the client check; library-full state with 50 real clips; remove the `d12-36-…` test account. Recorded in `manual-checks.md`.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 34 findings — high 0, medium 3, low 21, false 8, maybe-false 2
- findings:
  - `[low]` `[patch]` (blind) too-long line rounds 15.3 s to "15 s. I can read up to 15 s" — `tooLong()` now falls back to the "longer than 15 s" line when the rounded value is not above the limit.
  - `[maybe-false]` `[defer]` (blind) a stalled upload never ends (`xhr.timeout` unset, `ontimeout` dead) — would need a real Wi-Fi drop to see whether the browser fires `error`; if true medium; fix needs a stall watchdog the spec does not define. Recorded in `deferred`.
  - `[low]` `[reject]` (blind) client size check ignores multipart overhead, so a file within a few hundred bytes of 300 MB gets Caddy's bare 413 after uploading — only at the exact boundary, and the player still gets the correct too-large line.
  - `[low]` `[reject]` (blind) no visible state while the browser reads the clip — metadata normally loads in well under a second; a new "checking" UI is added complexity without approved copy.
  - `[low]` `[patch]` (blind) `clipInfo.ts` untested — `clipInfo.test.ts` added (error, timeout, non-finite duration, revoke, never rejects). Same root cause as VG4.
  - `[low]` `[patch]` (blind) drag-over highlight flickers on child elements — `onDragLeave` ignores leaves into the card's own children.
  - `[low]` `[reject]` (blind) library-full flag from a 409 never clears — clips can only be deleted on another page, and returning remounts the view (state reset, `/api/me` refetched on mount).
  - `[low]` `[reject]` (blind) MIME map and `CLIP_FORMAT_ORDER` are local knowledge — formats are fixed mp4/mov by the PRD; no caller diverges today.
  - `[false]` `[reject]` (blind) copy builders break with three formats or a leading "mov" — config only ever returns `["mp4","mov"]` (`CLIP_EXTENSIONS`), so "mp4 or mov" / "an mp4" is what renders.
  - `[low]` `[patch]` (blind) keyboard focus lost when the "choose a file" button becomes natively disabled — button now uses `aria-disabled` and stays focusable; the handler already ignores clicks while disabled.
  - `[low]` `[reject]` (blind) several dropped files: only the first is sent, silently — needs new unapproved copy; the picker has no `multiple`.
  - `[false]` `[reject]` (blind) shared `CONFIG` mutation is order-fragile — tests in one file run sequentially and the mutation is restored in `finally`; MIME of fixtures is irrelevant to code that checks names only.
  - `[low]` `[reject]` (blind) stale progress callback guard untested — a one-line identity check; no reachable path found where a stale XHR reports after a retry (retries happen only after the previous XHR settled).
  - `[low]` `[reject]` (blind) backend test repeats settings defaults — `app_env` fixture isolates env; the literals are the spec'd values the test is meant to pin.
  - `[false]` `[reject]` (intent) phone over LAN / native picker / HEVC not exercised — D2: recorded as manual checks in `manual-checks.md`; the 390×844 browser check covered the phone flow.
  - `[false]` `[reject]` (intent) drop zone 640 px not set — the shell's content column is `max-w-thread-width` (640 px, `AppShell.tsx:69`) and the zone fills it.
  - `[low]` `[reject]` (intent) size pre-check beyond the listed AC — documented in Design Notes as the conservative reading; uses approved copy.
  - `[false]` `[reject]` (intent) handoff to the 3.5 thread only asserted via `router.replace` — the browser check opened `/swing/{id}` with the thread after a real upload, desktop and phone.
  - `[low]` `[reject]` (intent) extra copy for 5xx/unknown and 502–504 as network — documented in Design Notes so the player is never stuck; mirrors the 3.5 thread.
  - `[low]` `[patch]` (verification-gap) 502 gateway answer during upload not tested to show the network line — test added.
  - `[low]` `[patch]` (verification-gap) signed-out 401 during upload not tested to stay silent — test added (no alert, no Try again).
  - `[medium]` `[patch]` (verification-gap) unmount mid-upload abort untested — test added; grouped with the edge-case unmount finding below.
  - `[low]` `[patch]` (verification-gap) `readClipInfo` timeout/never-throws unpinned — same fix as the blind `clipInfo` row.
  - `[medium]` `[patch]` (edge) unmount while `readClipInfo` is pending still starts the upload and later `router.replace` — mounted ref checked after the await; tests for both unmount cases.
  - `[low]` `[reject]` (edge) `serverFull` never reset — same as blind library-full row.
  - `[false]` `[reject]` (edge) 2xx without ids offers a duplicate-creating retry — `POST /api/clips` always answers `201 UploadOut` (contract test); unreachable.
  - `[false]` `[reject]` (edge) browser-aborted XHR shows the generic line — `onabort` only fires from `abort()`, which only our signal calls; a page unload leaves no UI.
  - `[medium]` `[patch]` (edge) a failed background refetch of config/me swaps the view to LoadFailed mid-upload — an error counts as a load failure only when that query has no data; test added.
  - `[low]` `[reject]` (edge) phone: a refused "different clip" discards the ready clip — the refusal line shows and the player picks again; keeping both states adds branches.
  - `[maybe-false]` `[reject]` (edge) ready-to-send while the library fills elsewhere — needs a second tab adding clips; if true only low (the 409 line still appears).
  - `[low]` `[patch]` (edge) rounding contradiction — same fix as the blind row.
  - `[false]` `[reject]` (edge) empty `formats` lets everything through — `formats` comes from the non-empty `CLIP_EXTENSIONS` constant.
  - `[low]` `[reject]` (edge) multi-file drop silent — same as the blind row.
  - `[low]` `[patch]` (edge) dragleave flicker — same fix as the blind row.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** `/swing/new` now sends a clip. The coach asks for one down-the-line swing with the six guide rules (from the guide slice) and a link to `/guide`; the dashed drop zone carries the library note (information only) and the disabled composer line sits below. Client pre-checks (format → browser length → size) are advisory and read every limit from the new `/api/config` `upload` object. Desktop sends at once through the one XHR helper (`X-Requested-With: aicoach`, progress events); the echo shows a browser-captured first-frame thumbnail, file name, length in mono and a 4 px clay bar; on `201` it refreshes `/api/me` and replaces the URL with `/swing/{analysis_id}`. Phone (<768 px) goes to the ready-to-send preview first. Server refusals, Caddy's bare 413, network failures (with Try again re-sending the same file) and the library-full state each show their inline line under the drop zone.

**Files changed:**
- `backend/app/modules/system/schemas.py`, `service.py` -- `UploadLimitsOut` and `ConfigOut.upload` from `Settings` + `CLIP_EXTENSIONS`.
- `backend/tests/test_config.py`, `test_openapi.py` -- config contract includes `upload`; limits follow settings overrides.
- `frontend/openapi.json`, `src/shared/api/schema.d.ts`, `index.ts` -- regenerated contract; `UploadLimits`, `ClipUploadOut` types.
- `frontend/src/shared/api/upload.ts` (+ `client.ts` hook, `testing/fakeXhr.ts`, `upload.test.ts`) -- the one XHR upload helper and its tests.
- `frontend/src/shared/conversation/PlayerMessage.tsx`, `DisabledComposer.tsx`, `copy.ts`, `index.ts`, tests -- echo thumbnail + progress bar; disabled composer line.
- `frontend/src/modules/upload/{NewSwing,DropZone,ReadyToSend,Checklist}.tsx`, `precheck.ts`, `uploadMessages.ts`, `clipInfo.ts`, `useIsDesktop.ts`, `copy.ts`, `index.ts` + tests -- the New swing view.
- `frontend/src/app/(app)/swing/new/page.tsx`, `page.test.tsx` -- route renders `NewSwing`.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/3-6-send-swing-clip-new-swing-page/*` -- D2 checks, D12 evidence.

**Review findings:** 34 (high 0, medium 3, low 21, false 8, maybe-false 2). Patched: 2 medium entries (unmount while checking/sending starts or keeps an upload; failed background refetch swapped the view to LoadFailed) and low entries (too-long rounding contradiction, dragleave flicker, focus loss on the natively disabled button, tests for 502-as-network, signed-out 401, unmount abort and `clipInfo`). Deferred: 1 (stalled upload without a timeout, unverified). Rejected: 8 false and 13 low/maybe-false with reasons in the triage log (size-boundary overhead, no checking-state UI, library-full flag reset, MIME map, multi-file drop, shared test config, stale progress guard, backend default literals, ready-clip discard, ready while library fills elsewhere, size pre-check and 5xx copy beyond the AC).

**Deviation recorded:** `clip_too_long` / browser-too-long lines show "That clip is longer than 15 s. Trim it and send it again." whenever the rounded browser length is not above the limit (e.g. 15.3 s, or a server refusal for a clip the browser read as 3.8 s), instead of a self-contradicting "That clip is 15 s. I can read up to 15 s".

**Follow-up review recommended:** true -- patched counts by verdict: high 0, medium 2, low 6 entries. Unverified risk: the patched unmount guard, the background-refetch tolerance and the `aria-disabled` button were verified in jsdom only; the D12 browser check ran before these patches.

**Verification:** backend `uv run pytest -q` 977 passed, 34 skipped; `lint-imports` 4 kept, 0 broken (backend unchanged by the patches). Frontend after patches: `npm run gen:api` fresh, `npm test` (ESLint + 653 Vitest tests, 42 files) passed, `npx tsc --noEmit` clean, `npm run build` compiled. D12 browser check passed at 1344×900 and 390×844 (see Verification Result).

**Residual risks:** browser check not re-run after the review patches; a stalled upload may hang (deferred); real phone over Wi-Fi, iPhone HEVC and 50-clip library-full checks are manual (D2, `manual-checks.md`).
