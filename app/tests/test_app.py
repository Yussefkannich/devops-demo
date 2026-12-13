"""Tests für die Flask-App. Laufen ohne Docker und ohne echte Datenbank."""

import pytest

import app as app_modul


@pytest.fixture
def client():
    app_modul.app.config["TESTING"] = True
    with app_modul.app.test_client() as client:
        yield client


def test_startseite(client):
    antwort = client.get("/")
    assert antwort.status_code == 200
    assert b"Hallo DevOps" in antwort.data


def test_health_ohne_datenbank(client, monkeypatch):
    # /health darf die Datenbank nicht anfassen. Wenn doch, schlägt der Test fehl.
    def darf_nicht_aufgerufen_werden():
        raise AssertionError("/health hat die Datenbank abgefragt")

    monkeypatch.setattr(app_modul, "db_verbindung", darf_nicht_aufgerufen_werden)

    antwort = client.get("/health")
    assert antwort.status_code == 200
    assert antwort.get_json() == {"status": "ok"}


class _FalscheVerbindung:
    """Ersetzt die echte DB-Verbindung im Test."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql):
        return self

    def fetchone(self):
        return ("PostgreSQL 17.0 (Test)",)


def test_db_verbunden(client, monkeypatch):
    monkeypatch.setattr(app_modul, "db_verbindung", lambda: _FalscheVerbindung())

    antwort = client.get("/db")
    assert antwort.status_code == 200
    assert antwort.get_json() == {
        "datenbank": "verbunden",
        "version": "PostgreSQL 17.0 (Test)",
    }


def test_db_nicht_erreichbar(client, monkeypatch):
    def kaputt():
        raise ConnectionError("geheimer-host:5432 abgelehnt")

    monkeypatch.setattr(app_modul, "db_verbindung", kaputt)

    antwort = client.get("/db")
    assert antwort.status_code == 503
    assert antwort.get_json() == {"datenbank": "nicht erreichbar"}
    # Fehlerdetails gehören ins Log, nicht in die Antwort an den Browser.
    assert b"geheimer-host" not in antwort.data
