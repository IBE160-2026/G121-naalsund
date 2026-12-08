# G121 — AIcoach

Gruppeprosjekt i **IBE160 Programmering med KI** ved Høgskolen i Molde, høsten 2026 (15 studiepoeng).

Repoet inneholder gruppens applikasjon og dokumentasjon av utvikling, testing og kvalitetssikring med KI.

AIcoach analyses a down-the-line golf swing clip, finds verified swing faults with a measurement and a
confidence band, explains them and gives a drill and a mobility exercise for each.

## Run AIcoach (examiner, mock mode)

You need:

- **Docker Desktop** (Engine 29.x, with Docker Compose), running.
- **Git**. Git LFS is not needed: the sample clips in `samples/` (17.8 MB) are plain Git files.

You need no API keys, no paid accounts and no network access to a language model. Without an
OpenRouter key the app runs in **mock mode**: the analysis is the real engine, and the explanation
comes from fixed templates.

1. Clone the repository and go into it:
   ```powershell
   git clone https://github.com/IBE160-2026/G121-naalsund.git
   cd G121-naalsund
   ```
2. Create `.env` from the example, with no edits:
   `copy .env.example .env` (Windows PowerShell or cmd) or `cp .env.example .env` (macOS, Linux, Git Bash).
3. Build and start the app:
   ```powershell
   docker compose up --build
   ```
   The first build takes several minutes (it downloads the base images, the Python and Node
   dependencies and the pose model). The app is ready when `http://localhost:8080/api/health`
   returns `{"status": "ok"}`. If port 8080 is taken on your laptop, set `HTTP_PORT=8081` in `.env`
   and use that port instead.
4. Open `http://localhost:8080` in a browser.
5. Choose **Create account**, enter an email and a password, and tick the box that agrees to keep
   your clips in your swing library. Then press **Create account**.
6. Choose **New swing** (after sign-up you land there already; it is also the first item in the menu).
7. Drop `samples/ee-01.mp4` (in the cloned folder) on the drop area, or choose it with the file picker.

The analysis runs through five steps ("5 of 5") and usually takes under a minute (up to about three
minutes on a slower laptop). You then see:

- **"No verified fault found"**, with early extension and loss of posture listed as checked and
  **possible** (since the evaluation run in Story 8.4, early extension and loss of posture are
  reported at most as "possible"; see [docs/evaluation/summary-sm1-sm6.md](docs/evaluation/summary-sm1-sm6.md));
- the **key frames** of the swing and the hip measurement with its confidence band (`confidence: low`);
- the **template explanation** (labelled "Mock mode");
- the **"Mock mode"** label, which shows that no language model was used.

To see a **verified fault**, drop `samples/ott-01.mp4` the same way. It shows "Over the top" with its
measurement and confidence band, the **fault chain** with the cause marked "Likely cause", the
template explanation with a **feel cue**, and **one drill** and **one mobility exercise**, with the
notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain."

The other clips in `samples/` are described in [samples/README.md](samples/README.md). To stop the app,
press `Ctrl+C` in the terminal, or run `docker compose stop`.

