# G121 — AIcoach

Gruppeprosjekt i **IBE160 Programmering med KI** ved Høgskolen i Molde, høsten 2026 (15 studiepoeng).

Repoet inneholder gruppens applikasjon og dokumentasjon av utvikling, testing og kvalitetssikring med KI.

## Medlemmer

- Christian Kjerstad Naalsund

## Run

Needs Docker Desktop (Engine 29.x). No accounts or keys: without an OpenRouter key the app runs in mock mode.

```powershell
copy .env.example .env      # no edits needed: mock mode, generated JWT secret
docker compose up --build
```

Open `http://localhost:8080`. `http://localhost:8080/api/health` returns `{"status": "ok"}`.
Details: [setup guide §6.1](docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md#61-demo--examiner-uj-5-the-readme-path).

## Dev

Hot reload on the host, with only the database and the proxy in Docker. Needs uv 0.13+, Node 26 LTS and FFmpeg.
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

Tests: `cd backend; uv run pytest` (add `-m pg` with `TEST_DATABASE_URL` set to run the Postgres-only tests against the Compose `db`), and `cd frontend; npm test`.

## Phone on the same Wi-Fi

1. Find the laptop's Wi-Fi IPv4 address: `ipconfig` → "Wireless LAN adapter Wi-Fi" → IPv4 Address (for example `192.168.1.23`).
2. Allow the port through Windows Firewall, once, in an administrator PowerShell:
   `New-NetFirewallRule -DisplayName "AIcoach 8080" -Direction Inbound -LocalPort 8080 -Protocol TCP -Action Allow -Profile Private`
3. Make sure the Wi-Fi network is set to **Private** in Windows (Settings → Network → Wi-Fi → network profile).
4. On the phone, open `http://192.168.1.23:8080` (and `http://192.168.1.23:8080/api/health` to check the backend).
5. Dev only (`npm run dev`): set `DEV_LAN_ORIGIN=192.168.1.23` in `.env`, or Next blocks the phone's dev assets.

Guest or public Wi-Fi often blocks traffic between devices ("client isolation"). If the phone can't reach the laptop, use a phone hotspot with the laptop connected to it.
Details: [setup guide §6.3](docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md#63-phone-on-the-same-wi-fi-nfr-2).
