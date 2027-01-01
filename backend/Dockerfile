FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install system dependencies (including libgomp1 for LightGBM OpenMP support)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY backend/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application code, scripts, and Alembic migrations
COPY backend/alembic.ini .
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY backend/docker-entrypoint.sh .
RUN chmod +x docker-entrypoint.sh

# Copy ML pipeline, model artifacts, and canonical dataset for inference
# Note: data/ is retained for on-demand compute_global_shap() diagnostics;
# remove only if global SHAP endpoint is moved to offline artifact generation.
COPY src ./src
COPY models ./models
COPY data ./data

# Create dedicated non-root user and writable upload directory
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser \
    && mkdir -p /data/documents \
    && chown -R appuser:appgroup /app /data/documents

USER appuser

# Expose application port
EXPOSE 8000

# Readiness health check (verifies process + DB connectivity)
HEALTHCHECK --interval=10s --timeout=5s --retries=6 --start-period=15s \
    CMD python -c "import os, urllib.request; port=os.environ.get('PORT','8000'); urllib.request.urlopen(f'http://localhost:{port}/ready')" || exit 1

ENTRYPOINT ["./docker-entrypoint.sh"]

