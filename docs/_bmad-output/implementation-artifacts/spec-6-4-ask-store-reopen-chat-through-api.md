---
title: 'Story 6.4: Ask, store and reopen the chat through the API'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_revision: '45ca3368bc714dc5ddf485f36894af36f7eca8ce'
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

**Problem:** The chat answer policy (`coach/chat/service.ask`, Story 6.3) exists, but there is no table, no endpoint and no storage: a player cannot post a question about a result, and nothing reappears when the result is reopened or disappears when it is deleted.

**Approach:** Add the `chat_messages` table (coach-owned model, migration `0003`), a coach repo whose functions all take `user_id`, a public read function in `swings.service`, and `GET`/`POST /api/analyses/{id}/chat` in `coach/chat/routes.py` that load the result through `swings.service`, run `ask()` with no transaction open, then store the question and answer in one short transaction and return them as `ChatMessage`s with server-resolved `based_on` labels. Add the four error codes, regenerate OpenAPI, and prove every case with API tests (SQLite) and cascade/migration tests (`pytest -m pg`).

## Boundaries & Constraints

**Always:** coach reads analyses only through `app.modules.swings.service` public functions with the caller's `user_id` (import-linter stays 5 kept; swings never imports coach); every coach repo function takes a keyword-only `user_id`; the model call (`ask`) runs with no open DB transaction (end the read transaction before it); both rows are inserted and committed together after `ask` returns; `timeout_seconds=settings.LLM_TIMEOUT_SECONDS`; `analysis_id` passed to `ask` only for log lines; history = stored messages as `ChatTurn(role, text)` oldest first; error bodies use the one envelope and codes from `ErrorCode`; logs carry IDs and the `ask` fields only, never question/answer text, email or paths; automated tests run in mock mode or with a fake `CoachLLM` via a FastAPI dependency override; OpenAPI regenerated with typed models.

