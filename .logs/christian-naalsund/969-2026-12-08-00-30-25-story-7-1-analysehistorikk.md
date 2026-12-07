# Story 7.1: Bla i analysehistorikken

## 2026-12-08 kl. 00:30 — Christian Naalsund

### Oppgave
Implementere Story 7.1 etter spec-en `docs/_bmad-output/implementation-artifacts/spec-7-1-browse-my-analysis-history.md`. Målet er en innlogget `/history`-side bak `FEATURE_HISTORY`, `history_enabled` i `GET /api/config`, en analyserad delt mellom Account og History, og lenken «See all n analyses» på Account.

### Plan
- Backend: `history_enabled` legges til i `ConfigOut` og `get_config`. Config- og OpenAPI-testene oppdateres, og nye tester kommer i `backend/tests/history/`. Kontrakten genereres på nytt.
- Frontend: `useAnalyses` flyttes til `shared/api`, og analyseraden til `shared/ui/analysis-row.tsx`. Account bruker den delte raden og viser «See all»-lenken. Den nye slicen `modules/history` og ruta `app/(app)/history/page.tsx` legges til.
- Tester, deretter D12-nettlesersjekk og opprydding.
- Plan: spec-en over.

### Resultat
- **Backend:** `system/schemas.py` og `service.py` har fått `history_enabled = FEATURE_HISTORY`. `test_config.py` setter nå `FEATURE_HISTORY` eksplisitt, og `test_openapi.py` er oppdatert. Nye tester ligger i `tests/history/test_history.py`: standard av, flagget følger innstillingen, listen er lik under begge flaggverdiene, og ingen data deles mellom spiller A og B. `openapi.json` og `schema.d.ts` er generert på nytt.
- **Frontend:**
  - `shared/api/useAnalyses.ts` er flyttet fra account.
  - Den nye `shared/ui/analysis-row.tsx` inneholder `AnalysisRow` (med href = hele raden som lenke, eller en action-slot), `AnalysisRowPlaceholders`, `analysisDate` og `ANALYSIS_ROW_COPY`.
  - Account bruker den delte raden, som nå også viser båndet. «See all n analyses» vises når flagget er på og `analyses_count > 0`. Antallet sendes som prop fra `AccountPage`, siden en ekstra `useMe` ga et ekstra kall mot `/api/me`.
  - `modules/history` inneholder `HistoryPage`, `copy` og `index`. Ruta `/history` er ny.
  - Tester: `history.test.tsx` og `analysis-row.test.tsx` er nye. `yourAnalyses.test.tsx` og `protected.test.tsx` har fått `/history` i redirect-testen og en rutetest. `NewSwing.test.tsx` har fått config-feltet.
- **Verifisering:** målrettet backend-kjøring 56 passed; full backend 1823 passed, 52 skipped; `lint-imports` 5 kept; `tsc` rent; `npm test` 70 filer / 1347 tester grønne; søk etter nøkkel ga ingen treff.
- **D12** (mock, Caddy 8080) besto. Skjermbilder ligger i `screenshots/7-1-browse-my-analysis-history/`. Detaljer står i spec-en under «Verification result».
- Opprydding er gjort: tjenerne er stoppet, `docker compose stop` er kjørt, og de 28 dev-klippene er satt tilbake fra `failed` til `pending`.
- Avvik fra spec-teksten: sign-up går alltid til `/swing/new` (`AFTER_AUTH`, uendret oppførsel). Retur til `/history` ble derfor sjekket via sign-in, slik AC-en sier.
- Koden er ikke committet. Det gjør orkestratoren.

### Åpne punkter
- Sjekk historikkradene på ekte mobil over Wi-Fi med `FEATURE_HISTORY=true`.
- Slett testkontoen `d12-7-1-*@example.com` fra dev-databasen.
