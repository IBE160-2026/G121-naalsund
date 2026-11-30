# Manual checks

One line per check that needs a person (D2). Format: story — what to check — how.

## Pending

- 1.1 — A phone on the same Wi-Fi loads the app and the health check — `docker compose up --build`, add the firewall rule from README "Phone on the same Wi-Fi", set the network to Private, open `http://<laptop-ip>:8080` and `http://<laptop-ip>:8080/api/health` on the phone.
- 1.1 — Dev mode serves the phone — set `DEV_LAN_ORIGIN=<laptop-ip>` in `.env`, run the README "Dev" terminals, open `http://<laptop-ip>:8080` on the phone and check the page loads with no blocked dev assets.
- 1.1 — Remove verification leftovers when no longer needed — compose project `aicoach-s11` (stopped containers, volumes `aicoach-s11_data`/`aicoach-s11_pgdata`, images `aicoach-s11-backend`/`aicoach-s11-frontend`) and the scratchpad copies `clone-s11`/`clone-s11b`.

## Blocked
