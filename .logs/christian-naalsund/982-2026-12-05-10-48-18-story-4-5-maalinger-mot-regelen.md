# Story 4.5: målinger mot regelen i Evidence-panelet

## 2026-12-05 kl. 10:48 — Christian Naalsund

### Oppgave
Bygge Story 4.5 fra epics.md autonomt med `bmad-build-auto`: spilleren skal se den avgjørende målingen på en linjal mot regelterskelen, med bånd, de andre målingene og klippsjekkene ett trykk unna, i Evidence-panelet/skuffen/brettet.

### Plan
- Spec: [spec-4-5-check-each-measurement-against-its-rule-evidence-panel.md](../../docs/_bmad-output/implementation-artifacts/spec-4-5-check-each-measurement-against-its-rule-evidence-panel.md).
- Motoren legger korte visningsstrenger for linjalen på hver måling (`ruler`, valgfritt felt, ingen skjemaversjon-bump), siden frontend ikke formaterer tall (AD-9).
- Delt `MeasurementCard`, `ThresholdRuler`, `MeasurementValue` (band påkrevd), disclosure-rader; resultatseksjon i panel/skuff/brett; plassholdere ved kald last og feillinje ved lastefeil.
- Implementering i subagent, fire review-lag, patcher, nettlesersjekk (D12) i mock-modus.

### Resultat
- Commit `4f1f739` på `epic-4` (ikke pushet).
- Backend 1303 passed / 39 skipped, lint-imports 5 kept; frontend eslint rent, Vitest 828/828, `tsc` rent.
- Review: 28 funn (0 høy, 1 middels, 15 lave, 12 falske); patchet: fokus beholdes når man velger en rad under «n more measurements», tester for 409/401 og brettets feillinje, enhetslista i `unit_line`.
- Nettlesersjekk bestått på 1344×900, 1100×900 (skuff) og 390×844 (brett), pluss lastefeil med «Try again»; skjermbilder i `screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/`.

### Åpne punkter
- Godkjenn Evidence-resultatseksjonen visuelt mot `mockups/04-result.svg` og ta stilling til [review]-punktene i specen (linjal-strenger fra motoren, fem klippsjekker, resterende nøkkelbilder etter klippsjekkene, ny legende-tekst, eldre resultater uten linjal).
- Sjekk resultatseksjonen med skjermleser.
- Sjekk 200 % tekst i panel, skuff og brett.
- Slett testkontoen d12-45-a@example.com fra dev-databasen.
