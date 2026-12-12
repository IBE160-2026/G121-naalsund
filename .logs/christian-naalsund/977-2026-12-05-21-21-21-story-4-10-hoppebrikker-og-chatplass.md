# Story 4.10 — hoppebrikker og plassen til coach-chatten

## 2026-12-05 kl. 21:21 — Christian Naalsund

### Oppgave
Bygge Story 4.10 («Jump through a long result and see where the coach chat will go») med `bmad-build-auto`, uten menneske i løkka: «Jump to»-brikker gjennom et langt resultat, og den deaktiverte chatboksen der chatten kommer i Epic 6.

### Plan
- Spec: [spec-4-10-jump-chips-composer-placeholder.md](../../docs/_bmad-output/implementation-artifacts/spec-4-10-jump-chips-composer-placeholder.md).
- Backend: `chat_enabled` (= `FEATURE_CHAT`) i `GET /api/config`. Frontend: `JumpChips`, skjulte fokus-overskrifter i seksjonene, `ResultComposer`; tester, review med fire lag, nettlesersjekk (D12) i mock-modus.

### Resultat
- Commit `059a914` på `epic-4`.
- Klebrig «Jump to»-rad under sideoverskriften: Verdict · Why · Practise · Also checked (én per feil med feilnavnet ved flere, bare «Verdict» uten verifisert feil, aldri «Ask the coach»). Klikk ruller til seksjonen (uten animasjon ved redusert bevegelse) og flytter fokus til overskriften; den mørke brikken følger rullingen.
- Den deaktiverte chatboksen står sist i resultatet bare når `chat_enabled` er true.
- Review: 27 funn (medium 2, lav 14, falske 11); 7 rettet (bl.a. aktiv brikke etter hopp, beregning ved oppstart), 1 utsatt (`NewSwing` viser chatboksen også når chat er av).
- Verifisering: pytest 1310 grønne / 39 hoppet over; `tsc` rent; Vitest 58 filer / 1068 tester. Nettleser 1344/390/320 med `early-extension/IMG_3359.MOV` og `ren/IMG_3373.MOV`, og med `FEATURE_CHAT=false`; 4 skjermbilder. Alt stoppet etterpå (`docker compose stop`).

### Åpne punkter
- Sjekk hoppebrikkene og overskriftene med skjermleser.
- Sjekk hopp med redusert bevegelse slått på i OS-et.
- Sjekk i ekte nettleser at klikket brikke forblir mørk etter litt rulling (rettelsen etter review er bare testet i jsdom).
- Godkjenn visuelt: klebrig rad, rekkefølge ved to feil, én «Verdict»-brikke uten feil, `chat_enabled` lagt til nå [review].
- Epic 6: skjul chatboksen på `/swing/new` når `chat_enabled` er false.
- Slett testkontoen d12-410-a@example.com fra dev-databasen.