Details: [setup guide §6.1](docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md#61-demo--examiner-uj-5-the-readme-path).

## Open it from a phone

The phone must be on the same Wi-Fi as the laptop that runs `docker compose up --build`.

1. Find the laptop's Wi-Fi IPv4 address: `ipconfig` → "Wireless LAN adapter Wi-Fi" → IPv4 Address (for example `192.168.1.23`).
2. Allow the port through Windows Firewall, once, in an administrator PowerShell:
   `New-NetFirewallRule -DisplayName "AIcoach 8080" -Direction Inbound -LocalPort 8080 -Protocol TCP -Action Allow -Profile Private`
3. Make sure the Wi-Fi network is set to **Private** in Windows (Settings → Network → Wi-Fi → network profile).
4. On the phone, open `http://<laptop-ip>:8080`, for example `http://192.168.1.23:8080`
   (`http://192.168.1.23:8080/api/health` checks the backend).
5. Dev only (`npm run dev`): set `DEV_LAN_ORIGIN=192.168.1.23` in `.env`, or Next blocks the phone's
   dev assets. `docker compose up --build` does not need it.

Guest or public Wi-Fi often blocks traffic between devices ("client isolation"). If the phone can't
reach the laptop, use a phone hotspot with the laptop connected to it.

Details: [setup guide §6.3](docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md#63-phone-on-the-same-wi-fi-nfr-2).

## Develop

Hot reload on the host, with only the database and the proxy in Docker. Needs uv 0.13+ (installs
Python 3.14 itself), Node 26 LTS and FFmpeg, as in [setup guide §2](docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md#2-tools-to-install-on-the-laptop).
Set these in `.env` first:

```text
DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach
DATA_DIR=D:/aicoach-data                      # outside the repo
BACKEND_UPSTREAM=host.docker.internal:8000
FRONTEND_UPSTREAM=host.docker.internal:3000
```

```powershell
# terminal 1 (repo root): database and proxy
docker compose up db proxy

# terminal 2: backend
cd backend; uv run alembic upgrade head; uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# terminal 3: frontend
cd frontend; npm install; npm run dev
```

Always browse through `http://localhost:8080`, not port 3000, so that the single origin and the cookie work.

Before you run the full stack again (`docker compose up --build`), set `BACKEND_UPSTREAM` and
`FRONTEND_UPSTREAM` in `.env` back to `backend:8000` and `frontend:3000` (or remove the two lines),
or the proxy keeps pointing at the host and the app answers 502.

## Engine and evaluation

The analysis engine runs without the web app:

```powershell
# Quick loop on the host (dev)
cd backend
uv run aicoach-engine analyse ..\samples\ee-01.mp4 --out D:\tmp\ee-01   # prints the AnalysisResult JSON
uv run pytest                                                          # add -m pg for the Postgres-only tests (see Tests)
cd ..

# The eval commands read the folder from the shell, not from .env: set it in this PowerShell session first
$env:EVAL_DATA_DIR = "D:\path\to\eval-data"

# Numbers that count: in the backend container, so they match the demo
docker compose run --rm -v "${env:EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split tuning
docker compose run --rm -v "${env:EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split evaluation   # never for tuning
docker compose run --rm backend aicoach-engine bench /app/samples/ee-01.mp4 --runs 5                                                       # median of 5 runs
```

The labels live in `eval/labels.yaml` (committed). The tuning and evaluation clips live in the folder
that `EVAL_DATA_DIR` points to, which is **outside Git** and not in this repository, so the `eval`
commands need that folder. **Back that folder up** (for example to a USB drive or a private cloud
folder): losing it means losing the evaluation numbers. The thresholds are tuned on the tuning split
only; the evaluation split is run once, with the thresholds frozen.

The results, SM-1 to SM-13 with one status and an evidence pointer each, are in
[docs/evaluation/results-sm1-sm13.md](docs/evaluation/results-sm1-sm13.md).

## Options

All options are set in `.env` and take effect after `docker compose up --build` (or `docker compose up -d`;
`docker compose restart` does not re-read `.env`).

- **Real language model:** put an OpenRouter key in `.env` as `OPENROUTER_API_KEY=…`. With the
  default `LLM_MODE=auto`, a key switches the explanations and chat to the real model
  (`OPENROUTER_MODEL`); without one, the app stays in mock mode. `LLM_MODE=mock` forces mock mode
  even when a key is set. Never commit `.env`: it is git-ignored, and the key belongs only there.
- **Chat:** `FEATURE_CHAT=true` (the default) lets you ask the coach about a result.
  `FEATURE_CHAT=false` turns chat off: no composer and no "Ask the coach" on the result.
- **History:** `FEATURE_HISTORY` defaults to `false`. `FEATURE_HISTORY=true` adds the history list
  and the compare page.

## Tests

Run each line from the repository root.

```powershell
# backend (mock mode, no key needed)
cd backend; uv run pytest; cd ..
# Postgres-only tests: add -m pg, with TEST_DATABASE_URL pointing at a scratch database on the Compose db
cd backend; uv run pytest -m pg; cd ..

# frontend: ESLint and Vitest
cd frontend; npm test; cd ..

# Playwright smoke test of the examiner path against the running app (install the browser once)
cd frontend; npx playwright install chromium; npm run test:e2e; cd ..
```

`npm run test:e2e` runs the single Playwright test, the UJ-5 smoke test
(`frontend/e2e/uj5-smoke.spec.ts`): it signs up a new account, sends `samples/ee-01.mp4`, checks
the mock result ("No verified fault found", early extension possible) (and one chat answer when chat is on), then deletes the account. It needs the
stack running first: `docker compose up --build` in mock mode (an unchanged copy of
`.env.example`). It uses `http://localhost:8080`; set `PLAYWRIGHT_BASE_URL` to test another URL.

## Licences

Bundled pose backend and model (from [backend/models/MANIFEST.yaml](backend/models/MANIFEST.yaml)):

| Component | Use | Licence |
|---|---|---|
| MediaPipe Pose Landmarker Full (`pose_landmarker_full.task`) | pose estimation (`POSE_BACKEND=mediapipe`) | Apache-2.0 |

- **YOLO-pose** (ultralytics, AGPL) is **not used**.
- **SwingNet** (CC BY-NC 4.0, non-commercial) is an optional event-detector fallback. It is **off by
  default** (`EVENT_DETECTOR=wrist`) and must be removed before a paid launch.
- **FFmpeg / x264** are GPL. They are installed in the backend image and used as a separate
  command-line program, not linked into AIcoach.
- **RTMPose** weights, if they are ever used (`POSE_BACKEND=rtmpose`), need a licence review first.
  They are not bundled.

The sample clips show only the author, who consents to publishing them here ([samples/README.md](samples/README.md)).

## Next phase

Public hosting: follow [technology.md](.docs/planning-artifacts/architecture/technology.md) §5–§8
(Railway, Supabase Postgres and Storage, TLS, backups, rate limits on auth and chat).

## Medlemmer

- Christian Kjerstad Naalsund
