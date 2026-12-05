# Epic 4 Context: Read the full result with its evidence and the coach's explanation

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A signed-in player opens a finished analysis at `/swing/[analysisId]` and reads the full result thread: verdict with confidence band, one feel cue per verified fault, the fault chain, one drill and one mobility exercise (with medical notice), "Also checked", at most one unverified observation, or an honest "No verified fault found". Key frames with SVG overlays, the measurement card with its threshold ruler and the Evidence panel/drawer/tray back every number, and every pin or `[E<n>]` citation leads to its evidence. The explanation is written through one language-model gateway (`CoachLLM`: OpenRouter, Mock, or template fallback) and checked by one grounding check, so mock mode works end to end with no keys and a model outage never breaks a result.

## Stories

- Story 4.1: Check every coach text against the analysis
- Story 4.2: Reach the language model through one gateway, with mock mode by default
- Story 4.3: Write the grounded explanation and observation when the analysis finishes
- Story 4.4: See my key frames with my body lines drawn on them
- Story 4.5: Check each measurement against its rule in the Evidence panel
- Story 4.6: Follow any pin or citation to its evidence
- Story 4.7: Read the verdict, the feel cue and the full explanation
- Story 4.8: See why the fault happens and what to practise
- Story 4.9: See what else was checked, the unverified observation and the no-fault answer
- Story 4.10: Jump through a long result and see where the coach chat will go
- Story 4.11: Read my result on the phone at the range and on a narrow laptop

## Requirements & Constraints

- **Confidence bands everywhere:** every measurement and verified fault is shown with its band (three bars + "confidence: high|medium|low", never a percentage or colour alone). Bands are only displayed, never computed or raised in the UI; under 120 fps nothing is "high"; over the top at most "medium".
- **Outcomes:** only `verified` faults get verdict cards, chains, drills and mobility exercises. `possible` faults appear only in "Also checked" ("No drill."); sway is never listed as a fault. "Not found" rows show the deciding measurement's band.
- **No forced fit:** a no-fault result says "No verified fault found", lists checked faults (possible ones labelled), shows no chain/drill/mobility, and its explanation names no fault.
- **Observation:** at most one, labelled exactly "Unverified — confirm with a coach", always band low, never names a drill or mobility exercise, names only its own measurement and analysis numbers; in mock mode its text equals `template_text` unchanged.
- **Explanation:** plain language, ≤150 words (whitespace tokens, citations excluded), no jargon-blocklist terms, exactly one feel cue per verified fault, mentions only verified faults/causes/drills/mobility and numbers in the analysis. If the model is unavailable, times out or fails grounding, the template from `rules.yaml` is used and the analysis still ends as `result`, never `failed`.
- **Data minimisation:** the model receives only `CoachFacts` (projection of `AnalysisResult`) — never email, user/clip/analysis IDs, paths, filenames, URLs or images. A test checks field names against a committed allow-list.
- **Mock mode / cost:** runs end to end with no key; mock adapter is deterministic, makes no network calls and costs 0. Every LLM call logs one `llm_call` line (analysis_id, adapter, model, kind, tokens, cost_usd, cost_nok via `AI_USD_NOK`=10.5, duration, outcome) — never prompt/output text or email.
- **Medical notice:** every mobility exercise carries the undismissible notice, text from `rules.yaml`, never hard-coded.
- **Performance:** the explanation step is part of the NFR-1 timing in mock mode and must add no noticeable time.
- **Mobile:** works at 390px and 320px with no horizontal scroll; WCAG 2.2 AA (focus ring, 44px hit areas, tab order = reading order, 200% text, reduced motion).
- **SM-7:** fixed-input grounding suite (early extension high, a medium fault, two verified faults, no fault with/without observation), each with passing and failing outputs, runs with no network; `-m llm` runs the real adapter only when a key is set.

## Technical Decisions

