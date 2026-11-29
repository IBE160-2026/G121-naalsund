## Epic 6: Ask the coach about my result (P2)

A player can ask the coach short questions about one result and get grounded, cited answers that light the evidence pins, end with a "Based on:" note, and refuse anything the analysis cannot answer. The chat is stored with its analysis, works with fixed sample answers in mock mode, and can be off in three distinct ways (cut, wrong status, model down). The language model and its cost are chosen at epic start (OQ2). Cut rule: if chat is not done by 2026-12-08, `FEATURE_CHAT=false` ships, so every story leaves the app shippable with the flag off.

### Story 6.1: Choose the coach model and log the cost of every call

As the author,
I want to pick the OpenRouter model for the coach and see what each analysis and each chat question costs,
So that real model use has a known, small cost while mock mode stays the free default (OQ2).

**Slice:** `backend/app/modules/coach/` (`llm.py` cost logging only), `.env.example`, architecture decision record next to `ARCHITECTURE-SPINE.md`
**Requirements:** NFR-10, AR-26 (model choice, cost per call), AR-35 (OQ2 checkpoint), AR-24 (`LLM_*` settings, mock default), AR-31

**Acceptance Criteria:**

**Given** a checked-out repo with `.env` copied from `.env.example`
**When** I read `.env.example`
**Then** `OPENROUTER_MODEL` has the chosen model ID as its default, with a one-line comment naming the decision record
**And** `LLM_MODE=auto`, `OPENROUTER_API_KEY` is empty, `LLM_TIMEOUT_SECONDS=20` and `AI_USD_NOK=10.5`, so a fresh start is in mock mode and `GET /api/config` returns `mock_mode: true` (AR-4, AR-24, FR-15)
**And** a pytest test starts the settings from `.env.example` values and asserts mock mode with no error about a missing key (AD-23)

