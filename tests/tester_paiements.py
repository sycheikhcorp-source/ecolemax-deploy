#!/usr/bin/env python3
"""ÉcoleMax — test complet des moyens de paiement, exactement comme depuis
le tableau de bord (création → activation admin → abonnement actif → Journal).

Usage :
    python3 tests/tester_paiements.py                         # https://ecolemax-flask-sycheikhcorp.koyeb.app
    python3 tests/tester_paiements.py http://127.0.0.1:8000

Pour chaque moyen (Wave, Orange Money, Free Money, Carte) :
  1. l'élève demande un changement de plan payant   (POST /api/change_plan)
  2. l'élève ne peut PAS confirmer seul              (POST /api/payment/confirm → 403)
  3. l'admin voit la demande « en attente »          (GET  /api/admin/live, onglet Abonnés)
  4. l'admin clique « ✅ Activer »                   (POST /api/admin/abonnement/confirmer_id)
  5. l'abonnement est actif, le paiement passe « success », le plan est actif pour l'élève
  6. le Journal montre : changement_plan, admin_action, paiement_confirm
Un dernier cas vérifie le refus admin (POST /api/admin/abonnement/reject).
"""
import json
import random
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://ecolemax-flask-sycheikhcorp.koyeb.app").rstrip("/")
ADMIN = {"X-Admin-Password": "ecolemax2026"}
RES = []


