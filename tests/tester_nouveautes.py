#!/usr/bin/env python3
"""ÉcoleMax — batteries de contrôle des nouveautés du 24/12/2026.

Couvre : tarifs officiels (site/app/dashboard), inscriptions en temps réel,
blocage / suppression d'un utilisateur, rappels et renouvellement d'abonnement.

Usage :
    python3 tests/tester_nouveautes.py                     # https://ecolemax.onrender.com
    python3 tests/tester_nouveautes.py http://127.0.0.1:8011
"""
import json
import random
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://ecolemax.onrender.com").rstrip("/")
ADMIN = {"X-Admin-Password": "ecolemax2026"}
OK, KO = [], []


def req(path, method="GET", data=None, headers=None, timeout=90):
    h = dict(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "null")
        except Exception:
            return e.code, None


def noter(nom, ok, detail=""):
    (OK if ok else KO).append(nom)
    print(("  ✅ " if ok else "  ❌ ") + nom + (" — " + str(detail)[:150] if detail else ""))


print("=== 1. Tarifs officiels (lus par le site, l'app et le dashboard) ===")
ATTENDU = {"gratuit": 0, "3jours": 250, "1semaine": 500, "2semaines": 1000,
           "1mois": 2000, "bac": 3000, "annuel": 10000}
st, plans = req("/api/plans")
prix = {p["code"]: p["prix"] for p in (plans or [])}
noter("/api/plans répond", st == 200 and isinstance(plans, list), st)
for code, montant in ATTENDU.items():
    noter("tarif %s = %d FCFA" % (code, montant), prix.get(code) == montant, prix.get(code))
noter("aucun ancien plan (test_10j/mensuel/trimestriel)",
      not any(c in prix for c in ("test_10j", "mensuel", "trimestriel")), list(prix))
annuel = next((p for p in plans or [] if p["code"] == "annuel"), {})
noter("pack annuel payable en tranches",
      (annuel.get("nb_tranches") or 1) > 1 and annuel.get("paiement_tranche") != "unique",
      "%s tranches de %s FCFA" % (annuel.get("nb_tranches"), annuel.get("tranche_montant")))

print("=== 2. Tableau de bord : accès et tarifs modifiables ===")
st, stats = req("/api/admin/stats", headers=ADMIN)
noter("mot de passe admin ecolemax2026 accepté", st == 200 and "total_users" in (stats or {}),
      "%s · %s élèves" % (st, (stats or {}).get("total_users")))
st, ap = req("/api/admin/plans", headers=ADMIN)
noter("GET /api/admin/plans", st == 200 and len((ap or {}).get("plans", [])) >= 7,
      len((ap or {}).get("plans", [])))
st, mod = req("/api/admin/plans", "POST", {"code": "3jours", "prix": 275}, headers=ADMIN)
_, plans2 = req("/api/plans")
prix2 = {p["code"]: p["prix"] for p in (plans2 or [])}
noter("modifier un tarif se répercute sur /api/plans", st == 200 and prix2.get("3jours") == 275,
      prix2.get("3jours"))
req("/api/admin/plans", "POST", {"code": "3jours", "prix": 250}, headers=ADMIN)
_, plans3 = req("/api/plans")
noter("tarif remis à 250 FCFA",
      {p["code"]: p["prix"] for p in (plans3 or [])}.get("3jours") == 250)

print("=== 3. Inscriptions en temps réel ===")
pseudo = "new" + str(random.randint(100000, 999999))
st, reg = req("/api/register", "POST", {"pseudo": pseudo, "mot_de_passe": "Test1234", "niveau": "2nde"})
tok = (reg or {}).get("token")
noter("inscription d'un nouvel élève", st == 200 and bool(tok), pseudo)
st, live = req("/api/admin/live", headers=ADMIN)
noms = [u["pseudo"] for u in (live or {}).get("inscrits", [])]
noter("visible immédiatement dans /api/admin/live", pseudo in noms, noms[:3])
st, users = req("/api/admin/users", headers=ADMIN)
moi = next((u for u in users or [] if u["pseudo"] == pseudo), None)
noter("présent dans la liste complète", moi is not None)
noter("plan et expiration remontés dans la liste",
      "plan_code" in (moi or {}) and "abo_expire" in (moi or {}), list((moi or {}).keys())[:6])
