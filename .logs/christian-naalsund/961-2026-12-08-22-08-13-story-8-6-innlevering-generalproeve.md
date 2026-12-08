# Story 8.6 – innlevering: generalprøve på ren klone og sjekklisten

## 2026-12-08 kl. 22:08 — Christian Naalsund

### Oppgave
Kjør Story 8.6 med bmad-build-auto: generalprøve av innleveringen etter D8 (ny klone, `.env.example` uendret, no-cache-bygg i eget compose-prosjekt, følg bare README), alle testsuiter, nøkkelsøk og klippliste, og fyll inn resultattabellen SM-1 til SM-13. Forfatterens åpne beslutninger skal føres som «pending», ikke avgjøres.

### Plan
- Spec: [spec-8-6-hand-in-clean-machine-run-checklist.md](../../docs/_bmad-output/implementation-artifacts/spec-8-6-hand-in-clean-machine-run-checklist.md)
- Ny vakttest for `.env.example`, README-lisenslinje (SwingNet CC BY-NC 4.0) og lenke til resultatene, commit (= innleveringscommiten).
- Klone den commiten til `D:/aicoach-clean-20261208-2001`, `copy .env.example .env`, `docker compose -p aicoach-clean build --no-cache --pull`, `up -d`, nettlesersjekk med playwright-cli (ee-01 og ott-01), røyktest, `-m pg`, full pytest, `npm test`.
- Skrive `docs/evaluation/clean-run-2026-12-08.md` og `results-sm1-sm13.md`, review med fire lag, rette funn.

### Resultat
- Innleveringscommit `bf91ef8352a476cbbb288861002ecf2e63371168` (vakttest `backend/tests/test_env_example.py`, README), opptegnelser og review-rettelser i `fb964c70fca5b55910b934d1cf8a899718f6850a` (epic-8, ikke pushet).
- Generalprøven: bygget ok, `/api/health` ok, mock mode. ee-01 ga «No verified fault found» (som README sier), ott-01 ga verifisert over the top med kjede, drill, mobilitet og «Mock mode». Skjermbilder i `screenshots/8-6/`.
- Røyktest 1 bestått, `-m pg` 23 bestått, full pytest 1922 bestått / 54 hoppet over / 0 feilet (SM-9 `test_isolation.py` 29, SM-11 `test_retention.py` 5, Epic 7 5 + 33), ESLint ren, Vitest 1371 bestått. `git ls-files "*.mp4" "*.mov"` bare `samples/`; nøkkelsøk i `git log -p --all` ga 0 treff.
- Resultattabell: SM-1 fail, SM-2 pass, SM-3 fail, SM-4 pass, SM-5 not testable, SM-6 pass, SM-7 fail (ekte modell), SM-8 pass, SM-9 pass, SM-10 pass, SM-11 pass, SM-12 pass (av som standard), SM-13 pass.
- Review: 36 funn, 10 rettet (bl.a. at ott-01 trengte omlasting), 1 utsatt, 25 avvist. Compose-prosjektet `aicoach-clean` er stoppet, ingenting slettet i Docker, `D:/tmp-aicoach` fjernet.

### Åpne punkter
- Kjør ren-maskin-sjekken på nytt på den flettede `main`-commiten, helst på en annen maskin, og oppdater `docs/evaluation/clean-run-2026-12-08.md`.
- «New swing» rett fra et ferdig resultat viser slippflaten deaktivert til siden lastes på nytt — prøv for hånd og avgjør om det må rettes (eksaminator kan møte det ved ott-01 etter ee-01).
- Fjern generalprøve-restene: compose-prosjekt `aicoach-clean` (containere, volumer, bilder) og klonemappa `D:/aicoach-clean-20261208-2001`.
