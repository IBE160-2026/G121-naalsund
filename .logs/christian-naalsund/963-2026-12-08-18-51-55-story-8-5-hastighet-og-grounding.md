# Story 8.5: hastighet på mål-laptopen og grounding mot ekte modell

## 2026-12-08 kl. 18:51 — Christian Naalsund

### Oppgave
Implementere Story 8.5 etter spec-en (`docs/_bmad-output/implementation-artifacts/spec-8-5-measure-speed-target-laptop-check-grounding-real-model.md`): måle NFR-1-hastighet med engine-benchen på mål-laptopen, krysssjekke med én opplasting per fartsklipp i appen (mock), kjøre SM-7/SM-13 i mock under full `uv run pytest` og én gang mot ekte modell, og skrive to evalueringsposter.

### Plan
- `docker compose stop`, cached build, maskininfo og HEAD.
- Bench 5 kjøringer på `speed-10s.mp4` og `speed-15s.mp4` (alene), stdout lagret ordrett.
- Appsjekk med override-fil utenfor repoet (`LLM_MODE: mock`), playwright-cli, tider fra `analyses`, slett testkonto, sjekk at dev-rader ikke ble `failed`.
- Full `uv run pytest`, deretter `pytest -m llm` én gang med `LLM_COST_REPORT`.
- Skrive postene, hygienesjekker (ingen `.env`, ingen nøkkel i git), slette `D:\tmp-aicoach`.

### Resultat
- Bench (mediapipe, HEAD `0cdcd53`): speed-10s median 27,16 s (grense 120 s, pass); speed-15s median 33,56 s (grense 180 s, pass). App-spenn i mock: 31,54 s / 35,89 s.
- Full `uv run pytest`: 1902 passed, 54 skipped, 0 failed. SM-7 mock 85 passed, SM-13 mock 48 passed.
- Ekte modell (`google/gemini-2.5-flash-lite`, én kjøring): SM-7 **2 av 5** passerte (medium_fault, two_verified, no_fault_without_observation feilet; registrert, ikke kjørt på nytt). SM-13 pass: 21 av 21 godtatt, 1 fallback. Totalt USD 0,0043 (NOK 0,045).
- Override-fila måtte også peke proxyen mot Compose-tjenestene (`.env` peker den mot host-dev-serverne); ført i spec-ens Spec Change Log.
- Nye filer: `docs/evaluation/speed-bench-2026-12-08.md`, `docs/evaluation/grounding-sm7-sm13-2026-12-08.md`, skjermbilder i `screenshots/8-5/`, spec satt til `done`. Commit `bf6ea05` på `epic-8` (ikke pushet).
- Testkontoen slettet (204); de 47 dev-radene i `analyses` uendret. `D:\tmp-aicoach` slettet. `git grep` etter nøkkelformatet: ingen treff.
- Lukket det åpne punktet fra 6.1 om kostnadsmåling (målt i 6.3, bekreftet her).

### Åpne punkter
- `samples/README.md` sier speed-15s er over the top med **low** bånd; appen viste **medium** bånd. Avklar og oppdater README eller finn årsaken.
- Review: SM-7 mot ekte modell feilet 3 av 5 (6.3 hadde 4 av 5). Appen faller tilbake til mal-tekst ved grounding-feil, men vurder instruksjonene før resultattabellen i 8.6.
