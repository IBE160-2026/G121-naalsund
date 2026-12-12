---
title: 'Story 8.2: Write the README so the examiner can run AIcoach'
type: 'chore'
created: '2026-12-08'
status: 'done'
baseline_revision: 'e799d106e0f2d74d4ba0e300e04a2fbee632d441'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-8-context.md'
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** The repo `README.md` has a short "Run" / "Dev" / "Phone" text, but not the examiner section the AC asks for (exact seven steps, `samples/ee-01.mp4`, what the result shows), nor the "Engine and evaluation", "Options", tests, licences and next-phase parts. The examiner must be able to go from a fresh clone to a full mock result using only the README (SM-10, NFR-4).

**Approach:** Rewrite `README.md` in the epic-context order (Run → Open it from a phone → Develop → Engine and evaluation → Options → Tests → Licences → Next phase), keep the Norwegian course intro and members, add a small pytest that guards the section order, the required commands and that every relative link (and its setup-guide anchor) resolves, then follow the first section word for word on a fresh clone in its own Compose project and drive the result in a browser.

## Boundaries & Constraints

**Always:**
- First `##` section is exactly "Run AIcoach (examiner, mock mode)": prerequisites Docker Desktop (Engine 29.x, Compose) and Git; **no Git LFS** (8.1 chose plain Git, 17.8 MB); states no API keys, paid accounts or network access to a language model are needed; the seven numbered steps exactly as in the AC (clone with the `origin` URL `https://github.com/IBE160-2026/G121-naalsund.git` then `cd G121-naalsund`; `copy .env.example .env` / `cp .env.example .env`, no edits; `docker compose up --build`; `http://localhost:8080`; account + library consent box; "New swing"; drop `samples/ee-01.mp4`); what the examiner sees (verified fault "Early extension" with measurement and confidence band, key frames, fault chain "Likely cause", template explanation with a feel cue, one drill + one mobility exercise with the medical notice, "Mock mode" label). Mention the first build takes several minutes.
- Relative links: `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md#61-demo--examiner-uj-5-the-readme-path` and `...#63-phone-on-the-same-wi-fi-nfr-2` (GitHub slugs of the existing headings); next-phase pointer to `.docs/planning-artifacts/architecture/technology.md` §5–§8.
- Phone, Develop and Engine commands verbatim from setup-guide §6.2, §6.3, §7 and the AC (`ipconfig` → "Wireless LAN adapter Wi-Fi", the `New-NetFirewallRule … -Profile Private`, Wi-Fi Private, `http://<laptop-ip>:8080`, hotspot workaround, `DEV_LAN_ORIGIN` only for `npm run dev`; `EVAL_DATA_DIR` outside Git and must be backed up).
- Options: `OPENROUTER_API_KEY` in `.env` switches to the real model with `LLM_MODE=auto` (`LLM_MODE=mock` forces mock); never commit `.env`; `FEATURE_CHAT=false` → no chat; `FEATURE_HISTORY` defaults to `false`.
- Licences from `backend/models/MANIFEST.yaml` (MediaPipe Pose Landmarker Full, Apache-2.0); YOLO-pose not used; SwingNet (CC BY-NC) off by default (`EVENT_DETECTOR=wrist`) and must be removed before a paid launch; FFmpeg/x264 GPL, used as a separate CLI in the image; RTMPose weights, if used, need a licence review.
- Scratch on `D:/tmp-aicoach` (deleted afterwards). `.env` never printed, copied or changed (D3); the walkthrough uses a copy of `.env.example`.

**Never:** no change to `.env.example`, `docker-compose.yml`, app code or setup-guide unless the walkthrough proves the README path broken (then the minimal fix, logged in the Spec Change Log); no `docker compose down -v` or deleting containers/images/volumes (D8); no edits to `docs/prd/`, UX, brief, research (D10).

</intent-contract>

## Code Map

