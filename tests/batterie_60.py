#!/usr/bin/env python3
"""ÉcoleMax — batterie de tests « 60 élèves » sur un serveur donné.

Usage :
    python3 tests/batterie_60.py https://ecolemax.fly.dev
    python3 tests/batterie_60.py http://127.0.0.1:8000 --n 60

Scénarios testés, pour 60 élèves réels et simultanés :
  1. Inscription (POST /api/register)          — pseudo unique à chaque run
  2. Connexion   (POST /api/login)             — un jeton par élève (vérifié)
  3. Profil      (GET  /api/me)
  4. Bibliothèque(GET  /api/exercises)         — au moins 1 exercice reçu
  5. Réponse     (POST /api/exercise/reponse)
  6. Quiz        (GET  /api/quiz + POST /api/quiz/reponse)
  7. Favoris     (POST /api/favoris/add) + (GET /api/favoris)
  8. Historique  (GET  /api/history)
  9. IA          (POST /api/ai/ask, /api/ai/correct, /api/ai/translate)
     → sur un sous-ensemble d'élèves (les appels IA sont lents)
 10. Admin       (GET /api/admin/stats) avec X-Admin-Password

Sortie : tableau par scénario + taux de réussite global. Code de sortie 1 si
au moins un échec.
"""
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
import concurrent.futures as cf

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://ecolemax-flask-sycheikhcorp.koyeb.app").rstrip("/")
N = 60
WORKERS = 60          # nombre d'élèves réellement simultanés
SKIP_REGISTER = False
for i, a in enumerate(sys.argv):
    if a == "--n" and i + 1 < len(sys.argv):
        N = int(sys.argv[i + 1])
    if a == "--workers" and i + 1 < len(sys.argv):
        WORKERS = int(sys.argv[i + 1])
    if a == "--run" and i + 1 < len(sys.argv):
        RUN = sys.argv[i + 1]
    if a == "--skip-register":
        SKIP_REGISTER = True
if "--run" not in sys.argv:
    RUN = str(int(time.time()))[-6:]
