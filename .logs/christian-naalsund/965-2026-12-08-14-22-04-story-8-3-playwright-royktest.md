# Story 8.3: Playwright-røyktest av eksaminatorstien

## 2026-12-08 kl. 14:22 — Christian Naalsund

### Oppgave
Implementere Story 8.3 etter spec-en: én Playwright-test (`frontend/e2e/uj5-smoke.spec.ts`) som kjører eksaminatorstien UJ-5 (registrering → New swing → `samples/ee-01.mp4` → fullt mock-resultat) mot Caddy på :8080, tester chat bare når den er på, feiler raskt ved avvisning/feil og sletter kontoen sin.

### Plan
- Spec: [spec-8-3-automate-examiner-path-playwright-smoke-test.md](../../docs/_bmad-output/implementation-artifacts/spec-8-3-automate-examiner-path-playwright-smoke-test.md); kontekst fra `autonomous-build-decisions.md` og `epic-8-context.md`.
- Skrive testen, oppdatere `playwright.config.ts`, `package.json` og README, committe, så kjøre testen mot en fersk klone i eget compose-prosjekt (`aicoach-83`) med chat på og av, og prøve begge feil-raskt-radene.

### Resultat
- Ny `frontend/e2e/uj5-smoke.spec.ts` (én test), `e2e/.gitkeep` slettet; config bruker `PLAYWRIGHT_BASE_URL`, ett desktop-prosjekt (1344×900), timeout 240 s, trace ved feil; `test:e2e` uten `--pass-with-no-tests`; README Tests-seksjon forklarer testen.
- To locator-feil i testen rettet etter første kjøring (ingen app-endring): `getByLabel("Swing clip", { exact: true })` (samtykketeksten inneholder "swing clip"), og resultatsjekkene bruker første *synlige* treff (mobilheaderen gjentar linjer).
- Verifisert på fersk klone (`cp .env.example .env`): chat på → bestått 16,8 s med "Based on:"-svar; `FEATURE_CHAT=false` → bestått 19,9 s; grått 2 s-klipp via `UJ5_CLIP` → feilet etter 5,4 s med "Cannot analyse"; restart av backend midt i analysen → feilet etter 11,8 s med "Not analysed". 0 `uj5-smoke-`-brukere igjen. `npm test` (1371), `tsc`, `test_readme.py` + `test_repo_hygiene.py` (48) grønne; ingen nøkkel i git.
- Skjermbilde i `screenshots/8-3-automate-examiner-path-playwright-smoke-test/`. Spec satt til `done` med verifikasjonsresultat; `manual-checks.md` fikk en 8.3-linje.
- Commits: `6105cf7`, `5b6bb8b` på `epic-8`. Compose-prosjektet stoppet, `D:/tmp-aicoach` slettet.

### Åpne punkter
- Fjern det stoppede compose-prosjektet `aicoach-83` (containere + volumer; ingen brukerkontoer igjen) når det ikke trengs.
