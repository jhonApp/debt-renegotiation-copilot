FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
# Optional extras, e.g. UV_EXTRAS="--extra observability" (docs/observability.md). Empty = none.
ARG UV_EXTRAS=""
RUN uv sync --frozen --no-dev ${UV_EXTRAS}
COPY app ./app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