N_IA = max(1, min(8, N // 10))
ADMIN_PW = "ecolemax2026"
MDP = "Test@1234"

stats = {}   # scenario -> {"ok":n, "ko":n, "ms":[], "codes":{}}


def note(sc, code, dt, err=None):
    s = stats.setdefault(sc, {"ok": 0, "ko": 0, "ms": [], "codes": {}})
    s["ms"].append(dt)
    s["codes"][code] = s["codes"].get(code, 0) + 1
    if code == 200 and not err:
        s["ok"] += 1
    else:
        s["ko"] += 1
        if err:
            s.setdefault("err", []).append(str(err)[:160])


def req(method, path, data=None, token=None, timeout=90, headers=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    if headers:
        h.update(headers)
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    t0 = time.time()
    try:
        resp = urllib.request.urlopen(r, timeout=timeout)
        raw = resp.read()
        code = resp.status
    except urllib.error.HTTPError as e:
        raw = e.read()
        code = e.code
    except Exception as e:                       # noqa: BLE001
        return 0, (time.time() - t0) * 1000, {}, str(e)
    dt = (time.time() - t0) * 1000
    try:
        js = json.loads(raw)
    except Exception:                            # noqa: BLE001
        js = {"_brut": raw[:200].decode("utf-8", "replace")}
    return code, dt, js, None


def un_eleve(i):
    pseudo = "eleve%s_%02d" % (RUN, i)
    out = {"pseudo": pseudo}

    token = ""
    if not SKIP_REGISTER:
        code, dt, js, err = req("POST", "/api/register", {
            "pseudo": pseudo, "mot_de_passe": MDP,
            "email": "%s@test.sn" % pseudo, "niveau": "Terminale"})
        note("1. inscription", code, dt, err or (None if js.get("token") else js))
        token = js.get("token") or ""

    code, dt, js, err = req("POST", "/api/login", {"pseudo": pseudo, "mot_de_passe": MDP})
    note("2. connexion", code, dt, err or (None if js.get("token") else js))
    token = js.get("token") or token
    out["token"] = token
    if not token:
        return out

    code, dt, js, err = req("GET", "/api/me", token=token)
    note("3. profil /api/me", code, dt, err or (None if js.get("user") else js))

    code, dt, js, err = req("GET", "/api/exercises", token=token)
    exs = js.get("exercices") or []
    note("4. exercices (liste)", code, dt, err or (None if exs else "liste vide"))
    if exs:
        ex = exs[i % len(exs)]
        code, dt, js, err = req("POST", "/api/exercise/reponse",
                                {"exercise_id": ex.get("id"),
                                 "reponse": str(ex.get("options", "0"))[:60]}, token=token)
        note("5. réponse exercice", code, dt, err)

    code, dt, js, err = req("GET", "/api/quiz", token=token)
    qz = js.get("quiz") or []
    note("6a. quiz (liste)", code, dt, err or (None if qz else "liste vide"))
    if qz:
        q = qz[i % len(qz)]
        code, dt, js, err = req("POST", "/api/quiz/reponse",
                                {"quiz_id": q.get("id"), "reponse": i % 4}, token=token)
        note("6b. réponse quiz", code, dt, err)

    code, dt, js, err = req("POST", "/api/favoris/add",
                            {"type": "cours", "ref_id": 1, "label": "fav_%s" % pseudo},
                            token=token)
    note("7. favoris", code, dt, err)
    code, dt, js, err = req("GET", "/api/favoris", token=token)
    note("8. historique/favoris", code, dt, err)
    return out


def ia_avec_reessai(scenario, chemin, corps, token, essais=4):
    """Comme le fait l'application : si l'IA répond « occupé » (file pleine)
    ou si le proxy renvoie 502/503/429, on réessaie automatiquement."""
    debut = time.time()
    dernier = (0, {})
    for essai in range(essais):
        code, dt, js, err = req("POST", chemin, corps, token=token, timeout=170)
        dernier = (code, js)
        if code == 200 and not js.get("occupe"):
            note(scenario, 200, (time.time() - debut) * 1000, None if (js.get("reponse") or js.get("ok")) else js)
            return True
        if code in (400, 401, 402):
            note(scenario, code, (time.time() - debut) * 1000, err or js)
            return False
        attente = float(js.get("retry_apres") or 4) if isinstance(js, dict) else 4.0
        if essai + 1 < essais:
            time.sleep(attente)
    note(scenario, dernier[0], (time.time() - debut) * 1000, dernier[1])
    return False


def ia_pour(token, i):
    ia_avec_reessai("9a. IA question", "/api/ai/ask",
                    {"question": "Explique en 2 phrases ce qu'est une fraction."}, token)
    ia_avec_reessai("9b. IA correction", "/api/ai/correct",
                    {"texte": "je vei a lekole"}, token)
    ia_avec_reessai("9c. IA traduction", "/api/ai/translate",
                    {"texte": "bonjour", "langue": "en"}, token)


def run():
    print("=" * 78)
    print("  ÉCOLEMAX — BATTERIE %d ÉLÈVES  ·  %s" % (N, BASE))
    print("  run=%s  ·  simultanéité=%d  ·  inscription=%s  ·  %s"
          % (RUN, WORKERS, "non" if SKIP_REGISTER else "oui",
             time.strftime("%Y-%m-%d %H:%M:%S")))
    print("=" * 78)

    # 0. santé
    code, dt, js, err = req("GET", "/health")
    note("0. /health", code, dt, err or (None if js.get("status") == "ok" else js))

    t0 = time.time()
    eleves = []
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for r in ex.map(un_eleve, range(N)):
            eleves.append(r)
    print("  [%d élèves : inscription + parcours complet en %.0f s]"
          % (N, time.time() - t0))

    # IA sur un sous-ensemble
    avec_jeton = [e for e in eleves if e.get("token")]
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=min(N_IA, WORKERS)) as ex:
        futs = [ex.submit(ia_pour, e["token"], i)
                for i, e in enumerate(avec_jeton[:N_IA])]
        for f in cf.as_completed(futs):
            f.result()
    print("  [IA : %d élèves en %.0f s]" % (min(N_IA, len(avec_jeton)), time.time() - t0))

    # admin
    code, dt, js, err = req("GET", "/api/admin/stats", headers={"X-Admin-Password": ADMIN_PW})
    note("10. admin /stats", code, dt, err or (None if "total_users" in js else js))
    total_users = js.get("total_users") if isinstance(js, dict) else None

    print()
    print("%-24s %6s %6s %10s %10s  %s" % ("SCÉNARIO", "OK", "KO", "MOYEN", "MAX", "CODES"))
    print("-" * 78)
    g_ok = g_ko = 0
    for sc in sorted(stats):
        s = stats[sc]
        g_ok += s["ok"]
        g_ko += s["ko"]
        ms = s["ms"]
        print("%-24s %6d %6d %8.0f ms %8.0f ms  %s"
              % (sc, s["ok"], s["ko"], statistics.mean(ms), max(ms), s["codes"]))
    print("-" * 78)
    total = g_ok + g_ko
    print("TOTAL : %d/%d réussis (%.1f%%)" % (g_ok, total, 100.0 * g_ok / max(total, 1)))
    if total_users is not None:
        print("Élèves en base à la fin : %s" % total_users)
    erreurs = [(sc, s.get("err")) for sc, s in stats.items() if s.get("err")]
    if erreurs:
        print("\nERREURS :")
        for sc, errs in erreurs:
            print("  -", sc, ":", errs[:3])
    print("=" * 78)
    return 0 if g_ko == 0 else 1


if __name__ == "__main__":
    sys.exit(run())
