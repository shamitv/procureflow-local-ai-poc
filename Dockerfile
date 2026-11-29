# syntax=docker/dockerfile:1

# ---------- Stage 1: build the frontend ----------
FROM node:22-alpine AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# VITE_ENABLE_TEST_HOOKS intentionally unset → simulate hooks stay hidden in the production image
RUN npm run build

# ---------- Stage 2: install backend dependencies ----------
FROM python:3.14-slim AS backend-deps
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libcurl4-openssl-dev \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r /tmp/requirements.txt

# ---------- Stage 3: runtime ----------
FROM python:3.14-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATABASE_PATH=/data/procureflow.db \
    SUPPLIER_BASE_URL=http://127.0.0.1:8102 \
    BACKEND_PORT=8100 \
    MOCK_SUPPLIER_PORT=8102
# JWT_SECRET is deliberately NOT set here — inject at runtime (`docker run -e JWT_SECRET=...`).
# The app fails fast at startup if it is missing or a known placeholder.

RUN apt-get update \
    && apt-get install -y --no-install-recommends libcurl4 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app && useradd --system --gid app --home-dir /app app

WORKDIR /app
COPY --from=backend-deps /install /usr/local
COPY backend/app ./backend/app
COPY mock-supplier/app ./mock-supplier/app
COPY --from=frontend-build /build/frontend/dist ./frontend/dist
COPY scripts/docker-entrypoint.sh /app/scripts/docker-entrypoint.sh
RUN chmod +x /app/scripts/docker-entrypoint.sh \
    && mkdir -p /data \
    && chown -R app:app /data /app

USER app
EXPOSE 8100
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8100/health', timeout=4)" || exit 1
ENTRYPOINT ["/app/scripts/docker-entrypoint.sh"]
