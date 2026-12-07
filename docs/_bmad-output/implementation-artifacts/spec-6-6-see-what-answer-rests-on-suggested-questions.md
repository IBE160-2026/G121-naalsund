---
title: 'Story 6.6: See what the answer rests on and get suggested questions'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_revision: 'e153b37fe3fe84879176cc5d2dae6d93572c6a43'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-6-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings:
  - oversized
deferred: []
---

<intent-contract>

## Intent

**Problem:** The chat (Stories 6.4/6.5) answers with `[n]` citations, but the player cannot see what an answer rests on: no "Based on:" footnote, the cited pins are not lit in the Evidence panel/drawer/tray, and there are no suggested questions to tap.

**Approach:** Backend: `rules.yaml` `coach.suggested_prompts` per result type (schema-validated), and `suggested_prompts` (minus prompts already asked) on both chat responses; OpenAPI + types regenerated. Frontend chat slice: a "Based on:" footnote under every coach message, suggested-prompt pills above the composer that send through the composer's path, and the latest coach message's cited evidence lit through `shared/evidence`'s existing `setLitPins`; `shared/evidence` panel/drawer/tray entries show the lit state.

## Boundaries & Constraints

**Always:** prompt copy only in `config/rules.yaml` (never in components); `based_on` labels only from the server (`label`), no frontend label derivation; citations parsed only with `shared/evidence` (`splitCitations`/`citationIds`, `CitedText`, `InlineCitation`); `src/modules/result/` and `upload` still import nothing from `chat` (ESLint boundaries pass); all chat elements (prompts, footnote, citations, lit pins) gone and no chat request made under the cut (`chat_enabled` false or mid-session `feature_disabled`); tests run in mock mode only; reduced motion → no pulse on lit pins.

**Never:** new endpoints or DB changes; changing the Story 6.2 mock answer texts or the answer policy; streaming; prompts while the composer is disabled (not ready, pending, 503) or cut; reading/printing `OPENROUTER_API_KEY` (D3); writing to `EVAL_DATA_DIR` (D5); deleting Docker containers/volumes/images (`docker compose stop` only, D8); touching `docs/prd/` or the UX folder.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Verified-fault result, empty chat | `GET …/chat`, `main_finding` = a fault key | `suggested_prompts` = the 3 verified-fault prompts in file order | none |
| No-fault result | `main_finding` = `no_fault` | `["What did you check in my swing?"]` | none |
| Prompt already asked | a player message equal to a prompt (trim, casefold, whitespace collapsed) | that prompt omitted from GET and from the POST that asked it | none |
| All asked | every prompt sent | `suggested_prompts: []`; UI shows no prompt row | none |
| Desktop/laptop ≥768px, composer enabled | 3 prompts | up to 3 card pills above the composer, wrapping | none |
| Phone <768px | 3 prompts | only the first, full width | none |
| Tap a prompt | click pill | sent as the player's message via the composer path (typing indicator, composer disabled, same 503/network handling; network error puts the prompt text back in the composer) | as composer |
| After an answer | POST 201 | prompts replaced by the response's `suggested_prompts` | none |
| Coach answer | `based_on` [E3 evidence "hip movement", E2 "impact frame", fact "wall drill"] | footnote `Based on: [3] hip movement · [2] impact frame · wall drill` in mono teal; `[n]` are citation buttons | evidence id without a target → plain `[n]` text |
| Refusal | `based_on` [fact observation, fact rule_table] | `Based on: unverified observation (confidence: low) · rule table` | none |
| Coach message with empty `based_on` | stored invalid message | message not rendered (never shown without a footnote) | none |
| Lit pins | latest coach message cites `[E3]` inline and E2 in `based_on` | E3 and E2 entries lit in panel/drawer/tray; previous answer's pins unlit on the next answer; same on reopen; none lit when the latest coach message cites nothing | none |
| Citation activated | click `[3]` in answer or footnote | item highlighted (tint + teal outline) and scrolled into view; drawer (768–1343) or tray (<768) opens at it | none |
| Cut | `chat_enabled: false` / `feature_disabled` | no prompts, footnote, citations, lit pins; no chat request | none |

