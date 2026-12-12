# Story 4.9 — også sjekket, observasjon og ingen-feil-svar

## 2026-12-05 kl. 20:31 — Christian Naalsund

### Oppgave
Implementere Story 4.9 («See what else was checked, the unverified observation and the no-fault answer») etter specen, som eneste kilde. Resultatet skal vise de andre feilene motoren sjekket, den ubekreftede observasjonen og et ordentlig «ingen verifisert feil»-svar.

### Plan
- Spec: [spec-4-9-see-what-else-checked-observation-no-fault.md](../../docs/_bmad-output/implementation-artifacts/spec-4-9-see-what-else-checked-observation-no-fault.md).
- Bare frontend: `StatusChip` i `shared/ui/`, nye komponenter og rene hjelpere i `modules/result/`, ny fixture, tester, nettlesersjekk (D12) i mock-modus.

### Resultat
- **Nytt:** `shared/ui/status-chip.tsx` (possible / not-found), `modules/result/AlsoChecked.tsx`, `ObservationCard.tsx` (stiplet 5 4 SVG-ramme, radius 14, bånd alltid low), `NoFaultMessage.tsx` (tittel, coach-linje, «Checked:»-linje), `also-checked.test.tsx`.
- **Endret:** `ResultView.tsx` (rekkefølge: verdict → forklaring → why/practise → Also checked → observasjon; uten verifisert feil: coach-melding → observasjon → forklaring), `select.ts` (`otherFaults`, `alsoCheckedRowOf`, `checkedLine`), `copy.ts` (+ `ui_copy`-likhet i `copy.test.ts`), fixture `verifiedWithPossibleAndObservation`, én ny SwingThread-test (rad-pin lyser E4 i panelet).
- **Verifisering:** `tsc` rent; `npm run test` eslint rent, 57 filer / 1022 tester grønne (+1 SwingThread-test etterpå, grønn). Nettleser 1344/390/320 med `early-extension/IMG_3359.MOV` (Also checked med possible + not found, pin → panel) og `ren/IMG_3373.MOV` (ingen feil, Checked-linje); ingen horisontal rulling; 3 skjermbilder. Resultat lagt inn i specen.
- Ukommittert (orkestratoren committer storyen).

### Åpne punkter
- Observasjonskortet er bare dekket av Vitest: ingen tuning-klipp ga en observasjon; godkjenn det visuelt i et ekte resultat.
- Gå gjennom Also checked og ingen-feil-meldingen med skjermleser.
- Slett testkontoen d12-49-a@example.com fra dev-databasen.
