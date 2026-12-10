FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM python:3.11-slim AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    CHROMA_PATH=/data/chroma \
    HF_HOME=/models

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY src/ ./src/
COPY knowledge_base/ ./knowledge_base/

FROM dependencies AS test
RUN uv sync --locked --no-cache
COPY tests/ ./tests/
CMD ["python", "-m", "pytest", "-v"]

FROM dependencies AS runtime
RUN groupadd --gid 10001 cloudresolve \
    && useradd --uid 10001 --gid 10001 --create-home cloudresolve \
    && mkdir -p /data/chroma /models \
    && chown -R cloudresolve:cloudresolve /data /models
USER cloudresolve

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3).close()"]
CMD ["python", "-m", "streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
