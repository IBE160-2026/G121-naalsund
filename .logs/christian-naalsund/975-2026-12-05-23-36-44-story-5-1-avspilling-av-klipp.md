# Story 5.1 — avspilling av klipp etter analysen

## 2026-12-05 kl. 23:36 — Christian Naalsund

### Oppgave
Bygge Story 5.1 («Make every clip playable after its analysis») med `bmad-build-auto`, uten menneske i løkka: hvert opplastet klipp (også HEVC fra iPhone, avviste og feilede analyser) skal kunne spilles av på mobil og laptop etter analysen.

### Plan
- Spec: [spec-5-1-make-every-clip-playable-after-analysis.md](../../docs/_bmad-output/implementation-artifacts/spec-5-1-make-every-clip-playable-after-analysis.md); epic-kontekst [epic-5-context.md](../../docs/_bmad-output/implementation-artifacts/epic-5-context.md).
- Kun backend: transkoding som after-terminal-hook (ffmpeg → H.264 `playback.mp4` + `thumb.jpg`, H.264-original som reserve), oppsamling av `pending`-klipp ved oppstart før workeren tar jobber, `GET /api/clips/{id}/video` (Range) og `/thumb`; tester, review med fire lag, nettlesersjekk (D12) i mock-modus.

### Resultat
- Commit `a6f6b86` på `epic-5` (ikke pushet).
- Ny `backend/app/modules/swings/library/` (playback, service, routes); `repo.py`/`repo_system.py`/`startup.py`/`main.py`, nye feilkoder `playback_not_ready`, `playback_unavailable`, `range_not_satisfiable`; `worker.py` uendret, ingen migrasjon. OpenAPI og frontend-typer regenerert.
- Review: 30 funn (høy 1, lav 21, falske 4, kanskje-falske 4). Den høye rettet: kopien var 4K/120 fps (H.264 nivå 6.0, og et 15 s klipp ville trolig gått over 120 s-grensen) — nå maks 1920 px langside, maks 60 fps, High-profil. 10 lave rettet (kansellering venter på at ffmpeg drepes, OSError → 409, `thumb=yes|no` i logg, flere tester). 1 utsatt (filhåndtak ved frakobling), 18 avvist med begrunnelse.
- Verifisering: backend-pytest grønn (1355 bestått før patcher, alt bestått etter), `lint-imports` 5 kept, `pytest -m pg` 11 bestått, Vitest 1116 / `tsc` rent. Nettleser: ekte iPhone-klipp (HEVC 4K 120 fps, rotert) → resultat → `/api/clips/{id}/video` spilles av oppreist i Chromium, thumbnail 320 px, 206/416/404 riktige; 2 skjermbilder. Patchet kommando sjekket på samme klipp: 1080×1920, 60 fps, nivå 4.2.
- Funn under D12: oppsamlingen ved oppstart satte 28 eldre dev-klipp til `failed` (originalene lå i en annen `DATA_DIR`); de ble satt tilbake til `pending` i dev-databasen.
- Alt stoppet etterpå (uvicorn, `next dev`, `docker compose stop`). En gammel spawn-prosess fra en tidligere økt (startet 21:09) ble latt være.

### Åpne punkter
- Test avspilling på ekte mobil (iOS Safari, Android Chrome) når Story 5.4s klippside finnes.
- Mål transkodingstid for et fullt 15 s 4K 120 fps HEVC-klipp (skal gi `outcome=ready`, ikke timeout); review anbefaler oppfølging på dette.
- Ved neste ekte oppstart: de 28 dev-klippene som ble satt tilbake til `pending` transkodes før workeren tar nye jobber.
- Utsatt fra review: mulig åpent filhåndtak når klienten kobler fra midt i videostrømmen (Windows-lås mot sletting i Story 5.5).
- Slett testkontoen d12-51-a@example.com fra dev-databasen.
