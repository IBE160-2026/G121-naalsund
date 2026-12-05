# Story 4.8 — årsakskjede og øvelser

## 2026-12-05 kl. 20:17 — Christian Naalsund

### Oppgave
Bygge Story 4.8 («See why the fault happens and what to practise») fra `epics.md` med `bmad-build-auto`, uten menneske i loopen, på grenen `epic-4`. Resultatet skulle vise feilkjeden (årsak → mekanisme → feil) og én drill + én mobilitetsøvelse per verifisert feil.

### Plan
- Spec: [spec-4-8-see-why-fault-happens-what-to-practise.md](../../docs/_bmad-output/implementation-artifacts/spec-4-8-see-why-fault-happens-what-to-practise.md).
- Bare frontend: motoren leverte allerede `chain`, `drill` og `mobility` (med `notice` fra `rules.yaml`).
- Implementasjon ved subagent, fire review-lag, patcher, nettlesersjekk (D12) i mock-modus.

### Resultat
- Commit `8146e70` på `epic-4` (ikke pushet). HALT-status `done`.
- **Ny i `modules/result/`:**
  - `ChainCard.tsx`: «Why»-seksjon med coach-intro, kjedekort (Likely cause stiplet 5 4 → Mechanism → Fault · verified), verdi, pins og bånd per lenke, og legenden under.
  - `ExerciseCard.tsx`: «Practise»-seksjon med drill og mobilitet, og den faste medisinske merknaden fra resultatet (aldri hardkodet).
  - Per verifisert feil i samme rekkefølge som verdict-kortene, etter forklaringsraden. Ingenting for mulige feil, observasjoner eller «ingen feil».
- Review: 25 funn (0 high, 0 medium, 13 low, 12 false); 3 low patchet (likely-lenker stiples, legenden bare med stiplet lenke, en blank linje).
- **Verifisering:** `tsc` rent; Vitest 988 grønne, eslint rent. Nettleser 1344/390/320: venstre→høyre på desktop, stablet på telefon, ingen horisontal rulling, 4 skjermbilder.

### Åpne punkter
- Gå gjennom Why- og Practise-seksjonene med skjermleser.
- Visuell godkjenning og tekstgjennomgang: kjede- og øvelseskortet, og de to intro-linjene fra mockupen ([review] i specen).
- Slett testkontoen d12-48-a@example.com fra dev-databasen.
