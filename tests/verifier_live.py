#!/usr/bin/env python3
"""ÉcoleMax — vérification complète APRÈS déploiement (site en ligne).

Usage :
    python3 tests/verifier_live.py                      # https://ecolemax-sycheikhcorp.koyeb.app
    python3 tests/verifier_live.py http://127.0.0.1:8000

Contrôles :
  1. /health contient la version 2.5.0+, le bloc "ia" et le fichier de sauvegarde chiffré
  2. Page d'accueil : bandeau « CREE PAR SYCHEIKHCORP »
  3. Routes nouvelles : /api/quiz/universel, /api/admin/logs, POST /api/change_plan
  4. APK : /EcoleMax.apk sert la derniere version, taille identique au fichier local
  5. IA hors-math : 12 questions factuelles — vérifie que la réponse contient le fait attendu
  6. Étudiant : inscription, connexion (pseudo en majuscules), chat IA, changement de plan
"""
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://ecolemax-sycheikhcorp.koyeb.app").rstrip("/")
ADMIN = {"X-Admin-Password": "ecolemax2026"}
RES = []   # (nom, ok, détail)


def req(path, method="GET", data=None, headers=None, raw=False, timeout=90):
    h = dict(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            b = resp.read()
            return resp.status, (b if raw else json.loads(b.decode() or "null"))
    except urllib.error.HTTPError as e:
        b = e.read()
        try:
            return e.code, json.loads(b.decode() or "null")
        except Exception:
            return e.code, b[:200]


def noter(nom, ok, detail=""):
    RES.append((nom, ok, detail))
    print(("  ✅ " if ok else "  ❌ ") + nom + (" — " + str(detail)[:160] if detail else ""))


print("=== 1. Santé / version ===")
st, h = req("/health")
noter("/health 200", st == 200 and isinstance(h, dict), st)
version = (h or {}).get("version", "?") if isinstance(h, dict) else "?"
noter("version >= 2.5.0", str(version) >= "2.5.0", "version=" + str(version))
noter("bloc 'ia' présent", isinstance(h, dict) and isinstance(h.get("ia"), dict))
noter("build v4", isinstance(h, dict) and str(h.get("build", "")).startswith("v4"), (h or {}).get("build"))
sauv = (h or {}).get("sauvegarde") or {}
noter("sauvegarde chiffrée", str(sauv.get("fichier", "")).endswith(".enc"), sauv.get("fichier"))

print("=== 2. Site public ===")
st, html = req("/", raw=True)
txt = html.decode("utf-8", "ignore") if isinstance(html, bytes) else str(html)
noter("bandeau CREE PAR SYCHEIKHCORP", "CREE PAR SYCHEIKHCORP" in txt)

print("=== 3. Routes v4 ===")
st, q = req("/api/quiz/universel?limite=12")
ok = st == 200 and isinstance(q, dict) and len(q.get("questions") or q.get("quiz") or []) >= 5
noter("/api/quiz/universel", ok, (list(q.keys()) if isinstance(q, dict) else q))
st, lg = req("/api/admin/logs?n=20", headers=ADMIN)
noter("/api/admin/logs", st == 200 and isinstance(lg, dict) and "actions" in lg,
      (len(lg.get("actions", [])) if isinstance(lg, dict) else lg))

print("=== 4. APK ===")
# Chaque APK est comparé à SON fichier local (les archives 1.0.0/1.0.1/1.0.2 ont
# des tailles différentes) ; /EcoleMax.apk doit servir la dernière version.
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for url, fichier in (("/EcoleMax.apk", "EcoleMax.apk"),
                     ("/EcoleMax.apk", "EcoleMax-1.0.3.apk"),
                     ("/EcoleMax-1.0.2.apk", "EcoleMax-1.0.2.apk")):
    local = os.path.join(RACINE, fichier)
    attendu = os.path.getsize(local) if os.path.isfile(local) else None
    st, b = req(url, raw=True, timeout=120)
    taille = len(b) if isinstance(b, bytes) else 0
    noter("%s == %s" % (url, fichier), st == 200 and (attendu is None or taille == attendu),
          "HTTP %s, %d octets%s" % (st, taille, (" (attendu %d)" % attendu) if attendu else ""))

print("=== 5. IA hors-math ===")
pseudo = "verif" + str(random.randint(10000, 99999))
st, ins = req("/api/register", "POST", {"pseudo": pseudo, "mot_de_passe": "Test1234", "niveau": "3e"})
tok = (ins or {}).get("token") if isinstance(ins, dict) else None
noter("inscription", st == 200 and bool(tok), pseudo)
H = {"Authorization": "Bearer " + (tok or "")}

st, co = req("/api/login", "POST", {"pseudo": "  " + pseudo.upper() + "  ", "mot_de_passe": "Test1234"})
noter("connexion pseudo MAJUSCULES + espaces", st == 200 and bool((co or {}).get("token")), st)

# (question, mots attendus dans la réponse, chercher seulement dans le début)
QUESTIONS = [
    ("Qui est César ?", ["romain", "romaine", "jules césar", "jules cesar"], False),
    ("Quelle est la capitale du Kenya ?", ["nairobi"], True),
    ("Qui a écrit Les Misérables ?", ["victor hugo"], False),
    ("Quel est le plus long fleuve d'Afrique ?", ["nil"], True),
    ("En quelle année le Sénégal est-il devenu indépendant ?", ["1960"], True),
    ("Que signifie ADN ?", ["acide désoxyribonucléique", "acide desoxyribonucleique"], False),
    ("Qui a dirigé la France pendant la Première Guerre mondiale ?", ["clemenceau", "poincaré", "poincare"], False),
    ("Quelle planète est la plus proche du Soleil ?", ["mercure"], False),
    ("Que s'est-il passé le 14 juillet 1789 ?", ["bastille"], False),
    ("Qui a inventé le téléphone ?", ["bell", "meucci"], False),
    ("Quelle est la monnaie du Nigeria ?", ["naira"], True),
    ("Quel est l'organe principal de la respiration ?", ["poumon"], False),
]
lignes_ia = []
for question, mots, debut in QUESTIONS:
    t0 = time.time()
    st, r = req("/api/ai/ask", "POST", {"question": question}, headers=H, timeout=120)
    dt = time.time() - t0
    rep = ""
    if isinstance(r, dict):
        rep = r.get("reponse") or r.get("reponse_ia") or r.get("texte") or json.dumps(r, ensure_ascii=False)
    elif isinstance(r, str):
        rep = r
    rep_propre = rep.replace("*", "").replace("_", "").strip()
    bas = (rep_propre[:120] if debut else rep_propre).lower()
    trouve = [m for m in mots if m in bas]
    ok = st == 200 and bool(trouve)
    src = (r or {}).get("source", "") if isinstance(r, dict) else ""
    noter("IA: " + question[:46], ok, "%.1fs | source=%s | %s" % (dt, src, rep[:150].replace("\n", " ")))
    lignes_ia.append({"question": question, "ok": ok, "secondes": round(dt, 1), "source": src, "reponse": rep})

print("=== 6. Changement de plan ===")
st, cp = req("/api/change_plan", "POST", {"plan": "1mois", "method": "wave"}, headers=H)
ok = st == 200 and isinstance(cp, dict) and cp.get("ok") and str(cp.get("reference", "")).startswith("CHG-")
noter("/api/change_plan 1mois (wave)", ok, json.dumps(cp, ensure_ascii=False)[:200])
noter("aucune confirmation sans admin", "en_attente" == (cp or {}).get("statut"), (cp or {}).get("statut"))

echecs = [r for r in RES if not r[1]]
print("\n=== BILAN : %d/%d OK ===" % (len(RES) - len(echecs), len(RES)))
for nom, ok, d in echecs:
    print("  ❌ " + nom + " — " + str(d)[:200])
json.dump({"base": BASE, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "resultats":
           [{"controle": n, "ok": o, "detail": str(d)[:300]} for n, o, d in RES], "ia": lignes_ia},
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rapport_verif_live.json"), "w"),
          ensure_ascii=False, indent=1)
sys.exit(1 if echecs else 0)
