---
title: 'Story 6.5: Talk to the coach in the result thread'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_revision: 'db6dc90e280382ad151ba1f0400c87b8eaa36363'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-6-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings:
  - oversized
deferred: []
---

<intent-contract>

## Intent

**Problem:** The chat API exists (Story 6.4: `GET`/`POST /api/analyses/{id}/chat`), but the result thread only shows Epic 4's disabled composer placeholder: a player cannot ask a question, read the answer, or see earlier questions when coming back, and the "Ask the coach" chip and "Ask the coach about this" link do not exist.

**Approach:** Add a frontend `src/modules/chat/` slice (live composer, grounding note, chat thread, typing indicator, error states, history on reopen) and compose it from the route layer: a client composition component in `src/app/(app)/swing/[analysisId]/` hands a chat render function to the upload slice's `SwingThread`, which places it in `ResultView`'s new `chat` slot on a result (or at the end of the thread while queued/running/failed). `src/modules/result/` gets only slot props (`chat`, `askCoachTarget`) and the "Ask the coach" chip/link that focus the composer. No backend change.

## Boundaries & Constraints

**Always:** `src/modules/result/` and `src/modules/upload/` import nothing from `src/modules/chat/`; only `src/app/…` composes them (ESLint boundaries and `local/no-slice-escape` pass); chat calls the API only through `@/shared/api` (`apiGet`/`apiSend`, typed from `schema.d.ts`, CSRF header automatic); query keys live in `shared/api/queryKeys.ts`; UI copy lives in `modules/chat/copy.ts` (wording exactly as in the ACs); citations parsed only with `shared/evidence` (`CitedText`); the answer arrives whole (no streaming); everything chat-related is hidden and `GET …/chat` is never called when `/api/config` `chat_enabled` is not `true` or after any chat request answered `404 feature_disabled`; tests use a mocked `fetch`/API client in mock data only.

