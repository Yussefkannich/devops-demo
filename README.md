# devops-demo

[![CI](https://github.com/Yussefkannich/devops-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/Yussefkannich/devops-demo/actions/workflows/ci.yml)

Drei Container mit Docker Compose:

| Dienst | Aufgabe | Erreichbar |
|---|---|---|
| `nginx` | Reverse Proxy | Port 80 (von außen) |
| `app` | Flask-App | nur intern, Port 5000 |
| `db` | PostgreSQL 17 | nur intern, Port 5432 |

Nur Nginx ist von außen erreichbar. Die Container hängen in zwei getrennten Netzen:

| Netz | Wer ist drin | Zweck |
|---|---|---|
| `frontend` | nginx, app | Nginx reicht Anfragen an die App weiter |
| `backend` (internal) | app, db | nur die App spricht mit der Datenbank |

Nginx kommt nicht an die Datenbank heran. Das `backend`-Netz ist `internal`: Die
Datenbank hat keinen Weg ins Internet und ist vom Host-LAN aus nicht erreichbar.

## Voraussetzungen

Docker mit dem Compose-Plugin (`docker compose version`).

## Starten

```bash
cp .env.example .env      # danach in .env ein eigenes Passwort setzen
docker compose up -d --build
```

## Prüfen

```bash
docker compose ps                  # alle drei Dienste sollten "healthy" sein
curl http://localhost/nginx-health # ok  (Nginx selbst, ohne App)
curl http://localhost/             # Hallo DevOps
curl http://localhost/health       # {"status":"ok"}
curl http://localhost/db           # {"datenbank":"verbunden", ...}
```

## Endpunkte

- `/nginx-health` beantwortet Nginx selbst (für den Healthcheck des Nginx-Containers).
- `/` zeigt die Seite "Hallo DevOps".
- `/health` meldet, dass die App läuft (ohne Datenbankprüfung).
- `/db` testet die Datenbankverbindung; bei einem Fehler kommt HTTP 503.

## Tests

Die Tests laufen ohne Docker und ohne echte Datenbank; die DB-Verbindung wird im
Test durch eine Attrappe ersetzt.

```bash
cd app
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
```

Geprüft wird: Startseite, `/health` fasst die Datenbank nicht an, `/db` meldet
"verbunden" bzw. HTTP 503, und Fehlerdetails landen nicht beim Browser.
Die Tests kommen nicht ins Image (`app/.dockerignore`).

## Netztrennung prüfen

```bash
docker compose exec nginx ping -c1 -W1 db   # muss fehlschlagen: bad address 'db'
docker compose exec app python -c "import socket; print(socket.gethostbyname('db'))"  # IP der DB
```

## CI-Pipeline

Bei jedem Push auf `main` und bei jedem Pull Request läuft
`.github/workflows/ci.yml` mit drei Jobs:

| Job | Was passiert |
|---|---|
| Tests | pytest unter Python 3.13, derselben Version wie im Image |
| Stack | alle drei Container starten, auf "healthy" warten, Endpunkte und Netztrennung prüfen |
| Image-Scan | das App-Image mit Trivy auf bekannte Lücken (HIGH/CRITICAL) prüfen |

Stack und Scan starten erst, wenn die Tests grün sind. Ergebnisse: Reiter
**Actions** im GitHub-Repo.

## Patching

Sicherheitsupdates kommen auf drei Wegen:

| Was | Wie | Wann |
|---|---|---|
| Python-Pakete, Nginx-/Postgres-Version, GitHub Actions | Dependabot öffnet einen Pull Request, die CI prüft ihn | montags |
| Debian-Pakete im App-Image | nächtlicher CI-Lauf baut frisch und scannt mit Trivy | jede Nacht |
| laufende Umgebung auf dem Server | `scripts/update.sh` | nach Bedarf oder per Cron |

Schlägt der nächtliche Scan an, verschickt GitHub eine Mail. Dann reicht auf dem
Server:

```bash
./scripts/update.sh
```

Das Skript holt den neuesten Stand aus Git, zieht neue Nginx- und
Postgres-Images, baut das App-Image ohne Cache neu, tauscht die Container aus
und prüft die Datenbankverbindung. Die Daten bleiben erhalten.

Ein Sprung auf eine neue PostgreSQL-Hauptversion (z. B. 17 auf 18) ist von
Dependabot ausgenommen: Er braucht eine Datenmigration und wird von Hand geplant.

## Logs und Stoppen

```bash
docker compose logs -f app   # Logs eines Dienstes verfolgen
docker compose down          # stoppen, Daten bleiben erhalten
docker compose down -v       # stoppen und Datenbank-Volume löschen
```

## Passwort ändern

PostgreSQL übernimmt das Passwort aus `.env` nur beim allerersten Start, wenn das
Volume noch leer ist. Ein späteres Ändern in `.env` wirkt erst nach
`docker compose down -v` (löscht die Daten) oder per `ALTER USER` in der Datenbank.
