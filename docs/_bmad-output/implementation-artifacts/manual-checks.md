# Manual checks

One line per check that needs a person (D2). Format: story — what to check — how.

## Pending

- 1.1 — A phone on the same Wi-Fi loads the app and the health check — `docker compose up --build`, add the firewall rule from README "Phone on the same Wi-Fi", set the network to Private, open `http://<laptop-ip>:8080` and `http://<laptop-ip>:8080/api/health` on the phone.
- 1.1 — Dev mode serves the phone — set `DEV_LAN_ORIGIN=<laptop-ip>` in `.env`, run the README "Dev" terminals, open `http://<laptop-ip>:8080` on the phone and check the page loads with no blocked dev assets.
- 1.1 — Remove verification leftovers when no longer needed — compose project `aicoach-s11` (stopped containers, volumes `aicoach-s11_data`/`aicoach-s11_pgdata`, images `aicoach-s11-backend`/`aicoach-s11-frontend`) and the scratchpad copies `clone-s11`/`clone-s11b`.
- 2.1 — Re-time the pose backend on the hand-in laptop if it is not the i7-4770 desktop the spike ran on — run the `spike.py run` command from `eval/spike/notes.md` (or `aicoach-engine bench` once Story 2.11 exists) and check MediaPipe Full still meets NFR-1 (10 s < 120 s, 15 s < 180 s).
- 2.1 — Real iPhone slow-motion export (AD-15, D4 only partly answered) — export a slow-motion clip through the phone's file picker, read it with `probe()` from `eval/spike/spike.py`, and check that the median-interval fps is the capture fps and the duration is real time; amend AD-15 if not.
- 2.1 — Native linux/arm64 run (best effort, AD-25) — on an Apple Silicon machine, run the `container_check.py` docker command from `eval/spike/notes.md` with `--platform linux/arm64` and check for 33 landmarks.
- 2.3 — Filming conditions of the labelled clips (>= 120 fps, down-the-line view, set distance, one person in frame) — cannot be checked automatically without decoding evaluation clips, which `fordeling.md` reserves for Story 8.4; the author confirms from the phone/recording notes (tuning clips read 120 fps in the 2.1 spike).
- 2.3 — Off-laptop backup of `EVAL_DATA_DIR` (recorded as done 2026-11-30, "copied to another disk", in the author log) — confirm the disk is outside the laptop and holds the trimmed clips, `fordeling.md` and `_merking/`; name the disk or place in the `# Backup:` line of `eval/labels.yaml` if wanted.

