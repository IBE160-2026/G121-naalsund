# Story 8.2: README for eksaminator-kjøring

## 2026-12-08 kl. 14:00 — Christian Naalsund

### Oppgave
Implementere `spec-8-2-write-readme-examiner-run.md`: skrive om README slik at eksaminator kan gå fra fersk klone til fullt mock-resultat bare ved å følge README, med seksjonene i fast rekkefølge og en test som vokter README.

### Plan
- Spec: [spec-8-2-write-readme-examiner-run.md](../../docs/_bmad-output/implementation-artifacts/spec-8-2-write-readme-examiner-run.md); kontekst fra `autonomous-build-decisions.md` og `epic-8-context.md`.
- Skrive README (Run → Phone → Develop → Engine and evaluation → Options → Tests → Licences → Next phase → Medlemmer), ny `backend/tests/test_readme.py`, commit, så følge første seksjon på en fersk klone i eget compose-prosjekt (`aicoach-82`) og sjekke resultatet i nettleser.

### Resultat
- `README.md` skrevet om; `backend/tests/test_readme.py` (seksjonsrekkefølge, påkrevde kommandoer/tekster, sju steg, relative lenker og GitHub-ankere løses). 48 tester grønne (med repo-hygiene), ruff ren, ingen nøkkel i git.
- Fersk klone av `3326a92` i `D:/tmp-aicoach/clean-8-2`, `.env` = kopi av `.env.example`, `docker compose -p aicoach-82 up --build -d`: mock_mode true; playwright-cli viste "Verified fault", "Early extension", "confidence: low", nøkkelbilder, "Likely cause", feel cue, drill + mobilitet med medisinsk notis, "Mock mode" etter ~30 s. Skjermbilder i `screenshots/8-2-write-readme-examiner-run/`.
- README-justering etter gjennomgangen (sign-up lander på New swing; ventetid). Spec satt til `done` med verifikasjon. `manual-checks.md` fikk to 8.2-linjer.
- Commits: `3326a92`, `d53058e` på `epic-8`. Compose-prosjektet stoppet, `D:/tmp-aicoach` slettet.

### Åpne punkter
- Mobil på samme Wi-Fi: følg README "Open it from a phone" og bekreft at `http://<laptop-ip>:8080` når innloggingssiden.
- Fjern det stoppede compose-prosjektet `aicoach-82` (containere + volumer, inkl. testkonto `d12-8-2-*@example.com`) når det ikke trengs.
