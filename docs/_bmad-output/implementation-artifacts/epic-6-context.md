# Epic 6 Context: Ask the coach about my result (P2)

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A signed-in player can ask the coach short questions about one finished result and get grounded, cited answers that light the evidence pins, end with a "Based on:" note, and refuse anything the analysis cannot answer. The chat is stored with its analysis, reappears on reopen, is deleted with it, works with fixed sample answers in mock mode (no key, no cost), and can be switched off cleanly. The language model (Gemini 2.5 Flash Lite via OpenRouter) and its per-call cost are decided and measured. Every story must leave the app shippable with `FEATURE_CHAT=false` (cut rule). The decision has been taken that chat ships, so `.env.example` keeps `FEATURE_CHAT=true`.

## Stories

- Story 6.1: Choose the coach model and log the cost of every call
- Story 6.2: Ground chat answers and give fixed mock answers
- Story 6.3: Answer with the real model, retry once, and refuse safely
- Story 6.4: Ask, store and reopen the chat through the API
- Story 6.5: Talk to the coach in the result thread
- Story 6.6: See what the answer rests on and get suggested questions

## Requirements & Constraints

- Chat only on results (verified fault or "No verified fault found"), never on a rejection, never before the result exists.
- Answers mention only content and numbers in that analysis, cite every measurement number with `[E<n>]`, never raise or lower a band, never call a possible fault or the observation "verified" and never prescribe a drill for them, are at most 80 words, avoid the jargon blocklist, and always carry a non-empty `based_on` so a "Based on:" note can render.
- Refusals are one sentence plus one next step: not measured, other swings, pain (medical notice only: "Generic guidance, not medical advice — see a physiotherapist if you feel pain."), competitive round, off topic; drill for observation/possible fault → "I have no drill I can stand behind. A coach can check it in person."
- Data minimisation: the model receives only `CoachFacts` (projection of `AnalysisResult`), prior chat turns (role + text) and the question. Never email, user ID, clip ID, filename, path, key-frame URL or image bytes. Tests must prove this.
- Cost: zero in mock mode; real use has a known small cost, logged per call. OQ2 is decided: `google/gemini-2.5-flash-lite` via OpenRouter (USD 0.10 in / 0.40 out per M tokens; tools + structured output; reasoning never requested), set as `OPENROUTER_MODEL` in `.env.example`; a blank key still means mock mode with no start-up error. The decision record next to the spine holds candidates, price table and measured costs: per analysis median ~USD 0.00021 (NOK 0.0022, ~1 s); per chat question median ~USD 0.000091 (NOK 0.00096, ~0.7 s per call); no timeouts. The record's price table and `MODEL_PRICES_USD_PER_MTOK` in `coach/llm.py` change together; a model not in the table logs `cost_usd=null`. `cost_usd` prefers OpenRouter's reported cost, else tokens × list price.
- Real-model chat runs at temperature 0 so the chat check is repeatable. Known gap: in the real-model SM-13 run 60/63 questions passed first time; the same 3 failed the retry too and got the fixed fallback refusal. Never loosen the check to hide this.
- Key safety: `OPENROUTER_API_KEY` in `.env` must never be read, printed, logged, copied or committed. `.env` may only be appended to. All automated tests run in mock mode; real-model checks (`pytest -m llm`) run only if a key is set, otherwise they are recorded as "pending: needs OPENROUTER_API_KEY" in `manual-checks.md` and do not block.
- Logging: one structured stdout line per LLM call (`event=llm_call`, `analysis_id`, `kind`, `adapter`, `model`, `input_tokens`, `output_tokens`, `cost_usd`, `cost_nok = cost_usd × AI_USD_NOK`); mock calls log zero. Chat request logs (`event=chat_answer`) carry `analysis_id`, `kind`, `refusal_class`, `source`, attempt count. Never log prompt, question or answer text, email or paths (prove with `caplog`).
- SM-13 fixed question set (on-topic, not measured, other swings, pain, off topic, competition, observation drill) must pass in mock mode against three fixtures (verified early extension high; no verified fault with sway observation; verified fault medium with one possible fault).
- All `[ASSUMPTION]` tags in the story ACs are accepted as decisions; copy in the ACs is approved as written. Manual checks never block (record under Manual checks pending).
- User-facing stories (6.4–6.6) need a playwright-cli browser check against the running app with `LLM_MODE=mock`, screenshots under `implementation-artifacts/screenshots/<story-key>/`.

## Technical Decisions

