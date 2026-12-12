# Story 3.4 — gjenoppretting og retry

## 2026-12-04 kl. 14:48 — Christian Naalsund

### Oppgave
Implementere Story 3.4 etter spec-en `docs/_bmad-output/implementation-artifacts/spec-3-4-recover-stuck-crashed-analyses-retry-failed.md`: en analyse som henger skal stoppes av en tidsgrense, `running`-rader etter en omstart skal bli `failed`/`restart`, og en `failed` analyse skal kunne kjøres på nytt.

### Plan
- Plandokument: spec-en over (eneste sannhetskilde), med kontekst fra `epic-3-context.md` og `autonomous-build-decisions.md`.
- Worker: frist `ANALYSIS_TIMEOUT_SECONDS` fra claim; ved utløp drepes poolen, ny pool lages, først deretter `failed`/`timeout`. Én felles logglinje for alle feil.
- `repo_system.fail_running_on_startup` + `startup.fail_running_analyses` i lifespan mellom sweep og worker.
- `POST /api/analyses/{id}/retry` med én betinget UPDATE; 409 `retry_not_allowed` / 404.
- Tester (worker, ny `test_analysis_recovery.py`, pg), regenerere OpenAPI/typer, D12-nettlesersjekk.

### Resultat
- Endret: `backend/app/core/errors.py`, `main.py`, `modules/swings/{models,repo,repo_system,startup}.py`, `modules/swings/analysis/{worker,service,routes}.py`; tester `tests/swings_stub_engine.py` (`hanging`, `warm`), `test_analysis_worker.py`, ny `test_analysis_recovery.py`, `test_pg.py`; `frontend/openapi.json` og `schema.d.ts` regenerert; D2-linje i `manual-checks.md`; Verification Result i spec-en.
- `uv run pytest -q`: 971 passed, 34 skipped. `lint-imports`: 4 kept. `pytest -m pg`: 11 passed. Frontend: `npm test` 531 passed, `tsc` og `build` rene.
- Nettlesersjekk (playwright-cli, 1344×900): drepte uvicorn midt i `pose` → `failed`, `pose` stopped, logglinje `error=restart step=pose exc=none`; retry → 200 `queued` → `result`; ny retry → 409; uten header → 403. Skjermbilder i `screenshots/3-4-recover-stuck-crashed-analyses-retry-failed/`.
- Koden er ikke committet (orkestratoren committer storyen).

### Åpne punkter
- Slett testkontoen `d12-34-1796391961481@example.com` fra dev-databasen (også ført i `manual-checks.md`).
