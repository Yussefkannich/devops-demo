#!/usr/bin/env bash
# Patcht die laufende Umgebung auf einem Server:
#   1. neuesten Stand aus Git holen
#   2. fremde Images (nginx, postgres) neu ziehen
#   3. App-Image ohne Cache neu bauen (holt die aktuellen Debian-Patches)
#   4. Container austauschen und warten, bis alle "healthy" sind
#   5. prüfen, dass die App mit der Datenbank spricht
# Die Daten in der Datenbank bleiben erhalten (Volume db-daten).
#
# Aufruf: ./scripts/update.sh      (aus dem Projektordner oder von überall)

set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> Git: neuesten Stand holen"
git pull --ff-only

echo "==> Fremde Images aktualisieren (nginx, postgres)"
docker compose pull nginx db

echo "==> App-Image neu bauen (ohne Cache, mit aktuellem Basis-Image)"
docker compose build --pull --no-cache app

echo "==> Zertifikat sicherstellen (legt nur an, wenn keins da ist)"
./scripts/zertifikat.sh

echo "==> Container austauschen"
docker compose up -d --wait --wait-timeout 120

echo "==> Prüfen"
curl -fsSk https://localhost/db | grep -q '"datenbank":"verbunden"'
echo "OK: App und Datenbank laufen."

echo "==> Alte, nicht mehr benutzte Images löschen"
docker image prune -f >/dev/null

docker compose ps
