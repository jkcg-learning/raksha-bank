FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/requirements.lock /app/requirements.lock
RUN pip install -r requirements.lock && useradd --uid 10001 --create-home viewer
COPY monitor/__init__.py monitor/team.py monitor/cloud.py monitor/observe.py monitor/pool.py monitor/probes.py monitor/security.py /app/monitor/
COPY monitor/team_static/ /app/monitor/team_static/
COPY monitor/engine.py /app/monitor/
COPY monitor/static/index.html monitor/static/screen.css monitor/static/screen.js /app/monitor/static/
USER viewer
EXPOSE 8080
CMD ["uvicorn", "monitor.team:create_team", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--no-proxy-headers"]