**Never:** a frontend component or route (6.5/6.6); `suggested_prompts` (6.6); changing `ask`, `grounding_check`, mock answers or `rules.yaml` copy; a second migration; reading or printing `OPENROUTER_API_KEY` (D3); editing `docs/prd/` or UX docs; writing to `EVAL_DATA_DIR`; deleting Docker volumes/containers (`docker compose stop` only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Ask (mock) | own `result`, `{question}`, CSRF header, `FEATURE_CHAT=true` | 201 `{question, answer}`; answer `source: mock`, one of the fixed mock texts; 2 rows stored | none |
| Reopen | GET after asks | 200 `{messages}` oldest first (player, coach, player, coach…) | none |
| New result | GET, no asks | 200 `{messages: []}` | none |
| Not theirs / unknown | other player's or random ID | — | 404 `not_found`, GET and POST, nothing stored |
| Wrong status | `queued`/`running`/`failed`/`rejection` | — | 409 `chat_not_available`, GET and POST, nothing stored |
| Outdated | stored result with old `schema_version` | — | 409 `result_outdated`, GET and POST |
| Model down | fake `CoachLLM` raising `CoachLLMError("unavailable")` | — | 503 `llm_unavailable`, 0 rows stored |
| Cut | `FEATURE_CHAT=false`, any ID | — | 404 `feature_disabled`, GET and POST, nothing stored |
| Bad question | `""`, whitespace only, 501 chars | — | 422 `question_invalid` envelope, nothing stored |
| Edge length | exactly 500 chars | 201 | none |
| CSRF / signed out | POST without header; no cookie | — | 403 `csrf_header_missing`; 401 `not_authenticated` |
| Deleted mid-call | analysis deleted while `ask` runs | — | insert fails on the FK → rollback → 404 `not_found`, no rows |

</intent-contract>

## Code Map

- `backend/app/modules/coach/chat/service.py` -- `ask(llm, rules, facts, history, question, *, analysis_id, timeout_seconds) -> ChatReply` (`kind`, `refusal_class`, `text`, `based_on`, `source`, `attempts`), `LlmUnavailable`; already logs `event=chat_answer analysis_id kind refusal_class source attempts outcome`. Read-only: the endpoint logic goes in a new module.
- `backend/app/modules/coach/llm.py:578` -- `get_coach_llm(settings, rules)` (Mock when mock mode).
- `backend/app/modules/coach/facts.py` -- `build_coach_facts(result, rules)`, `ChatTurn(role, text)`.
- `backend/app/modules/coach/grounding.py` -- `BasedOnEvidence(type, id)`, `BasedOnFact(type, key)`, `FACT_KEYS` = drill, mobility, observation, rule_table, explanation.
- `backend/app/modules/coach/explanation/service.py` -- pattern for a coach module that uses `swings.service`.
- `backend/app/modules/swings/service.py` -- public interface for other slices; add the read function here (uses `swings.repo.get_analysis_with_clip`, `SCHEMA_VERSION`, `AnalysisResult`). Do not import `swings.analysis.service` (it imports `swings.service`).
- `backend/app/modules/swings/analysis/service.py:42` -- `_result`: the `409 result_outdated` rule to mirror.
- `backend/app/modules/swings/analysis/routes.py` -- route/`error_responses`/`operation_id` pattern; `CurrentUser`, `get_session`.
- `backend/app/modules/swings/models.py` -- `Base`, `JSONType`, `UtcDateTime`, `_in` check-constraint pattern, FK naming `fk_<table>_<col>_<ref>`.
- `backend/app/modules/swings/repo.py:188` -- `delete_analysis_row` (cascade comment already mentions chat rows).
- `backend/app/migrations/versions/0002_create_clips_analyses.py` -- migration pattern (`JSON_TYPE`, named constraints); `env.py` imports each slice's models.
- `backend/app/core/errors.py` -- `ErrorCode`, `MESSAGES`, `ERROR_RESPONSES` (409/422/503 descriptions list codes).
- `backend/app/core/settings.py:57` -- `FEATURE_CHAT`, `LLM_TIMEOUT_SECONDS`; `get_settings()` (cache cleared in tests).
- `backend/app/core/rules.py` -- `get_rule_table()`.
- `backend/app/main.py` -- `create_app` includes routers.
- `backend/tests/conftest.py` -- `player_client`, `client`, `api_app`, `pg_client`, `CSRF`.
- `backend/tests/test_library_list.py` -- `_add(user_id, status=, result=, clip=)`, `_user_id`, `_fault`, `_no_fault`, `_rejection` (rows written straight to the DB).
- `backend/tests/swings_stub_engine.py` -- `fault_result`, `fault_with_observation_result`, `no_fault_result`.
- `backend/tests/test_db.py:25` -- head is `"0002"` (becomes `"0003"`); `test_migration_creates_clips_and_analyses` pattern for inspecting columns.
- `backend/tests/test_pg.py` -- `test_migrations_upgrade_downgrade_upgrade`, `_signed_up_user_id`, `_upload`, delete-account test pattern.
- `backend/tests/test_architecture.py:236` -- per-repo `user_id` test pattern; `:104` asserts "5 kept".
- `backend/tests/test_config.py:60` -- `chat_enabled == FEATURE_CHAT` already covered (both values).
- `backend/tests/test_openapi.py` -- stale check and per-route contract tests.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- generated (`uv run python -m app.export_openapi`; `npm run gen:api`).

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- add `CHAT_NOT_AVAILABLE`, `LLM_UNAVAILABLE`, `FEATURE_DISABLED`, `QUESTION_INVALID` with messages ("You can ask the coach once the result is ready.", "The coach can't answer questions right now. Your result is complete.", "This feature is turned off.", "Ask a question of 1 to 500 characters."); list them in the 404/409/422/503 `ERROR_RESPONSES` descriptions.
- `backend/app/modules/coach/models.py` (new) -- `ChatMessage` table `chat_messages`: `id` UUID pk; `user_id` FK users CASCADE; `analysis_id` FK analyses CASCADE; `role` (check player|coach); `text` Text; `kind` nullable (check answer|refusal); `refusal_class` nullable (check the five classes); `source` nullable (check llm|mock|refusal); `based_on` `JSONType` not null (stored `[{type, id|key}]` as `ask` returns it, `[]` for the player row); `created_at` `UtcDateTime`; index `ix_chat_messages_analysis_id_created_at`.
- `backend/app/migrations/versions/0003_create_chat_messages.py` (new) + `env.py` import of coach models -- one migration, `down_revision "0002"`, downgrade drops index and table.
- `backend/app/modules/coach/repo.py` (new) -- `list_messages(session, *, user_id, analysis_id)` ordered by `created_at`, then `role` descending as tie-break (`player` before `coach`); the coach row's `created_at` = the player row's + 1 µs; `add_exchange(session, *, user_id, analysis_id, question, reply) -> (player_row, coach_row)` (flush only; caller commits).
- `backend/app/modules/swings/service.py` -- add `AnalysisForChat` (frozen dataclass or pydantic: `status: str`, `result: AnalysisResult | None`) and `async load_analysis_for_chat(session, *, user_id, analysis_id) -> AnalysisForChat | None` (None when not theirs; `result` validated only when status is `result`; raises `ApiError 409 result_outdated` for another `schema_version`). Add to `__all__` and the docstring.
- `backend/app/modules/coach/chat/schemas.py` (new) -- `ChatQuestionIn {question: str}` (no length constraint in pydantic; checked in the service for the custom code); `BasedOnItem {type: Literal["evidence","fact"], id: str|None, key: str|None, label: str}`; `ChatMessageOut {id, role, text, kind, refusal_class, source, based_on: list[BasedOnItem], created_at}`; `ChatExchangeOut {question, answer}`; `ChatHistoryOut {messages}`. All `extra="forbid"`, Literal types (no `dict`/`Any`).
- `backend/app/modules/coach/chat/api.py` (new) -- `get_chat_llm()` dependency (`get_coach_llm(get_settings(), get_rule_table())`); `labels`: `resolve_based_on(items, result)` (evidence → that item's `label` with the first letter lowercased, e.g. "impact frame", unknown id → the id; fact `drill`/`mobility` → the first verified fault's drill/mobility `name`, else "drill"/"mobility exercise"; `observation` → "unverified observation (confidence: low)"; `rule_table` → "rule table"; `explanation` → "explanation"); `get_history` and `post_question` service functions: flag check → `load_analysis_for_chat` (404/409 outdated) → status != `result` → 409 `chat_not_available` → (POST) question `strip()` empty or `len(question) > 500` → 422 `question_invalid` → read history → `await session.commit()` (closes the read transaction) → `ask(...)` (`LlmUnavailable` → 503, nothing stored) → `add_exchange` + commit (`IntegrityError` → rollback → 404) → `ChatExchangeOut`. Store the question exactly as sent. Log `event=chat_stored analysis_id=… messages=2` (IDs only).
- `backend/app/modules/coach/chat/routes.py` (new) + `backend/app/main.py` -- `GET /api/analyses/{analysis_id}/chat` (`operation_id="get_chat"`, 200 `ChatHistoryOut`, responses 401/404/409/422/500) and `POST` (`operation_id="ask_coach"`, `status_code=201`, `ChatExchangeOut`, responses 401/403/404/409/422/500/503); include the router.
- `backend/tests/test_chat_api.py` (new) -- every I/O-matrix row on SQLite through `player_client` (rows via `_add`); mock answer text is one of the mock texts (compare with `MockCoachLLM(...).answer` on the same facts); `based_on` labels resolved (fault fixture: evidence label lowercased; observation fixture: "unverified observation (confidence: low)"; rule table); 503 via `api_app.dependency_overrides[get_chat_llm]` fake that raises `CoachLLMError("unavailable")`, 0 rows; deleted-mid-call via a fake whose `answer` deletes the analysis first; history passed to the second ask holds the first exchange (recording fake); `caplog`: a unique question string appears in no log record and an `event=chat_answer` line with `analysis_id`, `kind`, `refusal_class`, `source`, `attempts` exists; `FEATURE_CHAT=false` → `/api/config` `chat_enabled` false, result GET and delete still work.
- `backend/tests/test_db.py` -- head `"0003"`; migration creates `chat_messages` with the columns, FKs (ondelete CASCADE) and index.
- `backend/tests/test_pg.py` -- chat rows cascade with analysis delete, clip delete with its analysis, and account delete; "delete clip, keep analysis" keeps them (rows seeded via the API or the repo); the up/down/up test covers `0003`.
- `backend/tests/test_architecture.py` -- every coach repo function takes a keyword-only `user_id`.
- `backend/tests/test_openapi.py` -- both chat operations in the contract with named schemas and the error envelope.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.

**Acceptance Criteria:**
- Given the migrations at head, when `0003` runs, then `chat_messages` exists as specified and `pytest -m pg` up/down/up and the single-head test pass.
- Given a stored chat (`pytest -m pg`), when the analysis, the clip with its analysis, or the account is deleted, then its chat rows are gone; "delete clip, keep analysis" keeps them.
- Given the chat service, then it reads analyses only via `swings.service` and `uv run lint-imports` keeps 5 contracts.
- Given the endpoints, when OpenAPI is exported and `npm run gen:api` runs, then both coach operations are typed and `test_openapi_is_fresh` passes.
- Given `FEATURE_CHAT=false`, when results, deletes and other P1 endpoints are used, then they work unchanged and only the chat endpoints answer `404 feature_disabled`.

## Spec Change Log

## Review Triage Log

### 2026-12-07 — Review pass
- verdicts: 35 findings — high 1, medium 2, low 20, false 12, maybe-false 0
- findings:
  - `[false]` `[reject]` blind: chat 404s on an analysis whose clip was deleted — `repo.get_analysis_with_clip` uses `outerjoin(Clip, …)` and returns `(analysis, None)` without a clip; the clip is not read into the result (`_` discarded).
  - `[low]` `[patch]` blind: import order in `swings/service.py` (`swings.models` before `swings.analysis.*`) — moved after `swings.library.service`.
  - `[low]` `[reject]` blind: a NUL byte in the question gives a Postgres `DataError` → 500 after the model call — real on Postgres, but not met in everyday use (the UI sends typed text) and the fix adds a guard beyond the AC's validation rules.
  - `[low]` `[reject]` blind: no cap on chat length/rate, full history sent each time — real cost growth only for very long chats on one swing; a cap is new behaviour the AC does not set (6.5 sends one question at a time).
  - `[low]` `[reject]` blind: no cross-column CHECK tying reply fields to `role` — rows are written only by `add_exchange` from a typed `ChatReply`; extra constraints add complexity for no reachable state.
  - `[low]` `[reject]` blind: no index on `chat_messages.user_id` (cascade scan from `users`) — at the 50-clip scale the scan is trivial; the AC names only the (`analysis_id`, `created_at`) index.
  - `[medium]` `[patch]` blind: no CHECK-rejection test and value lists duplicated by hand — grouped with the verification-gap row; same patch.
  - `[false]` `[reject]` blind: the POST builds the LLM adapter before the flag check and could 500 — `get_coach_llm` never raises (Mock, or an OpenRouter adapter that refuses calls when the key or model is missing).
  - `[low]` `[reject]` blind: "1 to 500" written in `MESSAGES` and `MAX_QUESTION_CHARS` — `app.core` may not import the coach slice (contract); a two-place constant is a cosmetic risk.
  - `[low]` `[reject]` blind: a missing/non-string `question` is `validation_error`, no `maxLength` in OpenAPI — the AC names only empty, whitespace-only and over-500 questions for `question_invalid`; a malformed body is the generic validation case.
  - `[low]` `[reject]` blind: endpoint timeout path untested — the timeout → `LlmUnavailable` mapping is `ask`'s (Story 6.3, tested there); the endpoint maps any `LlmUnavailable` to 503, tested with the fake.
  - `[low]` `[reject]` blind: two quick POSTs both read the same history — real but rare (double submit); 6.5's composer is disabled while awaiting, and locking would add a row lock for little gain.
  - `[false]` `[reject]` blind: `resolve_based_on` treats unknown types as facts and labels "None" — stored `based_on` is only written by `add_exchange` from validated `BasedOnEvidence`/`BasedOnFact`, so neither state is reachable.
  - `[low]` `[reject]` blind: pg cascade test seeds chat on a `failed` analysis — the cascade is a foreign-key rule independent of status; the SQLite API test covers ask → delete on a `result`.
  - `[low]` `[reject]` edge: `build_coach_facts` ValueError for a `result` without `main_finding` → 500 — the worker stores `cannot_analyse` as `rejection`, so a `result` always has a finding; not reached in use.
  - `[low]` `[reject]` edge: current-schema result failing `AnalysisResult` validation → 500 — same as the existing `GET /api/analyses/{id}` read model; only a corrupted row reaches it.
  - `[low]` `[reject]` edge: NUL byte → DataError — same as the blind row.
  - `[low]` `[reject]` edge: two concurrent POSTs in one microsecond interleave order — same root cause as the concurrent-POST row; rare.
  - `[low]` `[reject]` edge: concurrent asks miss each other's exchange — same as the concurrent-POST row.
  - `[low]` `[reject]` edge: no request-body size limit on the chat route — pre-existing for every JSON route (no app-wide limit); not this story's surface.
  - `[false]` `[reject]` edge: malformed stored `based_on` item — same refutation as the blind row.
  - `[medium]` `[patch]` verification-gap: chat CHECK constraints tested only for some values; a mismatch would show as a misleading 404 — added `test_chat_messages_store_every_reply_value_and_refuse_unknown_ones` in `tests/test_db.py` (stores every `ChatRefusalClass` and `ChatSource` value through `add_exchange`, refuses `bogus` in each checked column).
  - `[high]` `[patch]` verification-gap: the new chat routes break `tests/test_isolation.py` (2 failures in the full suite) and get no cross-player/no-session isolation run — `Case` now carries an optional JSON body; `GET` and `POST /api/analyses/{analysis_id}/chat` added to `CASES` (POST with `{"question": …}`); the isolation file passes.
  - `[false]` `[reject]` intent a: generated `openapi.json`/`schema.d.ts` absent from the diff — they are modified in the tree and were left out of the review diff only for size; `test_openapi_is_fresh` passes.
  - `[false]` `[reject]` intent b: result view / composer placeholder not exercised — the D12 browser check confirmed the result page unchanged with the disabled composer (screenshot).
  - `[low]` `[reject]` intent c: pg cascade seeded via the repo on a `failed` analysis — the cascade is a database rule; the API path ask → delete is covered on SQLite.
  - `[low]` `[reject]` intent d: API tests insert analyses directly — established pattern since Story 5.2; the browser check ran the real upload → worker → result → chat flow.
  - `[low]` `[reject]` intent e: "no transaction held" not tested directly — the explicit `commit()` before `ask` is in the code and the deleted-mid-call test proves the later insert runs in a fresh transaction.
  - `[false]` `[reject]` intent f: mock answer not checked against a fixed list — `MockCoachLLM` is the fixed sample-answer set (Story 6.2); equality with its output for the same facts and question is that check.
  - `[low]` `[reject]` intent g: transport/timeout not exercised through the endpoint — covered by the 6.3 `ask` tests; the endpoint test uses the AC's "fake CoachLLM for the 503 case".
  - `[false]` `[reject]` intent h: the log line comes from 6.3 code — the AC asks that the chat request's log line holds the fields; the caplog test asserts it on the endpoint.
  - `[false]` `[reject]` intent i: `/api/config` both values not newly tested — `test_config.py::test_config_chat_enabled_equals_feature_chat` covers both values and passes.
  - `[false]` `[reject]` intent j: import-linter not shown — `uv run lint-imports` run in verification: 5 kept.
  - `[false]` `[reject]` intent k: request logic in `chat/api.py`, not `chat/service.py` — `service.py` already holds 6.3's `ask`; the spec places the endpoint logic in `api.py` inside the same slice.
  - `[false]` `[reject]` intent l: interpretive choices (GET 409, outdated-before-status, character count, generic validation for missing field) — recorded in the spec's Design Notes as decisions; no bad outcome.

## Design Notes

- **Check order** (each failure stores nothing): auth (401) / CSRF (403) → `FEATURE_CHAT` (404 `feature_disabled`) → ownership (404 `not_found`) → schema version (409 `result_outdated`, only when a result is stored) → status (409 `chat_not_available`) → question (422 `question_invalid`, POST only). The same status/schema rules apply to GET so the 6.5 UI gets one answer per state.
- **No transaction during the model call.** SQLAlchemy opens a transaction on the first read; `session.commit()` after the reads ends it. An analysis deleted meanwhile makes the insert fail on the FK (SQLite with `PRAGMA foreign_keys=ON`, Postgres) → rollback → `404 not_found`.
- **Stored `based_on`** keeps the `ask` shape (`{type, id}` / `{type, key}`); labels are resolved on every read from the result snapshot, so the stored data never duplicates copy. Label rules in the `api.py` task; first letter lowercased because labels run inside a footnote ("Based on: [2] impact frame · rule table").
- **Ordering.** Both rows of one exchange share one commit; the coach row gets `created_at` one microsecond after the player row so `ORDER BY created_at, …` is stable on both databases.
- **Browser check (D12).** No UI yet (6.5), but the flow runs through the API, so the check is in a real browser against the running app in mock mode: sign up, send a tuning clip, wait for the result, then from the page run `fetch` POST/GET on the chat endpoints and open `/api/analyses/{id}/chat` in the tab; confirm the result page is unchanged (existing disabled composer placeholder).

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_chat_api.py tests/test_db.py tests/test_architecture.py tests/test_openapi.py tests/test_config.py tests/coach -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- `cd backend; uv run lint-imports` -- expected: 5 kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q --basetemp=D:/tmp-aicoach/pytest-pg` -- expected: pass.
- `cd backend; uv run python -m app.export_openapi`; `cd frontend; npm run gen:api; npx tsc --noEmit; npm test` -- expected: clean.
- Full backend suite in the background (`uv run pytest -q --basetemp=D:/tmp-aicoach/pytest-full`, ~15 min) -- expected: no failures.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match.

**Browser check (D12, story key `6-4-ask-store-reopen-chat-through-api`):**
- Start: `docker compose up -d db`; backend `uv run uvicorn app.main:app --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev` (port 3000); wait for `/api/health` 200 and the page.
- `playwright-cli -s=6-4` at 1344×900: sign up `d12-6-4-…@example.com`; send a tuning clip (read only from `EVAL_DATA_DIR`) on the New swing page; wait for the result at `/swing/{id}`; GET `/api/analyses/{id}/chat` in the tab → `{"messages":[]}`; from the page `fetch` POST with `X-Requested-With: aicoach` an on-topic question and a pain question → 201 each, `source: mock`; reload `/api/analyses/{id}/chat` → 4 messages oldest first with `based_on` labels (screenshot); POST without the header → 403; `/swing/{id}` still shows the result and the existing composer placeholder (screenshot). Console: no app errors.
- Clean up: `playwright-cli -s=6-4 close`; stop uvicorn and `next dev`; `docker compose stop`; reset dev clips the startup catch-up marked `failed` to `pending`; delete `D:/tmp-aicoach`.

**Browser check result (2026-12-07):** run through Caddy on 8080 (`docker compose up -d db proxy`, uvicorn `--host 0.0.0.0`), as earlier stories did. Tuning clip `early-extension/IMG_3359.MOV` → `result`; GET chat → `{"messages":[]}`; POST on-topic and pain question → 201 each, `source: mock`; reload → 4 messages oldest first, `based_on` labels "hip movement toward the ball", "Wall drill", "rule table" ([chat-reopen-api.png](screenshots/6-4-ask-store-reopen-chat-through-api/chat-reopen-api.png)); POST without header → 403 `csrf_header_missing`; `/swing/{id}` unchanged with the disabled composer "You can ask the coach once the result is ready." ([result-page-unchanged.png](screenshots/6-4-ask-store-reopen-chat-through-api/result-page-unchanged.png)); console 0 errors. Cleanup done (28 dev clips reset `failed` → `pending`).

**Verification result after review patches (2026-12-07):**
- Full backend suite (before the review patches): 1789 passed, 52 skipped, 2 failed (`test_isolation.py` coverage tests: the new chat routes were not in `CASES`), 20 min 18 s. Patched (see the triage log).
- After the patches: `uv run pytest tests/test_isolation.py tests/test_db.py tests/test_chat_api.py tests/test_openapi.py tests/test_architecture.py tests/test_config.py tests/test_analysis_read.py -q`: 125 passed. `uv run lint-imports`: 5 kept, 0 broken.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` (Compose Postgres): 23 passed (migration up/down/up with `0003`, four chat-cascade cases).
- `npm run gen:api` (no change to the committed output), `npx tsc --noEmit` clean, `npm test`: ESLint clean, 66 files / 1229 tests pass.
- `git grep -E "sk-or-v1-[0-9a-f]{64}"`: no match.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** A player can now ask about a finished result and get the stored chat back. Migration `0003` adds `chat_messages` (coach-owned; `user_id` and `analysis_id` both `ON DELETE CASCADE`; CHECKs on `role`, `kind`, `refusal_class`, `source`; `based_on` JSON/JSONB; index on (`analysis_id`, `created_at`)). `GET /api/analyses/{id}/chat` returns `{messages}` oldest first; `POST` with `{question}` runs the Story 6.3 `ask()` with no transaction open, then stores the question and the reply in one commit and answers 201 `{question, answer}`. `based_on` items carry a server-resolved `label` (evidence label with a lowercased first letter, the verified fault's drill/mobility name, "unverified observation (confidence: low)", "rule table", "explanation"). Errors: `404 feature_disabled` (cut), `404 not_found` (not theirs/unknown, or deleted during the answer), `409 result_outdated`, `409 chat_not_available` (not a `result`), `422 question_invalid` (empty, whitespace-only, over 500 characters), `503 llm_unavailable` (nothing stored). The coach reads analyses only through the new `swings.service.load_analysis_for_chat`. Deleting the analysis, the clip with its analysis, or the account removes the chat; "delete clip, keep analysis" keeps it.

**Files changed**
- `backend/app/core/errors.py` -- four codes, messages, response descriptions.
- `backend/app/modules/coach/models.py`, `backend/app/modules/coach/repo.py` (new) -- `ChatMessage`; `list_messages`, `add_exchange` (keyword-only `user_id`).
- `backend/app/migrations/versions/0003_create_chat_messages.py` (new), `backend/app/migrations/env.py` -- the one migration.
- `backend/app/modules/coach/chat/{api.py,routes.py,schemas.py}` (new), `backend/app/main.py` -- the endpoints, checks, storage, label resolution.
- `backend/app/modules/swings/service.py` -- `AnalysisForChat`, `load_analysis_for_chat`.
- `backend/tests/test_chat_api.py` (new), `test_db.py`, `test_pg.py`, `test_architecture.py`, `test_openapi.py`, `test_isolation.py` -- API, migration, CHECK, cascade, repo-signature, contract and isolation tests.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `docs/_bmad-output/implementation-artifacts/screenshots/6-4-ask-store-reopen-chat-through-api/` -- D12 evidence; `manual-checks.md` -- one 6.4 line.

**Review findings.** 35 findings (high 1, medium 2, low 20, false 12). Patched: the isolation coverage gap that failed two suite tests (high), the missing CHECK-value test (medium, two rows), the import order (low). Deferred: none. Rejected: 31, each with its reason in the Review Triage Log (NUL byte on Postgres, no chat cap, concurrent double-submit, no `user_id` index, body size limit, and the false claims).

**Follow-up review recommended:** true (patched: 1 high, 1 medium entry, 1 low). Named risk: the isolation fix only adds test cases; a follow-up pass should confirm the chat routes' 404 for another player's `clip_deleted`/`rejection`/`failed` analyses stays indistinguishable from an unknown ID now that `chat_not_available` and `result_outdated` exist (the ownership check runs first, which the new isolation cases assert).

**Verification.** See "Verification result after review patches" and the browser check result above. D12 browser check: passed (mock mode, 2 screenshots).

**Manual checks pending** (in `manual-checks.md`): remove the D12 test account `d12-6-4-*@example.com`.

**Residual risks:** two quick POSTs on one analysis can both run without each other's exchange in the history (6.5 disables the composer while waiting); a NUL character in a question gives a 500 on Postgres after the model call; the chat history sent to the model has no cap. The implementation subagent stopped after starting the full suite; the parent finished review, patches and verification.