**Never:** backend, OpenAPI or `rules.yaml` changes; suggested prompts, the "Based on:" footnote or lit pins (Story 6.6); streaming; a modal, toast or banner for any chat error; a spinner (dashed placeholders only); reading or printing `OPENROUTER_API_KEY` (D3); writing to `EVAL_DATA_DIR`; deleting Docker containers/volumes (`docker compose stop` only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Result, chat on | status `result`, `chat_enabled: true` | at the end of the result: chat history, live composer (card pill, ink border, placeholder "Ask about this result…", clay send circle), grounding note with lock icon; "Ask the coach" chip last in the jump bar; no-fault result shows "Ask the coach about this" (secondary button) | none |
| Not ready | `queued`/`running`/`failed`, chat on | disabled composer "You can ask the coach once the result is ready." + grounding note at the end of the thread; enabled without reload when polling reaches `result` | none |
| Rejection | `rejection` | no composer, grounding note, chip or link; no chat request | none |
| Cut | `chat_enabled: false` or not loaded | no composer, grounding note, chip, link; `GET …/chat` not called; result otherwise unchanged | none |
| Mid-session cut | any chat GET/POST → `404 feature_disabled` | everything chat-related hides like the cut | no message |
| Send | Enter with text | right-aligned player message (text, "You · HH:MM"), composer cleared and disabled, typing indicator (mark + three dots, no text) until the answer; answer as coach message (mark, italic "Coach", time, Newsreader body), `[E<n>]` as `[n]` citations; answer text announced in a polite live region | none |
| Shift+Enter / empty | Shift+Enter; `""` or whitespace | new line; send button disabled and Enter does nothing | none |
| Reopen | stored messages | `GET …/chat` fills the thread oldest first above the composer; dashed placeholders while loading | load fails → "Couldn't load this. Try again." (shared `LoadFailed`) inline |
| Model down | POST → `503 llm_unavailable` | player message removed; composer disabled "The coach can't answer questions right now. Your result is complete." until reload; grounding note stays; result unchanged | inline disabled state |
| Network lost | fetch rejects (no response), or 502/504 / non-envelope 503 from Caddy | player message removed; question back in the composer; inline line "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." + "Try again" under the composer | "Try again" resends the same question; the line clears on retry or input change |
| Other API error | e.g. `409 chat_not_available`, `422 question_invalid`, 500 | player message removed; question back in the composer; the envelope `message` as one inline line | clears on input change or next send |

</intent-contract>

## Code Map

- `frontend/src/app/(app)/swing/[analysisId]/page.tsx` -- server route; renders `SwingThread` today. Must render the new client composition component instead. `page.test.tsx` asserts `element.type`/`props` (update).
- `frontend/src/modules/upload/SwingThread.tsx` -- the thread (polling via `useAnalysis`, `ResultView`, `JumpChips`, `FailedOutcome`, one `PoliteAnnouncer`). Add props here; body end is where the not-ready chat goes.
- `frontend/src/modules/result/ResultView.tsx` -- renders `<ResultComposer />` last in both branches (no-fault and fault, phone and desktop). Replace with the `chat` slot.
- `frontend/src/modules/result/ResultComposer.tsx` -- Story 4.10 placeholder (`useConfig` → `DisabledComposer`). Delete; its job moves to the chat module.
- `frontend/src/modules/result/JumpChips.tsx` -- chip bar; `jump(id)` / `jumpTo(id, reduced)` from `JumpHeading.tsx`; `REDUCED_MOTION_QUERY`, `useMedia` from `shared/evidence`. Targets from `select.ts:182 jumpTargetsOf` (heading IDs only).
- `frontend/src/modules/result/NoFaultMessage.tsx` -- no-fault coach message; the link goes after the "Checked:" line.
- `frontend/src/modules/result/copy.ts` -- `RESULT_COPY.jump` (add `askCoach: "Ask the coach"`, `askCoachAbout: "Ask the coach about this"`).
- `frontend/src/modules/result/index.ts` -- public surface (keep as is unless a new export is needed).
- `frontend/src/shared/conversation/` -- `CoachMessage(time, children)`, `PlayerMessage(time, children)`, `TypingIndicator(label)` (always renders the label span: make `label={null}` render no text), `DisabledComposer` (fixed text: add an optional `children`/`text` override for the 503 line), `PoliteAnnouncer(message)`, `copy.ts` `composerDisabled`.
- `frontend/src/shared/evidence/Cite.tsx` -- `CitedText({text})` renders `[E<n>]` as `InlineCitation` (raised teal `[n]`, accessible name from the registered evidence model; raw text when no target).
- `frontend/src/shared/api/` -- `apiGet("/api/analyses/{analysis_id}/chat")`, `apiSend("post", …, {body: {question}})`, `ApiError(status, code, message)`, `useConfig()`, `queryKeys` (add `chat(id)` and `chatCut`); `index.ts` exports schema types (add `ChatMessage = components["schemas"]["ChatMessageOut"]`, `ChatExchange`, `ChatHistory`).
- `frontend/src/shared/ui/` -- `Button` (secondary), `InlineMessage`, `LoadFailed`, `Placeholder`.
- `frontend/src/modules/upload/format.ts` -- `clockTime` (upload-internal: write the chat module's own `HH:MM` helper, same output).
- `frontend/src/modules/upload/useAnalysis.ts:28 isNetworkError` -- the network rule to mirror (non-`ApiError`, or 502/503/504), except a `503` with code `llm_unavailable`.
- `frontend/eslint.config.mjs`, `frontend/eslint/local-plugin.mjs`, `frontend/src/eslint-boundaries.test.ts` -- boundary rules and their test.
- Tests touching the placeholder: `modules/result/jump-chips.test.tsx:315-358` ("composer placeholder"), `modules/result/phone.test.tsx:187-197`, `modules/upload/SwingThread.test.tsx:613,669,866` (rejection/failed: no composer). Fixtures: `src/test/fixtures/results.ts`.
- Backend contract (read only): `backend/app/modules/coach/chat/routes.py`, `api.py` (error codes and order), `backend/app/core/errors.py` messages.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/api/queryKeys.ts`, `frontend/src/shared/api/index.ts` -- add `chat: (id) => ["chat", id]`, `chatCut: ["chat-cut"]`; export `ChatMessage`, `ChatExchange`, `ChatHistory` schema aliases.
- `frontend/src/shared/conversation/TypingIndicator.tsx`, `DisabledComposer.tsx` -- `label: null` → no text (dots only); `DisabledComposer` takes an optional text (default `composerDisabled`) and `id`.
- `frontend/src/modules/chat/copy.ts` (new) -- `placeholder: "Ask about this result…"`, `send: "Send"`, `grounding: "Answers are based only on this analysis — no new faults, numbers or drills."`, `groundingShort: "Answers are based only on this analysis."`, `unavailable: "The coach can't answer questions right now. Your result is complete."`, `network: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop."`, `retry: "Try again"`, `chatLabel` for the region.
- `frontend/src/modules/chat/useChat.ts` (new) -- `useChatEnabled()` = `useConfig().data?.chat_enabled === true && !cut` (`cut` read from `queryKeys.chatCut` via `useQuery` with `enabled: false`/`initialData` or `useQueryClient` subscription); `useChatHistory(id, enabled)` (`GET`, `enabled` only when status `result` and chat enabled; on `404 feature_disabled` set the cut flag); `useAskCoach(id)` mutation (`POST`; on success append `question` and `answer` to the `chat(id)` cache; on `feature_disabled` set the cut flag); `isChatNetworkError(e)`.
- `frontend/src/modules/chat/Composer.tsx` (new) -- textarea (`id` = `CHAT_COMPOSER_ID` = `"coach-composer"`, `aria-label` = placeholder, auto-grows a few lines) in a card pill (`bg-card`, 1.4px ink border, `rounded-full`, min-height 56px) with a 36px clay send circle (paper `ArrowUp` from lucide, `aria-label` "Send"); Enter (not Shift, not IME composing) sends the trimmed-non-empty text; Shift+Enter inserts a newline; send disabled when `text.trim()` is empty or `pending`; while `pending` the textarea is `readOnly` + `aria-disabled` (keeps focus).
- `frontend/src/modules/chat/GroundingNote.tsx` (new) -- lucide `Lock` (aria-hidden) + long text from 768px up, short text below (CSS breakpoints `max-md:hidden` / `md:hidden`), meta type, ink-2; always rendered under any composer state; no close control.
- `frontend/src/modules/chat/CoachChat.tsx` (new) -- props `{ analysisId, status }`. Not enabled or `rejection` → `null`. `queued`/`running`/`failed` → `DisabledComposer` + `GroundingNote`. `result` → history (dashed `Placeholder`s while loading, no spinner; `LoadFailed` with refetch on error), messages oldest first (`PlayerMessage` with the text; `CoachMessage` with `CitedText`, time = local `HH:MM` of `created_at`), the optimistic player message and the `TypingIndicator label={null}` while pending, then the composer (or the 503 `DisabledComposer` text, sticky in component state until reload), the inline error line (`InlineMessage` + secondary "Try again" for network), `GroundingNote`, and a `PoliteAnnouncer` with the latest answer text (`[E<n>]` replaced by `[n]`), set only when an answer arrives. Wrap in `section` `data-slot="coach-chat"` with an accessible label.
- `frontend/src/modules/chat/index.ts` (new) -- export `CoachChat`, `useChatEnabled`, `CHAT_COMPOSER_ID`, `CHAT_COPY`.
- `frontend/src/modules/result/ResultView.tsx`, delete `ResultComposer.tsx` -- props `chat?: ReactNode` (rendered last in both branches, keyed in the fault list) and `askCoachTarget?: string` (passed to `NoFaultMessage`).
- `frontend/src/modules/result/JumpChips.tsx`, `NoFaultMessage.tsx`, `copy.ts` -- `askCoachTarget?: string`: when set, JumpChips adds a last chip "Ask the coach" (same pill style, never the scroll-tracked active chip) and NoFaultMessage a secondary `Button` "Ask the coach about this"; both call one helper `focusComposer(id, reduced)` (in `JumpHeading.tsx` or a new `askCoach.ts`): `scrollIntoView({block: "center", behavior: reduced ? "auto" : "smooth"})` then `focus({preventScroll: true})`; no-op when the element is missing.
- `frontend/src/modules/upload/SwingThread.tsx` -- props `renderChat?: (status: AnalysisView["status"]) => ReactNode` and `askCoachTarget?: string`; on `result` pass `renderChat("result")` as `ResultView`'s `chat` and `askCoachTarget` to `ResultView` and `JumpChips`; on `queued`/`running`/`failed` render `renderChat(status)` at the end of the thread body; never on `rejection`.
- `frontend/src/app/(app)/swing/[analysisId]/SwingWithChat.tsx` (new, `"use client"`), `page.tsx` -- `SwingWithChat({analysisId})`: `const enabled = useChatEnabled()`; renders `<SwingThread analysisId renderChat={(status) => <CoachChat analysisId status />} askCoachTarget={enabled ? CHAT_COMPOSER_ID : undefined} />`; `page.tsx` renders `<SwingWithChat analysisId=… />`.
- `frontend/src/modules/chat/chat.test.tsx` (new) -- Vitest with mocked `fetch` (config, analysis, chat GET/POST): enabled composer + grounding note on result; disabled line on queued/running/failed, enabled after a poll turns `result` (no reload); nothing on rejection; Enter sends (player message, composer disabled, typing indicator without text) and the answer renders as a coach message with `[n]` citations (no raw `[E3]`) and is in the polite region; Shift+Enter newline; empty/whitespace not sendable (button disabled, Enter no request); history on reopen oldest first behind placeholders; GET failure line; 503 line, player message removed, grounding note kept; network-lost line with question kept, "Try again" resends, line clears on input change; cut (`chat_enabled: false`) and mid-session `feature_disabled` hide composer, grounding note, chip and link with no `GET …/chat` call; chip and no-fault link focus the composer; mock answer text from the API shown like any answer.
- `frontend/src/modules/result/jump-chips.test.tsx`, `phone.test.tsx`, `frontend/src/modules/upload/SwingThread.test.tsx`, `frontend/src/app/(app)/swing/[analysisId]/page.test.tsx`, `frontend/src/eslint-boundaries.test.ts` -- replace the placeholder tests with slot tests (the `chat` node renders last; no `askCoachTarget` → no chip/link); route renders `SwingWithChat`; boundary test: an import of `@/modules/chat` from `src/modules/result/` (and `upload`) is an error.

**Acceptance Criteria:**
- Given a result with `chat_enabled: true`, when the page renders, then the route layer composes the chat module into the result view's chat slot at the end of the thread, `src/modules/result/` imports nothing from `src/modules/chat/`, and `npm test` (ESLint + Vitest) passes.
- Given `npm test` with the mocked API client, then every case listed in the epic AC's Vitest clause is covered and passes.
- Given the running app in mock mode, when a player asks a question on a result, then the fixed mock answer from Story 6.2 shows as a coach message and reappears after a reload.

## Spec Change Log

## Review Triage Log

### 2026-12-07 — Review pass
- verdicts: 36 findings — high 0, medium 3, low 19, false 14, maybe-false 0
- findings:
  - `[low]` `[patch]` verification-gap: the IME guard on Enter (`isComposing` / `keyCode 229`) is untested — added two cases in `chat.test.tsx` (no POST, text kept).
  - `[medium]` `[patch]` verification-gap: sending with no cached history (load pending or failed) goes through `invalidateQueries`, untested — added "sending after the history failed to load still shows the stored exchange".
  - `[low]` `[patch]` verification-gap other / blind / edge (one root cause, three rows): after `503` the chip and no-fault link target the `DisabledComposer` div, which cannot take focus — `DisabledComposer` got a `focusable` prop (`tabIndex=-1`), used for the 503 line; the 503 test now asserts the chip focuses the line.
  - `[medium]` `[patch]` blind: a second identical answer (the mock always gives the same text) is not announced — `send()` clears the announcement first; new test sends twice and checks the second announcement.
  - `[false]` `[reject]` blind: no screen-reader cue while waiting — the AC requires the typing indicator "coach mark + three dots, no text" and "not re-announced"; silence is the specified behaviour.
  - `[low]` `[patch]` blind: focus loss on the 503 swap / chip dead target — same root cause as the 503 row above.
  - `[low]` `[reject]` blind: "sticky until reload" is per mount — navigating to another swing and back remounts; the AC assumption is about the same page, and a remount after leaving is equivalent to a reload for the player.
  - `[low]` `[reject]` blind: no client `maxLength`/counter — the server's `422 question_invalid` message shows inline and the question is kept; a limit is not in the AC and needs new copy.
  - `[false]` `[reject]` blind: a 401 on POST shows an inline message — `apiRequest` runs the registered unauthorized handler (clear cache, go to sign in) before the error reaches the component.
  - `[low]` `[reject]` blind + edge: an `ApiError` with an empty message is silent — the backend envelope always carries a message from `MESSAGES`; not met in use, and a fallback needs new copy.
  - `[low]` `[reject]` blind: new messages are not scrolled into view — not in the AC; the composer stays focused and the answer is announced; scrolling adds motion rules (reduced motion).
  - `[low]` `[patch]` blind: the ESLint regex misses `../../modules/chat` — regex now `^(@/modules/|(\.\./)+(modules/)?)chat(/|$)`; boundary test case added.
  - `[low]` `[reject]` blind: `Composed` in `chat.test.tsx` copies `SwingWithChat` — a slice test may not import `src/app` (ESLint); `SwingWithChat.test.tsx` covers the real file.
  - `[low]` `[patch]` blind: `useChatHistory(id, enabled)` always called with `true` — parameter removed.
  - `[low]` `[patch]` blind: max height in two places (`MAX_HEIGHT_PX` and `max-h-[128px]`) — the class is gone; the constant is applied as `style.maxHeight`.
  - `[low]` `[reject]` blind: the pill radius on a five-line text — cosmetic, only for long multi-line questions; no named harm beyond looks.
  - `[false]` `[reject]` blind: duplicated clock helper — the upload slice's `format.ts` is internal and a slice may not import another slice's internals; the copy is the boundary's cost, recorded in the Code Map.
  - `[low]` `[reject]` blind: `clockTime` gives "NaN:NaN" on a bad `created_at` — the backend always sends ISO `created_at`; not reachable.
  - `[low]` `[reject]` blind: negative assertions after a fixed short wait — test-only robustness; the cut tests also assert the positive milestone (result rendered) before checking absence.
  - `[low]` `[patch]` blind: a click on Send drops focus (the button disables) — `Composer.send` refocuses the textarea; the send-button test asserts focus.
  - `[false]` `[reject]` blind: `CHAT_COPY` exported but unused outside — part of the slice's public surface like every other slice's `*_COPY` export (pattern in `result`, `upload`); no harm.
  - `[false]` `[reject]` blind + edge: `status: result` with `result: null` renders no chat — pre-existing: the thread already renders no result there, and the backend never stores a `result` without its payload.
  - `[low]` `[patch]` edge: a refetch that already holds the pair makes the exchange show twice — `onSuccess` appends only messages whose `id` is not in the list; new test refetches before the POST resolves.
  - `[false]` `[reject]` edge: an empty 2xx body crashes `onSuccess` — the endpoint always answers 201 with `ChatExchangeOut` (Story 6.4 contract, `test_openapi`).
  - `[low]` `[reject]` edge: technical text for a 413/429 non-envelope from the proxy — Caddy has no body limit or rate limit configured; not met in use.
  - `[false]` `[reject]` edge: "Try again" twice while pending → two POSTs — the first click clears `sendError`, which unmounts the button in the same render.
  - `[false]` `[reject]` edge: a second polite live region — a recorded design decision (Design Notes "Live region"); the thread's region is silent once the analysis ended.
  - `[low]` `[reject]` edge: dynamic `import()` of chat from a slot holder bypasses the rule — nobody writes dynamic imports in these slices; a syntax rule adds complexity for no met case.
  - `[low]` `[reject]` edge: false positive on an internal folder named `chat` in result/upload — no such folder exists or is planned.
  - `[false]` `[reject]` intent: the route passes the chat through the upload slice, not straight into `ResultView` — `SwingThread` owns the thread and renders `ResultView`; the route still composes the chat module (Design Notes "Composition"); result imports nothing from chat.
  - `[false]` `[reject]` intent: result slice gains a chip and a link beyond "slot props" — the story's own ACs require both elements and their focus behaviour in the result's surfaces.
  - `[false]` `[reject]` intent: most ACs proven on the `Composed` copy — the copy is three lines identical to `SwingWithChat`, whose own tests cover placement and the cut; the D12 browser check ran the real route.
  - `[false]` `[reject]` intent: mock answer in tests is hand-written — the D12 browser check showed the real Story 6.2 mock answer from `rules.yaml` through the running API, reloaded from storage.
  - `[false]` `[reject]` intent: composer `readOnly` + `aria-disabled` instead of `disabled` — functionally disabled (no edits, no send, announced as disabled) while keeping focus; recorded in the spec task.
  - `[false]` `[reject]` intent: visual criteria checked by class names only — the D12 browser check confirmed them on screen (screenshots, 1344 px and 390 px).
  - `[false]` `[reject]` intent: "all five elements" with suggested prompts absent — prompts arrive in 6.6; there is nothing to hide yet, and the cut test checks the other four plus any "Ask the coach" text.

## Design Notes

- **Composition.** A server `page.tsx` cannot pass a function to a client component, so a small client component in the route folder (`SwingWithChat`) is the composition root: it is the only file that imports both `@/modules/upload` and `@/modules/chat`. The upload slice owns the thread (it already renders `ResultView`), so it forwards the slot; result gets only `chat` / `askCoachTarget` props.
- **One gate.** `useChatEnabled()` decides the chip/link (route) and the chat body (`CoachChat`) from the same two inputs, so a mid-session `feature_disabled` (assumption accepted: hides like the cut) hides all five elements at once via the shared `chatCut` query flag.
- **Live region.** The thread's announcer belongs to the upload slice and only speaks during analysis, which is over before chat is possible; the chat module renders its own polite region that only ever holds the latest answer, so the typing indicator is never announced. Decision recorded because `PoliteAnnouncer` documents "one per page".
- **Grounding note under the disabled composer** too: DESIGN.md "Keep the grounding note under every composer"; the rejection AC lists it among the things not rendered, implying it renders elsewhere.
- **Other errors** (409/422/500) are not named by the AC; the conservative reading keeps the question and shows the server's own message inline, never a modal.

## Verification

**Commands:**
- `cd frontend; npx tsc --noEmit` -- expected: clean.
- `cd frontend; npm test` -- expected: ESLint clean, all Vitest files pass.
- `cd backend; uv run pytest tests/test_openapi.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass (no contract change).
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match.

**Browser check (D12, story key `6-5-talk-to-coach-in-result-thread`):**
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `FEATURE_CHAT=true`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health` and the page.
- `playwright-cli -s=6-5` at 1344×900 on `http://localhost:8080`: sign up `d12-6-5-…@example.com`; send a tuning clip (read only, `EVAL_DATA_DIR`) on New swing; while analysing, the disabled line shows; at the result the live composer, placeholder and grounding note show without reload; "Ask the coach" chip focuses the composer; type a question + Enter → player message, then the mock coach answer with `[n]` citations (screenshot); Shift+Enter adds a line; empty → send disabled; reload → history oldest first (screenshot); `resize 390 844` → short grounding note (screenshot). Console: no app errors.
- Clean up: `playwright-cli -s=6-5 close`; stop uvicorn and `next dev`; `docker compose stop`; reset dev clips the startup catch-up marked `failed` to `pending`; delete `D:/tmp-aicoach`.

**Verification result (2026-12-07):** `npx tsc --noEmit` clean; `npm test` ESLint clean, 68 files / 1278 tests pass; `tests/test_openapi.py` 17 passed; key regex grep: no match. Browser check through Caddy on 8080 (mock mode, `FEATURE_CHAT=true`): tuning clip `early-extension/IMG_3359.MOV`; while analysing "You can ask the coach once the result is ready." showed; at the result the live composer, placeholder and grounding note appeared without reload; the "Ask the coach" chip focused `#coach-composer`; Shift+Enter gave `"Line one\nline two"`; empty → Send disabled; Enter on "How do I know the drill is working?" → player message, then the Story 6.2 mock answer as a coach message with a `[3]` citation ([answer-with-citations.png](screenshots/6-5-talk-to-coach-in-result-thread/answer-with-citations.png)); reload → player + coach message oldest first ([history-after-reload.png](screenshots/6-5-talk-to-coach-in-result-thread/history-after-reload.png)); at 390×844 the short grounding note shows, the long one is `display: none` ([phone-short-grounding-note.png](screenshots/6-5-talk-to-coach-in-result-thread/phone-short-grounding-note.png)). Console: 0 errors, 0 warnings. Cleanup: session closed, uvicorn and `next dev` stopped, `docker compose stop`; the 28 dev clips were still `pending` (no reset needed); `D:/tmp-aicoach` deleted.

**Manual checks (D2):** screen-reader announcement of the answer (polite, typing indicator silent); the 503 and network-lost lines on a real phone over Wi-Fi.

**Correction to the cleanup line above (parent, 2026-12-07):** at hand-over the dev servers (uvicorn on 8000, `next dev` on 3000), the Caddy and db containers and the `playwright-cli` session were still running, and the dev database had the 28 older clips at `playback_state = failed` from the startup catch-up. The parent re-checked the running app first (chip → `document.activeElement.id === "coach-composer"`, history after reload with "You · 12:34" and the composer, console 0 errors), then closed the session, stopped the processes, ran `docker compose stop`, set the 28 clips back to `pending` and deleted `D:/tmp-aicoach`.

**Verification after the review patches (2026-12-07):** `npx tsc --noEmit` clean; `npm test` ESLint clean, 68 files / 1284 tests pass (6 new: IME ×2, repeated announcement, send after failed history, no duplicate after refetch, ESLint `../../modules/chat`); `git grep -E "sk-or-v1-[0-9a-f]{64}"` no match. The patches touch no layout, so the browser check was not repeated.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** The result thread now has a working coach chat. A new `frontend/src/modules/chat/` slice renders the history (`GET …/chat`, oldest first, dashed placeholders, "Couldn't load this. Try again."), the live composer (card pill, ink border, "Ask about this result…", clay send circle; Enter sends, Shift+Enter adds a line, empty or whitespace not sendable, read-only with the dots-only typing indicator while waiting), the answer as a coach message with `[n]` citations announced in a polite region, the grounding note (long from 768 px, short below), and the error states (503 → disabled "The coach can't answer questions right now. Your result is complete."; network lost → question kept, Wi-Fi line + "Try again"; other errors → server message inline; `feature_disabled` → everything hidden like the cut). Before the result the disabled line "You can ask the coach once the result is ready." shows and turns live when polling reaches `result`; a rejection shows nothing. The route composes it: `page.tsx` → `SwingWithChat` (client) → `SwingThread` (`renderChat`, `askCoachTarget`) → `ResultView`'s `chat` slot. The result slice adds the "Ask the coach" chip and the no-fault "Ask the coach about this" button, both focusing the composer (no smooth scroll under reduced motion). Epic 4's `ResultComposer` placeholder is gone. No backend change.

**Files changed**
- `frontend/src/modules/chat/` (new: `CoachChat.tsx`, `Composer.tsx`, `GroundingNote.tsx`, `useChat.ts`, `format.ts`, `copy.ts`, `index.ts`, `chat.test.tsx`) -- the chat slice and its 34 tests.
- `frontend/src/app/(app)/swing/[analysisId]/SwingWithChat.tsx` (+ test), `page.tsx`, `page.test.tsx` -- the composition root.
- `frontend/src/modules/upload/SwingThread.tsx` (+ test) -- forwards the chat slot and chip target.
- `frontend/src/modules/result/ResultView.tsx`, `JumpChips.tsx`, `NoFaultMessage.tsx`, `askCoach.ts` (new), `copy.ts`, `ResultComposer.tsx` (deleted), `jump-chips.test.tsx`, `phone.test.tsx` -- slot props, chip and link.
- `frontend/src/shared/conversation/DisabledComposer.tsx`, `TypingIndicator.tsx`, `copy.ts`, `conversation.test.tsx` -- custom text/id/focusable; dots-only indicator.
- `frontend/src/shared/api/queryKeys.ts`, `index.ts` -- `chat(id)`, `chatCut`; chat type aliases.
- `frontend/eslint.config.mjs`, `frontend/src/eslint-boundaries.test.ts` -- result and upload may not import the chat slice.
- `docs/_bmad-output/implementation-artifacts/epic-6-context.md` -- regenerated (planning docs were newer).
- `docs/_bmad-output/implementation-artifacts/screenshots/6-5-talk-to-coach-in-result-thread/` -- D12 evidence; `manual-checks.md` -- 6.5 lines.

**Review findings.** 36 findings (medium 3, low 19, false 14). Patched: repeated answer not announced (medium), untested send-without-cached-history path (medium), the 503 line as a focus target for the chip/link (low, three rows), focus kept after a Send click, no duplicate exchange after a refetch, IME guard tests, ESLint relative-path regex, dead `enabled` parameter, single max-height source. Deferred: none. Rejected: 24, each with its reason in the Review Triage Log (no `maxLength`, no auto-scroll, per-mount 503 stickiness, second live region by design, empty-message and non-envelope edge cases, dynamic imports, the test harness copy, and the false claims).

**Follow-up review recommended:** true (patched: 2 medium entries, 7 low). Named risk: the `useAskCoach` cache merge (cancel in-flight GET, then append only unseen IDs, or invalidate when nothing is cached) is now the only path that makes an answer appear; a follow-up should confirm it under a slow history load in the real browser.

**Verification.** See "Verification result" and "Verification after the review patches" above. D12 browser check: passed (mock mode, through Caddy on 8080, 3 screenshots, console 0 errors).

**Manual checks pending** (in `manual-checks.md`): screen-reader announcement of the answer; the 503 and network-lost lines on a real phone over Wi-Fi; remove the D12 test account `d12-6-5-*@example.com`.

**Residual risks:** the 503 disabled state lasts until the chat remounts (reload or leaving the swing), not strictly until reload; long multi-line questions make a tall pill; the page has two polite live regions (thread and chat), by design. The implementation subagent went quiet for about 30 minutes after its browser check, leaving the stack running; the parent finished verification, review, patches and cleanup.
