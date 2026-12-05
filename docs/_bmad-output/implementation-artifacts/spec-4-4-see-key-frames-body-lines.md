---
title: 'Story 4.4: See my key frames with my body lines drawn on them'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '299ab98a5947df4268f8a5e8ad3d09ae08d87390'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The worker already stores the key-frame JPEGs and the result already carries normalised overlay geometry, but nothing serves the JPEGs and the Evidence panel/drawer/tray still shows plain pin boxes for the frames, so the player cannot see the fault on their own swing.

**Approach:** Add an owner-only `GET /api/analyses/{analysis_id}/keyframes/{event}` that streams the JPEG through `FileStore`, then a shared `KeyFrame` component (JPEG letterboxed in a 322:360 `keyframe-ground` box + SVG overlay in DESIGN.md tokens, caption, alt text) that the result's Evidence frame entries render, with a larger bottom sheet on activation and the 3px teal outline when cited.

## Boundaries & Constraints

**Always:**
- Route: `event` is a plain `str` path parameter checked against `KEY_FRAME_EVENTS` (`address|top|impact`) **before** any path is built; unknown event → `404 not_found` envelope (not 422). Then the analysis must be the user's (`repo.get_analysis_with_clip`) with `status == "result"`, else `not_found()`. The path comes only from `FileStore.key_frame(user_id, analysis_id, event)` (UUIDs + validated event, `_check` applied); missing file → `not_found()`. Success: `200`, `Content-Type: image/jpeg`, `Cache-Control: private, no-cache` (a retry rewrites the files). Signed out → `401` through `CurrentUser`. A cookie is enough (GET, no CSRF), so a plain `<img src>` works.
- OpenAPI: the 200 response documents `image/jpeg` (binary string); `responses=error_responses(401, 404, 422, 500)`; `operation_id="get_key_frame"`. Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `schema.d.ts` (`npm run gen:api`).
- Key frame component lives in `frontend/src/shared/evidence/` and takes data, not API calls: `src`, `width`, `height`, `overlay` (the generated `KeyFrame` overlay type), `name` (the `EvidenceItem.label`, e.g. "Impact frame"), `time` and `alt`. The JPEG fills a 322:360 box on `bg-keyframe-ground` with `object-contain` (never cropped); one SVG `viewBox="0 0 322 360"` covers the box and maps a normalised point to `ox + x·w, oy + y·h`, where `w×h` is the image scaled to fit (`s = min(322/width, 360/height)`) and `ox, oy` centre it. Stroke widths are in these units, so they scale with the box.
- Overlay drawing (DESIGN.md `key-frame`, landing `KeyFrame.tsx` classes): `pose` segments → ghost-body capsules (`stroke-ghost-body`, round caps, width ~21, `opacity-[.17]`) under a 3.4 `stroke-body-line` skeleton with round caps/joins; `pose` points → dots r 5.6, `fill-keyframe-ground stroke-body-line` 2.6; `hip` point with `ring` → ring r 13 (2, `opacity-80`) + dot r 6.5; `address_line` → `stroke-paper` 2.4, `strokeDasharray="9 7"`, `opacity-75`; `ghost` (address pose on impact) → `stroke-body-line` 2.4, `"7 6"`, `opacity-40`; `dimension` arrow → `stroke-body-line` 3 with arrowhead and its `label` text drawn verbatim (the result's `display`; the frontend formats no number); `backswing_path` solid / `downswing_path` dashed `"7 6"` polylines, `stroke-body-line` 2.4. Unknown role/kind is skipped. No graph paper, axes or ticks; teal is never used inside the overlay.
- Caption under the frame: `name` in `type-frame-label`, time in `type-mono-meta` = `(t_ms/1000).toFixed(2) + " s"` (e.g. "2.07 s"); no `t_ms` → no time. Alt text: `"{name}, {time}. {what the overlay shows}."` built by a pure helper from the overlay roles present (body lines; hip ringed; dashed line through the address hip; address pose dashed; hand path: backswing solid, downswing dashed) and, when a `dimension` arrow is present, `"{deciding measurement label}: {arrow label}, measured from the dashed address line."`. All of this copy lives in `shared/evidence/copy.ts`.
- Evidence model: pin entries gain an optional `frame` (`src, width, height, overlay, name, time, alt`). For a `result`, `analysisEvidence` puts in the frame slots the key frames of the main finding's rule events — the `key_frame` evidence items cited by the main verified fault's `chain[*].evidence_ids` (order: address, top, impact) — and the other key frames after the measurements; with no verified main fault (no fault, observation only) the slots stay address + impact. Each frame entry with a `result.key_frames` item for its event gets `frame` with `src = /api/analyses/{encodeURIComponent(id)}/keyframes/{event}`. While queued/running nothing changes from Story 3.7.
- A frame entry with `frame` renders the `KeyFrame` inside its button (pin in the corner, panel width from the existing 2-column `gap-4` grid ≈164px; tray `w-[140px]`); no spinner while the JPEG loads (the ground box shows). If the `<img>` errors, the entry falls back to the Story 3.7 dashed box with pin and frame label.
- Activating a frame entry (click, tap, Enter, Space) selects it and opens a `KeyFrameSheet` (shared `Sheet`, title = frame name, the same `KeyFrame` larger, `md:max-w-[480px]`). The provider owns it: `overlay` gains `"frame"` + `frameKey`, so opening it closes the drawer/tray (sheets never stack; from the phone tray the sheet replaces it). Esc, scrim tap and swipe down close it (Sheet); focus moves in and returns to the opener if still in the document, else to the Evidence chip.
- Cited state: the selected frame entry's frame box gets `outline-[3px] outline-offset-[3px] outline-evidence-teal` (3px outside the frame); measurement entries keep the 3.7 style.

**Never:**
- No change to the engine, `AnalysisResult`, `rules.yaml`, the worker's key-frame import or the DB (no migration).
- No club line, ball or floor band: the result has no club or floor geometry (see Design Notes); the frontend never invents geometry.
- No new slice for this mapping: the Evidence mapping stays in `modules/upload/evidence.ts` (see Design Notes). `shared/` never imports a slice.
- Never print `.env` or the key; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR` (read only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path | own `result`, `impact.jpg` stored | `200 image/jpeg`, the stored bytes | — |
| Other player | analysis of player A, cookie of player B | `404 not_found` envelope, no bytes | — |
| Unknown / deleted id | random UUID | `404 not_found` | — |
| Not a result | status `queued`, `running`, `failed` or `rejection` (even with JPEGs on disk) | `404 not_found` | — |
| Missing frame | `result` but no `top.jpg` | `404 not_found` | — |
| Bad event | `club`, `..`, `IMPACT`, `address.jpg` | `404 not_found`; `FileStore` never called | — |
| Signed out | no cookie | `401` envelope | — |
| Image fails | `<img>` `error` event | dashed placeholder with pin + frame label stays | no retry loop |
| No main fault | `main_finding: "no_fault"` | address + impact frames | — |
| Over the top | main fault rule `[top, impact]` | frame slots top, impact | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/analysis/routes.py` -- router `prefix="/api"`; add the key-frame route next to `get_analysis` (same `CurrentUser` + `get_session` signature). Use `FileResponse`/`Response` with `media_type="image/jpeg"`.
- `backend/app/modules/swings/analysis/service.py:26,46` -- `_RESULT_STATUSES`, `get_analysis_view` pattern (`repo.get_analysis_with_clip(session, user_id=, analysis_id=)` → `not_found()`); add `key_frame_path(session, *, user_id, analysis_id, event) -> Path`.
- `backend/app/core/files.py:25,57,94,105,111` -- `FileStore`, `keyframes_dir`, `_check`, `_uuid`, `get_file_store()`. Add `key_frame(user_id, analysis_id, event) -> Path` that refuses an event not in `KEY_FRAME_EVENTS` with `ValueError` (core may import `aicoach_engine`).
- `backend/engine/src/aicoach_engine/evidence.py:72-77` -- `KEY_FRAME_EVENTS`, `KEY_FRAME_LABELS` (read only); `:290-340` what each frame's overlay holds; `:180-185` chain cites the deciding measurement + the rule's key frames.
- `backend/app/core/errors.py:99,213` -- `not_found()`, `error_responses()`.
- `backend/tests/test_analysis_read.py` -- `_upload`, `_set(analysis_id, **values)`, `stub.fault_result(get_rule_table()).model_dump(mode="json")`, 404/401 test patterns; key-frame tests write bytes under `DATA_DIR/users/{uid}/analyses/{aid}/keyframes/` themselves (`tests/swings_stub_engine.py:39` `TINY_JPEG`).
- `backend/tests/test_openapi.py:32-44` -- `test_every_2xx_response_is_a_named_model` reads `application/json`; allow `image/jpeg` for `get_key_frame` only (explicit allow-list), plus a contract test for the new operation.
- `frontend/src/modules/upload/evidence.ts` -- `analysisEvidence(view)` slots (`address`, `impact`, `measurement`, top in `extra`); extend for result frames per Boundaries. `evidence.test.ts` alongside.
- `frontend/src/modules/upload/SwingThread.tsx:129-130` -- registers the model via `useRegisterEvidence` (memoised).
- `frontend/src/shared/evidence/model.ts`, `EvidenceEntryBox.tsx`, `EvidenceContent.tsx:77-87`, `EvidenceTray.tsx`, `EvidenceDrawer.tsx`, `EvidencePanel.tsx`, `EvidenceProvider.tsx`, `copy.ts`, `index.ts`, `evidence.test.tsx` (patterns: `stubWidth`, harness with `useRegisterEvidence`, `data-slot` queries).
- `frontend/src/shared/ui/sheet.tsx:19-28,88-95` -- `Sheet` props and the `openSheets` no-stacking map; `SWIPE_CLOSE_PX`.
- `frontend/src/modules/landing/illustrations/KeyFrame.tsx` -- static landing art with the exact stroke classes/widths to copy (cannot be imported from `shared/`).
- `frontend/src/app/globals.css:32-88` -- tokens `keyframe-ground`, `body-line`, `ghost-body`, `paper`, `evidence-teal`; `type-frame-label`, `type-mono-meta`.
- `frontend/src/shared/api/index.ts` + `schema.d.ts` -- add aliases `KeyFrame`, `OverlayItem` (union) after `gen:api`.
- DESIGN.md `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md:389-396,639,645-647`; mockup `mockups/04-result.svg` symbols `r3-01-4-kf-*` (read only).

## Tasks & Acceptance

**Execution:**
- `backend/app/core/files.py` -- `FileStore.key_frame(...)` per Boundaries.
- `backend/app/modules/swings/analysis/service.py`, `routes.py` -- service lookup + route per Boundaries.
- `backend/tests/test_key_frames.py` (new) -- every backend I/O row (incl. bytes and headers, `FileStore` not called for a bad event via monkeypatch), `FileStore.key_frame` unit tests.
- `backend/tests/test_openapi.py`, `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/api/index.ts` -- contract + regenerated types + aliases.
- `frontend/src/shared/evidence/KeyFrame.tsx` (new) -- `KeyFrame` (box, img, overlay SVG, caption) and pure helpers `frameTime(t_ms)`, `keyFrameAlt(...)`, `fitRect(width,height)` (may sit in `keyframe.ts`).
- `frontend/src/shared/evidence/KeyFrameSheet.tsx` (new), `EvidenceProvider.tsx`, `EvidencePanel.tsx` -- `"frame"` overlay + `openFrame(key)`, sheet mounted once, focus return.
- `frontend/src/shared/evidence/model.ts`, `EvidenceEntryBox.tsx`, `copy.ts`, `index.ts` -- `frame` on pin entries, frame rendering, image-error fallback, 3px cited outline.
- `frontend/src/modules/upload/evidence.ts` -- result frame slots + `frame` data.
- `frontend/src/shared/evidence/keyframe.test.tsx` (new), `evidence.test.tsx`, `frontend/src/modules/upload/evidence.test.ts` -- Vitest: fit rect for portrait/landscape (no crop, centred), overlay elements per role with the dash arrays and widths, arrow label verbatim, caption "2.07 s", alt text for address/impact/top, image error → placeholder, activation by click/Enter/Space opens the sheet with the same overlay, Esc/scrim close and focus return, opening from the tray closes the tray, cited outline class, early-extension slots address+impact, over-the-top slots top+impact, no-fault slots address+impact, `src` URL encoding.

**Acceptance Criteria:**
- Given a signed-in owner and a `result` analysis with stored key frames, when `<img src="/api/analyses/{id}/keyframes/impact">` loads in the browser, then the JPEG shows (200, `image/jpeg`) with only the session cookie.
- Given a finished early-extension result at ≥1344px, when the thread is open, then the Evidence panel shows the address and impact key frames side by side (~164px, 16px gap) with body lines, the ringed hip, the dashed address line on both, the dashed address pose and the "+…" arrow labelled with the result's display on impact, captions "Address frame"/"Impact frame" with mono times, and no spinner.
- Given a key frame in the panel, drawer or tray, when it is activated, then a bottom sheet opens with the same frame larger; Esc/scrim/swipe close it and focus returns; opened from the tray, the tray closes first.
- Given a selected (cited) frame entry, then its frame has the 3px teal outline outside it.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 29 findings — high 0, medium 0, low 20, false 9, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) frames of a result stored under an older `SCHEMA_VERSION` are served while the read model answers 409 — the JPEG bytes do not depend on the result schema, and the thread never renders frames for a 409 read; adding a parallel schema guard is extra branching for a case users do not meet.
  - `[low]` `[patch]` (blind) a JPEG removed between `is_file()` and `FileResponse` streaming gives 500, not 404 — the service now reads the bytes (`key_frame_bytes`, missing file → `not_found()`) and the route returns a plain `Response`; test `test_a_frame_removed_after_the_status_check_is_not_found` added.
  - `[low]` `[reject]` (blind) `FileStore.key_frame` error text repeats the event names by hand — internal `ValueError` text, never shown to users; the set comes from `KEY_FRAME_EVENTS`.
  - `[low]` `[reject]` (blind) `<figure>`/`<div>` inside the frame `<button>` is not phrasing content — browsers render it correctly, the button's name comes from `aria-label` and the image is its description; changing it needs a new element-mode parameter on `KeyFrame`.
  - `[low]` `[patch]` (blind) the `failedSrc` comment claims a new source is retried after a retry, but `src` is stable — comment corrected (the fallback lasts until the entry remounts; no retry loop).
  - `[low]` `[reject]` (blind) the frame sheet has no image-error fallback — the sheet opens only from a frame whose image already loaded (a failed one falls back to the dashed box with no frame to open); a per-sheet error state adds branching for a case users do not meet.
  - `[low]` `[reject]` (blind) the arrow's measurement label is matched by `display` text — the deciding measurement is matched first; a wrong name needs two measurements with the same display and no verified fault, which the engine's rule set does not produce.
  - `[low]` `[reject]` (blind) the arrow label can be clipped near the box edge and is small at panel size — the hip sits near the frame centre in a down-the-line clip; the browser check shows the label readable in the panel and the sheet; recorded in the visual sign-off in `manual-checks.md`.
  - `[low]` `[reject]` (blind) the provider keeps a stale `frameKey`/opener after reset, and `overlay` stays `"frame"` if the entry loses its frame — a finished result's frames never disappear (no retry of a result), and the stale key is unused until the next `openFrame` overwrites it.
  - `[false]` `[reject]` (blind) no lazy loading and no own focus style on the frame button — the global `:focus-visible` ring (`globals.css:475`) applies to the button; three small JPEGs per result need no lazy loading.
  - `[low]` `[patch]` (blind) the "observation only" test never builds a non-verified main fault — added a case with `main_finding` naming a `possible` fault (chain `[]`); slots stay address + impact.
  - `[low]` `[reject]` (blind) the spec mentions `keyframe.ts` while the helpers are in `frameGeometry.ts` — the fix edits this build's spec; Design Notes record the file name.
  - `[false]` `[reject]` (blind) the arrow's start tick breaks "no ticks" — "no ticks" means axis ticks; the DESIGN.md / landing `KeyFrame.tsx` dimension arrow has its end tick.
  - `[low]` `[patch]` (verification-gap) `resultEvidence`'s placeholder fallbacks are never reached by a test — added result-path cases: empty evidence → three placeholders and the none subtitle; only E2 → address placeholder, pin 2, measurement placeholder.
  - `[low]` `[patch]` (edge) same as the blind 500-vs-404 race — same fix.
  - `[low]` `[reject]` (edge) outdated-schema frames served — same as the first blind finding.
  - `[low]` `[reject]` (edge) sheet `<img>` without `onError` — same as the blind sheet finding.
  - `[low]` `[reject]` (edge) arrow label clipping — same as the blind label finding.
  - `[low]` `[reject]` (edge) overlay stays `"frame"` when the entry loses its frame — same as the blind provider finding.
  - `[low]` `[reject]` (edge, claim) alt sentence punctuation (`{name}, {time}.`) sits in `frameGeometry.ts`, not `copy.ts` — the words are in `copy.ts`; the joining punctuation is not copy a writer edits.
  - `[low]` `[reject]` (edge, claim) the arrow alt text can name a non-deciding measurement or none — same as the blind display-match finding; without a match the sentence still states the display verbatim.
  - `[false]` `[reject]` (intent) club line, ball and floor band are not drawn — deliberate, recorded `[review]` in Design Notes: the result carries no club or floor geometry and the frontend never invents geometry; visual sign-off in `manual-checks.md`.
  - `[false]` `[reject]` (intent) OpenAPI still lists 422 although a bad event is 404 — 422 remains real for a malformed `analysis_id` UUID.
  - `[low]` `[reject]` (intent) tests use hand-made overlays, never the engine's output — the overlay type is generated from the engine schema; the browser check drew a real engine result (early-extension tuning clip) with address line, ghost pose, ring and arrow.
  - `[false]` `[reject]` (intent) the cited outline is tied to the selected entry, not to citations — selection is the cite state today; Story 4.6 drives it from pins and `[E<n>]` citations through the same `select`.
  - `[false]` `[reject]` (intent) the alt wording differs from the AC example — the AC marks the wording `[ASSUMPTION: built from the event, t_ms and the deciding measurement's label and display]`, which the helper does.
  - `[false]` `[reject]` (intent) non-rule key frames (top) are shown after the measurements — Story 3.7 already showed every evidence item; the AC only fixes which frames fill the slots.
  - `[false]` `[reject]` (intent) 164px / 16px gap not measured — the existing 2-column `gap-4` grid in the 408px panel gives it; the browser screenshot shows it.
  - `[false]` `[reject]` (intent) live transition to result not tested — the model is derived from each polled view; the browser check went from upload to result in the open thread.

