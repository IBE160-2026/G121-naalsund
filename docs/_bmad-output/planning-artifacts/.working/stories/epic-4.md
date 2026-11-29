## Epic 4: Read the full result with its evidence and the coach's explanation

A player opens a finished analysis and reads the full result thread: the verdict with its confidence band, the feel cue, the fault chain, one drill and one mobility exercise with the medical notice, Also checked, at most one unverified observation, or the no-fault outcome. Key frames with overlays, the measurement card with its threshold ruler and the Evidence panel / drawer / tray back every number. The explanation is written through `CoachLLM` (OpenRouter, mock or template fallback) and checked by one grounding check, so mock mode works end to end and a model outage never breaks a result.

### Story 4.1: Check every coach text against the analysis

As a player,
I want everything the coach writes about my swing to be checked against my analysis before I see it,
So that the explanation never invents a fault, number or drill and never sees my personal data.

**Slice:** `backend/app/modules/coach/` (shared `facts.py`, `grounding.py`), `backend/tests/coach/`, shared citation fixture `tests/fixtures/citations.json`
**Requirements:** FR-12, FR-13, FR-14, NFR-9, AR-12, AR-26 (CoachFacts), AR-27 (explanation and observation kinds), AR-31, SM-7

**Acceptance Criteria:**

**Given** a stored `AnalysisResult` with status `result`
**When** `build_coach_facts(result, rules)` is called
**Then** it returns a `CoachFacts` Pydantic model (`extra="forbid"`) holding only analysis data: each fault's key, label, outcome, band, deciding measurement `display`, chain links (role, label, `likely`, evidence IDs), drill and mobility (name, dose, instruction text); each measurement's key, label, `display`, band and threshold displays; the observation (measurement key, label, `display`, `template_text`, band `low`) or null; evidence items (ID, kind, label, swing event and `t_ms` for key frames — labels only, never images); `main_finding` (AR-26, AD-18)
**And** the function takes only the `AnalysisResult` and the `RuleTable`, never a user, clip or analysis row

**Given** `CoachFacts` built from every SM-7 fixture
**When** the NFR-9 test serialises it to JSON
**Then** no key is named `email`, `user_id`, `clip_id`, `analysis_id`, `path`, `filename`, `original_filename` or `url`, and no string value ends in `.jpg`, `.mp4` or `.mov` or contains the `DATA_DIR` prefix (NFR-9)
**And** the test compares `CoachFacts`' field names with a committed allow-list, so a new field fails until it is reviewed

**Given** the citation syntax `[E<n>]` (AR-12, AD-10)
**When** text is parsed with the one compiled `CITATION_RE` in `coach/grounding.py`
**Then** `[E3]` and `[E12]` are found with IDs `E3` and `E12`, and `[e3]`, `[E]`, `[E 3]`, `E3` and `[3]` are not citations
**And** a pytest reads the shared fixture `tests/fixtures/citations.json` (inputs, expected citation IDs and expected word counts) `[ASSUMPTION: fixture path]`, which Story 4.6 also runs in Vitest

**Given** the signature `grounding_check(output, facts, kind)`
**When** it is called with `kind` = `explanation` or `observation`
**Then** it returns `{passed, violations: [{code, detail}]}` with codes `disallowed_name`, `unknown_number`, `band_mismatch`, `word_limit`, `jargon`, `feel_cue_count`, `unknown_evidence_id` `[ASSUMPTION: code names]`
**And** the rules are looked up per kind in one table, so Epic 6 adds `chat` without changing the explanation or observation rules; until then `kind="chat"` raises `ValueError`

**Given** an explanation for a result with a verified early extension and a possible loss of posture
**When** it names early extension, restricted hip rotation, the wall drill and 90/90 hip rotation
**Then** it passes
**And** when it names loss of posture, its cause, its drill or its mobility exercise, or any fault not verified, it fails with `disallowed_name` (FR-14)

**Given** a "No verified fault found" result
**When** an explanation names any fault, cause, drill or mobility exercise of the rule table
**Then** it fails with `disallowed_name` (FR-12, FR-14)
**And** an explanation that names none of them passes

**Given** a result whose deciding measurement shows `7%` and whose drill dose is `3 × 10 reps`
**When** an explanation contains "7%", "3 × 10" and the citation `[E3]`
**Then** it passes, because allowed numbers are the `display` values plus the numbers inside drill and exercise text, and evidence IDs do not count as numbers (AD-19)
**And** "12%" or "0.93" in the same text fails with `unknown_number`

**Given** a verified fault with band `medium`
**When** a band word (high, medium or low) stands in the same sentence as that fault's name `[ASSUMPTION: "next to" = same sentence]`
**Then** "medium" passes and "high" or "low" fails with `band_mismatch` (AD-19)

