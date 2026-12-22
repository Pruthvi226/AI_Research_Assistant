# Use a slim Python base image to support pre-compiled wheels for scientific/vector packages
FROM python:3.11-slim-bookworm AS dependencies
WORKDIR /build
COPY requirements_docker.lock.txt .
RUN python -m venv /opt/scientia && /opt/scientia/bin/pip install --no-cache-dir -r requirements_docker.lock.txt
ARG ENABLE_OTLP=false
COPY requirements-tracing.txt /tmp/trace.txt
RUN if [ "$ENABLE_OTLP" = "true" ]; then /opt/scientia/bin/pip install --no-cache-dir -r /tmp/trace.txt; fi


FROM python:3.11-slim-bookworm

# Set resource-conscious container defaults. Production credentials and
# DATABASE_URL remain Render secrets.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=5000 \
    APP_NAME=Scientia.ai \
    APP_VERSION=1.0.0 \
    ENVIRONMENT=production \
    REQUEST_ID_HEADER=X-Request-ID \
    MAX_UPLOAD_MB=20 \
    DATA_FOLDER=/app/data \
    UPLOAD_FOLDER=/app/data/uploads \
    INDEX_FOLDER=/app/data/faiss_index \
    AUDIO_FOLDER=/app/data/generated_audio \
    GENERATED_CODE_FOLDER=/app/data/generated_code \
    GENERATED_MARKDOWN_FOLDER=/app/data/generated_markdown \
    VECTOR_BACKEND=bm25 \
    RATE_LIMIT_PER_MINUTE=60 \
    RATE_LIMIT_WINDOW_SECONDS=60 \
    AUTH_RATE_LIMIT_PER_MINUTE=10 \
    AUTH_SESSION_TTL_SECONDS=604800 \
    JOB_WORKERS=1 \
    JOB_MAX_IN_FLIGHT=5 \
    JOB_RETENTION_LIMIT=500 \
    USE_SEMANTIC_EMBEDDINGS=false \
    USE_TRANSFORMER_FALLBACK=false \
    API_MAX_CONCURRENT_REQUESTS=2 \
    STORAGE_MODE=ephemeral

# Set working directory
WORKDIR /app

# System runtime libraries for OCR and vector/search packages
RUN apt-get update && \
    apt-get install -y --no-install-recommends tesseract-ocr libgomp1 && \
    rm -rf /var/lib/apt/lists/*

COPY --from=dependencies /opt/scientia /opt/scientia
ENV PATH="/opt/scientia/bin:$PATH"

# Copy source code
COPY . .

# Ensure directory for uploads, vector indices, generated outputs, and SQLite exists
RUN groupadd --system scientia && useradd --system --gid scientia scientia && \
    mkdir -p /app/data/uploads /app/data/faiss_index /app/data/generated_audio /app/data/generated_code /app/data/generated_markdown && \
    chown -R scientia:scientia /app/data
USER scientia

# Expose port
EXPOSE 5000

# Run the ASGI application
CMD ["python", "start.py"]
