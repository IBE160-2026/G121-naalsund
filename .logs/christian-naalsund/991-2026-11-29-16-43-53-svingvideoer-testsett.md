# Svingvideoer til testsettet

## 2026-11-29 kl. 16:43 — Christian Naalsund

### Oppgave
Avklare hva testvideoene (Story 2.3) innebærer, lage en filmeliste for rangen, og sjekke at de filmede svingvideoene er slik de skal være før de deles i tuning- og evalueringssett.

### Plan
- `bmad-help`: planleggingen er ferdig (sprint-status committet i `c114029`), neste steg er `bmad-build` på Story 1.1.
- Forklart testsettet: brukerens egne svinger med feil laget med vilje, merket med fasit; tuning og evaluering må være disjunkte; proffsvinger kan ikke erstatte feilsvingene (bare rene eksempler / GolfDB til hendelser, og bryter NFR-8).
- Brukeren valgte **alternativ B** (redusert sett, 27 videoer): 9 serier – EE 5, LoP 5, OTT 5, sway 4, ren 3, annen feil 2, lang demovideo 1, utenfor bildet 1, face-on 1. Fordeles etterpå: tuning 9, evaluering 17, ekstra 1.
- Filmeliste publisert som privat artifact med avkrysning og PDF: https://claude.ai/artifact/AZP8E4MbKU4RTknG3J3ruG (versjon 2, sortert etter serier).
- Sjekk av videoene: PyAV-probe (fps, varighet, tidsstempler, metadata), bildeark fra hver video, Git-status.

