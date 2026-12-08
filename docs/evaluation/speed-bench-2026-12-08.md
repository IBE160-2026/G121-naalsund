# Speed bench on the target laptop, 2026-12-08 (Story 8.5, NFR-1 / SM-8)

The engine bench ran 5 times on each bundled speed clip on the target laptop, with nothing else
heavy running (dev stack stopped, one job at a time). The bench output below is the stdout of each
run, byte for byte (UTF-8, not edited). One upload of each clip through the running app in mock
mode is the cross-check.

**Verdict:** both clips are well inside the NFR-1 limits.

| Clip | Duration | Bench median (5 runs) | NFR-1 limit | Verdict | App span `finished_at − started_at` (1 upload, mock) |
|---|---|---|---|---|---|
| `samples/speed-10s.mp4` | 10.00 s | **27.16 s** | 120 s | **pass** | 31.54 s |
| `samples/speed-15s.mp4` | 14.51 s | **33.56 s** | 180 s | **pass** | 35.89 s |

## Machine and build

| Item | Value |
|---|---|
| Date and time | 2026-12-08, bench 18:29:28–18:35:01 +01:00; app uploads 18:36:56–18:38:33 +01:00 |
| Machine | the author's machine designated as the target laptop for this run (`autonomous-build-decisions.md`), the machine used for Story 8.4; note that the i7-4770 is a desktop-class CPU |
| CPU | Intel(R) Core(TM) i7-4770 CPU @ 3.40GHz, 4 cores / 8 logical processors |
| RAM | 16 GB (17 101 123 584 bytes physical; Docker Desktop WSL 2 VM: 8 CPUs, 7.7 GiB (8 289 677 312 bytes)) |
| OS | Microsoft Windows 10 Home, 10.0.19045 (build 19045); Docker 29.7.2, Compose v5.4.0, WSL 2 kernel 6.18.58.1 |
| Commit (HEAD at measurement) | `0cdcd53341875f983ce2f81942bf668ce49564b5` ("Story 8.4 done; start Story 8.5"), branch `epic-8`; only the 8.5 spec untracked |
| Backend image | `g121-naalsund-backend`, `sha256:68dd77df8f9e0cd6b36834e299ebb17cc0a5b5f076156644a665c17645a16540`, `docker compose build backend frontend` before the bench (fully cached, matches the commit) |
| `pose_backend` | `mediapipe` (`POSE_BACKEND` empty → default; read in the bench container with `EngineConfig.from_env()`), event detector `wrist` |
| Rule table | `config/rules.yaml` as committed after Story 8.4 (early extension and loss of posture `possible_only`) |

## Command

From Git Bash in the repository root, after `docker compose stop` (only `db` starts, as a
dependency of `backend`):

```bash
MSYS_NO_PATHCONV=1 docker compose run --rm backend aicoach-engine bench /app/samples/speed-10s.mp4 --runs 5 > D:/tmp-aicoach/bench-10s.txt
MSYS_NO_PATHCONV=1 docker compose run --rm backend aicoach-engine bench /app/samples/speed-15s.mp4 --runs 5 > D:/tmp-aicoach/bench-15s.txt
```

Both exited `0`. stderr held only Compose and MediaPipe/LiteRT start-up lines.

## Bench output, `speed-10s.mp4` (verbatim)

SHA-256 of the saved stdout: `0dfd2d3f0ceca792aca46d19104cf34f81345706b3371fed0fcc16cce603ad54`

```
Bench: /app/samples/speed-10s.mp4
Run 1: 27.16 s (pose 25.49 s, events 1.66 s, measurements 0.00 s, rules 0.00 s)
Run 2: 24.62 s (pose 22.93 s, events 1.68 s, measurements 0.00 s, rules 0.00 s)
Run 3: 26.70 s (pose 24.53 s, events 2.16 s, measurements 0.00 s, rules 0.00 s)
Run 4: 27.30 s (pose 25.14 s, events 2.16 s, measurements 0.00 s, rules 0.00 s)
Run 5: 27.33 s (pose 25.42 s, events 1.91 s, measurements 0.00 s, rules 0.00 s)
Median: 27.16 s over 5 runs
Clip duration: 10.00 s
NFR-1 verdict: pass (median 27.16 s, limit 120 s)
Note: the app's measure adds the mock explanation step; this bench times analyse() only.
```