</intent-contract>

## Code Map

- `config/rules.yaml:202` -- `coach.mock_answers` keys are exactly the four prompts (Story 6.2). Add `coach.suggested_prompts` with `verified_fault` (3) and `no_fault` (1) lists right before `mock_answers`.
- `backend/engine/src/aicoach_engine/rules.py:254` -- `Coach` model (`_Model`, `extra=forbid`), `Text` type, model validators elsewhere in the file; `RuleTable` at :274. Add a `SuggestedPrompts` model (`verified_fault`, `no_fault`: lists of `Text`, 0–3 items, no duplicates) and a validator that every prompt is a key of `mock_answers` (normalised compare) so mock mode can always answer it.
- `backend/tests/engine/test_rules.py:206-262` -- `SUGGESTED_PROMPTS` list and `test_every_coach_text_is_in_the_file_verbatim`; extend with the new section and validator errors.
- `backend/app/modules/coach/chat/schemas.py` -- `ChatHistoryOut`, `ChatExchangeOut`: add `suggested_prompts: list[str]`.
- `backend/app/modules/coach/chat/api.py` -- `get_history` / `post_question` build the responses (`_chat_result` returns the `AnalysisResult`, `result.main_finding` is a fault key or `"no_fault"`). Add `suggested_prompts(result, rules, asked: list[str]) -> list[str]` here.
- `backend/app/modules/coach/mock_chat.py:38 _normal` -- normalisation to mirror (casefold, hyphen=space, whitespace collapsed) for the "already asked" rule; do not import a private name across modules, write a public helper or duplicate in `api.py`.
- `backend/tests/coach/fixtures.py` -- SM-13 fixtures `SM13` (`ee_high`, `no_fault_with_observation`, `medium_with_possible`), `rules()`; `backend/tests/coach/test_chat_templates.py:105` shows how mock answers are run through `grounding_check`.
- `backend/tests/test_chat_api.py` -- API tests (`player_client`, mock LLM); add prompt tests here.
- `tests/fixtures/citations.json` -- shared citation fixture read by `backend/tests/coach/test_citations.py` and `frontend/src/shared/evidence/citations.test.ts`; add chat-answer-shaped entries (the filled mock answers with `[E3]`).
- `backend/app/export_openapi.py` → `frontend/openapi.json` → `npm run gen:api` → `frontend/src/shared/api/schema.d.ts`; `backend/tests/test_openapi.py` checks staleness.
- `frontend/src/modules/chat/CoachChat.tsx` -- `LiveChat` (`send`, `StoredMessage`, composer block); `useChat.ts` `useAskCoach.onSuccess` merges the exchange into the `chat(id)` cache (also merge `suggested_prompts` there); `copy.ts` `CHAT_COPY` (add `basedOn: "Based on:"`, `promptsLabel`).
- `frontend/src/shared/evidence/EvidenceProvider.tsx` -- `litPins`, `setLitPins`, `isLit`, `cite` already exist (Story 4.6 prepared them); lit pins are cleared when the model unregisters.
- `frontend/src/shared/evidence/Cite.tsx` -- `InlineCitation({evidenceKey, raw})` (raised teal `[n]`, `data-lit` → tint); `model.ts` `pinNumber`.
- `frontend/src/shared/evidence/EvidenceEntryBox.tsx:34`, `EvidenceContent.tsx:115`, `EvidenceResult.tsx` (`FrameGrid`, `MoreMeasurements`, `MeasurementCard` use), `EvidenceTray.tsx:35,56`, `MeasurementCard.tsx` -- entries only know `selected`; add a `lit` state here.
- `frontend/src/shared/evidence/useMedia.ts` -- `useMedia(MD_QUERY)` (≥768px), `REDUCED_MOTION_QUERY`.
- `frontend/src/app/globals.css` -- Tailwind v4 theme; place for a `lit-pulse` keyframe.
- Tests: `frontend/src/modules/chat/chat.test.tsx` (mocked `fetch`, `Composed` harness), `frontend/src/shared/evidence/cite.test.tsx` (lit pins), `frontend/src/test/fixtures/results.ts`.

