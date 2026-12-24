#!/usr/bin/env python3
"""Surveille le déploiement : Git (dépôt privé ?), déploiements Render, /health.

S'arrête dès que /health annonce la version 2.5.0 + le bloc "ia".
Usage : python3 tests/surveiller_deploiement.py [secondes_entre_chaque_pas]
"""
import json
import os
import sys
import time
import urllib.request

BASE = "https://ecolemax-flask-sycheikhcorp.koyeb.app"
GH = os.environ.get("GITHUB_TOKEN", "")
PAS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
DEBUT = time.time()


def get(url, headers=None, timeout=20):
    try:
        r = urllib.request.Request(url, headers=headers or {})
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, resp.read()
    except Exception as e:
        return 0, str(e).encode()


def ligne():
    morceaux = [time.strftime("%H:%M:%S")]
    st, b = get(BASE + "/health")
    try:
        h = json.loads(b.decode())
        morceaux.append("health=%s/%s ia=%s up=%sh" % (
            h.get("version"), h.get("build"), isinstance(h.get("ia"), dict), h.get("uptime_h")))
        en_ligne = str(h.get("version", "")).startswith("2.5") and isinstance(h.get("ia"), dict)
    except Exception:
        morceaux.append("health=%-12s" % ("HTTP %s" % st))
        en_ligne = False
    if GH:
        st, b = get("https://api.github.com/repos/sycheikhcorp-source/ecolemax-deploy",
                    {"Authorization": "token " + GH, "User-Agent": "suivi"})
        try:
            morceaux.append("prive=%s" % json.loads(b.decode()).get("private"))
        except Exception:
            morceaux.append("prive=?")
        st, b = get("https://api.github.com/repos/sycheikhcorp-source/ecolemax-deploy/deployments?per_page=1",
                    {"Authorization": "token " + GH, "User-Agent": "suivi"})
        try:
            d = json.loads(b.decode())
            morceaux.append("deploy=%s" % (d[0]["created_at"][:16] if d else "aucun"))
        except Exception:
            morceaux.append("deploy=?")
    return " ".join(morceaux), en_ligne


print("[suivi] démarrage, pas de %ds" % PAS, flush=True)
while True:
    txt, en_ligne = ligne()
    print("[suivi] " + txt, flush=True)
    if en_ligne:
        print("[suivi] ✅ la 2.5.0 est EN LIGNE (%.1f min d'attente)" % ((time.time() - DEBUT) / 60.0), flush=True)
        break
    time.sleep(PAS)
