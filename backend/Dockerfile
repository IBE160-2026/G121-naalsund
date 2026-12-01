# AIcoach backend: FastAPI + engine, one process (AD-5). Built for linux/amd64 (AR-3).
FROM --platform=linux/amd64 python:3.14-slim

# ffmpeg for ffprobe/transcode; libegl1/libgles2 for the pose backend (AD-13).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libegl1 libgles2 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /bin/

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first (cached layer), then the source.
COPY pyproject.toml uv.lock .python-version ./
COPY engine/pyproject.toml engine/pyproject.toml
RUN uv sync --frozen --no-dev --no-install-workspace

# Pose model files listed in models/MANIFEST.yaml are fetched here, once, and
# SHA-256 checked; a mismatch fails the build (AD-13). Never fetched at runtime.
# Own layer before the source, so a code change does not re-download them.
COPY models/MANIFEST.yaml models/MANIFEST.yaml
COPY scripts/fetch_models.py scripts/fetch_models.py
RUN /app/.venv/bin/python scripts/fetch_models.py --manifest models/MANIFEST.yaml --dest /app/models

COPY . .
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH" \
    MODELS_DIR=/app/models

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
