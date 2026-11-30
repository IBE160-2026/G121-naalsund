# Manual checks

One line per check that needs a person (D2). Format: story — what to check — how.

## Pending

- 1.1 — A phone on the same Wi-Fi loads the app and the health check — `docker compose up --build`, add the firewall rule from README "Phone on the same Wi-Fi", set the network to Private, open `http://<laptop-ip>:8080` and `http://<laptop-ip>:8080/api/health` on the phone.
- 1.1 — Dev mode serves the phone — set `DEV_LAN_ORIGIN=<laptop-ip>` in `.env`, run the README "Dev" terminals, open `http://<laptop-ip>:8080` on the phone and check the page loads with no blocked dev assets.
- 1.1 — Remove verification leftovers when no longer needed — compose project `aicoach-s11` (stopped containers, volumes `aicoach-s11_data`/`aicoach-s11_pgdata`, images `aicoach-s11-backend`/`aicoach-s11-frontend`) and the scratchpad copies `clone-s11`/`clone-s11b`.
- 2.1 — Re-time the pose backend on the hand-in laptop if it is not the i7-4770 desktop the spike ran on — run the `spike.py run` command from `eval/spike/notes.md` (or `aicoach-engine bench` once Story 2.11 exists) and check MediaPipe Full still meets NFR-1 (10 s < 120 s, 15 s < 180 s).
- 2.1 — Real iPhone slow-motion export (AD-15, D4 only partly answered) — export a slow-motion clip through the phone's file picker, read it with `probe()` from `eval/spike/spike.py`, and check that the median-interval fps is the capture fps and the duration is real time; amend AD-15 if not.
- 2.1 — Native linux/arm64 run (best effort, AD-25) — on an Apple Silicon machine, run the `container_check.py` docker command from `eval/spike/notes.md` with `--platform linux/arm64` and check for 33 landmarks.

## Blocked