## Design Notes

- **No club line, ball or floor band:** the AC lists them from DESIGN.md's illustrated frame, but the engine has no club detection ("no club geometry", Epic 2) and the result has no club or floor geometry; on a real photo the floor is visible already. The most conservative reading (decisions file preamble) is to draw only geometry the result carries. Ghost-body capsules are drawn along the measured pose segments, so they add no invented geometry. Recorded as a manual visual sign-off. [review]
- **"Deleted analysis":** an analysis has no soft-delete state; a deleted one is a missing row, which `get_analysis_with_clip` already answers with `404`.
- **Bad event → 404, not 422:** a typed enum parameter would answer `422 validation_error`; the AC asks for `404 not_found`, so the event is a `str` checked first.
- **Slice:** the AC names `src/modules/result/`, which does not exist yet; the Evidence mapping lives in `modules/upload/evidence.ts` (Story 3.7, the thread's slice). Creating a slice for one mapping would add a cross-slice hop; Story 4.7+ can move it with the result sections.
- **Rule events from the result:** the rule table is not sent to the frontend; the main verified fault's chain cites exactly the deciding measurement plus the rule's key frames (`evidence.py:180-185`), so the frame slots come from those IDs.
- **Helper file name:** the pure helpers sit in `shared/evidence/frameGeometry.ts`, not `keyframe.ts`: on Windows' case-insensitive file system `./keyframe` and `./KeyFrame` resolve to the same module.
- **Bad event in tests:** a literal `..` path segment is normalised away by the HTTP client before it is sent, so the route test sends `%2e%2e`; a service test passes `..` itself and proves no lookup or path is built.
- **Arrow label legibility:** the arrow label gets a key-frame-ground halo (`paint-order: stroke`) so the result's display stays readable on a bright photo; no new colour or token.
- **Drawer/tray hand-over:** when a frame sheet replaces the drawer or tray, that overlay does not return focus on close (`finalFocus` false), so it never steals focus from the new sheet. `Sheet` gained a pass-through `finalFocus` prop.
- **Time with two decimals:** the frontend formats no measurement number (AD-9); the event time is not a measurement and the AC fixes its format `[ASSUMPTION accepted, D1]`.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_key_frames.py tests/test_openapi.py tests/test_analysis_read.py tests/test_architecture.py -q` -- expected: pass.
- `cd backend; uv run pytest -q` and `uv run lint-imports` -- expected: all pass, contracts kept.
- `cd frontend; npm run test` and `npx tsc --noEmit` -- expected: eslint clean, all Vitest pass (incl. `schema-fresh`).

**Browser check (D12, story key `4-4-see-my-key-frames-with-my-body-lines-drawn-on-them`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models` and a scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-4` at 1344×900: sign up `d12-44-a@example.com`; send an early-extension tuning clip (read only) on `/swing/new`; wait for the outcome; the Evidence panel shows two key-frame images with overlays and captions with times (snapshot: two `img` with the alt texts); click the impact frame → the sheet shows it larger; Esc closes. Open `/api/analyses/{id}/keyframes/impact` → image; `/keyframes/club` → 404 JSON. Resize 390×844: open the tray, tap a frame → the tray closes and the sheet opens. Console free of app errors. Screenshots (panel, sheet, phone sheet) to `docs/_bmad-output/implementation-artifacts/screenshots/4-4-see-my-key-frames-with-my-body-lines-drawn-on-them/`.
- Clean-up: `playwright-cli -s=4-4 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Verification result (2026-12-05):**
- `uv run pytest tests/test_key_frames.py tests/test_openapi.py tests/test_analysis_read.py tests/test_architecture.py -q`: 70 passed. Full `uv run pytest -q`: 1254 passed, 39 skipped. `uv run lint-imports`: 5 contracts kept.
- `npm run test`: eslint clean, 46 files / 761 tests passed (incl. `schema-fresh`); `npx tsc --noEmit` clean.
- Browser check (D12) on :8080, `playwright-cli -s=4-4`, account `d12-44-a@example.com`, tuning clip `early-extension/IMG_3359.MOV` (read only), `LLM_MODE=mock`, scratch `DATA_DIR`:
  - 1344×900: the panel shows Address frame (0.00 s) and Impact frame (1.22 s) side by side with body lines, ringed hip, dashed address line, the dashed address pose and the "10% of body height" arrow label on impact; Top frame after the measurements; all three `img` loaded (naturalWidth 720) with the alt texts; no spinner.
  - Click on the impact frame: sheet "Impact frame" with the same frame larger; Esc closed it, focus returned to the frame, whose box carried the 3px teal outline.
  - `/api/analyses/{id}/keyframes/impact` → 200 `image/jpeg`, `private, no-cache` (opened directly: a JPEG document); `/keyframes/club` → 404 `not_found` JSON.
  - 390×844: chip → tray → tap impact frame → tray closed, sheet "Impact frame" the only dialog; Esc → focus on the Evidence chip; no horizontal scroll (scrollWidth 390).
  - Console: only the expected 404 of the `/keyframes/club` probe (and the signed-out `401 /api/me` on sign-up).
  - Screenshots: [panel](screenshots/4-4-see-my-key-frames-with-my-body-lines-drawn-on-them/desktop-panel-key-frames.png), [panel detail](screenshots/4-4-see-my-key-frames-with-my-body-lines-drawn-on-them/desktop-panel-detail.png), [sheet](screenshots/4-4-see-my-key-frames-with-my-body-lines-drawn-on-them/desktop-key-frame-sheet.png), [phone sheet](screenshots/4-4-see-my-key-frames-with-my-body-lines-drawn-on-them/phone-key-frame-sheet.png).
  - Clean-up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):** visual sign-off of the frames against `mockups/04-result.svg` (and the omitted club/ball/floor band); key frames with a screen reader (alt text, sheet focus); swipe-down on a real phone; remove the `d12-44-a` test account.