- **Slices:** backend `app/modules/coach/` (`facts.py`, `grounding.py`, `llm.py`, `explanation/`) and `app/modules/swings/analysis/` (result and key-frame reads); frontend `src/modules/result/` and `src/shared/evidence/` (key frame SVG, measurement card + threshold ruler, citation, cite state). `coach` may import `swings`, never the reverse — coach registers its `CoachExplanationWriter` through the swings public registration function at startup, replacing Epic 3's template-only writer (import-linter enforced).
- **`AnalysisResult` is the only source:** labels, coaching copy, feel cues, drill/mobility text and every number's `display` are snapshotted from `rules.yaml` by the engine. The frontend formats no numbers and has no label maps or copy constants for coaching text (UI copy like band phrases comes from EXPERIENCE.md voice).
- **CoachFacts:** `build_coach_facts(result, rules)` → Pydantic `extra="forbid"`; takes only `AnalysisResult` and `RuleTable`.
- **Grounding:** one `grounding_check(output, facts, kind)` → `{passed, violations:[{code, detail}]}`; codes `disallowed_name`, `unknown_number`, `band_mismatch`, `word_limit`, `jargon`, `feel_cue_count`, `unknown_evidence_id`. Per-kind rule table (`explanation`, `observation`; `chat` raises `ValueError` until Epic 6). Allowed numbers = `display` values + numbers in drill/exercise text; evidence IDs don't count. Band word in the same sentence as a fault must match. On failure log only codes + analysis_id. Every template and mock text in `rules.yaml` is run through the check in a test.
- **Citations:** the only syntax is `[E<n>]`; one `CITATION_RE` in `coach/grounding.py` mirrored by `frontend/src/shared/evidence/citations.ts`, both tested against `tests/fixtures/citations.json`. Evidence IDs are stable `E1…En`, shown as `[n]`, never renumbered. `based_on` is structured: `{type: evidence, id}` | `{type: fact, key: drill|mobility|observation|rule_table|explanation}`.
- **CoachLLM:** `async explain(facts) -> ExplainOut {body, feel_cues[{fault_key,text}], observation_text|null, based_on}`; adapter chosen in `get_coach_llm(settings, rules)` (Epic 6 adds `answer`). Mock when `LLM_MODE=mock` or key empty, via one `is_mock_mode(settings)` also used by `GET /api/config`. OpenRouter adapter (`pydantic-ai-slim[openrouter]`, `OPENROUTER_MODEL`, `LLM_TIMEOUT_SECONDS`=20, structured output) is never constructed without a key. Errors → typed `CoachLLMError` (`unavailable|timeout|invalid_output`), no retry for explanations.
- **Writer:** `write(result) -> ExplanationOut {explanation_text, observation_text|null, source: llm|template|mock}`; no DB session, own timeout, any exception → template; explanation and observation fall back independently; never called for rejections. `explanation_text` = body followed by feel cues in fault order. No new table or migration — the worker's single terminal write stores it in `analyses.result`.
- **Key frames:** `GET /api/analyses/{id}/keyframes/{event}` → `image/jpeg` via `FileStore` at `users/{user_id}/analyses/{analysis_id}/keyframes/{event}.jpg`; cookie auth so plain `<img>` works; event validated against the enum before any path is built; not yours/deleted/not a result/missing → `404 not_found` envelope; signed out → `401`. JPEG is the full upright frame (never cropped); overlay geometry is normalised data in `AnalysisResult`, drawn as SVG with DESIGN.md tokens; alt text uses `t_ms`.
- **Frontend:** UI only; data from `/api` via TanStack Query with generated types; shadcn primitives restyled via Tailwind `@theme` tokens. A component needed by a second slice moves to `shared/` (e.g. library status in `shared/layout/`, fps warning line to `shared/`).
- **Tests:** pytest (grounding, facts, LLM adapters with sockets blocked, API), Vitest (citations fixture, band-required prop over every fixture, medical notice over every fixture). User-visible stories also need a playwright-cli browser check in mock mode with screenshots saved under `implementation-artifacts/screenshots/<story-key>/`.

## UX & Interaction Patterns

- **Layout:** ≥1344px rail · thread (640) · sticky Evidence panel (408); 1024–1343 Evidence becomes a right drawer opened from the header chip; 768–1023 rail becomes ≡ sheet; <768 phone top bar, one column, 20px gutter, Evidence as a pull-up tray (40×5 grab handle, "Evidence · pinned live"). Sheets never stack.
- **Result order (desktop):** header (local date title, meta "Analysed in 41 s · 120 fps · down the line", "In your swing library ›" or "Clip deleted", never a save control) → jump chips (Verdict · Why · Practise · Also checked; one per fault when several; no "Ask the coach" yet) → verdict cards (ordered high→low) with band phrase ("and I'm sure of it" / "I'm fairly sure" / "but I can't be sure from this clip" + film-better guide link) → feel cue → "Read my full explanation · n words" (collapsed) → chain card + dashed legend → exercise card → Also checked → observation card. Phone: verdict card with 40px value + frame thumbnails, feel cue, "Next: what to practise" row, exercise, Also checked, chain, observation.
- **Visual semantics:** teal only for measurement (values, pins, citations, ruler fill, cited outline); clay for coach; solid = measured, dashed = inferred/unverified/placeholder (5 4 chain/observation, 9 7 address line, 7 6 address pose); no shadows, no red fills.
- **Evidence:** pin/citation activation highlights the item (tint + teal outline, key frame gets 3px outside outline) and scrolls to it in panel/drawer/tray by breakpoint; item stays lit until another is activated; cite state exposes "set lit pins" for Epic 6. Accessible names like "Evidence 3, hip movement toward the ball, 7% of body height, confidence high". Key frame click opens a larger sheet with the same overlays.
- **States:** cold load uses dashed placeholders in final positions, never spinners; failures show "Couldn't load this. Try again." inline. Template-sourced explanation shows no error; `source: mock` shows a "Mock mode" meta label on the explanation row in addition to the global rail label.
- **Exact copy** in the story ACs is approved as written (observation label, no-fault coach lines, medical notice, disabled composer line).

## Cross-Story Dependencies

- Depends on Epic 2 (`AnalysisResult`, evidence IDs, overlay geometry, `rules.yaml` coach templates/mock texts/blocklist/medical notice) and Epic 3 (worker `explanation` step and writer registration point, thread route, Evidence panel/drawer/tray shells, pin, confidence band, plain verdict summary that 4.7 replaces, fps warning line).
- 4.1 → 4.2 → 4.3 (facts and grounding before the gateway, gateway before the writer). 4.6's `citations.ts` shares 4.1's fixture. 4.4/4.5 build the shared evidence components that 4.6–4.11 use; 4.6 cite state is used by verdict, chain and Also checked pins; 4.11 composes all result sections for phone/narrow layouts.
- Epic 6 hand-off: grounding gains `kind="chat"`, `CoachLLM` gains `answer`, cite state's "set lit pins" keeps answer citations lit. In this epic, with `chat_enabled` true show only the disabled composer ("You can ask the coach once the result is ready."); with it false show nothing chat-related. No "Ask the coach" chip, suggested prompts or grounding note yet.
- Epic 5 provides `/library/{clipId}` targets for the library status link (link may exist before).
