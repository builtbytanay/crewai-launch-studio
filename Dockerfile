FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    UV_NO_CACHE=1 \
    OTEL_SDK_DISABLED=true CREWAI_TELEMETRY_ENABLED=false CREWAI_TRACING_ENABLED=false
RUN pip install --no-cache-dir uv==0.14.0 \
    && useradd --uid 10001 --create-home appuser
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --python /usr/local/bin/python
COPY launch_studio ./launch_studio
COPY examples ./examples
RUN mkdir -p /app/data && chown -R appuser:appuser /app/data
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3)"
CMD ["uvicorn", "launch_studio.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--log-config", "launch_studio/logging.json"]