- `README.md` -- current file (60 lines): Norwegian intro + members, "Run", "Dev", "Phone on the same Wi-Fi"; reuse its wording.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md` -- §2 tool versions (uv 0.13+, Node 26 LTS, FFmpeg), §6.1–§6.3, §7 (engine/eval commands verbatim), §9 next-phase line. Read-only.
- `.env.example` -- `LLM_MODE=auto`, `FEATURE_CHAT=true`, `FEATURE_HISTORY=false`, `EVENT_DETECTOR=wrist`, `POSE_BACKEND=mediapipe`.
- `backend/models/MANIFEST.yaml` -- one model: `pose_landmarker_full.task`, Apache-2.0.
- `backend/engine/src/aicoach_engine/cli.py` -- `analyse`, `eval`, `bench`, `tune` subcommands exist.
- `backend/pyproject.toml:38` -- pytest markers `pg` (needs `TEST_DATABASE_URL`), `models`, `eval`, `llm`.
- `frontend/package.json` -- `npm test` (eslint + vitest), `npm run test:e2e` (Playwright, Story 8.3).
- `samples/README.md` -- clip table; `ee-01.mp4` = verified early extension, low band.
- `backend/tests/test_repo_hygiene.py` -- pattern for repo-level tests (`REPO_ROOT = parents[2]`).

## Tasks & Acceptance

**Execution:**
- `README.md` -- rewrite per Boundaries, sections in order: intro (Norwegian, kept), `## Run AIcoach (examiner, mock mode)`, `## Open it from a phone`, `## Develop`, `## Engine and evaluation`, `## Options`, `## Tests`, `## Licences`, `## Next phase`, `## Medlemmer` -- FR-15, NFR-4, SM-10, AR-5, AR-36, NFR-2.
- `backend/tests/test_readme.py` -- assert the `##` headings appear in that order with "Run AIcoach (examiner, mock mode)" first; required strings present (`cp .env.example .env`, `copy .env.example .env`, `docker compose up --build`, `http://localhost:8080`, `samples/ee-01.mp4`, `New-NetFirewallRule`, `DEV_LAN_ORIGIN`, `aicoach-engine bench /app/samples/ee-01.mp4 --runs 5`, `--split evaluation`, `OPENROUTER_API_KEY`, `FEATURE_CHAT`, `FEATURE_HISTORY`, `Apache-2.0`, `CC BY-NC`, `GPL`); every relative markdown link target exists, and every `#anchor` into a `.md` file matches a GitHub slug of one of that file's headings -- AR-36.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- D2 lines.

**Acceptance Criteria:**
- Given the README, when its first `##` section is read, then it has the prerequisites, the no-keys statement, the seven steps and the expected result list as in Boundaries.
- Given the README on GitHub, when the two setup-guide links are followed, then they open §6.1 and §6.3 (test: target file exists and anchors match heading slugs).
- Given the README, when "Open it from a phone", "Develop", "Engine and evaluation" and "Options" are read, then they hold the commands and statements of the AC.
- Given a fresh clone of the committed README in `D:/tmp-aicoach/clean-8-2` and only the first section (with `docker compose -p aicoach-82 …` as the only deviation, D8), when its steps are followed, then `http://localhost:8080` gives a complete mock result for `samples/ee-01.mp4`; any missing knowledge is fixed in the README.

## Design Notes

- **"After `docker compose down -v`" vs D8.** D8 forbids deleting volumes. A fresh compose project (`-p aicoach-82`) on a fresh clone has its own empty `pgdata`/`data` volumes, which is the same state as after `down -v` without deleting anything; the author's dev stack is stopped first (`docker compose stop`) so 8080 is free. Afterwards `docker compose -p aicoach-82 stop`; its stopped containers/volumes are listed in `manual-checks.md` for the author to remove. Images are reused from cache (no `--no-cache`; the no-cache clean-machine run is Story 8.6).
- The README walkthrough is verified with an unedited copy of `.env.example` (empty key → mock), so no override file is needed.
- Phone reaching the sign-in page needs a person and a phone → D2.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_readme.py tests/test_repo_hygiene.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- `uvx ruff check backend/tests/test_readme.py` -- expected: clean.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print one).
- Full backend suite not needed (docs + one new test file); the targeted run covers the change.