- 2.12 — Remove the pose caches when no longer needed — `D:/IBE160 Prog m KI/aicoach-pose-cache/` (host and container `.npz` tracks of the tuning clips, outside the repo).
- 2.12 — Default tune cache refused on this laptop — the home folder (`%USERPROFILE%`) is a Git working tree, so `<temp>/aicoach-pose-cache` counts as inside one; pass `--cache` or `POSE_CACHE_DIR` outside it (or remove the stray `%USERPROFILE%/.git` if it is unintended).
- 1.2 — A real phone on the same Wi-Fi shows the "Mock mode" label — run the README "Dev" terminals (or `docker compose up --build`) with `LLM_MODE=mock`, open `http://<laptop-ip>:8080/` on the phone and check "AIcoach" and "Mock mode" are shown (only a 390×844 browser resize was checked).
- 1.3 — Fonts render offline on a phone — run the README "Dev" terminals (or `docker compose up --build`), turn mobile data off on a phone on the same Wi-Fi, open `http://<laptop-ip>:8080/` and check the wordmark is in Newsreader (serif, "AI" italic clay) and "Mock mode" in Figtree (only a desktop browser with Google font hosts blocked was checked).
- 1.3 — Visual sign-off of the coach mark, wordmark and buttons — compare the home page and the `Button` variants (primary, disabled, secondary, dark) with `mockups/02-upload.svg` and DESIGN.md → Buttons; screenshots in `screenshots/1-3-make-aicoach-look-like-itself-design-tokens-self-hosted-font/`.
- 1.4 — Sign up from a real phone over plain HTTP — run the README "Dev" terminals (or `docker compose up --build`), open `http://<laptop-ip>:8080/signup` on a phone on the same Wi-Fi, create an account and check it lands on "New swing" signed in (the cookie has no `Secure` flag over HTTP), that the form works with the on-screen keyboard, and whether iOS Safari zooms into the 14px inputs.
- 1.4 — 200 % text on `/signup` — set the browser text size (or zoom) to 200 % and check every line, the consent checkbox and "Create account" stay readable and usable without horizontal scrolling or overlap.
- 1.4 — Remove verification leftovers when no longer needed — test accounts `d12-…@example.com` / `d12b-…@example.com` in the dev database and the scratch database `aicoach_test` on the Compose `db` (used by `pytest -m pg`; drop with `docker compose exec db dropdb -U aicoach aicoach_test`).
- 1.5 — Sign in from a real phone over plain HTTP — run the README "Dev" terminals (or `docker compose up --build`), open `http://<laptop-ip>:8080/swing/new` on a phone on the same Wi-Fi, check it goes to `/signin?next=%2Fswing%2Fnew`, sign in and check it lands back on "New swing".
- 1.5 — 200 % text on `/signin` and the not-found page — set the browser text size (or zoom) to 200 % and check "Welcome back", both inputs, "Sign in", "Create an account" and "This analysis doesn't exist or isn't yours." stay readable and usable without horizontal scrolling.
- 1.5 — Remove verification leftovers when no longer needed — test account `d12-15-…@example.com` in the dev database.
- 1.6 — Shell and account on a real phone over plain HTTP — run the README "Dev" terminals (or `docker compose up --build`), sign in on a phone on the same Wi-Fi, open ≡ (menu sheet with "New swing", the three links and "Mock mode"), close it with a swipe down and a scrim tap, open Account and tap "Sign out"; check it lands on `/` and `/account` then asks you to sign in.
- 1.6 — 200 % text on the shell and `/account` — set the browser text size (or zoom) to 200 % at 1440 px and at 390 px and check the rail/menu links, "New swing", the page title, the email and "Sign out" stay readable and usable without horizontal scrolling; check the focus ring on every control and that tab order goes rail → page.
- 1.6 — Visual sign-off of the rail, top bar, menu sheet and account page against `mockups/02-upload.svg` and `mockups/05-other-pages.svg` — screenshots in `screenshots/1-6-signed-in-app-shell-account-page-sign-out/`.
- 1.6 — Remove verification leftovers when no longer needed — test account `d12-16-…@example.com` in the dev database.
- 1.7 — 200 % text on the landing — set the browser text size (or zoom) to 200 % at 1440 px and at 390 px and check the header links, hero, example card, the five sections and the closing band lose no content and need no horizontal scroll; check the focus ring and tab order on the header links and CTAs.
- 1.7 — Landing on a real phone over plain HTTP, and visual sign-off against `mockups/01-landing.svg` — screenshots in `screenshots/1-7-landing-page-explains-aicoach-honestly/`.
- 1.7 — Remove verification leftovers when no longer needed — test account `landing17-…@example.com` in the dev database.
- 1.8 — Delete account on a real phone over plain HTTP — sign in on a phone on the same Wi-Fi, open Account → "Delete account", close the sheet with a swipe down, reopen it, tap "Delete everything" and check it lands on the landing page `/` signed out.
- 1.8 — 200 % text on the delete sheet — at 1344 px and 390 px with text at 200 %, check the title, consequences and both actions lose no content; check the focus ring on the title (keyboard open), "Delete everything" and "Keep my account".
- 1.8 — Visual sign-off of "Delete account" and the delete sheet against `mockups/05-other-pages.svg` — screenshots in `screenshots/1-8-delete-my-account/`.
- 1.8 — Remove verification leftovers when no longer needed — test accounts `d12-18…@example.com` in the dev database (the re-signed-up `d12-18d-…` and two sign-out-only accounts; the deleted ones are gone).

- 3.1 — 200 % text on the filming guide — at 360 px with browser text at 200 %, open `/guide` and all six `/guide/{slug}` pages: no horizontal scroll, all text readable, Back / Next (and "I'm ready to film") in the bottom third, 44×44 hit areas, the teal focus ring on every row link, header link and button.
- 3.1 — Filming guide on a real phone over plain HTTP, and visual sign-off — open `http://<laptop-ip>:8080/guide` on a phone on the same Wi-Fi, page through the six steps, and compare with `mockups/05-other-pages.svg` ("Filming guide" and "Filming guide · step"); screenshots in `screenshots/3-1-filming-guide-on-a-phone/`.
- 3.1 — Remove verification leftovers when no longer needed — test account `guide-3-1-…@example.com` in the dev database.
- 3.2 — Remove verification leftovers when no longer needed — test account `d12-32-…@example.com` in the dev database if it remains (upload through Caddy from a phone on the same Wi-Fi is covered by Story 3.6).
- 3.3 — Remove verification leftovers when no longer needed — test account `d12-33-…@example.com` in the dev database if it remains; the live step log is seen in the UI in Story 3.5.

## Blocked