## Tasks & Acceptance

**Execution:**
- `config/rules.yaml` -- add `coach.suggested_prompts: {verified_fault: ["How do I know the drill is working?", "What does 'likely cause' mean?", "Can I do this drill in a net?"], no_fault: ["What did you check in my swing?"]}`.
- `backend/engine/src/aicoach_engine/rules.py`, `backend/tests/engine/test_rules.py` -- `SuggestedPrompts` model on `Coach`; validator: each list ≤3, no duplicates, every prompt is a `mock_answers` key; tests for the loaded values and for a rejected file (prompt without mock answer, 4 prompts).
- `backend/app/modules/coach/chat/schemas.py`, `api.py` -- `suggested_prompts: list[str]` on `ChatHistoryOut` and `ChatExchangeOut`; `suggested_prompts(result, rules, asked)`: list for `no_fault` when `main_finding == "no_fault"`, else `verified_fault`, minus prompts equal (normalised) to any stored player message (POST includes the new question).
- `backend/tests/test_chat_api.py` -- GET on verified and no-fault results returns the right list; POST of a prompt returns the list without it, and GET afterwards too; asking all prompts → `[]`; asking a prompt in different case/spacing removes it.
- `backend/tests/coach/test_suggested_prompts.py` (new) -- for each SM-13 fixture, every prompt of its result type through the Mock adapter (`MockCoachLLM`/`get_coach_llm` in mock mode, `answer(facts, [], prompt)`) → `kind == "answer"` and `grounding_check(out, facts, "chat").passed`.
- `tests/fixtures/citations.json` -- add 2–3 chat-answer entries (filled mock answers with `[E3]`, an answer with two citations); both parity tests stay green.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`uv run python -m app.export_openapi`, `npm run gen:api`).
- `frontend/src/shared/evidence/` (`EvidenceEntryBox.tsx`, `EvidenceContent.tsx`, `EvidenceResult.tsx`, `EvidenceTray.tsx`, `MeasurementCard.tsx`, `globals.css`) -- entries get `lit` (from `isLit`/`litPins`): `data-lit`, tint fill + teal outline (selected keeps its own styling); a short `lit-pulse` animation only under `motion-safe:` (no pulse with reduced motion); `cite.test.tsx`/`evidence.test.tsx` cases: lit entry has `data-lit` in panel, drawer and tray; no pulse class when reduced motion.
- `frontend/src/shared/evidence/Cite.tsx` -- `InlineCitation` gets optional `raised?: boolean` (default true) so the footnote can render an unraised `[n]`.
- `frontend/src/modules/chat/BasedOn.tsx` (new) -- `<p data-slot="based-on">` in `type-pin text-evidence-teal`: `Based on: ` + items joined by ` · `; evidence item = `InlineCitation` (raw `[n]` from `pinNumber`) + space + `label`; fact item = `label`.
- `frontend/src/modules/chat/SuggestedPrompts.tsx` (new) -- props `prompts`, `onPick`; `useMedia(MD_QUERY)`: ≥768px first 3 pills in a wrapping row, else first one full width; pill = `bg-card` 1px hairline border, `type-chip`, `rounded-full`, min-height 34px (44px hit area on phone); renders nothing for an empty list.
- `frontend/src/modules/chat/CoachChat.tsx`, `useChat.ts`, `copy.ts` -- coach messages render `BasedOn` under the text; a coach message with empty `based_on` is skipped; prompts from `history.data.suggested_prompts` shown above the composer only when the composer is enabled (not pending, not 503, history loaded); pick → `send(prompt)`; `useAskCoach.onSuccess` sets `suggested_prompts` from the exchange in the cache; a `useLitAnswerPins(messages)` effect: last coach message → `citationIds(text)` ∪ its `based_on` evidence ids (dedup) → `setLitPins`, and `setLitPins([])` on unmount.
- `frontend/src/modules/chat/chat.test.tsx` -- three prompts on desktop / one on phone, tap sends (POST body = prompt), refresh after an answer, no row for `[]`, none while pending/disabled/cut, footnote text for an answer and a refusal, empty `based_on` message not shown, lit ids = latest coach message's citations only (previous unlit after the next answer; lit on reopen), cut → no prompts/footnote and no chat fetch.