**Given** the limits and blocklist in `rules.yaml` `coach`
**When** an explanation `body` has 151 words, or contains "Kinematic sequence" in any letter case
**Then** it fails with `word_limit` or `jargon`; a body of exactly 150 words passes (FR-14)
**And** words are counted as whitespace-separated tokens with `[E<n>]` citations excluded, the same rule as the shared fixture `[ASSUMPTION]`

**Given** `feel_cues` in an explanation output
**When** a verified fault has zero or two feel cues, or a feel cue is keyed to a fault that is not verified
**Then** it fails with `feel_cue_count`; exactly one per verified fault passes, and none for "No verified fault found" passes (FR-14)

**Given** an output citing `[E9]` or listing `{type: evidence, id: E9}` in `based_on`
**When** the facts have no evidence item `E9`
**Then** it fails with `unknown_evidence_id`; a `based_on` fact key outside `drill|mobility|observation|rule_table|explanation` also fails (AR-12)

**Given** an observation built on the sway measurement
**When** its text names only that measurement and its `display` value
**Then** it passes with `kind="observation"`
**And** naming any fault of the active rule table, any drill or mobility exercise, or a number not in the analysis fails (FR-13)

**Given** the SM-7 fixed-input suite `backend/tests/coach/test_grounding_sm7.py`
**When** pytest runs with no network
**Then** it covers fixtures for early extension high, a medium fault, two verified faults, no fault with observation and no fault without observation, each with a passing output and at least one failing output per rule above (SM-7)

**Given** every explanation template, observation template and mock explanation text in `rules.yaml`
**When** a test fills each one for every fixture main finding (each fault verified alone, two verified, `no_fault`) and runs it through `grounding_check`
**Then** all pass, and a failure names the template key (AR-27)
**And** the chat refusal texts and mock chat answers join this test in Epic 6 with the `chat` kind

**Given** any check run
**When** it fails
**Then** only the violation codes and the `analysis_id` are logged, never the checked text (AR-31)

### Story 4.2: Reach the language model through one gateway, with mock mode by default

As a player (and the examiner running AIcoach with no keys),
I want the coach to write my explanation with or without a language-model key,
So that I always get a result and running AIcoach costs nothing in mock mode.

**Slice:** `backend/app/modules/coach/llm.py`, `backend/app/core/settings.py` (mock-mode resolution), `backend/app/modules/system/` (config reads it), `backend/tests/coach/`
**Requirements:** FR-14, FR-15, NFR-4, NFR-9, NFR-10, AR-24 (mock mode), AR-26 (`explain`), AR-31

**Acceptance Criteria:**

**Given** the `CoachLLM` port in `coach/llm.py`
**When** the coach slice asks for an explanation
**Then** it calls `async explain(facts: CoachFacts) -> ExplainOut {body, feel_cues: [{fault_key, text}], observation_text | null, based_on: [{type: evidence, id} | {type: fact, key}]}` (AR-26, AD-18)
**And** the adapter is chosen in one factory `get_coach_llm(settings, rules)`, so Epic 6 adds `answer(facts, history, question)` without changing callers

**Given** the settings combinations `LLM_MODE=mock` with a key, `LLM_MODE=auto` with an empty key, and `LLM_MODE=auto` with a key
**When** the app starts
**Then** the first two use the Mock adapter and the third the OpenRouter adapter, and the app never fails because a key is missing (AR-24, NFR-4)
**And** `GET /api/config` `mock_mode` comes from the same function `is_mock_mode(settings)` in `app/core/settings.py`, tested for all three combinations

**Given** an empty `OPENROUTER_API_KEY`
**When** the factory runs
**Then** no OpenRouter provider or pydantic-ai model object is constructed (AD-18)

**Given** the OpenRouter adapter (`pydantic-ai-slim[openrouter]`, model `OPENROUTER_MODEL`, timeout `LLM_TIMEOUT_SECONDS`=20)
**When** `explain` runs against a pydantic-ai `FunctionModel` that captures the request
**Then** the request holds only fixed instructions (plain words, at most 150 words, exactly one feel cue per verified fault, cite numbers as `[E<n>]`) plus the `CoachFacts` JSON, with no email, user ID, analysis ID, clip ID, path, file name or image part (NFR-9)
**And** the model's output is parsed as structured output into `ExplainOut`

**Given** the Mock adapter
**When** `explain` runs on any SM-7 fixture
**Then** it builds `ExplainOut` from `CoachFacts` and the `rules.yaml` mock texts: the mock explanation for the main finding, the rule table's feel cue for each verified fault, the observation's `template_text` unchanged (FR-13), and `based_on` with the evidence IDs it uses
**And** the same input always gives the same output, it passes `grounding_check` for every fixture, and a test with sockets blocked proves it makes no network call (FR-15)

