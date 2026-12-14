#!/usr/bin/env bash
# Erzeugt ein selbstsigniertes Zertifikat für Nginx in nginx/certs/.
# Für lokale Tests, die CI und eine VM ohne eigene Domain. Der Browser warnt
# dabei, weil keine offizielle Stelle unterschrieben hat; verschlüsselt ist
# die Verbindung trotzdem. Für eine echte Domain: Let's Encrypt (siehe README).
#
# Aufruf: ./scripts/zertifikat.sh [Name oder IP ...]
#   ohne Angabe:  localhost und 127.0.0.1
#   Beispiel:     ./scripts/zertifikat.sh 10.97.0.244
#
# Ein vorhandenes Zertifikat wird nicht überschrieben (zum Erneuern: Ordner löschen).

set -euo pipefail

cd "$(dirname "$0")/.."
ziel=nginx/certs

if [[ -f $ziel/fullchain.pem && -f $ziel/privkey.pem ]]; then
  echo "Zertifikat existiert schon in $ziel/, nichts zu tun."
  exit 0
fi

# Subject Alternative Names: Danach prüfen Browser und curl, nicht nach dem CN.
san="DNS:localhost,IP:127.0.0.1"
for name in "$@"; do
  if [[ $name =~ ^[0-9.]+$ || $name == *:* ]]; then
    san+=",IP:$name"
  else
    san+=",DNS:$name"
  fi
done

mkdir -p "$ziel"
umask 077 # privater Schlüssel nur für den Besitzer lesbar

openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 365 \
  -keyout "$ziel/privkey.pem" -out "$ziel/fullchain.pem" \
  -subj "/CN=devops-demo" -addext "subjectAltName=$san" 2>/dev/null

chmod 0644 "$ziel/fullchain.pem" # das Zertifikat selbst ist öffentlich
echo "Selbstsigniertes Zertifikat angelegt ($san), gültig 365 Tage."
