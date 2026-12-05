# 1. Front : fichiers statiques construits par Vite.
FROM node:24-alpine AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# 2. API : FastAPI sert /health, l'API et le front sur la même origine.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src/ src/
RUN uv sync --locked --no-dev
COPY --from=web /app/web/dist web/dist
RUN useradd --create-home app && mkdir -p /data && chown app /data
USER app
ENV DATABASE_PATH=/data/app.db
EXPOSE 8000
HEALTHCHECK CMD ["/app/.venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
CMD ["/app/.venv/bin/uvicorn", "{{package}}.api:app", "--host", "0.0.0.0", "--port", "8000"]