**Given** a transport error, a timeout or output that does not parse
**When** the OpenRouter adapter's `explain` runs
**Then** it raises a typed `CoachLLMError` (`unavailable`, `timeout` or `invalid_output`) for the caller to fall back on, with no retry for explanations

**Given** any `explain` call
**When** it finishes or fails
**Then** one log line `llm_call` records `analysis_id`, adapter (`mock|openrouter`), model, kind `explanation`, input and output tokens, `cost_usd`, `cost_nok` (via `AI_USD_NOK`=10.5), duration and outcome (`ok|timeout|error|invalid_output`) (NFR-10, AR-31)
**And** the mock adapter logs 0 tokens and cost 0, and no line ever contains prompt text, output text or an email
**And** `[ASSUMPTION]` the cost is the one OpenRouter reports in the response usage; if it is missing, `cost_usd=null` is logged

**Given** a configured `OPENROUTER_API_KEY`
**When** pytest runs with the marker `-m llm`
**Then** the SM-7 fixtures run through the OpenRouter adapter and `grounding_check`, and without a key the marker is skipped (SM-7)
**And** `[ASSUMPTION]` until the model is chosen at P2 start (OQ2), `.env.example` leaves `OPENROUTER_MODEL` as a placeholder and P1 runs in mock mode

### Story 4.3: Write the grounded explanation and observation when the analysis finishes

As a player,
I want my result to arrive with a short plain-language explanation and, when there is one, a reworded unverified observation,
So that I understand what was found, even when the language model is down.

**Slice:** `backend/app/modules/coach/explanation/` (service, writer), app startup registration, `backend/tests/coach/`
**Requirements:** FR-12, FR-13, FR-14, FR-15, NFR-1, AR-14, AR-17, AR-26, AR-27

**Acceptance Criteria:**

**Given** the app starts
**When** the startup hook runs
**Then** `coach` registers its `CoachExplanationWriter` through the `swings` public registration function, replacing Epic 3's template-only writer (AR-14, AD-2)
**And** a test asserts the registered writer type, and the import-linter contract still shows that `swings` never imports `coach`

**Given** a result with a verified fault and a language model whose output passes `grounding_check(kind="explanation")`
**When** the worker's `explanation` step calls `write(result)`
**Then** it returns `ExplanationOut {explanation_text, observation_text, source: "llm"}`, and `GET /api/analyses/{id}` shows `explanation {text, source: "llm"}` (FR-14, AR-17)
**And** `[ASSUMPTION]` `explanation_text` is the `body` followed by the feel cues in fault order, and the 150-word limit applies to that text

**Given** mock mode
**When** an analysis with a stubbed engine result runs from upload to result in an API test
**Then** the result has `explanation.source = "mock"`, its text passes the grounding check, and `observation.text` equals `observation.template_text` (FR-13, FR-15)
**And** the `explanation` step adds no noticeable time, so the NFR-1 timing (which includes this step in mock mode, AD-5) is unaffected

**Given** the model raises `CoachLLMError`, raises any other exception, takes longer than `LLM_TIMEOUT_SECONDS` (tested with a short timeout and a slow fake), or returns output that fails the grounding check
**When** the writer runs
**Then** the explanation is the template from `rules.yaml` for that main finding with `source: "template"`, the `explanation` step is `done`, and the analysis ends as `result`, never `failed` (FR-14, AR-17)
**And** only the fallback reason code is logged

**Given** a result with an observation
**When** the writer runs
**Then** the observation is reworded through `explain` and checked with `kind="observation"`; if it passes it becomes `observation_text`, otherwise `observation_text` is the `template_text` unchanged (FR-13)
**And** in mock mode `observation_text` is always the `template_text` unchanged, the explanation and the observation fall back independently, and with no observation `observation_text` is null (the writer never creates one)

**Given** a "No verified fault found" result and a fake model whose text names early extension
**When** the writer runs
**Then** the grounding check fails and the template explanation, which names no fault, is used (FR-12, FR-14)

**Given** a result with two verified faults
**When** the writer runs with the Mock adapter
**Then** the explanation holds exactly one feel cue for each fault (FR-14)

**Given** a rejection
**When** the worker finishes it
**Then** the writer is never called and the rejection has no explanation (AR-17)

**Given** the writer
**When** it is tested
**Then** it runs with no database session (it takes only the `AnalysisResult`, AD-6), and the story adds no table and no migration because the text is stored in `analyses.result` by the worker's terminal write

### Story 4.4: See my key frames with my body lines drawn on them

As a player,
I want to see the key frames from my own clip with the skeleton and hip line drawn on top,
So that I can see the fault with my own eyes, not just read a number.

