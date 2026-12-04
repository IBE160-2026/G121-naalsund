# Story 3.6 — New swing-opplasting

## 2026-12-04 kl. 19:23 — Christian Naalsund

### Oppgave
Implementere Story 3.6 etter spesifikasjonen `docs/_bmad-output/implementation-artifacts/spec-3-6-send-swing-clip-new-swing-page.md`: spilleren skal kunne sende ett svingklipp fra `/swing/new` på PC og telefon, og `/api/config` skal eksponere opplastingsgrensene.

### Plan
- Backend: `UploadLimitsOut` + `ConfigOut.upload` fra `Settings` og `CLIP_EXTENSIONS`; oppdatere config-/OpenAPI-testene; regenerere `openapi.json` og `schema.d.ts`.
- Frontend: én XHR-hjelper `uploadClip` i `shared/api/`, utvidet `PlayerMessage` (miniatyr + fremdriftslinje) og `DisabledComposer` i `shared/conversation/`, New swing-visningen i `modules/upload/` (sjekkliste, drop zone, rådgivende forhåndssjekker, feilmeldinger, bibliotek fullt, forhåndsvisning på telefon).
- Tester, så nettlesersjekk med playwright-cli (1344×900 og 390×844).

### Resultat
- Backend: `app/modules/system/{schemas,service}.py`, `tests/test_config.py`, `tests/test_openapi.py`. pytest: 976 bestått + den ene contract-testen rettet (lister nå `upload`); lint-imports 4 kept.
- Frontend: nye `shared/api/upload.ts` (+ `testing/fakeXhr.ts`, test), `shared/conversation/DisabledComposer.tsx`, `modules/upload/{NewSwing,DropZone,ReadyToSend,Checklist}.tsx`, `precheck.ts`, `uploadMessages.ts`, `clipInfo.ts`, `useIsDesktop.ts` med tester; `/swing/new` viser `NewSwing`. `npm test` (639 tester), `tsc`, `npm run build` grønne.
- Nettlesersjekken fant svart miniatyr for HEVC i Chromium; `readClipInfo` prøver nå tegningen på nytt i opptil 1,5 s mens bildet er helt svart. Skjermbilder i `screenshots/3-6-send-swing-clip-new-swing-page/`; verifikasjonen står i spesifikasjonen, manuelle sjekker i `manual-checks.md`.
- Ingenting er committet.

### Åpne punkter
- Send et klipp fra en ekte telefon på samme Wi-Fi (native filvelger, HEVC `.mov` fra iPhone).
- Sjekk bibliotek fullt-tilstanden med 50 ekte klipp (bare enhetstestet).
- Slett testkontoen d12-36-…@example.com (3 klipp og analyser) fra dev-databasen.
