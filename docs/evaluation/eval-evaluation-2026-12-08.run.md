# Run record: evaluation split, 2026-12-08 (Story 8.4)

The held-back evaluation split was run **once**, with the thresholds frozen since Story 2.12
(`fa0c215`). The report is saved byte for byte as
[`eval-evaluation-2026-12-08.txt`](eval-evaluation-2026-12-08.txt) (stdout of the run, UTF-8,
no BOM, not edited).

| Item | Value |
|---|---|
| Local date and time | 2026-12-08, started 15:01:30 +01:00, ended 15:10:58 +01:00 (report header: `2026-12-08T14:01:42+00:00`, container clock in UTC) |
| Commit (HEAD at the run) | `44c305ff0f6128e1c7f9cf63e7b52aa29b100533` ("Story 8.4: print SM-4 details, SM-6 reasons and observations in the eval report"); working tree clean |
| Branch | `epic-8` |
| Backend image | `g121-naalsund-backend`, id `sha256:794bb51774b8d9986997e45309853f1e7b45737cefab4b931a8d2005de26d8a1`, built 2026-12-08T13:59:10Z by `docker compose build backend` from the commit above (Docker 29.7.2, Compose v5.4.0) |
| Rule table | `config/rules.yaml` mounted read-only; `rules_hash` `78cc83117e70b0e80cc39c4475ce8a36e8026520ed8f364e22a3281c84ecb70b` (in the report header) |
| Pose backend / event detector | `mediapipe` / `wrist` (in the report header) |
| Exit code | `0` |
| SHA-256 of the report file | `113e4dc55981525d592ad48cd42da7b3c8da97d71406397d88091890b674ca38` |
| Restarts before the first clip | none: the first and only start analysed all 18 clips |

## Command

As written in the acceptance criteria (PowerShell form):

```powershell
docker compose run --rm -v "${env:EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split evaluation
```

As run, from Git Bash in the repository root, with `${env:EVAL_DATA_DIR}` expanded to the
`EVAL_DATA_DIR` value of the author's `.env` (`D:/IBE160 Prog m KI/AIcoach-eval-data`) and path
conversion off so `/eval-data` is not rewritten:

```bash
MSYS_NO_PATHCONV=1 docker compose run --rm -v "D:/IBE160 Prog m KI/AIcoach-eval-data:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split evaluation > D:/tmp-aicoach/eval-stdout.txt 2> D:/tmp-aicoach/eval-stderr.txt; echo $?
```

The run started the `db` service (a dependency of `backend`); it was stopped afterwards with
`docker compose stop`.

## Progress lines (stderr)

The 18 clips of the split, in label order (Compose start-up lines and MediaPipe/LiteRT log lines
left out):

```
aicoach-engine: analysing evaluering/annen-feil/kort-sving.MOV
aicoach-engine: analysing evaluering/annen-feil/under-plan.MOV
aicoach-engine: analysing evaluering/early-extension/IMG_3360.MOV
aicoach-engine: analysing evaluering/early-extension/IMG_3361.MOV
aicoach-engine: analysing evaluering/early-extension/IMG_3363.MOV
aicoach-engine: analysing evaluering/loss-of-posture/IMG_3364.MOV
aicoach-engine: analysing evaluering/loss-of-posture/IMG_3367.MOV
aicoach-engine: analysing evaluering/loss-of-posture/IMG_3368.MOV
aicoach-engine: analysing evaluering/over-the-top/IMG_3354.MOV
aicoach-engine: analysing evaluering/over-the-top/IMG_3355.MOV
aicoach-engine: analysing evaluering/over-the-top/IMG_3358.MOV
aicoach-engine: analysing evaluering/ren/IMG_3374.MOV
aicoach-engine: analysing evaluering/ren/IMG_3375.MOV
aicoach-engine: analysing evaluering/ren/lang-demo-sving.MP4
aicoach-engine: analysing evaluering/sway/IMG_3369.MOV
aicoach-engine: analysing evaluering/sway/IMG_3370.MOV
aicoach-engine: analysing evaluering/face-on/face-on.MP4
aicoach-engine: analysing evaluering/utenfor-bildet/IMG_3380.MP4
```

No clip was missing and no clip errored (report sections "Missing" and "Errors": none).

## After the run

- No clip of the evaluation split was run again, alone or in a group, and nothing was tuned on it.
- Two of the three active faults failed SM-1 (early extension 1 of 3, loss of posture 0 of 3), so
  the FR-9 fallback set `status: possible_only` on those two faults in `config/rules.yaml` after
  the run. `rules_hash` before: `78cc83117e70b0e80cc39c4475ce8a36e8026520ed8f364e22a3281c84ecb70b`;
  after: `5c35c43ea7e48d05b7a18868877d67a67dbee8265b1ece738e805cd6e65f28cb`. The figures in the
  report and the summary are those of this run, **before** the edit. See
  [`summary-sm1-sm6.md`](summary-sm1-sm6.md).