## Bench output, `speed-15s.mp4` (verbatim)

SHA-256 of the saved stdout: `6bc2c3b29727fdf53e734991ca85785a8099134e0b4336ae434a6e508a8e9a1a`

```
Bench: /app/samples/speed-15s.mp4
Run 1: 36.18 s (pose 33.37 s, events 2.80 s, measurements 0.00 s, rules 0.00 s)
Run 2: 35.46 s (pose 33.02 s, events 2.44 s, measurements 0.00 s, rules 0.00 s)
Run 3: 33.27 s (pose 30.63 s, events 2.64 s, measurements 0.00 s, rules 0.00 s)
Run 4: 33.56 s (pose 31.01 s, events 2.55 s, measurements 0.00 s, rules 0.00 s)
Run 5: 33.21 s (pose 30.57 s, events 2.63 s, measurements 0.00 s, rules 0.00 s)
Median: 33.56 s over 5 runs
Clip duration: 14.51 s
NFR-1 verdict: pass (median 33.56 s, limit 180 s)
Note: the app's measure adds the mock explanation step; this bench times analyse() only.
```

## Cross-check: one upload of each clip through the app (mock mode)

The full Compose stack (`db`, `backend`, `frontend`, `proxy` on `http://localhost:8080`) ran with
`LLM_MODE=mock` from a Compose override file outside the repository (`.env` not edited; the same
file also pointed the proxy at the Compose `backend` and `frontend` services, because the
author's `.env` points it at the host dev servers). `GET /api/config` gave `mock_mode: true`. In a
browser (`playwright-cli`, 1344 × 900): sign up with the consent box ticked, New swing, choose the
clip, wait for "5 of 5". Times are from the `analyses` row (`started_at`, `finished_at`,
`result.step_timings`); the test account was deleted afterwards (`DELETE /api/me` → 204).

| Clip | Result on the page | `finished_at − started_at` | Step timings (`result.step_timings`) | Queue wait (`started_at − created_at`) |
|---|---|---|---|---|
| `speed-10s.mp4` | "No verified fault found", "Analysed in 32 s · 120 fps", "Mock mode" | **31.54 s** | pose 26.67 s, events 1.85 s, measurements 0.00 s, rules 0.00 s, explanation 0.009 s (mock) | 1.09 s |
| `speed-15s.mp4` | Over the top, "confidence: medium", "Analysed in 36 s · 120 fps", "Mock mode" | **35.89 s** | pose 30.59 s, events 2.73 s, measurements 0.00 s, rules 0.00 s, explanation 0.005 s (mock) | 0.07 s |

Screenshots: [`01-speed-10s-result-mock.png`](../_bmad-output/implementation-artifacts/screenshots/8-5/01-speed-10s-result-mock.png),
[`02-speed-15s-result-mock.png`](../_bmad-output/implementation-artifacts/screenshots/8-5/02-speed-15s-result-mock.png).

### Why the app span is longer than the bench median

- The bench times `analyse()` only (`BENCH_NOTE`). The app span `finished_at − started_at` also
  holds the mock explanation step (under 0.01 s here), starting the engine for the job, importing
  the key frames into the player's folder and the database writes of progress and result.
- The difference is 4.4 s for the 10 s clip (31.54 − 27.16) and 2.3 s for the 15 s clip
  (35.89 − 33.56). The pose step alone varies by up to 2.8 s between bench runs of the same clip,
  so one app upload per clip cannot split the overhead more finely than "a few seconds".
- Upload, queue wait and transcode are outside both measures (NFR-1).
- Both measures are far inside the limits: by the bench median the 10 s clip uses 23 % of its
  120 s budget and the 15 s clip 19 % of its 180 s budget (app span: 26 % and 20 %).

## Notes

- The bench median is the NFR-1 / SM-8 verdict (acceptance criterion); the app span is the
  cross-check. No limit, threshold or rule status was changed for this measurement.
- `samples/README.md` lists `speed-15s.mp4` as over the top, verified, **low** band. The app upload
  here showed over the top with **"confidence: medium"** (hand path 5 % of body height). The main
  finding matches; the band differs. Not investigated in this story (no product change); left as an
  open point for the author.