**Acceptance Criteria:**
- Given `GET`/`POST /api/analyses/{id}/chat` on a result, then the response holds `suggested_prompts` for its result type minus asked prompts, every prompt passes the Mock adapter + chat check on the three SM-13 fixtures, and `test_openapi` passes with regenerated types.
- Given `npm test`, then ESLint (boundaries included) and every Vitest case listed in the epic AC pass, including the shared citation fixture parity.
- Given the running app in mock mode, when a player taps a suggested prompt on a verified-fault result, then the mock answer shows with a "Based on:" footnote, the cited pin is lit in the Evidence panel, the tapped prompt disappears from the row, and the pins are still lit after a reload.

## Spec Change Log

## Review Triage Log

### 2026-12-07 — Review pass
- verdicts: 32 findings — high 0, medium 0, low 18, false 14, maybe-false 0
- findings:
  - `[low]` `[reject]` blind: a typed prompt without its "?" still leaves the prompt listed — the mock classifier uses the same punctuation-keeping normalisation, so stripping punctuation here would make the row and the mock answer disagree; a player tapping the pill sends it exactly.
  - `[low]` `[reject]` blind: the prompt normalisation exists three times (`mock_chat`, `chat/api`, `rules`) — same five-line rule in each, covered by tests in all three places; one shared helper would add a public engine API for no met divergence.
  - `[false]` `[reject]` blind: `get_rule_table`/`rules` not visible in `post_question` — `api.py` already imports `get_rule_table` and `post_question` sets `rules = get_rule_table()` before `ask` (pre-existing lines outside the hunk).
  - `[false]` `[reject]` blind: regenerated `openapi.json`/`schema.d.ts` missing — they are in the working tree and the commit; the staged review diff left generated files out on purpose; `test_openapi` passes.
  - `[low]` `[reject]` blind: the pulse replays when a lit entry remounts (drawer/tray opened) — a short one-shot when the evidence comes into view is harmless; tracking "newly lit" needs new provider state.
  - `[low]` `[reject]` blind: reduced motion guarded twice (`motion-safe:` and `useLitPulse`) — the hook makes the rule testable in jsdom; `useMedia` is a cheap `useSyncExternalStore` subscription.
  - `[low]` `[reject]` blind: a hidden empty-`based_on` answer would still be announced — the backend never stores one (grounding check), so the case is not met in use.
  - `[false]` `[reject]` blind: 1 → 3 pill flicker on first render — the prompts render only after the client-side history query resolves, when `matchMedia` already gives the real width; no server render of this component.
  - `[low]` `[patch]` blind: duplicate import from `./EvidenceEntryBox` in `EvidenceResult.tsx` — merged into one import.
  - `[low]` `[patch]` blind: `litPins.includes(m.key)` computed three times per row — `const lit` once per row.
  - `[low]` `[patch]` blind: the over-limit prompt test only asserts the path — now also asserts "at most 3".
  - `[false]` `[reject]` blind: overlap between the two prompt lists not checked — the lists are never shown together (one result type per analysis); no harm.
  - `[false]` `[reject]` blind: spec status/logs incomplete — the spec was mid-run when the diff was staged; this pass fills them.
  - `[false]` `[reject]` blind: a fast double tap sends a prompt twice — React flushes the discrete click's state update (mutation pending → row unmounted) before the next discrete event; same pattern as the composer's send button.
  - `[low]` `[reject]` blind: the cut test's GET count spans three renders — test-only robustness; it asserts the right total for the cases it runs.
  - `[low]` `[patch]` edge: tapping a prompt clears a typed draft — `pick(prompt)` restores the draft after `send`; new chat test.
  - `[low]` `[reject]` edge: two overlapping POSTs (two tabs) can show a prompt the other tab asked — needs two tabs on one analysis; the next GET corrects it.
  - `[low]` `[reject]` edge: `asked` is read before the model call, so a concurrent POST's prompt can stay in the response — same two-tab race; corrected on the next request.
  - `[false]` `[reject]` edge: `main_finding: cannot_analyse` gets verified-fault prompts — `_chat_result` refuses anything but status `result` (`409`), and a rejection is never `result`.
  - `[false]` `[reject]` edge: main verified fault without a drill — `Fault.drill` is required in the rules schema; every verified fault has a drill and a deciding measurement.
  - `[false]` `[reject]` edge: `suggested_prompts` missing from a response crashes — the field is required in both response models and the OpenAPI contract.
  - `[low]` `[patch]` edge: a hidden newest coach message leaves the older answer's pins lit — `litAnswerIds` takes the newest coach message and returns [] when it is not shown; new chat test.
  - `[low]` `[reject]` edge: pulse replays on remount — same as the blind row above.
  - `[low]` `[reject]` edge: a lit measurement inside the collapsed "n more measurements" row is not visible until the row opens — Story 4.5's disclosure is collapsed by design; activating the citation selects the item; auto-opening needs a controlled-open API. Recorded under residual risks.
  - `[low]` `[patch]` verification-gap: lighting a dashed-box entry (no frame, or failed image) untested — new `cite.test.tsx` cases with reduced motion off and on.
  - `[low]` `[reject]` verification-gap other: the phone verdict card's key-frame thumbnails also light — same shared entry component; lighting the cited frame there is consistent with "pins lit", no harm.
  - `[low]` `[reject]` verification-gap other: "cleared when the chat goes away" half of a test name not asserted there — covered by the mid-session `feature_disabled` test.
  - `[false]` `[reject]` intent: a refusal also unlights the previous pins — recorded Design Notes reading ("until the next answer" = next coach reply); the matrix row states it.
  - `[false]` `[reject]` intent: normalised rather than exact "already sent" match — a superset of exact matching; nothing exact-matching would keep is shown wrongly.
  - `[false]` `[reject]` intent: empty `based_on` message hidden — the only reading satisfying "never rendered without a footnote" and "derives no labels" (Design Notes).
  - `[false]` `[reject]` intent: pytest runs each fixture's own result-type prompts, not all four on all three — prompts are only ever suggested for their result type, which is what "no prompt suggests something that would be refused" needs.
  - `[false]` `[reject]` intent: lit pins and layout proven in jsdom only — the D12 browser check on the running app showed the lit E3 card, the footnote, the prompt row on desktop and phone (screenshots).

