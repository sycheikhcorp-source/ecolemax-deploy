#!/usr/bin/env python3
"""ÉcoleMax — test de charge RÉEL : N élèves simultanés.

Ce que fait le script (aucune simulation : tout passe par l'API réelle) :

  1. N inscriptions simultanées (canal « app », comme depuis l'APK)
  2. N connexions simultanées canal « app »  +  N connexions canal « site »
     (le même compte, deux appareils différents -> vérifie la synchro multi-appareils)
  3. N appels /api/me, /api/subjects, /api/exercises, /api/quiz
  4. N/2 réponses de quiz, P appels au professeur IA
  5. En parallèle, un « administrateur » interroge le dashboard toutes les secondes :
     on mesure le délai réel entre l'inscription d'un élève et son apparition
     dans le dashboard (synchro temps réel) et la latence du dashboard sous charge.
  6. Un sondage /health toutes les 2 s : disponibilité, latence, redémarrage éventuel.

Sortie : tableau par étape (succès, erreurs, P50/P95/P99/max en ms), échantillon des
messages d'erreur réellement renvoyés, puis un fichier JSON complet.

Usage :
    python3 tests/test_charge_finale.py --url https://ecolemax-flask-sycheikhcorp.koyeb.app --n 50 \
        --prefixe eleve --rapport rapport_charge.json --nettoyer
"""
import argparse
import concurrent.futures as cf
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

UA_SUITE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
UA_APP = "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36 EcoleMaxApp/1.0.2"


def maintenant():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def req(methode, url, donnees=None, token=None, entetes=None, timeout=90, agent=None):
    """Requête HTTP réelle. Retourne (code_http, ms, corps_texte)."""
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    if agent:
        h["User-Agent"] = agent
    if entetes:
        h.update(entetes)
    corps = json.dumps(donnees).encode() if donnees is not None else None
    r = urllib.request.Request(url, data=corps, headers=h, method=methode)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as rep:
            code, texte = rep.status, rep.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        code, texte = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # réseau, timeout...
        code, texte = 0, "ERREUR_RESEAU: %s" % e
    return code, (time.perf_counter() - t0) * 1000.0, texte


def json_de(texte):
    try:
        return json.loads(texte)
    except Exception:
        return {}


def extrait(texte, n=140):
    """Message lisible à partir d'une réponse (JSON ou page HTML d'erreur)."""
    texte = (texte or "").strip()
    if texte.startswith("{"):
        d = json_de(texte)
        for cle in ("erreur", "error", "message"):
            if d.get(cle):
                return str(d[cle])[:n]
        return texte[:n]
    t = " ".join(texte.split())
    return t[:n]


def percentiles(valeurs):
    if not valeurs:
        return {}
    v = sorted(valeurs)

    def p(q):
        if len(v) == 1:
            return v[0]
        i = min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))
        return v[i]

    return {"n": len(v), "min": round(v[0], 1), "p50": round(p(.50), 1), "p95": round(p(.95), 1),
            "p99": round(p(.99), 1), "max": round(v[-1], 1), "moy": round(statistics.mean(v), 1)}


