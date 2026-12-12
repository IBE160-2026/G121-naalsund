# Story 4.2 — LLM-gateway med mock-modus som standard

## 2026-12-05 kl. 01:32 — Christian Naalsund

### Oppgave
Implementere Story 4.2 etter spesifikasjonen `docs/_bmad-output/implementation-artifacts/spec-4-2-llm-gateway-mock-mode-default.md`: én `CoachLLM`-port med Mock- og OpenRouter-adapter, typede feil, én `llm_call`-logglinje per kall, og `is_mock_mode` flyttet til `app/core/settings.py`.

### Plan
- Lese spec + `epic-4-context.md` og `autonomous-build-decisions.md`.
- Legge `coach.mock_explanations` i `rules.yaml` (+ pinned fixture) og validere dem i engine-loaderen.
- Flytte `is_mock_mode`, skrive `backend/app/modules/coach/llm.py`, `llm`-markør og skip-logikk, og tester.

### Resultat
- `config/rules.yaml`, `backend/tests/engine/fixtures/rules-pinned.yaml`: ny `coach.mock_explanations {verified_fault, no_fault}` med tekstene fra specens Design Notes.
- `backend/engine/src/aicoach_engine/rules.py`: `MockExplanations`-modell (påkrevd), placeholder-whitelist (`verified_fault` = samme som malen, `no_fault` = ingen).
- `backend/app/core/settings.py`: `is_mock_mode`; `system/service.py` importerer den.
- `backend/app/modules/coach/llm.py` (ny): `CoachLLMError`, `CoachLLM`, `MockCoachLLM`, `OpenRouterCoachLLM` (bygger provider/modell/agent bare med nøkkel og modell; `model=`-testsøm; output-retries 0, `max_retries` 0, `asyncio.timeout`), `get_coach_llm`, `_log_llm_call`.
- `backend/pyproject.toml`: `llm`-markør. `backend/tests/conftest.py`: `llm`-tester hoppes over uten `-m llm` + nøkkel. `backend/tests/coach/conftest.py`: socket-blokken hopper over `llm`-tester og slipper gjennom loopback (Windows-eventloopen kobler et socketpar mot 127.0.0.1).
- Tester: ny `tests/coach/test_llm.py`, `tests/coach/test_llm_real.py`; utvidet `test_templates.py`, `tests/engine/test_rules.py`, `tests/test_config.py`.
- Verifisert: `pytest tests/coach` 194 bestått / 5 hoppet over; hele suiten 1177 bestått / 39 hoppet over; `OPENROUTER_API_KEY='' pytest -m llm` → 5 hoppet over; `lint-imports` 4 holdt, 0 brutt. Ingen kall mot ekte modell (`OPENROUTER_MODEL` er tom).
- Kode ikke committet (orkestratoren eier story-commiten).

### Åpne punkter
- Kjør `uv run pytest -m llm` mot ekte modell når Story 6.1 har valgt `OPENROUTER_MODEL`.
- Mock-tekstene i `rules.yaml` (`coach.mock_explanations`) er ny copy merket [review] i specen — godkjenn ordlyden.
