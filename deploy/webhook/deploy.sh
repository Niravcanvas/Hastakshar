#!/bin/bash
# Run by the deploy webhook on the server after CI has pushed new images.
set -euo pipefail
cd /opt/hastakshar
git fetch origin main
git reset --hard origin/main
C="docker compose -f infra/prod/docker-compose.yml --env-file .env.production"
$C pull api web
$C up -d db redis
$C run --rm --no-deps api python -m app.db.migrate
$C up -d --remove-orphans
docker image prune -f
