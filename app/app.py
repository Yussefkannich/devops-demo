import os

import psycopg
from flask import Flask, jsonify

app = Flask(__name__)


def db_verbindung():
    """Baut eine Verbindung zur Datenbank auf. Alle Werte kommen aus der Umgebung."""
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
    )


@app.get("/")
def start():
    return "<h1>Hallo DevOps</h1>"


@app.get("/health")
def health():
    # Sagt nur: Die App läuft. Die Datenbank wird hier absichtlich nicht geprüft,
    # sonst würde ein DB-Ausfall die App als "kaputt" markieren.
    return jsonify(status="ok")


@app.get("/db")
def db():
    try:
        with db_verbindung() as verbindung:
            version = verbindung.execute("SELECT version()").fetchone()[0]
        return jsonify(datenbank="verbunden", version=version)
    except Exception as fehler:
        # Details ins Log, nicht an den Browser: Fehlermeldungen können
        # Hostnamen oder Benutzernamen enthalten.
        app.logger.error("Datenbankverbindung fehlgeschlagen: %s", fehler)
        return jsonify(datenbank="nicht erreichbar"), 503
