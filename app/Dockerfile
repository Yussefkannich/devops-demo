FROM python:3.13-slim

WORKDIR /app

# Erst nur die Abhängigkeiten kopieren: Solange sich requirements.txt nicht
# ändert, nimmt Docker diese Schicht aus dem Cache und der Build bleibt schnell.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Nicht als root laufen: Ein Einbruch in die App hat dann weniger Rechte.
RUN useradd --no-create-home --shell /usr/sbin/nologin app
USER app

EXPOSE 5000

# gunicorn statt "flask run": Der eingebaute Flask-Server ist nur zum Entwickeln gedacht.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--access-logfile", "-", "app:app"]
