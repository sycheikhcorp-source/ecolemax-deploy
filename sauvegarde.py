#!/usr/bin/env python3
"""ÉcoleMax — Sauvegarde automatique de la base vers GitHub.

Pourquoi : sur Render (offre gratuite), le disque est éphémère. À chaque
redéploiement ou redémarrage, la base SQLite revient à la version du dépôt :
les inscriptions des élèves faites entre-temps seraient perdues.

Ce module exporte les tables « élèves » (petites) dans un fichier JSON du
dépôt GitHub, automatiquement, dès qu'un changement est détecté, et les
réinjecte au démarrage du serveur.

Tables sauvegardées : users, abonnements, paiements, usages, favoris,
quiz_resultats, corrections, supports, contact_messages, notifications,
results, reglages.
"""

import base64
import hashlib
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request

TABLES = [
    ("users", "id"),
    ("abonnements", "id"),
    ("paiements", "id"),
    ("usages", None),          # clé composite user_id + date
    ("favoris", None),
    ("quiz_resultats", "id"),
    ("corrections", "id"),
    ("supports", "id"),
    ("contact_messages", "id"),
    ("notifications", "id"),
    ("results", "id"),
    ("reglages", "cle"),
]

# Les sauvegardes vivent sur une branche DÉDIÉE (jamais main) : ainsi les
# commits de sauvegarde ne déclenchent pas de redéploiement Render et les
# données des élèves ne sont plus dans l'arbre de main.
FICHIER = os.environ.get("SAUV_FICHIER", "sauvegarde/donnees.enc")
FICHIER_LEGACY = "sauvegarde/etat.json"
BRANCHE = os.environ.get("GITHUB_BRANCHE_SAUV", "sauvegardes")
BRANCHE_MAIN = os.environ.get("GITHUB_BRANCH", "main")


def _cle():
    """Clé de chiffrement des sauvegardes (jamais dans le dépôt)."""
    secret = (os.environ.get("SAUV_CLE") or os.environ.get("JWT_SECRET")
              or "ecolemax-sauvegarde-v1")
    return base64.urlsafe_b64encode(
        hashlib.sha256(("ecolemax:sauvegarde:" + secret).encode()).digest())


def chiffrer(texte):
    from cryptography.fernet import Fernet
    return Fernet(_cle()).encrypt(texte.encode("utf-8")).decode("ascii")


def dechiffrer(texte):
    from cryptography.fernet import Fernet
    return Fernet(_cle()).decrypt(texte.encode("ascii")).decode("utf-8")


def jeton_fichier():
    """Jeton GitHub éventuellement déposé dans sauvegarde/.jeton (dépôt privé)."""
    try:
        chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "sauvegarde", ".jeton")
        with open(chemin, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def _api(repo, token, chemin):
    return "https://api.github.com/repos/%s/contents/%s" % (repo, chemin)


def _entetes(token):
    return {
        "Authorization": "token %s" % token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "EcoleMax-Backup",
        "Content-Type": "application/json",
    }


def _sha_branche(repo, token, branche):
    url = "https://api.github.com/repos/%s/git/ref/heads/%s" % (repo, branche)
    req = urllib.request.Request(url, headers=_entetes(token))
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())["object"]["sha"]


def _assurer_branche(repo, token, branche):
    """Crée la branche de sauvegarde à partir de main si elle n'existe pas."""
    try:
        _sha_branche(repo, token, branche)
        return True
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return False
    except Exception:
        return False
    try:
        sha = _sha_branche(repo, token, BRANCHE_MAIN)
        corps = {"ref": "refs/heads/" + branche, "sha": sha}
        req = urllib.request.Request(
            "https://api.github.com/repos/%s/git/refs" % repo,
            data=json.dumps(corps).encode(), method="POST",
            headers=_entetes(token))
        with urllib.request.urlopen(req, timeout=20) as r:
            r.read()
        return True
    except Exception:
        return False