def req(path, method="GET", data=None, headers=None, timeout=60):
    h = dict(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            b = resp.read()
            return resp.status, json.loads(b.decode() or "null")
    except urllib.error.HTTPError as e:
        b = e.read()
        try:
            return e.code, json.loads(b.decode() or "null")
        except Exception:
            return e.code, b[:200]


def noter(nom, ok, detail=""):
    RES.append((nom, ok, str(detail)))
    print(("  ✅ " if ok else "  ❌ ") + nom + (" — " + str(detail)[:170] if detail else ""))


pseudo = "pay" + str(random.randint(100000, 999999))
st, ins = req("/api/register", "POST", {"pseudo": pseudo, "mot_de_passe": "Test1234", "niveau": "4e"})
H = {"Authorization": "Bearer " + ((ins or {}).get("token") or "")}
print("Élève de test : %s (inscription HTTP %s)" % (pseudo, st))

MOYENS = [("wave", "Wave"), ("orange", "Orange Money"), ("free", "Free Money"), ("card", "Carte")]
journal_vu = []

for code, nom in MOYENS:
    print("\n=== %s (%s) ===" % (nom, code))
    st, d = req("/api/change_plan", "POST", {"plan": "1semaine", "method": code}, H)
    d = d if isinstance(d, dict) else {}
    ref, aid = d.get("reference"), d.get("abonnement_id")
    noter("création de la demande", st == 200 and bool(ref) and d.get("statut") == "en_attente",
          "ref=%s abo=%s montant=%s statut=%s numero=%s" % (ref, aid, d.get("montant"), d.get("statut"), d.get("numero") or "—"))
    noter("instructions de paiement affichées à l'élève", bool(d.get("instructions")),
          (d.get("instructions") or "")[:120])

    st2, _ = req("/api/payment/confirm", "POST", {"reference": ref}, H)
    noter("l'élève ne peut pas confirmer seul (403)", st2 == 403, "HTTP %s" % st2)

    st3, live = req("/api/admin/live", headers=ADMIN)
    abos = (live or {}).get("abonnes") or []
    mien = [a for a in abos if a.get("id") == aid]
    noter("visible dans le dashboard (onglet Abonnés, en attente)",
          st3 == 200 and bool(mien) and mien[0].get("statut") == "en_attente",
          mien[0].get("statut") if mien else "absent")

    st4, conf = req("/api/admin/abonnement/confirmer_id", "POST", {"abonnement_id": aid}, ADMIN)
    conf = conf if isinstance(conf, dict) else {}
    noter("admin clique « Activer »", st4 == 200 and conf.get("ok") is True,
          "expire=%s paiements_confirmes=%s" % (conf.get("expire"), len(conf.get("paiements_confirmes") or [])))

    st5, live = req("/api/admin/live", headers=ADMIN)
    abos = (live or {}).get("abonnes") or []
    mien = [a for a in abos if a.get("id") == aid]
    noter("abonnement actif dans le dashboard", bool(mien) and mien[0].get("statut") == "actif",
          mien[0].get("statut") if mien else "absent")

    pays = [p for p in ((live or {}).get("paiements") or []) if p.get("reference") == ref]
    noter("paiement passé à « success »", bool(pays) and pays[0].get("statut") == "success",
          pays[0].get("statut") if pays else "absent")

    st6, moi = req("/api/me", headers=H)
    plan = (moi or {}).get("plan") or {}
    noter("plan actif pour l'élève", plan.get("code") == "1semaine", "%s (%s)" % (plan.get("code"), plan.get("nom")))

    st7, lg = req("/api/admin/logs?n=60", headers=ADMIN)
    actions = (lg or {}).get("actions") or []
    miennes = [a for a in actions if a.get("pseudo") == pseudo or ref in str(a.get("detail", ""))
               or (a.get("action") == "admin_action" and ("Abonnement %s " % aid) in str(a.get("detail", "")))]
    libelles = sorted({a.get("action") for a in miennes})
    noter("Journal : création + activation + paiement confirmé",
          {"changement_plan", "admin_action", "paiement_confirm"} <= set(libelles), "actions=" + ",".join(libelles))
    journal_vu.extend([{"eleve": a.get("pseudo"), "action": a.get("action"), "detail": a.get("detail"),
                        "date": a.get("date")} for a in miennes[:6]])

print("\n=== Refus par l'administrateur (carte) ===")
st, d = req("/api/change_plan", "POST", {"plan": "mensuel", "method": "card"}, H)
d = d if isinstance(d, dict) else {}
ref2, aid2 = d.get("reference"), d.get("abonnement_id")
st, rj = req("/api/admin/abonnement/reject", "POST", {"abonnement_id": aid2, "motif": "Paiement non reçu"}, ADMIN)
noter("admin refuse la demande", st == 200 and (rj or {}).get("ok") is True, str(rj)[:90])
st, live = req("/api/admin/live", headers=ADMIN)
mien = [a for a in ((live or {}).get("abonnes") or []) if a.get("id") == aid2]
noter("abonnement marqué « refuse »", bool(mien) and mien[0].get("statut") == "refuse",
      mien[0].get("statut") if mien else "absent")
pays = [p for p in ((live or {}).get("paiements") or []) if p.get("reference") == ref2]
noter("paiement marqué « refuse »", bool(pays) and pays[0].get("statut") == "refuse",
      pays[0].get("statut") if pays else "absent")
plan = ((req("/api/me", headers=H)[1]) or {}).get("plan") or {}
noter("l'élève garde son ancien plan (pas d'activation)", plan.get("code") == "1semaine", str(plan.get("code")))

print("\n=== Journal (extrait, tel qu'affiché dans l'onglet Journal) ===")
for l in journal_vu[:12]:
    print("  %s | %-14s | %-16s | %s" % (str(l["date"])[11:19], str(l["eleve"])[:14], str(l["action"])[:16], str(l["detail"])[:70]))

echecs = [r for r in RES if not r[1]]
print("\n=== BILAN PAIEMENTS : %d/%d OK ===" % (len(RES) - len(echecs), len(RES)))
for nom, ok, d in echecs:
    print("  ❌ " + nom + " — " + d[:200])
json.dump({"base": BASE, "pseudo": pseudo, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "resultats": [{"controle": n, "ok": o, "detail": d[:300]} for n, o, d in RES],
           "journal": journal_vu},
          open("rapport_paiements.json", "w"), ensure_ascii=False, indent=1)
sys.exit(1 if echecs else 0)