## Design Notes

- **Empty `based_on`.** The backend never stores one (grounding check requires it). The AC says such a message "is never rendered without a footnote" and the frontend "derives no labels", so the only reading that satisfies both is to skip the message; recorded as the conservative choice.
- **Lit set.** Latest *coach message* (answer or refusal), not latest answer-kind: a refusal after an answer unlights the old pins ("stay lit until the next answer"). Union of inline `[E<n>]` and `based_on` evidence ids, as the AC names both.
- **Lit vs selected.** Lit entries use tint + teal outline like a selection (EXPERIENCE: "highlights … (tint fill, teal outline)", "citations stay lit"); `data-lit` distinguishes them in tests. The pulse is a short one-shot (`motion-safe:` only), never infinite.
- **Prompt matching** uses the same normalisation as the mock classifier, so a typed "what did you check in my swing" also removes the prompt.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/engine/test_rules.py tests/coach tests/test_chat_api.py tests/test_openapi.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- full backend suite in the background (`uv run pytest -q --basetemp=D:/tmp-aicoach/pytest`, ~15 min) -- expected: pass (`-m pg`/`llm` skipped as configured).
- `cd frontend; npx tsc --noEmit` and `npm test` -- expected: clean, all pass.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match.

**Browser check (D12, story key `6-6-see-what-answer-rests-on-suggested-questions`):**
- Start: `docker compose up -d db proxy` (`BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`); backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `FEATURE_CHAT=true`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health`.
- `playwright-cli -s=6-6` at 1344×900 on `http://localhost:8080`: sign up `d12-6-6-…@example.com`; send tuning clip `early-extension/IMG_3359.MOV` (read only); at the result 3 prompt pills above the composer (screenshot); tap "How do I know the drill is working?" → answer with `[3]` and "Based on: [3] … · …" footnote, pin 3 entry `data-lit` in the panel, prompt row now 2 (screenshot); click footnote `[3]` → panel item highlighted; reload → footnote and lit pin still there; `resize 390 844` → one full-width pill (screenshot); console: no app errors.
- Clean up: `playwright-cli -s=6-6 close`; stop uvicorn and `next dev`; `docker compose stop`; reset dev clips the startup catch-up marked `failed` to `pending`; delete `D:/tmp-aicoach`.