def _tables_presentes(c):
    return [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")]


def exporter(db_path):
    """Retourne un dict JSON-sérialisable avec le contenu des tables élèves."""
    c = sqlite3.connect(db_path, timeout=20)
    c.row_factory = sqlite3.Row
    presentes = set(_tables_presentes(c))
    etat = {"version": 1, "date": time.strftime("%Y-%m-%dT%H:%M:%S"), "tables": {}}
    for table, _pk in TABLES:
        if table not in presentes:
            continue
        try:
            lignes = [dict(r) for r in c.execute("SELECT * FROM %s" % table)]
        except Exception:
            lignes = []
        etat["tables"][table] = lignes
    c.close()
    return etat


def empreinte(etat):
    """Empreinte rapide de l'état : sert à savoir s'il faut repousser."""
    return hash(json.dumps(
        {t: len(v) for t, v in etat["tables"].items()}, sort_keys=True))


def pousser(db_path, repo, token, message=None):
    """Envoie l'état vers GitHub. Retourne (ok, info)."""
    if not token:
        return False, "pas de jeton GitHub"
    etat = exporter(db_path)
    contenu = json.dumps(etat, ensure_ascii=False, separators=(",", ":"))
    try:
        contenu = chiffrer(contenu)
    except Exception as e:
        return False, "chiffrement %s" % type(e).__name__
    brut = base64.b64encode(contenu.encode("utf-8")).decode("ascii")
    url = _api(repo, token, FICHIER)
    if not _assurer_branche(repo, token, BRANCHE):
        return False, "branche de sauvegarde indisponible"
    sha = None
    try:
        req = urllib.request.Request(url + "?ref=" + BRANCHE)
        req.add_header("Authorization", "token %s" % token)
        req.add_header("User-Agent", "EcoleMax-Backup")
        with urllib.request.urlopen(req, timeout=15) as r:
            sha = json.loads(r.read().decode()).get("sha")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return False, "lecture HTTP %s" % e.code
    except Exception as e:
        return False, "lecture %s" % type(e).__name__
    corps = {
        "message": message or ("sauvegarde auto %s" % etat["date"]),
        "content": brut,
        "branch": BRANCHE,
    }
    if sha:
        corps["sha"] = sha
    try:
        req = urllib.request.Request(
            url, data=json.dumps(corps).encode(), method="PUT",
            headers=_entetes(token))
        with urllib.request.urlopen(req, timeout=25) as r:
            json.loads(r.read().decode())
        return True, "%d Ko (chiffre, branche %s)" % (len(contenu) // 1024, BRANCHE)
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode()[:200]
        except Exception:
            detail = ""
        return False, "PUT HTTP %s %s" % (e.code, detail)
    except Exception as e:
        return False, "PUT %s" % type(e).__name__


def _lire_github(repo, token):
    """Lit la dernière sauvegarde (chiffrée sur la branche de sauvegarde,
    ou ancien etat.json en clair sur main pour la compatibilité)."""
    if token:
        try:
            req = urllib.request.Request(_api(repo, token, FICHIER) + "?ref=" + BRANCHE)
            req.add_header("Authorization", "token %s" % token)
            req.add_header("User-Agent", "EcoleMax-Backup")
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode())
            texte = base64.b64decode(d["content"]).decode("utf-8")
            return json.loads(dechiffrer(texte))
        except Exception:
            pass
    try:
        url = "https://raw.githubusercontent.com/%s/%s/%s" % (repo, BRANCHE, FICHIER)
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "EcoleMax-Backup")
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(dechiffrer(r.read().decode("utf-8")))
    except Exception:
        pass
    # Ancienne sauvegarde en clair (avant migration) : lue une seule fois.
    try:
        if token:
            req = urllib.request.Request(_api(repo, token, FICHIER_LEGACY) + "?ref=" + BRANCHE_MAIN)
            req.add_header("Authorization", "token %s" % token)
            req.add_header("User-Agent", "EcoleMax-Backup")
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode())
            return json.loads(base64.b64decode(d["content"]).decode("utf-8"))
    except Exception:
        pass
    return None