**Browser check (D12, story key `8-2-write-readme-examiner-run`):** commit first; `docker compose stop` (dev stack); `git clone <repo path> D:/tmp-aicoach/clean-8-2`, check out `epic-8`; there `copy .env.example .env`; `docker compose -p aicoach-82 up --build -d`; wait for `http://localhost:8080/api/health`; confirm `GET /api/config` `mock_mode: true`. `playwright-cli -s=8-2` at 1344×900: open `http://localhost:8080`, sign up `d12-8-2-…@example.com` with the consent box, "New swing", upload `samples/ee-01.mp4` (from the clone), wait ≤ 180 s; confirm "Verified fault", "Early extension", "confidence:", a key frame, "Likely cause", a drill and a mobility exercise with the medical notice, "Mock mode"; screenshot to `docs/_bmad-output/implementation-artifacts/screenshots/8-2-write-readme-examiner-run/`; console without app errors. Cleanup: `playwright-cli -s=8-2 close`, `docker compose -p aicoach-82 stop`, delete `D:/tmp-aicoach`.

**Manual checks (D2):** phone on the same Wi-Fi opens `http://<laptop-ip>:8080` and reaches the sign-in page; remove the stopped `aicoach-82` compose project (containers + volumes) when no longer needed.

## Spec Change Log

- 2026-12-08 — README wording after the walkthrough (no code, config or setup-guide change): step 6 now says sign-up already lands on "New swing", and the wait is "5 of 5", usually under a minute (21 s analysis, about 30 s from drop to result on this laptop), up to about three minutes on a slower laptop.

## Verification Result (2026-12-08)

- `uv run pytest tests/test_readme.py tests/test_repo_hygiene.py -q` — 48 passed. `uvx ruff check` / `ruff format --check` on `test_readme.py` — clean. `git grep -nE "sk-or-v1-[0-9a-f]{64}"` — no match.
- Browser check (D12): the dev stack was not running (port 8080 free). Fresh clone of commit `3326a92` (`epic-8`) in `D:/tmp-aicoach/clean-8-2`, `cp .env.example .env` (no edits), `docker compose -p aicoach-82 up --build -d`; `/api/health` ok, `/api/config` `mock_mode: true`. playwright-cli `-s=8-2` at 1344×900: sign-up `d12-8-2-…@example.com` with the consent box → lands on New swing → dropped `samples/ee-01.mp4` from the clone → "5 of 5" after ~30 s. Page shows "Verified fault", "Early extension", "confidence: low", key frames (address 0.12 s, impact 1.23 s with "Hip movement toward the ball: 9% of body height"), "Likely cause", "Feel cue", "Drill · for early extension", "Mobility · for the likely cause", "Generic guidance, not medical advice — see a physiotherapist if you feel pain.", "Mock mode". Console: one expected 401 on `/api/me` before sign-up (signed-out check), no app errors.
- Screenshots: [01-result-ee-01-mock.png](screenshots/8-2-write-readme-examiner-run/01-result-ee-01-mock.png), [02-result-full.png](screenshots/8-2-write-readme-examiner-run/02-result-full.png).
- Cleanup: browser closed, `docker compose -p aicoach-82 stop`, `D:/tmp-aicoach` deleted. The stopped `aicoach-82` project is listed in `manual-checks.md`.

## Manual checks pending

