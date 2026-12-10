FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM python:3.11-slim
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

RUN groupadd --gid 10001 cloudresolve \
    && useradd --uid 10001 --gid 10001 --create-home cloudresolve \
    && mkdir -p /data/chroma /models \
    && chown -R cloudresolve:cloudresolve /data /models
USER cloudresolve

EXPOSE 8501
CMD ["python", "-m", "streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