def restaurer(db_path, repo, token=""):
    """Réinjecte dans la base les lignes absentes (élèves inscrits depuis)."""
    etat = _lire_github(repo, token)
    if not etat or "tables" not in etat:
        return {"ok": False, "raison": "aucune sauvegarde lisible"}
    c = sqlite3.connect(db_path, timeout=30)
    c.row_factory = sqlite3.Row
    presentes = set(_tables_presentes(c))
    rapport = {}
    for table, _pk in TABLES:
        lignes = (etat["tables"] or {}).get(table) or []
        if table not in presentes or not lignes:
            continue
        cols_db = [r[1] for r in c.execute("PRAGMA table_info(%s)" % table)]
        ajoutes = 0
        for ligne in lignes:
            if not isinstance(ligne, dict):
                continue
            if table == "users":
                if c.execute("SELECT 1 FROM users WHERE pseudo=?",
                             (ligne.get("pseudo"),)).fetchone():
                    continue
            elif table == "reglages":
                if c.execute("SELECT 1 FROM reglages WHERE cle=?",
                             (ligne.get("cle"),)).fetchone():
                    continue
            elif table == "usages":
                if c.execute("SELECT 1 FROM usages WHERE user_id=? AND date=?",
                             (ligne.get("user_id"), ligne.get("date"))).fetchone():
                    continue
            elif table == "favoris":
                if c.execute("SELECT 1 FROM favoris WHERE user_id=? AND type=? AND ref_id=?",
                             (ligne.get("user_id"), ligne.get("type"),
                              ligne.get("ref_id"))).fetchone():
                    continue
            else:
                pk = dict(TABLES).get(table)
                if pk and c.execute("SELECT 1 FROM %s WHERE %s=?" % (table, pk),
                                    (ligne.get(pk),)).fetchone():
                    continue
            champs = [k for k in ligne.keys() if k in cols_db]
            if not champs:
                continue
            try:
                c.execute(
                    "INSERT INTO %s (%s) VALUES (%s)" % (
                        table, ",".join(champs), ",".join("?" * len(champs))),
                    [ligne[k] for k in champs])
                ajoutes += 1
            except Exception:
                continue
        if ajoutes:
            rapport[table] = ajoutes
    c.commit()
    c.close()
    return {"ok": True, "ajoutes": rapport, "date_sauvegarde": etat.get("date")}


class Sauvegarde:
    """Boucle de fond : pousse l'état dès qu'il change (toutes les 2 min max)."""

    def __init__(self, db_path, repo, token_fn, intervalle=120):
        self.db_path = db_path
        self.repo = repo
        self.token_fn = token_fn
        self.intervalle = intervalle
        self.derniere = None
        self.dernier_ok = None
        self.derniere_erreur = None
        self.en_pause_until = 0.0
        self.actif = True

    def etat(self):
        return {
            "active": self.actif,
            "dernier_succes": self.dernier_ok,
            "derniere_erreur": self.derniere_erreur,
            "fichier": FICHIER,
            "repo": self.repo,
        }

    def cycle(self, force=False):
        try:
            etat = exporter(self.db_path)
        except Exception as e:
            self.derniere_erreur = "export: %s" % e
            return False
        marque = json.dumps(etat["tables"], sort_keys=True, ensure_ascii=False)
        empreinte = hash(marque)
        if not force and empreinte == self.derniere:
            return False
        if not force and time.time() < self.en_pause_until:
            return False
        ok, info = pousser(self.db_path, self.repo, self.token_fn())
        if ok:
            self.derniere = empreinte
            self.dernier_ok = time.strftime("%Y-%m-%d %H:%M:%S")
            self.derniere_erreur = None
        else:
            self.derniere_erreur = info
            # on évite de marteler l'API en cas de souci (jeton absent, quota…)
            self.en_pause_until = time.time() + 600
        return ok

    def pousser_maintenant(self):
        """Sauvegarde immédiate, non bloquante (appelée après une inscription
        ou une activation de paiement). Réduit la fenêtre de perte à quelques
        secondes au lieu des 2 minutes de la boucle de fond."""
        import threading
        if getattr(self, "_en_cours", False):
            return False
        self._en_cours = True

        def tache():
            try:
                self.cycle(force=True)
            except Exception as e:
                self.derniere_erreur = "immediat: %s" % e
            finally:
                self._en_cours = False

        threading.Thread(target=tache, daemon=True, name="sauvegarde-immediat").start()
        return True

    def demarrer(self):
        import threading

        def boucle():
            while self.actif:
                time.sleep(self.intervalle)
                try:
                    self.cycle()
                except Exception as e:
                    self.derniere_erreur = "boucle: %s" % e

        t = threading.Thread(target=boucle, daemon=True, name="sauvegarde")
        t.start()
        return t
