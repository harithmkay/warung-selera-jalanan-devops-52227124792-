
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STALL_NAME="Warung Selera Jalanan" \
    PORT=8080 \
    DB_PATH=/data/orders.db

WORKDIR /app

# Copy requirements first for dependency caching
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY . .

# Create non-root user and data directory
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 8080

# Application health check
HEALTHCHECK --interval=15s --timeout=10s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health', timeout=5)"

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "app:app"]
