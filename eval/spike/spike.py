"""Week-1 pose spike (Story 2.1). Throwaway: not engine code, not part of the backend.

Times MediaPipe Pose Full / Heavy (Tasks PoseLandmarker) and RTMPose-m (rtmlib, YOLOX-m
detector) on the trimmed swing window of 5 tuning clips, measures landmark stability at the
labelled events, and probes fps / duration / rotation of the clips and the pro-reference clip.

Run from the repository root in an isolated environment (deps are NOT in backend/pyproject.toml):

    uv run --no-project --python 3.14 --with mediapipe==1.2.3 --with rtmlib==0.0.16 \
        --with "onnxruntime==1.32.*" --with av --with pyyaml python eval/spike/spike.py download
    uv run ... python eval/spike/spike.py run

EVAL_DATA_DIR is read from the environment or from .env (never printed, never written to).
Only the tuning split and ekstra/pro-referanse are read. Outputs: eval/spike/results.json
(numbers only) and eval/spike/.out/ (git-ignored sample frame for the container check).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable

SPIKE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SPIKE_DIR.parents[1]
MODELS_DIR = SPIKE_DIR / ".models"
OUT_DIR = SPIKE_DIR / ".out"
RESULTS_PATH = SPIKE_DIR / "results.json"
LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"

# One clip per tuning series (spec Design Notes).
SPIKE_CLIPS = [
    "tuning/early-extension/IMG_3359.MOV",
    "tuning/loss-of-posture/IMG_3365.MOV",
    "tuning/over-the-top/IMG_3353.MOV",
    "tuning/ren/IMG_3373.MOV",
    "tuning/sway/IMG_3371.MOV",
]
PRO_REFERENCE = "ekstra/pro-referanse/pro-referanse.MP4"

WINDOW_BEFORE = 200  # frames before impact
WINDOW_AFTER = 40  # frames after impact
ADDRESS_WINDOW = 10  # still frames up to and including address
POSE_LONG_SIDE = 1280  # frames are scaled to this long side before pose (same as key frames)
NOMINAL_FPS = 120
COARSE_FPS = 15
SWING_WINDOW_FRAMES = 240
BUDGETS_S = {10: 120.0, 15: 180.0}  # NFR-1
MAX_CLIP_SECONDS = 15.0

# Joints scored for stability: hips, shoulders, wrists (anatomical sides).
STABILITY_JOINTS = ["l_shoulder", "r_shoulder", "l_hip", "r_hip", "l_wrist", "r_wrist"]
MEDIAPIPE_INDEX = {"l_shoulder": 11, "r_shoulder": 12, "l_wrist": 15, "r_wrist": 16, "l_hip": 23, "r_hip": 24}
COCO17_INDEX = {"l_shoulder": 5, "r_shoulder": 6, "l_wrist": 9, "r_wrist": 10, "l_hip": 11, "r_hip": 12}

MODELS: dict[str, dict[str, str]] = {
    "pose_landmarker_full": {
        "file": "pose_landmarker_full.task",
        "url": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task",
        "licence": "Apache-2.0",
    },
    "pose_landmarker_heavy": {
        "file": "pose_landmarker_heavy.task",
        "url": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/1/pose_landmarker_heavy.task",
        "licence": "Apache-2.0",
    },
    "rtmpose_m": {
        "file": "rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504.zip",
        "url": "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504.zip",
        "licence": "Apache-2.0",
    },
    "yolox_m_humanart": {
        "file": "yolox_m_8xb8-300e_humanart-c2c7a14a.zip",
        "url": "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/yolox_m_8xb8-300e_humanart-c2c7a14a.zip",
        "licence": "Apache-2.0",
    },
}
HF_MIRROR = ("https://download.openmmlab.com/mmpose/v1/projects/", "https://huggingface.co/Tau-J/RTMPose/resolve/main/")


# --------------------------------------------------------------------------- pure helpers


def median_interval_fps(pts_s: list[float]) -> int:
    """AD-15: fps = 1000 / median presentation-timestamp interval (ms), rounded."""
    ts = sorted(pts_s)
    intervals = [b - a for a, b in zip(ts, ts[1:]) if b > a]
    if not intervals:
        raise ValueError("need at least two distinct timestamps")
    return round(1.0 / statistics.median(intervals))


def average_fps(pts_s: list[float]) -> float:
    """avg_frame_rate as ffprobe reports it: frames / span (n-1 intervals over the span)."""
    ts = sorted(pts_s)
    span = ts[-1] - ts[0]
    if span <= 0:
        raise ValueError("need a positive span")
    return (len(ts) - 1) / span


def dominant_interval_share(pts_s: list[float], tolerance: float = 0.10) -> float:
    """Share of frame intervals within +-tolerance of the median interval."""
    ts = sorted(pts_s)
    intervals = [b - a for a, b in zip(ts, ts[1:]) if b > a]
    if not intervals:
        return 0.0
    med = statistics.median(intervals)
    return sum(1 for i in intervals if abs(i - med) <= tolerance * med) / len(intervals)


def trimmed_window(impact: int, n_frames: int, before: int = WINDOW_BEFORE, after: int = WINDOW_AFTER) -> tuple[int, int]:
    """Inclusive [max(0, impact-before), min(n_frames-1, impact+after)]."""
    if n_frames <= 0:
        raise ValueError("empty clip")
    return max(0, impact - before), min(n_frames - 1, impact + after)


def address_window(address: int, length: int = ADDRESS_WINDOW) -> tuple[int, int, int]:
    """Still window ending at address: [address-length, address]; if address < length it is
    [0, address]. Returns (start, end, n_frames_in_window)."""
    start = max(0, address - length)
    return start, address, address - start + 1


def jitter_px(points: list[tuple[float, float]]) -> float | None:
    """Std (population) of frame-to-frame displacement magnitude in px; None if < 2 displacements."""
    disp = [((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 for (x0, y0), (x1, y1) in zip(points, points[1:])]
    if len(disp) < 2:
        return None
    return statistics.pstdev(disp)


def projected_engine_s(
    decode_ms_per_frame: float,
    pose_ms_per_frame: float,
    duration_s: float,
    fps: int = NOMINAL_FPS,
    window_frames: int = SWING_WINDOW_FRAMES,
    coarse_fps: int = COARSE_FPS,
) -> float:
    """Conservative engine time: decode every frame + full-rate pose on the swing window +
    a coarse pose pass at coarse_fps over the whole clip (spec Design Notes)."""
    decode = decode_ms_per_frame * fps * duration_s
    window = pose_ms_per_frame * window_frames
    coarse = pose_ms_per_frame * coarse_fps * duration_s
    return (decode + window + coarse) / 1000.0


def ad15_findings(duration_s: float, median_fps: int, expected_fps: int | None = None, dominant_share: float = 1.0) -> list[str]:
    """Reasons the pro-reference / tuning probe would require an AD-15 amendment (empty = none).
    duration > 15 s, median fps != expected (exact), or no dominant frame interval (< 50 %)."""
    reasons = []
    if duration_s > MAX_CLIP_SECONDS:
        reasons.append(f"duration {duration_s:.2f} s > {MAX_CLIP_SECONDS:.0f} s")
    if expected_fps is not None and median_fps != expected_fps:
        reasons.append(f"median-interval fps {median_fps} != expected {expected_fps}")
    if dominant_share < 0.5:
        reasons.append(f"no dominant frame interval ({dominant_share:.0%} within 10 % of the median)")
    return reasons


def run_guarded(runners: dict[str, Callable[[], Any]]) -> dict[str, dict[str, Any]]:
    """Run each runner; a runner that raises is recorded as failed and the others continue."""
    out: dict[str, dict[str, Any]] = {}
    for name, fn in runners.items():
        try:
            out[name] = {"status": "ok", "value": fn()}
        except Exception as exc:  # noqa: BLE001 - spike: record any failure
            out[name] = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
    return out


def clockwise_degrees(rotation: float) -> int:
    """ffprobe displaymatrix rotation (counter-clockwise, e.g. -90) -> clockwise turn to display."""
    return int(round(-rotation)) % 360


def mean_or_none(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return statistics.fmean(vals) if vals else None


# --------------------------------------------------------------------------- environment


def eval_data_dir() -> Path:
    value = os.environ.get("EVAL_DATA_DIR", "").strip()
    if not value:
        env_file = REPO_ROOT / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("EVAL_DATA_DIR="):
                    value = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not value:
        sys.exit("EVAL_DATA_DIR is not set (environment or .env)")
    path = Path(value)
    if not path.is_dir():
        sys.exit("EVAL_DATA_DIR does not point to a folder")
    return path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_models() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for name, spec in MODELS.items():
        dst = MODELS_DIR / spec["file"]
        if not dst.exists():
            urls = [spec["url"]]
            if spec["url"].startswith(HF_MIRROR[0]):
                urls.append(HF_MIRROR[1] + spec["url"][len(HF_MIRROR[0]):])
            for url in urls:
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "pose-spike"})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        data = r.read()
                    dst.write_bytes(data)
                    print(f"downloaded {name} from {url}")
                    break
                except Exception as exc:  # noqa: BLE001
                    print(f"download failed for {name} from {url}: {exc}")
        if dst.suffix == ".zip" and dst.exists():
            target = MODELS_DIR / dst.stem
            if not target.exists():
                with zipfile.ZipFile(dst) as z:
                    z.extractall(target)
        if dst.exists():
            print(f"{name}: {dst.name} sha256={sha256_file(dst)} bytes={dst.stat().st_size}")


def onnx_in(zip_name: str) -> Path:
    found = sorted((MODELS_DIR / Path(zip_name).stem).rglob("*.onnx"))
    if not found:
        raise FileNotFoundError(f"no .onnx inside {zip_name}; run `spike.py download`")
    return found[0]


# --------------------------------------------------------------------------- probing


def probe(clip: Path) -> dict[str, Any]:
    stream = json.loads(
        subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name,width,height,avg_frame_rate,r_frame_rate,duration,nb_frames:"
             "stream_side_data=rotation:stream_tags=rotate:format=duration",
             "-of", "json", str(clip)],
            check=True, capture_output=True, text=True,
        ).stdout
    )
    s = stream["streams"][0]
    rotation = 0.0
    for sd in s.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = float(sd["rotation"])
    if not rotation and "rotate" in (s.get("tags") or {}):
        rotation = -float(s["tags"]["rotate"])
    pts_out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time",
         "-of", "csv=p=0", str(clip)],
        check=True, capture_output=True, text=True,
    ).stdout
    pts = sorted(float(x) for x in pts_out.split() if x.strip() and x.strip() != "N/A")
    duration = float(stream.get("format", {}).get("duration") or s.get("duration") or 0.0)
    w, h = int(s["width"]), int(s["height"])
    cw = clockwise_degrees(rotation)
    upright = (h, w) if cw in (90, 270) else (w, h)
    return {
        "codec": s.get("codec_name"),
        "coded_size": [w, h],
        "upright_size": list(upright),
        "rotation": rotation,
        "duration_s": round(duration, 3),
        "frames": len(pts),
        "avg_frame_rate": s.get("avg_frame_rate"),
        "avg_frame_rate_value": round(float(Fraction(s["avg_frame_rate"])), 2) if s.get("avg_frame_rate") not in (None, "0/0") else None,
        "r_frame_rate": s.get("r_frame_rate"),
        "median_interval_fps": median_interval_fps(pts),
        "avg_fps_from_pts": round(average_fps(pts), 2),
        "dominant_interval_share": round(dominant_interval_share(pts), 3),
        "frames_before_first_dominant": _leading_off_rate(pts),
    }


def _leading_off_rate(pts: list[float]) -> int:
    """Number of leading frames whose interval is off the median (the 60 fps start on 4K120)."""
    intervals = [b - a for a, b in zip(pts, pts[1:]) if b > a]
    med = statistics.median(intervals)
    n = 0
    for i in intervals:
        if abs(i - med) <= 0.1 * med:
            break
        n += 1
    return n


# --------------------------------------------------------------------------- models


class MediaPipeRunner:
    def __init__(self, model_file: Path):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode

        self._mp = mp
        opts = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model_file.read_bytes()),
            running_mode=RunningMode.VIDEO,
            num_poses=1,
        )
        self._lm = PoseLandmarker.create_from_options(opts)
        self._last_ts = -1

    def __call__(self, rgb, t_ms: int) -> dict[str, tuple[float, float, float]] | None:
        ts = max(int(t_ms), self._last_ts + 1)
        self._last_ts = ts
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        res = self._lm.detect_for_video(image, ts)
        if not res.pose_landmarks:
            return None
        lms = res.pose_landmarks[0]
        return {j: (lms[i].x, lms[i].y, float(lms[i].visibility or 0.0)) for j, i in MEDIAPIPE_INDEX.items()}

    def close(self) -> None:
        self._lm.close()


class RTMPoseRunner:
    def __init__(self):
        from rtmlib import YOLOX, RTMPose

        self.det = YOLOX(str(onnx_in(MODELS["yolox_m_humanart"]["file"])), model_input_size=(640, 640), backend="onnxruntime", device="cpu")
        self.pose = RTMPose(str(onnx_in(MODELS["rtmpose_m"]["file"])), model_input_size=(192, 256), backend="onnxruntime", device="cpu")
        self.det_ms: list[float] = []
        self.pose_ms: list[float] = []

    def __call__(self, rgb, t_ms: int) -> dict[str, tuple[float, float, float]] | None:
        import numpy as np

        bgr = np.ascontiguousarray(rgb[:, :, ::-1])
        h, w = bgr.shape[:2]
        t0 = time.perf_counter()
        boxes = self.det(bgr)
        t1 = time.perf_counter()
        if len(boxes) == 0:
            self.det_ms.append((t1 - t0) * 1000)
            return None
        areas = [(b[2] - b[0]) * (b[3] - b[1]) for b in boxes]
        box = boxes[int(np.argmax(areas))]
        kpts, scores = self.pose(bgr, bboxes=[box])
        t2 = time.perf_counter()
        self.det_ms.append((t1 - t0) * 1000)
        self.pose_ms.append((t2 - t1) * 1000)
        k, s = kpts[0], scores[0]
        # SimCC scores are not a probability; clip to 0..1 as the adapter's visibility mapping.
        return {j: (float(k[i][0]) / w, float(k[i][1]) / h, float(min(1.0, max(0.0, s[i])))) for j, i in COCO17_INDEX.items()}

    def close(self) -> None:
        pass


MODEL_FACTORIES: dict[str, Callable[[], Any]] = {
    "mediapipe_full": lambda: MediaPipeRunner(MODELS_DIR / MODELS["pose_landmarker_full"]["file"]),
    "mediapipe_heavy": lambda: MediaPipeRunner(MODELS_DIR / MODELS["pose_landmarker_heavy"]["file"]),
    "rtmpose_m": RTMPoseRunner,
}


# --------------------------------------------------------------------------- decoding


def iter_frames(clip: Path, rotation: float, last_index: int):
    """Yield (frame_index, t_ms, rgb_scaled, decode_ms) in presentation order, upright,
    scaled to POSE_LONG_SIDE, for frames 0..last_index."""
    import av
    import numpy as np

    cw = clockwise_degrees(rotation)
    with av.open(str(clip)) as container:
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        w, h = stream.codec_context.width, stream.codec_context.height
        scale = POSE_LONG_SIDE / max(w, h)
        sw, sh = int(round(w * scale / 2) * 2), int(round(h * scale / 2) * 2)
        tb = float(stream.time_base)
        idx = 0
        t0 = time.perf_counter()
        for frame in container.decode(stream):
            arr = frame.to_ndarray(width=sw, height=sh, format="rgb24")
            if cw == 90:
                arr = np.rot90(arr, k=-1)
            elif cw == 180:
                arr = np.rot90(arr, k=2)
            elif cw == 270:
                arr = np.rot90(arr, k=1)
            arr = np.ascontiguousarray(arr)
            t1 = time.perf_counter()
            yield idx, int(round(frame.pts * tb * 1000)), arr, (t1 - t0) * 1000
            idx += 1
            if idx > last_index:
                break
            t0 = time.perf_counter()


# --------------------------------------------------------------------------- spike run


def run_clip(clip: Path, rel: str, events: dict[str, int], info: dict[str, Any], save_sample: bool) -> dict[str, Any]:
    start, end = trimmed_window(events["impact"], info["frames"])
    a_start, a_end, a_len = address_window(events["address"])
    up_w, up_h = info["upright_size"]
    runners: dict[str, Any] = {}
    failures: dict[str, str] = {}
    load_s: dict[str, float] = {}
    for name, factory in MODEL_FACTORIES.items():
        t0 = time.perf_counter()
        status = run_guarded({name: factory})[name]
        if status["status"] == "ok":
            runners[name] = status["value"]
            load_s[name] = round(time.perf_counter() - t0, 2)
        else:
            failures[name] = status["error"]

    decode_ms: list[float] = []
    pose_ms: dict[str, list[float]] = {n: [] for n in runners}
    poses: dict[str, dict[int, Any]] = {n: {} for n in runners}
    for idx, t_ms, rgb, dms in iter_frames(clip, info["rotation"], end):
        decode_ms.append(dms)
        if idx < start:
            continue
        if save_sample and idx == events["impact"]:
            _save_jpeg(rgb, OUT_DIR / "sample.jpg")
        for name in list(runners):
            try:
                t0 = time.perf_counter()
                poses[name][idx] = runners[name](rgb, t_ms)
                pose_ms[name].append((time.perf_counter() - t0) * 1000)
            except Exception as exc:  # noqa: BLE001
                failures[name] = f"{type(exc).__name__}: {exc} (frame {idx})"
                runners.pop(name).close()
                pose_ms.pop(name, None)
    split_ms: dict[str, dict[str, float]] = {}
    for name, r in runners.items():
        if getattr(r, "det_ms", None) and r.pose_ms:
            split_ms[name] = {"detector_ms_per_frame": round(statistics.fmean(r.det_ms), 2),
                              "pose_only_ms_per_frame": round(statistics.fmean(r.pose_ms), 2)}
        r.close()

    n_window = end - start + 1
    decode_window_ms = sum(decode_ms[start:end + 1])
    models_out: dict[str, Any] = {}
    for name, times in pose_ms.items():
        if name in failures or not times:
            continue
        p = poses[name]
        vis = {}
        for ev, f in events.items():
            j = p.get(f)
            vis[ev] = {jn: (round(j[jn][2], 3) if j else 0.0) for jn in STABILITY_JOINTS}
        jit = {}
        for jn in STABILITY_JOINTS:
            pts = [(p[f][jn][0] * up_w, p[f][jn][1] * up_h) for f in range(a_start, a_end + 1) if p.get(f)]
            v = jitter_px(pts)
            jit[jn] = round(v, 2) if v is not None else None
        missing = sum(1 for f in range(start, end + 1) if not p.get(f))
        entry = {
            "pose_ms_per_frame": round(statistics.fmean(times), 2),
            "pose_ms_median": round(statistics.median(times), 2),
            "s_per_clip_window": round((sum(times) + decode_window_ms) / 1000, 2),
            "frames_without_person": missing,
            "visibility": vis,
            "address_jitter_px": jit,
            "address_jitter_px_mean": round(mean_or_none(list(jit.values())) or 0.0, 2),
            "load_s": load_s.get(name),
        }
        entry.update(split_ms.get(name, {}))
        models_out[name] = entry
    return {
        "clip": rel,
        "events": events,
        "window": [start, end],
        "window_frames": n_window,
        "address_window": [a_start, a_end],
        "address_window_frames": a_len,
        "decode_ms_per_frame": round(statistics.fmean(decode_ms), 2),
        "models": models_out,
        "failures": failures,
    }


def _save_jpeg(rgb, path: Path) -> None:
    import av

    path.parent.mkdir(parents=True, exist_ok=True)
    frame = av.VideoFrame.from_ndarray(rgb, format="rgb24")
    with av.open(str(path), "w", format="image2") as out:
        s = out.add_stream("mjpeg")
        s.width, s.height, s.pix_fmt = rgb.shape[1], rgb.shape[0], "yuvj420p"
        for pkt in s.encode(frame):
            out.mux(pkt)
        for pkt in s.encode():
            out.mux(pkt)


def summarise(clips: list[dict[str, Any]]) -> dict[str, Any]:
    decode = statistics.fmean(c["decode_ms_per_frame"] for c in clips)
    names = sorted({n for c in clips for n in c["models"]} | {n for c in clips for n in c["failures"]})
    summary: dict[str, Any] = {"decode_ms_per_frame": round(decode, 2), "models": {}}
    for n in names:
        rows = [c["models"][n] for c in clips if n in c["models"]]
        if not rows:
            summary["models"][n] = {"status": "failed", "errors": sorted({c["failures"][n] for c in clips if n in c["failures"]})}
            continue
        pose = statistics.fmean(r["pose_ms_per_frame"] for r in rows)
        vis = {
            ev: {jn: round(statistics.fmean(r["visibility"][ev][jn] for r in rows), 3) for jn in STABILITY_JOINTS}
            for ev in ("address", "top", "impact")
        }
        summary["models"][n] = {
            "status": "ok" if len(rows) == len(clips) else "partial",
            "clips": len(rows),
            "pose_ms_per_frame": round(pose, 2),
            "s_per_clip_window": round(statistics.fmean(r["s_per_clip_window"] for r in rows), 2),
            "visibility_mean": vis,
            "visibility_mean_all": round(statistics.fmean(v for ev in vis.values() for v in ev.values()), 3),
            "address_jitter_px_mean": round(statistics.fmean(r["address_jitter_px_mean"] for r in rows), 2),
            "projected_s": {
                f"{d}s": {"engine_s": round(projected_engine_s(decode, pose, d), 1), "budget_s": b,
                          "meets": projected_engine_s(decode, pose, d) < b}
                for d, b in BUDGETS_S.items()
            },
        }
    return summary


def run() -> None:
    import yaml

    data = eval_data_dir()
    labels = {c["clip_file"]: c for c in yaml.safe_load(LABELS_PATH.read_text(encoding="utf-8"))["clips"]}
    probes: dict[str, Any] = {}
    for rel in SPIKE_CLIPS + [PRO_REFERENCE]:
        info = probe(data / rel)
        expected = NOMINAL_FPS if rel.startswith("tuning/") else None
        info["ad15_findings"] = ad15_findings(info["duration_s"], info["median_interval_fps"], expected, info["dominant_interval_share"])
        probes[rel] = info
        print(f"probe {rel}: median {info['median_interval_fps']} fps, avg {info['avg_frame_rate']}, rot {info['rotation']}, {info['duration_s']} s")
    clips = []
    for i, rel in enumerate(SPIKE_CLIPS):
        label = labels[rel]
        assert label["split"] == "tuning", "the spike never reads the evaluation split"
        print(f"timing {rel} ...", flush=True)
        res = run_clip(data / rel, rel, label["events"], probes[rel], save_sample=(i == 0))
        clips.append(res)
        print(json.dumps({k: v["pose_ms_per_frame"] for k, v in res["models"].items()}), res["failures"] or "", flush=True)
    import av
    import mediapipe
    import onnxruntime

    results = {
        "story": "2.1",
        "created": time.strftime("%Y-%m-%d"),
        "machine": {
            "cpu": platform.processor(),
            "os": platform.platform(),
            "logical_cpus": os.cpu_count(),
            "python": platform.python_version(),
            "mediapipe": mediapipe.__version__,
            "rtmlib": _dist_version("rtmlib"),
            "onnxruntime": onnxruntime.__version__,
            "av": av.__version__,
        },
        "method": {
            "window": f"[max(0, impact-{WINDOW_BEFORE}), impact+{WINDOW_AFTER}] clamped to the clip",
            "pose_input": f"upright frame scaled to {POSE_LONG_SIDE} px long side (resize counted in decode)",
            "decode_ms_per_frame": "PyAV decode + scale + rotate, every frame from 0 to the window end",
            "mediapipe": "Tasks PoseLandmarker, RunningMode.VIDEO, num_poses=1, CPU",
            "rtmpose_m": "rtmlib YOLOX-m (humanart, 640x640) every frame + RTMPose-m body7 256x192 on the largest box, onnxruntime CPU",
            "visibility": "MediaPipe landmark visibility; RTMPose SimCC score clipped to 0..1 (different scales)",
            "jitter": "population std of frame-to-frame displacement in px of the upright full-resolution frame, per joint, mean of hips/shoulders/wrists",
            "projection": f"decode ms x {NOMINAL_FPS} fps x duration + pose ms x {SWING_WINDOW_FRAMES} + pose ms x {COARSE_FPS} fps x duration",
        },
        "probes": probes,
        "clips": clips,
        "summary": summarise(clips),
        "models": {n: {**m, "sha256": sha256_file(MODELS_DIR / m["file"])} for n, m in MODELS.items() if (MODELS_DIR / m["file"]).exists()},
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {RESULTS_PATH.relative_to(REPO_ROOT)}")
    print(json.dumps(results["summary"], indent=2))


def _dist_version(name: str) -> str:
    from importlib.metadata import version

    return version(name)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "download":
        download_models()
    elif cmd == "run":
        try:
            run()
        except SystemExit:
            raise
        except Exception:
            traceback.print_exc()
            sys.exit(1)
    else:
        sys.exit("usage: spike.py [download|run]")