**Slice:** backend `app/modules/swings/analysis/` (routes, service); frontend `src/shared/evidence/` (key frame), `src/modules/result/` (Evidence panel result frames); tests
**Requirements:** FR-2, FR-10, AR-13, AR-15, AR-18, AR-25, UX-DR24, UX-DR26 (result frames), UX-DR27, UX-DR49

**Acceptance Criteria:**

**Given** a signed-in player and their analysis with status `result`
**When** the browser requests `GET /api/analyses/{id}/keyframes/{event}` for an event that has a stored key frame
**Then** the response is `200` with `Content-Type: image/jpeg`, read through `FileStore` from `users/{user_id}/analyses/{analysis_id}/keyframes/{event}.jpg` (AR-15, AR-25)
**And** the session cookie authenticates it, so a plain `<img>` works on the phone and the laptop

**Given** another player's analysis ID, a deleted analysis, an analysis that is a rejection or not finished, or an event with no key frame
**When** the key frame is requested
**Then** the response is `404 not_found` in the error envelope and no data is returned (FR-2, AR-18)
**And** an event outside the swing-event enum is refused before any path is built, so a path comes from IDs only (AR-15)
**And** signed out, the response is `401` (AR-18)

**Given** the key frame component in `shared/evidence/`
**When** it renders an event's JPEG with the overlay geometry from `AnalysisResult`
**Then** the JPEG is the background of a 322:360 box on `keyframe-ground`, scaled and never cropped, and the overlay SVG is drawn over the image's rendered area in the JPEG's normalised coordinates (AR-13, UX-DR24)
**And** the overlay uses the DESIGN.md tokens: ghost-body capsules, a 3.4px body-line skeleton with round joins, keypoint dots, the club line with the ball, the floor band, and the hip keypoint ringed

**Given** the address and impact frames of early extension
**When** they render
**Then** the address frame draws a dashed vertical reference line (dash 9 7) through the address hip, and the impact frame repeats that line, overlays the address pose dashed (7 6) and draws the "+n%" dimension arrow labelled with the result's `display` value (UX-DR24)

**Given** a rendered key frame
**When** it is read under the frame or by a screen reader
**Then** the frame name and the event time (from `t_ms`, e.g. "2.07 s" in mono) show under it `[ASSUMPTION: two decimals]`
**And** the alt text states the event, the time and what the overlay shows, e.g. "Impact, 2.07 s. Hips 7% of body height closer to the ball than the dashed address line." `[ASSUMPTION: built from the event, t_ms and the deciding measurement's label and display]` (AR-13, UX-DR49)

**Given** a key frame
**When** the player activates it (click, tap, Enter or Space)
**Then** it opens larger in a bottom sheet with the same overlays; focus moves in and returns on close, and Esc, swipe down or a scrim tap closes it (UX-DR24, UX-DR49)
**And** opened from the phone's evidence tray, the sheet replaces the tray, so sheets are never stacked `[ASSUMPTION]`

**Given** an analysis that turns `result` while the thread is open, or a cold load of a finished result
**When** the Evidence panel, drawer or tray shows the result
**Then** the frame placeholders are replaced in place by the key frames of the swing events the main finding's rule uses, side by side at 164px with a 16px gap in the panel, never with a spinner (FR-10, UX-DR26, UX-DR27)
**And** if a key frame image fails to load, its dashed placeholder stays with its frame label `[ASSUMPTION]`

**Given** a key frame that a pin or citation points to
**When** it is the cited item
**Then** it gets a teal outline 3px outside the frame (UX-DR24)

### Story 4.5: Check each measurement against its rule in the Evidence panel

As a player,
I want to see the measurement that decided my result on a ruler against the rule threshold, with my other measurements and the clip checks one tap away,
So that I can see how far past the line I am and how sure the coach is.

**Slice:** frontend `src/shared/evidence/` (measurement card, threshold ruler), `src/modules/result/` (Evidence panel, drawer and tray result contents); Vitest
**Requirements:** FR-7, NFR-11, UX-DR19, UX-DR22 (more measurements, clip checks), UX-DR25, UX-DR26, UX-DR27, UX-DR28 (result contents in the Epic 3 shells), UX-DR35 (warning in clip checks)

**Acceptance Criteria:**

**Given** a result
**When** the Evidence panel (≥1344px) shows it
**Then** it reads top to bottom: title "Evidence" with the teal pin icon, the pin count "n pins" in mono teal, one ink-2 subtitle line ("Measured from your clip. Cited pins light up."), the two key frames, the dashed-line legend, the cited measurement card, the "n more measurements" row and the "Clip checks passed · n of n" row (UX-DR26)
**And** the Evidence chip reads "Evidence · n" with n = the number of evidence items (UX-DR28)

