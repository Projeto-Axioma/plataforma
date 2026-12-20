# python 3.12 (linha 3.12, slim). Digest lido do Docker Hub em 19/12/2026.
# Ao atualizar, troque a tag e o digest juntos.
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS base

# uv 0.14.0 (era o :latest em 19/12/2026). Digest lido do ghcr.io na mesma data.
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app

FROM base AS deps
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM deps AS dev
COPY . .
RUN chmod +x /app/entrypoint.sh
EXPOSE 5001
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5001", "--reload", "--reload-exclude", ".venv"]

FROM deps AS runner
RUN addgroup --system --gid 1001 appgroup \
  && adduser --system --uid 1001 --ingroup appgroup appuser
COPY --chown=appuser:appgroup . .
RUN mkdir -p /app/storage \
  && chown appuser:appgroup /app/storage \
  && chmod +x /app/entrypoint.sh
USER appuser
EXPOSE 5001
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-5001}"]