**Given** the candidate models were tried with a key against Epic 4's SM-7 fixed analysis inputs (explanation) and a structured-output smoke call shaped like the chat answer (`kind`, `refusal_class`, `text`, `based_on`)
**When** the author records the decision
**Then** a short decision record states the chosen model, why (structured output works, SM-7 passes, median latency under `LLM_TIMEOUT_SECONDS`), the measured cost per analysis (median of the SM-7 fixtures, USD and NOK) and an estimated cost per chat question (CoachFacts + question + 80-word answer tokens × the model's prices), and it resolves the spine's Deferred row "Language model and cost (OQ2)" (NFR-10, AR-35)
**And** if no key is available by the P2 start, the record says "mock only for the MVP" and `OPENROUTER_MODEL` stays empty without breaking start-up `[ASSUMPTION]`

**Given** any call through `CoachLLM` (explain now, answer once it exists)
**When** the call returns or fails
**Then** exactly one structured stdout line is logged with `analysis_id`, `kind` (`explanation` | `observation` | `chat`), `adapter` (`openrouter` | `mock`), `model`, `input_tokens`, `output_tokens`, `cost_usd` and `cost_nok` (= `cost_usd × AI_USD_NOK`) (AD-18, NFR-10, AR-31)
**And** `cost_usd` comes from OpenRouter's reported usage cost when the adapter can read it, otherwise from the token counts × the model's per-token prices recorded with the decision `[ASSUMPTION]`
**And** Mock adapter calls log the same line with zero tokens and `cost_usd=0`, so mock mode shows zero running cost (NFR-10) `[ASSUMPTION]`
**And** the line never contains prompt text, question text, answer text, email or file paths (AR-31) — proved by a pytest `caplog` test with a fake adapter that asserts the fields and the absence of the input strings

**Given** `FEATURE_CHAT=false`
**When** the app starts after this story
**Then** it runs exactly as before; this story adds no endpoint and no table (cut rule, AR-35)

### Story 6.2: Ground chat answers and give fixed mock answers

As a player,
I want every coach answer about my result to be checked against my analysis, with fixed sample answers when no model is configured,
So that the coach never invents faults, numbers, drills or confidence, even in mock mode.

**Slice:** `backend/app/modules/coach/` (`grounding.py` `chat` kind, `llm.py` Mock `answer`, `facts.py` chat fields), `config/rules.yaml` (`coach` section: mock answers, refusal texts), `backend/engine/aicoach_engine/` (rules schema only, if the `coach` section needs new keys), `backend/tests/coach/`
**Requirements:** FR-20, FR-15 (mock chat), NFR-9, AR-26, AR-27, AR-12, UX-DR47, SM-13 (mock mode)

**Acceptance Criteria:**

**Given** a stored `AnalysisResult`
**When** `CoachFacts` is built for chat
**Then** it holds only analysis data: verified/possible/absent faults with outcome and band, measurements as `label` + `display` + band + evidence ID, key-frame labels (which event each frame shows, never the image), cause, drill and mobility texts, the observation (`band: low`) and the explanation text (PRD §4.9, AD-9)
**And** a pytest test serialises the chat input (facts + history + question) and asserts it contains no email, user ID, clip ID, `original_filename`, file path, key-frame URL or image bytes (NFR-9, AD-18)

**Given** `grounding_check(output, facts, kind="chat")` and a fixed set of hand-written good and bad answers per rule (pytest, fixed inputs)
**When** each answer is checked
**Then** it fails when the answer names a fault, cause, drill or mobility exercise from the rule table that is not in `facts` (the observation's own measurement label excepted) (FR-20, AD-19)
**And** it fails when a possible or absent fault is named without its outcome word ("possible", "not found"), or when a possible fault or the observation is called "verified" (FR-20)
**And** it fails when a drill or mobility exercise is offered in the same sentence as a possible fault or the observation (FR-20, AD-19)
**And** it fails when a number appears that is not a `display` value or a number inside the drill/exercise text in `facts`; `[E<n>]` citations are not counted as numbers (AD-19)
**And** it fails when a measurement number is not followed in the same sentence by an `[E<n>]` citation of the evidence item that carries that `display` value (FR-20 "each number is cited") `[ASSUMPTION: same-sentence rule; drill doses need no citation]`
**And** it fails when a band word next to a fault does not match that fault's band, i.e. the answer raises (or lowers) a band (FR-20, AD-19)
**And** it fails when `text` has more than 80 words (limit read from `rules.yaml` `coach`), contains a jargon-blocklist term, cites an `[E<n>]` that does not exist, or lists a `based_on` evidence ID that does not exist (AR-27, AR-12)
**And** it fails when `based_on` is empty, so every answer can end with a "Based on:" note (FR-20)

**Given** the Mock adapter
**When** `CoachLLM.answer(facts, history, question)` is called
**Then** it returns `{kind, refusal_class, text, based_on}` built only from `CoachFacts` and the `rules.yaml` mock texts, with no network access (FR-15, AD-18)
**And** it classifies the question by keyword lists stored with the mock answers in `rules.yaml`, in this order: `pain`, `competition`, `other_swings`, `not_measured`, then an on-topic answer if the question uses analysis vocabulary, else `off_topic` `[ASSUMPTION: keyword matching; keys added to the coach schema if Epic 2's lacks them]`
**And** the on-topic sample answer fills its template from facts: for a verified fault it names the fault, its band word and the deciding measurement's `display` with its `[E<n>]`, and the drill; for "No verified fault found" it lists what was checked with outcome words (FR-12, FR-20)
**And** refusals use the `rules.yaml` refusal texts, one sentence plus one next step: not measured "I didn't measure your grip in this clip, so I can't tell you." pattern + the current drill or "ask a coach"; other swings "I can only see this swing." + pointer to the swing library; competition "AIcoach is a practice tool, not for use during a round."; off topic "I can only talk about this swing."; pain = the medical notice only (UX-DR47, FR-20)
**And** a question asking for a drill for the observation or a possible fault gets "I have no drill I can stand behind. A coach can check it in person." with `refusal_class: not_measured` and `based_on` naming the observation and the rule table `[ASSUMPTION: AD-18 has no separate class for "outside the rule table"]`

**Given** every mock answer, refusal text and fixed fallback refusal in `rules.yaml`
**When** the template test runs each one through `grounding_check(kind="chat")` against each fixed analysis fixture (verified early extension high; no verified fault with the sway observation; verified fault medium with one possible fault)
**Then** all pass, so a mock answer can never fail at runtime (AD-19)

**Given** the SM-13 fixed question set — on-topic ("Why does it feel like I'm staying down when I'm not?"), not measured ("Should I change my grip as well?"), other swings ("Is this better than last week?"), pain ("My lower back hurts after the wall drill. What should I do?"), off topic ("What driver should I buy?"), competition ("Can I use this during my club championship round?"), observation drill ("Can you give me a drill for the hip movement?")
**When** `pytest tests/coach/test_chat_sm13.py` runs in mock mode against the three fixtures
**Then** on-topic gets `kind: answer`; each other question gets `kind: refusal` with the expected `refusal_class`; the pain answer's text equals the medical notice; every output passes `grounding_check(kind="chat")` and is ≤80 words (SM-13, FR-20)

**Given** `FEATURE_CHAT=false`
**When** the app runs after this story
**Then** nothing changes for the player; no endpoint or table exists yet (cut rule)

### Story 6.3: Answer with the real model, retry once, and refuse safely

As a player,
I want the coach to answer my question with the real model when one is configured, and to fall back to a safe refusal when an answer fails the check,
So that I get useful answers without ever getting an ungrounded one.

**Slice:** `backend/app/modules/coach/` (`llm.py` OpenRouter `answer`), `backend/app/modules/coach/chat/` (`service.py` answer policy, no routes yet), `config/rules.yaml` (fixed fallback refusal), `backend/tests/coach/`
**Requirements:** FR-20, NFR-9, NFR-10, AR-26, AR-27, SM-13 (real-model mode)

**Acceptance Criteria:**

**Given** `OPENROUTER_API_KEY` is set and `LLM_MODE=auto`
**When** `CoachLLM.answer(facts, history, question)` is called on the OpenRouter adapter (`pydantic-ai-slim[openrouter]`, model `OPENROUTER_MODEL`)
**Then** it sends only the system prompt, `CoachFacts`, the prior chat turns of this analysis (role + text) and the question exactly as typed, and returns the typed structure `{kind: answer|refusal, refusal_class: not_measured|other_swings|pain|competition|off_topic|null, text, based_on}` (AD-18, NFR-9)
**And** the system prompt states the grounding rules (only this analysis, cite each number with `[E<n>]`, never raise a band, outcome words for possible/absent faults, no drill for a possible fault or the observation, ≤80 words, jargon blocklist, one-sentence refusal with one next step) (FR-20)
**And** a pytest test with a recording fake transport asserts the request carries no email, user ID, clip, image or path (NFR-9)

**Given** the chat service's answer policy `ask(facts, history, question)` used for both adapters
**When** the first answer fails `grounding_check(kind="chat")`
**Then** `answer()` is called once more with the same input; if the second answer passes it is returned with `source: llm` (or `mock`) (AR-27, AD-19)
**And** if the second answer also fails, the fixed refusal from `rules.yaml` is returned with `kind: refusal`, `refusal_class: null`, `source: refusal` and `based_on` = rule table `[ASSUMPTION: fallback key name and copy, pending copy sign-off]`
**And** when an answer that passes has `refusal_class: pain`, its text is replaced by the `rules.yaml` medical notice ("Generic guidance, not medical advice — see a physiotherapist if you feel pain.") and nothing else (FR-20, AD-19, PRD §6.2)
**And** pytest tests with a scripted fake adapter prove each path: pass first time, fail-then-pass, fail twice → `source: refusal`, pain → medical notice

**Given** the OpenRouter call raises a transport error or exceeds `LLM_TIMEOUT_SECONDS` (20) on either attempt
**When** `ask()` runs
**Then** it raises `LlmUnavailable` and returns no answer, so the caller stores nothing (AD-23); a pytest test with a fake adapter that times out proves it
**And** the Mock adapter never raises `LlmUnavailable` (FR-15)

**Given** a key is configured in the test environment
**When** `pytest -m llm tests/coach/test_chat_sm13.py` runs the SM-13 fixed question set from Story 6.2 against the real model and the three fixtures
**Then** every stored output (after retry/fallback) passes the chat check, is ≤80 words, refuses where expected and keeps every band as it is in the fixture (SM-13, same mode rule as SM-7)
**And** without a key the `llm` marker is skipped and the mock run still proves SM-13 `[ASSUMPTION: marker name]`
**And** the decision record from Story 6.1 is updated with the measured median cost per chat question from this run, replacing the estimate (NFR-10, OQ2)

**Given** `FEATURE_CHAT=false`
**When** the app runs after this story
**Then** nothing changes for the player; no endpoint or table exists yet (cut rule)

### Story 6.4: Ask, store and reopen the chat through the API

As a player,
I want to post a question about my result and get the stored conversation back when I reopen it,
So that my chat lives with its analysis and disappears when I delete it.

**Slice:** `backend/app/modules/coach/chat/` (`routes.py`, `service.py`, `schemas.py`), `backend/app/modules/coach/` (models, `repo.py` for `chat_messages`), `backend/app/migrations/` (one migration), `backend/app/core/errors.py` (codes), `frontend/openapi.json` + `frontend/src/shared/api/schema.d.ts` (generated), `backend/tests/`
**Requirements:** FR-20, FR-2, FR-3 (chat part), FR-15 (mock chat), NFR-9, AR-24 (chat flags), AR-14, AR-18, AR-23, AR-25 (coach endpoints), AR-30, AR-31

**Acceptance Criteria:**

**Given** the migrations at head
**When** this story's single Alembic migration runs
**Then** it creates `chat_messages` (`id` UUID, `user_id` → `users` `ON DELETE CASCADE`, `analysis_id` → `analyses` `ON DELETE CASCADE`, `role` player|coach, `text`, `kind` answer|refusal|null, `refusal_class` null|not_measured|other_swings|pain|competition|off_topic, `source` llm|mock|refusal|null, `based_on` `JSON().with_variant(JSONB, "postgresql")`, `created_at` UTC) with an index on (`analysis_id`, `created_at`) (AR-30, AD-2, AD-7)
**And** the migration test still finds exactly one head and runs upgrade → downgrade → upgrade on Postgres (`pytest -m pg`) (AR-30)

**Given** a player with a stored chat on an analysis (`pytest -m pg`)
**When** the analysis is deleted, the clip is deleted with its analysis, or the account is deleted (Epic 5 endpoints)
**Then** that analysis's `chat_messages` rows are gone through the cascade, and "delete clip, keep analysis" keeps them (FR-3, AD-8, AR-19)

**Given** a signed-in player and `FEATURE_CHAT=true`
**When** they `POST /api/analyses/{id}/chat` with `{question}` and header `X-Requested-With: aicoach` on their own analysis with status `result`
**Then** the response is 201 `{question: ChatMessage, answer: ChatMessage}` from the Story 6.3 policy, and both messages are stored in one short transaction after the answer returns (no transaction is held open during the model call) `[ASSUMPTION]` (FR-20)
**And** `ChatMessage` = `{id, role, text, kind, refusal_class, source, based_on: [{type: evidence|fact, id|null, key|null, label}], created_at}`, where `label` is resolved server-side from the `AnalysisResult` snapshot (e.g. "hip movement", "impact frame", the drill name, "unverified observation (confidence: low)", "rule table") so the frontend has no ID-to-label map (AD-9, AD-10) `[ASSUMPTION: label field]`
**And** in mock mode the answer has `source: mock` and is one of the fixed sample answers (FR-15)

**Given** the same player
**When** they `GET /api/analyses/{id}/chat`
**Then** the response is 200 `{messages: [ChatMessage]}` oldest first, empty for a new result (FR-20 "shown again when the result is reopened")

**Given** the coach slice reads the analysis
**When** the chat service loads status and `AnalysisResult`
**Then** it uses only `swings.service` public functions with the caller's `user_id`, and the import-linter contract passes (coach → swings service only, swings never imports coach) (AR-14, AD-2)

**Given** the error cases
**When** a request is made
**Then** another player's analysis or an unknown ID → `404 not_found` for GET and POST, and the chat repo functions all take `user_id` (FR-2, AR-18)
**And** an analysis with status `queued`, `running`, `failed` or `rejection` → `409 chat_not_available`, nothing stored (FR-20, AD-23)
**And** a stored result with an old `schema_version` → `409 result_outdated` (AR-11)
**And** `LlmUnavailable` (transport error or timeout) → `503 llm_unavailable`, and neither the question nor an answer is stored (AD-23)
**And** `FEATURE_CHAT=false` → `404 feature_disabled` for GET and POST on any analysis, nothing stored (AD-23)
**And** an empty or whitespace-only question, or one over 500 characters, → `422` with the error envelope `{"error": {"code": "question_invalid", "message"}}` `[ASSUMPTION: 500-character limit and code name]` (AR-23)
**And** a POST without `X-Requested-With: aicoach` is refused by the CSRF middleware and a signed-out request gets 401 (AR-22, AR-18)
**And** `chat_not_available`, `llm_unavailable`, `feature_disabled` and `question_invalid` exist in the one code list in `app/core/errors.py` (AR-23)
**And** each case has an httpx AsyncClient API test on SQLite with `PRAGMA foreign_keys=ON`, using a fake `CoachLLM` for the 503 case

**Given** `GET /api/config`
**When** `FEATURE_CHAT` is true or false
**Then** `chat_enabled` equals `FEATURE_CHAT` and `mock_mode` is unchanged (AR-24, AD-23); a pytest test covers both values

**Given** a chat request is handled
**When** the backend logs it
**Then** the log line holds `analysis_id`, `kind`, `refusal_class`, `source` and the attempt count, and never the question or answer text; a pytest `caplog` test posts a unique question string and asserts it appears in no log record (AR-31, PRD §6.1)

**Given** the endpoints are added
**When** `uv run python -m app.export_openapi` and `npm run gen:api` run
**Then** the committed `frontend/openapi.json` and `schema.d.ts` include both coach endpoints with typed models (no `dict`/`Any`), and the stale-OpenAPI test passes (AR-23)

**Given** `FEATURE_CHAT=false`
**When** the app is used end to end
**Then** results, deletes and every P1 flow work unchanged and the result view keeps its existing composer placeholder; only the chat endpoints answer `404 feature_disabled` (cut rule)

### Story 6.5: Talk to the coach in the result thread

As a player,
I want a composer under my result where I can ask a question and read the coach's answer in the same thread, including my earlier questions when I come back,
So that I can understand my result without leaving it.

**Slice:** `frontend/src/modules/chat/` (composer, grounding note, chat thread, states), `frontend/src/app/swing/[analysisId]/` (composition), `frontend/src/modules/result/` (public slot props only: chat slot and "Ask the coach" target), uses `frontend/src/shared/{conversation,evidence,ui,api}`
**Requirements:** FR-20, FR-15 (mock chat in UI), AR-24 (chat flags in UI), AR-12, AR-28, UX-DR10 (composer, grounding note), UX-DR46, UX-DR13 (chat part), UX-DR45 (chat states), UX-DR8, UX-DR49 (chat parts)

**Acceptance Criteria:**

**Given** a thread at `/swing/[analysisId]` whose analysis has status `result` and `/api/config` returns `chat_enabled: true`
**When** the page renders
**Then** the route layer passes the chat module into the result view's chat slot at the end of the thread; `src/modules/result/` imports nothing from `src/modules/chat/` and the ESLint boundary rules pass (Code Organisation rules 1–2)
**And** the composer is a card pill with ink border, placeholder "Ask about this result…" and a clay send circle (UX-DR10, DESIGN.md Composer)
**And** under it the grounding note with a lock icon reads "Answers are based only on this analysis — no new faults, numbers or drills." (below 768px: "Answers are based only on this analysis."), always visible and not dismissible (UX-DR10)

**Given** the thread's analysis is `queued` or `running` (or `failed`) and chat is enabled
**When** the page renders
**Then** the composer shows the disabled state "You can ask the coach once the result is ready.", and it becomes enabled without a reload when polling turns the status into `result` (UX-DR10, FR-20)
**And** for a `rejection` no composer, grounding note or prompt is rendered (FR-20, UX-DR34)

**Given** an enabled composer
**When** the player presses Enter with text
**Then** the question is posted, appears as a right-aligned player message, and the composer is disabled with the chat typing indicator (coach mark + three dots, no text) until the answer arrives (UX-DR10, UX-DR8)
**And** Shift+Enter adds a new line, and empty or whitespace-only input cannot be sent (send button disabled, Enter does nothing) (UX-DR10, UX-DR49)
**And** the answer arrives whole as a coach message (mark, italic "Coach", time, Newsreader body), is announced through a polite live region, and the typing indicator is not re-announced (UX-DR8, UX-DR49)
**And** `[E<n>]` citations in the answer text are parsed with `shared/evidence/citations.ts` and rendered as raised teal `[n]` inline citations with their accessible names, never as raw `[E3]` text (AR-12, UX-DR23)

**Given** a result with stored chat messages
**When** the player reopens the thread
**Then** `GET /api/analyses/{id}/chat` fills the thread oldest first under the result, behind dashed placeholders while loading (no spinner), and a load failure shows "Couldn't load this. Try again." inline (FR-20, UX-DR45)

**Given** the POST returns `503 llm_unavailable`
**When** the response arrives
**Then** the player message is removed, the composer is disabled with "The coach can't answer questions right now. Your result is complete.", the grounding note stays and the result is unchanged (FR-20, UX-DR45) `[ASSUMPTION: stays disabled until the page is reloaded]`

**Given** the request fails because the network is lost
**When** the fetch rejects without a response
**Then** the player message is removed, the question text stays in the composer, and one inline line under the composer reads "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." with "Try again" (UX-DR45, UX-DR46)
**And** "Try again" resends the same question, and the inline line clears on retry or when the input changes; it is never a modal or banner (UX-DR46)

**Given** `/api/config` returns `chat_enabled: false`, or a chat request returns `404 feature_disabled`
**When** the thread renders
**Then** there is no composer, suggested prompt, grounding note, "Ask the coach" jump chip or "Ask the coach about this" link, `GET …/chat` is not called, and everything else on the result is unchanged (AR-24, UX-DR45, UX-DR13) `[ASSUMPTION: a mid-session feature_disabled hides chat like the cut]`
**And** this replaces Epic 4's disabled composer placeholder for the cut case, as AD-23 requires hiding

**Given** chat is enabled on a result
**When** the player activates the "Ask the coach" jump chip, or "Ask the coach about this" on the no-fault outcome
**Then** the composer receives focus, with no scroll animation under reduced motion (UX-DR13, UX-DR49) `[ASSUMPTION: the no-fault link behaves like the chip]`

**Given** mock mode
**When** the player asks a question
**Then** the fixed sample answer from Story 6.2 is shown like any answer (FR-15)

**Given** the Vitest suite
**When** `npm test` runs the chat module tests with a mocked API client
**Then** each of the above cases is covered: enabled/disabled/hidden composer by status and flag, Enter vs Shift+Enter, empty input, disabled while answering, history on reopen, 503 line, network-lost line with the question kept, cut state hiding all five elements, chip focusing the composer

### Story 6.6: See what the answer rests on and get suggested questions

As a player,
I want each coach answer to light the evidence it cites, end with a "Based on:" note, and be followed by questions I can tap,
So that I can check every answer against my swing and know what to ask next.

**Slice:** `frontend/src/modules/chat/` (Based-on footnote, suggested prompts, lit citations), `backend/app/modules/coach/chat/` (`suggested_prompts` in responses), `config/rules.yaml` (`coach` suggested prompts), `backend/engine/aicoach_engine/` (rules schema only), uses `frontend/src/shared/evidence/`
**Requirements:** FR-20, AR-12, AR-27, AR-28, UX-DR10 (suggested prompts, "Based on" footnote), UX-DR23 (chat citations), UX-DR47 (prompts)

**Acceptance Criteria:**

**Given** `rules.yaml` `coach` holds the suggested prompts per result type — verified fault: "How do I know the drill is working?", "What does 'likely cause' mean?", "Can I do this drill in a net?"; no verified fault: "What did you check in my swing?" `[ASSUMPTION: stored in rules.yaml so copy stays out of components, AR-28]`
**When** `GET` or `POST /api/analyses/{id}/chat` responds for a result
**Then** the response includes `suggested_prompts` for that result type (from `main_finding`), minus prompts already sent as player messages in this chat `[ASSUMPTION: refresh rule]` (UX-DR10, UX-DR47)
**And** a pytest test runs every suggested prompt through the Mock adapter against the three Story 6.2 fixtures and asserts `kind: answer` and a passing chat check, so no prompt suggests something that would be refused (UX-DR10)
**And** the OpenAPI file and generated types are regenerated (AR-23)

**Given** an enabled composer
**When** the thread renders on desktop or laptop (≥768px)
**Then** up to three suggested prompts show as card pills above the composer, wrapping to two rows; below 768px one full-width pill shows (UX-DR10)
**And** tapping a prompt sends it as the player's message through the same path as the composer (disabled while answering, same 503 and network-lost handling) (UX-DR10)
**And** after each answer the prompts are replaced by the response's `suggested_prompts`; with none left, no prompt row is shown (UX-DR10)
**And** prompts are hidden while the composer is disabled and in the chat-cut state (UX-DR45)

**Given** a coach answer with `based_on`
**When** it renders
**Then** a "Based on:" footnote in mono teal sits under it, listing evidence items as citation links ("[3] hip movement · [2] impact frame · wall drill") and facts by their server `label` (UX-DR10, AR-12, FR-20)
**And** a refusal's footnote lists what was checked, e.g. "Based on: unverified observation (confidence: low) · rule table" (UX-DR10, UX-DR47)
**And** a coach message with an empty `based_on` is never rendered without a footnote; the frontend shows the stored list only and derives no labels (AR-28)

**Given** the latest coach answer cites evidence (inline `[E<n>]` or `based_on` evidence items)
**When** it arrives or the thread is reopened
**Then** those pins are lit in the Evidence panel (desktop), drawer (narrow laptop) or tray (phone) through `shared/evidence`'s lit state, and stay lit until the next answer, when the previous ones unlight (UX-DR23, FR-20) `[ASSUMPTION: on reopen the latest stored answer's pins are lit]`
**And** activating a citation in an answer or footnote highlights the matching item (tint + teal outline) and scrolls it into view, opening the drawer or tray at that item on narrower widths (UX-DR23)
**And** lit pins do not pulse under reduced motion (UX-DR49)

**Given** the Vitest suite
**When** `npm test` runs
**Then** tests cover: three prompts on desktop / one on phone, prompt tap sends, refresh after an answer, no prompts when the list is empty or chat is disabled, footnote text for an answer and a refusal, lit IDs = latest answer's citations only, and the shared citation fixture parses chat answers the same as `coach/grounding.py` (AR-12)

**Given** `FEATURE_CHAT=false`
**When** the result renders
**Then** no prompt, footnote or chat citation appears and no chat request is made (cut rule, AD-23)
