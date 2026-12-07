# Story 6.1 — velg coach-modell og logg kostnaden for hvert kall

## 2026-12-07 kl. 02:10 — Christian Naalsund

### Oppgave
Implementere Story 6.1 etter spec-en `docs/_bmad-output/implementation-artifacts/spec-6-1-choose-coach-model-log-cost-every-call.md`: velge språkmodell (OQ2), skrive beslutningsnotat, sette `OPENROUTER_MODEL` i `.env.example` og gjøre `llm_call`-logglinja robust (`kind` + pris-fallback).

### Plan
- Lese spec, `epic-6-context.md` og `autonomous-build-decisions.md`.
- Hente OpenRouters offentlige modell-liste (uten nøkkel) for å bekrefte priser og støtte for tools/structured outputs.
- Endre `coach/llm.py`, `.env.example`, spine-raden, `manual-checks.md`; skrive beslutningsnotatet; legge til tester.
- Ingen kall mot ekte modell (D3), `.env` ikke rørt.

### Resultat
- Modell: `google/gemini-2.5-flash-lite` (USD 0,10 / 0,40 per M tokens). Priser bekreftet mot OpenRouter-lista 2026-12-07; kandidatene (gpt-4.1-nano, mistral-small-3.2, gpt-5-nano, gpt-4o-mini) står i notatet.
- `backend/app/modules/coach/llm.py`: `LlmCallKind` (`explanation | observation | chat`), påkrevd `kind` på `_log_llm_call`, `MODEL_PRICES_USD_PER_MTOK` og `_price_cost_usd` (tokens × pris når OpenRouter ikke rapporterer kostnad, ellers `null` for ukjent modell); docstring oppdatert.
- Nytt notat `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/decision-oq2-language-model.md`; OQ2-raden i `ARCHITECTURE-SPINE.md` markert løst med lenke.
- `.env.example`: `OPENROUTER_MODEL=google/gemini-2.5-flash-lite` (nøkkel fortsatt tom → mock).
- Tester: pris-fallback, ukjent modell → null, rapportert kostnad vinner, alle `kind`-verdier, caplog-test uten instruksjoner/fakta/svar/nøkkel (`tests/coach/test_llm.py`); `.env.example` gir mock-modus (`tests/test_settings.py`).
- `uv run pytest tests/coach tests/test_settings.py tests/test_config.py -q`: 267 passert, 5 hoppet over (`llm`). `lint-imports`: 5 kontrakter holdt. Nøkkelsøk `sk-or-v1-[0-9a-f]{64}`: ingen treff.
- Story-endringene er ikke committet (orkestratoren committer).

### Åpne punkter
- Målt kostnad per analyse/chat-spørsmål og latens med ekte modell gjenstår til Story 6.3 (`pytest -m llm`); tallene i notatet er estimater.
