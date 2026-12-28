# --------------------------------------------------
# Base image
# --------------------------------------------------
FROM python:3.13-slim-bookworm

# --------------------------------------------------
# Python environment
# --------------------------------------------------
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1 \
    PYTHONPATH=/app/backend

WORKDIR /app

# --------------------------------------------------
# Linux system dependencies
# --------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    libgomp1 \
    libglib2.0-0 \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-deu \
    && rm -rf /var/lib/apt/lists/*

# --------------------------------------------------
# Install Python dependencies
# --------------------------------------------------
COPY requirements.txt /app/requirements.txt

# Install CPU-only PyTorch from the official index.
# The requirements file pins torch==2.15.0;
# its constraint accepts the installed 2.15.0+cpu build.
RUN python -m pip install --no-cache-dir \
    --index-url https://download.pytorch.org/whl/cpu \
    --no-deps \
    "torch==2.15.0+cpu"

# Install remaining project dependencies.
RUN python -m pip install --no-cache-dir \
    -r /app/requirements.txt

# --------------------------------------------------
# Create non-root application user
# --------------------------------------------------
RUN groupadd --system app \
    && useradd --system \
       --gid app \
       --home-dir /app \
       --shell /usr/sbin/nologin \
       app \
    && mkdir -p /app/storage/documents \
       /opt/huggingface \
    && chown -R app:app \
       /app/storage \
       /opt/huggingface \
       /app

# --------------------------------------------------
# Copy backend application
# --------------------------------------------------
COPY --chown=app:app backend/ /app/backend/

WORKDIR /app/backend

# --------------------------------------------------
# Verify critical dependencies
# --------------------------------------------------
RUN python -c "import torch, cv2, redis, rq, pytesseract; assert torch.version.cuda is None; print('PyTorch:', torch.__version__); print('OpenCV:', cv2.__version__); print('Redis:', redis.__version__); print('RQ:', rq.__version__)" \
    && tesseract --list-langs

# --------------------------------------------------
# Runtime
# --------------------------------------------------
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s \
    --timeout=5s \
    --start-period=90s \
    --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]