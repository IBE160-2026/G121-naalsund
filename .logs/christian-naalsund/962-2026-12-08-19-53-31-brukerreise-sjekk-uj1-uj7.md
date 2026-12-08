# Brukerreise-sjekk UJ-1 til UJ-7

## 2026-12-08 kl. 19:53 — Christian Naalsund

### Oppgave
Gå gjennom alle brukerreisene UJ-1 til UJ-7 i PRD §2.3 ende til ende i nettleser (playwright-cli, D12) mot hele compose-stacken på 8080 i mock-modus (UJ-7 også med ekte modell), registrere pass/fail/blocked med skjermbilder, og rette feil under D11.

### Plan
- Compose-stack med override utenfor repoet (`LLM_MODE=mock`, `FEATURE_HISTORY=true`, proxy-upstreams), UJ-1 på 390 × 844 med tuning-EE-klipp og ott-01, resten på 1344 × 900.
- UJ-7 også med `LLM_MODE=auto` (nøkkelen lest av compose fra `.env`, aldri skrevet ut).
- UJ-5 fra fersk klone i `D:/tmp-aicoach`, `.env` fra `.env.example`, eget compose-prosjekt `aicoach-uj5`, pluss `npm run test:e2e`.
- Feil → BI-1 i `blocked-issues.md`, rettet med tester, ny gjennomgang.

### Resultat
- Rapport: `docs/_bmad-output/implementation-artifacts/user-journey-check.md`, skjermbilder i `screenshots/uj-1` … `uj-7`.
- UJ-1 pass (mot FR-9-oppførselen etter 8.4; needs-author-notat), UJ-2 pass, UJ-3 pass, UJ-4 pass, UJ-5 pass (røyktest 1 passed), UJ-6 pass, UJ-7 **fail (delvis rettet)**.
- BI-1 (resolved-with-caveat): ekte modell ga ikke drillen som neste steg på grep-spørsmålet. Rettet i `chat/service.py` + felles `mock_chat.not_measured_text` med 5 nye tester (commit `7fa07c9`). To promptvarianter for å sitere måling og impact-frame brøt SM-13 mot ekte modell og ble tilbakestilt.
- Tester: coach 488 passed, hele backend 1910 passed / 54 skipped, SM-13 ekte modell 3 av 3 med endelig kode (ca. USD 0,022 totalt).
- Rapport, issue og manual checks committet i `859a05a`. Stackene stoppet (`docker compose stop`), de 28 eldre dev-klippene satt tilbake til `pending`, testkontoer slettet, `D:/tmp-aicoach` slettet.

### Åpne punkter
- UJ-1 på ekte mobil på samme Wi-Fi (filme, sende fra mobilnettleser, lese resultat og chat).
- Ekte lavt-bånd-verifisert feil med «film bedre»-lenken (sett bare på modifisert respons).
- Spill to klipp fra svingbiblioteket på mobil.
- Review BI-1: chat-svaret på «why does it feel…» siterer aldri impact-frame (mock og ekte modell); `not_measured_with_drill`-teksten mangler «ask a coach».
- Review: UJ-1 og UJ-7 i PRD forutsetter verifisert early extension, som ikke kan skje etter 8.4 — omformuler eller re-verifiser.
- Fjern stoppet compose-prosjekt `aicoach-uj5` (containere + volumer).
