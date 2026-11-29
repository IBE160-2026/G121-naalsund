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
- **Lang demovideo:** første overføring var kuttet til 9,1 s; ny overføring av samme opptak (IMG_3378) var 16,6 s. Klippet uten omkoding til 14,51 s (0,442–14,942 s) → `AIcoach-eval-data/Lang demovideo/lang-demo-14_5s.MP4`: 120 fps, rotasjon beholdt, uten lyd og uten GPS/metadata. Originalen ligger i `AIcoach-eval-data/_originaler/`.
- Øvrige videoer er bare 1,5–2,5 s lange, men inneholder hele svingen; brukeren har bekreftet at de ikke trenger å være lengre.
- **Fordelt tilfeldig** (Python `random.Random(20261129)`, trekk innen hver serie) i `AIcoach-eval-data/tuning/` (9: EE 3359/3362, LoP 3365/3366, OTT 3353/3356, sway 3371/3372, ren 3373) og `evaluering/` (17), lang demo i `ekstra/`. Undermapper per serie i kebab-case; `kort sving`, `Under plan` og `Face-on` omdøpt uten mellomrom. Full liste i `AIcoach-eval-data/fordeling.md`.

### Åpne punkter
- Alternativ B bryter PRD-ens SM-1 (≥4 evalueringsklipp per feil) og minimumstallene i Story 2.3: kjør `bmad-correct-course` for å endre suksessmålene og Story 2.3 før motoren bygges.
- Merk videoene (feil + bildenummer for address/top/impact) i `eval/labels.yaml` etter fordelingen i `fordeling.md` (Story 2.3).
- Lang demovideo har en øvingsbevegelse ved ca. 3,2 s; sjekk i Story 8.1 at motoren ikke avviser den som «more than one swing», ellers film ny 14–15 s video uten øvingsbevegelse.
- Spike/motor (Story 2.1/2.4): bruk rotasjonen (−90) fra videoen og nominell fps (120), ikke snitt-fps, ellers får alle iPhone 4K120-klipp lav-fps-advarsel og aldri «høy» konfidens.
- Story 8.1: fjern GPS/metadata fra sample-klipp før de committes i det offentlige repoet.