**Given** the measurement card in `shared/evidence/`
**When** it shows the main finding's deciding measurement (the default cited measurement)
**Then** it shows the tint card with teal border, the pin, the measurement label, the `display` value in 52px mono, the unit line, the threshold ruler and the confidence band (UX-DR25)
**And** the ruler shows the track, a teal fill from 0 to the value, an ink tick at the fault threshold labelled "rule {fault threshold display}", the card-filled marker with a teal ring at the value, and mono end labels
**And** `[ASSUMPTION]` the end labels ("0%", max) come from display strings in the result, because the frontend formats no number (AD-9); positions are proportional, and a measurement whose fault side is negative fills toward the negative end

**Given** a measurement whose fault is `possible`
**When** its measurement card shows
**Then** the ruler also shows the potential threshold tick with its display label (UX-DR25)

**Given** the measurement value component
**When** it is used anywhere in the result
**Then** `band` is a required prop, so a measurement without a band is a type error, and a Vitest walks every result fixture and asserts each rendered measurement has a "confidence: …" band next to it (FR-7, NFR-11)
**And** the band shows exactly the result's band (never raised, never computed in the UI), as three bars plus "confidence: high|medium|low", never a percentage; a 60 fps fixture therefore shows no "high" (UX-DR19)

**Given** the "n more measurements" row
**When** the player opens it
**Then** it expands in place and lists every other measurement with its label, `display` value, band and pin; the collapsed row names them in one line (e.g. "lead hip turn · posture angle · hand path"); the state is not kept between visits (UX-DR22)

**Given** the "Clip checks passed · n of n" row
**When** the player opens it
**Then** it lists the view, frame and fps checks from `clip_checks` with their `display` text (UX-DR22)
**And** for a 30–119 fps clip the row also shows the frame-rate warning "Filmed at 60 fps — nothing can be rated 'high'." with the medium-coloured `!`, using the same warning line Epic 3 shows in the thread (moved to `shared/` if it lives in a slice) (UX-DR35) `[ASSUMPTION: a warn check counts as passed, with the warning shown]`

**Given** a "No verified fault found" result
**When** the panel shows it
**Then** `[ASSUMPTION]` the measurement card cites the observation's measurement if there is one, else the first measurement in evidence order, and the frames are the key frames in `evidence`

**Given** a narrow laptop (drawer) or a phone (tray)
**When** the drawer or tray opens on a result
**Then** the drawer shows the same content as the panel at 408px, and the tray shows the frames and measurement cards in one horizontal row under "Evidence · pinned live" (UX-DR28)

**Given** a cold load of a result
**When** data is not there yet
**Then** dashed placeholders with meta labels stand in for frames and the measurement card in the final layout, and a load failure shows "Couldn't load this. Try again." inline; no spinner anywhere (UX-DR27)

### Story 4.6: Follow any pin or citation to its evidence

As a player,
I want every pin and `[n]` citation to take me to the frame or measurement it points to,
So that I can check any number the coach states.

**Slice:** frontend `src/shared/evidence/` (`citations.ts`, inline citation, cite state), `src/modules/result/`; Vitest
**Requirements:** AR-12, UX-DR23, UX-DR28 (opening the drawer/tray at an item), UX-DR49

**Acceptance Criteria:**

**Given** `frontend/src/shared/evidence/citations.ts`
**When** it parses text
**Then** it uses one regex that mirrors `CITATION_RE` in `coach/grounding.py`, and a Vitest runs it against the shared fixture `tests/fixtures/citations.json` with the same expected IDs and word counts as the pytest (AR-12)
**And** it splits text into plain segments and citations for rendering

**Given** text containing `[E3]`
**When** it renders
**Then** the citation shows as a raised teal mono `[3]` link (the number from the evidence ID, never renumbered)
**And** a citation whose ID is not in the result's `evidence` renders as plain text, not a link `[ASSUMPTION]`

**Given** a pin, an inline citation or a cited value
**When** the player activates it with a click, a tap, Enter or Space
**Then** the matching evidence item is highlighted (tint fill and teal outline; a key frame gets its outside outline) and scrolled into view: in the panel at ≥1344px, by opening the drawer at that item at 768–1343px, and by opening the tray at that item under 768px (UX-DR23, UX-DR28)
**And** activating a measurement pin changes the measurement card to that measurement

**Given** the drawer opened from a pin
**When** it is open
**Then** it traps focus, closes with Esc, its close button or a scrim tap, and returns focus to the pin (UX-DR28, UX-DR49)

**Given** the cite state in `shared/evidence/`
**When** a pin is activated
**Then** that item stays lit until another is activated, and the state exposes a "set lit pins" function that Epic 6 uses to keep the latest answer's citations lit (UX-DR23)
**And** with reduced motion there is no scroll animation and no pulse on lit pins (UX-DR49)

