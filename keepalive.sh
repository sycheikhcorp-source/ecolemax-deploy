#!/bin/bash
# Keepalive ÉcoleMax — GitHub + Render uniquement (aucun tunnel Cloudflare).
# Ping régulier du service Render pour éviter la mise en veille.
CIBLE="${ECOLEMAX_URL:-https://ecolemax.onrender.com}"
while true; do
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 20 "$CIBLE/health" 2>/dev/null)
  echo "[$(date '+%F %T')] $CIBLE/health -> ${code:-000}"
  sleep "${KEEPALIVE_INTERVAL:-300}"
done
