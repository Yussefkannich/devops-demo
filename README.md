# devops-demo

[![CI](https://github.com/Yussefkannich/devops-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/Yussefkannich/devops-demo/actions/workflows/ci.yml)

Drei Container mit Docker Compose:

| Dienst | Aufgabe | Erreichbar |
|---|---|---|
| `nginx` | Reverse Proxy, HTTPS | Port 443, Port 80 leitet um |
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
./scripts/zertifikat.sh   # selbstsigniertes Zertifikat für localhost
docker compose up -d --build
```

## Prüfen

```bash
docker compose ps                  # alle drei Dienste sollten "healthy" sein
curl http://localhost/nginx-health # ok  (Nginx selbst, ohne App)
C="--cacert nginx/certs/fullchain.pem"   # dem eigenen Zertifikat vertrauen
curl $C https://localhost/         # Hallo DevOps
curl $C https://localhost/health   # {"status":"ok"}
curl $C https://localhost/db       # {"datenbank":"verbunden", ...}
curl -I http://localhost/db        # 301 -> https://localhost/db
```

Im Browser: `https://localhost`. Die Warnung wegen des selbstsignierten
Zertifikats ist hier erwartet (siehe unten).

## HTTPS

Nginx nimmt die verschlüsselte Verbindung an (Port 443) und spricht intern
unverschlüsselt mit der App. Die App muss sich also nicht um Zertifikate kümmern.

| Port | Was passiert |
|---|---|
| 80 | nur `/nginx-health`, die Let's-Encrypt-Prüfung und eine 301-Umleitung auf HTTPS |
| 443 | die eigentliche Seite, TLS 1.2 und 1.3 |

Dazu setzt Nginx Sicherheits-Header (HSTS, `X-Content-Type-Options`,
`X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy`) und verrät seine
Versionsnummer nicht (`server_tokens off`).

Zertifikat und Schlüssel liegen in `nginx/certs/` (`fullchain.pem`,
`privkey.pem`) und kommen nie ins Git. `scripts/zertifikat.sh` erzeugt dort ein
selbstsigniertes Zertifikat, ein vorhandenes überschreibt es nicht. Weitere Namen
oder IPs als Argument: `./scripts/zertifikat.sh 10.97.0.244`.

**Selbstsigniert reicht für** lokale Tests, die CI und eine VM ohne Domain:
Die Verbindung ist verschlüsselt, nur der Browser kennt den Aussteller nicht.

**Für eine echte Domain** braucht es ein Zertifikat von Let's Encrypt. Das geht
nur, wenn die Domain auf eine öffentliche IP zeigt; eine lokale Multipass-VM
erreicht Let's Encrypt nicht. Der Weg ist vorbereitet: Port 80 liefert
`/.well-known/acme-challenge/` aus `nginx/acme/` aus. Mit certbot auf dem Server:

```bash
certbot certonly --webroot -w /opt/devops-demo/nginx/acme -d beispiel.de
# danach kopieren (Symlinks sieht der Container nicht):
cp -L /etc/letsencrypt/live/beispiel.de/{fullchain,privkey}.pem /opt/devops-demo/nginx/certs/
docker compose exec nginx nginx -s reload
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
| Stack | Zertifikat erzeugen, alle drei Container starten, auf "healthy" warten, Endpunkte über HTTPS, Umleitung, Sicherheits-Header und Netztrennung prüfen |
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

## Ausrollen mit Ansible

Der Ordner `ansible/` richtet einen frischen Ubuntu-24.04-Server ein und rollt
die Umgebung dort aus. Zum Ausprobieren reicht eine lokale VM mit
[Multipass](https://multipass.run).

| Rolle | Was passiert |
|---|---|
| `common` | alle Updates einspielen, automatische Sicherheitsupdates, SSH nur mit Schlüssel und ohne root, UFW lässt nur 22/tcp, 80/tcp und 443/tcp durch |
| `docker` | Docker CE und Compose-Plugin aus dem offiziellen Docker-Repo |
| `app` | Repo nach `/opt/devops-demo` klonen, `.env` schreiben (Rechte 0600), selbstsigniertes Zertifikat mit der Server-IP anlegen, Stack starten, `/db` prüfen |

### 1. VM anlegen

Der öffentliche SSH-Schlüssel kommt per cloud-init in die VM, damit Ansible sich
anmelden kann:

```bash
KEY=~/.ssh/id_ed25519.pub   # Pfad zum eigenen öffentlichen Schlüssel

multipass launch 24.04 --name devops-demo --cpus 2 --memory 2G --disk 10G --cloud-init - <<EOF
#cloud-config
ssh_authorized_keys:
  - $(cat "$KEY")
EOF

multipass info devops-demo   # IPv4-Adresse ablesen
```

Die Adresse in `ansible/inventory.ini` bei `ansible_host` eintragen, dort auch
den Pfad zum privaten Schlüssel anpassen.

### 2. Ansible vorbereiten

```bash
pipx install ansible-core
cd ansible
ansible-galaxy collection install -r requirements.yml

# Datenbank-Passwort verschlüsselt ablegen (Inhalt siehe vault.yml.example)
ansible-vault create group_vars/all/vault.yml

ansible server -m ping --ask-vault-pass   # Verbindung testen
```

### 3. Ausrollen

```bash
ansible-playbook site.yml --ask-vault-pass
curl -k https://<IP-der-VM>/db   # {"datenbank":"verbunden", ...}
```

Das Playbook ist idempotent: Ein zweiter Lauf meldet `changed=0`, solange sich
weder am Server noch im Repo etwas geändert hat.

### Patchen

```bash
ansible-playbook patch.yml --ask-vault-pass
```

Spielt die Systemupdates ein, startet den Server neu, falls Ubuntu das verlangt
(`/var/run/reboot-required`), und führt danach `scripts/update.sh` auf dem
Server aus. `site.yml` startet nie neu: Nach dem ersten Ausrollen einmal
`patch.yml` laufen lassen, damit auch ein neuer Kernel aktiv wird.

### Achtung: Docker umgeht UFW

Veröffentlicht ein Container einen Port (`ports:` in `docker-compose.yml`),
schreibt Docker eigene iptables-Regeln, die **vor** den UFW-Regeln greifen. Der
Port ist dann von außen offen, auch wenn UFW ihn nicht freigibt. `ufw status`
zeigt davon nichts.

Hier passt beides zusammen, weil nur Nginx die Ports 80 und 443 veröffentlicht und
UFW genau diese Ports erlaubt. Der eigentliche Schutz der Datenbank ist aber nicht UFW,
sondern dass sie keinen Port veröffentlicht und im `internal`-Netz hängt. Wer
später einen weiteren Port nur lokal braucht, bindet ihn an `127.0.0.1`
(z. B. `"127.0.0.1:5432:5432"`).

### Prüfen ohne Server

```bash
ansible-playbook --syntax-check site.yml patch.yml
ansible-lint                 # pipx install ansible-lint
```

## Logs und Stoppen

```bash
docker compose logs -f app   # Logs eines Dienstes verfolgen
docker compose down          # stoppen, Daten bleiben erhalten
docker compose down -v       # stoppen und Datenbank-Volume löschen
```

## Umgang mit Geheimnissen

Passwörter stehen nie in `app/Dockerfile` oder `docker-compose.yml`, sondern nur hier:

| Wo | Wofür | Im Git? |
|---|---|---|
| `.env` | lokaler Start mit Docker Compose | nein, steht in `.gitignore` |
| `ansible/group_vars/all/vault.yml` | Ausrollen mit Ansible | ja, aber nur mit Ansible Vault verschlüsselt |

`docker-compose.yml` enthält nur Platzhalter wie `${POSTGRES_PASSWORD}`. Die
Vorlagen `.env.example` und `vault.yml.example` enthalten keine echten Passwörter.

Vor jedem Commit die Änderungen auf Geheimnisse durchsehen. Das passiert von
Hand: Es gibt keinen Git-Hook dafür, und die CI scannt nur die Images, nicht das
Repo:

```bash
git diff            # noch nicht vorgemerkte Änderungen
git diff --staged   # was in den Commit kommt, auch neue Dateien nach git add
```

## Passwort ändern

PostgreSQL übernimmt das Passwort aus `.env` nur beim allerersten Start, wenn das
Volume noch leer ist. Ein späteres Ändern in `.env` wirkt erst nach
`docker compose down -v` (löscht die Daten) oder per `ALTER USER` in der Datenbank.
Das gilt auch für das Passwort im Ansible Vault.