**Given** any pin or citation
**When** a screen reader reaches it
**Then** its accessible name states the evidence number, label, value and band, e.g. "Evidence 3, hip movement toward the ball, 7% of body height, confidence high", and a key-frame pin states the frame and time `[ASSUMPTION]` (UX-DR23)
**And** the 18px pin keeps a 44px hit area on the phone and shows the focus ring (UX-DR49)

### Story 4.7: Read the verdict, the feel cue and the full explanation

As a player,
I want the result to open with what the coach found, how sure it is, one feel cue and the full explanation on request,
So that I know in seconds what is wrong with my swing and how it should feel.

**Slice:** frontend `src/modules/result/`, `src/shared/layout/` (library status in the page header), `src/app/swing/[analysisId]/` (composition); Vitest
**Requirements:** FR-7, FR-9, FR-14, FR-15, NFR-11, AR-24 (mock labels), AR-28, UX-DR11, UX-DR12, UX-DR14, UX-DR15, UX-DR22 (explanation row), UX-DR48 (several verified faults)

**Acceptance Criteria:**

**Given** the thread at `/swing/[analysisId]` and an analysis with status `result`
**When** it loads, or the analysis finishes while the thread is open
**Then** the route renders the result module's view below the collapsed system line, replacing Epic 3's plain verdict summary (AR-28)
**And** all fault names, chain labels, drill and mobility texts and coaching lines come from the `AnalysisResult`, never from component constants (AR-28)