**After the review patches (2026-12-05):** the route now returns the bytes the service read (`key_frame_bytes`, a plain `Response`, same `image/jpeg` contract; `openapi.json` and `schema.d.ts` unchanged). Re-run: `uv run pytest -q` 1255 passed, 39 skipped, `uv run lint-imports` 5 kept; `npm run test` equivalent (`eslint .` clean, `vitest run` 46 files / 764 tests), `npx tsc --noEmit` clean. The browser check above ran before this patch; the patch changes only how the same bytes and headers are sent, which the API tests cover.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** Owner-only `GET /api/analyses/{analysis_id}/keyframes/{event}` serves the stored key-frame JPEG through `FileStore.key_frame` (event checked against `address|top|impact` before any lookup or path; not yours, unknown, not a `result`, missing file or bad event → `404 not_found`; signed out → `401`; `private, no-cache`). The shared `KeyFrame` component letterboxes the JPEG in a 322:360 `keyframe-ground` box and draws the overlay from `AnalysisResult` in DESIGN.md tokens (ghost-body capsules, 3.4 skeleton, dots, ringed hip, dashed `9 7` address line, dashed `7 6` address pose, dimension arrow with the result's display verbatim, hand paths), with a caption (name + "2.07 s" mono) and generated alt text. For a finished result the Evidence panel/drawer/tray fill the frame slots with the main verified fault's rule frames (address + impact otherwise); a failed image keeps the dashed box; activating a frame opens a larger bottom sheet that replaces the drawer/tray; the selected (cited) frame gets the 3px teal outline outside it.
- **Files:**
  - `backend/app/core/files.py` -- `FileStore.key_frame` (validated event).
  - `backend/app/modules/swings/analysis/service.py`, `routes.py` -- `key_frame_bytes` and the `get_key_frame` route.
  - `backend/tests/test_key_frames.py` (new), `backend/tests/test_openapi.py` -- route, FileStore and contract tests.
  - `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/api/index.ts` -- regenerated contract, `KeyFrame`/`OverlayItem` aliases.
  - `frontend/src/shared/evidence/KeyFrame.tsx`, `KeyFrameSheet.tsx`, `frameGeometry.ts` (new) -- component, sheet, fit/time/alt helpers.
  - `frontend/src/shared/evidence/EvidenceEntryBox.tsx`, `EvidenceProvider.tsx`, `EvidencePanel.tsx`, `EvidenceDrawer.tsx`, `EvidenceTray.tsx`, `EvidenceContent.tsx`, `EvidenceChip.tsx`, `model.ts`, `copy.ts`, `index.ts` -- frame entries, `"frame"` overlay, focus return, cited outline.
  - `frontend/src/shared/ui/sheet.tsx` -- pass-through `finalFocus`.
  - `frontend/src/modules/upload/evidence.ts` -- result frame slots and frame data.
  - `frontend/src/shared/evidence/keyframe.test.tsx` (new), `frontend/src/modules/upload/evidence.test.ts` -- Vitest.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-4-see-my-key-frames-with-my-body-lines-drawn-on-them/` -- browser check evidence; `manual-checks.md` -- 4.4 lines.
- **Review:** 29 findings (high 0, medium 0, low 20, false 9). Patched (low 5 rows, 4 fixes): file removed before streaming now 404 (bytes read in the service), corrected fallback comment, test for a non-verified main fault, tests for the result-path placeholders. Nothing deferred; every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** false -- no high or medium entry was patched (patched by verdict: low 4 entries).
- **Browser check (D12):** passed at 1344×900 and 390×844 (panel frames with overlays and captions, sheet open/close with focus return, tray replaced by the sheet, 200 `image/jpeg` and 404 for `club`); 4 screenshots committed.
- **Manual checks (D2, in `manual-checks.md`):** visual sign-off against `mockups/04-result.svg` incl. the deliberately omitted club line/ball/floor band and the arrow label halo [review]; screen reader pass over frames and sheet; swipe-down on a real phone; remove the `d12-44-a@example.com` test account.
- **Residual risks:** club line, ball and floor band are not drawn (no geometry in the result) -- author review; arrow label may clip near the box edge on unusual framing; the frame sheet has no own image-error fallback; scrim-close focus return is verified only in a real browser.