- Phone on the same Wi-Fi opens `http://<laptop-ip>:8080` and reaches the sign-in page (D2, `manual-checks.md`).
- Remove the stopped `aicoach-82` compose project (containers + volumes) when no longer needed.

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 35 findings — high 0, medium 4, low 22, false 9, maybe-false 0
- findings:
  - `[low]` `[reject]` Intent: the run-it AC was met by a stand-in (local clone, `-p aicoach-82 … -d`, playwright-cli) instead of the author after `down -v` — D8 forbids `down -v`; a fresh project has the same empty volumes; the README steps themselves were run unchanged apart from the project name (Design Notes).
  - `[low]` `[patch]` Intent: `uv run pytest` (and `-m pg`) sat only in "Tests", while the AC puts them in "Engine and evaluation" — added `uv run pytest` with the `-m pg` note to the engine quick loop (as setup-guide §7).
  - `[low]` `[reject]` Intent: `test_readme.py` checks presence of text, not every AC string or its section — the README is prose; the walkthrough and review cover the content; a string per sentence would make the test brittle.
  - `[false]` `[reject]` Intent: the phone criterion is unchecked — it needs a person and a phone; recorded under D2 in `manual-checks.md` (D2: never blocks).
  - `[medium]` `[patch]` Blind + Edge: the eval commands use `${env:EVAL_DATA_DIR}`, but the README implies `.env`; the mount is then empty — added `$env:EVAL_DATA_DIR = "D:\path\to\eval-data"` with a comment before the eval commands.
  - `[low]` `[patch]` Blind + Edge: "(or a restart)" — `docker compose restart` does not re-read `.env` — now "`docker compose up --build` (or `docker compose up -d`; `docker compose restart` does not re-read `.env`)".
  - `[medium]` `[patch]` Blind: the Develop upstream values in `.env` make the full stack answer 502 afterwards — one sentence added: set them back to `backend:8000` / `frontend:3000` before `docker compose up --build`.
  - `[low]` `[patch]` Blind + Edge: port 8080 busy / `HTTP_PORT` not mentioned — one line in step 3: set `HTTP_PORT=8081` in `.env` and use that port.
  - `[low]` `[reject]` Blind + Edge: phone and engine steps are Windows-only — the AC and setup-guide §6.3 specify the Windows steps (target laptop is Windows); `cp` is given because the AC names it.
  - `[low]` `[reject]` Blind: no clean-up (`down` / `down -v`) instructions — not asked by the AC; stop is documented; deleting data is a conscious choice the README should not suggest.
  - `[low]` `[reject]` Blind: `-m pg` has no example URL — same text as before this story; the conftest docstring explains it; developer-only.
  - `[low]` `[reject]` Blind: `"GPL"` matches inside "AGPL"; needles not scoped to sections — weak but harmless; scoping adds test complexity for prose.
  - `[low]` `[patch]` Blind + Edge: `FENCE` misses indented fences — regex now allows leading whitespace (`^[ \t]*(```|~~~).*?^[ \t]*\1`); 48 passed.
  - `[low]` `[reject]` Blind: backtick paths and the no-LFS claim are not checked for existence — `samples/ee-01.mp4` tracked is already asserted by `test_repo_hygiene.py`; no `.gitattributes` exists.
  - `[low]` `[reject]` Blind: the two docs trees (`.docs/` vs `docs/`) are not explained — one link, it resolves (test); an explanation adds nothing for the examiner.
  - `[false]` `[reject]` Blind: mixed Norwegian/English — the course header and members are kept on purpose (spec Boundaries); the README body is English (NFR-6).
  - `[false]` `[reject]` Blind: "`D:/tmp-aicoach` already deleted" is untrue — it was recreated only for this review and is deleted again before the run ends.
  - `[false]` `[reject]` Blind: the phone check should include sign-in and upload — the AC asks only for reaching the sign-in page; D2 manual.
  - `[medium]` `[patch]` Verification-gap other: README named `PLAYWRIGHT_BASE_URL`, but `frontend/playwright.config.ts:8` reads `E2E_BASE_URL` — the sentence is removed (Story 8.3 sets the variable when it adds the smoke test).
  - `[medium]` `[patch]` Verification-gap other: README called `npm run test:e2e` "the examiner-path smoke test", which does not exist yet, and omitted `npx playwright install chromium` — now "Playwright end-to-end tests … (install the browser once)" with `npx playwright install chromium`.
  - `[low]` `[patch]` Edge: the Tests block repeats `cd backend` / `cd frontend` and fails when pasted in one session — each line now ends with `cd ..` and the block says "Run each line from the repository root".
  - `[false]` `[reject]` Edge: duplicate of the `EVAL_DATA_DIR` row above — patched there.
  - `[false]` `[reject]` Edge: duplicate of the restart row above — patched there.
  - `[false]` `[reject]` Edge: duplicate of the non-Windows row above — rejected there.
  - `[false]` `[reject]` Edge: duplicate of the `HTTP_PORT` row above — patched there.
  - `[false]` `[reject]` Edge: duplicate of the `FENCE` row above — patched there.
  - `[low]` `[reject]` Edge: `LINK` regex skips titled, spaced or reference links — the README uses none; adding them would only grow the parser.
  - `[low]` `[reject]` Edge: uppercase scheme or `//host` treated as a repo path — would fail loudly, not pass silently; none in the README.
  - `[low]` `[reject]` Edge: a `/`-rooted link resolves against the drive root — none in the README; it would fail loudly.
  - `[low]` `[reject]` Edge: case-only path mismatch passes on NTFS — every link was written from `git ls-files` paths; a case check needs git parsing for an unseen case.
  - `[low]` `[reject]` Edge: an untracked link target passes locally — all targets are tracked (`git ls-files` checked in review); unlikely in practice.
  - `[low]` `[reject]` Edge: slugs of headings with links/HTML — the setup-guide headings are plain text.
  - `[low]` `[reject]` Edge: setext headings / `<a id>` anchors not collected — none in the target files.
  - `[low]` `[reject]` Edge: examiner section as last section raises `ValueError` — the heading-order test fails first with a clear message; still a loud failure.
  - `[low]` `[reject]` Edge (claim): "resolves the way GitHub does" is stronger than the check — local existence + slug match covers the two links the AC names; the residual cases are the rejected rows above.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** `README.md` is rewritten for the examiner: "Run AIcoach (examiner, mock mode)" first (Docker Desktop + Git, no LFS, no keys/paid accounts/LLM network; the seven steps with `samples/ee-01.mp4`; what the result shows), then "Open it from a phone", "Develop", "Engine and evaluation", "Options", "Tests", "Licences", "Next phase" and the members. Relative links to setup-guide §6.1/§6.3 (and §2, `samples/README.md`, `MANIFEST.yaml`, technology.md) resolve. A new `backend/tests/test_readme.py` guards the section order, the key commands and that every relative link and anchor resolves. The first section was followed on a fresh clone in its own Compose project (mock mode) and gave a full result in the browser.