**Given** the result page header
**When** it renders
**Then** it shows the title (the analysis date in local time), the meta line (e.g. "Analysed in 41 s · 120 fps · down the line", with fps from the server's result) and the library status "In your swing library ›" in ink-2 label text, no pill, linking to `/library/{clipId}` (UX-DR12)
**And** when the analysis has no clip (`clip_id` null) it reads "Clip deleted" and is not a link, and there is never a save control or the word "Saved" (UX-DR12, UX-DR50)
**And** the library status lives in `shared/layout/`, and the Epic 3 rejection header uses it too (rule 3)

**Given** a verified fault
**When** the coach message for it renders
**Then** it shows the fault's lead line from the result followed by the band phrase: high → "and I'm sure of it", medium → "I'm fairly sure", low → "but I can't be sure from this clip" (UX-DR11) `[ASSUMPTION: the lead line is coaching text snapshotted from rules.yaml in the result; the band phrases are UI copy from EXPERIENCE.md Voice and Tone]`
**And** for a low band one more line names what to film better from `film_better`, linking to `/guide/{guide_step}` (UX-DR11)

**Given** a result with one or more verified faults
**When** the verdict renders
**Then** it is always first, with one verdict card per verified fault ordered high → medium → low, ties in result order (UX-DR14, UX-DR48)
**And** each desktop card is split by a vertical hairline: left "Verified fault", the fault name and the confidence band; right the pin, the measurement name, the `display` value in 46px teal mono, the unit line and "rule: {fault threshold display}" in mono meta (UX-DR14)
**And** activating the pin or the value cites it through Story 4.6

**Given** a possible or absent fault
**When** the result renders
**Then** it never appears in a verdict card and is not counted as a fault (FR-9)

**Given** each verified fault
**When** its feel cue renders
**Then** exactly one feel cue shows: clay quote mark, the cue in italic Newsreader 21px, and the meta "Feel cue · check it in the impact frame [n]", whose citation points to the fault's key frame (UX-DR15, FR-14)
**And** `[ASSUMPTION]` the cue text is the fault's feel cue snapshotted from `rules.yaml` in the result

**Given** the explanation row
**When** the result renders
**Then** "Read my full explanation · n words" is collapsed by default, n is counted by the shared word-count rule, and opening it shows `explanation.text` in place with `[E<n>]` rendered as citations; the state is not kept between visits (UX-DR22, FR-14)

**Given** `explanation.source`
**When** it is `mock`
**Then** a "Mock mode" meta label (ink-2, not interactive) shows on the explanation row `[ASSUMPTION: placement]`, and the rail footer's global "Mock mode" label (driven by `/api/config` `mock_mode`, Epic 1) is also present (AR-24, FR-15)
**And** when it is `template` because the model was unavailable, the result renders complete with no error on the result itself (FR-14, UX-DR45)

**Given** a cold load
**When** the result is not there yet
**Then** the verdict, feel cue and explanation row show as dashed placeholders in their final positions, and a load failure shows "Couldn't load this. Try again." inline (UX-DR27, UX-DR45)

### Story 4.8: See why the fault happens and what to practise

As a player,
I want to see the chain from likely cause to fault, and one drill and one mobility exercise for it,
So that I know what to work on for the rest of the bucket.

**Slice:** frontend `src/modules/result/`; Vitest
**Requirements:** FR-10, FR-11, NFR-11, UX-DR3 (dashed meaning), UX-DR16, UX-DR17, UX-DR48

**Acceptance Criteria:**

**Given** each verified fault
**When** its "Why" section renders
**Then** one fault-chain card shows three links left to right joined by 18px ink-2 arrows: Likely cause (`chain-link-inferred`, dashed 5 4, labelled "Likely cause"), Mechanism (`chain-link-measured`, solid) and "Fault · verified" (`chain-link-verified`) (UX-DR16, FR-10)
**And** each link shows its label, title, its inline mono teal value with its pin, and the band, from `chain[].label`, `likely` and `evidence_ids`

**Given** a chain link
**When** it rests on several evidence items
**Then** it shows a pin for each of them (the measurement and the key frame), so every link shows the measurement, key frame and band it rests on (FR-10)
**And** a likely cause that cannot be measured shows the measured pointer it rests on (e.g. "31° [4]" with its band) and keeps the "Likely cause" label (FR-10)

**Given** the chain card
**When** it renders
**Then** the legend "Dashed = inferred from a pointer, not measured directly." sits directly under it, so the dashed meaning is also stated in words (UX-DR16, UX-DR3)

**Given** each verified fault
**When** its "Practise" section renders
**Then** one exercise card shows two halves split by a hairline: "Drill · for {fault name}" and "Mobility · for the likely cause", each with the name in clay 23px, the dose in mono and two or three lines of instruction from the result (UX-DR17, FR-11)
**And** the drill and mobility exercise are those the result maps to that fault (FR-11)

**Given** any mobility exercise
**When** it renders
**Then** it carries the undismissible medical notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain." with the text taken from `rules.yaml` (through the result or `/api/config`), never typed into the component (FR-11, NFR-11, AR-28)
**And** a Vitest over every fixture asserts that no mobility exercise renders without the notice

**Given** a possible fault, an unverified observation or a "No verified fault found" result
**When** the result renders
**Then** no chain card and no exercise card appear for them (FR-11, UX-DR17)

**Given** two verified faults
**When** the result renders
**Then** each fault gets its own chain card and exercise card, in the same order as the verdict cards (UX-DR48)

### Story 4.9: See what else was checked, the unverified observation and the no-fault answer

As a player,
I want to see the other faults the coach checked, any unverified observation clearly set apart, and a plain answer when nothing is wrong,
So that I trust the result and never get a forced fault.

**Slice:** frontend `src/modules/result/`, `src/shared/ui/` (status chip variant); Vitest
**Requirements:** FR-7, FR-9, FR-12, FR-13, NFR-11, UX-DR3 ("possible" chip), UX-DR18, UX-DR20, UX-DR21

**Acceptance Criteria:**

**Given** a result with at least one verified fault
**When** the "Also checked" card renders
**Then** it shows the title, a right-aligned count, and one row for every other fault in the result: name, status chip ("possible" in the medium colour or "not found" in ink-2, text only), the band of its deciding measurement, its pin, and one ink-2 line under it (UX-DR18)
**And** the "possible" chip sits on card fill with a hairline border, not on paper-2 (UX-DR3)
**And** a reserve fault (sway) is never listed as a fault (FR-9)

**Given** a possible fault in "Also checked"
**When** its row renders
**Then** the line shows its measurement `display` against the fault threshold display and ends with "No drill." (UX-DR18, FR-9) `[ASSUMPTION: line wording; mockup: "Posture angle changed 6°, below the 9° fault line. No drill."]`

**Given** a result with an observation
**When** the observation card renders
**Then** it has a dashed ink-2 outline (5 4) on paper, the label "Unverified — confirm with a coach" exactly, `observation.text` in italic Newsreader, "confidence: low", and "No drill: this is not in my rule table." (UX-DR20, FR-13)
**And** at most one card shows, it never names a drill or mobility exercise, and with a verified fault it sits after "Also checked", never inside the verdict, chain or practice sections (FR-13)

**Given** a result with no observation
**When** it renders
**Then** no observation card shows (FR-13)

**Given** a "No verified fault found" result
**When** it renders
**Then** the coach message says "No verified fault found" plus one line, then "Checked: early extension · loss of posture · over the top" built from the result's fault labels, with possible faults labelled "possible" (UX-DR21, FR-12)
**And** no verdict card, fault chain or exercise card shows, and no fault is shown as verified (FR-12)

**Given** a "No verified fault found" result with an observation
**When** it renders
**Then** the one coach line reads "None of my three rules fired. That's a real answer, so I won't invent a drill." and the observation card follows the "Checked" line (UX-DR21)

**Given** a "No verified fault found" result without an observation
**When** it renders
**Then** the coach line reads "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer." (UX-DR21)
**And** the suggested prompt "What did you check in my swing?" and the "Ask the coach about this" button are not rendered in this epic; they arrive with the chat in Epic 6

**Given** every row, card and observation
**When** it shows a measurement
**Then** a band shows with it (FR-7, NFR-11)

### Story 4.10: Jump through a long result and see where the coach chat will go

As a player,
I want chips that take me straight to the verdict, the reasons, the practice and what else was checked,
So that I can find my way through a long result, even one with two faults.

**Slice:** frontend `src/modules/result/`; Vitest
**Requirements:** UX-DR13, UX-DR45 (chat cut), UX-DR48, UX-DR49, Cross-epic hand-off (composer placeholder)

**Acceptance Criteria:**

**Given** a result with a verified fault
**When** the header renders
**Then** under it sits "Jump to" with the 34px pills Verdict · Why · Practise · Also checked, and the active pill is ink (`jump-chip-active`) (UX-DR13)
**And** "Ask the coach" is not shown in this epic; Epic 6 adds it with the working composer

**Given** a jump chip
**When** the player activates it
**Then** the thread scrolls to that section and focus moves to the section heading; with reduced motion there is no scroll animation (UX-DR13, UX-DR49)
**And** while the player scrolls, the active chip follows the section in view

**Given** two verified faults
**When** the chips render
**Then** there is one Verdict, Why and Practise entry per fault in the verdict order `[ASSUMPTION: labelled with the fault name, e.g. "Why · Loss of posture"]` (UX-DR13, UX-DR48)

**Given** a "No verified fault found" result
**When** the chips render
**Then** only chips for sections that exist show `[ASSUMPTION]`, never Why or Practise

**Given** the chips on the phone
**When** they render
**Then** each keeps its 34px look with a 44px hit area and the focus ring, in reading order (UX-DR49)

**Given** `/api/config` `chat_enabled` is true
**When** the result renders
**Then** the composer area shows only the disabled composer (`composer-disabled`) reading "You can ask the coach once the result is ready.", with no grounding note, suggested prompts or send action (Cross-epic hand-off; Epic 6 enables it)

**Given** `/api/config` `chat_enabled` is false
**When** the result renders
**Then** no composer, grounding note, suggested prompt, "Ask the coach" chip or link shows, and the rest of the result is unchanged (UX-DR45)

### Story 4.11: Read my result on the phone at the range and on a narrow laptop

As a player at the range with my phone,
I want the result to show the verdict, the value, the two frames and the feel cue first, with practice one tap away,
So that I can read it between balls without zooming or scrolling sideways.

**Slice:** frontend `src/modules/result/`, `src/shared/evidence/` (tray and drawer use); Vitest
**Requirements:** NFR-5, UX-DR4, UX-DR12 (phone), UX-DR14 (phone), UX-DR15 (phone), UX-DR17 (phone), UX-DR18 (phone), UX-DR22 (phone next step), UX-DR28, UX-DR49

**Acceptance Criteria:**

**Given** a viewport under 768px
**When** a result loads
**Then** the top bar shows ≡ or back, the title with its meta, the library status under the meta, and the Evidence chip on the right; content is one column with a 20px gutter and no horizontal scroll at 390px and 320px (UX-DR4, UX-DR12, NFR-5)

**Given** the phone verdict
**When** it renders
**Then** it is one card with the fault, the band, the value in 40px mono and the two key-frame thumbnails beside it, followed by the feel cue at 17px with the 40px quote mark (UX-DR14, UX-DR15)
**And** the coach lead uses the mobile size, and a key-frame thumbnail opens the enlarged frame sheet (Story 4.4)

**Given** the phone result
**When** the player looks below the feel cue
**Then** a "Next: what to practise · 1 drill · 1 mobility" row (card, hairline, full pill) scrolls to the exercise card, and "Also checked" follows the exercise card (UX-DR17, UX-DR18, UX-DR22)
**And** the chain card follows the practice sections and the observation card follows "Also checked" `[ASSUMPTION: phone section order]`
**And** with two verified faults the row counts every drill and mobility exercise `[ASSUMPTION]`

**Given** the phone Evidence chip "Evidence · n"
**When** the player taps it or a pin
**Then** the tray opens as a bottom sheet with the 40×5 grab handle, "Evidence · pinned live" and a horizontal row of frames and measurement cards, at the item when a pin opened it; swipe down or a scrim tap closes it (UX-DR28)

**Given** a viewport of 1024–1343px or 768–1023px
**When** a result loads
**Then** there is no Evidence panel column: the Evidence chip sits in the page header before the library status and opens the drawer (408px from the right over the scrim); at 768–1023px the rail is the ≡ menu sheet and the thread is full width up to 640px (UX-DR4, UX-DR28)

**Given** the phone layout
**When** it is checked
**Then** all touch targets are at least 44×44px, tab order follows reading order, and text scales to 200% without lost content (UX-DR49)
