# Private, single-process collector. Build from the repository root.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/requirements.lock /app/requirements.lock
RUN pip install -r requirements.lock && useradd --uid 10001 --create-home collector
COPY monitor/__init__.py monitor/cloud.py monitor/observe.py monitor/pool.py monitor/probes.py monitor/security.py /app/monitor/
USER collector
EXPOSE 8443
ENV MONITOR_HOST=0.0.0.0 MONITOR_PORT=8443
CMD ["sh", "-c", "exec uvicorn monitor.cloud:create_collector --factory --workers 1 --host \"$MONITOR_HOST\" --port \"$MONITOR_PORT\" --ssl-certfile \"$MONITOR_CERT_FILE\" --ssl-keyfile \"$MONITOR_KEY_FILE\" --no-proxy-headers --no-access-log"]