### Resultat
- **Videoene (filmet 2026-11-27, iPhone 16 Pro):** 27 stk. i 9 mapper, antall stemmer med listen. 4K (3840×2160) HEVC, nominelt 120 fps; de første bildene i hver video er 60 fps (snitt 101–119 fps). Stående opptak (rotasjon −90). DTL fra samme kameraposisjon, hele kropp og kølle i bildet, godt lys, bare brukeren. Face-on og utenfor bildet er riktige. «Andre svingfeil» = under plan + kort sving.
- **Flyttet ut av repoet:** `Svingvideoer/` (1,1 GB, utracket, ikke ignorert, i et **offentlig** repo, med GPS i metadata) flyttet til `D:\IBE160 Prog m KI\AIcoach-eval-data\` (utenfor Git, jf. `EVAL_DATA_DIR`/AD-24).
- **`.gitignore`:** ignorerer `Svingvideoer/` og alle `*.mp4`/`*.mov` (begge kasus), med unntak for `samples/` (Story 8.1). Ikke committet.
- **Lang demovideo:** første overføring var kuttet til 9,1 s; ny overføring av samme opptak (IMG_3378) var 16,6 s. Klippet uten omkoding til 14,51 s (0,442–14,942 s) → `AIcoach-eval-data/ekstra/lang-demo-14_5s.MP4`: 120 fps, rotasjon beholdt, uten lyd og uten GPS/metadata. Originalen ligger i `AIcoach-eval-data/_originaler/`.
- Øvrige videoer er bare 1,5–2,5 s lange, men inneholder hele svingen; brukeren har bekreftet at de ikke trenger å være lengre.
- **Fordelt tilfeldig** (Python `random.Random(20261129)`, trekk innen hver serie) i `AIcoach-eval-data/tuning/` (9: EE 3359/3362, LoP 3365/3366, OTT 3353/3356, sway 3371/3372, ren 3373) og `evaluering/` (17), lang demo i `ekstra/`. Undermapper per serie i kebab-case; `kort sving`, `Under plan` og `Face-on` omdøpt uten mellomrom. Full liste i `AIcoach-eval-data/fordeling.md`.

### Åpne punkter
- Alternativ B bryter PRD-ens SM-1 (≥4 evalueringsklipp per feil) og minimumstallene i Story 2.3: kjør `bmad-correct-course` for å endre suksessmålene og Story 2.3 før motoren bygges.
- Merk videoene (feil + bildenummer for address/top/impact) i `eval/labels.yaml` etter fordelingen i `fordeling.md` (Story 2.3).
- Lang demovideo har en øvingsbevegelse ved ca. 3,2 s; sjekk i Story 8.1 at motoren ikke avviser den som «more than one swing», ellers film ny 14–15 s video uten øvingsbevegelse.
- Spike/motor (Story 2.1/2.4): bruk rotasjonen (−90) fra videoen og nominell fps (120), ikke snitt-fps, ellers får alle iPhone 4K120-klipp lav-fps-advarsel og aldri «høy» konfidens.
- Story 8.1: fjern GPS/metadata fra sample-klipp før de committes i det offentlige repoet.

## 2026-11-29 kl. 17:19 — Christian Naalsund

### Oppgave
Legge inn en proffsving og en tredje ren sving i testsettet, og kjøre `bmad-correct-course` slik at PRD, epics og arkitektur passer med det filmede testsettet (alternativ B).

### Plan
- Proffsvingen (skjermopptak fra sosiale medier) sjekket: sakte film, 60 fps, statuslinje/kommentarfelt i bildet, tredjeperson → brukeren valgte å legge den som ekstra, ikke i noe sett.
- Brukerens forslag: tredje rene evalueringsvideo klippet fra originalen av lang demovideo, uten øvingsbevegelsen.
- `bmad-correct-course` i batch-modus: [sprint-change-proposal-2026-11-29.md](../../docs/_bmad-output/planning-artifacts/sprint-change-proposal-2026-11-29.md). Brukerens valg: SM-1 minst 2 av 3, SM-2 uendret (2 av 3, siden det nå er 3 rene), over the top beholdes uten bytte til sway.

### Resultat
- `AIcoach-eval-data/ekstra/pro-referanse/pro-referanse.MP4` (kopi fra Nedlastinger) og `evaluering/ren/lang-demo-sving.MP4` (5,402–11,402 s av IMG_3378, 6,0 s, 120 fps, uten lyd/metadata, én sving). Evaluering nå 18, tuning 9. `fordeling.md` oppdatert.
- Endringsforslaget er godkjent og lagt inn (alle 25 erstatninger traff nøyaktig én gang):
  - `docs/prd/prd.md`: revisjon 2026-11-29, §10-innledning, SM-1 (2 av 3), SM-3 (2 klipp), merknad om lite utvalg, §4.4 Notes (over the top beholdes; omarbeides på tuningsettet hvis 0 av 2), ordliste/§4.5/§8.1, OQ4 og OQ7 løst.
  - `epics.md`: verifiseringsmål, AR-20, AR-34, AR-35, Story 2.1, 2.3, 2.4, 2.11, 2.12, 8.1, 8.4 og 8.5.
  - `ARCHITECTURE-SPINE.md`: AD-15 fps = median bildeintervall, `t_ms` fra tidsstempler; AD-14; AD-11-merknad; tabellen over utsatte punkter. `setup-guide.md` §8 punkt 4. `.memlog.md`: beslutningslinje.
- Grep: ingen «at least 4» klipp, 75 %-mål eller `avg_frame_rate`-regel igjen. `sprint-status.yaml` uendret. Planendringene og `.gitignore` er ikke committet.

### Åpne punkter
- Sjekk over the top på de 2 tuningvideoene innen 2026-12-01 (Story 2.12); finnes den i 0 av 2, omarbeid håndbanemålingen på tuningsettet.
- Proffreferansen kan kjøres uformelt gjennom motoren når den finnes (falske feil på en teknisk god sving?); teller ikke i rapporten.

## 2026-11-29 kl. 20:35 — Christian Naalsund

### Oppgave
Merke testvideoene i `eval/labels.yaml` (Story 2.3): feiltype og bildenummer for address, top og impact. Brukeren valgte bort egen sikkerhetskopi (originalene ligger på mobilen) og ba om å vente med byggingen.

### Plan
- Feiltype fra serie-mappen; annen feil som frie nøkler `short_backswing` og `under_plane`; face-on og utenfor bildet som `expect: rejection`.
- Hendelser fra bildene (PyAV), aldri med motorens håndleddsheuristikk: impact = siste bilde med ballen i ro og køllehodet ved ballen; top = minst bevegelse i overkroppen/hendene 15–60 bilder før impact; address = siste bilde før køllehodet forlater ballen.
- Forkastet underveis: ballposisjon-ROI (feilet på 3 klipp), hudfarge for hendenes høyeste punkt (fanget kølleskaftet / traff vinduskanten).

### Resultat
- **`eval/labels.yaml`** (ny, ikke committet): 27 klipp, tuning 9 og evaluering 18 (3 EE, 3 LoP, 3 OTT, 2 sway, 3 rene, 2 andre feil, 2 avvisning). Validert: antall per split/feil, address < top < impact for alle, alle filer finnes i `EVAL_DATA_DIR`.
- Impact kontrollert bilde for bilde for alle 25 svingklipp. Nedsving 33–44 bilder (~0,3 s), baksving 63–107 bilder.
- Top og address er bildebaserte forslag med stikkprøver (±3 bilder for top); 5 klipp har address ved klippstart (0–5) fordi takeaway starter nesten med en gang.
- Kontrollstriper per klipp (address/top/impact, merket bilde i gult): `D:\IBE160 Prog m KI\AIcoach-eval-data\_merking\`.

### Åpne punkter
- Verifiser top (og helst address) i `eval/labels.yaml` mot stripene i `AIcoach-eval-data\_merking\` før Story 2.11 måler toleransene (top ±2 bilder); særlig sway-klippene og klippene med address ved klippstart.
- `backend/tests/engine/test_labels.py` (Story 2.3) skrives når byggingen starter.


## 2026-11-29 kl. 23:48 — Christian Naalsund

### Oppgave
Committe og pushe alt arbeidet fra økten.

### Plan
- To commits på `main` (gruppens vanlige flyt), deretter push til origin.
- `planning-artifacts/.working/` holdt utenfor, som før: subagent-utkast som allerede er flettet inn i `epics.md`.

### Resultat
- `018f07f` Ignore swing clips outside samples/ (`.gitignore`).
- `0863c8f` Apply sprint change 2026-11-29: PRD, epics, spine, setup-guide, memlog, `sprint-change-proposal-2026-11-29.md` og `eval/labels.yaml`.
- Pushet `c114029..0863c8f` til origin/main, inkludert de tidligere loggcommitene. `git ls-files` viser ingen videofiler i repoet.

### Åpne punkter
Ingen nye.
- Senere samme dag: brukeren valgte å beholde `planning-artifacts/.working/stories/` (subagent-utkastene til epics) for historikken; committet og pushet. Punktet om å slette dem er lukket i `issues.md`.


## 2026-11-30 kl. 15:54 — Christian Naalsund

### Oppgave
Sprintstatus, og deretter brukerens egen kontroll av top- og address-bildene i `eval/labels.yaml` mot kontrollstripene i `AIcoach-eval-data/_merking/` (Story 2.3, før Story 2.11).

### Plan
- `bmad-sprint-planning` (status): 63 stories i backlog, ingen risikoer fra skriptet; anbefalt neste steg `bmad-build` på Story 1.1.
- Forklart at fasiten må kontrolleres av forfatteren selv (ikke av bygget), og at `test_labels.py` bare sjekker format, antall og rekkefølge.
- Åpnet de 25 stripene; brukeren gikk gjennom dem og meldte rettelsene.

### Resultat
- **`eval/labels.yaml`** (ikke committet): impact flyttet +1 bilde på alle 25 svingklipp (brukeren: impact var ett bilde for tidlig på alle). Address rettet på IMG_3366 (0 → 6) og IMG_3355 (0 → 6). IMG_3361 og IMG_3370: svingen starter før bilde 0, address står som 0 og merkes «takeaway before clip start» (holdes utenfor address-toleransen i Story 2.11). IMG_3369 address og top godkjent. Top godkjent på alle klipp utenom sway.
- Sway-klippene (3370–3372) er ikke kontrollert: sway er reserve og brukes ikke nå.
- Header oppdatert: ny impact-definisjon (bildet etter siste bilde med ballen i ro), forfatterkontroll 2026-11-30.
- Validert med PyYAML: 27 klipp, 25 med hendelser, address < top < impact for alle, antall per split/feil uendret.
- `issues.md`: punktet om å verifisere top/address lukket.

### Åpne punkter
- Story 2.11: hold IMG_3361 og IMG_3370 utenfor address-toleransen (svingen starter før klippet).
- Verifiser top/address på sway-klippene (IMG_3370–3372) hvis sway tas i bruk.
- Kontrollstripene i `_merking/` viser de gamle bildene (impact −1, gamle address på 3366/3355); lag dem på nytt hvis de skal brukes igjen.
- Senere samme dag: `eval/labels.yaml` committet (`e5bfb2a`) og pushet til origin/main sammen med loggcommitene.
