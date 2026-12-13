FROM python:3.13-slim

# Debian-Sicherheitsupdates einspielen. Das offizielle Python-Image wird nicht
# täglich neu gebaut; ohne diesen Schritt fehlen oft schon veröffentlichte Patches
# (z. B. für glibc und OpenSSL). Danach die Paketlisten löschen, das spart Platz.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Erst nur die Abhängigkeiten kopieren: Solange sich requirements.txt nicht
# ändert, nimmt Docker diese Schicht aus dem Cache und der Build bleibt schnell.
COPY requirements.txt .

# Abhängigkeiten installieren, danach pip selbst entfernen: Zur Laufzeit braucht
# die App kein pip, und pip bringt eigene Bibliotheken mit (urllib3, msgpack ...),
# die sonst als Angriffsfläche und als Fund im Sicherheitsscan im Image bleiben.
RUN pip install --no-cache-dir -r requirements.txt \
 && python -m pip uninstall -y pip setuptools wheel \
 && rm -rf /usr/local/lib/python3.13/ensurepip

COPY app.py .

# Nicht als root laufen: Ein Einbruch in die App hat dann weniger Rechte.
RUN useradd --no-create-home --shell /usr/sbin/nologin app
USER app

EXPOSE 5000

# gunicorn statt "flask run": Der eingebaute Flask-Server ist nur zum Entwickeln gedacht.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--access-logfile", "-", "app:app"]
