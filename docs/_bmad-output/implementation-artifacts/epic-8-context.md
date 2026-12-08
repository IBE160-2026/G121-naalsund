# Epic 8 Context: The examiner runs AIcoach from the README, and the numbers are in

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make AIcoach ready to hand in during its final week. An examiner with no API keys or paid accounts must be able to go from a fresh clone to a complete mock-mode result by following only the README. The repo gets bundled author sample clips, one automated smoke test of that examiner path, honest evaluation-set success metrics (SM-1 to SM-13), the speed bench on the target laptop, real-model grounding checks when a key is set, and a hand-in rehearsal with a results table. The epic must work when chat is cut (`FEATURE_CHAT=false`) and when the P3 history slice was never built.

## Stories

- Story 8.1: Bundle the author's sample clips
- Story 8.2: Write the README so the examiner can run AIcoach
- Story 8.3: Automate the examiner path as the one Playwright smoke test
- Story 8.4: Run the evaluation set and record SM-1 to SM-6
- Story 8.5: Measure speed on the target laptop and check grounding against the real model
- Story 8.6: Hand in: clean-machine run and the checklist

## Requirements & Constraints

- **Examiner run (mock mode):** `copy .env.example .env` with no edits, `docker compose up --build`, open `http://localhost:8080`, sign up with the consent box ticked, go to New swing, drop `samples/ee-01.mp4`. This must give a full result: verified fault, measurement and confidence band, key frames, fault chain, template explanation with a feel cue, one drill and one mobility exercise with the medical notice, and the "Mock mode" label. The examiner needs no keys, paid accounts or network access to a language model.
- **Samples (overrides the epic ACs):** the clips are the author's own, taken from the **tuning** set: 1 clean swing plus 1 clip for each verified fault (early extension, loss of posture, over the top), plus the long demo `ekstra/lang-demo-14_5s.MP4` unless it is rejected as more than one swing. Strip metadata, GPS and audio (`ffmpeg -map_metadata -1 -an`, without re-encoding where possible), keep each clip under 15 s, and never use the pro reference clip. `ee-01.mp4` must analyse as early extension, verified. The speed bench in 8.5 needs a sample of about 10 s and one of 14–15 s. `samples/README.md` must state the author's consent and list each clip's name, duration, fps, expected main finding and SHA-256. If `samples/` is about 20 MB or less, commit the clips as plain Git files; otherwise use Git LFS and document `git lfs install` / `git lfs pull`.
- **Repo hygiene:** `git ls-files "*.mp4" "*.mov"` lists only `samples/`. `data/` stays ignored. Never commit `.env`. Never print, log or copy `OPENROUTER_API_KEY`. `.env.example` must contain every setup-guide variable and settings field with a safe default. `JWT_SECRET` and the API key stay empty. Required values: `LLM_MODE=auto`, `EVENT_DETECTOR=wrist`, `FEATURE_HISTORY=false`, `FEATURE_CHAT=true` (chat ships).
- **Evaluation honesty:** run the evaluation split once with thresholds frozen. Never tune on it, and the tuning tools still refuse `--split evaluation`. The report records `rules_hash`, `pose_backend`, the run date and the commit hash, and states every SM figure with its sample size. SM-1 passes at 2 of 3 or better and is "not testable" below 3 clips. Possible faults do not count as reported faults. If two of the three faults fail SM-1, the only allowed change is `status: possible_only` for those two. Over the top stays a verified fault and is not swapped for sway.
- **Speed:** take the median of 5 bench runs. A 10 s clip must finish under 120 s and a 15 s clip under 180 s, measured as `finished_at − started_at` including the mock explanation and excluding upload, queue and transcode. Record a miss as "not met" with the numbers. Never hide it.
- **Grounding:** SM-7 and SM-13 pass in mock mode under `uv run pytest`. When a key is set, run them against the real model and record pass or fail, model, tokens and cost in NOK. With no key, record "mock mode only; real model not run" or "pending: needs OPENROUTER_API_KEY", which is not a failure. If chat is cut, SM-13 is "not applicable".
- **Results table:** every SM from 1 to 13 gets one status (pass, fail, not testable, not applicable or not built) and a pointer to its evidence. SM-12 is "not built (P3 stretch)" unless history shipped.
- **Licences:** the README lists the bundled pose backend and model licences (from `backend/models/MANIFEST.yaml`). It states that YOLO-pose is not used, that SwingNet (CC BY-NC) is off by default and must be removed before a paid launch, that FFmpeg/x264 is GPL and used as a separate CLI, and that RTMPose weights, if used, need a licence review.

## Technical Decisions

