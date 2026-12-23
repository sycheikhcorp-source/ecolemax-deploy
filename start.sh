#!/bin/sh
# ─────────────────────────────────────────────────────────────────────────────
#  ÉcoleMax — point d'entrée du conteneur (Fly.io / Koyeb / Docker / Cloud Run)
#
#  1. Si un disque persistant est monté sur /data (Fly.io), la base y est
#     stockée : elle SURVIT aux redéploiements et aux redémarrages.
#     Au tout premier démarrage, on y copie la base livrée dans l'image
#     (71 442 exercices, 10 formules, 228 élèves) pour ne rien perdre.
#  2. Sinon (Koyeb, Cloud Run…), on utilise la base de l'image ; les
#     inscriptions sont de toute façon sauvegardées sur GitHub par
#     sauvegarde.py puis restaurées au démarrage suivant.
#  3. On lance Gunicorn sur $PORT (injecté par la plateforme).
# ─────────────────────────────────────────────────────────────────────────────
set -e

ICI="$(cd "$(dirname "$0")" && pwd)"
BASE_IMAGE="$ICI/ecolemax.db"
DATA_DIR="${DATA_DIR:-/data}"

if [ -d "$DATA_DIR" ] && [ -w "$DATA_DIR" ]; then
    if [ ! -f "$DATA_DIR/ecolemax.db" ]; then
        echo "[start] Premier demarrage : copie de la base dans $DATA_DIR"
        cp "$BASE_IMAGE" "$DATA_DIR/ecolemax.db" 2>/dev/null || true
    fi
    export DB_PATH="$DATA_DIR/ecolemax.db"
    echo "[start] Base persistante : $DB_PATH"
else
    export DB_PATH="${DB_PATH:-$BASE_IMAGE}"
    echo "[start] Base locale (disque ephemere) : $DB_PATH"
fi

WORKERS="${WEB_CONCURRENCY:-2}"
THREADS="${WEB_THREADS:-8}"   # 8 fils : les appels IA sont lents (I/O), ca evite la file d attente
PORT="${PORT:-8000}"

echo "[start] gunicorn ${WORKERS} workers x ${THREADS} threads sur 0.0.0.0:${PORT}"
exec gunicorn app:app \
    --workers "$WORKERS" \
    --threads "$THREADS" \
    --worker-class gthread \
    --bind "0.0.0.0:${PORT}" \
    --timeout 120 \
    --graceful-timeout 30 \
    --keep-alive 75 \
    --max-requests 800 \
    --max-requests-jitter 100