**Verification result (2026-12-07):** targeted backend run (`test_rules`, `tests/coach`, `test_chat_api`, `test_openapi`) 617 passed / 6 skipped after the `test_openapi` contract update; `lint-imports` 5 kept; `npx tsc --noEmit` clean; `npm test` ESLint clean, 68 files / 1315 tests pass; key regex grep: no match. Browser check through Caddy on 8080 (mock mode, `FEATURE_CHAT=true`), tuning clip `early-extension/IMG_3359.MOV`: at the result 3 pills above the composer ([prompts-desktop.png](screenshots/6-6-see-what-answer-rests-on-suggested-questions/prompts-desktop.png)); tapping "How do I know the drill is working?" → mock answer with `[3]` and footnote "Based on: [3] hip movement toward the ball · Wall drill", measurement card E3 `data-lit` in the panel, row down to 2 prompts ([answer-based-on-lit-pin.png](screenshots/6-6-see-what-answer-rests-on-suggested-questions/answer-based-on-lit-pin.png)); footnote `[3]` → E3 card `aria-current`; reload → footnote, 2 prompts and E3 lit still there; 390×844 → one pill 350×44, no horizontal scroll ([prompt-phone.png](screenshots/6-6-see-what-answer-rests-on-suggested-questions/prompt-phone.png)). Console: only the pre-signup `401 /api/me`, no app errors. Cleanup: session closed, uvicorn and `next dev` stopped, `docker compose stop`, 28 catch-up `failed` clips reset to `pending`.

**Full backend suite (2026-12-07):** 1818 passed, 52 skipped (19 min). **After the review fixes:** draft kept on prompt tap, hidden newest coach message lights nothing, lit dashed-box entry tested, "at most 3" asserted; chat + evidence Vitest 220 passed (2 new chat, 2 new cite cases), `tsc` and ESLint clean.

**Design note (implementation):** the pulse animates `outline-offset` (8px → resting), not `box-shadow`: `style-rules.test.ts` bans CSS shadows. On a key frame the outline and pulse sit on the image box (`CITED_FRAME`), so `data-lit` is on the entry button and the pulse class on its frame box.

**Manual checks (D2):** lit-pin pulse off with OS reduced motion on a real device; prompts on a real phone over Wi-Fi; remove D12 account `d12-6-6-*@example.com`.

