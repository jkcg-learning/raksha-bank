FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr-eng tesseract-ocr-fra tesseract-ocr util-linux && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.lock /app/requirements.lock
RUN pip install -r requirements.lock
COPY backend /app/backend
RUN pip install --no-deps /app/backend && useradd --uid 10001 --create-home bank && chown -R bank:bank /app
USER bank
EXPOSE 8000

FROM base AS development
CMD ["uvicorn", "raksha.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM base AS production
# An approved deployment can opt into monitor.cloud:create_observed_app.
# Never package the dashboard, browser tests or local credentials in this image.
COPY monitor/__init__.py monitor/cloud.py monitor/observe.py monitor/pool.py monitor/probes.py monitor/security.py /app/monitor/
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
# API_HOST/API_PORT are overridable per host; see docs/DEPLOYMENT.md.
ENV API_HOST=0.0.0.0 API_PORT=8000
CMD ["sh", "-c", "exec uvicorn raksha.main:create_app --factory --host \"$API_HOST\" --port \"$API_PORT\" --no-access-log --timeout-graceful-shutdown 20"]
