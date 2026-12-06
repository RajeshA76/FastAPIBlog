# Pin the Python base image for all stages.
# pyproject.toml requires Python >= 3.14.
FROM python:3.14-slim AS base

# No extra system packages are needed at runtime: psycopg[binary], pillow
# and argon2 all ship prebuilt wheels with their native libraries bundled.

# Tweak Python to run better in Docker
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Build stage: dependencies are resolved and installed here
FROM base AS build

# "Install" uv to the build stage
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv

# UV_COMPILE_BYTECODE=1 is an important startup time optimization
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Install dependencies first (cached layer, rebuilt only when the lock changes)
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# Then copy the app source and install the project itself
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Windows checkouts lose the exec bit and may add CRLF; fix both.
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh

# Runtime stage: copy only the app and its virtual environment.
FROM base AS runtime
WORKDIR /app

RUN addgroup --gid 1001 --system nonroot && \
    adduser --no-create-home --shell /bin/false \
      --disabled-password --uid 1001 --system --group nonroot

ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

COPY --from=build --chown=nonroot:nonroot /app ./

USER nonroot:nonroot

EXPOSE 8000

# Settings (DATABASE_URL, SECRET_KEY, S3_*, MAIL_*) come from environment
# variables, e.g. `docker run --env-file .env ...`; .env is not baked in.
# The entrypoint applies Alembic migrations, then execs CMD.
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["fastapi", "run", "main.py", "--host", "0.0.0.0", "--port", "8000", "--forwarded-allow-ips", "*"]