**Files changed**
- `README.md` -- examiner README in the epic-context order.
- `backend/tests/test_readme.py` -- heading order, required text, seven steps, relative links + GitHub anchors.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- D2 lines (phone, `aicoach-82` project, D12 account).
- `docs/_bmad-output/implementation-artifacts/screenshots/8-2-write-readme-examiner-run/` -- D12 evidence.

**Review findings.** 35 findings (medium 4, low 22, false 9). Patched: 10 rows — `EVAL_DATA_DIR` shell variable (medium), Develop upstreams → 502 (medium), wrong `PLAYWRIGHT_BASE_URL` (medium), non-existent smoke test + missing `npx playwright install chromium` (medium), `uv run pytest` in the engine section, restart wording, `HTTP_PORT` note, Tests block `cd ..`, indented-fence regex (low). Deferred: none. Rejected: 25, each with its reason in the Review Triage Log.

**Follow-up review recommended:** false. Patched 0 high, 4 medium, several low; all patches are README wording plus one test regex, re-verified by `test_readme.py` (48 passed with hygiene tests); no unverified risk can be named.

**Verification.** `uv run pytest tests/test_readme.py tests/test_repo_hygiene.py` 48 passed (before and after the patches); `uvx ruff check` + `ruff format --check` clean; key regex `git grep`: no match. Browser walkthrough (D12): see Verification Result above — full mock result for `ee-01.mp4` through Caddy on 8080.

**Residual risks.** The README review patches (after the walkthrough) are wording only and were not re-walked in the browser; the first section's steps are unchanged apart from the `HTTP_PORT` hint. Manual checks pending (D2): phone on the same Wi-Fi reaches the sign-in page; remove the stopped `aicoach-82` project and the D12 account.
