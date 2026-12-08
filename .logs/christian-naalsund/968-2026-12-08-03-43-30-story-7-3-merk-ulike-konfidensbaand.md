# Story 7.3: Merk sammenligninger der konfidensbåndene er ulike

## 2026-12-08 kl. 03:43 — Christian Naalsund

### Oppgave
Implementere Story 7.3 etter spec-en `docs/_bmad-output/implementation-artifacts/spec-7-3-mark-comparisons-confidence-bands-differ.md`: compare-svaret får `bands_differ` per måling, og compare-siden viser én inline advarsel på rader der båndene er ulike, slik at spilleren ikke leser støy som en endring.

### Plan
- Backend: `bands_differ: bool` på `CompareMeasurement`, beregnet i `swings/history/service.py` (`older.band != newer.band`). Tester og kontrakt (`export_openapi`, `gen:api`).
- Frontend: `COMPARE_COPY.bandsDiffer`, og i `ComparePage` får verdigridden alltid `role="group"` + `aria-labelledby` (radetiketten), og `aria-describedby` (advarselens id) bare når `bands_differ` er sann; advarselen er delt `InlineMessage` med `variant="warning"`, `role={null}`.
- Vitest, full backend, D12-nettlesersjekk og opprydding.

### Resultat
- **Backend:** `history/schemas.py` (nytt felt), `history/service.py` (beregning). `tests/history/test_compare.py`: happy path sjekker `bands_differ` per rad, ny parametrisert test (3 like + 6 ulike båndpar → false/true), kontrakttesten krever `bands_differ` som påkrevd boolean.
- **Kontrakt:** `frontend/openapi.json` og `src/shared/api/schema.d.ts` regenerert.
- **Frontend:** `modules/history/copy.ts`, `ComparePage.tsx`, `compare.test.tsx` (advarsel bare på `true`-rader med svarets båndord, medium `!`, ingen `role="alert"`, `aria-describedby` = advarselens id; `false`-rad uten advarsel selv med ulike bånd).
- **Verifisering:** målrettet backend 74 passed; full backend 1857 passed, 52 skipped; `lint-imports` 5 kept; `tsc` rent; ESLint rent; `npm test` 71 filer / 1370 tester grønne; nøkkelsøk uten treff.
- **D12** (mock, Caddy 8080) besto med to tuning-klipp: API ga to rader med `bands_differ: true` (low/medium, medium/low), og nøyaktig de to radene viste advarselen med riktige båndord. Ingen horisontal scroll på 390 px, ingen konsollfeil. Skjermbilder i `screenshots/7-3-mark-comparisons-confidence-bands-differ/`.
- Opprydding: tjenerne stoppet, `docker compose stop`, de 28 dev-klippene satt tilbake til `pending`, `D:/tmp-aicoach` slettet. `manual-checks.md` har fått to linjer for 7.3.
- Koden er ikke committet. Det gjør orkestratoren.

### Åpne punkter
- Sjekk med skjermleser at advarselen leses som beskrivelse av verdigruppen (ikke som alert).
- Slett testkontoen `d12-7-3-*@example.com` fra dev-databasen.
