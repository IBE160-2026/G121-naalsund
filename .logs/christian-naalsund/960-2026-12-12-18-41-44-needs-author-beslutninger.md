# Needs author-beslutninger etter autonom bygging

## 2026-12-12 kl. 18:41 — Christian Naalsund

### Oppgave
Startet med `bmad-help` for å se hvor prosjektet står (alle 63 stories og 8 epics er ferdige), og gikk deretter gjennom «Decisions marked needs author» i `autonomous-run-summary.md`, ett punkt om gangen.

### Plan
- Kilde: [autonomous-run-summary.md](../../docs/_bmad-output/implementation-artifacts/autonomous-run-summary.md), med grunnlag fra `docs/evaluation/summary-sm1-sm6.md`, `grounding-sm7-sm13-2026-12-08.md`, `blocked-issues.md` og PRD §4.4.
- Punkt 2 (eksaminatorsti) og 8 («New swing» etter resultat) hoppes over, fordi et annet vindu jobber med README, `samples/README.md` og `NewSwing.tsx`. De filene er ikke rørt.

### Resultat
- 1 FR-9-nedgradering: **godtatt**. Early extension og loss of posture forblir `possible_only`, og bare over the top kan verifiseres.
- 3 BI-1-ordlyd (grep-avvisning uten «ask a coach about grip», fire setninger fra ekte modell): **godtatt som det er**.
- 4 PRD-ordlyd UJ-1/UJ-7: **PRD står**, og avviket forklares i kursrapporten.
- 5 SM-7 på ekte modell (2 av 5): **godtatt**. Rapporteres som fail på ekte modell og pass i mock, med maltekst-fallback som sikkerhetsnett.
- 6 mild chattest mot ekte modell (6.3): **godtatt**, siden SM-13 er den strenge sjekken.
- 7 slette-analyse-tekst: **skal rettes** (ikke bygget ennå).
- 9 speed-15s-bånd: **README skal rettes til medium**, i vinduet som alt redigerer `samples/README.md`.
- Beslutningene står i `autonomous-run-summary.md`, og punkt 1 også i `manual-checks.md`. Disse to filene er ikke committet.
- `issues.md`: lukket punktene om FR-9, SM-7, BI-1, PRD UJ-1/UJ-7, chattesten og slette-tekst-avgjørelsen.

### Åpne punkter
- Slette-analyse-arket: vis setningen om svingbiblioteket bare når klippet fortsatt finnes.
- Kursrapporten: forklar FR-9-nedgraderingen, PRD-avviket for UJ-1/UJ-7 og SM-7 fail på ekte modell.
- Needs author 2, 8 og 10 og review-listen gjenstår (står allerede i `issues.md`). speed-15s-rettingen står også der.
