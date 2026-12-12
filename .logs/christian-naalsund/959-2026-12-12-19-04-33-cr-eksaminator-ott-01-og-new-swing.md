# CR 2026-12-12: eksaminatorsti på ott-01 og New swing-nullstilling

## 2026-12-12 kl. 19:04 — Christian Naalsund

### Oppgave
Implementere change request-specen [spec-cr-2026-12-12-examiner-ott-01-and-new-swing-reset.md](../../docs/_bmad-output/implementation-artifacts/spec-cr-2026-12-12-examiner-ott-01-and-new-swing-reset.md): (A) eksaminatoren skal starte med `samples/ott-01.mp4` (forfatterens beslutning), og (B) **New swing** etter et ferdig resultat skal vise en aktiv slippflate uten forrige opplasting, uten omlasting.

### Plan
- Årsak (B): `cacheComponents: true` gjør at Next 16 skjuler besøkte sider i React `<Activity>` i stedet for å avmontere dem, så `NewSwing` beholdt `sent`-tilstanden.
- Fiks: `useLayoutEffect`-cleanup i `NewSwing.tsx` som avbryter opplasting og nullstiller `phase`, `problem` og `serverFull` når siden skjules (Next-guiden «Preserving UI state»).
- Vitest-regresjonstester i `<Activity>`, README/samples/e2e over på ott-01, daterte notater i recordene, nettlesersjekk (D12) på compose-stacken i mock-modus.

### Resultat
- Commit `9b305dd`: `NewSwing.tsx` (nullstilling ved skjuling, `visitRef` så en sen klipplesing etter retur ignoreres, `send` stopper hvis avbrutt), 6 nye tester i `NewSwing.test.tsx` (5 av dem feiler uten fiksen), README steg 7 og «You then see» på ott-01 med ee-01 som valgfritt eksempel nummer to, `samples/README.md`, `test_readme.py` (ny test for steg 7), `uj5-smoke.spec.ts` på ott-01 med full verifisert sjekk.
- Commit `7b2c3b2`: specen (status done, verifikasjonsresultat), skjermbilder i `screenshots/cr-2026-12-12/`, notater i `clean-run-2026-12-08.md`, `user-journey-check.md` (UJ-5), `autonomous-run-summary.md` (punkt 2 og 8), `manual-checks.md` (to linjer flyttet til ny «Closed»-seksjon), `spec-8-6` (resolution på deferred-funnet). Forfatterens ukommitterte beslutninger i `autonomous-run-summary.md` og `manual-checks.md` (punkt 1, 3, 4, 5) ble med i samme commit.
- Tester: `vitest src/modules/upload` 240 pass, `npm test` 1377 pass og ESLint rent, `pytest tests/test_readme.py` 42 pass, `npm run test:e2e` 1 passed med ott-01.
- To rettelser i e2e-testen underveis: appen skriver «Drill · for over the top» (liten forbokstav), og den skjulte landingssiden i `<Activity>` inneholder også «No verified fault found», så den negative sjekken teller bare synlige treff.
- Nettlesersjekk: desktop fra verifisert, avvist (generert klipp uten person) og feilet (rutet respons) resultat, og mobil via menyen. Alle viste aktiv slippflate uten ekko. Kontoen er slettet, stacken stoppet, de 28 eldre dev-klippene satt tilbake til `pending`, og `D:\tmp-aicoach` er slettet.
- Merk: `.env` peker proxyen mot dev-servere på verten og har `LLM_MODE=auto`, så sjekken brukte miljøvariabler og en midlertidig compose-override for mock. `.env` er ikke endret.
- Lukket i `issues.md`: eksaminatorsti-review (8.4) og «New swing» fra ferdig resultat (8.6).

### Åpne punkter
- Coachens klokkeslett på New swing-siden viser fortsatt tiden fra første besøk etter retur (kosmetisk, bevisst ikke endret i specen).