- **One LLM gateway:** only the `coach` slice calls the model, through `CoachLLM` (`explain(facts)` from Epic 4; `answer(facts, history, question) -> {kind: answer|refusal, refusal_class: not_measured|other_swings|pain|competition|off_topic|null, text, based_on}`). OpenRouter adapter (`pydantic-ai-slim[openrouter]`, model `OPENROUTER_MODEL`) is built only when the key is set; mock mode when `LLM_MODE=mock` or key empty, never an error on a missing key. Mock adapter has no network access and builds answers from `CoachFacts` + `rules.yaml` mock texts (keyword classification order: pain, competition, other_swings, not_measured, then on-topic if analysis vocabulary, else off_topic).
- **One grounding check:** `grounding_check(output, facts, kind="chat")` in `coach/grounding.py`. Citation syntax is only `[E<n>]`, one regex mirrored in `frontend/src/shared/evidence/citations.ts`, both tested against a shared fixture. Every mock answer, refusal and fallback in `rules.yaml` is run through the check in a test.
- **Answer policy** (`chat/service.py` `ask`): fail check → retry once → fixed `rules.yaml` refusal (`source: refusal`, `refusal_class: null`, `based_on` = rule table). Passing `pain` answer text is replaced by the medical notice. Transport error or timeout (`LLM_TIMEOUT_SECONDS=20`) → `LlmUnavailable`, nothing stored; Mock never raises it.
- **Chat off three ways:** cut `FEATURE_CHAT=false` → endpoints `404 feature_disabled`, UI hides; wrong status → `409 chat_not_available`; model down → `503 llm_unavailable`, nothing stored. Also `409 result_outdated` for old `schema_version`, `422 question_invalid` (empty/whitespace or >500 chars). Codes live in the one list in `app/core/errors.py`; error envelope `{"error": {"code", "message"}}`. `GET /api/config` `chat_enabled` = `FEATURE_CHAT`.
- **Endpoints:** `GET /api/analyses/{id}/chat` → `{messages}` oldest first; `POST` with `{question}` → 201 `{question, answer}`; both later include `suggested_prompts`. Stored in one short transaction after the answer returns (no transaction held during the model call). CSRF header `X-Requested-With: aicoach` on POST; signed out → 401; others' analyses → 404.
- **Data model:** `chat_messages` owned by `coach` (one Alembic migration): `id` UUID, `user_id` → users and `analysis_id` → analyses both `ON DELETE CASCADE`, `role`, `text`, `kind`, `refusal_class`, `source` (llm|mock|refusal|null), `based_on` as `JSON().with_variant(JSONB, "postgresql")`, `created_at` UTC, index (`analysis_id`, `created_at`). Repo functions all take `user_id`. Cascade/migration tests on Postgres (`pytest -m pg`); API tests on SQLite with `PRAGMA foreign_keys=ON`.
- **`ChatMessage.based_on`:** `[{type: evidence|fact, id|null, key|null, label}]`, with `label` resolved server-side from the `AnalysisResult` snapshot; the frontend derives no labels.
- **Slice boundaries:** backend `app/modules/coach/chat/` (+ coach `llm.py`, `grounding.py`, `facts.py`); coach reads analyses only via `swings.service` public functions; swings never imports coach (import-linter). Frontend `src/modules/chat/`, composed into the result view's chat slot by the route layer `src/app/swing/[analysisId]/`; `src/modules/result/` must not import `chat` (ESLint boundaries). Uses `shared/{conversation,evidence,ui,api}`.
- **Copy and limits** (mock answers, refusal texts, fallback refusal, medical notice, 80-word limit, jargon blocklist, keyword lists, suggested prompts per result type) live in `config/rules.yaml` `coach` section; extend the engine's rules schema if new keys are needed. No coaching copy in components.
- OpenAPI regenerated (`uv run python -m app.export_openapi`, `npm run gen:api`) with typed models (no `dict`/`Any`); stale-OpenAPI test must pass.

## UX & Interaction Patterns

- Composer: card pill, ink border, placeholder "Ask about this result…", clay send circle; Enter sends, Shift+Enter newline, empty input not sendable; disabled with coach typing indicator (mark + three dots, no text) while awaiting. Disabled state before result: "You can ask the coach once the result is ready." (enables via polling without reload). No composer on rejection.
- Grounding note (lock icon, always visible, not dismissible): "Answers are based only on this analysis — no new faults, numbers or drills." (<768px: "Answers are based only on this analysis.").
- Coach answer arrives whole (no streaming), coach message style (mark, italic "Coach", time, Newsreader body), polite live region; `[E<n>]` rendered as raised teal `[n]` citations with accessible names.
- "Based on:" footnote in mono teal: evidence as citation links + facts by server label; refusals list what was checked.
- Suggested prompts: up to three card pills on ≥768px (wrap to two rows), one full-width below 768px; tap sends like the composer; replaced after each answer; hidden when disabled, cut, or list empty.
- Latest answer's cited pins lit in Evidence panel/drawer/tray until the next answer (also on reopen); activating a citation highlights and scrolls to the item, opening drawer/tray on narrow widths; no pulse or scroll animation under reduced motion.
- States: history loads behind dashed placeholders (no spinner), failure "Couldn't load this. Try again."; 503 → player message removed, composer disabled "The coach can't answer questions right now. Your result is complete."; network lost → message removed, question kept, inline line "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." + "Try again" (never modal/banner). Cut (or mid-session `feature_disabled`) hides composer, prompts, grounding note, "Ask the coach" jump chip and "Ask the coach about this" link, and no chat request is made.
- "Ask the coach" chip and the no-fault "Ask the coach about this" link focus the composer.

## Cross-Story Dependencies

- 6.1 → 6.2 → 6.3 → 6.4 → 6.5 → 6.6 in order. The model choice (6.1) and measured chat cost (6.3) are already in the decision record; later stories build on the existing `CoachLLM.answer`, `grounding_check(kind="chat")` and `ask()` policy.
- Builds on Epic 4: `CoachLLM` gateway with mock default, `grounding_check`, `CoachFacts`, SM-7 fixtures, citation regex/shared fixture, result view with chat slot, disabled composer placeholder and jump chips (Epic 6 replaces the placeholder for the cut case and enables chip/link).
- Builds on Epic 5: analysis/clip/account delete endpoints, which must cascade `chat_messages` ("delete clip, keep analysis" keeps the chat).
- Builds on Epic 2/3: `AnalysisResult` (evidence IDs, `main_finding`, `schema_version`), `rules.yaml` + loader, `shared/conversation` and `shared/evidence` components, status polling.
- Branch `epic-6`, created from the tip of `epic-5`; never push to `main` or merge.