uid = (moi or {}).get("id")

print("=== 4. Bloquer / débloquer / supprimer un utilisateur ===")
st, _ = req("/api/admin/user/block", "POST", {"user_id": uid}, headers=ADMIN)
noter("blocage accepté", st == 200, st)
st, m = req("/api/me", headers={"Authorization": "Bearer " + (tok or "")})
noter("l'ancien jeton est refusé", st == 401, "%s %s" % (st, m))
st, co = req("/api/login", "POST", {"pseudo": pseudo, "mot_de_passe": "Test1234"})
noter("reconnexion refusée (403)", st == 403, (co or {}).get("erreur", "")[:80])
st, _ = req("/api/admin/user/unblock", "POST", {"user_id": uid}, headers=ADMIN)
st, co = req("/api/login", "POST", {"pseudo": pseudo, "mot_de_passe": "Test1234"})
noter("déblocage : reconnexion possible", st == 200 and (co or {}).get("token"), st)
tok = (co or {}).get("token") or tok

print("=== 5. Renouvellement d'abonnement ===")
st, ch = req("/api/change_plan", "POST", {"plan": "1semaine", "method": "wave"},
             headers={"Authorization": "Bearer " + (tok or "")})
noter("demande d'abonnement (en attente de paiement)", st == 200 and (ch or {}).get("ok"),
      (ch or {}).get("statut"))
st, rn = req("/api/admin/abonnement/renouveler", "POST",
             {"user_id": uid, "plan": "1semaine", "encaisser": True}, headers=ADMIN)
noter("renouvellement par l'admin", st == 200 and (rn or {}).get("ok"),
      "jusqu'au " + str((rn or {}).get("expire"))[:10])
st, notifs = req("/api/notifications", headers={"Authorization": "Bearer " + (tok or "")})
titres = [n["titre"] for n in (notifs or {}).get("notifications", [])]
noter("l'élève est notifié du renouvellement", any("renouvelé" in t for t in titres), titres[:3])

print("=== 6. Rappels d'expiration ===")
st, ech = req("/api/admin/abonnements/echeances", headers=ADMIN)
noter("GET /api/admin/abonnements/echeances", st == 200 and (ech or {}).get("ok"),
      (ech or {}).get("compteurs"))
st, rp = req("/api/admin/abonnement/rappel", "POST", {"user_id": uid}, headers=ADMIN)
noter("rappel individuel envoyé", st == 200 and (rp or {}).get("ok") and (rp or {}).get("envoyes") == 1,
      (rp or {}).get("message"))
st, rp2 = req("/api/admin/abonnement/rappel", "POST", {"user_id": uid}, headers=ADMIN)
noter("pas de doublon le même jour", (rp2 or {}).get("deja") == 1, (rp2 or {}).get("message"))
st, notifs = req("/api/notifications", headers={"Authorization": "Bearer " + (tok or "")})
titres = [n["titre"] for n in (notifs or {}).get("notifications", [])]
noter("rappel reçu dans l'application de l'élève",
      any("Rappel" in t for t in titres), titres[:4])

print("=== 7. Suppression définitive ===")
st, dl = req("/api/admin/user/delete", "POST", {"user_id": uid}, headers=ADMIN)
noter("suppression du compte", st == 200 and (dl or {}).get("ok"), (dl or {}).get("message"))
st, co = req("/api/login", "POST", {"pseudo": pseudo, "mot_de_passe": "Test1234"})
noter("le compte supprimé ne peut plus se connecter", st in (401, 404), st)

print("\n=== BILAN : %d/%d contrôles OK ===" % (len(OK), len(OK) + len(KO)))
for k in KO:
    print("  ❌ " + k)
sys.exit(1 if KO else 0)
