#!/bin/sh
# Point d'entrée du conteneur : migrations puis démarrage de l'API.
set -e

echo "[entrypoint] application des migrations Alembic…"
alembic -c /srv/backend/alembic.ini upgrade head

if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  echo "[entrypoint] amorçage des données de démonstration (idempotent)…"
  python -m agrosignal.cli seed
fi

echo "[entrypoint] démarrage : $*"
exec "$@"
