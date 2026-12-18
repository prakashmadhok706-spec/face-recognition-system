FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    DATA_DIR=/app/data \
    STORAGE_ROOT=/app/storage \
    CERTIFICATES_DIR=/app/certificates

WORKDIR /app

# Install native runtime libraries required by OpenCV, ZBar, and ReportLab
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libzbar0 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source code (excluding local DB, .env, and private data via .dockerignore)
COPY . .

# Create non-root user and writable runtime directories for mounted volumes
RUN useradd --create-home --shell /bin/bash coopsync \
    && mkdir -p /app/data /app/storage /app/storage/dataset /app/certificates \
    && chown -R coopsync:coopsync /app

USER coopsync

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/api/health', timeout=4)" || exit 1

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --workers ${UVICORN_WORKERS:-1} --proxy-headers"]
