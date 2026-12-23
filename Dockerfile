# syntax=docker/dockerfile:1
# ─────────────────────────────────────────────────────────────────────────────
#  ÉcoleMax — image Docker prête pour Koyeb / Fly.io / Railway / Cloud Run
#  • Python 3.12 (stable, pas de surprise contrairement à 3.14)
#  • Gunicorn gthread : 2 workers × 4 threads = 8 requêtes simultanées
#    → tient sans OOM dans les 512 Mo de l'offre gratuite (60 élèves OK)
#  • Port dynamique : Koyeb / Fly / Railway / Cloud Run injectent $PORT
#  • Utilisateur non-root
#  • Healthcheck sur /health
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    HOST=0.0.0.0 \
    DB_PATH=/app/ecolemax.db \
    ADMIN_PASSWORD=ecolemax2026 \
    WEB_CONCURRENCY=2 \
    WEB_THREADS=4 \
    KEEPALIVE=0

WORKDIR /app

# curl sert au HEALTHCHECK ; gcc n'est pas nécessaire (que du Python pur)
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .

# Utilisateur non-root + dossiers inscriptibles (SQLite + sauvegarde JSON)
RUN useradd --create-home --uid 1000 ecolemax \
    && mkdir -p /app/sauvegarde \
    && chown -R ecolemax:ecolemax /app
USER ecolemax

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1

# start.sh choisit la base (/data si un disque persistant est monté, sinon
# celle de l'image) puis lance Gunicorn. exec = arrêt propre.
RUN chmod +x /app/start.sh
CMD ["sh", "/app/start.sh"]
