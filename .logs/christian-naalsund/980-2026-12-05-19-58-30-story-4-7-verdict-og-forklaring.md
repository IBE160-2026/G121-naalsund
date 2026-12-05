# Story 4.7 — verdict, følelsesbilde og full forklaring

## 2026-12-05 kl. 19:58 — Christian Naalsund

### Oppgave
Bygge Story 4.7 («Read the verdict, the feel cue and the full explanation») fra `epics.md` med `bmad-build-auto`, uten menneske i loopen, på grenen `epic-4`. Det foreløpige verdict-sammendraget fra 4.6 skulle erstattes av verdict-kortet, med bare inline-markup i den siterte verdien.

### Plan
- Spec: [spec-4-7-read-verdict-feel-cue-full-explanation.md](../../docs/_bmad-output/implementation-artifacts/spec-4-7-read-verdict-feel-cue-full-explanation.md).
- Resultatet manglet lead-linje, feel cue og film-better-tekst. Derfor snapshotter motoren dem nå fra `rules.yaml` som valgfrie felt (samme mønster som `ruler` i 4.5).
- Implementasjon ved subagent (avbrutt to ganger av bruksgrensen, så gjenopptatt), fire review-lag, patcher, nettlesersjekk (D12) i mock-modus.

### Resultat
- Commit `e52f798` på `epic-4` (ikke pushet). HALT-status `done`.
- **Ny `modules/result/`:**
  - Per verifisert feil, sortert høy → lav: coach-lead med båndfrase.
  - Ved lavt bånd også en film-better-linje med lenke til filmeguiden.
  - Delt verdict-kort med 46px verdi og «rule: …»; verdiknappen har bare `<span>`-er.
  - Følelsesbilde (feel cue) som siterer impact-rammen.
  - Sammenslått «Read my full explanation · n words» med «Mock mode»-merke.
- **Header:** meta «Analysed in n s · f fps · down the line» og delt `LibraryStatus` («In your swing library ›» / «Clip deleted»), også ved avvisning.
- **Plassholdere:** stiplede plassholdere ved kald innlasting.
- **Fjernet:** `VerdictSummary` og `citedValueOf`.
- **Backend:** `lead` per feil i `rules.yaml`; valgfrie `FaultItem.lead`/`feel_cue` og `FilmBetter.label`/`detail`; nytt `describe_film_better`.
- Review: 35 funn (0 high, 0 medium, 18 low, 17 false); 6 low patchet. Blant patchene er en test som binder båndfrasene til `rules.yaml`, og et ekte mellomrom i radnavnet.
- **Verifisering:**
  - pytest: 1308 grønne, 39 hoppet over; lint-imports: 5 kontrakter holdt.
  - Vitest: 956 grønne; `tsc` rent.
  - Nettleser 1344/390/320: ingen horisontal rulling, konsollen ren, 3 skjermbilder.

### Åpne punkter
- Gå gjennom verdict-seksjonen med skjermleser (lead, verdiknapp, `[n]`, forklaringsraden).
- Visuell godkjenning og tekstgjennomgang: de tre nye lead-linjene (loss of posture, over the top, sway) i `rules.yaml` og [review]-punktene i specen.
- Slett testkontoen d12-47-a@example.com fra dev-databasen.