**Verification after the review patches (parent, 2026-12-07):** `npx tsc --noEmit` clean; `npm test` ESLint clean, 1319 tests pass; targeted backend run 617 passed / 6 skipped; key regex grep: no match. The patches touch no layout, so the browser check was not repeated.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** Every coach message now ends with a "Based on:" footnote in mono teal (evidence as unraised `[n]` citation buttons plus the server label, facts by label; a refusal lists what was checked); a coach message with an empty `based_on` is not shown. Suggested prompts come from `rules.yaml` `coach.suggested_prompts` (verified fault: 3, no fault: 1; validated: ≤3, no repeats, each has a mock answer) and are returned by `GET`/`POST …/chat` as `suggested_prompts`, minus prompts already asked (case/spacing-insensitive). The chat shows up to three card pills above the composer from 768 px, one full-width pill below, only while the composer can send; a tap sends like the composer and keeps any draft; the row is replaced after each answer. The newest coach message's cited evidence (inline `[E<n>]` + `based_on` evidence) is lit in the Evidence panel, drawer and tray (`data-lit`, tint + teal outline, one short outline pulse only without reduced motion), also on reopen, and cleared on the next coach message, cut or unmount. OpenAPI and frontend types regenerated.

**Files changed**
- `config/rules.yaml`, `backend/tests/engine/fixtures/rules-pinned.yaml` -- `coach.suggested_prompts`.
- `backend/engine/src/aicoach_engine/rules.py`, `backend/tests/engine/test_rules.py` -- `SuggestedPrompts` model and cross-checks, tests.
- `backend/app/modules/coach/chat/api.py`, `schemas.py` -- `suggested_prompts` on both chat responses.
- `backend/tests/test_chat_api.py`, `backend/tests/coach/test_suggested_prompts.py` (new), `backend/tests/test_openapi.py` -- API, mock-answerability and contract tests.
- `tests/fixtures/citations.json` -- chat-answer parity cases.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `index.ts` -- regenerated contract, `BasedOnItem` alias.
- `frontend/src/modules/chat/BasedOn.tsx`, `SuggestedPrompts.tsx`, `useLitAnswerPins.ts` (new), `CoachChat.tsx`, `useChat.ts`, `copy.ts`, `chat.test.tsx` -- footnote, prompts, lit pins and tests.
- `frontend/src/shared/evidence/Cite.tsx`, `EvidenceEntryBox.tsx`, `EvidenceResult.tsx`, `EvidenceTray.tsx`, `MeasurementCard.tsx`, `useMedia.ts`, `index.ts`, `cite.test.tsx`, `frontend/src/app/globals.css` -- lit state, pulse, unraised citation.
- `frontend/src/app/(app)/swing/[analysisId]/SwingWithChat.test.tsx` -- mock reply shape.
- `docs/_bmad-output/implementation-artifacts/screenshots/6-6-see-what-answer-rests-on-suggested-questions/` -- D12 evidence; `manual-checks.md` -- 6.6 lines.

**Review findings.** 32 findings (low 18, false 14). Patched (all low): draft kept on prompt tap, hidden newest coach message lights nothing, dashed-box lit entry tested, "at most 3" asserted, duplicate import and repeated `includes` cleaned up. Deferred: none. Rejected: 25, each with its reason in the Review Triage Log (punctuation in typed prompts, triplicated normalisation, pulse replay on remount, double reduced-motion guard, two-tab races, lit row inside a collapsed disclosure, verdict-card thumbnails lighting, and the false claims).

**Follow-up review recommended:** false (patched: 0 high, 0 medium, 6 low).

**Verification.** Full backend suite 1818 passed / 52 skipped; targeted backend 617 passed / 6 skipped after patches; `tsc` clean; `npm test` 1319 pass; key grep no match. D12 browser check: passed (mock mode, Caddy on 8080, 3 screenshots, console no app errors).

**Manual checks pending** (in `manual-checks.md`): reduced-motion pulse on a real device; prompts and footnote on a real phone; remove `d12-6-6-*@example.com`.

**Residual risks:** a lit measurement inside the collapsed "n more measurements" row is only visible once the row is opened; the pulse replays when a lit entry remounts (drawer/tray opened); a typed prompt without its "?" still leaves the pill; if a send of a tapped prompt fails on the network, the composer gets the prompt and the earlier draft is lost (spec: question back in the composer).