- **Stack:** Docker Compose with `db` (postgres:18), `backend` (one Uvicorn process), `frontend` (Next) and `proxy` (Caddy on 8080: `/api/*` goes to the backend, everything else to the frontend). Compose sets `APP_ENV=demo` for the backend and mounts `./samples:/app/samples:ro`.
- **Sample "seeding" is only a startup check.** With `APP_ENV=demo`, the backend logs one structured line listing the files in `/app/samples`, or a warning if there are none. It creates no users, clips or analyses, because no clip may be stored without library consent. With `APP_ENV=local` the check is skipped. It lives in `app/modules/system/`.
- **Evaluation commands (run in the backend container):** `docker compose run --rm -v "${env:EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split tuning|evaluation` and `aicoach-engine bench <clip> --runs 5`. Engine CLI: `uv run aicoach-engine analyse <clip> --out <dir>`. `EVAL_DATA_DIR` is outside Git and **read-only** for every story.
- **Test stack:** pytest (including `-m pg`), Vitest, ESLint, and **exactly one** Playwright spec, `frontend/e2e/uj5-smoke.spec.ts`. Run it with `npm run test:e2e`. The base URL comes from `PLAYWRIGHT_BASE_URL` and defaults to `http://localhost:8080`. Wait up to 180 s for "5 of 5". If the analysis is rejected ("Cannot analyse") or failed ("Not analysed"), fail fast. Check `GET /api/config` `chat_enabled` and test chat only when it is on. Clean up with `DELETE /api/me` using the header `X-Requested-With: aicoach`. Never touch the history UI.
- **Runtime flags:** `GET /api/config` returns `mock_mode`, `chat_enabled`, `consent` and `guide_steps`. Mock mode applies when `LLM_MODE=mock` or the key is empty. The per-result label comes from `explanation.source`.
- **Evaluation records** go under `docs/evaluation/`: the verbatim report, a summary, the bench and grounding records, the clean-run record and the results table.
- **Hand-in rehearsal (8.6):**
  - Run 8.6 last, after the user journey check.
  - Never delete Docker containers, images, volumes or build cache, and never run `down -v`.
  - Stop the dev stack with `docker compose stop`.
  - Clone the tip of `epic-8` into a new folder outside the repo, `copy .env.example .env`, run `docker compose -p aicoach-clean build --no-cache --pull`, then `up -d`, and follow only the README. Then run `docker compose -p aicoach-clean stop`, leave everything in place and list it in `manual-checks.md`.
  - Record it as: "rehearsal: same laptop, fresh clone, no-cache build in a separate compose project; not a never-built machine".
  - For the key search, search `git log -p --all` with the regex `sk-or-v1-[0-9a-f]{64}` (not the bare `sk-or-`). Never print a match. If one is found, HALT `blocked`.
- **Manual checks never block a story.** Checks that need a person (phone on Wi-Fi, a second machine, the real-model run without a key) are recorded under "Manual checks pending" and in `implementation-artifacts/manual-checks.md`.
- **Branch:** all Epic 8 work goes on `epic-8`. Never push to `main`, never force-push, never merge. Don't overwrite `.env`; only append to it.

## UX & Interaction Patterns

- **README order:**
  1. "Run AIcoach (examiner, mock mode)": prerequisites and exact steps.
  2. "Open it from a phone": find the IP with `ipconfig`, the `New-NetFirewallRule` for 8080 on the Private profile, set the Wi-Fi to Private, the hotspot workaround for client isolation. `DEV_LAN_ORIGIN` is needed only for `npm run dev`.
  3. "Develop": `docker compose up db proxy`, alembic, uvicorn on 8000, `npm run dev`, then browse through `:8080`, not `:3000`.
  4. "Engine and evaluation".
  5. "Options": a key switches to the real model; `FEATURE_CHAT` and `FEATURE_HISTORY`.
  6. Test commands.
  7. "Licences".
  8. A one-line "Next phase" pointer to technology.md §5–§8.
- **README links:** add relative links to setup-guide §6.1 (examiner) and §6.3 (phone on Wi-Fi) that resolve on GitHub.
- **Smoke test assertions:** "Verified fault", the band text "confidence: high|medium|low", a key frame whose alt text contains the event time, "Likely cause", a drill, a mobility exercise with the exact notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain.", "Read my full explanation", "In your swing library", and "Mock mode". With chat on, the first suggested prompt gets an answer with a "Based on:" footnote. With chat off, there is no composer and no "Ask the coach" chip.

## Cross-Story Dependencies

- Epic 8 builds on Epics 1–6, and Epic 7 is optional. Everything must pass with chat on and with chat off.
- **8.1 feeds the rest:**
  - `ee-01.mp4` is used by 8.2, 8.3 and 8.6.
  - The speed clips are used by 8.5.
  - The sample sizes decide whether LFS is needed, which changes the README prerequisites in 8.2.
- **If 8.4 demotes early extension** (`possible_only`), the expected outcome in `samples/README.md` and the 8.3 smoke-test assertions must be updated, and the smoke test must pass again.
- **8.4 needs the frozen tuned thresholds from Story 2.12** and the labels in `eval/labels.yaml`. The SM-4 explanation part cites the 8.3 smoke test.
- **8.5 needs the SM-7 and SM-13 suites** from Epics 4 and 6, and the cost logging from 6.1.
- **8.6 runs last.** It needs 8.3–8.5 for the results table, and it needs the SM-9 isolation tests and the SM-11 retention tests from Epic 5.
