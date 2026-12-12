# Sample clips

Swing clips for trying AIcoach without filming anything. Drop `ott-01.mp4` on **New swing** first
for the full verified mock-mode result: over the top with its fault chain, drill and mobility
exercise. As an optional second example, drop `ee-01.mp4`: since Story 8.4 it shows early extension
as a **possible** fault, not a verified one ("No verified fault found").

## Author and consent

Every clip shows only the author, Christian Naalsund, filmed on 2026-11-27 (iPhone 16 Pro, 4K,
120 fps, down-the-line view). The author consents to publishing these clips in this public
repository and to their use for trying, testing and demonstrating AIcoach. They come from the
author's **tuning** set and the long demo clip; no clip comes from the evaluation set, and no
third-party clip is bundled.

## Clips

Duration, fps and main finding are the engine's own output (`aicoach-engine analyse`, MediaPipe
Full, rule table as frozen after Story 2.12, with early extension and loss of posture set to
`possible_only` after the evaluation run in Story 8.4). Mock mode changes only the explanation
text, not the finding.

| File | Source | Duration | fps | Expected main finding | Size | SHA-256 |
|---|---|---|---|---|---|---|
| `ee-01.mp4` | tuning set, early extension | 2.08 s | 120 | `no_fault` (early extension possible, low band) | 5.5 MB (5 776 113 B) | `354cc47f5ca8224a63512c8e8412796e53cc3023c3b88ee0ac4b833fece3d0d2` |
| `clean-01.mp4` | tuning set, clean swing | 1.70 s | 120 | `no_fault` | 1.8 MB (1 856 829 B) | `50f3cef4b6b3fbd2ce97b406912d126f5db56a73cacb0a3a54f1b4e309477383` |
| `lop-01.mp4` | tuning set, loss of posture | 1.68 s | 120 | `no_fault` (loss of posture possible) | 1.9 MB (1 950 672 B) | `a1aee26bd12885720809269b88c0f7d1a205d5115d138a4b5d90e6864ad1b94d` |
| `ott-01.mp4` | tuning set, over the top | 2.34 s | 120 | `over_the_top` (verified, medium band) | 2.6 MB (2 722 636 B) | `00dc9c83f89923f58bc7f4a12cd0c4722b54b4b58a7681027ac065c4f3f3ba94` |
| `speed-10s.mp4` | long demo, 10 s cut (whole swing, no rehearsal) | 10.00 s | 120 | `no_fault` | 2.2 MB (2 305 255 B) | `f3eadc72547b559ce041b1c1812f41371115eefcafe1bc4d3d5d5c590dedfb08` |
| `speed-15s.mp4` | long demo (`lang-demo-14_5s`) | 14.51 s | 120 | `over_the_top` (verified, medium band) | 3.0 MB (3 173 802 B) | `1e5987247378bdca87f58121dfc086384816239181b6593c8686680b5894a0cd` |

Total: 17.8 MB (17 785 307 bytes). That is under about 20 MB, so the clips are committed as
**plain Git files**; Git LFS is not needed.

Notes:

- `lop-01.mp4` gives **no verified fault**: the posture change stays below the fault threshold, so
  loss of posture is only "possible". It is still bundled as the loss-of-posture example from the
  tuning set (D7), and it shows how AIcoach reports a possible fault without calling it verified.
- `speed-10s.mp4` and `speed-15s.mp4` are for the speed bench (Story 8.5). `speed-10s.mp4` is
  a 10 s cut (5.4–15.4 s) of the uncut long demo that holds the whole swing and leaves out the practice swing
  before it. `speed-15s.mp4` is the whole long demo, practice swing included; the engine still
  finds one swing in it. Its "over the top" finding is the engine's reading of this long clip, not
  a label.
- `ee-01.mp4` was a verified early extension (low band) until Story 8.4. Early extension then
  failed SM-1 on the evaluation set (1 of 3), so FR-9 set it to `possible_only`: the engine still
  measures it, but reports it at most as "possible" (see
  [docs/evaluation/summary-sm1-sm6.md](../docs/evaluation/summary-sm1-sm6.md)).
- `ee-01.mp4` is encoded at higher quality (CRF 16) because its hip measurement sits close to the
  fault threshold (about 0.097 against 0.094 of body height).

## How the clips were made

Each clip was re-encoded from the original with FFmpeg: the 4K HEVC originals would be about
500 MB together. The output is 1080×1920 H.264 at the unchanged frame rate, with no audio and no
metadata (no GPS, creation time or device tags):

```
ffmpeg -i <src> [-ss <start> -t <length>] -map 0:v:0 -map_metadata -1 -map_chapters -1 -an \
  -vf scale=-2:1920:flags=lanczos -c:v libx264 -preset slow -crf <crf> -pix_fmt yuv420p \
  -fps_mode passthrough -movflags +faststart -fflags +bitexact <out>.mp4
```

CRF 16 for `ee-01`, 20 for the other short clips, 26 for the speed clips. `speed-10s` uses
`-ss 5.4 -t 10` on the uncut original.
