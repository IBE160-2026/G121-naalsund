# Story 4.11 — resultat på mobil og smal laptop

## 2026-12-05 kl. 22:52 — Christian Naalsund

### Oppgave
Bygge Story 4.11 («Read my result on the phone at the range and on a narrow laptop») med `bmad-build-auto`, uten menneske i løkka: resultatet skal kunne leses på mobilen mellom slagene og på en smal laptop.

### Plan
- Spec: [spec-4-11-read-result-phone-narrow-laptop.md](../../docs/_bmad-output/implementation-artifacts/spec-4-11-read-result-phone-narrow-laptop.md).
- Kun frontend: egen rekkefølge under 768 px, «Next: what to practise»-rad, mobil verdict-kort med to nøkkelbilder, bibliotekstatus i toppfeltet; tester, review med fire lag, nettlesersjekk (D12) i mock-modus.

### Resultat
- Commit `945c2329ade2de0fe11bf1dbb82090a1d2026867` på `epic-4`.
- Under 768 px: verdict → «Next: what to practise · 1 drill · 1 mobility» (ruller til øvelseskortet og fokuserer overskriften) → forklaring → øvelser → Also checked → årsakskjede → observasjon; hoppebrikkene følger samme rekkefølge. Verdict-kortet viser verdien i 40 px og feilens to nøkkelbilder (åpner det store bildet; brytes under verdien på 320 px). Toppfeltet viser tittel, meta, bibliotekstatus og Evidence-brikken; sideoverskriften er bare en skjult h1 der.
- Smal laptop (header-brikke før bibliotekstatus, 408 px skuff, ≡-meny, 640 px tråd) fantes fra før og er nå låst med tester og nettlesersjekk.
- Review: 26 funn (lav 12, falske 14); 6 lave rettet (bl.a. seksjonene beholder tilstand når bredden krysser 768 px), ingen utsatt.
- Verifisering: `tsc` rent; Vitest 59 filer / 1116 tester. Nettleser 390/320/1200/900 med `early-extension/IMG_3359.MOV`; 4 skjermbilder. Alt stoppet etterpå (`docker compose stop`).

### Åpne punkter
- Test på ekte mobil på Wi-Fi (Safari/Chrome), inkludert å lukke skuffen ved å sveipe ned.
- Sjekk resultatet med tekst på 200 % på mobilen.
- Sjekk mobilresultatet med skjermleser (skjult h1, «Next»-raden).
- Godkjenn visuelt mobil verdict-kort, «Next»-rad og rekkefølge mot mockup 03 [review].
- Slett testkontoen d12-411-a@example.com fra dev-databasen.