class Etape:
    def __init__(self, nom):
        self.nom = nom
        self.lignes = []   # (code, ms, extrait)
        self.verrou = threading.Lock()

    def ajouter(self, code, ms, texte=""):
        with self.verrou:
            self.lignes.append((code, ms, extrait(texte)))

    def resume(self):
        ok = [l for l in self.lignes if 200 <= l[0] < 300]
        ko = [l for l in self.lignes if not (200 <= l[0] < 300)]
        par_code = {}
        exemples = {}
        for c, _, e in ko:
            par_code[str(c)] = par_code.get(str(c), 0) + 1
            exemples.setdefault(str(c), e)
        return {
            "etape": self.nom,
            "total": len(self.lignes),
            "reussis": len(ok),
            "echecs": len(ko),
            "taux_reussite_pct": round(100.0 * len(ok) / len(self.lignes), 1) if self.lignes else 0.0,
            "codes_echec": par_code,
            "exemples_erreurs": exemples,
            "temps_ms": percentiles([l[1] for l in self.lignes]),
            "temps_ms_reussis": percentiles([l[1] for l in ok]),
        }


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://ecolemax-flask-sycheikhcorp.koyeb.app")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--prefixe", default="eleve")
    ap.add_argument("--motdepasse", default="Test2026!")
    ap.add_argument("--admin", default="ecolemax2026")
    ap.add_argument("--ia", type=int, default=10, help="nombre d'appels au professeur IA")
    ap.add_argument("--etirement", type=float, default=0.0,
                    help="étale les inscriptions sur X secondes (0 = toutes en même temps)")
    ap.add_argument("--rapport", default="rapport_charge.json")
    ap.add_argument("--nettoyer", action="store_true", help="supprime les comptes créés à la fin")
    ap.add_argument("--sans-inscription", action="store_true", help="réutilise des comptes existants (pas d'inscription)")
    args = ap.parse_args()

    B = args.url.rstrip("/")
    N = args.n
    horodatage = datetime.now(timezone.utc).strftime("%H%M%S")
    prefixe = "%s%s" % (args.prefixe, horodatage)
    X_ADMIN = {"X-Admin-Password": args.admin}

    print("=" * 78)
    print("TEST DE CHARGE ÉCOLEMAX — %d élèves simultanés" % N)
    print("cible   : %s" % B)
    print("comptes : %s01 … %s%02d   (mot de passe %s)" % (prefixe, prefixe, N, args.motdepasse))
    print("début   : %s" % maintenant())
    print("=" * 78)

    etapes = {nom: Etape(nom) for nom in [
        "1. Inscription (canal app)", "2a. Connexion app", "2b. Connexion site (même compte)",
        "3a. /api/me", "3b. /api/subjects", "3c. /api/exercises", "3d. /api/quiz",
        "4a. Réponse de quiz", "4b. Professeur IA (/api/ai/ask)",
    ]}

    # ---- surveillance /health (disponibilité + redémarrages) -------------------------
    sante = []
    stop = threading.Event()

    def sonder_sante():
        while not stop.is_set():
            code, ms, texte = req("GET", B + "/health", timeout=30)
            d = json_de(texte)
            sante.append({"t": maintenant(), "code": code, "ms": round(ms, 1),
                          "uptime_s": d.get("uptime_s"), "version": d.get("version")})
            stop.wait(2.0)

    # ---- administrateur : dashboard en temps réel -----------------------------------
    dash = {"sondes": [], "latences": [], "latences_live": [], "latences_users": [], "erreurs": {}}
    stop_dash = threading.Event()
    inscription_ts = {}          # pseudo -> horodatage (perf_counter) de l'inscription réussie
    vu_dans_dashboard = {}       # pseudo -> (perf_counter, delai_s)
    verrou_dash = threading.Lock()

    def dashboard_temps_reel():
        tour = 0
        while not stop_dash.is_set():
            tour += 1
            # 1) /api/admin/live : l'appel que fait le VRAI tableau de bord toutes les 5 s
            code_l, ms_l, texte_l = req("GET", B + "/api/admin/live", entetes=X_ADMIN, timeout=40)
            if code_l == 200:
                dash["latences_live"].append(round(ms_l, 1))
            else:
                dash["erreurs"]["live_%s" % code_l] = dash["erreurs"].get("live_%s" % code_l, 0) + 1

            code_s, ms_s, texte_s = req("GET", B + "/api/admin/stats", entetes=X_ADMIN, timeout=40)
            avec = False
            if code_s == 200:
                d = json_de(texte_s)
                avec = (d.get("total_users") is not None)
                dash["latences"].append(round(ms_s, 1))
                if not avec:
                    dash["erreurs"]["stats_sans_total_users"] = dash["erreurs"].get("stats_sans_total_users", 0) + 1
            else:
                dash["erreurs"]["stats_%s" % code_s] = dash["erreurs"].get("stats_%s" % code_s, 0) + 1

            # 2) liste des élèves : une sonde sur 3 (réponse plus lourde : toute la table users)
            vus = []
            code_u, ms_u = 200, 0.0
            if tour % 3 == 1:
                code_u, ms_u, texte_u = req("GET", B + "/api/admin/users?recherche=" + prefixe,
                                            entetes=X_ADMIN, timeout=60)
                if code_u == 200:
                    lst = json_de(texte_u)
                    if isinstance(lst, list):
                        vus = lst
                        dash["latences_users"].append(round(ms_u, 1))
                    else:
                        dash["erreurs"]["users_format"] = dash["erreurs"].get("users_format", 0) + 1
                else:
                    dash["erreurs"]["users_%s" % code_u] = dash["erreurs"].get("users_%s" % code_u, 0) + 1

            t = time.perf_counter()
            pseudos_vus = []
            for u in vus:
                if isinstance(u, dict) and u.get("pseudo"):
                    pseudos_vus.append(u["pseudo"])
                    with verrou_dash:
                        if u["pseudo"] not in vu_dans_dashboard:
                            ts_ins = inscription_ts.get(u["pseudo"])
                            vu_dans_dashboard[u["pseudo"]] = (
                                t - ts_ins if ts_ins else None)
            dash["sondes"].append({"t": maintenant(), "stats": code_s, "users": code_u,
                                   "total_users": json_de(texte_s).get("total_users"),
                                   "vus": len(vus), "ms": [round(ms_s, 1), round(ms_u, 1)]})
            stop_dash.wait(1.0)

    th_sante = threading.Thread(target=sonder_sante, daemon=True)
    th_dash = threading.Thread(target=dashboard_temps_reel, daemon=True)
    th_sante.start()
    time.sleep(1.0)
    th_dash.start()
    time.sleep(1.5)

    # ---- 1. inscriptions simultanées --------------------------------------------------
    comptes = {}   # i -> {"pseudo", "id", "token"}
    def inscrire(i):
        pseudo = "%s%02d" % (prefixe, i + 1)
        if args.etirement > 0:
            time.sleep(args.etirement * (i / max(1, N - 1)))
        code, ms, texte = req("POST", B + "/api/register", {
            "pseudo": pseudo, "email": "%s@test.ecolemax.sn" % pseudo,
            "mot_de_passe": args.motdepasse, "niveau": "Terminale", "canal": "app",
        }, timeout=90, agent=UA_APP)
        etapes["1. Inscription (canal app)"].ajouter(code, ms, texte)
        d = json_de(texte)
        if code == 200 and d.get("ok"):
            inscription_ts[pseudo] = time.perf_counter()
            comptes[i] = {"pseudo": pseudo, "id": (d.get("user") or {}).get("id"), "token": d.get("token")}
        return code, ms

    if not args.sans_inscription:
        print("\n▶ Étape 1 — %d inscriptions simultanées…" % N)
        with cf.ThreadPoolExecutor(max_workers=N) as ex:
            list(ex.map(inscrire, range(N)))
        r = etapes["1. Inscription (canal app)"].resume()
        print("   réussies : %d/%d  ·  P50 %.0f ms  ·  P95 %.0f ms  ·  max %.0f ms"
              % (r["reussis"], r["total"], r["temps_ms"].get("p50", 0), r["temps_ms"].get("p95", 0), r["temps_ms"].get("max", 0)))
        if r["codes_echec"]:
            print("   échecs  :", r["codes_echec"], "→", r["exemples_erreurs"])

    # ---- 2. connexions simultanées (même compte, app + site) -------------------------
    def connecter(i, canal):
        pseudo = "%s%02d" % (prefixe, i + 1)
        code, ms, texte = req("POST", B + "/api/login",
                              {"pseudo": pseudo, "mot_de_passe": args.motdepasse},
                              timeout=90, agent=(UA_APP if canal == "app" else UA_SUITE))
        etapes["2a. Connexion app" if canal == "app" else "2b. Connexion site (même compte)"].ajouter(code, ms, texte)
        d = json_de(texte)
        if code == 200 and d.get("ok") and i in comptes:
            comptes[i]["token"] = d.get("token") or comptes[i].get("token")
        return code

    print("\n▶ Étape 2 — %d connexions simultanées depuis l'app, puis %d depuis le site…" % (N, N))
    with cf.ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(lambda i: connecter(i, "app"), range(N)))
    time.sleep(1.0)
    with cf.ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(lambda i: connecter(i, "site"), range(N)))

    # ---- 3. parcours élève sous charge ------------------------------------------------
    def appel(i, nom, methode, chemin, donnees=None, token=True):
        c = comptes.get(i)
        code, ms, texte = req(methode, B + chemin, donnees,
                              token=(c or {}).get("token") if token else None,
                              timeout=90, agent=UA_APP)
        etapes[nom].ajouter(code, ms, texte)
        return code, texte

    print("\n▶ Étape 3 — parcours élève simultané (/api/me, subjects, exercises, quiz)…")
    with cf.ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(lambda i: appel(i, "3a. /api/me", "GET", "/api/me"), range(N)))
    with cf.ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(lambda i: appel(i, "3b. /api/subjects", "GET", "/api/subjects", token=False), range(N)))
    with cf.ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(lambda i: appel(i, "3c. /api/exercises", "GET", "/api/exercises?sujet=math&niveau=Terminale"), range(N)))
    quiz_ids = {}
    def charger_quiz(i):
        code, texte = appel(i, "3d. /api/quiz", "GET", "/api/quiz?limite=5")
        d = json_de(texte)
        q = (d.get("quiz") or [])
        if q:
            quiz_ids[i] = q[0].get("id")
    with cf.ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(charger_quiz, range(N)))

    print("▶ Étape 4 — %d réponses de quiz + %d appels au professeur IA…" % (max(1, N // 2), args.ia))
    def repondre(i):
        if i in quiz_ids:
            appel(i, "4a. Réponse de quiz", "POST", "/api/quiz/reponse",
                  {"quiz_id": quiz_ids[i], "reponse": i % 4})
    with cf.ThreadPoolExecutor(max_workers=max(1, N // 2)) as ex:
        list(ex.map(repondre, range(0, N, 2)))

    def demander_ia(i):
        appel(i, "4b. Professeur IA (/api/ai/ask)", "POST", "/api/ai/ask",
              {"question": "Combien font %d fois 7 ?" % (3 + i % 5)})
    with cf.ThreadPoolExecutor(max_workers=max(1, args.ia)) as ex:
        list(ex.map(demander_ia, range(min(args.ia, N))))

    # ---- fin de la surveillance --------------------------------------------------------
    time.sleep(3.0)   # laisse le dashboard finir sa dernière sonde
    stop_dash.set()
    stop.set()
    th_dash.join(timeout=15)
    th_sante.join(timeout=10)

    # ---- résultats ----------------------------------------------------------------------
    resumes = [etapes[n].resume() for n in etapes]
    lat_dash = percentiles(dash["latences"]) if dash["latences"] else {}
    lat_live = percentiles(dash["latences_live"]) if dash["latences_live"] else {}
    lat_users = percentiles(dash["latences_users"]) if dash["latences_users"] else {}
    delais = [d for p, d in vu_dans_dashboard.items() if d is not None and p.startswith(prefixe)]
    vus_total = len([p for p in vu_dans_dashboard if p.startswith(prefixe)])
    synchro = {
        "comptes_inscrits": len(comptes),
        "comptes_vus_dans_dashboard": vus_total,
        "delai_apparition_s": percentiles(delais) if delais else {},
        "sondes_dashboard": len(dash["sondes"]),
        "latence_dashboard_ms": lat_dash,
        "latence_dashboard_live_ms": lat_live,
        "latence_liste_eleves_ms": lat_users,
        "erreurs_dashboard": dash["erreurs"],
        "derniere_sonde": dash["sondes"][-1] if dash["sondes"] else None,
    }
    codes_sante = [s["code"] for s in sante]
    uptimes = [s["uptime_s"] for s in sante if s.get("uptime_s") is not None]
    redemarrage = any(b < a for a, b in zip(uptimes, uptimes[1:])) if len(uptimes) > 1 else False
    sante_resume = {
        "sondes": len(sante),
        "codes": {str(c): codes_sante.count(c) for c in set(codes_sante)},
        "latence_ms": percentiles([s["ms"] for s in sante if s["code"] == 200]),
        "redemarrage_detecte": redemarrage,
        "uptime_debut_s": uptimes[0] if uptimes else None,
        "uptime_fin_s": uptimes[-1] if uptimes else None,
        "version": sante[-1].get("version") if sante else None,
    }

    rapport = {
        "quand": maintenant(), "cible": B, "n": N, "prefixe": prefixe,
        "etirement_s": args.etirement,
        "etapes": resumes, "sante": sante_resume, "synchro_dashboard": synchro,
        "comptes_crees": [{"id": c.get("id"), "pseudo": c["pseudo"]} for c in comptes.values()],
        "details_sante": sante, "details_dashboard": dash["sondes"],
    }

    print("\n" + "=" * 78)
    print("RÉSULTATS RÉELS — %s" % maintenant())
    print("=" * 78)
    print("%-42s %8s %8s %8s %8s %8s" % ("ÉTAPE", "OK/TOT", "P50 ms", "P95 ms", "P99 ms", "MAX ms"))
    for r in resumes:
        t = r["temps_ms"]
        print("%-42s %8s %8.0f %8.0f %8.0f %8.0f" % (
            r["etape"], "%d/%d" % (r["reussis"], r["total"]),
            t.get("p50", 0), t.get("p95", 0), t.get("p99", 0), t.get("max", 0)))
        if r["codes_echec"]:
            print("      ⚠ échecs %s : %s" % (r["codes_echec"], list(r["exemples_erreurs"].values())[:2]))
    print("-" * 78)
    print("Disponibilité /health : %s  (redémarrage détecté : %s)" % (sante_resume["codes"], "OUI" if redemarrage else "non"))
    if sante_resume["latence_ms"]:
        print("Latence /health       : P50 %.0f ms · max %.0f ms" % (sante_resume["latence_ms"]["p50"], sante_resume["latence_ms"]["max"]))
    print("Dashboard temps réel  : %d/%d comptes vus · sondes %d" % (vus_total, len(comptes), synchro["sondes_dashboard"]))
    print("  /api/admin/live (rafraîchissement du dashboard) : P50 %.0f ms · P95 %.0f ms" % (
        lat_live.get("p50", 0), lat_live.get("p95", 0)))
    print("  /api/admin/stats                               : P50 %.0f ms · P95 %.0f ms" % (
        lat_dash.get("p50", 0), lat_dash.get("p95", 0)))
    print("  /api/admin/users (liste complète des élèves)   : P50 %.0f ms · P95 %.0f ms" % (
        lat_users.get("p50", 0), lat_users.get("p95", 0)))
    if delais:
        print("Délai inscription → visible dans le dashboard : P50 %.1f s · max %.1f s"
              % (synchro["delai_apparition_s"].get("p50", 0), synchro["delai_apparition_s"].get("max", 0)))
    if synchro["erreurs_dashboard"]:
        print("Erreurs dashboard     : %s" % synchro["erreurs_dashboard"])

    with open(args.rapport, "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2)
    print("\nRapport détaillé : %s" % args.rapport)

    # ---- nettoyage ------------------------------------------------------------------------
    if args.nettoyer:
        print("\n▶ Nettoyage : suppression des %d comptes de test via l'API admin…" % len(comptes))
        def supprimer(c):
            code, ms, texte = req("POST", B + "/api/admin/user/delete", {"user_id": c["id"]},
                                  entetes=X_ADMIN, timeout=60)
            return code
        with cf.ThreadPoolExecutor(max_workers=8) as ex:
            codes = list(ex.map(supprimer, list(comptes.values())))
        ok = sum(1 for c in codes if c == 200)
        print("   supprimés : %d/%d" % (ok, len(codes)))


if __name__ == "__main__":
    principal()
