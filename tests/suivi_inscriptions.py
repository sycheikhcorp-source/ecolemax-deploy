#!/usr/bin/env python3
"""ÉcoleMax — suivi EN DIRECT des inscriptions pendant le test des 50 élèves.

À lancer sur l'ordinateur de l'administrateur pendant l'opération. Le script interroge
le même point d'entrée léger que le tableau de bord (/api/admin/live, un appel toutes
les N secondes), affiche chaque nouvel élève dès qu'il apparaît (canal app / site),
les compteurs qui bougent et la latence du serveur, et écrit un journal CSV.

Usage :
    python3 tests/suivi_inscriptions.py                      # 3 s, jusqu'à Ctrl+C
    python3 tests/suivi_inscriptions.py --intervalle 2 --duree 600 --csv suivi.csv
    python3 tests/suivi_inscriptions.py --url https://ecolemax-flask-sycheikhcorp.koyeb.app --admin ecolemax2026
"""
import argparse
import csv
import json
import statistics
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime


def appel(url, admin, timeout=30):
    r = urllib.request.Request(url, headers={"X-Admin-Password": admin, "Accept": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as rep:
            return rep.status, (time.perf_counter() - t0) * 1000.0, json.loads(rep.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, (time.perf_counter() - t0) * 1000.0, {}
    except Exception as e:
        return 0, (time.perf_counter() - t0) * 1000.0, {"erreur": str(e)}


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://ecolemax-flask-sycheikhcorp.koyeb.app")
    ap.add_argument("--admin", default="ecolemax2026")
    ap.add_argument("--intervalle", type=float, default=3.0)
    ap.add_argument("--duree", type=int, default=0, help="secondes (0 = jusqu'à Ctrl+C)")
    ap.add_argument("--csv", default="suivi_inscriptions.csv")
    args = ap.parse_args()

    base = args.url.rstrip("/")
    debut = time.time()
    deja_vus = set()
    nouveaux = []
    latences, echecs = [], 0
    dernieres_stats = {}

    print("=" * 86)
    print("SUIVI DES INSCRIPTIONS ÉCOLEMAX — %s" % base)
    print("Ctrl+C pour arrêter.  Journal : %s" % args.csv)
    print("=" * 86, flush=True)

    fichier = None
    try:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["heure_serveur", "heure_locale", "user_id", "pseudo", "canal",
                        "dernier_canal", "niveau", "plan", "latence_ms"])
            f.flush()
            while True:
                code, ms, d = appel(base + "/api/admin/live", args.admin)
                if code != 200:
                    echecs += 1
                    print("  ⚠ %s  dashboard injoignable (HTTP %s) %s" % (
                        datetime.now().strftime("%H:%M:%S"), code, d.get("erreur", "")[:60]), flush=True)
                else:
                    latences.append(ms)
                    st = d.get("stats", {}) or {}
                    for u in (d.get("inscrits") or []):
                        uid = u.get("id")
                        if uid in deja_vus:
                            continue
                        deja_vus.add(uid)
                        nouveaux.append(u)
                        print("  ✓ %s  #%-5s %-18s canal %-4s niveau %-12s %s" % (
                            datetime.now().strftime("%H:%M:%S"), uid, str(u.get("pseudo"))[:18],
                            u.get("canal") or "site", str(u.get("niveau") or "-")[:12],
                            ("plan " + str(u.get("plan_nom"))) if u.get("plan_nom") else ""), flush=True)
                        w.writerow([u.get("created_at", ""), datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                    uid, u.get("pseudo"), u.get("canal"), u.get("dernier_canal"),
                                    u.get("niveau"), u.get("plan_nom") or "", round(ms, 1)])
                    f.flush()
                    if not dernieres_stats or st != dernieres_stats:
                        avant = dernieres_stats
                        dernieres_stats = st
                        print("  · %s  total=%s  app=%s  site=%s  abos=%s (actifs %s)  paiements attente=%s"
                              "  | live %.0f ms" % (
                                  datetime.now().strftime("%H:%M:%S"), st.get("total_users"),
                                  st.get("inscrits_app"), st.get("inscrits_site"), st.get("total_abos"),
                                  st.get("abos_actifs"), st.get("abos_attente"), ms), flush=True)
                if args.duree and (time.time() - debut) >= args.duree:
                    break
                time.sleep(max(0.5, args.intervalle))
    except KeyboardInterrupt:
        print("\n(arrêt demandé)")
    finally:
        duree = time.time() - debut
        print("\n" + "=" * 86)
        print("BILAN — %.0f s de surveillance · %d appels · %d échec(s)" % (duree, len(latences) + echecs, echecs))
        if latences:
            print("Latence /api/admin/live : moy %.0f ms · P95 %.0f ms · max %.0f ms" % (
                statistics.mean(latences),
                sorted(latences)[min(len(latences) - 1, int(round(0.95 * (len(latences) - 1))))],
                max(latences)))
        par_canal = {}
        for u in nouveaux:
            c = u.get("canal") or "site"
            par_canal[c] = par_canal.get(c, 0) + 1
        print("Nouveaux élèves détectés pendant la surveillance : %d  %s" % (len(nouveaux), par_canal or ""))
        print("Journal CSV : %s" % args.csv)


if __name__ == "__main__":
    principal()
