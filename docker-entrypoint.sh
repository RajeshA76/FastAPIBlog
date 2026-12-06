#!/bin/sh
# Container entrypoint: apply database migrations, then hand off to CMD.
set -e

echo "Applying database migrations..."
alembic upgrade head

# exec replaces this shell, so the app runs as PID 1 and receives
# SIGTERM from ECS/Docker directly for a graceful shutdown.
exec "$@"
