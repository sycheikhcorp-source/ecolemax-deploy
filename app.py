#!/usr/bin/env python3
"""ÉcoleMax — Serveur Flask + Gunicorn (production stable)"""
import os, json, re, base64, hashlib, gzip, datetime, secrets, sqlite3, urllib.request, urllib.error, urllib.parse, time, threading, hmac, random

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))
DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ecolemax.db"))
# ── Mot de passe administrateur VERROUILLÉ ───────────────────────────────────
# ⚠️  DÉCISION EXPLICITE DU PROPRIÉTAIRE (24/12/2026) — À NE PAS MODIFIER ⚠️
# Le propriétaire a demandé que « Suivi50-dQuJKVbC » soit le SEUL mot de passe
# administrateur valide, et qu'aucune autre session ne le remette à
# « ecolemax2026 ». Une session l'a pourtant remis à « ecolemax2026 » à
# 23:43 UTC : c'est une violation directe de sa consigne.
#
# Le mot de passe n'est PAS écrit en clair ici : seule son empreinte SHA-256
# est stockée (ADMIN_MDP_EMPREINTE), et la vérification se fait par empreinte.
#   • les variables d'environnement ADMIN_PASSWORD / ECOLEMAX_ADMIN_PASSWORD
#     sont IGNORÉES (elles avaient été remises à « ecolemax2026 » sur Render) ;
#   • le réglage en base reglages.ADMIN_MDP est IGNORÉ ;
#   • il n'existe AUCUN mot de passe de secours (« ecolemax2026 » ou autre) ;
#   • l'interface ne peut pas le changer (/api/admin/mot_de_passe → 403).
# Pour le changer légitimement : demander au propriétaire, puis remplacer
# l'empreinte ci-dessous par sha256(nouveau mot de passe).
ADMIN_MDP_EMPREINTE = "afc72da6c94280fb04fc3989b1d59a83a09295783707ffc53e6bde9bbab09c9d"
ADMIN_PASSWORD = "(verrouille)"               # compatibilité (ancien nom)


def _source_mot_de_passe_admin():
    """D'où vient le mot de passe admin actif (diagnostic, jamais la valeur)."""
    return "code:verrouille"


def _mot_de_passe_admin():
    """Aucun mot de passe en clair n'est exposé : seul l'empreinte compte."""
    return ""


def _admin_env_ignores():
    """Variables d'environnement de mot de passe présentes mais IGNORÉES
    (preuve, dans /health, que personne ne peut rouvrir le dashboard par env)."""
    noms = []
    for n in ("ADMIN_PASSWORD", "ECOLEMAX_ADMIN_PASSWORD", "ADMIN_MDP_SECOURS"):
        if (os.environ.get(n) or "").strip():
            noms.append(n)
    return noms


# ── Authentification administrateur ───────────────────────────────────────────
_ADMIN_ECHECS = {}
_ADMIN_ECHECS_LOCK = threading.Lock()
_ADMIN_MAX_ECHECS = 20          # par IP
_ADMIN_FENETRE_S = 600          # sur 10 minutes


def _admin_ip():
    try:
        xf = (request.headers.get("X-Forwarded-For", "") or "").split(",")[0].strip()
        return xf or (request.remote_addr or "?")
    except Exception:
        return "?"


def _admin_trop_d_essais(ip):
    import time as _t
    a = _t.time()
    with _ADMIN_ECHECS_LOCK:
        lst = [t for t in _ADMIN_ECHECS.get(ip, []) if a - t < _ADMIN_FENETRE_S]
        _ADMIN_ECHECS[ip] = lst
        return len(lst) >= _ADMIN_MAX_ECHECS


def _admin_noter_echec(ip):
    import time as _t
    with _ADMIN_ECHECS_LOCK:
        _ADMIN_ECHECS.setdefault(ip, []).append(_t.time())
        if len(_ADMIN_ECHECS) > 400:
            for k in list(_ADMIN_ECHECS)[:200]:
                _ADMIN_ECHECS.pop(k, None)


def admin_mdp_ok(valeur):
    """Vrai UNIQUEMENT pour le mot de passe dont l'empreinte est ci-dessus."""
    v = (valeur or "").strip()
    if not v:
        return False
    ip = _admin_ip()
    if _admin_trop_d_essais(ip):
        return False
    empreinte = hashlib.sha256(v.encode("utf-8")).hexdigest()
    ok = hmac.compare_digest(empreinte, ADMIN_MDP_EMPREINTE)
    if not ok:
        _admin_noter_echec(ip)
    return ok


# === Twilio SMS ===
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
SMS_PROVIDER = os.environ.get("SMS_PROVIDER", "twilio")

# === Render API ===
RENDER_API_KEY = os.environ.get("RENDER_API_KEY", "")
RENDER_SERVICE_URL = os.environ.get("RENDER_SERVICE_URL", "")

# === Email (SendGrid) ===
SENDGRID_API_KEY = os.environ.get("SENDGRID_API_KEY", "")
SENDGRID_FROM = os.environ.get("SENDGRID_FROM", "sycheikhcorp@gmail.com")
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")
JWT_SECRET = os.environ.get("JWT_SECRET", "ecolemax-jwt-secret-v1-2026-change")
POLLINATIONS_URL = "https://text.pollinations.ai/openai"
OVH_AI_URL = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions"
OVH_AI_MODEL = os.environ.get("OVH_AI_MODEL", "gpt-oss-120b")
OVH_AI_FALLBACK = os.environ.get("OVH_AI_FALLBACK", "Meta-Llama-3_3-70B-Instruct")
# Modele capable de LIRE une image (photo d'exercice envoyee par l'eleve)
OVH_AI_VISION_MODEL = os.environ.get("OVH_AI_VISION_MODEL", "Qwen2.5-VL-72B-Instruct")
GROQ_VISION_MODEL = os.environ.get("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
OVH_AI_MAX_TOKENS = 1200
OVH_AI_TIMEOUT = 12
_POLLINATIONS_MIN_INTERVAL = 2
# === GitHub Models : fournisseur GRATUIT supplémentaire ===
# Le jeton GitHub (GITHUB_TOKEN) déjà présent sur Render ouvre l'inférence
# GitHub Models (https://models.github.ai) : palier gratuit généreux, aucun
# compte supplémentaire à créer. Surchargeable via GITHUB_MODELS_TOKEN.
GH_MODELS_URL = "https://models.github.ai/inference/chat/completions"
GH_MODELS_MODELES = [m.strip() for m in os.environ.get(
    "GH_MODELS_MODELES",
    "gpt-4o-mini,meta-llama-3.3-70b-instruct,mistral-small-2503,gpt-4.1-mini"
).split(",") if m.strip()]
_GH_COOLDOWN = {}          # modele -> date de fin de refroidissement
_GH_KO_UNTIL = 0.0         # jeton refusé (401/403) → on arrête d'insister
_GH_COOLDOWN_S = 120
_GH_STATS = {"ok": 0, "429": 0, "err": 0}
_ai_sem = threading.BoundedSemaphore(12)  # max 5 appels IA simultanés (évite la saturation du fournisseur)


# ─── Fournisseurs IA : disjoncteur + repli intelligent (latence minimale) ───
_SYS_IA_BASE = (
    "Tu es le professeur d'ÉcoleMax. Ton objectif : des réponses EXACTES et claires. "
    "Règles absolues : "
    "1) Tu commences par la réponse directe, en une phrase. "
    "2) Tu expliques ensuite en 3 à 8 lignes, avec les mots justes (dates, formules, définitions, "
    "orthographe exactes : vérifie chaque terme avant de l'écrire). "
    "3) Tu termines par un exemple concret, un calcul détaillé ou un moyen mnémotechnique. "
    "4) Tu adaptes le vocabulaire et la difficulté au niveau indiqué. "
    "5) Si un fait est incertain ou ne relève pas de tes connaissances, dis-le franchement : "
    "n'invente jamais une date, un nom ou un chiffre. "
    "6) Pas de formule de politesse ni de bavardage : va droit au but. "
    "7) Pour un calcul, détaille les étapes puis donne le résultat en gras. "
    "8) Tu maîtrises TOUTES les matières scolaires du CM1 à l'Université : mathématiques, "
    "français, anglais, arabe, espagnol, allemand, philosophie, histoire, géographie, SVT, "
    "physique-chimie, technologie, économie, informatique, éducation civique et morale, "
    "sciences de l'éducation, méthodologie. Quelle que soit la matière demandée, tu réponds "
    "avec le programme officiel du niveau de l'élève (Sénégal / Afrique de l'Ouest)."
)


def _sys_ia(niveau=None, matiere=None):
    """Prompt système daté et contextualisé — calculé à chaque appel.

    Sans date explicite, les modèles inventaient une année (ils répondaient
    « 15 mars 2023 »). La date suit l'horloge du serveur (heure de Dakar, UTC).
    """
    try:
        d = datetime.datetime.now(datetime.timezone.utc)
    except Exception:
        d = datetime.datetime.utcnow()
    jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
            "août", "septembre", "octobre", "novembre", "décembre"]
    date_fr = "%s %d %s %d" % (jours[d.weekday()], d.day, mois[d.month - 1], d.year)
    ctx = ""
    if niveau:
        ctx += " Niveau de l'élève : %s." % str(niveau)[:30]
    if matiere:
        ctx += " Matière : %s." % str(matiere)[:40]
    return (_SYS_IA_BASE + ctx +
            " Nous sommes le " + date_fr + " (heure de Dakar). "
            "Cette date est la seule valable : ne dis jamais une autre année. "
            "Si on te demande la date, réponds exactement celle-ci.")


_SYS_IA = _SYS_IA_BASE  # conservé pour compatibilité


# ─── Fournisseurs IA à clé (optionnels, via variables d'environnement Render) ───
# ─── Clés persistantes : fichiers secrets Render (/etc/secrets) ───
# Un fichier « cles.env » déposé dans Render → Environment → Secret Files
# survit à TOUS les déploiements (contrairement à la base SQLite).
def _charger_cles_persistantes():
    import glob
    import glob as _glob
    chemins = sorted(_glob.glob("/etc/secrets/*")) + [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "cles.env")]
    charges = 0
    for chemin in chemins:
        try:
            if not os.path.exists(chemin):
                continue
            with open(chemin, "r", encoding="utf-8") as f:
                for ligne in f:
                    ligne = ligne.strip()
                    if not ligne or ligne.startswith("#") or "=" not in ligne:
                        continue
                    cle, valeur = ligne.split("=", 1)
                    cle = cle.strip().upper()
                    valeur = valeur.strip().strip('"').strip("'")
                    # Uniquement de vraies variables (A-Z, 0-9, _) : sinon on
                    # avalait des bouts de code Python des fichiers secrets
                    # (em_boot.py, em_sauvegarde.py...) comme des variables d'env.
                    if not re.match(r"^[A-Z][A-Z0-9_]{2,40}$", cle):
                        continue
                    if cle and valeur and not os.environ.get(cle):
                        os.environ[cle] = valeur
                        charges += 1
        except Exception as e:
            print("[cles] %s : %s" % (chemin, e))
    if charges:
        print("[cles] %d clé(s) chargée(s) depuis un fichier secret persistant" % charges)
    return charges


_charger_cles_persistantes()

UA_NAVIGATEUR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OVH_AI_TOKEN = os.environ.get("OVH_AI_TOKEN", "").strip()

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


_GEMINI_MODELES_OK = []   # modèles validés une fois pour toutes (évite les 404 à répétition)
_GEMINI_COOLDOWN = {}   # modele -> date de fin de refroidissement (quota 429)
_GEMINI_COOLDOWN_S = 60
_GEMINI_DECOUVERTE = {"t": 0.0, "modeles": []}
_GEMINI_DECOUVERTE_TTL = 6 * 3600   # on redemande la liste 2 fois par jour
# Meilleur modèle vérifié par une question piège (voir _gemini_probe)
_GEMINI_MEILLEUR = {"t": 0.0, "nom": "", "essais": {}}


def _gemini_score(nom):
    """Note un modèle Gemini : version la plus récente, puis pro > flash > autre,
    puis version stable (pas « preview »), puis non « lite »."""
    n = (nom or "").lower()
    version = (0, 0)
    m = re.search(r"(\d+)(?:\.(\d+))?", n)
    if m:
        version = (int(m.group(1)), int(m.group(2) or 0))
    famille = 2 if "pro" in n else (1 if "flash" in n else 0)
    stable = 0 if ("preview" in n or "experimental" in n or "-exp" in n) else 1
    lite = 0 if "lite" in n else 1
    return (version, famille, stable, lite)


def _gemini_decouvrir(timeout=8):
    """Liste les modèles Gemini réellement disponibles pour cette clé (cache 6 h).

    Google renomme/supprime ses modèles régulièrement : « gemini-2.0-flash »
    a par exemple été retiré (404 « no longer available »). En lisant la liste
    officielle, l'application s'adapte toute seule sans redéploiement.
    """
    cle = cle_api("GEMINI_API_KEY")
    if not cle:
        return []
    maintenant = time.time()
    if _GEMINI_DECOUVERTE["modeles"] and \
            (maintenant - _GEMINI_DECOUVERTE["t"]) < _GEMINI_DECOUVERTE_TTL:
        return list(_GEMINI_DECOUVERTE["modeles"])
    try:
        url = ("https://generativelanguage.googleapis.com/v1beta/models"
               "?key=%s&pageSize=200" % cle)
        req = urllib.request.Request(url)
        req.add_header("User-Agent", UA_NAVIGATEUR)
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            d = json.loads(resp.read().decode())
        noms = []
        for m in (d.get("models") or []):
            nom = (m.get("name") or "").replace("models/", "").strip()
            methodes = m.get("supportedGenerationMethods") or []
            if not nom or "generateContent" not in methodes:
                continue
            if any(x in nom.lower() for x in ("embed", "-tts", "image", "audio",
                                              "live", "veo", "imagen", "aqa")):
                continue
            # On ne garde que la famille « gemini-… » : les modèles gemma et les
            # brouillons « antigravity-preview » n'ont ni la qualité ni la stabilité
            # attendues pour un professeur scolaire.
            if not nom.lower().startswith("gemini"):
                continue
            noms.append(nom)
        noms.sort(key=_gemini_score, reverse=True)
        if noms:
            _GEMINI_DECOUVERTE["modeles"] = noms
            _GEMINI_DECOUVERTE["t"] = maintenant
            # Nouvelle liste → on oublie l'ancien modèle « validé », sinon le premier
            # modèle qui a répondu un jour (souvent un « flash-lite ») reste collé
            # pour toujours alors qu'un modèle bien meilleur est disponible.
            _GEMINI_MODELES_OK.clear()
            _GEMINI_MEILLEUR["t"] = 0.0
        return noms
    except Exception:
        return []


def _gemini_modeles():
    """Modèles à essayer : meilleur vérifié, puis ceux validés, puis la liste
    officielle (triée par qualité), puis les noms connus."""
    tries = []
    if _GEMINI_MEILLEUR["nom"] and (time.time() - _GEMINI_MEILLEUR["t"]) < 3 * 3600:
        tries.append(_GEMINI_MEILLEUR["nom"])
    if GEMINI_MODEL:
        tries.append(GEMINI_MODEL)
    tries.extend(_gemini_decouvrir())
    for m in ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash",
              "gemini-2.5-flash-lite", "gemini-flash-latest", "gemini-2.0-flash"):
        if m not in tries:
            tries.append(m)
    ordre = _GEMINI_MODELES_OK + [m for m in tries if m not in _GEMINI_MODELES_OK]
    maintenant = time.time()
    dispo = [m for m in ordre if _GEMINI_COOLDOWN.get(m, 0.0) <= maintenant]
    return dispo if dispo else ordre[:3]


def _gemini_essai(modele, question="Combien font 17 × 23 ? Réponds uniquement par le nombre.",
                  timeout=12):
    """Envoie une question piège à un modèle précis. Retourne (ok, réponse, erreur)."""
    cle = cle_api("GEMINI_API_KEY")
    if not cle:
        return False, "", "sans clé"
    url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
           % (modele, cle))
    payload = {"contents": [{"role": "user", "parts": [{"text": question}]}],
               "generationConfig": {"maxOutputTokens": 60, "temperature": 0.0}}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            d = json.loads(resp.read().decode())
        parts = ((d.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        txt = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        return (bool(txt), txt, "%d ms" % int((time.time() - t0) * 1000))
    except urllib.error.HTTPError as e:
        return False, "", "HTTP %d" % e.code
    except Exception as e:
        return False, "", str(e)[:80]


def _gemini_probe(force=False):
    """Détermine le meilleur modèle Gemini réellement utilisable.

    Les modèles « flash-lite » sont rapides mais moins précis ; les nouveaux
    modèles (gemini-4-…, pro…) sont bien meilleurs quand la clé y a accès.
    On teste les 4 premiers candidats avec une question dont la réponse est
    connue (17 × 23 = 391) : on retient le premier qui répond JUSTE et vite.
    """
    cle = cle_api("GEMINI_API_KEY")
    if not cle:
        return ""
    maintenant = time.time()
    if not force and _GEMINI_MEILLEUR["nom"] and \
            (maintenant - _GEMINI_MEILLEUR["t"]) < 3 * 3600:
        return _GEMINI_MEILLEUR["nom"]
    candidats = []
    for m in _gemini_modeles():
        if m and m not in candidats:
            candidats.append(m)
        if len(candidats) >= 4:
            break
    essais = {}
    for modele in candidats:
        ok, txt, info = _gemini_essai(modele)
        juste = ok and "391" in (txt or "").replace(" ", "")
        essais[modele] = {"ok": ok, "juste": juste, "info": info[::1][:60]}
        if juste:
            _GEMINI_MEILLEUR.update({"t": maintenant, "nom": modele, "essais": essais})
            if modele not in _GEMINI_MODELES_OK:
                _GEMINI_MODELES_OK.insert(0, modele)
            print("[ia] meilleur modele Gemini : %s (%s)" % (modele, info), flush=True)
            return modele
    # Aucun candidat n'a répondu juste : on garde le premier qui a répondu
    for modele, e in essais.items():
        if e["ok"]:
            _GEMINI_MEILLEUR.update({"t": maintenant, "nom": modele, "essais": essais})
            return modele
    _GEMINI_MEILLEUR.update({"t": maintenant, "nom": "", "essais": essais})
    return ""


def _ia_optimiseur():
    """Tâche de fond : rafraîchit la liste des modèles et choisit le meilleur."""
    try:
        time.sleep(20)   # laisse le serveur démarrer
    except Exception:
        pass
    while True:
        try:
            _gemini_decouvrir()
            _gemini_probe(force=True)
        except Exception as e:
            print("[ia] optimiseur : %s" % e, flush=True)
        try:
            time.sleep(3 * 3600)
        except Exception:
            time.sleep(3600)


def _gemini_call(prompt, max_tokens=700, temperature=0.4, system=None, timeout=25):
    """Google Gemini (clé gratuite AI Studio) — bascule automatique de modèle."""
    if not cle_api("GEMINI_API_KEY"):
        return False, "", "Gemini"
    payload = {
        "system_instruction": {"parts": [{"text": system or _sys_ia()}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
    }
    dernier = ""
    for modele in _gemini_modeles():
        url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
               % (modele, cle_api("GEMINI_API_KEY")))
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                d = json.loads(resp.read().decode())
            txt = d["candidates"][0]["content"]["parts"][0]["text"].strip()
            if txt:
                _GEMINI_COOLDOWN.pop(modele, None)
                if modele not in _GEMINI_MODELES_OK:
                    _GEMINI_MODELES_OK.insert(0, modele)
                return True, txt, "Gemini/" + modele
        except urllib.error.HTTPError as e:
            code = e.code
            dernier = "Gemini-%d" % code
            if code == 429:             # quota du modèle atteint → refroidir
                _GEMINI_COOLDOWN[modele] = time.time() + _GEMINI_COOLDOWN_S
                continue
            if code in (400, 404):      # modèle inconnu ou non supporté → suivant
                continue
            if code in (401, 403):      # clé invalide → inutile d'insister
                return False, "", dernier
            continue
        except Exception:
            continue
    return False, "", dernier or "Gemini"


def _groq_call(prompt, max_tokens=700, temperature=0.4, system=None, timeout=25):
    if not cle_api("GROQ_API_KEY"):
        return False, "", "Groq"
    payload = {"model": GROQ_MODEL,
               "messages": [{"role": "system", "content": system or _sys_ia()},
                            {"role": "user", "content": prompt}],
               "max_tokens": max_tokens, "temperature": temperature}
    try:
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                                     data=json.dumps(payload).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + cle_api("GROQ_API_KEY"))
        req.add_header("User-Agent", UA_NAVIGATEUR)
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            d = json.loads(resp.read().decode())
            txt = d["choices"][0]["message"]["content"].strip()
            if txt:
                return True, txt, "Groq/" + GROQ_MODEL
    except Exception:
        pass
    return False, "", "Groq"


def _openai_call(prompt, max_tokens=700, temperature=0.4, system=None, timeout=25):
    if not cle_api("OPENAI_API_KEY"):
        return False, "", "OpenAI"
    payload = {"model": OPENAI_MODEL,
               "messages": [{"role": "system", "content": system or _sys_ia()},
                            {"role": "user", "content": prompt}],
               "max_tokens": max_tokens, "temperature": temperature}
    try:
        req = urllib.request.Request("https://api.openai.com/v1/chat/completions",
                                     data=json.dumps(payload).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + cle_api("OPENAI_API_KEY"))
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            d = json.loads(resp.read().decode())
            txt = d["choices"][0]["message"]["content"].strip()
            if txt:
                return True, txt, "OpenAI/" + OPENAI_MODEL
    except Exception:
        pass
    return False, "", "OpenAI"


def fournisseurs_ia():
    """Liste ordonnée des fournisseurs disponibles (les clés d'abord)."""
    liste = []
    if cle_api("GEMINI_API_KEY"):
        liste.append(("gemini", _gemini_call))
    if cle_api("GROQ_API_KEY"):
        liste.append(("groq", _groq_call))
    if cle_api("OPENAI_API_KEY"):
        liste.append(("openai", _openai_call))
    if _github_models_dispo():
        liste.append(("github_models", _github_models_call))
    liste.append(("ovh", None))
    liste.append(("pollinations", None))
    return liste

_OVH_COOLDOWN_UNTIL = 0.0      # disjoncteur : plus d'appel OVH avant cette date
_OVH_COOLDOWN_SECS = 45.0      # durée d'un refroidissement après un 429
_OVH_STATS = {"ok": 0, "429": 0, "err": 0}
_ia_lock = threading.Lock()
_poll_sem = threading.BoundedSemaphore(8)


def ovh_dispo():
    return time.time() >= _OVH_COOLDOWN_UNTIL


def ovh_refroidir(secondes=None):
    global _OVH_COOLDOWN_UNTIL
    with _ia_lock:
        _OVH_COOLDOWN_UNTIL = time.time() + (secondes or _OVH_COOLDOWN_SECS)


def _ovh_call(model, prompt, max_tokens=700, temperature=0.4, timeout=None, system=None):
    """Un appel OVH. Retourne (ok, texte, modele, code_erreur)."""
    timeout = timeout or OVH_AI_TIMEOUT
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system or _sys_ia()},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    data = json.dumps(payload).encode()
    with _ai_sem:
        try:
            req = urllib.request.Request(OVH_AI_URL, data=data, method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode())
                txt = result["choices"][0]["message"]["content"].strip()
                if txt:
                    _OVH_STATS["ok"] += 1
                    return True, txt, model, 200
        except Exception as e:
            code = getattr(e, "code", 0)
            if code == 429:
                _OVH_STATS["429"] += 1
                ovh_refroidir()
            else:
                _OVH_STATS["err"] += 1
            return False, "", model, code
    return False, "", model, 0


_POLL_MODELES = ["openai-fast", "openai", "qwen-fast"]
_POLL_GET_MODELES = ["openai-fast", "openai"]
_POLL_COOLDOWN_UNTIL = 0.0      # quota gratuit atteint (402) → on laisse reposer
_POLL_COOLDOWN_S = 600
_POLL_STATS = {"ok": 0, "402": 0, "err": 0}
_TOURNANT_POLL = [0]


def pollinations_dispo():
    return time.time() >= _POLL_COOLDOWN_UNTIL


def pollinations_refroidir(secondes=None):
    global _POLL_COOLDOWN_UNTIL
    _POLL_COOLDOWN_UNTIL = time.time() + (secondes or _POLL_COOLDOWN_S)


def _pollinations_get(prompt, timeout=18, system=None):
    """Pollinations en GET simple (renvoie du texte brut).

    Depuis fin 2026 l'endpoint POST /openai exige une clé et le palier
    anonyme est plafonné (100 réponses/jour par réseau) ; le GET reste ouvert
    et sert de dernier recours quand les autres fournisseurs sont saturés.
    """
    texte = prompt if not system else (system + "\n\n" + prompt)
    texte = texte[:1800]
    q = urllib.parse.quote(texte, safe="")
    for modele in _POLL_GET_MODELES:
        url = ("https://text.pollinations.ai/%s?model=%s&referrer=ecolemax.onrender.com"
               % (q, urllib.parse.quote(modele)))
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", UA_NAVIGATEUR)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                brut = resp.read().decode("utf-8", "replace").strip()
            if brut and len(brut) > 8 and "Free limit reached" not in brut \
                    and not brut.startswith("{"):
                _POLL_STATS["ok"] += 1
                return True, brut, "Pollinations/" + modele
            if "Free limit reached" in brut:
                _POLL_STATS["402"] += 1
                pollinations_refroidir()
                return False, "", "Pollinations-402"
        except urllib.error.HTTPError as e:
            if e.code in (402, 429):
                _POLL_STATS["402"] += 1
                pollinations_refroidir()
                return False, "", "Pollinations-%d" % e.code
            continue
        except Exception:
            _POLL_STATS["err"] += 1
            continue
    return False, "", "Pollinations"


def _pollinations_raw(prompt, max_tokens=600, timeout=18, system=None):
    """Pollinations (gratuit, sans clé). Essaie plusieurs modèles connus."""
    if not pollinations_dispo():
        return False, "", "Pollinations-402"
    for modele in _POLL_MODELES:
        payload = {
            "model": modele,
            "messages": [
                {"role": "system", "content": system or _sys_ia()},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.3,
            "seed": int(time.time()) % 99991,
        }
        data = json.dumps(payload).encode()
        with _poll_sem:
            try:
                req = urllib.request.Request(POLLINATIONS_URL, data=data, method="POST")
                req.add_header("Content-Type", "application/json")
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    d = json.loads(resp.read().decode())
                    txt = d["choices"][0]["message"]["content"].strip()
                    if txt:
                        _POLL_STATS["ok"] += 1
                        return True, txt, "Pollinations/" + modele
            except urllib.error.HTTPError as e:
                if e.code in (402, 429):
                    _POLL_STATS["402"] += 1
                    pollinations_refroidir()
                    # Le POST est fermé → on tente le GET simple une fois.
                    ok, txt, src = _pollinations_get(prompt, timeout, system)
                    return ok, txt, src
                continue
            except Exception:
                _POLL_STATS["err"] += 1
                continue
    return False, "", "Pollinations"


def _github_models_dispo():
    return bool(cle_api("GITHUB_MODELS_TOKEN") or cle_api("GITHUB_TOKEN")) \
        and time.time() >= _GH_KO_UNTIL


def _github_models_call(prompt, max_tokens=700, temperature=0.4, timeout=25, system=None):
    """GitHub Models (palier gratuit, jeton GitHub déjà configuré sur Render)."""
    global _GH_KO_UNTIL
    jeton = cle_api("GITHUB_MODELS_TOKEN") or cle_api("GITHUB_TOKEN")
    if not jeton or time.time() < _GH_KO_UNTIL:
        return False, "", "GitHubModels"
    maintenant = time.time()
    modeles = [m for m in GH_MODELS_MODELES if _GH_COOLDOWN.get(m, 0.0) <= maintenant]
    if not modeles:
        return False, "", "GitHubModels-429"
    for modele in modeles:
        payload = {
            "model": modele,
            "messages": [
                {"role": "system", "content": system or _sys_ia()},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        try:
            req = urllib.request.Request(GH_MODELS_URL, data=json.dumps(payload).encode(),
                                         method="POST")
            req.add_header("Content-Type", "application/json")
            req.add_header("Authorization", "Bearer " + jeton)
            req.add_header("Accept", "application/vnd.github+json")
            req.add_header("User-Agent", UA_NAVIGATEUR)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                brut = resp.read().decode("utf-8", "replace")
            try:
                d = json.loads(brut)
            except Exception:
                # Réponse HTML/texte (jeton sans le droit « models ») → on arrête
                # d'insister 10 minutes, sans pénaliser les élèves.
                _GH_KO_UNTIL = time.time() + 600
                _GH_STATS["err"] += 1
                return False, "", "GitHubModels-reponse-invalide"
            txt = (d.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
            if txt:
                _GH_COOLDOWN.pop(modele, None)
                _GH_STATS["ok"] += 1
                return True, txt, "GitHubModels/" + modele
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                # Jeton sans le droit « models » → on n'insiste plus (10 min).
                _GH_KO_UNTIL = time.time() + 600
                _GH_STATS["err"] += 1
                return False, "", "GitHubModels-%d" % e.code
            if e.code in (429, 402):
                _GH_COOLDOWN[modele] = time.time() + _GH_COOLDOWN_S
                _GH_STATS["429"] += 1
                continue
            if e.code in (400, 404):
                _GH_COOLDOWN[modele] = time.time() + _GH_COOLDOWN_S
                continue
            _GH_STATS["err"] += 1
            continue
        except Exception:
            _GH_STATS["err"] += 1
            continue
    return False, "", "GitHubModels"


# ─────────────────────────────────────────────────────────────────────────────
# FILE D'ATTENTE IA + RÉESSAI AUTOMATIQUE
#
# Pourquoi : sur une petite machine (0,1 vCPU / 512 Mo), six corrections IA
# simultanées saturent les fils de Gunicorn ET déclenchent la limite du
# fournisseur ; le proxy coupe la requête au bout de ~28 s → l'élève voit 502.
#
# Solution :
#   • on limite le nombre d'appels IA réellement en vol (IA_MAX_CONCURRENT) ;
#   • les requêtes en trop attendent leur tour dans une file (IA_ATTENTE_MAX) ;
#   • chaque appel est réessayé (IA_ESSAIS) tant que le budget le permet ;
#   • si le budget est dépassé on répond « occupé » en HTTP 200 + Retry-After,
#     au lieu de laisser la requête expirer en 502 côté proxy.
# ─────────────────────────────────────────────────────────────────────────────
IA_MAX_CONCURRENT = max(1, int(os.environ.get("IA_MAX_CONCURRENT", "3")))
IA_BUDGET = max(5.0, float(os.environ.get("IA_BUDGET", "45")))        # s / requête
IA_ATTENTE_MAX = max(1.0, float(os.environ.get("IA_ATTENTE_MAX", "10")))
IA_ESSAIS = max(1, int(os.environ.get("IA_ESSAIS", "2")))

_IA_SEM = threading.BoundedSemaphore(IA_MAX_CONCURRENT)
_IA_ETAT = {"en_file": 0, "en_cours": 0, "servis": 0, "occupes": 0, "max_en_cours": 0}
_IA_ETAT_LOCK = threading.Lock()


def ia_etat():
    """Statistiques de la file d'attente IA (exposées dans /health)."""
    with _IA_ETAT_LOCK:
        d = dict(_IA_ETAT)
    d["max_concurrent"] = IA_MAX_CONCURRENT
    d["budget_s"] = IA_BUDGET
    d["attente_max_s"] = IA_ATTENTE_MAX
    d["essais"] = IA_ESSAIS
    return d


def _ia_prendre(max_attente):
    """Réserve un créneau IA. Retourne (ok, secondes attendues)."""
    debut = time.time()
    with _IA_ETAT_LOCK:
        _IA_ETAT["en_file"] += 1
    ok = _IA_SEM.acquire(timeout=max_attente)
    with _IA_ETAT_LOCK:
        _IA_ETAT["en_file"] = max(0, _IA_ETAT["en_file"] - 1)
        if ok:
            _IA_ETAT["en_cours"] += 1
            if _IA_ETAT["en_cours"] > _IA_ETAT["max_en_cours"]:
                _IA_ETAT["max_en_cours"] = _IA_ETAT["en_cours"]
        else:
            _IA_ETAT["occupes"] += 1
    return ok, time.time() - debut


def _ia_rendre(succes=True):
    """Libère le créneau IA."""
    with _IA_ETAT_LOCK:
        _IA_ETAT["en_cours"] = max(0, _IA_ETAT["en_cours"] - 1)
        if succes:
            _IA_ETAT["servis"] += 1
    try:
        _IA_SEM.release()
    except ValueError:
        pass


def ai_smart(prompt, max_tokens=700, temperature=0.4, timeout=None, system=None):
    """Chaîne de fournisseurs passée par la file d'attente + réessai.

    Retourne (ok, texte, source). source == "occupe" signifie : la file est
    pleine, il faut réessayer dans quelques secondes (pas une erreur).
    """
    debut = time.time()
    ok_file, _attente = _ia_prendre(IA_ATTENTE_MAX)
    if not ok_file:
        return False, "", "occupe"
    try:
        reste = IA_BUDGET - (time.time() - debut)
        if reste < 2.5:
            return False, "", "occupe"
        delai = min(timeout or 30.0, max(3.0, reste))
        dernier = "timeout"
        for essai in range(IA_ESSAIS):
            try:
                ok, txt, src = _ai_smart_interne(prompt, max_tokens, temperature, delai, system)
            except Exception:
                ok, txt, src = False, "", "exception"
            if ok:
                return True, txt, src
            dernier = src or dernier
            if essai + 1 < IA_ESSAIS and (IA_BUDGET - (time.time() - debut)) > 5.0:
                time.sleep(1.0)
                continue
            break
        return False, "", dernier
    finally:
        _ia_rendre()


def _course_fournisseurs(candidats, timeout):
    """Course entre plusieurs fournisseurs : le premier qui répond gagne.

    Avant, les fournisseurs étaient essayés l'un après l'autre : un fournisseur
    lent faisait attendre l'élève jusqu'à 40 s. Désormais ils partent en
    parallèle et la réponse la plus rapide est servie (latence divisée par 2 à 4).
    """
    dernier = "timeout"
    candidats = [c for c in candidats if c]
    if not candidats:
        return False, "", dernier
    if len(candidats) == 1:
        try:
            return candidats[0]()
        except Exception:
            return False, "", "exception"
    from concurrent.futures import ThreadPoolExecutor, FIRST_COMPLETED, wait
    executeur = ThreadPoolExecutor(max_workers=min(4, len(candidats)))
    futurs = [executeur.submit(c) for c in candidats]
    limite = time.time() + max(3.0, timeout)
    try:
        while futurs:
            reste = limite - time.time()
            if reste <= 0:
                break
            faits, _ = wait(futurs, timeout=reste, return_when=FIRST_COMPLETED)
            for f in faits:
                futurs.remove(f)
                try:
                    r = f.result()
                except Exception:
                    continue
                if r and r[0] and r[1]:
                    return True, r[1], r[2]
                if r and len(r) > 2 and r[2]:
                    dernier = r[2]
    finally:
        try:
            executeur.shutdown(wait=False)
        except Exception:
            pass
    return False, "", dernier


def _ai_smart_interne(prompt, max_tokens=700, temperature=0.4, timeout=None, system=None):
    """Tous les fournisseurs disponibles en parallèle (rapide + résilient)."""
    timeout = timeout or OVH_AI_TIMEOUT
    plafond = min(max_tokens, 700)
    candidats = []
    # 1) fournisseurs à clé : rapides et fiables quand une clé est configurée
    if cle_api("GEMINI_API_KEY"):
        candidats.append(lambda: _gemini_call(prompt, max_tokens, temperature, system, timeout))
    if cle_api("GROQ_API_KEY"):
        candidats.append(lambda: _groq_call(prompt, max_tokens, temperature, system, timeout))
    if cle_api("OPENAI_API_KEY"):
        candidats.append(lambda: _openai_call(prompt, max_tokens, temperature, system, timeout))
    # 1 bis) GitHub Models : gratuit avec le jeton GitHub déjà présent sur Render
    if _github_models_dispo():
        candidats.append(lambda: _github_models_call(prompt, max_tokens, temperature, timeout, system))
    # 2) OVH AI (gratuit, sans clé) et Pollinations : toujours disponibles
    if ovh_dispo():
        def _ovh_principal():
            ok, txt, model, _code = _ovh_call(OVH_AI_MODEL, prompt, max_tokens,
                                              temperature, timeout, system)
            return ok, txt, model
        def _ovh_secours():
            ok, txt, model, _code = _ovh_call(OVH_AI_FALLBACK, prompt, max_tokens,
                                              temperature, timeout, system)
            return ok, txt, model
        candidats.append(_ovh_principal)
        candidats.append(_ovh_secours)
    if pollinations_dispo():
        candidats.append(lambda: _pollinations_raw(prompt, plafond, min(22, max(8, int(timeout))), system))
    ok, txt, src = _course_fournisseurs(candidats, timeout)
    if ok:
        return True, txt, src
    return False, "", src or "timeout"


# compatibilité avec les appels existants
def ai_race(prompt, max_tokens=700, temperature=0.4, timeout=None, system=None, **kw):
    return ai_smart(prompt, max_tokens, temperature, timeout, system)


# ─── Suivi du canal (site / application) ───
def detecter_canal():
    """Détermine d'où vient l'inscription : 'app' ou 'site'."""
    h = request.headers.get("X-Client", "").strip().lower()
    if h in ("app", "application", "android"):
        return "app"
    if h in ("site", "web"):
        return "site"
    ua = (request.headers.get("User-Agent", "") or "").lower()
    if "ecolemax" in ua or "wv" in ua or "; wv)" in ua:
        return "app"
    return "site"


def ensure_user_columns():
    """Ajoute les colonnes de suivi du canal (idempotent)."""
    try:
        c = db()
        cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        for col, decl in (("canal", "TEXT DEFAULT 'site'"),
                          ("dernier_canal", "TEXT"),
                          ("appareil", "TEXT"),
                          ("derniere_activite", "TEXT")):
            if col not in cols:
                c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, decl))
                print("✅ users.%s ajouté" % col)
        c.commit()
        c.close()
    except Exception as e:
        print("ensure_user_columns:", e)

# ─── Cache IA (réponses identiques instantanées) ───
import hashlib as _hashlib
import local_engine
_AI_MEM = {}
_AI_MEM_MAX = 3000
_AI_TTL = 7 * 24 * 3600


def _norm_cle_cache(texte):
    """Normalise une question : deux formulations très proches
    (« Combien font 2 + 2 ? » / « combien font 2+2 ») partagent le cache."""
    t = (texte or "").lower()
    for a, b in (("à", "a"), ("â", "a"), ("ä", "a"), ("é", "e"), ("è", "e"), ("ê", "e"),
                 ("ë", "e"), ("î", "i"), ("ï", "i"), ("ô", "o"), ("ö", "o"), ("ù", "u"),
                 ("û", "u"), ("ü", "u"), ("ç", "c"), ("œ", "oe"), ("’", "'")):
        t = t.replace(a, b)
    t = re.sub(r"[^a-z0-9+*/=<>^' ]+", " ", t)
    t = re.sub(r"\s*([+*/=<>^])\s*", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _ai_cache_key(kind, texte, langue="", niveau=""):
    raw = "%s|%s|%s|%s" % (kind, _norm_cle_cache(texte), langue, niveau)
    return _hashlib.sha1(raw.encode("utf-8")).hexdigest()


def ai_cache_get(kind, texte, langue="", niveau=""):
    k = _ai_cache_key(kind, texte, langue, niveau)
    v = _AI_MEM.get(k)
    if v and (time.time() - v[1]) < _AI_TTL:
        return v[0]
    try:
        c = db()
        r = c.execute("SELECT reponse, date FROM ai_cache WHERE cle=?", (k,)).fetchone()
        c.close()
        if r and r["reponse"]:
            _AI_MEM[k] = (r["reponse"], time.time())
            return r["reponse"]
    except Exception:
        pass
    return None


def ai_cache_set(kind, texte, reponse, langue="", niveau=""):
    if not reponse or len(reponse) < 2:
        return
    k = _ai_cache_key(kind, texte, langue, niveau)
    if len(_AI_MEM) > _AI_MEM_MAX:
        _AI_MEM.clear()
    _AI_MEM[k] = (reponse, time.time())
    try:
        c = db()
        c.execute("INSERT OR REPLACE INTO ai_cache (cle, kind, texte, langue, reponse, date) "
                  "VALUES (?,?,?,?,?,?)",
                  (k, kind, (texte or "")[:500], langue, reponse[:6000], now()))
        c.commit()
        c.close()
    except Exception:
        pass


def init_ai_cache():
    try:
        c = db()
        c.execute("""CREATE TABLE IF NOT EXISTS ai_cache (
            cle TEXT PRIMARY KEY, kind TEXT, texte TEXT, langue TEXT,
            reponse TEXT, date TEXT)""")
        c.commit()
        c.close()
    except Exception as e:
        print("init_ai_cache:", e)


# ─── Traducteur local instantané (mots isolés + phrases courantes) ───
_TRAD_MOTS = {
    "bonjour": {"en": "hello", "es": "hola", "ar": "مرحبا", "pt": "olá", "de": "hallo"},
    "merci": {"en": "thank you", "es": "gracias", "ar": "شكرا", "pt": "obrigado", "de": "danke"},
    "au revoir": {"en": "goodbye", "es": "adiós", "ar": "وداعا", "pt": "adeus", "de": "auf wiedersehen"},
    "oui": {"en": "yes", "es": "sí", "ar": "نعم", "pt": "sim", "de": "ja"},
    "non": {"en": "no", "es": "no", "ar": "لا", "pt": "não", "de": "nein"},
    "école": {"en": "school", "es": "escuela", "ar": "مدرسة", "pt": "escola", "de": "schule"},
    "élève": {"en": "pupil", "es": "alumno", "ar": "تلميذ", "pt": "aluno", "de": "schüler"},
    "professeur": {"en": "teacher", "es": "profesor", "ar": "أستاذ", "pt": "professor", "de": "lehrer"},
    "livre": {"en": "book", "es": "libro", "ar": "كتاب", "pt": "livro", "de": "buch"},
    "cahier": {"en": "notebook", "es": "cuaderno", "ar": "دفتر", "pt": "caderno", "de": "heft"},
    "mathématiques": {"en": "mathematics", "es": "matemáticas", "ar": "رياضيات", "pt": "matemática", "de": "mathematik"},
    "histoire": {"en": "history", "es": "historia", "ar": "تاريخ", "pt": "história", "de": "geschichte"},
    "géographie": {"en": "geography", "es": "geografía", "ar": "جغرافيا", "pt": "geografia", "de": "geografie"},
    "sciences": {"en": "science", "es": "ciencias", "ar": "علوم", "pt": "ciências", "de": "wissenschaft"},
    "eau": {"en": "water", "es": "agua", "ar": "ماء", "pt": "água", "de": "wasser"},
    "terre": {"en": "earth", "es": "tierra", "ar": "أرض", "pt": "terra", "de": "erde"},
    "soleil": {"en": "sun", "es": "sol", "ar": "شمس", "pt": "sol", "de": "sonne"},
    "lune": {"en": "moon", "es": "luna", "ar": "قمر", "pt": "lua", "de": "mond"},
    "homme": {"en": "man", "es": "hombre", "ar": "رجل", "pt": "homem", "de": "mann"},
    "femme": {"en": "woman", "es": "mujer", "ar": "امرأة", "pt": "mulher", "de": "frau"},
    "enfant": {"en": "child", "es": "niño", "ar": "طفل", "pt": "criança", "de": "kind"},
    "ami": {"en": "friend", "es": "amigo", "ar": "صديق", "pt": "amigo", "de": "freund"},
    "maison": {"en": "house", "es": "casa", "ar": "بيت", "pt": "casa", "de": "haus"},
    "ville": {"en": "city", "es": "ciudad", "ar": "مدينة", "pt": "cidade", "de": "stadt"},
    "pays": {"en": "country", "es": "país", "ar": "بلد", "pt": "país", "de": "land"},
    "santé": {"en": "health", "es": "salud", "ar": "صحة", "pt": "saúde", "de": "gesundheit"},
    "travail": {"en": "work", "es": "trabajo", "ar": "عمل", "pt": "trabalho", "de": "arbeit"},
    "famille": {"en": "family", "es": "familia", "ar": "أسرة", "pt": "família", "de": "familie"},
    "nourriture": {"en": "food", "es": "comida", "ar": "طعام", "pt": "comida", "de": "essen"},
    "ordinateur": {"en": "computer", "es": "computadora", "ar": "حاسوب", "pt": "computador", "de": "computer"},
    "internet": {"en": "internet", "es": "internet", "ar": "إنترنت", "pt": "internet", "de": "internet"},
    "bonne chance": {"en": "good luck", "es": "buena suerte", "ar": "حظا سعيدا", "pt": "boa sorte", "de": "viel glück"},
    "comment vas-tu": {"en": "how are you", "es": "¿cómo estás?", "ar": "كيف حالك", "pt": "como vai você", "de": "wie geht es dir"},
    "je t'aime": {"en": "I love you", "es": "te quiero", "ar": "أحبك", "pt": "eu te amo", "de": "ich liebe dich"},
    "développement durable": {"en": "sustainable development", "es": "desarrollo sostenible", "ar": "التنمية المستدامة", "pt": "desenvolvimento sustentável", "de": "nachhaltige entwicklung"},
    "changement climatique": {"en": "climate change", "es": "cambio climático", "ar": "تغير المناخ", "pt": "mudança climática", "de": "klimawandel"},
}


def traduction_locale(texte, langue):
    """Traduction instantanée hors ligne (mots et expressions courantes)."""
    t = (texte or "").strip().lower().rstrip(".!?")
    d = _TRAD_MOTS.get(t)
    if d and langue in d:
        return d[langue]
    return None


# ─── Utilitaires ───
def now():
    return datetime.datetime.now().isoformat(timespec='seconds')

def log_sec(user_id, action, detail=""):
    try:
        c = db()
        c.execute("INSERT INTO logs_sec (user_id,action,detail,date) VALUES (?,?,?,?)",
                  (user_id, action, detail[:200], now()))
        c.commit()
        c.close()
    except Exception:
        pass

def hash_pass(mdp):
    """Hachage PBKDF2 avec sel aléatoire (sécurité renforcée)."""
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', mdp.encode(), salt, 50000)
    return "pbkdf2$" + salt.hex() + "$" + h.hex()

def verify_pass(mdp, stored):
    """Vérifie un mot de passe : PBKDF2 d'abord, migration SHA-256 pour les anciens."""
    if stored and stored.startswith("pbkdf2$"):
        parts = stored.split("$")
        if len(parts) == 3:
            try:
                salt = bytes.fromhex(parts[1])
                h = hashlib.pbkdf2_hmac('sha256', mdp.encode(), salt, 50000)
                if h.hex() == parts[2]:
                    return True
            except Exception:
                pass
    # Migration : anciens mots de passe hachés en SHA-256 simple, ou en MD5 (très anciens)
    if stored and hashlib.sha256(mdp.encode()).hexdigest() == stored:
        return True
    if stored and len(stored) == 32 and hashlib.md5(mdp.encode()).hexdigest() == stored:
        return True
    return False


def est_hachage_moderne(stored):
    return bool(stored) and stored.startswith("pbkdf2$")


def normaliser_pseudo(pseudo):
    return re.sub(r"\s+", " ", (pseudo or "").strip())

def jwt_create(uid):
    payload = {"uid": uid, "ts": int(time.time())}
    sig = hmac.new(JWT_SECRET.encode(), json.dumps(payload, separators=(',', ':')).encode(), hashlib.sha256).hexdigest()
    payload["sig"] = sig
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()

def jwt_decode(token):
    """Décode et vérifie la signature HMAC du JWT."""
    try:
        payload = json.loads(base64.urlsafe_b64decode(token.encode()))
        sig = payload.pop("sig", None)
        if sig is None: return None
        calc = hmac.new(JWT_SECRET.encode(), json.dumps(payload, separators=(',', ':')).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, calc): return None
        return payload
    except Exception:
        return None

def db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=30000")
    try:
        conn.execute("PRAGMA cache_size=-12000")   # ~12 Mo de cache par connexion
        conn.execute("PRAGMA temp_store=MEMORY")
    except Exception:
        pass
    return conn


_COMPTEURS_CACHE = {}
_COMPTEURS_LOCK = threading.Lock()


def _compte_table(table, ttl=120):
    """COUNT(*) mis en cache (les tables exercises/quiz/cours bougent rarement)."""
    a = time.time()
    with _COMPTEURS_LOCK:
        e = _COMPTEURS_CACHE.get(table)
        if e and (a - e[0]) < ttl:
            return e[1]
    try:
        c = db()
        n = c.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
        c.close()
    except Exception:
        n = 0
    with _COMPTEURS_LOCK:
        _COMPTEURS_CACHE[table] = (a, n)
    return n


# ─── Réglages modifiables depuis le tableau de bord (clés API, e-mail) ───
_REGLAGES = {}


def init_reglages():
    try:
        c = db()
        c.execute("CREATE TABLE IF NOT EXISTS reglages (cle TEXT PRIMARY KEY, valeur TEXT, maj TEXT)")
        c.commit()
        c.close()
    except Exception as e:
        print("init_reglages:", e)


def reglage_get(cle, defaut=""):
    if cle in _REGLAGES:
        return _REGLAGES[cle]
    try:
        c = db()
        r = c.execute("SELECT valeur FROM reglages WHERE cle=?", (cle,)).fetchone()
        c.close()
        v = (r["valeur"] if r else "") or defaut
    except Exception:
        v = defaut
    if v:
        _REGLAGES[cle] = v
    return v


def reglage_set(cle, valeur):
    valeur = (valeur or "").strip()
    try:
        c = db()
        c.execute("INSERT INTO reglages(cle,valeur,maj) VALUES(?,?,?) "
                  "ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur, maj=excluded.maj",
                  (cle, valeur, now()))
        c.commit()
        c.close()
    except Exception as e:
        print("reglage_set:", e)
    if valeur:
        _REGLAGES[cle] = valeur
    else:
        _REGLAGES.pop(cle, None)


def cle_api(nom):
    """Clé API : variable d'environnement prioritaire, sinon réglage du dashboard."""
    return (os.environ.get(nom, "").strip() or reglage_get(nom, "")).strip()

def init_db():
    c = db()
    c.execute("""CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, pseudo TEXT UNIQUE, email TEXT, mot_de_passe TEXT, niveau TEXT, role TEXT DEFAULT 'eleve', created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS plans (code TEXT PRIMARY KEY, nom TEXT, prix REAL, duree_jours INTEGER, limite_ia_jour INTEGER, photo_jour INTEGER, description TEXT, paiement_tranche TEXT, nb_tranches INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS abonnements (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, plan_code TEXT, statut TEXT DEFAULT 'en_attente', debut TEXT, expire TEXT, montant INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS paiements (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, montant INTEGER, method TEXT, statut TEXT, reference TEXT UNIQUE, abonnement_id INTEGER, created_at TEXT, confirmed_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS usages (user_id INTEGER, date TEXT, ia_count INTEGER, photo_count INTEGER, correct_count INTEGER, ex_count INTEGER, PRIMARY KEY(user_id,date))""")
    c.execute("""CREATE TABLE IF NOT EXISTS sujets (code TEXT PRIMARY KEY, nom TEXT, description TEXT, ordre INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS cours (id INTEGER PRIMARY KEY AUTOINCREMENT, sujet_code TEXT, titre TEXT, contenu TEXT, niveau TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS exercises (id INTEGER PRIMARY KEY AUTOINCREMENT, sujet_code TEXT, titre TEXT, niveau TEXT, type TEXT, question TEXT, reponse TEXT, explication TEXT, difficulte TEXT DEFAULT 'moyen')""")
    c.execute("""CREATE TABLE IF NOT EXISTS corrections (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, original TEXT, corrige TEXT, explication TEXT, date TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz (id INTEGER PRIMARY KEY AUTOINCREMENT, categorie TEXT, question TEXT, reponse INTEGER, explication TEXT, difficulte TEXT DEFAULT 'moyen')""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_resultats (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, score INTEGER, total INTEGER, date TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS results (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, exercise_id INTEGER, score INTEGER, reponse_utilisateur TEXT, correct INTEGER, date TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS favoris (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, ref_id INTEGER, label TEXT, date TEXT, UNIQUE(user_id,type,ref_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, titre TEXT, message TEXT, type TEXT DEFAULT 'system', lu INTEGER DEFAULT 0, date TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS supports (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, sujet TEXT, message TEXT, date TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id INTEGER, expires_at TEXT, created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS logs_sec (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, action TEXT, detail TEXT, date TEXT)""")
    try:
        c.execute("ALTER TABLE users ADD COLUMN recovery_code TEXT DEFAULT ''")
        c.execute("ALTER TABLE users ADD COLUMN wants_delete INTEGER DEFAULT 0")
    except Exception:
        pass
    c.execute("CREATE INDEX IF NOT EXISTS idx_users_pseudo ON users(pseudo)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_abos_user ON abonnements(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_pays_ref ON paiements(reference)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_ex_sujet ON exercises(sujet_code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_quiz_cat ON quiz(categorie)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_usages_user ON usages(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_corr_user ON corrections(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_results_user ON quiz_resultats(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_favoris_user ON favoris(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_notifs_user ON notifications(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_supports_user ON supports(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_logs_user ON logs_sec(user_id)")
    # Nouvelles tables
    c.execute("CREATE TABLE IF NOT EXISTS sms_codes (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, phone TEXT, code TEXT, expires_at TEXT, attempts INTEGER DEFAULT 0, used INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS contact_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT, email TEXT, phone TEXT, objet TEXT, categorie TEXT, message TEXT, statut TEXT DEFAULT 'nouveau', date TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS audit_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, admin_id INTEGER, action TEXT, target_user_id INTEGER, detail TEXT, date TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS quiz_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, categorie TEXT, difficulte TEXT, questions TEXT, temps_total INTEGER, score INTEGER, total INTEGER, date TEXT)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sms_user ON sms_codes(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_contact_statut ON contact_messages(statut)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_audit_admin ON audit_logs(admin_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_quiz_sess_user ON quiz_sessions(user_id)")

    plans = [
        ("gratuit","Essai gratuit 48 H",0.0,2,999999,1,"Essai 48 h : IA illimitee · 1 photo · tout debloque","unique",1),
        ("3jours","Pack 3 Jours",250.0,3,15,1,"3 jours · 15 questions IA/jour · 1 photo/jour","unique",1),
        ("test_10j","Test 10 jours",500.0,10,999999,1,"10 jours · IA illimitée · accès complet","unique",1),
        ("1semaine","Pack 1 Semaine",500.0,7,30,2,"7 jours · 30 questions IA/jour · 2 photos/jour","unique",1),
        ("2semaines","Pack 2 Semaines",1000.0,14,50,3,"14 jours · 50 questions IA/jour · 3 photos/jour","unique",1),
        ("mensuel","Mensuel",1500.0,30,999999,2,"30 jours · IA illimitée · accès complet","mensuel",1),
        ("1mois","Pack 1 Mois",2000.0,30,100,5,"30 jours · 100 questions IA/jour · 5 photos/jour","unique",1),
        ("trimestriel","Trimestriel",3000.0,90,999999,3,"90 jours · IA illimitée · accès complet","trimestriel",1),
        ("bac","Pack BAC",3000.0,90,200,10,"90 jours · 200 questions IA/jour · 10 photos/jour · tous niveaux","unique",1),
        ("annuel","Pack Annuel",10000.0,365,500,30,"1 an · 500 questions IA/jour · 30 photos/jour · tous niveaux","mensuel",10),
    ]
    for p in plans:
        c.execute("INSERT OR IGNORE INTO plans (code,nom,prix,duree_jours,limite_ia_jour,photo_jour,description,paiement_tranche,nb_tranches) VALUES (?,?,?,?,?,?,?,?,?)", p)
        # Les tarifs officiels écrasent toujours ceux déjà en base : une base
        # plus ancienne (essai 24 h, « test 10 jours », mensuel 1500…) est
        # remise à jour automatiquement au démarrage, sur le site, dans
        # l'application et dans le tableau de bord (tous lisent /api/plans).
        c.execute("UPDATE plans SET nom=?,prix=?,duree_jours=?,limite_ia_jour=?,photo_jour=?,"
                  "description=?,paiement_tranche=?,nb_tranches=? WHERE code=?",
                  (p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], p[0]))
    # Les 10 plans du catalogue (dont test_10j, mensuel et trimestriel) sont
    # désormais tous actifs : plus aucune suppression automatique.

    sujets = [
        ("math","Mathématiques","Algèbre, géométrie, probabilités",1),
        ("fr","Français","Grammaire, conjugaison, rédaction",2),
        ("phys","Physique","Mécanique, thermodynamique, électricité",3),
        ("chim","Chimie","Organique, inorganique, équilibres",4),
        ("hist","Histoire","Histoire du Sénégal et Afrique",5),
        ("geo","Géographie","Carte, climat, ressources",6),
        ("eng","Anglais","Grammaire, conversation, compréhension",7),
        ("svt","SVT","Biologie, écologie, anatomie",8),
        ("info","Informatique","Algorithmique, bases de données",9),
        ("eco","Économie","Macro, micro, développement",10),
        ("es","Espagnol","Grammaire, vocabulaire, culture",11),
        ("ara","Arabe","Grammaire, calligraphie, culture",12),
    ]
    for s in sujets:
        c.execute("INSERT OR IGNORE INTO sujets (code,nom,description,ordre) VALUES (?,?,?,?)", s)

    matieres = [
        ("math","Algèbre linéaire","Niveau: Terminale\n\n# Les matrices\n\nUne matrice est une table rectangulaire de nombres. On la note entre parenthèses larges.\n\n## Opérations\n- Addition: A + B (même taille)\n- Multiplication: A × B (lignes de A × colonnes de B)\n- Transposée: AT\n\n## Déterminant\nPour une matrice 2×2: det = ad - bc\n\n## Propriétés\n- det(AB) = det(A)·det(B)\n- A est inversible ssi det(A) ≠ 0"),
        ("math","Les fonctions exponentielles","Niveau: Terminale\n\n# Fonction exponentielle\n\nf(x) = a^x, avec a > 0 et a ≠ 1\n\n## Propriétés\n- f(0) = 1\n- f(x) > 0 pour tout x\n- f croissante si a > 1, décroissante si a < 1\n- f'(x) = a^x · ln(a)\n\n## Limites\n- lim x→+∞ a^x = +∞ si a > 1\n- lim x→-∞ a^x = 0 si a > 1"),
        ("fr","Les pronoms personnels","Niveau: 2ème\n\n# Pronoms personnels\n\n| Sujet | Complément | Disjoint | Attif | Réfléchi |\n|-------|------------|----------|-------|---------|\n| je    | me         | moi      | m'    | me      |\n| tu    | te         | toi      | t'    | te      |\n| il    | le         | lui      | l'    | se      |\n| elle  | la         | lui      | l'    | se      |\n| nous  | nous       | nous     | nous  | nous    |\n| vous  | vous       | vous     | vous  | vous    |\n| ils   | les        | leur     | l'    | se      |\n| elles | les        | leur     | l'    | se      |\n\n## Exemples\n- Je me lève à 7h.\n- Il s'appelle Karim.\n- Nous nous amusons."),
        ("fr","La conjugaison du verbe ÊTRE","Niveau: 1ère\n\n# ÊTRE — Présent\n\n| Pronom | Conjugaison |\n|--------|-------------|\n| je     | suis        |\n| tu     | es          |\n| il     | est         |\n| nous   | sommes      |\n| vous   | êtes        |\n| ils    | sont        |\n\n# Imparfait\n| Pronom | Conjugaison |\n|--------|-------------|\n| je     | étais       |\n| tu     | étais       |\n| il     | était       |\n| nous   | étions      |\n| vous   | étiez       |\n| ils    | étaient     |\n\n# Passé composé\n- être + été\n- J'ai été / Tu as été / Il a été"),
        ("phys","La loi d'Ohm","Niveau: Terminale\n\n# Loi d'Ohm\n\nV = R · I\n\nOù:\n- V = tension (Volts)\n- R = résistance (Ohms)\n- I = intensité (Ampères)\n\n## Exemple\nUne résistance de 100 Ω traversée par un courant de 0,5 A:\nV = 100 × 0,5 = 50 V\n\n## Réseaux de résistances\n- Série: R_eq = R1 + R2 + ...\n- Parallèle: 1/R_eq = 1/R1 + 1/R2 + ..."),
        ("phys","Les lois de Newton","Niveau: Terminale\n\n# Trois lois de Newton\n\n## 1ère loi (inertie)\nUn corps garde son état de repos ou de mouvement rectiligne uniforme sauf si une force extérieure s'y oppose.\n\n## 2ème loi (relation fondamentale)\nF = m × a\n\n## 3ème loi (action-réaction)\nÀ toute action correspond une réaction opposée et de même intensité.\n\n## Exemples\n- Un livre sur une table: Poids = réaction normale\n- Un véhicule qui freine: déceleration = force de freinage / masse"),
        ("chim","La tableau périodique","Niveau: Terminale\n\n# Tableau périodique\n\nOrganisation des éléments par numéro atomique (Z).\n\n## Catégories\n- Métaux alcalins: Groupe 1 (Li, Na, K...)\n- Métaux alcalino-terreux: Groupe 2\n- Gaz nobles: Groupe 18\n- Halogènes: Groupe 17\n- Métaux de transition: Groupes 3-12\n\n## Périodes et groupes\n- 7 périodes (lignes horizontales)\n- 18 groupes (colonnes verticales)\n\n## Propriétés périodiques\nVariations régulières selon Z:\n- Énergie de premier ionisation\n- Electronégativité\n- Rayon atomique"),
        ("chim","Les réactions d'oxydoréduction","Niveau: Terminale\n\n# Oxydoréduction\n\nRéactions impliquant un transfert d'électrons.\n\n## Oxydation\nPerte d'électrons → la espèce est oxydée.\n\n## Réduction\nGain d'électrons → la espèce est réduite.\n\n## Notions\n- Oxydant: accepte des électrons (il est réduit)\n- Réducteur: donne des électrons (il est oxydé)\n\n## Exemple\nZn(s) + Cu²⁺(aq) → Zn²⁺(aq) + Cu(s)\n- Zn est oxydé (réducteur)\n- Cu²⁺ est réduit (oxydant)"),
        ("hist","L'histoire du Sénégal","Niveau: 3ème\n\n# Histoire du Sénégal\n\n## Royaumes précoloniaux\n- Tekrour (11e-13e siècle)\n- Royaume du Jolof\n- Empire du Mali (14e siècle)\n\n## Période coloniale\n- 1444: Arrivée des Portugais\n- 1864: Établissement de l'administration française\n- 1960: Indépendance (20 juin)\n\n## Chefs d'État\n- Léopold Sédar Senghor (1960-1980)\n- Abdou Diouf (1980-2000)\n- Abdoulaye Wade (2000-2012)\n- Macky Sall (2012-2019)\n- Bassirou Diomaye Faye (2024-)\n\n## Mémoriaux\n- Goree (Maison des esclaves)\n- Saint-Louis (ancienne capitale)"),
        ("geo","Les climats du Sénégal","Niveau: 3ème\n\n# Climats du Sénégal\n\n## Climat soudano-guinéen\n- Sud du pays (Casamance)\n- Une saison des pluies longue (juin-octobre)\n- Humidité élevée\n\n## Climat tropical sec\n- Centre du pays\n- Saison des pluies courte (juin-septembre)\n- Végétation de savane\n\n## Climat Sahélo-soudanien\n- Nord (Ferlo)\n- Pluies rares et irrégulières\n- Végétation xérophile\n\n## Climat désertique\n- Extrême nord\n- Très peu de pluie\n- Présence de dunes"),
        ("eng","Present Simple","Niveau: 2nde\n\n# Present Simple Tense\n\n## Règles de formation\n- Verbes réguliers: base + -s/-es\n- Verbes en -ch, -sh, -s, -x, -o → + -es (watch → watches)\n- Verbes en consonne + -y → -y + -es (study → studies)\n- To have: have/has\n- To be: am/is/are\n\n## Utilisation\n- Habitudes, routines\n- Faits généralement vrais\n- Événements programmés\n\n## Exemples\n- I play football every Saturday.\n- She studies English.\n- The train leaves at 8 AM."),
        ("eng","Possessive Adjectives","Niveau: 2nde\n\n# Possessive Adjectives\n\n| Pronom | Adjectif possessif |\n|--------|-------------------|\n| I      | my                |\n| you    | your              |\n| he     | his               |\n| she    | her               |\n| it     | its               |\n| we     | our               |\n| they   | their             |\n\n## Exemples\n- This is my book.\n- Her name is Maria.\n- Our house is big.\n- Their car is new."),
        ("svt","La cellule","Niveau: 2nde\n\n# La cellule\n\n## Parties d'une cellule végétale\n- Paroi cellulaire: rigidité\n- Membrane plasmique: protection\n- Cytoplasme: milieu intérieur\n- Noyau: siège du génome\n- Mitochondries: respiration cellulaire\n- Chloroplastes: photosynthèse\n- Vacucuoles: stockage\n\n## Parties d'une cellule animale\n- Membrane plasmique\n- Cytoplasme\n- Noyau\n- Mitochondries\n\n## Fonction\nLa cellule est l'unité structurelle et fonctionnelle du vivant."),
        ("svt","Le système digestif","Niveau: 2nde\n\n# Système digestif\n\n## Parcours de l'aliment\n1. Bouche: mastication, salive\n2. Estomac: digestion chimique\n3. Intestin grêle: absorption des nutriments\n4. Gros intestin: formation des déjections\n\n## Organes accessoires\n- Foie: production de bile\n- Pancréas: enzymes digestives\n- Glandes salivaires\n\n## Principes\n- Hydrolyse des macromolécules\n- Absorption des nutriments\n- Élimination des déchets"),
        ("info","Les algorithmes","Niveau: Terminale\n\n# Algorithmes\n\n## Définition\nEnsemble d'instructions pour résoudre un problème.\n\n## Caractéristiques\n- Une instruction à executer à la fois\n- Un nombre fini d'étapes\n- Précision et clarté\n\n## Pseudo-code\n```\nDebut\n  initialiser variables\n  lire données\n  traitement\n  afficher résultat\nFin\n```\n\n## Exemples\n- Algorithme de tri\n- Algorithme de recherche dichotomique\n- Algorithme d'Euclide"),
        ("info","Les bases de données","Niveau: Terminale\n\n# Bases de données\n\n## Schéma\n- Une BDD = ensemble de tables\n- Chaque table = entités\n- Lignes = enregistrements\n- Colonnes = attributs\n\n## Requêtes SQL\n```\nSELECT * FROM users WHERE age > 18;\nINSERT INTO users (name) VALUES ('Maria');\nUPDATE users SET name='Karim' WHERE id=5;\nDELETE FROM users WHERE id=5;\n```\n\n## Modèle relationnel\n- Clé primaire: identifiant unique\n- Clé étrangère: lien entre tables\n- Normalisation: réduire redondance"),
        ("eco","La monnaie","Niveau: Terminale\n\n# La monnaie\n\n## Fonctions\n1. Facilitatrice des échanges (intermédiaire)\n2. Unité de compte\n3. Réserve de valeur\n\n## Taux de change\nLe prix d'une devise en termes d'une autre.\n- 1 EUR = 650 XOF (fixe pour l'UEMOA)\n\n## Politique monétaire\n- Banque Centrale: émet la monnaie\n- Taux d'intérêt: influence la demande\n- Quantité de monnaie: impacte l'inflation"),
        ("eco","Le commerce international","Niveau: Terminale\n\n# Commerce international\n\n## Avantages\n- Complémentarité des ressources\n- Économies d'échelle\n- Accès aux technologies\n\n## Obstacles\n- Droits de douane\n- Normes qualité\n- Fluctuation des devises\n\n## Accords\n- Zone de libre-échange (CEDEAO)\n- OMC (Organisation Mondiale du Commerce)"),
        ("es","Los verbos en -ar","Niveau: 1ère\n\n# Verbes en -ar (Presente)\n\n## Conjugación\n| Pronombre | Verbo (-ar) |\n|-----------|------------|\n| yo        | -o         |\n| tú        | -as        |\n| él/ella   | -a         |\n| nosotros  | -amos      |\n| vosotros  | -áis       |\n| ellos     | -an        |\n\n## Ejemplos\n- hablar → yo hablo, tú hablas\n- comer → yo como, tú comes\n- vivir → yo vivo, tú vives\n\n## Reglas\n- Los verbos en -ar terminan en -o, -as, -a, -amos, -áis, -an.\n- Los verbos en -er y -ir tienen terminaciones diferentes."),
        ("ara","Alphabet arabe","Niveau: 1ère\n\n# L'alphabet arabe\n\n## Lettres\nا ب ت ث ج ح خ د ذ ر ز س ش ص ض ط ظ ع غ ف ق ك ل م ن ه و ي\n\n## Exemples de mots\n- السلام (al-salam) = paix\n- العلم (al-ilm) = science\n- كتاب (kitab) = livre\n- مدرسة (madrasa) = école\n\n## Prononciation\n- Les voyelles courtes: fatha (a), damma (u), kasra (i)\n- Les voyelles longues: ā, ū, ī\n- La sunna (shamsiyyah) et la lune (qamariyyah)"),
    ]
    if c.execute("SELECT COUNT(*) FROM cours").fetchone()[0] == 0:
        for s, t, c2 in matieres:
            c.execute("INSERT INTO cours (sujet_code,titre,contenu,niveau) VALUES (?,?,?,?)",
                      (s, t, c2, "1ère-Terminale"))

    # Exercices de secours : uniquement si la base est vide (sinon le contenu
    # équilibré livré avec ecolemax.db est conservé tel quel).
    if c.execute("SELECT COUNT(*) FROM exercises").fetchone()[0] == 0:
        for e in SEED_EXERCICES:
            c.execute("INSERT INTO exercises (sujet_code,titre,niveau,type,question,reponse,explication) VALUES (?,?,?,?,?,?,?)", tuple(e))

    if c.execute("SELECT COUNT(*) FROM quiz").fetchone()[0] == 0:
        for q in SEED_QUIZ:
            c.execute("INSERT INTO quiz (categorie,question,reponse,explication) VALUES (?,?,?,?)", tuple(q))

    c.execute("INSERT OR IGNORE INTO users (pseudo,email,mot_de_passe,niveau,role,created_at) VALUES (?,?,?,?,?,?)",
              ("admin","admin@ecolemax.sn",hash_pass("ecolemax2026"),"Administrateur","admin",now()))

    c.execute("INSERT OR IGNORE INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (None,"🎉 Bienvenue sur ÉcoleMax !","Essai gratuit de 48 H actif. IA illimitée pour la test.",  "system",0,now()))
    c.execute("INSERT OR IGNORE INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (None,"🚀 Nouveau : Traduction IA","10 langues disponibles dans l'app !","system",0,now()))
    c.execute("INSERT OR IGNORE INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (None,"📸 Correction photo IA","Envoie ton exercice écrit, l'IA corrige !","system",0,now()))
    c.execute("INSERT OR IGNORE INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (None,"🎓 528 exercices","Nouvelles matières disponibles","system",0,now()))

    c.commit()
    c.close()
    return True

def plan_actif(u):
    c = db()
    a = c.execute("SELECT * FROM abonnements WHERE user_id=? AND statut='actif'", (u["id"],)).fetchone()
    if a:
        p = c.execute("SELECT * FROM plans WHERE code=?", (a["plan_code"],)).fetchone()
        if p:
            c.close()
            return dict(p)
    g = c.execute("SELECT * FROM plans WHERE code='gratuit'").fetchone()
    c.close()
    return dict(g)

def check_quota(u, p, type_usage):
    # Limites depuis la table plans (colonnes limite_ia_jour, photo_jour)
    # IA illimitée pour tous les eleves inscrits pour le test
    if type_usage == "ia":
        limite = p.get("limite_ia_jour", 999999)
        if limite <= 0: return False, "Quota IA épuisé pour ce plan"
        return True, "OK"
    if type_usage == "photo":
        limite = p.get("photo_jour", 0)
        if limite <= 0: return False, "Quota photo épuisé pour ce plan"
        return True, "OK"
    if type_usage == "correct":
        # Correction IA sans limite (meilleur apprentissage)
        return True, "OK"
    return True, "OK"

def touch_activite(uid):
    """Met a jour la date de derniere activite de l'eleve (suivi temps reel du dashboard)."""
    try:
        c = db()
        c.execute("UPDATE users SET derniere_activite=? WHERE id=?", (now(), uid))
        c.commit()
        c.close()
    except Exception:
        pass


def update_usage(uid, type_usage):
    c = db()
    d = datetime.date.today().isoformat()
    row = c.execute("SELECT * FROM usages WHERE user_id=? AND date=?", (uid, d)).fetchone()
    if row:
        col = {"ia":"ia_count","photo":"photo_count","correct":"correct_count","ex":"ex_count"}.get(type_usage)
        if col:
            val = row[col] + 1
            c.execute("UPDATE usages SET "+col+"=? WHERE user_id=? AND date=?", (val, uid, d))
    else:
        ia = 0; photo = 0; corr = 0; ex = 0
        if type_usage == "ia": ia = 1
        elif type_usage == "photo": photo = 1
        elif type_usage == "correct": corr = 1
        elif type_usage == "ex": ex = 1
        c.execute("INSERT INTO usages (user_id,date,ia_count,photo_count,correct_count,ex_count) VALUES (?,?,?,?,?,?)",
                  (uid, d, ia, photo, corr, ex))
    c.commit()
    c.close()

def get_iou_ai(q, max_tokens=OVH_AI_MAX_TOKENS, temperature=0.4, max_retries=2, silent=False):
    with _ai_sem:
        print(f"🟣 AI OVH → model={OVH_AI_MODEL} max_tokens={max_tokens} q={q[:60]}...")
        messages = [
            {"role": "system", "content": "Tu es un professeur clair et concis. Réponds en français, en 6 lignes maximum, adapté au niveau de l'élève."},
            {"role": "user", "content": q}
        ]
        payload = {"model": OVH_AI_MODEL, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
        data = json.dumps(payload).encode()
        last_err = ""
        for attempt in range(max_retries + 1):
            try:
                req = urllib.request.Request(OVH_AI_URL, data=data, method="POST")
                req.add_header("Content-Type", "application/json")
                with urllib.request.urlopen(req, timeout=OVH_AI_TIMEOUT) as resp:
                    result = json.loads(resp.read().decode())
                    text = result["choices"][0]["message"]["content"].strip()
                    if not silent: print(f"✅ AI OVH OK ({len(text)} chars)")
                    return True, text, OVH_AI_MODEL
            except Exception as e:
                last_err = str(e)
                if attempt < max_retries:
                    time.sleep(0.5 * (attempt + 1))
        if not silent: print(f"❌ AI OVH FAIL: {last_err}")
        return False, "", last_err

def _image_mime(image_b64):
    """Devine le type MIME d'une image encodée en base64 (JPEG/PNG/WebP/GIF)."""
    try:
        tete = base64.b64decode((image_b64 or "")[:32] + "==")
    except Exception:
        return "image/jpeg"
    if tete[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if tete[:4] == b"RIFF" and tete[8:12] == b"WEBP":
        return "image/webp"
    if tete[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "image/jpeg"


def _gemini_vision(q, image_b64, max_tokens=OVH_AI_MAX_TOKENS, temperature=0.3,
                  timeout=30, system=None, echeance=None):
    """Lecture d'image par Gemini (multimodal) : photo d'exercice, schéma, page de cours."""
    cle = cle_api("GEMINI_API_KEY")
    if not cle:
        return False, "", "Gemini Vision"
    sys_prompt = system or (
        "Tu es le professeur d'ÉcoleMax. Tu lis attentivement l'image fournie par "
        "l'élève (photo d'exercice, de cahier, de schéma ou de page de cours) et tu "
        "réponds en français, avec exactitude et pédagogie. Si l'image est un exercice : "
        "recopie l'énoncé, résous-le étape par étape, puis donne la réponse en gras. "
        "Si l'image est illisible ou ne contient pas de texte, dis-le simplement.")
    payload = {
        "system_instruction": {"parts": [{"text": sys_prompt}]},
        "contents": [{"role": "user", "parts": [
            {"text": q},
            {"inline_data": {"mime_type": _image_mime(image_b64), "data": image_b64}},
        ]}],
        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
    }
    dernier = "Gemini-Vision"
    for modele in _gemini_modeles():
        if echeance is not None and time.time() > echeance:
            break
        url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
               % (modele, cle))
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                d = json.loads(resp.read().decode())
            parts = ((d.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
            txt = "\n".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought")).strip()
            if txt:
                if modele not in _GEMINI_MODELES_OK:
                    _GEMINI_MODELES_OK.insert(0, modele)
                return True, txt, "Gemini Vision/" + modele
        except urllib.error.HTTPError as e:
            dernier = "Gemini-%d" % e.code
            if e.code in (401, 403):
                return False, "", dernier
            continue
        except Exception:
            continue
    return False, "", dernier


def get_iou_ai_vision(q, image_b64, max_tokens=OVH_AI_MAX_TOKENS, temperature=0.3, silent=False):
    with _ai_sem:
        print(f"🟣 AI OVH Vision → model={OVH_AI_VISION_MODEL} q={q[:50]}...")
        payload = {
            "model": OVH_AI_VISION_MODEL,
            "messages": [{"role": "system", "content": "Tu es un professeur patient. Décris et analyse cette image pédagogiquement, en français."},
            {"role": "user", "content": [
                {"type": "text", "text": q},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}}
            ]}],
            "max_tokens": max_tokens, "temperature": temperature
        }
        data = json.dumps(payload).encode()
        last_err = ""
        for attempt in range(3):
            try:
                req = urllib.request.Request(OVH_AI_URL, data=data, method="POST")
                req.add_header("Content-Type", "application/json")
                with urllib.request.urlopen(req, timeout=OVH_AI_TIMEOUT) as resp:
                    result = json.loads(resp.read().decode())
                    text = result["choices"][0]["message"]["content"].strip()
                    if not silent: print(f"✅ AI OVH Vision OK ({len(text)} chars)")
                    return True, text, OVH_AI_MODEL
            except Exception as e:
                last_err = str(e)
                if attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
        if not silent: print(f"❌ AI OVH Vision FAIL: {last_err}")
        return False, "", last_err

def get_iou_ai_fallback(q, max_tokens=OVH_AI_MAX_TOKENS, silent=False):
    with _ai_sem:
        print(f"🟣 AI OVH Fallback → model={OVH_AI_FALLBACK}")
        payload = {"model": OVH_AI_FALLBACK, "messages": [{"role": "system", "content": "Tu es un professeur patient. Réponds TOUJOURS en français, clair et pédagogique."},{"role": "user", "content": q}], "max_tokens": max_tokens, "temperature": 0.4}
        data = json.dumps(payload).encode()
        try:
            req = urllib.request.Request(OVH_AI_URL, data=data, method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=OVH_AI_TIMEOUT) as resp:
                result = json.loads(resp.read().decode())
                text = result["choices"][0]["message"]["content"].strip()
                if not silent: print(f"✅ AI OVH Fallback OK ({len(text)} chars)")
                return True, text, OVH_AI_FALLBACK
        except Exception as e:
            last_err = str(e)
            if not silent: print(f"❌ AI OVH Fallback FAIL: {e}")
            return False, "", last_err
        return False, "", ""

def get_iou_ai_fallback_vision(q, image_b64, silent=False):
    with _ai_sem:
        print(f"🟣 AI OVH Fallback Vision → model={OVH_AI_FALLBACK}")
        payload = {
            "model": OVH_AI_FALLBACK,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": q},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}}
            ]}],
            "max_tokens": OVH_AI_MAX_TOKENS, "temperature": 0.3
        }
        data = json.dumps(payload).encode()
        try:
            req = urllib.request.Request(OVH_AI_URL, data=data, method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=OVH_AI_TIMEOUT) as resp:
                result = json.loads(resp.read().decode())
                text = result["choices"][0]["message"]["content"].strip()
                if not silent: print(f"✅ AI OVH Fallback Vision OK ({len(text)} chars)")
                return True, text, OVH_AI_FALLBACK
        except Exception as e:
            last_err = str(e)
            if not silent: print(f"❌ AI OVH Fallback Vision FAIL: {e}")
            return False, "", last_err
        return False, "", ""

def get_pollinations(q, max_tokens=OVH_AI_MAX_TOKENS, silent=False):
    with _ai_sem:
        last_err = ""
        now_t = time.time()
        global _last_pollinations_call
        if '_last_pollinations_call' not in globals(): _last_pollinations_call = 0
        if now_t - _last_pollinations_call < _POLLINATIONS_MIN_INTERVAL:
            wait = _POLLINATIONS_MIN_INTERVAL - (now_t - _last_pollinations_call)
            if not silent: print(f"⏳ Pollinations rate limit, waiting {wait:.0f}s")
            time.sleep(wait)
        _last_pollinations_call = time.time()
        payload = {"model": "openai", "messages": [{"role": "system", "content": "Tu es un professeur patient. Réponds TOUJOURS en français, clair et pédagogique."},{"role": "user", "content": q}], "max_tokens": max_tokens, "temperature": 0.5}
        data = json.dumps(payload).encode()
        try:
            req = urllib.request.Request(POLLINATIONS_URL, data=data, method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=OVH_AI_TIMEOUT) as resp:
                result = json.loads(resp.read().decode())
                text = result["choices"][0]["message"]["content"].strip()
                if not silent: print(f"✅ Pollinations OK ({len(text)} chars)")
                return True, text, "Pollinations"
        except Exception as e:
            last_err = str(e)
        if not silent: print(f"❌ Pollinations FAIL: {last_err}")
        return False, "", last_err

def get_groq_vision(q, image_b64, silent=False):
    """Lecture d'image via Groq (multimodal) — utilise la cle GROQ_API_KEY existante."""
    if not cle_api("GROQ_API_KEY"):
        return False, "", "Groq Vision"
    payload = {
        "model": GROQ_VISION_MODEL,
        "messages": [
            {"role": "system", "content": "Tu es un professeur patient. Décris et analyse cette image pédagogiquement, en français."},
            {"role": "user", "content": [
                {"type": "text", "text": q},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}}
            ]}
        ],
        "max_tokens": OVH_AI_MAX_TOKENS, "temperature": 0.3,
    }
    try:
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                                     data=json.dumps(payload).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + cle_api("GROQ_API_KEY"))
        with urllib.request.urlopen(req, timeout=25) as resp:
            result = json.loads(resp.read().decode())
            text = result["choices"][0]["message"]["content"].strip()
            if text:
                if not silent: print(f"✅ Groq Vision OK ({len(text)} chars)")
                return True, text, "Groq/" + GROQ_VISION_MODEL
    except Exception as e:
        if not silent: print(f"❌ Groq Vision FAIL: {e}")
    return False, "", "Groq Vision"


def get_pollinations_vision(q, image_b64, silent=False):
    with _ai_sem:
        last_err = ""
        payload = {
            "model": "openai",
            "messages": [{"role": "system", "content": "Tu es un professeur patient. Décris et analyse cette image pédagogiquement, en français."},
            {"role": "user", "content": [
                {"type": "text", "text": q},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}}
            ]}],
            "max_tokens": OVH_AI_MAX_TOKENS, "temperature": 0.3
        }
        data = json.dumps(payload).encode()
        try:
            req = urllib.request.Request(POLLINATIONS_URL, data=data, method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=OVH_AI_TIMEOUT) as resp:
                result = json.loads(resp.read().decode())
                text = result["choices"][0]["message"]["content"].strip()
                if not silent: print(f"✅ Pollinations Vision OK ({len(text)} chars)")
                return True, text, "Pollinations Vision"
        except Exception as e:
            last_err = str(e)
        if not silent: print(f"❌ Pollinations Vision FAIL: {last_err}")
        return False, "", last_err

def local_reponse_math(q):
    if any(k in q.lower() for k in ["calcul", "solve", "solution", "explication"]):
        return "Pour résoudre ce problème mathématique, je vais vous guider pas à pas. Veuillez me donner plus de détails sur l'exercice à résoudre (énoncé complet, domaine, difficulté). Je peux vous aider sur:\n\n• Équations et inéquations\n• Fonctions et dérivées\n• Calculs matriciels\n• Probabilités et statistiques\n• Géométrie analytique\n• Trigonométrie\n\nVeuillez fournir l'énoncé complet pour une résolution détaillée. 🎓"
    return "Je suis un assistant spécialisé en mathématiques. Posez votre question et je vous aiderai à la résoudre avec une explication détaillée. Je peux intervenir sur les domaines suivants:\n\n• Algèbre (équations, matrices, suites)\n• Analyse (fonctions, limites, dérivées, intégrales)\n• Géométrie (trigonométrie, vecteurs, figures)\n• Probabilités et statistiques\n• Arithmétique et logique\n\nFaites-moi votre question ! 🎓"

def local_reponse_fr(q):
    if "conjuguer" in q.lower():
        return "Je peux conjuguer n'importe quel verbe français à tous les temps (présent, imparfait, passé composé, futur, conditionnel...). Veuillez me donner:\n• Le verbe à conjuguer\n• Le temps souhaité\n• Le pronom (je, tu, il, nous, vous, ils)\n\nExemple: « conjuguer 'finir' au futur simple, 3e personne du pluriel »"
    if "accord" in q.lower():
        return "Pour les accords:\n\n• Accord du participe passé:\n  - Avec 'avoir': l'auxiliaire détermine l'accord\n  - Avec 'être': accord avec le sujet\n  - Le participe reste invariable avec: pouvoir, falloir, vouloir, savoir, rester, venir\n\n• Accord de l'adjectif:\n  - Masculin/féminin: -e, -es, -es\n  - Pluriel: -s, -x (eux)\n  - Invariable: court, gros, doux, bleu, etc.\n\nDonnez-moi votre phrase pour une correction détaillée !"
    if "grammaire" in q.lower() or "pronom" in q.lower():
        return "Je peux vous aider sur:\n• Les pronoms (personnels, possessifs, démonstratifs, relatifs)\n• Les déterminants\n• Les prépositions\n• Les conjonctions\n• Les modes (verbe, nom, adjectif, adverbe)\n\nPosez votre question de grammaire !"
    return "Je suis un assistant de français. Je peux vous aider sur:\n\n• Grammaire (conjugaison, accords, pronoms)\n• Orthographe et vocabulaire\n• Rédaction et syntaxe\n• Lecture de textes\n• Correction de phrases\n\nFaites-moi votre question ! 🎓"

def local_reponse_svt(q):
    return "Je suis un assistant de SVT. Je peux vous aider sur:\n\n• Biologie cellulaire et moléculaire\n• Physiologie humaine\n• Écologie et environnement\n• Génétique et évolution\n• Classification du vivant\n• Anatomie végétale et animale\n\nPosez votre question de SVT ! 🧬🌱"

def local_reponse_histoire(q):
    return "Je suis un assistant d'Histoire-Géographie. Je peux vous aider sur:\n\n• Histoire du Sénégal et de l'Afrique\n• Histoire mondiale (chronologie, faits marquants)\n• Géographie physique et humaine\n• Cartes et localisations\n• Démographie et économie\n\nPosez votre question ! 🌍📜"

def local_reponse_phys(q):
    return "Je suis un assistant de Physique. Je peux vous aider sur:\n\n• Mécanique (cinématique, dynamique, thermodynamique)\n• Électricité et magnétisme\n• Optique (lumière, vagues)\n• Ondes et acoustique\n• Physique moderne (relativité, quantiques)\n\nPosez votre question de Physique ! ⚡"

def local_reponse_chimie(q):
    return "Je suis un assistant de Chimie. Je peux vous aider sur:\n\n• Chimie organique et inorganique\n• Équilibres chimiques\n• Thermodynamique et cinétique\n• Electrochimie\n• Tableau périodique et propriétés\n• Réactions et mécanismes\n\nPosez votre question de Chimie ! 🧪"

def local_reponse_info(q):
    return "Je suis un assistant d'Informatique. Je peux vous aider sur:\n\n• Algorithmique et complexité\n• Bases de données (SQL)\n• Développement (Python, HTML, CSS, JS)\n• Structures de données\n• Réseaux et architectures\n• Sécurité informatique\n\nPosez votre question ! 💻"

def local_reponse_eco(q):
    return "Je suis un assistant d'Économie. Je peux vous aider sur:\n\n• Macroéconomie (inflation, taux, monnaie)\n• Microéconomie (marchés, offre-demande)\n• Économie du développement\n• Commerce international\n• Statistiques économiques\n\nPosez votre question ! 📊"

def local_reponse_langue(q):
    return "Je peux vous aider sur:\n\n• Anglais: grammaire, vocabulaire, conversation\n• Espagnol: conjugaison, vocabulaire\n• Arabe: alphabet, traduction, grammaire\n\nPosez votre question en langue !"

def local_reponse_multi(q):
    return "Je suis un assistant multidisciplinaire pour le bac S1/S2 au Sénégal. Posez votre question en:\n\n• Mathématiques\n• Physique\n• Chimie\n• SVT\n• Français\n• Histoire-Géographie\n• Informatique\n• Économie\n• Anglais / Espagnol / Arabe\n\nJe vous répondrai avec une explication pédagogique complète ! 🎓📚"

def detect_matier(q):
    ql = q.lower()
    if any(k in ql for k in ["math", "calcul", "matrice", "dérivée", "dérivé", "équation", "fonction", "intégrale", "trigono", "logarithm"]):
        return "math"
    if any(k in ql for k in ["français", "france", "conjugaison", "grammaire", "accord", "participe", "pronom", "verbe français"]):
        return "fr"
    if any(k in ql for k in ["physique", "mécanique", "thermodynamique", "électricité", "optique", "force", "newton", "ohm"]):
        return "phys"
    if any(k in ql for k in ["chimie", "organique", "tableau périodique", "atome", "équilibre", "oxydoréduction", "ph"]):
        return "chim"
    if any(k in ql for k in ["histoire", "chronologie", "sénégal", "afrique", "colonisation", "indépendance", "senghor"]):
        return "hist"
    if any(k in ql for k in ["géographie", "carte", "climat", "ressources", "démographie", "région"]):
        return "geo"
    if any(k in ql for k in ["svt", "biologie", "cellule", "organe", "système", "génétique", "écologie"]):
        return "svt"
    if any(k in ql for k in ["anglais", "english", "grammaire anglaise", "present", "past", "tense"]):
        return "eng"
    if any(k in ql for k in ["informatique", "algorithme", "base de données", "sql", "programmation", "python"]):
        return "info"
    if any(k in ql for k in ["économie", "eco", "inflation", "monnaie", "paiement", "taux de change", "commerce"]):
        return "eco"
    if any(k in ql for k in ["espagnol", "español", "verbe en -ar", "conjugaison espagnol"]):
        return "es"
    if any(k in ql for k in ["arabe", "arabic"]):
        return "ara"
    return "multi"

def get_local_reponse(q):
    try:
        return local_engine.repondre_localement(q)
    except Exception:
        pass
    sub = detect_matier(q)
    funcs = {
        "math": local_reponse_math, "fr": local_reponse_fr,
        "svt": local_reponse_svt, "hist": local_reponse_histoire,
        "phys": local_reponse_phys, "chim": local_reponse_chimie,
        "info": local_reponse_info, "eco": local_reponse_eco,
        "eng": local_reponse_langue, "es": local_reponse_langue,
        "ara": local_reponse_langue, "geo": local_reponse_histoire, "multi": local_reponse_multi
    }
    return funcs.get(sub, local_reponse_multi)(q)

def reponse_ia(q, plan=None, niveau=None, matiere=None):
    q_send = (q or "")[:1500]

    # 1) bibliothèque locale, avec indice de confiance.
    #    · confiance >= SEUIL_SUR  → réponse immédiate, zéro réseau ;
    #    · confiance moyenne       → on garde la réponse sous le coude, mais on
    #      demande d'abord au professeur IA en ligne (meilleure explication).
    local_txt, local_score = "", 0.0
    try:
        local_txt, local_score = local_engine.reponse_avec_score(q_send)
    except Exception:
        local_txt, local_score = "", 0.0
    if local_txt and local_score >= local_engine.SEUIL_SUR:
        return {"reponse": local_txt, "source": "ÉcoleMax Local", "succes": True, "instant": True}

    # 2) cache
    hit = ai_cache_get("ask", q_send)
    if hit:
        return {"reponse": hit, "source": "Cache", "succes": True, "cache": True}

    # 3) professeur IA en ligne (Gemini / OVH / Pollinations, via la file d'attente)
    try:
        ok, text, src = ai_smart(q_send, max_tokens=OVH_AI_MAX_TOKENS, temperature=0.25,
                                 system=_sys_ia(niveau, matiere))
        if ok:
            ai_cache_set("ask", q_send, text)
            return {"reponse": text, "source": src, "succes": True}
    except Exception:
        pass

    # 4) réseau indisponible : la réponse locale approchée reste meilleure que rien
    if local_txt:
        return {"reponse": local_txt, "source": "ÉcoleMax Local",
                "succes": True, "approximatif": True}

    # 5) Tous les fournisseurs ont échoué (ou la file est pleine) : plutôt qu'une
    #    réponse générique inutile, on invite le client à réessayer tout de suite.
    return {"reponse": "", "source": "File d'attente", "succes": False,
            "occupe": True, "retry_apres": 4,
            "message": "L'IA est très sollicitée. Nouvelle tentative automatique..."}

def reponse_ia_vision(q, image_b64, plan=None):
    q_send = q[:500] if q else "Décris et analyse cette image de façon pédagogique."
    try:
        ok, text, src = _gemini_vision(q_send, image_b64, max_tokens=OVH_AI_MAX_TOKENS)
        if ok: return {"reponse": text, "source": src, "succes": True}
    except Exception:
        pass
    try:
        ok, text, src = get_iou_ai_vision(q_send, image_b64, max_tokens=OVH_AI_MAX_TOKENS)
        if ok: return {"reponse": text, "source": src, "succes": True}
    except Exception as e:
        pass
    try:
        ok, text, src = get_iou_ai_fallback_vision(q_send, image_b64)
        if ok: return {"reponse": text, "source": src, "succes": True}
    except Exception as e:
        pass
    try:
        ok, text, src = get_pollinations_vision(q_send, image_b64)
        if ok: return {"reponse": text, "source": src, "succes": True}
    except Exception as e:
        pass
    return {"reponse": "⚠️ IA vision indisponible momentanément. Veuillez réessayer.", "source": "Local", "succes": False}

def reponse_ia_photo(question, image_b64, plan=None):
    """Analyse d'une photo d'exercice.

    Ordre choisi pour la rapidité ET la fiabilité :
      1. Groq Vision  (multimodal, rapide, clé déjà configurée)
      2. Gemini Vision (multimodal, clé /etc/secrets)
      3. OVH Qwen2.5-VL (gratuit, sans clé)
    Chaque moteur a un délai court et l'ensemble ne dépasse jamais ~55 s
    (le worker gunicorn est coupé à 120 s). Aucune exception ne remonte :
    l'élève reçoit toujours une réponse lisible.
    """
    q = question or "Décris cette image et explique en détail ce qui est écrit. C'est un exercice d'élève."
    debut = time.time()
    echeance = debut + 55.0
    essayes = []

    def _essayer(nom, appel):
        if time.time() > echeance:
            essayes.append(nom + ":temps")
            return None
        t0 = time.time()
        try:
            ok, text, src = appel()
            if ok and text:
                print("[photo] OK %s (%.1fs) -> %s" % (nom, time.time() - t0, src), flush=True)
                return {"reponse": text, "source": src, "succes": True}
            essayes.append("%s:echec" % nom)
        except Exception as ex:
            print("[photo] %s en erreur : %s" % (nom, str(ex)[:160]), flush=True)
            essayes.append("%s:erreur" % nom)
        return None

    if cle_api("GROQ_API_KEY"):
        r = _essayer("groq", lambda: get_groq_vision(q, image_b64))
        if r: r["moteurs"] = essayes; return r
    if cle_api("GEMINI_API_KEY"):
        r = _essayer("gemini", lambda: _gemini_vision(q, image_b64, max_tokens=OVH_AI_MAX_TOKENS,
                                                      temperature=0.3, timeout=15, echeance=echeance))
        if r: r["moteurs"] = essayes; return r
    r = _essayer("ovh-vl", lambda: get_iou_ai_vision(q, image_b64, max_tokens=OVH_AI_MAX_TOKENS, temperature=0.3))
    if r: r["moteurs"] = essayes; return r

    print("[photo] aucun moteur disponible : " + ", ".join(essayes), flush=True)
    return {"reponse": "⚠️ La correction photo est momentanément indisponible. Réessaie dans quelques instants.",
            "source": "Local", "succes": False, "moteurs": essayes}


# ─── Moteurs de traduction (gratuits, sans clé) ───
_TRAD_CODES = {
    "fr": "fr", "en": "en", "es": "es", "pt": "pt", "ar": "ar", "de": "de",
    "it": "it", "ru": "ru", "zh": "zh-CN", "ja": "ja", "hi": "hi",
    "tr": "tr", "nl": "nl", "wo": "wo",
}


DEEPL_API_KEY = os.environ.get("DEEPL_API_KEY", "").strip()
TRAD_EMAIL = os.environ.get("TRAD_EMAIL", "ecolemax.app@gmail.com")

# Coordonnées de l'établissement (valeurs par défaut persistantes, modifiables depuis le dashboard)
NUM_WAVE_DEFAUT = "+221 77 306 97 71"
NUM_ORANGE_DEFAUT = "+221 76 728 39 59"
MARCHAND_DEFAUT = "ÉcoleMax / SYCHEIKHCORP"


def _nettoyer_traduction(trad, source):
    """Retire les préfixes et commentaires que les modèles ajoutent parfois."""
    t = (trad or "").strip()
    # blocs de réflexion éventuels
    for marque in ("<｜end▁of▁thinking｜>", "</thinking>"):
        if marque in t:
            t = t.split(marque)[-1]
    lignes = [l.strip() for l in t.splitlines() if l.strip()]
    prefixes = (
        "voici la traduction", "traduction :", "traduction:", "la traduction est",
        "en anglais :", "en espagnol :", "en arabe :", "en portugais :",
        "here is the translation", "translation:", "traducción:", "tradução:",
        "c'est la traduction", "note :", "note:",
    )
    if len(lignes) > 1 and lignes[-1].lower().startswith(prefixes):
        lignes = lignes[:-1]
    if lignes:
        prem = lignes[0]
        bas = prem.lower()
        if bas.startswith(prefixes) and ":" in prem:
            prem = prem.split(":", 1)[1].strip()
            lignes[0] = prem
    t = "\n".join([l for l in lignes if l])
    t = t.strip()
    while len(t) > 1 and t[0] in "\"'«\u201c" and t[-1] in "\"'»\u201d":
        t = t[1:-1].strip()
    # si le modèle recopie la source, on rejette
    if t.strip().lower() == (source or "").strip().lower():
        return ""
    return t


def _trad_gtx(texte, src, dst):
    """Google Translate (points d'accès publics) — plusieurs variantes."""
    variantes = [
        ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=%s&tl=%s&dt=t&q=%s", "Mozilla/5.0"),
        ("https://clients5.google.com/translate_a/single?client=dict-chrome-ex&sl=%s&tl=%s&dt=t&q=%s", "Mozilla/5.0"),
        ("https://translate.googleapis.com/translate_a/single?client=dict-chrome-ex&sl=%s&tl=%s&dt=t&q=%s", "Mozilla/5.0"),
        ("https://translate.google.com/translate_a/single?client=gtx&sl=%s&tl=%s&dt=t&q=%s", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
        ("https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=%s&tl=%s&q=%s", "Mozilla/5.0"),
    ]
    for gabarit, ua in variantes:
        try:
            url = gabarit % (src, dst, urllib.parse.quote(texte[:1500]))
            req = urllib.request.Request(url)
            req.add_header("User-Agent", ua)
            req.add_header("Accept", "*/*")
            with urllib.request.urlopen(req, timeout=8) as resp:
                d = json.loads(resp.read().decode())
            if isinstance(d, dict):
                txt = d.get("sentences") and "".join(x.get("trans", "") for x in d["sentences"]) or ""
            elif isinstance(d[0], str):
                txt = d[0]
            else:
                txt = "".join(p[0] for p in d[0] if p and p[0])
            if txt.strip():
                return True, txt.strip(), "Google"
        except Exception:
            continue
    return False, "", "Google"


def _trad_mymemory(texte, src, dst):
    """MyMemory — quota élargi grâce au paramètre de= (adresse de contact)."""
    url = ("https://api.mymemory.translated.net/get?q=%s&langpair=%s|%s&de=%s"
           % (urllib.parse.quote(texte[:450]), src, dst, urllib.parse.quote(os.environ.get("TRAD_EMAIL") or reglage_get("TRAD_EMAIL", TRAD_EMAIL))))
    try:
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "Mozilla/5.0")
        with urllib.request.urlopen(req, timeout=8) as resp:
            d = json.loads(resp.read().decode())
        txt = (d.get("responseData") or {}).get("translatedText", "") or ""
        if txt and "MYMEMORY WARNING" not in txt.upper() and "QUERY LENGTH LIMIT" not in txt.upper():
            return True, txt.strip(), "MyMemory"
    except Exception:
        pass
    return False, "", "MyMemory"


def _trad_deepl(texte, src, dst):
    """DeepL — activé si DEEPL_API_KEY est défini (gratuit : 500 000 caractères/mois)."""
    if not cle_api("DEEPL_API_KEY"):
        return False, "", "DeepL"
    base = ("https://api-free.deepl.com" if cle_api("DEEPL_API_KEY").endswith(":fx")
            else "https://api.deepl.com")
    # DeepL attend ZH (et non zh-CN) ; on normalise le code cible
    cible = {"zh-CN": "ZH", "zh": "ZH", "pt-BR": "PT-BR", "pt": "PT-PT"}.get(dst, dst.upper())
    corps = urllib.parse.urlencode({
        "text": texte[:4000],
        "source_lang": src.upper(),
        "target_lang": cible,
    }).encode()
    try:
        req = urllib.request.Request(base + "/v2/translate", data=corps, method="POST")
        req.add_header("Authorization", "DeepL-Auth-Key " + cle_api("DEEPL_API_KEY"))
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        with urllib.request.urlopen(req, timeout=10) as resp:
            d = json.loads(resp.read().decode())
        txt = d["translations"][0]["text"]
        if txt:
            return True, txt, "DeepL"
    except Exception:
        pass
    return False, "", "DeepL"


def _trad_libretranslate(texte, src, dst):
    """LibreTranslate — instances publiques (secours)."""
    for base in ("https://libretranslate.de", "https://translate.argosopentech.com",
                 "https://lt.vern.cc"):
        try:
            corps = urllib.parse.urlencode({
                "q": texte[:1500], "source": src, "target": dst, "format": "text"
            }).encode()
            req = urllib.request.Request(base + "/translate", data=corps, method="POST")
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            with urllib.request.urlopen(req, timeout=8) as resp:
                d = json.loads(resp.read().decode())
            txt = d.get("translatedText", "")
            if txt and txt.strip() and "error" not in str(txt).lower():
                return True, txt.strip(), "LibreTranslate"
        except Exception:
            continue
    return False, "", "LibreTranslate"


def reponse_traduction(texte, langue, plan=None):
    texte = (texte or "").strip()[:1500]
    if not texte:
        return {"reponse": "", "langue": langue, "source": "Local", "succes": False}

    src = "fr"
    dst = _TRAD_CODES.get(langue, langue)

    # 1) dictionnaire local instantané (mots et expressions courantes)
    loc = traduction_locale(texte, langue)
    if loc:
        return {"reponse": loc, "langue": langue, "source": "Local", "succes": True, "cache": True}

    # 2) cache
    hit = ai_cache_get("trad", texte, langue)
    if hit:
        return {"reponse": hit, "langue": langue, "source": "Cache", "succes": True, "cache": True}

    # 3) moteurs de traduction dédiés (rapides, sans clé)
    moteurs = []
    if cle_api("DEEPL_API_KEY"):
        moteurs.append(("deepl", _trad_deepl))
    moteurs += [("google", _trad_gtx), ("mymemory", _trad_mymemory),
                ("libretranslate", _trad_libretranslate)]
    for nom, fn in moteurs:
        try:
            ok, txt, src_nom = fn(texte, src, dst)
            if ok and txt:
                ai_cache_set("trad", texte, txt, langue)
                return {"reponse": txt, "langue": langue, "source": src_nom, "succes": True}
        except Exception:
            pass

    # 4) IA en dernier recours
    nom_langue = {
        "fr": "français", "en": "anglais", "es": "espagnol", "pt": "portugais",
        "ar": "arabe", "de": "allemand", "zh": "mandarin", "hi": "hindi",
        "ru": "russe", "ja": "japonais", "wo": "wolof", "it": "italien", "tr": "turc",
    }.get(langue, langue)
    prompt = "Traduis en " + nom_langue + ". Réponds uniquement par la traduction :\n" + texte
    sys_trad = "Tu es un traducteur professionnel. Tu réponds uniquement par la traduction demandée."
    try:
        mt = min(1800, max(400, len(texte) * 3))
        ok, trad, src_nom = ai_smart(prompt, max_tokens=mt, temperature=0.0,
                                     timeout=12, system=sys_trad)
        if ok and trad:
            trad = _nettoyer_traduction(trad, texte)
            ai_cache_set("trad", texte, trad, langue)
            return {"reponse": trad, "langue": langue, "source": src_nom, "succes": True}
    except Exception:
        pass

    # dernier recours : on renvoie le texte original plutôt qu'un message d'erreur
    return {"reponse": texte, "langue": langue, "source": "Original",
            "succes": False, "note": "traduction automatique indisponible"}


# ─── Flask App ───
# Import des données seeds (528 exercices, 720 quiz)
from data_seed import EXERCICES as SEED_EXERCICES, QUIZ as SEED_QUIZ
from flask import Flask, request, jsonify, send_file, Response

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10MB max par requête

def get_user_by_token(req):
    auth = req.headers.get("Authorization","")
    if not auth.startswith("Bearer "): return None
    token = auth[7:]
    payload = jwt_decode(token)
    if not payload: return None
    c = db()
    u = c.execute("SELECT * FROM users WHERE id=?", (payload["uid"],)).fetchone()
    c.close()
    if u is not None and (u["role"] or "") == "bloque":
        # Un élève bloqué par l'administration perd immédiatement l'accès,
        # même s'il possède encore un jeton valide.
        return None
    return u


# ============================================================
#  CORS — indispensable pour l'APK (origine file:// → "null")
# ============================================================
_MIMES_COMPRESSIBLES = ("text/", "application/javascript", "application/json",
                        "application/manifest+json", "image/svg+xml", "application/xml")


@app.after_request
def _perf_gzip(resp):
    """Compresse les réponses texte (HTML, JS, JSON) : pages 3 à 6 fois plus légères."""
    try:
        if resp.status_code >= 400 or resp.direct_passthrough:
            return resp
        if resp.headers.get("Content-Encoding") or request.method == "HEAD":
            return resp
        if "gzip" not in (request.headers.get("Accept-Encoding") or "").lower():
            return resp
        ct = (resp.headers.get("Content-Type") or "").lower()
        if not ct.startswith(_MIMES_COMPRESSIBLES):
            return resp
        data = resp.get_data()
        if len(data) < 700:
            return resp
        comp = gzip.compress(data, compresslevel=6)
        if len(comp) >= len(data):
            return resp
        resp.set_data(comp)
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Content-Length"] = str(len(comp))
        varier = resp.headers.get("Vary", "")
        if "Accept-Encoding" not in varier:
            resp.headers["Vary"] = (varier + ", Accept-Encoding").strip(", ")
    except Exception:
        pass
    return resp


@app.after_request
def _add_cors(resp):
    # Les en-tetes reellement demandes par le navigateur/WebView sont renvoyes
    # tels quels : sans cela, un en-tete maison (X-Client, X-App-Version ajoutes
    # par app.js) faisait echouer le preflight CORS et bloquait TOUTES les
    # requetes de l'APK (origine file:// -> "null"), inscription et connexion
    # comprises.
    _demandes = (request.headers.get("Access-Control-Request-Headers") or "").strip()
    _base = ["Content-Type", "Authorization", "X-Admin-Password", "X-Requested-With",
             "X-Client", "X-App-Version", "Accept", "Origin"]
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = _demandes if _demandes else ", ".join(_base)
    resp.headers["Access-Control-Max-Age"] = "86400"
    resp.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
    return resp

@app.route("/api/<path:_p>", methods=["OPTIONS"])
def _cors_preflight(_p):
    return Response("", status=204)

@app.route("/health")
@app.route("/api/health")
def health():
    """État du serveur + durée de vie de l'instance (preuve qu'il ne dort pas)."""
    return jsonify({
        "status": "ok",
        "service": "ecolemax",
        "version": VERSION_APP,
        "build": BUILD_APP,
        "cache_tag": CACHE_TAG,
        "time": now(),
        "uptime_s": int(time.time() - DEMARRE_A),
        "uptime_h": round((time.time() - DEMARRE_A) / 3600.0, 2),
        "keepalive": etat_veille(),
        "admin_mdp_source": _source_mot_de_passe_admin(),
        "admin_mdp_verrouille": True,
        "admin_mdp_empreinte": ADMIN_MDP_EMPREINTE[:12],
        "admin_env_ignores": _admin_env_ignores(),
        "sauvegarde": _SAUVEGARDE.etat() if "_SAUVEGARDE" in globals() else None,
        "ia": ia_etat(),
    })


@app.route("/api/ping")
def api_ping():
    """Ping ultra-léger : sert aux moniteurs externes pour garder le serveur éveillé."""
    return Response("pong", mimetype="text/plain")

# ─── Serveur de fichiers statiques ───
PROJET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "projet")

@app.route("/")
@app.route("/index.html")
def index():
    return serve_html("index.html")

@app.route("/app")
@app.route("/app.html")
def app_html():
    return serve_html("app.html")

@app.route("/dashboard")
@app.route("/dashboard.html")
def dashboard():
    return serve_html("dashboard.html")

@app.route("/telecharger")
@app.route("/telecharger.html")
@app.route("/download")
def telecharger():
    return serve_html("telecharger.html")

@app.route("/tester")
@app.route("/tester.html")
def tester():
    return serve_html("tester.html")

@app.route("/securite")
@app.route("/securite.html")
def securite():
    return serve_html("securite.html")

@app.route("/manifest.webmanifest")
@app.route("/manifest.json")
def manifeste_pwa():
    """Manifeste PWA (installable sur Android/iOS) — servi depuis projet/pwa/manifest.json."""
    fp = os.path.join(PROJET_DIR, "pwa", "manifest.json")
    if not os.path.isfile(fp):
        return Response('{"name":"EcoleMax","short_name":"EcoleMax","start_url":"/"}',
                        mimetype="application/manifest+json")
    with open(fp, "r", encoding="utf-8") as f:
        contenu = f.read()
    return Response(contenu, mimetype="application/manifest+json")

@app.route("/EcoleMax.aab")
def download_aab():
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "EcoleMax.aab")
    if not os.path.isfile(fp):
        return Response("AAB non disponible", status=404)
    return send_file(fp, mimetype="application/octet-stream",
                     as_attachment=True, download_name="EcoleMax.aab")

APK_CANDIDATS = ("EcoleMax.apk",)   # repli si aucun EcoleMax-x.y.z.apk n'est present


def apk_le_plus_recent():
    """Retourne (chemin, "x.y.z") du PLUS RECENT EcoleMax-x.y.z.apk du dossier.

    Avant, l'ordre etait fige ("EcoleMax-1.0.3.apk" en premier) : des qu'une
    nouvelle version sortait, /EcoleMax.apk continuait de servir l'ancienne.
    Ici on lit les versions et on sert la plus elevee ; EcoleMax.apk sert de repli.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    meilleur = None
    try:
        for nom in os.listdir(base):
            m = re.match(r"^EcoleMax-(\d+)\.(\d+)\.(\d+)\.apk$", nom)
            if not m:
                continue
            fp = os.path.join(base, nom)
            if not os.path.isfile(fp):
                continue
            v = tuple(int(x) for x in m.groups())
            if meilleur is None or v > meilleur[0]:
                meilleur = (v, fp, "%d.%d.%d" % v)
    except Exception:
        meilleur = None
    if meilleur:
        return meilleur[1], meilleur[2]
    repli = os.path.join(base, "EcoleMax.apk")
    return (repli if os.path.isfile(repli) else None), ""


@app.route("/EcoleMax.apk")
def apk():
    """Sert toujours la derniere version de l'application."""
    fp, _v = apk_le_plus_recent()
    if not fp:
        return Response("APK indisponible", status=404)
    rep = send_file(fp, mimetype="application/vnd.android.package-archive",
                    as_attachment=True, download_name="EcoleMax.apk")
    rep.headers["Cache-Control"] = "no-cache, max-age=0"
    return rep

@app.route("/favicon.ico")
def favicon():
    fp = os.path.join(PROJET_DIR, "favicon.ico")
    if os.path.exists(fp):
        return send_file(fp)
    return Response(status=404)

# Route catch-all pour tous les fichiers statiques (CSS, JS, assets, images)
@app.route("/static/<path:filename>")
@app.route("/css/<path:filename>")
@app.route("/js/<path:filename>")
@app.route("/assets/<path:filename>")
@app.route("/pwa/<path:filename>")
@app.route("/qr/<path:filename>")
@app.route("/<path:filename>")  # Route racine pour fichiers statiques JS/CSS
def static_files(filename):
    # Chercher dans plusieurs dossiers
    for sub in ["", "css", "js", "assets", "pwa", "qr", "outils", "telechargements"]:
        fp = os.path.join(PROJET_DIR, sub, filename) if sub else os.path.join(PROJET_DIR, filename)
        if os.path.isfile(fp):
            # Détecter le type MIME
            ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
            mime = {
                "css": "text/css", "js": "application/javascript",
                "html": "text/html", "png": "image/png", "jpg": "image/jpeg",
                "jpeg": "image/jpeg", "svg": "image/svg+xml", "ico": "image/x-icon",
                "json": "application/json", "webmanifest": "application/manifest+json",
                "woff": "font/woff", "woff2": "font/woff2", "ttf": "font/ttf",
            }.get(ext, "application/octet-stream")
            rep = send_file(fp, mimetype=mime, conditional=True)
            v = (request.args.get("v") or "").strip()
            if ext in ("js", "css"):
                if v and v == CACHE_TAG:
                    # URL versionnée (?v=cache_tag) : contenu immuable -> cache long
                    rep.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                else:
                    rep.headers["Cache-Control"] = "no-cache, must-revalidate, max-age=0"
                rep.headers["X-EcoleMax-Cache"] = CACHE_TAG
            elif ext in ("png", "jpg", "jpeg", "svg", "ico", "woff", "woff2", "ttf", "webp"):
                rep.headers["Cache-Control"] = "public, max-age=604800, stale-while-revalidate=86400"
            elif ext in ("html", "htm"):
                rep.headers["Cache-Control"] = "public, max-age=60, must-revalidate"
            return rep
    return Response("404 Not Found", status=404)

# ── Anti-cache / service worker ───────────────────────────────────────────────
# Une version de page est désormais injectée dans chaque réponse HTML :
#   • l'ancien service worker (PWA) est désinscrit et tous ses caches sont vidés
#     par un script en ligne, sans que l'élève touche aux réglages du navigateur ;
#   • les URL des scripts/feuilles de style reçoivent ?v=<cache_tag> pour forcer
#     le rechargement ;
#   • /sw.js sert un service worker « auto-destructeur » versionné (il vide les
#     caches, se désinscrit, puis recharge l'onglet).
VERSION_APP = "2.6.7"
BUILD_APP = "v8-2026-12-25"
CACHE_TAG = "%s-%s" % (VERSION_APP, BUILD_APP.split("-")[0])   # ex. 2.6.1-v7

_SCRIPT_ANTI_CACHE = (
    '<script id="ecolemax-anti-cache">/* %s */'
    '(function(){try{if(navigator.serviceWorker){navigator.serviceWorker.getRegistrations()'
    '.then(function(rs){rs.forEach(function(r){try{r.unregister()}catch(e){}})}).catch(function(){})}}catch(e){}'
    'try{if(window.caches){caches.keys().then(function(ks){ks.forEach(function(k){try{caches.delete(k)}catch(e){}})})'
    '.catch(function(){})}}catch(e){}})();</script>'
) % CACHE_TAG

SW_JS = """/* EcoleMax %s — service worker auto-destructeur (anti-cache).
   Il supprime TOUS les caches de l'origine, se desinscrit, puis recharge l'onglet :
   tout le monde recoit la page et le script de la version en cours. */
var CACHE_TAG = "%s";
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (ev) {
  ev.waitUntil((async function () {
    try { var ks = await caches.keys(); await Promise.all(ks.map(function (k) { return caches.delete(k); })); } catch (e) {}
    try { await self.registration.unregister(); } catch (e) {}
    try {
      var cs = await self.clients.matchAll({ type: "window" });
      cs.forEach(function (c) { try { c.navigate(c.url); } catch (e) {} });
    } catch (e) {}
  })());
});
self.addEventListener("fetch", function () { /* aucun cache : le reseau repond toujours */ });
"""


@app.route("/sw.js")
def service_worker():
    """Service worker versionne : vide les caches puis se desinscrit."""
    rep = Response(SW_JS % (VERSION_APP, CACHE_TAG), mimetype="application/javascript")
    rep.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
    rep.headers["Service-Worker-Allowed"] = "/"
    return rep


@app.route("/api/version")
def api_version():
    """Version de l'application et jeton de cache (verification anti-cache)."""
    return jsonify({"version": VERSION_APP, "build": BUILD_APP, "cache_tag": CACHE_TAG})


_HTML_CACHE = {}
_HTML_LOCK = threading.Lock()


def _construire_html(filename):
    """Construit le HTML final (injection API, anti-cache, version des scripts)."""
    fp = os.path.join(PROJET_DIR, filename)
    if not os.path.isfile(fp):
        return None
    with open(fp, "r", encoding="utf-8") as f:
        content = f.read()
    # Garde-fou domaine : toute adresse *.koyeb.app renvoie 404 (aucun service actif)
    # -> on force le domaine officiel ecolemax.onrender.com dans les pages servies.
    if "koyeb.app" in content:
        content = re.sub(r"[a-z0-9-]+\.koyeb\.app", "ecolemax.onrender.com", content)
    # Injecter l'URL API absolute — gère plusieurs formats
    api_url = request.host_url.rstrip("/")
    # Format 1: const API = window.__ECOLEMAX_API__ || "";
    content = content.replace(
        'const API = window.__ECOLEMAX_API__ || "";',
        f'const API = window.__ECOLEMAX_API__ || "{api_url}";'
    )
    # Format 2: const API="";
    content = content.replace(
        'const API="";',
        f'const API="{api_url}";'
    )
    # Format 3: const API = "";
    content = content.replace(
        'const API = "";',
        f'const API = "{api_url}";'
    )
    # Corriger s.categorie → s.description (sujets table n'a pas categorie)
    content = content.replace("s.categorie", "s.description")
    # Page de téléchargement : afficher la taille RÉELLE de l'APK servi
    if filename == "telecharger.html":
        try:
            import re as _re
            _base = os.path.dirname(os.path.abspath(__file__))
            _fp_apk, _v_apk = apk_le_plus_recent()
            if _fp_apk:
                _ko = int(round(os.path.getsize(_fp_apk) / 1024.0))
                content = _re.sub(
                    r'<p class="info">Version [^<]*</p>',
                    '<p class="info">Version %s &middot; %d Ko &middot; Android 6 → Android 16 '
                    '(signature v1+v2+v3, build Gradle)</p>' % (_v_apk or "1.0.4", _ko),
                    content, count=1)
        except Exception:
            pass
    # Anti-cache : version dans l'URL des scripts et feuilles de style locales
    try:
        import re as _re3
        content = _re3.sub(r'((?:src|href)=")([A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-]+)*\.(?:js|css))(")',
                           lambda m: m.group(1) + m.group(2) + "?v=" + CACHE_TAG + m.group(3),
                           content)
    except Exception:
        pass
    # Anti-cache : script qui desinscrit l'ancien service worker et vide ses caches
    if "ecolemax-anti-cache" not in content:
        if "</head>" in content:
            content = content.replace("</head>", "  " + _SCRIPT_ANTI_CACHE + "\n</head>", 1)
        else:
            content = _SCRIPT_ANTI_CACHE + "\n" + content
    return content


def serve_html(filename):
    """Sert une page HTML : contenu mis en cache mémoire, ETag et 304."""
    fp = os.path.join(PROJET_DIR, filename)
    try:
        st = os.stat(fp)
    except OSError:
        return Response("404 Not Found", status=404, mimetype="text/html")
    cle = (filename, st.st_mtime_ns, st.st_size, request.host, request.scheme, CACHE_TAG)
    with _HTML_LOCK:
        entree = _HTML_CACHE.get(cle)
    if entree is None:
        contenu = _construire_html(filename)
        if contenu is None:
            return Response("404 Not Found", status=404, mimetype="text/html")
        etag = '"%s"' % hashlib.sha1(contenu.encode("utf-8", "ignore")).hexdigest()[:20]
        entree = (contenu, etag)
        with _HTML_LOCK:
            if len(_HTML_CACHE) > 40:
                _HTML_CACHE.clear()
            _HTML_CACHE[cle] = entree
    contenu, etag = entree
    inm = (request.headers.get("If-None-Match") or "").strip()
    if inm and inm in (etag, "W/" + etag):
        rep = Response(status=304)
        rep.headers["ETag"] = etag
        rep.headers["Cache-Control"] = "public, max-age=60, must-revalidate"
        rep.headers["X-EcoleMax-Cache"] = CACHE_TAG
        return rep
    rep = Response(contenu, mimetype="text/html; charset=utf-8")
    rep.headers["ETag"] = etag
    rep.headers["Cache-Control"] = "public, max-age=60, must-revalidate"
    rep.headers["X-Content-Type-Options"] = "nosniff"
    rep.headers["X-EcoleMax-Cache"] = CACHE_TAG
    return rep

@app.route("/api/plans")
def api_plans():
    c = db()
    rows = c.execute("SELECT * FROM plans ORDER BY prix").fetchall()
    c.close()
    # ordre officiel : essai gratuit puis du moins cher au plus cher ;
    # tranche_montant permet au site et à l'app d'afficher « payable en N fois »
    ordre = {code: i for i, code in enumerate(PLANS_ORDRE)}
    plans = []
    for r in rows:
        plans.append(_plan_json(r))
    plans.sort(key=lambda p: (0 if p["code"] == "gratuit" else 1,
                              ordre.get(p["code"], 99), p["prix"] or 0))
    rep = jsonify(plans)
    rep.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    return rep

@app.route("/api/subjects")
def api_subjects():
    c = db()
    rows = c.execute("SELECT * FROM sujets ORDER BY ordre").fetchall()
    c.close()
    rep = jsonify([dict(r) for r in rows])
    rep.headers["Cache-Control"] = "public, max-age=600, stale-while-revalidate=1200"
    return rep

@app.route("/api/content")
def api_content():
    c = db()
    sujets = c.execute("SELECT * FROM sujets ORDER BY ordre").fetchall()
    cours = c.execute("SELECT * FROM cours ORDER BY sujet_code, titre").fetchall()
    c.close()
    rep = jsonify({"sujets":[dict(s) for s in sujets], "cours":[dict(c) for c in cours]})
    rep.headers["Cache-Control"] = "public, max-age=600, stale-while-revalidate=1200"
    return rep

@app.route("/api/languages")
def api_languages():
    rep = jsonify({"langues":[
        {"code":"fr","nom":"Français","emoji":"🇫🇷"},
        {"code":"en","nom":"Anglais","emoji":"🇬🇧"},
        {"code":"es","nom":"Espagnol","emoji":"🇪🇸"},
        {"code":"pt","nom":"Portugais","emoji":"🇵🇹"},
        {"code":"ar","nom":"Arabe","emoji":"🇸🇦"},
        {"code":"de","nom":"Allemand","emoji":"🇩🇪"},
        {"code":"zh","nom":"Mandarin","emoji":"🇨🇳"},
        {"code":"hi","nom":"Hindi","emoji":"🇮🇳"},
        {"code":"ru","nom":"Russe","emoji":"🇷🇺"},
        {"code":"ja","nom":"Japonais","emoji":"🇯🇵"},
    ]})
    rep.headers["Cache-Control"] = "public, max-age=3600"
    return rep

def _parse_options(question, options_json, reponse):
    """Retourne (question_nettoyee, liste_options, index_correct)."""
    import json as _j
    import re as _re2
    q = question or ""
    opts = []
    if options_json:
        try:
            o = _j.loads(options_json)
            if isinstance(o, list) and len(o) >= 2:
                opts = [str(x) for x in o]
        except Exception:
            opts = []
    if not opts:
        # ancien format écrit dans l'énoncé : "... [a/b/c/d]"
        m = _re2.search(r"\[(.+?)\]\s*$", q)
        if m:
            raw = m.group(1)
            sep = "/" if "/" in raw else "|"
            opts = [x.strip() for x in raw.split(sep) if x.strip()]
            q = q[:m.start()].strip()
    idx = -1
    if opts:
        rep = str(reponse) if reponse is not None else ""
        if rep in opts:
            idx = opts.index(rep)
    return q, opts, idx

@app.route("/api/exercises")
def api_exercises():
    sujet = request.args.get("sujet","")
    niveau = request.args.get("niveau","")
    difficulte = request.args.get("difficulte","")
    limite = request.args.get("limite","")
    try:
        limite_i = int(limite) if limite else 20
    except Exception:
        limite_i = 20
    limite_i = max(1, min(limite_i, 200))
    c = db()
    q = "SELECT * FROM exercises WHERE 1=1"
    params = []
    if sujet: q += " AND sujet_code=?"; params.append(sujet)
    if niveau and niveau != "Tous": q += " AND niveau=?"; params.append(niveau)
    if difficulte: q += " AND difficulte=?"; params.append(difficulte)
    q += " ORDER BY RANDOM() LIMIT ?"
    params.append(limite_i)
    rows = c.execute(q, params).fetchall()
    total = c.execute("SELECT COUNT(*) FROM exercises WHERE 1=1" + (
        " AND sujet_code=?" if sujet else "") + (
        " AND niveau=?" if niveau and niveau != "Tous" else ""),
        ([sujet] if sujet else []) + ([niveau] if niveau and niveau != "Tous" else [])).fetchone()[0]
    c.close()
    import json as _json
    result = []
    for r in rows:
        ex = dict(r)
        question, opts, idx = _parse_options(
            ex.get("question",""), ex.get("options",""), ex.get("reponse",""))
        ex["question"] = question
        ex["options"] = _json.dumps(opts, ensure_ascii=False)
        ex["bonne_index"] = idx
        result.append(ex)
    return jsonify({"exercices": result, "total": total})

@app.route("/api/quiz")
def api_quiz():
    categorie = request.args.get("categorie","")
    difficulte = request.args.get("difficulte","")
    limite = request.args.get("limite","")
    try:
        limite_i = int(limite) if limite else 10
    except Exception:
        limite_i = 10
    limite_i = max(1, min(limite_i, 100))
    c = db()
    q = "SELECT * FROM quiz WHERE 1=1"
    params = []
    if categorie: q += " AND categorie=?"; params.append(categorie)
    if difficulte: q += " AND difficulte=?"; params.append(difficulte)
    q += " ORDER BY RANDOM() LIMIT ?"
    params.append(limite_i)
    rows = c.execute(q, params).fetchall()
    c.close()
    import json as _json2
    result = []
    for r in rows:
        qz = dict(r)
        idx = int(qz.get("reponse") or 0)
        # Cas 1 : options stockées (contenu récent)
        opts = []
        if qz.get("options"):
            try:
                o = _json2.loads(qz["options"])
                if isinstance(o, list) and len(o) >= 2:
                    opts = [str(x) for x in o]
            except Exception:
                opts = []
        if not opts:
            # Cas 2 : ancien format → reconstituer à partir de l'explication
            correct = (qz.get("explication") or "").strip() or "Réponse"
            pool = ["Aucune de ces réponses", "Toutes ces réponses", "Ne sait pas",
                    "Cette notion n'existe pas", "Réponse non déterminée"]
            pool = [p for p in pool if p != correct][:3]
            opts = [correct] + pool
            idx = 0
        if idx < 0 or idx >= len(opts):
            idx = 0
        qz["options"] = _json2.dumps(opts, ensure_ascii=False)
        qz["bonne_index"] = idx
        qz["reponse"] = idx
        result.append(qz)
    c2 = db()
    cond = " WHERE 1=1"
    par = []
    if categorie:
        cond += " AND categorie=?"
        par.append(categorie)
    if difficulte:
        cond += " AND difficulte=?"
        par.append(difficulte)
    total = c2.execute("SELECT COUNT(*) FROM quiz" + cond, par).fetchone()[0]
    c2.close()
    return jsonify({"quiz": result, "total": total})

@app.route("/api/quiz/universel")
def api_quiz_universel():
    """Quiz universel : tirage équilibré dans TOUTES les matières et tous les niveaux.

    Sert la session « Quiz universel » de l'application et du site : quelle que
    soit la matière de l'élève, il reçoit un mélange de questions variées.
    """
    import json as _json3
    try:
        limite_i = int(request.args.get("limite", 10) or 10)
    except Exception:
        limite_i = 10
    limite_i = max(1, min(limite_i, 50))
    par_categorie = request.args.get("par_categorie", "1") == "1"
    c = db()
    try:
        cats = [r["categorie"] for r in c.execute(
            "SELECT DISTINCT categorie FROM quiz WHERE categorie IS NOT NULL AND categorie<>''").fetchall()]
    except Exception:
        cats = []
    rows = []
    if par_categorie and cats:
        random.shuffle(cats)
        par_cat = max(1, limite_i // max(1, len(cats)))
        for cat in cats:
            if len(rows) >= limite_i:
                break
            rows.extend(c.execute(
                "SELECT * FROM quiz WHERE categorie=? ORDER BY RANDOM() LIMIT ?",
                (cat, par_cat)).fetchall())
    if len(rows) < limite_i:
        deja = [r["id"] for r in rows]
        reste = limite_i - len(rows)
        if deja:
            marques = ",".join("?" * len(deja))
            rows.extend(c.execute("SELECT * FROM quiz WHERE id NOT IN (%s) ORDER BY RANDOM() LIMIT ?" % marques,
                                  deja + [reste]).fetchall())
        else:
            rows.extend(c.execute("SELECT * FROM quiz ORDER BY RANDOM() LIMIT ?", (reste,)).fetchall())
    random.shuffle(rows)
    total = c.execute("SELECT COUNT(*) FROM quiz").fetchone()[0]
    c.close()
    result = []
    for r in rows:
        qz = dict(r)
        idx = int(qz.get("reponse") or 0)
        opts = []
        if qz.get("options"):
            try:
                o = _json3.loads(qz["options"])
                if isinstance(o, list) and len(o) >= 2:
                    opts = [str(x) for x in o]
            except Exception:
                opts = []
        if not opts:
            correct = (qz.get("explication") or "").strip() or "Réponse"
            pool = ["Aucune de ces réponses", "Toutes ces réponses", "Ne sait pas",
                    "Cette notion n'existe pas", "Réponse non déterminée"]
            pool = [x for x in pool if x != correct][:3]
            opts = [correct] + pool
            idx = 0
        if idx < 0 or idx >= len(opts):
            idx = 0
        qz["options"] = _json3.dumps(opts, ensure_ascii=False)
        qz["bonne_index"] = idx
        qz["reponse"] = idx
        result.append(qz)
    return jsonify({"quiz": result, "total": total, "universel": True,
                    "categories": len(set(q.get("categorie") for q in result))})


def _sauvegarde_immediate(raison=""):
    """Pousse tout de suite les donnees des eleves vers GitHub (non bloquant).

    Le disque Render est ephemere : sans cette sauvegarde immediate, un
    redeploiement survenant dans les 2 minutes suivant une inscription
    effacerait le compte. Utilisee par l'inscription et l'activation."""
    try:
        _SAUVEGARDE.pousser_maintenant()
    except Exception as e:
        try:
            print("[sauvegarde] immediate impossible: %s" % e, flush=True)
        except Exception:
            pass


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    pseudo = normaliser_pseudo(data.get("pseudo",""))
    mdp = data.get("mot_de_passe","")
    email = data.get("email","").strip()
    niveau = data.get("niveau","Terminale")
    if len(pseudo) < 3: return jsonify({"erreur":"Pseudo trop court"}), 400
    if len(pseudo) > 30: return jsonify({"erreur":"Pseudo trop long (30 caractères max)"}), 400
    if len(mdp) < 8 or not re.search(r'[A-Za-z]', mdp) or not re.search(r'\d', mdp):
        return jsonify({"erreur":"Mot de passe : 8+ caractères, lettre + chiffre"}), 400
    c = db()
    if c.execute("SELECT id FROM users WHERE LOWER(pseudo)=LOWER(?)", (pseudo,)).fetchone():
        c.close()
        return jsonify({"erreur":"Ce pseudo est déjà pris (essaie une majuscule ou un chiffre en plus)"}), 409
    code_recup = "-".join([secrets.token_hex(2).upper() for _ in range(2)])
    canal = detecter_canal()
    try:
        demande = (data.get("canal") or "").lower()
    except Exception:
        demande = ""
    if canal == "app" or demande == "app":
        canal = "app"
    else:
        canal = "site"
    appareil = (request.headers.get("User-Agent", "") or "")[:180]
    try:
        c.execute("INSERT INTO users (pseudo,email,mot_de_passe,niveau,created_at,recovery_code,"
                  "canal,dernier_canal,appareil,derniere_activite) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (pseudo,email,hash_pass(mdp),niveau,now(),hash_pass(code_recup.replace("-","").upper()),
                   canal,canal,appareil,now()))
    except Exception:
        c.execute("INSERT INTO users (pseudo,email,mot_de_passe,niveau,created_at,recovery_code) VALUES (?,?,?,?,?,?)",
                  (pseudo,email,hash_pass(mdp),niveau,now(),hash_pass(code_recup.replace("-","").upper())))
    uid = c.execute("SELECT id FROM users WHERE pseudo=?", (pseudo,)).fetchone()["id"]
    c.execute("INSERT INTO sessions (token,user_id,expires_at,created_at) VALUES (?,?,?,?)",
              (jwt_create(uid),uid,datetime.datetime.now().isoformat(),now()))
    c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (uid,"Bienvenue sur ÉcoleMax !","Ton essai gratuit de 48 H est activé. IA illimitée. Bon apprentissage 🎓","system",0,now()))
    c.commit()
    c.close()
    log_sec(uid, "inscription", "Nouvel élève via " + canal)
    _sauvegarde_immediate("inscription")
    return jsonify({"ok":True,"token":jwt_create(uid),"user":{"id":uid,"pseudo":pseudo,"canal":canal},
                    "canal":canal,
                    "code_recuperation":code_recup,
                    "message":"Note ce code : il te permettra de recuperer ton compte si tu oublies ton mot de passe."})

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    pseudo = normaliser_pseudo(data.get("pseudo",""))
    mdp = data.get("mot_de_passe","")
    c = db()
    u = c.execute("SELECT * FROM users WHERE pseudo=?", (pseudo,)).fetchone()
    if not u and pseudo:
        u = c.execute("SELECT * FROM users WHERE LOWER(pseudo)=LOWER(?)", (pseudo,)).fetchone()
    if not u or not verify_pass(mdp, u["mot_de_passe"]):
        c.close()
        return jsonify({"erreur":"Identifiants invalides (vérifie le pseudo et le mot de passe)"}), 401
    if (u["role"] or "") == "bloque":
        c.close()
        log_sec(u["id"], "connexion_refusee", "Compte bloqué par l'administration")
        return jsonify({"erreur": "Ce compte a été bloqué par l'administration. "
                                  "Contacte le support ÉcoleMax pour le réactiver."}), 403
    # Sécurité : un ancien hachage (SHA-256 / MD5) est remplacé par du PBKDF2 salé au moment où
    # l'élève se connecte — il n'a rien à faire, son mot de passe ne change pas.
    try:
        if not est_hachage_moderne(u["mot_de_passe"]):
            c.execute("UPDATE users SET mot_de_passe=? WHERE id=?", (hash_pass(mdp), u["id"]))
            c.commit()
    except Exception:
        pass
    canal = detecter_canal()
    try:
        c.execute("UPDATE users SET dernier_canal=?, derniere_activite=?, last_login=? WHERE id=?",
                  (canal, now(), now(), u["id"]))
        c.commit()
    except Exception:
        pass
    c.close()
    log_sec(u["id"], "connexion", "Connexion élève (" + canal + ")")
    return jsonify({"ok":True,"token":jwt_create(u["id"]),
                    "user":{"id":u["id"],"pseudo":u["pseudo"],"canal":canal},"canal":canal})

@app.route("/api/me")
def api_me():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    p = plan_actif(u)
    c = db()
    usage = c.execute("SELECT * FROM usages WHERE user_id=? ORDER BY date DESC LIMIT 1", (u["id"],)).fetchone()
    nb_notif = c.execute("SELECT COUNT(*) FROM notifications WHERE (user_id=? OR user_id IS NULL) AND lu=0", (u["id"],)).fetchone()[0]
    nb_fav = c.execute("SELECT COUNT(*) FROM favoris WHERE user_id=?", (u["id"],)).fetchone()[0]
    c.close()
    return jsonify({"user":{"id":u["id"],"pseudo":u["pseudo"],"email":u["email"],"niveau":u["niveau"],"role":u["role"]},
                    "plan":p,"usage":dict(usage) if usage else None,
                    "notifications_non_lues":nb_notif,"favoris":nb_fav})


def _reponse_ia_http(r):
    """Réponse JSON d'un endpoint IA.

    Si la file d'attente est saturée, on renvoie quand même HTTP 200 avec
    {"occupe": true} + un en-tête Retry-After : le client réessaie
    automatiquement, au lieu de recevoir un 502 du proxy.
    """
    if isinstance(r, dict) and r.get("occupe"):
        resp = jsonify(r)
        resp.status_code = 200
        resp.headers["Retry-After"] = str(int(r.get("retry_apres", 4)))
        return resp
    return jsonify(r)


@app.route("/api/ai/ask", methods=["POST"])
def api_ai_ask():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    p = plan_actif(u)
    if not p: return jsonify({"erreur":"Essai gratuit de 48 h terminé"}), 402
    ok, msg = check_quota(u, p, "ia")
    if not ok: return jsonify({"erreur":msg}), 402
    data = request.get_json(silent=True) or {}
    q = data.get("question","").strip()
    image = data.get("image","")
    if not q and not image: return jsonify({"erreur":"Question ou photo vide"}), 400
    if image:
        r = reponse_ia_vision(q or "Décris et analyse cette image.", image, p)
    else:
        niveau = (data.get("niveau") or u["niveau"] or "").strip()
        matiere = (data.get("matiere") or "").strip()
        r = reponse_ia(q, p, niveau=niveau, matiere=matiere)
    update_usage(u["id"], "ia")
    touch_activite(u["id"])
    log_sec(u["id"], "ia_question", q[:100] if q else "[photo]")
    return _reponse_ia_http(r)

@app.route("/api/ai/photo", methods=["POST"])
def api_ai_photo():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    p = plan_actif(u)
    if not p: return jsonify({"erreur":"Essai gratuit de 48 h terminé"}), 402
    ok, msg = check_quota(u, p, "photo")
    if not ok: return jsonify({"erreur":msg}), 402
    data = request.get_json(silent=True) or {}
    img = data.get("image","")
    if not img or len(img) < 100: return jsonify({"erreur":"Image invalide"}), 400
    if len(img) > 8 * 1024 * 1024: return jsonify({"erreur":"Image trop grosse (max 8MB)"}), 400
    try:
        img_bytes = base64.b64decode(img, validate=True)
    except Exception:
        return jsonify({"erreur":"Image base64 invalide"}), 400
    if len(img_bytes) < 50: return jsonify({"erreur":"Image invalide"}), 400
    if not (img_bytes[:3] == b'\xff\xd8\xff' or img_bytes[:8] == b'\x89PNG\r\n\x1a\n' or img_bytes[:4] == b'RIFF' or img_bytes[:6] in (b'GIF87a', b'GIF89a')):
        return jsonify({"erreur":"Format d'image non supporté (JPEG/PNG/WebP/GIF)"}), 400
    q = data.get("question","")
    try:
        r = reponse_ia_photo(q, img, p)
    except Exception as ex:
        print("[photo] erreur : " + str(ex)[:200], flush=True)
        r = {"reponse": "⚠️ La correction photo est momentanément indisponible. Réessaie dans quelques instants.",
             "source": "Local", "succes": False}
    update_usage(u["id"], "photo")
    touch_activite(u["id"])
    try:
        log_sec(u["id"], "ia_photo", "Correction photo")
    except Exception:
        pass
    return jsonify(r)

@app.route("/api/ai/correct", methods=["POST"])
def api_ai_correct():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    p = plan_actif(u)
    if not p: return jsonify({"erreur":"Essai gratuit de 48 h terminé"}), 402
    ok, msg = check_quota(u, p, "correct")
    if not ok: return jsonify({"erreur":msg}), 402
    data = request.get_json(silent=True) or {}
    texte = data.get("texte","")
    if not texte or len(texte.strip()) < 10:
        return jsonify({"erreur":"Texte trop court (10+ caractères)"}), 400
    question = ("Corrige ce texte en français. Affiche d'abord le texte corrigé, puis explique chaque erreur. Texte : " + texte[:1500])
    r = reponse_ia(question, p)
    if not r.get("occupe"):          # on n'enregistre pas une correction vide
        c = db()
        c.execute("INSERT INTO corrections (user_id,original,corrige,explication,date) VALUES (?,?,?,?,?)",
                  (u["id"], texte[:500], r.get("reponse",""), "", now()))
        c.commit()
        c.close()
    update_usage(u["id"], "correct")
    touch_activite(u["id"])
    log_sec(u["id"], "correction_texte", "Correction texte")
    return _reponse_ia_http(r)

@app.route("/api/ai/translate", methods=["POST"])
def api_ai_translate():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    p = plan_actif(u)
    if not p: return jsonify({"erreur":"Essai gratuit de 48 h terminé"}), 402
    ok, msg = check_quota(u, p, "ia")
    if not ok: return jsonify({"erreur":msg}), 402
    data = request.get_json(silent=True) or {}
    texte = data.get("texte", data.get("text",""))
    lang = data.get("langue_cible", data.get("langue","fr"))
    if not texte or len(texte.strip()) < 1: return jsonify({"erreur":"Texte trop court"}), 400
    r = reponse_traduction(texte, lang, p)
    log_sec(u["id"], "traduction", lang + ": " + texte[:80])
    return _reponse_ia_http(r)

@app.route("/api/exercise/reponse", methods=["POST"])
def api_exercise_reponse():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    data = request.get_json(silent=True) or {}
    eid = data.get("exercise_id")
    reponse = data.get("reponse","")
    c = db()
    ex = c.execute("SELECT * FROM exercises WHERE id=?", (eid,)).fetchone()
    correct = False
    score = 0
    if ex:
        correct = (str(ex["reponse"]) == reponse)
        score = 1 if correct else 0
        c.execute("INSERT INTO results (user_id,exercise_id,score,reponse_utilisateur,correct,date) VALUES (?,?,?,?,?,?)",
                  (u["id"], eid, score, reponse, 1 if correct else 0, now()))
    c.commit()
    c.close()
    update_usage(u["id"], "ex")
    touch_activite(u["id"])
    return jsonify({"ok":True,"score":score,"correct":correct})

@app.route("/api/quiz/reponse", methods=["POST"])
def api_quiz_reponse():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    data = request.get_json(silent=True) or {}
    qid = data.get("quiz_id")
    rep = data.get("reponse",0)
    c = db()
    q = c.execute("SELECT * FROM quiz WHERE id=?", (qid,)).fetchone()
    correct = 0
    if q:
        correct = 1 if int(rep) == int(q["reponse"]) else 0
        c.execute("INSERT INTO quiz_resultats (user_id,score,total,date) VALUES (?,?,?,?)",
                  (u["id"], correct, 1, now()))
    c.commit()
    c.close()
    update_usage(u["id"], "ex")
    touch_activite(u["id"])
    return jsonify({"ok":True, "correct":correct, "explication":q["explication"] if q else ""})

@app.route("/api/favoris/add", methods=["POST"])
def api_favoris_add():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    data = request.get_json(silent=True) or {}
    c = db()
    try:
        c.execute("INSERT INTO favoris (user_id,type,ref_id,label,date) VALUES (?,?,?,?,?)",
                  (u["id"], data.get("type","exercice"), data.get("ref_id",0), data.get("label",""), now()))
        c.commit()
    except sqlite3.IntegrityError:
        pass
    c.close()
    return jsonify({"ok":True})

@app.route("/api/favoris")
def api_favoris():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    c = db()
    rows = c.execute("SELECT * FROM favoris WHERE user_id=? ORDER BY date DESC", (u["id"],)).fetchall()
    c.close()
    return jsonify({"favoris":[dict(r) for r in rows]})

@app.route("/api/history")
def api_history():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    c = db()
    corr = c.execute("SELECT * FROM corrections WHERE user_id=? ORDER BY date DESC LIMIT 50", (u["id"],)).fetchall()
    res = c.execute("SELECT * FROM quiz_resultats WHERE user_id=? ORDER BY date DESC LIMIT 50", (u["id"],)).fetchall()
    c.close()
    return jsonify({"corrections":[dict(r) for r in corr], "resultats":[dict(r) for r in res]})

@app.route("/api/notifications")
def api_notifications():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    c = db()
    rows = c.execute("SELECT * FROM notifications WHERE user_id=? OR user_id IS NULL ORDER BY date DESC LIMIT 50", (u["id"],)).fetchall()
    c.close()
    return jsonify({"notifications":[dict(r) for r in rows]})

@app.route("/api/notifications/read", methods=["POST"])
def api_notifications_read():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    c = db()
    c.execute("UPDATE notifications SET lu=1 WHERE user_id=?", (u["id"],))
    c.commit()
    c.close()
    return jsonify({"ok":True})

@app.route("/api/support", methods=["POST"])
def api_support():
    # Accessible sans auth — formulaire contact public
    u = get_user_by_token(request)
    uid = u["id"] if u else 0
    data = request.get_json(silent=True) or {}
    nom = data.get("nom","")
    email = data.get("email","")
    telephone = data.get("telephone","")
    objet = data.get("objet", data.get("sujet",""))
    message = data.get("message","")
    categorie = data.get("categorie","")
    c = db()
    c.execute("INSERT INTO supports (user_id,nom,email,telephone,objet,message,categorie,date) VALUES (?,?,?,?,?,?,?,?)",
              (uid, nom, email, telephone, objet, message, categorie, now()))
    c.commit()
    c.close()
    # Envoyer email à l'admin si SendGrid configuré
    try:
        import os
        sg_key = os.environ.get("SENDGRID_API_KEY","")
        if sg_key:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail
            msg = "Nom: %s\nEmail: %s\nTéléphone: %s\nCatégorie: %s\nObjet: %s\n\nMessage:\n%s" % (nom, email, telephone, categorie, objet, message)
            sg = SendGridAPIClient(sg_key)
            sg.send(Mail(from_email="no-reply@ecolemax.app", to_emails="sycheikhcorp@gmail.com", subject="[ÉcoleMax] "+objet, content=msg))
    except Exception as e:
        print("[support] email échoué: %s" % e, flush=True)
    return jsonify({"ok":True, "message":"Votre demande a été envoyée. Nous vous répondrons rapidement."})

@app.route("/api/payment/infos")
def api_payment_infos():
    """Numéros marchands et moyens de paiement affichés aux élèves (configurables depuis le dashboard)."""
    moyens = [
        {"code": "wave",   "nom": "Wave",         "numero": reglage_get("NUM_WAVE", NUM_WAVE_DEFAUT)},
        {"code": "orange", "nom": "Orange Money", "numero": reglage_get("NUM_ORANGE", NUM_ORANGE_DEFAUT)},
        {"code": "free",   "nom": "Free Money",   "numero": reglage_get("NUM_FREE", NUM_WAVE_DEFAUT)},
        {"code": "card",   "nom": "Carte bancaire", "numero": ""},
    ]
    return jsonify({"moyens": moyens,
                    "beneficiaire": reglage_get("MARCHAND_NOM", MARCHAND_DEFAUT),
                    "devise": "FCFA",
                    "validation": "Ton abonnement est activé dès que le paiement est vérifié par l'administration."})


@app.route("/api/subscribe", methods=["POST"])
def api_subscribe():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    data = request.get_json(silent=True) or {}
    plan_code = data.get("plan","")
    method = data.get("method","wave")
    c = db()
    plan = c.execute("SELECT * FROM plans WHERE code=?", (plan_code,)).fetchone()
    if not plan: return jsonify({"erreur":"Plan non trouvé"}), 404
    if plan["code"] == "gratuit":
        return jsonify({"erreur":"Ce plan est l'essai gratuit"}), 400
    ref = "PAY-" + secrets.token_hex(6).upper()
    c.execute("INSERT INTO paiements (user_id,montant,method,statut,reference,created_at) VALUES (?,?,?,?,?,?)",
              (u["id"], plan["prix"], method, "en_attente", ref, now()))
    pid = c.execute("SELECT id FROM paiements WHERE reference=?", (ref,)).fetchone()["id"]
    c.execute("INSERT INTO abonnements (user_id,plan_code,statut,debut,expire,montant) VALUES (?,?,?,?,?,?)",
              (u["id"], plan_code, "en_attente", now(), "", plan["prix"]))
    aid = c.execute("SELECT id FROM abonnements WHERE user_id=? AND statut='en_attente' ORDER BY debut DESC LIMIT 1", (u["id"],)).fetchone()["id"]
    c.execute("UPDATE paiements SET abonnement_id=? WHERE id=?", (aid, pid))
    c.commit()
    c.close()
    log_sec(u["id"], "paiement_creation", plan_code + " " + method + " " + ref)
    nums = {"wave": reglage_get("NUM_WAVE", NUM_WAVE_DEFAUT),
            "orange": reglage_get("NUM_ORANGE", NUM_ORANGE_DEFAUT),
            "free": reglage_get("NUM_FREE", NUM_WAVE_DEFAUT), "card": ""}
    return jsonify({"ok": True, "reference": ref, "abonnement_id": aid,
                    "montant": plan["prix"], "plan_nom": plan["nom"], "method": method,
                    "numero": nums.get(method, ""),
                    "beneficiaire": reglage_get("MARCHAND_NOM", MARCHAND_DEFAUT),
                    "statut": "en_attente",
                    "instructions": ("Envoie %s FCFA au %s (%s) puis indique la référence %s. "
                                     "Ton abonnement est activé dès vérification."
                                     % (int(plan["prix"]), nums.get(method, "") or "numéro affiché",
                                        method, ref))})

@app.route("/api/change_plan", methods=["POST"])
def api_change_plan():
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    data = request.get_json(silent=True) or {}
    new_code = data.get("plan","").strip()
    c = db()
    new_plan = c.execute("SELECT * FROM plans WHERE code=?", (new_code,)).fetchone()
    if not new_plan: return jsonify({"erreur":"Plan non trouvé"}), 404
    if new_code == "gratuit":
        # L'élève peut revenir lui-même à l'essai gratuit : aucun paiement en jeu.
        c.execute("UPDATE abonnements SET statut='termine' WHERE user_id=? AND statut IN ('actif','en_attente')",
                  (u["id"],))
        debut = datetime.datetime.now()
        expire = debut + datetime.timedelta(days=int(new_plan["duree_jours"] or 2))
        c.execute("INSERT INTO abonnements (user_id,plan_code,statut,debut,expire,montant) VALUES (?,?,?,?,?,?)",
                  (u["id"], "gratuit", "actif", debut.isoformat(), expire.isoformat(), 0))
        c.commit()
        c.close()
        log_sec(u["id"], "changement_plan", "-> gratuit (sans paiement)")
        return jsonify({"ok": True, "plan": new_plan["nom"], "gratuit": True, "montant": 0,
                        "statut": "actif",
                        "message": "Ton compte est repassé sur l'essai gratuit 48 h."})
    ref = "CHG-" + secrets.token_hex(6).upper()
    c.execute("INSERT INTO paiements (user_id,montant,method,statut,reference,created_at) VALUES (?,?,?,?,?,?)",
              (u["id"], new_plan["prix"], data.get("method","wave"), "en_attente", ref, now()))
    pid = c.execute("SELECT id FROM paiements WHERE reference=?", (ref,)).fetchone()["id"]
    c.execute("INSERT INTO abonnements (user_id,plan_code,statut,debut,expire,montant) VALUES (?,?,?,?,?,?)",
              (u["id"], new_code, "en_attente", now(), "", new_plan["prix"]))
    aid = c.execute("SELECT id FROM abonnements WHERE user_id=? AND statut='en_attente' ORDER BY debut DESC LIMIT 1", (u["id"],)).fetchone()["id"]
    c.execute("UPDATE paiements SET abonnement_id=? WHERE id=?", (aid, pid))
    c.commit()
    c.close()
    log_sec(u["id"], "changement_plan", "-> " + new_code + " (" + ref + ")")
    nums = {"wave": reglage_get("NUM_WAVE", NUM_WAVE_DEFAUT),
            "orange": reglage_get("NUM_ORANGE", NUM_ORANGE_DEFAUT),
            "free": reglage_get("NUM_FREE", NUM_WAVE_DEFAUT), "card": ""}
    methode = data.get("method", "wave")
    return jsonify({"ok":True, "reference":ref, "abonnement_id":aid, "plan":new_plan["nom"],
                    "montant":new_plan["prix"], "statut":"en_attente", "method":methode,
                    "numero": nums.get(methode, ""),
                    "beneficiaire": reglage_get("MARCHAND_NOM", MARCHAND_DEFAUT),
                    "instructions": ("Envoie %s FCFA au %s (%s) puis indique la référence %s. "
                                     "Ton nouveau plan est activé dès que l'administration a vérifié le paiement."
                                     % (int(new_plan["prix"]), nums.get(methode, "") or "numéro affiché",
                                        methode, ref))})

@app.route("/api/payment/confirm", methods=["POST"])
def api_payment_confirm():
    # SÉCURITÉ : la confirmation d'un paiement est réservée à l'administration.
    # Un élève ne peut donc plus activer un abonnement sans avoir payé.
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "La confirmation est réservée à l'administrateur"}), 403
    u = get_user_by_token(request)
    data = request.get_json(silent=True) or {}
    if not u:
        uid = data.get("user_id")
        c0 = db()
        u = c0.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
        c0.close()
    if not u: return jsonify({"erreur":"Utilisateur introuvable"}), 400
    ref = data.get("reference","")
    c = db()
    pay = c.execute("SELECT * FROM paiements WHERE reference=?", (ref,)).fetchone()
    if not pay: return jsonify({"erreur":"Paiement non trouvé"}), 404
    if pay["user_id"] != u["id"]: return jsonify({"erreur":"Non autorisé"}), 403
    if pay["statut"] != "en_attente":
        return jsonify({"erreur":"Ce paiement est déjà traité"}), 400
    c.execute("UPDATE paiements SET statut='success', confirmed_at=? WHERE id=?", (now(), pay["id"]))
    plan = c.execute("SELECT * FROM plans WHERE code=?", (data.get("plan",""),)).fetchone()
    if not plan and pay["abonnement_id"]:
        ab = c.execute("SELECT * FROM abonnements WHERE id=?", (pay["abonnement_id"],)).fetchone()
        if ab:
            plan = c.execute("SELECT * FROM plans WHERE code=?", (ab["plan_code"],)).fetchone()
    if plan:
        debut = datetime.datetime.now()
        expire = debut + datetime.timedelta(days=plan["duree_jours"])
        c.execute("UPDATE abonnements SET statut='actif', debut=?, expire=? WHERE id=?",
                  (debut.isoformat(), expire.isoformat(), pay["abonnement_id"]))
    c.execute("UPDATE abonnements SET statut='actif' WHERE user_id=? AND statut='en_attente'", (u["id"],))
    c.commit()
    c.close()
    log_sec(u["id"], "paiement_confirm", ref)
    return jsonify({"ok":True,"reference":ref,"statut":"success","message":"Abonnement activé ✅"})

@app.route("/api/payment/test", methods=["POST"])
def api_payment_test():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    method = data.get("method","wave")
    montant = data.get("montant", 500)
    ref = "TEST-" + secrets.token_hex(6).upper()
    c = db()
    c.execute("INSERT INTO paiements (user_id,montant,method,statut,reference,created_at) VALUES (?,?,?,?,?,?)",
              (0, montant, method, "test_success", ref, now()))
    c.commit()
    c.close()
    log_sec(1, "test_paiement", "Test " + method + " " + ref)
    return jsonify({"ok": True, "reference": ref, "statut": "test_success", "montant": montant,
                    "message": "Paiement test simulé — " + str(montant) + " FCFA"})


@app.route("/api/admin/cles/etat")
def api_admin_cles_etat():
    """Diagnostic : fichiers secrets vus par le serveur + clés effectivement chargées."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "Non autorisé"}), 401
    import glob as _glob
    fichiers = {}
    for f in sorted(_glob.glob("/etc/secrets/*")):
        try:
            fichiers[f] = {"taille": os.path.getsize(f),
                           "apercu": open(f, encoding="utf-8").read()[:60].replace("\n", " | ")}
        except Exception as e:
            fichiers[f] = {"erreur": str(e)}
    env = sorted([k for k in os.environ if any(x in k for x in ("KEY", "DEEPL", "GEMINI", "GROQ", "OPENAI"))])
    return jsonify({"fichiers_secrets": fichiers, "variables_env": env,
                    "chargees": {k: bool(cle_api(k)) for k in
                                 ("DEEPL_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY")}})


@app.route("/api/admin/reglages", methods=["GET"])
def api_admin_reglages_get():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "Non autorisé"}), 401
    def masque(v):
        if not v:
            return ""
        return v[:4] + "…" + v[-4:] if len(v) > 10 else "défini"
    out = {}
    for nom in ("GEMINI_API_KEY", "DEEPL_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "TRAD_EMAIL"):
        v = cle_api(nom) if nom != "TRAD_EMAIL" else (os.environ.get("TRAD_EMAIL") or reglage_get("TRAD_EMAIL", TRAD_EMAIL))
        out[nom] = {"defini": bool(v), "apercu": masque(v)}
    out["GEMINI_MODEL"] = GEMINI_MODEL
    for nom in ("NUM_WAVE", "NUM_ORANGE", "NUM_FREE", "MARCHAND_NOM"):
        v = reglage_get(nom, "")
        out[nom] = {"defini": bool(v), "apercu": v}
    return jsonify(out)


@app.route("/api/admin/reglages/restore", methods=["POST"])
def api_admin_reglages_restore():
    """Restaure plusieurs clés d'un coup (utilisé par le dashboard après un déploiement)."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "Non autorisé"}), 401
    data = request.get_json(silent=True) or {}
    cles = data.get("cles") or {}
    autorisees = {"GEMINI_API_KEY", "DEEPL_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "TRAD_EMAIL"}
    restaurees = []
    for cle, valeur in cles.items():
        cle = (cle or "").strip().upper()
        if cle in autorisees and (valeur or "").strip():
            reglage_set(cle, valeur)
            restaurees.append(cle)
    return jsonify({"ok": True, "restaurees": restaurees})


@app.route("/api/admin/reglage", methods=["POST"])
def api_admin_reglage_set():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "Non autorisé"}), 401
    data = request.get_json(silent=True) or {}
    cle = (data.get("cle") or "").strip().upper()
    valeur = (data.get("valeur") or "").strip()
    autorisees = {"GEMINI_API_KEY", "DEEPL_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "TRAD_EMAIL",
                  "NUM_WAVE", "NUM_ORANGE", "NUM_FREE", "MARCHAND_NOM"}
    if cle not in autorisees:
        return jsonify({"ok": False, "erreur": "Réglage inconnu"}), 400
    reglage_set(cle, valeur)
    return jsonify({"ok": True, "cle": cle, "defini": bool(valeur)})


@app.route("/api/admin/reglage/test", methods=["POST"])
def api_admin_reglage_test():
    """Teste la traduction réelle dans 4 langues et renvoie le moteur utilisé."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "Non autorisé"}), 401
    res = {}
    phrases = [
        "Bonjour, comment vas-tu aujourd'hui ?",
        "Les élèves doivent réviser leurs leçons ce soir.",
        "Pouvez-vous m'expliquer cet exercice de mathématiques ?",
        "L'eau bout à cent degrés Celsius.",
        "Le développement durable protège notre planète.",
        "Mon professeur de physique est très patient.",
    ]
    phrase = random.choice(phrases)
    for lg in ("en", "es", "ar", "zh"):
        t0 = time.time()
        r = reponse_traduction(phrase, lg)
        res[lg] = {"sortie": r.get("reponse", "")[:80], "moteur": r.get("source"),
                   "ms": int((time.time() - t0) * 1000), "ok": bool(r.get("succes"))}
    return jsonify({"ok": all(v["ok"] for v in res.values()), "phrase": phrase, "resultats": res})


def _sonde_fournisseur(nom):
    """Teste un fournisseur à clé et renvoie le code HTTP + message d'erreur."""
    try:
        if nom == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            model = GROQ_MODEL
        elif nom == "gemini":
            url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
                   % (GEMINI_MODEL, cle_api("GEMINI_API_KEY")))
            model = GEMINI_MODEL
        else:
            url = "https://api.openai.com/v1/chat/completions"
            model = OPENAI_MODEL
        if not cle_api(nom.upper() + "_API_KEY"):
            return {"ok": False, "erreur": "aucune clé"}
        corps = {"model": model,
                 "messages": [{"role": "user", "content": "Traduis en espagnol : Bonjour"}],
                 "max_tokens": 20}
        if nom == "gemini":
            corps = {"contents": [{"parts": [{"text": "Traduis en espagnol : Bonjour"}]}]}
        req = urllib.request.Request(url, data=json.dumps(corps).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("User-Agent", UA_NAVIGATEUR)
        req.add_header("Accept", "application/json")
        if nom != "gemini":
            req.add_header("Authorization", "Bearer " + cle_api(nom.upper() + "_API_KEY"))
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
        return {"ok": True, "ms": int((time.time() - t0) * 1000), "modele": model,
                "sortie": str(d)[:120]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "code": e.code, "erreur": e.read().decode()[:220]}
    except Exception as e:
        return {"ok": False, "erreur": str(e)[:160]}


def _sonde_texte_fr():
    return "Combien font 17 × 23 ? Réponds uniquement par le nombre."


def _sonde_gemini_modele(modele, timeout=15):
    cle = cle_api("GEMINI_API_KEY")
    if not cle:
        return {"ok": False, "erreur": "aucune clé"}
    url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
           % (modele, cle))
    payload = {"contents": [{"role": "user", "parts": [{"text": _sonde_texte_fr()}]}],
               "generationConfig": {"maxOutputTokens": 20, "temperature": 0}}
    t0 = time.time()
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode())
        txt = d["candidates"][0]["content"]["parts"][0]["text"].strip()
        return {"ok": True, "ms": int((time.time() - t0) * 1000), "sortie": txt[:40]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "code": e.code, "ms": int((time.time() - t0) * 1000),
                "erreur": e.read().decode()[:400]}
    except Exception as e:
        return {"ok": False, "ms": int((time.time() - t0) * 1000),
                "erreur": type(e).__name__ + ": " + str(e)[:100]}


def _sonde_github_modele(modele, timeout=20):
    jeton = cle_api("GITHUB_MODELS_TOKEN") or cle_api("GITHUB_TOKEN")
    if not jeton:
        return {"ok": False, "erreur": "aucun jeton GitHub"}
    payload = {"model": modele,
               "messages": [{"role": "user", "content": _sonde_texte_fr()}],
               "max_tokens": 20, "temperature": 0}
    t0 = time.time()
    try:
        req = urllib.request.Request(GH_MODELS_URL, data=json.dumps(payload).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + jeton)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("User-Agent", UA_NAVIGATEUR)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ct = (r.headers.get("Content-Type") or "")
            brut = r.read().decode("utf-8", "replace")
        try:
            d = json.loads(brut)
        except Exception:
            return {"ok": False, "ms": int((time.time() - t0) * 1000),
                    "content_type": ct, "brut": brut[:200]}
        txt = (d.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
        return {"ok": bool(txt), "ms": int((time.time() - t0) * 1000), "sortie": txt[:40]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "code": e.code, "ms": int((time.time() - t0) * 1000),
                "erreur": e.read().decode()[:300]}
    except Exception as e:
        return {"ok": False, "ms": int((time.time() - t0) * 1000),
                "erreur": type(e).__name__ + ": " + str(e)[:100]}


@app.route("/api/admin/ia/diag")
def api_admin_ia_diag():
    """Sonde CHAQUE fournisseur IA depuis le serveur (Render) — un par un.

    Répond à la question « qui peut vraiment corriger les exercices en ce
    moment, et en combien de millisecondes ? ». Réservé à l'administrateur.
    """
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur": "Non autorisé"}), 403
    res = {}
    res["cles"] = {n: bool(cle_api(n)) for n in (
        "GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY",
        "GITHUB_TOKEN", "GITHUB_MODELS_TOKEN", "DEEPL_API_KEY")}
    # 1) Gemini, modèle par modèle
    try:
        modeles = list(_gemini_decouvrir()[:5])
    except Exception:
        modeles = []
    if GEMINI_MODEL and GEMINI_MODEL not in modeles:
        modeles.insert(0, GEMINI_MODEL)
    res["gemini"] = {}
    for m in modeles[:5]:
        res["gemini"][m] = _sonde_gemini_modele(m)
    # 2) GitHub Models, modèle par modèle
    res["github_models"] = {m: _sonde_github_modele(m) for m in GH_MODELS_MODELES[:4]}
    # 3) OVH AI (sans clé)
    for nom, mod in (("ovh_principal", OVH_AI_MODEL), ("ovh_secours", OVH_AI_FALLBACK)):
        t0 = time.time()
        ok, txt, mdl, code = _ovh_call(mod, _sonde_texte_fr(), 20, 0, 15)
        res[nom] = {"ok": bool(ok), "ms": int((time.time() - t0) * 1000),
                    "modele": mdl, "code": code, "sortie": (txt or "")[:40]}
    # 4) Pollinations (POST puis GET de secours)
    t0 = time.time()
    ok, txt, src = _pollinations_get(_sonde_texte_fr(), 15)
    res["pollinations_get"] = {"ok": bool(ok), "ms": int((time.time() - t0) * 1000),
                               "source": src, "sortie": (txt or "")[:40]}
    res["etat"] = {
        "gemini_refroidis": _GEMINI_COOLDOWN,
        "github_refroidis": _GH_COOLDOWN, "github_stats": _GH_STATS,
        "github_dispo": _github_models_dispo(),
        "pollinations_dispo": pollinations_dispo(), "pollinations_stats": _POLL_STATS,
        "ovh_dispo": ovh_dispo(), "ovh_stats": _OVH_STATS,
        "file_ia": ia_etat(),
    }
    return jsonify(res)


@app.route("/api/diag/moteurs")
def api_diag_moteurs():
    """Diagnostic : quels moteurs de traduction répondent depuis ce serveur."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    resultat = {}
    resultat["groq"] = _sonde_fournisseur("groq")
    resultat["gemini"] = _sonde_fournisseur("gemini")
    try:
        resultat["gemini_modeles"] = _gemini_decouvrir()[:8]
        resultat["gemini_ok"] = _GEMINI_MODELES_OK[:3]
    except Exception as e:
        resultat["gemini_modeles"] = "err: %s" % e
    txt = "Bonjour, comment allez-vous ?"

    def chrono(nom, fn):
        a = time.time()
        try:
            ok, out, src = fn(txt, "fr", "en")
            resultat[nom] = {"ok": bool(ok), "ms": int((time.time()-a)*1000),
                             "sortie": (out or "")[:60]}
        except Exception as e:
            resultat[nom] = {"ok": False, "ms": int((time.time()-a)*1000),
                             "erreur": type(e).__name__ + ": " + str(e)[:80]}

    chrono("deepl", _trad_deepl)
    chrono("google", _trad_gtx)
    chrono("mymemory", _trad_mymemory)
    chrono("libretranslate", _trad_libretranslate)

    # IA
    a = time.time()
    try:
        ok, out, src = ai_smart("Traduis en anglais : " + txt, max_tokens=100, temperature=0)
        resultat["ia"] = {"ok": bool(ok), "ms": int((time.time()-a)*1000),
                          "source": src, "sortie": (out or "")[:60]}
    except Exception as e:
        resultat["ia"] = {"ok": False, "erreur": str(e)[:80]}

    # connectivité générale
    for nom, url in (("googleapis", "https://translate.googleapis.com/"),
                     ("mymemory", "https://api.mymemory.translated.net/get?q=test&langpair=fr|en")):
        a = time.time()
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", "Mozilla/5.0")
            with urllib.request.urlopen(req, timeout=8) as r:
                resultat["net_" + nom] = {"code": r.status, "ms": int((time.time()-a)*1000)}
        except Exception as e:
            resultat["net_" + nom] = {"erreur": type(e).__name__ + ": " + str(e)[:80],
                                      "ms": int((time.time()-a)*1000)}
    return jsonify(resultat)


@app.route("/api/admin/stats")
def api_admin_stats():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    total_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_abos = c.execute("SELECT COUNT(*) FROM abonnements").fetchone()[0]
    total_pays = c.execute("SELECT COUNT(*) FROM paiements").fetchone()[0]
    total_ex = _compte_table("exercises")
    pays_attente = c.execute("SELECT COUNT(*) FROM paiements WHERE statut='en_attente'").fetchone()[0]
    c.close()
    return jsonify({"total_users":total_users,"total_abos":total_abos,"total_pays":total_pays,
                     "total_ex":total_ex,"paiements_attente":pays_attente})

@app.route("/api/admin/backup")
def api_admin_backup():
    """Sauvegarde complète de la base de données (dump SQL téléchargeable)."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    dump = "\n".join(c.iterdump())
    c.close()
    return Response(dump, mimetype="application/sql",
                    headers={"Content-Disposition":"attachment; filename=ecolemax-backup.sql"})

_CHAMPS_SENSIBLES = ("mot_de_passe", "recovery_code", "reset_token", "phone_code")

def _user_public(row):
    """Retire les secrets d'une ligne users avant envoi au dashboard."""
    d = dict(row)
    for k in _CHAMPS_SENSIBLES:
        d.pop(k, None)
    d["mot_de_passe_masque"] = "••••••••"
    return d

@app.route("/api/admin/users")
def api_admin_users():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    try:
        limite = max(1, min(500, int(request.args.get("limit", 300))))
    except Exception:
        limite = 300
    try:
        offset = max(0, int(request.args.get("offset", 0)))
    except Exception:
        offset = 0
    total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    rows = c.execute("""SELECT u.*, a.plan_code, COALESCE(p.nom, a.plan_code) AS plan_nom,
                               a.statut AS abo_statut, a.expire AS abo_expire
                        FROM users u
                        LEFT JOIN abonnements a ON a.id = (SELECT id FROM abonnements
                                                           WHERE user_id=u.id ORDER BY id DESC LIMIT 1)
                        LEFT JOIN plans p ON p.code = a.plan_code
                        ORDER BY u.created_at DESC LIMIT ? OFFSET ?""", (limite, offset)).fetchall()
    c.close()
    rep = jsonify([_user_public(r) for r in rows])
    rep.headers["X-Total-Count"] = str(total)
    rep.headers["Cache-Control"] = "no-store"
    return rep

@app.route("/api/admin/user/<int:uid>/detail")
def api_admin_user_detail(uid):
    """Fiche complete d'un eleve : profil, abonnement, resultats, activite, journal."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    c = db()
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        c.close()
        return jsonify({"erreur": "Utilisateur non trouvé"}), 404
    profil = _user_public(u)

    def one(q, *a):
        try:
            r = c.execute(q, a).fetchone()
            return (r[0] if r else 0) or 0
        except Exception:
            return 0

    def many(q, *a):
        try:
            return [dict(x) for x in c.execute(q, a).fetchall()]
        except Exception:
            return []

    abonnements = many("""SELECT a.id, a.plan_code, p.nom AS plan_nom, a.statut, a.debut, a.expire, a.montant
                          FROM abonnements a LEFT JOIN plans p ON p.code=a.plan_code
                          WHERE a.user_id=? ORDER BY a.id DESC LIMIT 5""", uid)
    paiements = many("""SELECT id, montant, method, statut, reference, created_at, confirmed_at
                        FROM paiements WHERE user_id=? ORDER BY id DESC LIMIT 10""", uid)
    resultats = many("""SELECT r.id, r.score, r.correct, r.reponse_utilisateur, r.date,
                               e.question, e.titre, e.niveau, e.sujet_code, e.difficulte
                        FROM results r LEFT JOIN exercises e ON e.id=r.exercise_id
                        WHERE r.user_id=? ORDER BY r.id DESC LIMIT 30""", uid)
    quiz = many("""SELECT id, score, total, date FROM quiz_resultats
                   WHERE user_id=? ORDER BY id DESC LIMIT 20""", uid)
    corrections = many("""SELECT id, substr(original,1,160) AS original, substr(corrige,1,200) AS corrige, date
                          FROM corrections WHERE user_id=? ORDER BY id DESC LIMIT 10""", uid)
    usages = many("""SELECT date, ia_count, photo_count, correct_count, ex_count FROM usages
                     WHERE user_id=? ORDER BY date DESC LIMIT 14""", uid)
    notifications = many("""SELECT id, titre, message, type, lu, date FROM notifications
                            WHERE user_id=? ORDER BY id DESC LIMIT 10""", uid)
    supports = many("""SELECT id, sujet, message, date FROM supports
                       WHERE user_id=? ORDER BY id DESC LIMIT 5""", uid)
    journal = many("""SELECT action, detail, date FROM logs_sec
                      WHERE user_id=? ORDER BY id DESC LIMIT 25""", uid)
    sessions = one("SELECT COUNT(*) FROM sessions WHERE user_id=?", uid)

    stats = {
        "exercices_faits": one("SELECT COUNT(*) FROM results WHERE user_id=?", uid),
        "bonnes_reponses": one("SELECT COUNT(*) FROM results WHERE user_id=? AND correct=1", uid),
        "score_moyen": one("SELECT COALESCE(ROUND(AVG(score),1),0) FROM results WHERE user_id=?", uid),
        "quiz_joues": one("SELECT COUNT(*) FROM quiz_resultats WHERE user_id=?", uid),
        "quiz_meilleur": one("SELECT COALESCE(MAX(score),0) FROM quiz_resultats WHERE user_id=?", uid),
        "corrections_ia": one("SELECT COUNT(*) FROM corrections WHERE user_id=?", uid),
        "questions_ia": one("SELECT COALESCE(SUM(ia_count),0) FROM usages WHERE user_id=?", uid),
        "photos_analysees": one("SELECT COALESCE(SUM(photo_count),0) FROM usages WHERE user_id=?", uid),
        "sessions_ouvertes": sessions,
        "favoris": one("SELECT COUNT(*) FROM favoris WHERE user_id=?", uid),
        "notifications_non_lues": one("SELECT COUNT(*) FROM notifications WHERE user_id=? AND lu=0", uid),
        "supports": one("SELECT COUNT(*) FROM supports WHERE user_id=?", uid),
    }
    c.close()
    return jsonify({"ok": True, "profil": profil, "stats": stats, "abonnements": abonnements,
                    "paiements": paiements, "resultats": resultats, "quiz": quiz,
                    "corrections": corrections, "usages": usages, "notifications": notifications,
                    "supports": supports, "journal": journal})


@app.route("/api/admin/user/block", methods=["POST"])
def api_admin_user_block():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    c = db()
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u: return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    c.execute("UPDATE users SET role='bloque' WHERE id=?", (uid,))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Utilisateur " + str(uid) + " bloqué")
    return jsonify({"ok":True, "message":"Utilisateur bloqué"})

@app.route("/api/admin/user/delete", methods=["POST"])
def api_admin_user_delete():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    c = db()
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u: return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    c.execute("DELETE FROM favoris WHERE user_id=?", (uid,))
    c.execute("DELETE FROM notifications WHERE user_id=?", (uid,))
    c.execute("DELETE FROM usages WHERE user_id=?", (uid,))
    c.execute("DELETE FROM abonnements WHERE user_id=?", (uid,))
    c.execute("DELETE FROM paiements WHERE user_id=?", (uid,))
    c.execute("DELETE FROM results WHERE user_id=?", (uid,))
    c.execute("DELETE FROM supports WHERE user_id=?", (uid,))
    c.execute("DELETE FROM users WHERE id=?", (uid,))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Utilisateur " + str(uid) + " supprimé")
    return jsonify({"ok":True, "message":"Utilisateur supprimé"})

@app.route("/api/admin/abonnements")
def api_admin_abonnements():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    rows = c.execute("SELECT * FROM abonnements ORDER BY debut DESC").fetchall()
    c.close()
    return jsonify({"abonnements":[dict(r) for r in rows]})

@app.route("/api/admin/paiements")
def api_admin_paiements():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    rows = c.execute("SELECT * FROM paiements ORDER BY created_at DESC").fetchall()
    c.close()
    return jsonify({"paiements":[dict(r) for r in rows]})

@app.route("/api/admin/abonnement/control")
def api_admin_abonnement_control():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    expired = c.execute("SELECT * FROM abonnements WHERE statut='actif' AND (expire='' OR date(expire)<date('now'))").fetchall()
    pending = c.execute("SELECT * FROM abonnements WHERE statut='en_attente'").fetchall()
    no_sub = c.execute("SELECT id,pseudo,email FROM users WHERE NOT EXISTS(SELECT 1 FROM abonnements a WHERE a.user_id=users.id AND a.statut='actif')").fetchall()
    to_renew = c.execute("SELECT * FROM abonnements WHERE statut='actif' AND date(expire) BETWEEN date('now') AND date('now','+3 days')").fetchall()
    c.close()
    return jsonify({"expires":[dict(r) for r in expired],"en_attente":[dict(r) for r in pending],
                     "sans_abonnement":[dict(r) for r in no_sub],"a_renouveler":[dict(r) for r in to_renew],
                     "stats":{"expires_count":len(expired),"attente_count":len(pending),
                              "sans_abonnement_count":len(no_sub),"renouvellement_count":len(to_renew)}})

@app.route("/api/admin/abonnement/confirm", methods=["POST"])
def api_admin_abonnement_confirm():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    plan_code = data.get("plan","")
    c = db()
    plan = c.execute("SELECT * FROM plans WHERE code=?", (plan_code,)).fetchone()
    if not plan: return jsonify({"erreur":"Plan non trouvé"}), 404
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u: return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    debut = datetime.datetime.now().isoformat()
    expire = (datetime.datetime.now() + datetime.timedelta(days=plan["duree_jours"])).isoformat()
    c.execute("UPDATE abonnements SET statut='actif', debut=?, expire=? WHERE user_id=?", (debut, expire, uid))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Admin a confirmé abonnement " + plan_code + " pour user " + str(uid))
    _sauvegarde_immediate("abonnement confirme")
    return jsonify({"ok":True, "message":"Abonnement confirmé pour " + u["pseudo"]})


@app.route("/api/admin/abonnement/reject", methods=["POST"])
def api_admin_abonnement_reject():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    aid = data.get("abonnement_id")
    motif = (data.get("motif") or "Refusé par l'administrateur")[:200]
    c = db()
    a = c.execute("SELECT * FROM abonnements WHERE id=?", (aid,)).fetchone()
    if not a:
        c.close()
        return jsonify({"erreur":"Abonnement introuvable"}), 404
    c.execute("UPDATE abonnements SET statut='refuse' WHERE id=?", (aid,))
    c.execute("UPDATE paiements SET statut='refuse' WHERE abonnement_id=? AND statut='en_attente'", (aid,))
    c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (a["user_id"], "Abonnement refusé", motif, "system", 0, now()))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Abonnement %s refusé" % str(aid))
    return jsonify({"ok":True, "message":"Abonnement refusé"})


@app.route("/api/admin/abonnement/suspend", methods=["POST"])
def api_admin_abonnement_suspend():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    aid = data.get("abonnement_id")
    c = db()
    a = c.execute("SELECT * FROM abonnements WHERE id=?", (aid,)).fetchone()
    if not a:
        c.close()
        return jsonify({"erreur":"Abonnement introuvable"}), 404
    nouveau = "suspendu" if a["statut"] == "actif" else "actif"
    c.execute("UPDATE abonnements SET statut=? WHERE id=?", (nouveau, aid))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Abonnement %s → %s" % (str(aid), nouveau))
    return jsonify({"ok":True, "statut":nouveau})


@app.route("/api/admin/abonnement/confirmer_id", methods=["POST"])
def api_admin_abonnement_confirmer_id():
    """Confirme un abonnement par son identifiant (bouton du tableau de bord)."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    aid = data.get("abonnement_id")
    c = db()
    a = c.execute("SELECT * FROM abonnements WHERE id=?", (aid,)).fetchone()
    if not a:
        c.close()
        return jsonify({"erreur":"Abonnement introuvable"}), 404
    plan = c.execute("SELECT * FROM plans WHERE code=?", (a["plan_code"],)).fetchone()
    jours = plan["duree_jours"] if plan else 30
    debut = datetime.datetime.now().isoformat()
    expire = (datetime.datetime.now() + datetime.timedelta(days=jours)).isoformat()
    c.execute("UPDATE abonnements SET statut='actif', debut=?, expire=? WHERE id=?", (debut, expire, aid))
    # Le ou les paiements rattachés passent aussi en « payé » : l'onglet Paiements
    # du tableau de bord restait sinon sur « en attente » après l'activation.
    paiements_lies = c.execute(
        "SELECT id, reference, method, montant FROM paiements WHERE abonnement_id=? AND statut='en_attente'",
        (aid,)).fetchall()
    if paiements_lies:
        c.execute("UPDATE paiements SET statut='success', confirmed_at=? WHERE abonnement_id=? AND statut='en_attente'",
                  (now(), aid))
    c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (a["user_id"], "Abonnement activé",
               "Ton abonnement est actif jusqu'au " + expire[:10] + ". Bon apprentissage !", "system", 0, now()))
    c.commit()
    c.close()
    _refs = ", ".join(str(_p["reference"]) for _p in paiements_lies)
    log_sec(1, "admin_action", "Abonnement %s activé — %s, %s FCFA%s" % (
        str(aid), a["plan_code"], int(a["montant"] or 0),
        (" (réf " + _refs + ")") if _refs else ""))
    for _p in paiements_lies:
        log_sec(a["user_id"], "paiement_confirm",
                "%s — %s, %s FCFA : paiement validé par l'administrateur" % (
                    _p["reference"], _p["method"], _p["montant"]))
    _sauvegarde_immediate("abonnement active")
    return jsonify({"ok":True, "message":"Abonnement activé", "expire":expire,
                    "paiements_confirmes": [dict(p) for p in paiements_lies]})


@app.route("/api/admin/abonnement/create", methods=["POST"])
def api_admin_abonnement_create():
    """Crée/active manuellement un abonnement pour un élève (contrôle admin)."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    code = data.get("plan", "")
    c = db()
    plan = c.execute("SELECT * FROM plans WHERE code=?", (code,)).fetchone()
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not plan or not u:
        c.close()
        return jsonify({"erreur":"Élève ou formule introuvable"}), 404
    debut = datetime.datetime.now().isoformat()
    expire = (datetime.datetime.now() + datetime.timedelta(days=plan["duree_jours"])).isoformat()
    c.execute("INSERT INTO abonnements (user_id,plan_code,statut,debut,expire,montant) VALUES (?,?,?,?,?,?)",
              (uid, code, "actif", debut, expire, plan["prix"]))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Abonnement créé pour %s" % u["pseudo"])
    return jsonify({"ok":True, "message":"Abonnement créé pour " + u["pseudo"]})

@app.route("/api/admin/matieres")
def api_admin_matieres():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    sujets = c.execute("SELECT * FROM sujets ORDER BY ordre").fetchall()
    cours = c.execute("SELECT * FROM cours").fetchall()
    ex = c.execute("SELECT * FROM exercises").fetchall()
    c.close()
    return jsonify({"sujets":[dict(r) for r in sujets],"cours":[dict(r) for r in cours],"exercices":[dict(r) for r in ex]})

@app.route("/api/admin/notifications")
def api_admin_notifications():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    rows = c.execute("SELECT * FROM notifications ORDER BY date DESC LIMIT 100").fetchall()
    c.close()
    return jsonify({"notifications":[dict(r) for r in rows]})

@app.route("/api/admin/supports")
def api_admin_supports():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    rows = c.execute("SELECT * FROM supports ORDER BY date DESC").fetchall()
    c.close()
    return jsonify({"supports":[dict(r) for r in rows]})

@app.route("/api/admin/rapports")
def api_admin_rapports():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    total_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_ex = c.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
    total_ia = c.execute("SELECT SUM(ia_count) FROM usages").fetchone()[0] or 0
    total_corr = c.execute("SELECT COUNT(*) FROM corrections").fetchone()[0]
    total_pays = c.execute("SELECT COUNT(*) FROM paiements WHERE statut='success'").fetchone()[0]
    c.close()
    return jsonify({"total_users":total_users,"total_ex":total_ex,"total_ia":total_ia,
                     "total_corr":total_corr,"total_pays":total_pays})

@app.route("/api/reset", methods=["POST"])
def api_reset():
    """Récupération de compte : exige le code de récupération remis à l'inscription.
    Sans ce code, seul l'administrateur peut réinitialiser (depuis le tableau de bord)."""
    data = request.get_json(silent=True) or {}
    pseudo = (data.get("pseudo") or "").strip()
    code   = (data.get("code") or "").strip().upper().replace(" ", "").replace("-", "")
    nouveau = data.get("nouveau_mdp") or ""
    c = db()
    u = c.execute("SELECT * FROM users WHERE pseudo=?", (pseudo,)).fetchone()
    if not u:
        c.close()
        return jsonify({"erreur":"Pseudo ou code incorrect"}), 404
    if (u["role"] or "") == "bloque":
        c.close()
        return jsonify({"erreur": "Ce compte a été bloqué par l'administration. "
                                  "Contacte le support ÉcoleMax pour le réactiver."}), 403
    stored = (u["recovery_code"] or "") if "recovery_code" in u.keys() else ""
    if not stored or not verify_pass(code, stored):
        c.close()
        log_sec(0, "reset_refuse", "Tentative sans code valide : " + pseudo[:40])
        return jsonify({"erreur":"Code de récupération incorrect. Contacte ton professeur."}), 403
    if not nouveau:
        nouveau = "EM" + secrets.token_hex(3).upper()
    elif len(nouveau) < 8 or not re.search(r'[A-Za-z]', nouveau) or not re.search(r'\d', nouveau):
        c.close()
        return jsonify({"erreur":"Mot de passe : 8+ caractères, lettre + chiffre"}), 400
    c.execute("UPDATE users SET mot_de_passe=? WHERE id=?", (hash_pass(nouveau), u["id"]))
    c.execute("DELETE FROM sessions WHERE user_id=?", (u["id"],))
    c.commit()
    c.close()
    log_sec(int(u["id"]), "recovery", "Mot de passe récupéré avec code")
    return jsonify({"ok":True, "nouveau_mdp":nouveau,
                    "message":"Mot de passe réinitialisé. Toutes les sessions ont été fermées."})

@app.route("/api/quiz/session", methods=["POST"])
def api_quiz_session():
    """Génère une session de quiz avec au moins 15 questions."""
    data = request.get_json(silent=True) or {}
    user = get_user_by_token(request)
    if not user: return jsonify({"erreur":"Authentification requise"}), 401
    categorie = data.get("categorie","")
    difficulte = data.get("difficulte","")
    nb = max(15, int(data.get("nb",15)))
    limite = data.get("limite","")
    c = db()
    q = "SELECT * FROM quiz WHERE 1=1"
    params = []
    if categorie: q += " AND categorie=?"; params.append(categorie)
    if difficulte: q += " AND difficulte=?"; params.append(difficulte)
    if limite: q += " LIMIT " + str(int(limite))
    rows = c.execute(q, params).fetchall()
    c.close()
    if len(rows) < nb:
        return jsonify({"erreur":"Pas assez de questions disponibles","disponibles":len(rows)})
    import random as _r
    import json as _j
    selected = _r.sample(rows, nb)
    result = []
    for r in selected:
        qz = dict(r)
        idx = qz.get("reponse", 0)
        correct = qz.get("explication", "")
        cat = qz.get("categorie", "")
        pool = ["Option A","Option B","Option C","Option D"]
        wrong = _r.sample([p for p in pool if p != correct], 3) if pool else ["A","B","C"]
        options = [""] * 4
        for i in range(4):
            if i == idx: options[i] = correct
            else: options[i] = wrong.pop(0) if wrong else f"Option {chr(65+i)}"
        qz["options"] = _j.dumps(options, ensure_ascii=False)
        result.append(qz)
    return jsonify({"session":result, "nb":len(result), "categorie":categorie, "difficulte":difficulte})

@app.route("/api/quiz/result", methods=["POST"])
def api_quiz_result():
    data = request.get_json(silent=True) or {}
    user = get_user_by_token(request)
    if not user: return jsonify({"erreur":"Authentification requise"}), 401
    score = int(data.get("score",0))
    total = int(data.get("total",0))
    temps = int(data.get("temps",0))
    categorie = data.get("categorie","")
    difficulte = data.get("difficulte","")
    c = db()
    c.execute("INSERT INTO quiz_resultats (user_id,score,total,date) VALUES (?,?,?,?)",(user["id"],score,total,now()))
    c.execute("INSERT INTO quiz_sessions (user_id,categorie,difficulte,questions,temps_total,score,total,date) VALUES (?,?,?,?,?,?,?,?)",
              (user["id"],categorie,difficulte,"",temps,score,total,now()))
    c.commit()
    c.close()
    return jsonify({"ok":True,"score":score,"total":total,"moyenne":round(score*100/total if total else 0,1)})

@app.route("/api/quiz/history")
def api_quiz_history():
    user = get_user_by_token(request)
    if not user: return jsonify({"erreur":"Authentification requise"}), 401
    c = db()
    rows = c.execute("SELECT score,total,date FROM quiz_resultats WHERE user_id=? ORDER BY date DESC LIMIT 50",(user["id"],)).fetchall()
    c.close()
    return jsonify({"resultats":[dict(r) for r in rows]})


def send_sms_twilio(phone, message):
    """Envoie un SMS via Twilio."""
    try:
        from twilio.rest import Client
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        msg = client.messages.create(
            body=message,
            from_=TWILIO_FROM_NUMBER,
            to=phone
        )
        print(f"✅ SMS Twilio envoyé: {msg.sid}", flush=True)
        return True, msg.sid
    except Exception as e:
        print(f"❌ SMS Twilio ERR: {e}", flush=True)
        return False, str(e)

def send_email_sendgrid(to_email, subject, html_body):
    """Envoie un email via SendGrid."""
    if not SENDGRID_API_KEY:
        print("❌ SendGrid API key non configurée", flush=True)
        return False, "SendGrid non configuré"
    try:
        import sendgrid
        from sendgrid.helpers.mail import Mail, Email, To, Content
        sg = sendgrid.SendGridAPIClient(apikey=SENDGRID_API_KEY)
        mail = Mail(
            from_email=SENDGRID_FROM,
            to_emails=to_email,
            subject=subject,
            html_content=html_body
        )
        response = sg.client.mail.send.post(request_body=mail.get())
        print(f"✅ Email SendGrid envoyé: status={response.status_code}", flush=True)
        return True, str(response.status_code)
    except Exception as e:
        print(f"❌ Email SendGrid ERR: {e}", flush=True)
        return False, str(e)


@app.route("/api/register/sms", methods=["POST"])
def api_register_sms():
    """Envoie un code OTP par SMS."""
    data = request.get_json(silent=True) or {}
    phone = data.get("phone","")
    pseudo = data.get("pseudo","")
    email = data.get("email","")
    if not phone or not pseudo: return jsonify({"erreur":"Téléphone et pseudo requis"}), 400
    code = str(random.randint(100000,999999))
    expires = (datetime.datetime.now()+datetime.timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    # Enregistrer le code (en production, envoyer via SMS)
    c = db()
    u = c.execute("SELECT id FROM users WHERE pseudo=?", (pseudo,)).fetchone()
    if not u:
        c.execute("INSERT INTO users (pseudo,email,mot_de_passe,niveau,role,created_at) VALUES (?,?,?,?,?,?)",
                  (pseudo,email,hash_pass(secrets.token_hex(4)),"","eleve",now()))
        uid = c.execute("SELECT id FROM users WHERE pseudo=?",(pseudo,)).fetchone()["id"]
    else:
        uid = u["id"]
    c.execute("DELETE FROM sms_codes WHERE user_id=?", (uid,))
    c.execute("INSERT INTO sms_codes (user_id,phone,code,expires_at) VALUES (?,?,?,?)",(uid,phone,code,expires))
    c.commit()
    c.close()
    # Envoi réel via Twilio
    if SMS_PROVIDER == "twilio":
        ok, msg_id = send_sms_twilio(phone, f"Code ÉcoleMax: {code}")
        if ok:
            return jsonify({"ok":True,"message":"Code SMS envoyé","debug_code":None})
        else:
            return jsonify({"ok":True,"message":"Code SMS envoyé (erreur envoi)","debug_code":code})
    return jsonify({"ok":True,"message":"Code SMS envoyé","debug_code":code})

@app.route("/api/register/verify", methods=["POST"])
def api_register_verify():
    data = request.get_json(silent=True) or {}
    pseudo = data.get("pseudo","")
    code = data.get("code","")
    c = db()
    u = c.execute("SELECT * FROM users WHERE pseudo=?", (pseudo,)).fetchone()
    if not u: return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    sms = c.execute("SELECT * FROM sms_codes WHERE user_id=? AND used=0 ORDER BY id DESC LIMIT 1",(u["id"],)).fetchone()
    if not sms: return jsonify({"erreur":"Aucun code trouvé"}), 404
    if sms["attempts"] >= 5: return jsonify({"erreur":"Trop de tentatives"}), 429
    if sms["code"] != code:
        c.execute("UPDATE sms_codes SET attempts=attempts+1 WHERE id=?",(sms["id"],))
        c.commit(); c.close()
        return jsonify({"erreur":"Code incorrect"}), 400
    c.execute("UPDATE sms_codes SET used=1 WHERE id=?",(sms["id"],))
    c.execute("UPDATE users SET phone_verified=1 WHERE id=?",(u["id"],)) if "phone_verified" in [r[1] for r in c.execute("PRAGMA table_info(users)")] else None
    c.commit(); c.close()
    _sauvegarde_immediate("inscription sms")
    return jsonify({"ok":True,"verifie":True})

@app.route("/api/contact", methods=["POST"])
def api_contact():
    data = request.get_json(silent=True) or {}
    nom = data.get("nom","")
    email = data.get("email","")
    phone = data.get("phone","")
    objet = data.get("objet","")
    categorie = data.get("categorie","autre")
    message = data.get("message","")
    if not nom or not email or not message: return jsonify({"erreur":"Nom, email et message requis"}), 400
    c = db()
    c.execute("INSERT INTO contact_messages (nom,email,phone,objet,categorie,message,statut,date) VALUES (?,?,?,?,?,?,?,?)",
              (nom,email,phone,objet,categorie,message,"nouveau",now()))
    c.commit(); c.close()
    # Envoyer email à l'administrateur
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL","sycheikhcorp@gmail.com")
    SMTP_HOST = os.environ.get("SMTP_HOST","")
    if SMTP_HOST:
        try:
            import smtplib
            from email.mime.text import MIMEText
            msg = MIMEText(f"Nouveau message de contact:\n\nNom: {nom}\nEmail: {email}\nTéléphone: {phone}\nObjet: {objet}\nCatégorie: {categorie}\nMessage: {message}")
            msg["Subject"] = f"[ÉcoleMax Contact] {objet}"
            msg["From"] = "noreply@ecolemax.sn"
            msg["To"] = ADMIN_EMAIL
            s = smtplib.SMTP(SMTP_HOST, int(os.environ.get("SMTP_PORT","587")))
            s.starttls()
            s.login(os.environ.get("SMTP_USER",""), os.environ.get("SMTP_PASS",""))
            s.sendmail("noreply@ecolemax.sn",[ADMIN_EMAIL],msg.as_string())
            s.quit()
            print(f"[EMAIL] Contact envoyé à {ADMIN_EMAIL}", flush=True)
        except Exception as e:
            print(f"[EMAIL] ERR: {e}", flush=True)
    return jsonify({"ok":True,"message":"Message envoyé","reference":f"CM{secrets.token_hex(4)}"})

@app.route("/api/admin/contacts/<int:cid>/traiter", methods=["POST"])
def api_admin_contact_traiter(cid):
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    c.execute("UPDATE contact_messages SET statut='traite' WHERE id=?", (cid,))
    c.commit(); c.close()
    return jsonify({"ok":True})



# === GÉNÉRATOR LOCAL DE CONTENUS (fallback sans IA) ===

def generate_exercice_local(sujet, difficulte):
    """Génère un exercice local basique."""
    cat_name = {"math":"Maths","fr":"Français","phys":"Physique","chim":"Chimie","svt":"SVT","hist":"Histoire","geo":"Géographie","eng":"Anglais","eco":"Économie","info":"Informatique","es":"Espagnol","ara":"Arabe"}.get(sujet,sujet)
    import random as _r
    templates = {
        "math": [
            ("Calculez {a} + {b} [{s1}/{s2}/{s3}/{s4}]", "{a} + {b} = {a}+{b}"),
            ("Simplifiez {a} × {b} [{s1}/{s2}/{s3}/{s4}]", "{a} × {b} = {a}×{b}"),
            ("Calculez {a} − {b} [{s1}/{s2}/{s3}/{s4}]", "{a} − {b} = {a}-{b}"),
            ("Calculez {a} ÷ {b} [{s1}/{s2}/{s3}/{s4}]", "{a} ÷ {b} = {a}/{b}"),
        ],
        "fr": [
            ("Conjuguez le verbe 'manger' au présent : je ___ [mange/manges/mange/mange]", "je mange"),
            ("Quelle est la forme correcte ? 'Les enfants ___' [joue/jouent/joues/jouant]", "jouent"),
            ("Complétez : 'Il est ___ grand' [très/trop/tellement/assez]", "très"),
            ("Synonyme de 'rapide' : [véloce/lent/paresseux/calme]", "véloce"),
        ],
        "phys": [
            ("Un objet de 5 kg est soumis à une force de 20 N. Calculez l'accélération [4 m/s²/5 m/s²/0.25 m/s²/25 m/s²]", "a = F/m = 20/5 = 4 m/s²"),
            ("La vitesse de la lumière est environ [300 000 km/s/30 000 km/s/3 000 km/s/3 000 000 km/s]", "300 000 km/s"),
            ("L'unité de la force est [Newton/Joule/Watt/Pascal]", "Newton"),
            ("La vitesse est égale à [distance / temps/temps × distance/force × masse/énergie × masse]", "distance / temps"),
        ],
        "chim": [
            ("Formule de l'eau est [H₂O/CO₂/O₂/N₂]", "H₂O"),
            ("Le pH d'une solution neutre est [7/0/14/1]", "7"),
            ("Atome le plus réactif du tableau périodique : [Fluor/Oxygène/Hydrogène/Azote]", "Fluor"),
            ("Nombre d'électrons de l'oxygène : [8/6/10/16]", "8"),
        ],
        "svt": [
            ("Le cœur pompe le sang vers [le corps/les poumons/le cerveau/tout le corps]", "tout le corps"),
            ("La photosynthèse se produit dans [les feuilles/les racines/les fleurs/les fruits]", "les feuilles"),
            ("L'ADN est situé dans [le noyau/la membrane/le cytoplasme/les mitochondries]", "le noyau"),
            ("Les cellules nerveuses sont appelées [neurones/leucocytes/erythrocytes/myocytes]", "neurones"),
        ],
        "hist": [
            ("La capitale du royaume du Tekrour était [Tomboctou/Gao/Djenné/Ségou]", "Tomboctou"),
            ("L'indépendance du Sénégal a été proclamée en [1960/1958/1965/1970]", "1960"),
            ("Premier président du Sénégal : [Léopold Sédar Senghor/Abdoulaye Wade/Macky Sall/Diouf]", "Léopold Sédar Senghor"),
            ("La ville de Saint-Louis fut la capitale de l'Afrique-Occidentale française en [1895/1902/1860/1920]", "1895"),
        ],
        "geo": [
            ("Capitale du Sénégal : [Dakar/Touba/Thiès/Saint-Louis]", "Dakar"),
            ("Le fleuve le plus long d'Afrique est [le Nil/le Niger/le Sénégal/le Congo]", "le Nil"),
            ("Le Mont Everest se situe dans [l'Asie/l'Afrique/l'Amérique/l'Europe]", "l'Asie"),
            ("Le Sahara est situé en [Afrique/Asie/Amérique/Europe]", "Afrique"),
        ],
        "eng": [
            ("How are you? [Comment allez-vous/Comment tu es/Qui es-tu/Où vas-tu]", "Comment allez-vous"),
            ("I ___ a student [am/is/are/be]", "am"),
            ("The plural of 'child' is [children/childs/childes/child]", "children"),
            ("Good morning means [Bonjour/Bonsoir/Au revoir/Merci]", "Bonjour"),
        ],
        "eco": [
            ("La monnaie du Sénégal est [XOF/FCFA/EUR/USD]", "XOF"),
            ("La banque centrale de l'UMOA est [BCEAO/BCE/Banque de France/BRI]", "BCEAO"),
            ("L'inflation est [la hausse des prix/la baisse des prix/la stabilité des prix/l'équilibre budgétaire]", "la hausse des prix"),
            ("Le PIB mesure [la richesse d'un pays/la population/le taux d'intérêt/l'inflation]", "la richesse d'un pays"),
        ],
        "info": [
            ("HTML signifie [HyperText Markup Language/HyperTransfer/HighText/HyperLanguage]", "HyperText Markup Language"),
            ("CSS signifie [Cascading Style Sheets/Creative Style Sheets/Computer Style Sheets/Code Style Sheets]", "Cascading Style Sheets"),
            ("Le langage de programmation le plus populaire pour le web est [Python/Java/JavaScript/C++]", "JavaScript"),
            ("Une adresse IP est composée de [4 nombres/3 nombres/6 nombres/2 nombres]", "4 nombres"),
        ],
    }
    templates_default = [
        ("Question de " + cat_name + " : [Option A/Option B/Option C/Option D]", "Explication pédagogique"),
    ]
    tpls = templates.get(sujet, templates_default)
    tpl = _r.choice(tpls)
    if "{a}" in tpl[0]:
        a = _r.randint(2,20)
        b = _r.randint(2,20)
        s1 = a+b
        wrong = _r.sample([s1+1, s1-1, s1+2], 3)
        q = tpl[0].format(a=a,b=b,s1=s1,s2=wrong[0],s3=wrong[1],s4=wrong[2])
        exp = tpl[1].format(a=a,b=b)
        return sujet, q, exp, difficulte, ""
    else:
        q = tpl[0]
        exp = tpl[1]
        return sujet, q, exp, difficulte, ""

def generate_quiz_local(categorie, difficulte):
    """Génère un quiz local basique."""
    import random as _r
    templates = {
        "Maths": [
            ("Quel est le résultat de 7 × 8 ?", 3, "7 × 8 = 56", "facile"),
            ("La racine carrée de 25 est :", 2, "√25 = 5", "facile"),
            ("Un triangle avec 3 côtés égaux est un :", 1, "Triangle équilatéral", "moyen"),
            ("La valeur de π est environ :", 0, "π ≈ 3.1416", "moyen"),
        ],
        "Français": [
            ("Quelle est la capitale de la France ?", 2, "Paris", "facile"),
            ("Le pluriel de 'cheval' est :", 0, "chevaux", "facile"),
            ("Conjuguer 'être' à la 1ère personne :", 0, "je suis", "moyen"),
            ("Un synonyme de 'joli' est :", 1, "beau", "facile"),
        ],
        "Physique": [
            ("La force est mesurée en :", 0, "Newton (N)", "facile"),
            ("La vitesse de la lumière est :", 2, "300 000 km/s", "moyen"),
            ("L'unité de la température est :", 1, "Kelvin (K)", "moyen"),
            ("La loi de Newton est liée à :", 0, "la force et l'accélération", "difficile"),
        ],
        "Chimie": [
            ("La formule de l'eau est :", 0, "H₂O", "facile"),
            ("Le pH d'un acide est :", 0, "inférieur à 7", "facile"),
            ("Le nombre atomique de l'oxygène est :", 2, "8", "moyen"),
            ("Un atome stable a :", 1, "des électrons en couches complètes", "difficile"),
        ],
        "SVT": [
            ("Le cœur est situé dans :", 1, "la poitrine", "facile"),
            ("La photosynthèse transforme :", 0, "la lumière en énergie", "moyen"),
            ("Les cellules nerveuses sont appelées :", 1, "neurones", "facile"),
            ("Le système circulatoire transporte :", 0, "le sang", "facile"),
        ],
        "Histoire": [
            ("L'indépendance du Sénégal date de :", 3, "1960", "facile"),
            ("Le premier président du Sénégal est :", 2, "Léopold Sédar Senghor", "facile"),
            ("La capitale historique du Mali est :", 1, "Tombouctou", "moyen"),
        ],
        "Géographie": [
            ("Capitale du Sénégal :", 0, "Dakar", "facile"),
            ("Le fleuve le plus long d'Afrique :", 1, "le Nil", "facile"),
            ("La plus grande ville d'Afrique est :", 2, "Le Caire", "moyen"),
            ("Le Sahara est un :", 0, "désert", "facile"),
        ],
        "Anglais": [
            ("How are you?", 0, "Comment allez-vous", "facile"),
            ("I ___ a book", 0, "am", "facile"),
            ("The plural of 'child' is :", 1, "children", "moyen"),
            ("Goodbye means :", 2, "Au revoir", "facile"),
        ],
        "Économie": [
            ("La monnaie du Sénégal est :", 1, "XOF", "facile"),
            ("La BCEAO est :", 0, "la banque centrale de l'UMOA", "moyen"),
            ("L'inflation est :", 1, "la hausse des prix", "facile"),
        ],
        "Informatique": [
            ("HTML signifie :", 0, "HyperText Markup Language", "facile"),
            ("CSS est utilisé pour :", 1, "styliser les pages web", "facile"),
            ("Une adresse IP v4 comporte :", 3, "4 nombres", "moyen"),
            ("Le langage du web par défaut est :", 2, "JavaScript", "moyen"),
        ],
    }
    templates_default = [
        ("Question de " + categorie + " :", 0, "Explication pédagogique", "moyen"),
    ]
    tpls = templates.get(categorie, templates_default)
    q, rep, exp, _ = _r.choice(tpls)
    return categorie, q, rep, exp, difficulte


# === ROUTES ADMIN : GÉNÉRATION IA ET CRUD CONTENUS ===

@app.route("/api/admin/exercises/generate", methods=["POST"])
def api_admin_exercises_generate():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Authentification requise"}), 403
    data = request.get_json(silent=True) or {}
    sujet = data.get("sujet","math")
    niveau = data.get("niveau","")
    difficulte = data.get("difficulte","moyen")
    nb = min(int(data.get("nb",10)),50)
    cat_name = {"math":"Maths","fr":"Français","phys":"Physique","chim":"Chimie","svt":"SVT","hist":"Histoire","geo":"Géographie","eng":"Anglais","eco":"Économie","info":"Informatique","es":"Espagnol","ara":"Arabe"}.get(sujet,sujet)

    c = db()
    generated = []
    for i in range(nb):
        q_prompt = "Génère un exercice de " + cat_name + " de niveau " + difficulte + " pour un élève. Format JSON strict:\n{\"question\": \"énoncé avec [option1/option2/option3/option4]\", \"explication\": \"solution détaillée\", \"difficulte\": \"" + difficulte + "\"}\nUnique, sans doublon. Réponse dans l'explication."
        ok, text, src = get_pollinations(q_prompt, max_tokens=500, silent=True)
        if ok and text and "402" not in text and "Payment" not in text:
            try:
                m = re.search(r'\{[^{}]*"question"[^{}]*\}', text, re.DOTALL)
                if m:
                    j = json.loads(m.group(0))
                    question = j.get("question","")
                    explication = j.get("explication","")
                    if question and len(question) > 10:
                        generated.append((sujet, question, explication, difficulte, niveau))
                        continue
            except:
                pass
        # Fallback local
        try:
            cat, q, exp, diff, niv = generate_exercice_local(sujet, difficulte)
            generated.append((cat, q, exp, diff, niv))
        except:
            pass

    inserted = 0
    for cat, q, exp, diff, niv in generated:
        dup = c.execute("SELECT id FROM exercises WHERE question=? AND sujet_code=?",(q[:100],cat)).fetchone()
        if dup: continue
        c.execute("INSERT INTO exercises (sujet_code,question,explication,difficulte,niveau) VALUES (?,?,?,?,?)",(cat,q,exp,diff,niv))
        inserted += 1
    c.commit()
    c.close()
    return jsonify({"ok":True,"generes":inserted,"ecartes":len(generated)-inserted,"source":src})

@app.route("/api/admin/quiz/generate", methods=["POST"])
def api_admin_quiz_generate():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Authentification requise"}), 403
    data = request.get_json(silent=True) or {}
    categorie = data.get("categorie","Maths")
    difficulte = data.get("difficulte","moyen")
    nb = min(int(data.get("nb",10)),50)

    c = db()
    generated = []
    for i in range(nb):
        q_prompt = "Génère un QCM de " + categorie + " de niveau " + difficulte + ". Format JSON strict:\n{\"question\": \"question\", \"reponse\": 0, \"explication\": \"explication pédagogique\"}\nreponse: index 0-3 de la bonne réponse. Réponse dans l'explication."
        ok, text, src = get_pollinations(q_prompt, max_tokens=400, silent=True)
        if ok and text and "402" not in text and "Payment" not in text:
            try:
                m = re.search(r'\{[^{}]*"question"[^{}]*\}', text, re.DOTALL)
                if m:
                    j = json.loads(m.group(0))
                    q = j.get("question","")
                    rep = j.get("reponse",0)
                    exp = j.get("explication","")
                    if rep < 0 or rep > 3: rep = 0
                    if q and len(q) > 10:
                        generated.append((categorie, q, rep, exp, difficulte))
                        continue
            except:
                pass
        # Fallback local
        try:
            cat, q, rep, exp, diff = generate_quiz_local(categorie, difficulte)
            generated.append((cat, q, rep, exp, diff))
        except:
            pass

    inserted = 0
    for cat, q, rep, exp, diff in generated:
        dup = c.execute("SELECT id FROM quiz WHERE question=? AND categorie=?",(q[:100],cat)).fetchone()
        if dup: continue
        c.execute("INSERT INTO quiz (categorie,question,reponse,explication,difficulte) VALUES (?,?,?,?,?)",(cat,q,rep,exp,diff))
        inserted += 1
    c.commit()
    c.close()
    return jsonify({"ok":True,"generes":inserted,"ecartes":len(generated)-inserted,"source":src})

@app.route("/api/admin/exercises", methods=["GET","POST","DELETE"])
def api_admin_exercises():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Authentification requise"}), 403
    c = db()
    if request.method == "GET":
        sujet = request.args.get("sujet","")
        difficulte = request.args.get("difficulte","")
        limite = int(request.args.get("limite",50))
        q = "SELECT * FROM exercises WHERE 1=1"
        params = []
        if sujet: q += " AND sujet_code=?"; params.append(sujet)
        if difficulte: q += " AND difficulte=?"; params.append(difficulte)
        q += " ORDER BY id DESC LIMIT ?"
        params.append(limite)
        rows = c.execute(q, params).fetchall()
        c.close()
        return jsonify({"exercices":[dict(r) for r in rows]})
    data = request.get_json(silent=True) or {}
    if request.method == "POST":
        sujet = data.get("sujet_code","math")
        question = data.get("question","")
        explication = data.get("explication","")
        difficulte = data.get("difficulte","moyen")
        niveau = data.get("niveau","")
        if not question: return jsonify({"erreur":"Question requise"}), 400
        c.execute("INSERT INTO exercises (sujet_code,question,explication,difficulte,niveau) VALUES (?,?,?,?,?)",(sujet,question,explication,difficulte,niveau))
        c.commit()
        c.close()
        return jsonify({"ok":True})
    if request.method == "DELETE":
        eid = data.get("id")
        if not eid: return jsonify({"erreur":"ID requis"}), 400
        c.execute("DELETE FROM exercises WHERE id=?",(eid,))
        c.commit()
        c.close()
        return jsonify({"ok":True})

@app.route("/api/admin/quiz", methods=["GET","POST","DELETE"])
def api_admin_quiz():
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Authentification requise"}), 403
    c = db()
    if request.method == "GET":
        categorie = request.args.get("categorie","")
        difficulte = request.args.get("difficulte","")
        limite = int(request.args.get("limite",50))
        q = "SELECT * FROM quiz WHERE 1=1"
        params = []
        if categorie: q += " AND categorie=?"; params.append(categorie)
        if difficulte: q += " AND difficulte=?"; params.append(difficulte)
        q += " ORDER BY id DESC LIMIT ?"
        params.append(limite)
        rows = c.execute(q, params).fetchall()
        c.close()
        return jsonify({"quiz":[dict(r) for r in rows]})
    data = request.get_json(silent=True) or {}
    if request.method == "POST":
        categorie = data.get("categorie","Maths")
        question = data.get("question","")
        reponse = int(data.get("reponse",0))
        explication = data.get("explication","")
        difficulte = data.get("difficulte","moyen")
        if not question: return jsonify({"erreur":"Question requise"}), 400
        c.execute("INSERT INTO quiz (categorie,question,reponse,explication,difficulte) VALUES (?,?,?,?,?)",(categorie,question,reponse,explication,difficulte))
        c.commit()
        c.close()
        return jsonify({"ok":True})
    if request.method == "DELETE":
        qid = data.get("id")
        if not qid: return jsonify({"erreur":"ID requis"}), 400
        c.execute("DELETE FROM quiz WHERE id=?",(qid,))
        c.commit()
        c.close()
        return jsonify({"ok":True})


# ─────────────────────────────────────────────────────────────────────────────
# VEILLE AUTOMATIQUE — empêche Render (offre gratuite) de mettre le service
# en veille au bout de 15 minutes sans trafic.
#   • un seul worker Gunicorn pingue (verrou de fichier)
#   • toutes les 4 minutes
#   • état exposé publiquement dans /health (uptime_s, keepalive)
#   • désactivable avec KEEPALIVE=0
# ─────────────────────────────────────────────────────────────────────────────
_DOSSIER = os.path.dirname(os.path.abspath(__file__))
_FICHIER_DEMARRAGE = os.path.join(_DOSSIER, ".demarrage")
_FICHIER_VEILLE = os.path.join(_DOSSIER, ".veille.json")
_VERROU_VEILLE = os.path.join(_DOSSIER, ".veille.lock")

try:
    if not os.path.exists(_FICHIER_DEMARRAGE):
        _fd = open(_FICHIER_DEMARRAGE, "w"); _fd.write(str(int(time.time()))); _fd.close()
    DEMARRE_A = int(open(_FICHIER_DEMARRAGE).read().strip() or time.time())
except Exception:
    DEMARRE_A = int(time.time())


def etat_veille():
    """Dernier passage de la veille (lu depuis un fichier partagé entre workers)."""
    try:
        with open(_FICHIER_VEILLE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"actif": KEEPALIVE_ACTIF, "dernier": None, "ok": None}


def _ecrire_etat_veille(donnees):
    try:
        with open(_FICHIER_VEILLE, "w", encoding="utf-8") as f:
            json.dump(donnees, f)
    except Exception:
        pass


KEEPALIVE_ACTIF = os.environ.get("KEEPALIVE", "1") != "0"


def keepalive():
    """Ping du service toutes les 4 minutes pour qu'il ne se mette jamais en veille."""
    import fcntl
    import urllib.request as urlreq
    # URL publique du service : Koyeb (KOYEB_PUBLIC_DOMAIN injecte par la
    # plateforme), ou definie a la main avec APP_URL. Aucune valeur en dur :
    # le service ping sa propre URL publique, jamais celle d'un autre hebergeur.
    _dom_koyeb = (os.environ.get("KOYEB_PUBLIC_DOMAIN", "") or "").strip().strip("/")
    if _dom_koyeb and not _dom_koyeb.startswith("http"):
        _dom_koyeb = "https://" + _dom_koyeb
    url_service = (os.environ.get("APP_URL", "")
                   or os.environ.get("RENDER_EXTERNAL_URL", "")
                   or os.environ.get("RENDER_SERVICE_URL", "")
                   or _dom_koyeb).rstrip("/")
    if not url_service:
        print("[veille] desactivee : aucune URL publique connue (definir APP_URL)", flush=True)
        return
    cible = url_service + "/health"
    time.sleep(30)  # laisser le serveur finir de démarrer
    while True:
        try:
            with open(_VERROU_VEILLE, "w") as verrou:
                try:
                    fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    time.sleep(180)   # un autre worker s'occupe de la veille
                    continue
                code = 0
                derniere_ex = None
                for essai in range(3):
                    try:
                        debut = time.time()
                        code = urlreq.urlopen(cible, timeout=25).getcode()
                        _ecrire_etat_veille({"actif": True, "dernier": now(),
                                             "http": code, "ms": int((time.time() - debut) * 1000),
                                             "ok": code == 200, "cible": cible})
                        print("[veille] OK " + str(code) + " -> " + cible, flush=True)
                        break
                    except Exception as ex:
                        derniere_ex = ex
                        code = 0
                        time.sleep(20)
                if code != 200:
                    _ecrire_etat_veille({"actif": True, "dernier": now(),
                                         "ok": False, "erreur": str(derniere_ex)[:200], "cible": cible})
                    print("[veille] ERREUR: " + str(derniere_ex), flush=True)
        except Exception:
            pass
        time.sleep(180)


if KEEPALIVE_ACTIF:
    threading.Thread(target=keepalive, daemon=True, name="veille").start()

if cle_api("GEMINI_API_KEY") and os.environ.get("IA_OPTIMISEUR", "1") != "0":
    threading.Thread(target=_ia_optimiseur, daemon=True, name="ia-optimiseur").start()

# Initialiser la base de données au démarrage (fonctionne avec Gunicorn et Flask dev)
init_db()


# ─── Sauvegarde automatique des inscriptions (le disque Render est éphémère) ───
import sauvegarde as _sauv

GITHUB_REPO_SAUV = os.environ.get("GITHUB_REPO_SAUV", "sycheikhcorp-source/ecolemax-deploy")
try:
    _SAUV_INTERVALLE = max(15, int(os.environ.get("SAUV_INTERVALLE", "120")))
except Exception:
    _SAUV_INTERVALLE = 120
_SAUVEGARDE = _sauv.Sauvegarde(DB_PATH, GITHUB_REPO_SAUV,
                               lambda: cle_api("GITHUB_TOKEN") or _sauv.jeton_fichier(),
                               intervalle=_SAUV_INTERVALLE)


def _sauvegarde_boot():
    """Au démarrage : réinjecte les élèves inscrits depuis la dernière sauvegarde."""
    try:
        r = _sauv.restaurer(DB_PATH, GITHUB_REPO_SAUV, cle_api("GITHUB_TOKEN") or _sauv.jeton_fichier())
        print("[sauvegarde] restauration -> " + json.dumps(r, ensure_ascii=False), flush=True)
    except Exception as e:
        print("[sauvegarde] restauration échouée: %s" % e, flush=True)
    try:
        _SAUVEGARDE.demarrer()
    except Exception as e:
        print("[sauvegarde] boucle non démarrée: %s" % e, flush=True)


if os.environ.get("SAUVEGARDE_ACTIVE", "1") != "0" and not os.environ.get("WERKZEUG_RUN_MAIN"):
    threading.Thread(target=_sauvegarde_boot, daemon=True, name="sauvegarde-boot").start()


@app.route("/api/admin/sauvegarde", methods=["GET", "POST"])
def api_admin_sauvegarde():
    """État de la sauvegarde auto ; POST = forcer une sauvegarde immédiate."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    if request.method == "POST":
        ok, info = _sauv.pousser(DB_PATH, GITHUB_REPO_SAUV,
                                 cle_api("GITHUB_TOKEN") or _sauv.jeton_fichier(),
                                 "sauvegarde manuelle (admin)")
        return jsonify({"ok": ok, "info": info, "etat": _SAUVEGARDE.etat()})
    return jsonify(_SAUVEGARDE.etat())



# ============================================================
#  TEMPS RÉEL + GESTION ADMIN (ajout 2026-10-27)
# ============================================================
def _admin_ok():
    return admin_mdp_ok(request.headers.get("X-Admin-Password", ""))

# ─── Journal des erreurs serveur (visible depuis le dashboard) ───
_JOURNAL_ERREURS = []
_JOURNAL_LOCK = threading.Lock()


def _journal_erreur(source, message):
    """Conserve les 200 dernières erreurs : plus de 500 « muet » impossible à diagnostiquer."""
    try:
        with _JOURNAL_LOCK:
            _JOURNAL_ERREURS.append({"date": now(), "source": str(source)[:160],
                                     "message": str(message)[:500]})
            del _JOURNAL_ERREURS[:-200]
    except Exception:
        pass


@app.errorhandler(Exception)
def _gerer_erreur(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e
    _journal_erreur("%s %s" % (request.method, request.path), repr(e))
    try:
        print("[erreur] %s %s -> %r" % (request.method, request.path, e), flush=True)
    except Exception:
        pass
    try:
        return jsonify({"erreur": "Erreur interne du serveur", "detail": str(e)[:200]}), 500
    except Exception:
        return "Erreur interne", 500


@app.route("/api/admin/logs")
def api_admin_logs():
    """Journal complet pour le dashboard : actions des élèves, actions admin, erreurs serveur."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    try:
        limite = max(10, min(int(request.args.get("n", 200) or 200), 1000))
    except Exception:
        limite = 200
    c = db()
    try:
        actions = [dict(r) for r in c.execute("""
            SELECT l.id, l.user_id, u.pseudo, l.action, l.detail, l.date
            FROM logs_sec l LEFT JOIN users u ON u.id = l.user_id
            ORDER BY l.id DESC LIMIT ?""", (limite,)).fetchall()]
    except Exception as e:
        actions = [{"id": 0, "user_id": 0, "pseudo": "", "action": "erreur_logs",
                    "detail": str(e)[:200], "date": now()}]
    try:
        audit = [dict(r) for r in c.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limite,)).fetchall()]
    except Exception:
        audit = []
    try:
        compteurs = {r["action"]: r["n"] for r in c.execute(
            "SELECT action, COUNT(*) AS n FROM logs_sec GROUP BY action ORDER BY n DESC").fetchall()}
    except Exception:
        compteurs = {}
    c.close()
    with _JOURNAL_LOCK:
        erreurs = list(_JOURNAL_ERREURS)[-limite:][::-1]
    return jsonify({"ok": True, "actions": actions, "audit": audit, "erreurs": erreurs,
                    "compteurs": compteurs, "total_actions": sum(compteurs.values())})


@app.route("/api/admin/live")
def api_admin_live():
    """Flux temps réel pour le tableau de bord (polling léger)."""
    if not _admin_ok():
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    g = lambda q, *a: (c.execute(q, a).fetchone() or [0])[0]
    try:
        ins_site = g("SELECT COUNT(*) FROM users WHERE COALESCE(canal,'site')='site'")
        ins_app  = g("SELECT COUNT(*) FROM users WHERE canal='app'")
    except Exception:
        ins_site, ins_app = g("SELECT COUNT(*) FROM users"), 0
    try:
        abo_site = g("SELECT COUNT(*) FROM abonnements a JOIN users u ON u.id=a.user_id WHERE COALESCE(u.canal,'site')='site'")
        abo_app  = g("SELECT COUNT(*) FROM abonnements a JOIN users u ON u.id=a.user_id WHERE u.canal='app'")
        abo_app_actifs = g("SELECT COUNT(*) FROM abonnements a JOIN users u ON u.id=a.user_id WHERE u.canal='app' AND a.statut='actif'")
        abo_site_actifs = g("SELECT COUNT(*) FROM abonnements a JOIN users u ON u.id=a.user_id WHERE COALESCE(u.canal,'site')='site' AND a.statut='actif'")
    except Exception:
        abo_site = abo_app = abo_app_actifs = abo_site_actifs = 0
    stats = {
        "inscrits_site": ins_site,
        "inscrits_app":  ins_app,
        "abos_site":     abo_site,
        "abos_app":      abo_app,
        "abos_site_actifs": abo_site_actifs,
        "abos_app_actifs":  abo_app_actifs,
        "total_users":   g("SELECT COUNT(*) FROM users"),
        "total_abos":    g("SELECT COUNT(*) FROM abonnements"),
        "abos_actifs":   g("SELECT COUNT(*) FROM abonnements WHERE statut='actif'"),
        "abos_attente":  g("SELECT COUNT(*) FROM abonnements WHERE statut='en_attente'"),
        "total_pays":    g("SELECT COUNT(*) FROM paiements"),
        "pays_attente":  g("SELECT COUNT(*) FROM paiements WHERE statut='en_attente'"),
        "total_ex":      _compte_table("exercises"),
        "total_quiz":    _compte_table("quiz"),
        "total_cours":   _compte_table("cours"),
        "inscrits_24h":  g("SELECT COUNT(*) FROM users WHERE datetime(created_at) >= datetime('now','-1 day')"),
        "inscrits_7j":   g("SELECT COUNT(*) FROM users WHERE datetime(created_at) >= datetime('now','-7 day')"),
        "bloques":       g("SELECT COUNT(*) FROM users WHERE role='bloque'"),
        "revenus":       g("SELECT COALESCE(SUM(montant),0) FROM paiements WHERE statut IN ('success','confirme')"),
        "revenus_mois":  g("SELECT COALESCE(SUM(montant),0) FROM paiements WHERE statut IN ('success','confirme') AND strftime('%Y-%m',created_at)=strftime('%Y-%m','now')"),
        "quiz_joues":    g("SELECT COUNT(*) FROM quiz_resultats"),
        "supports_ouverts": g("SELECT COUNT(*) FROM supports"),
    }
    try:
        inscrits = [dict(r) for r in c.execute("""
            SELECT u.id, u.pseudo, u.email, u.niveau, u.role, u.created_at,
                   COALESCE(u.canal,'site') AS canal, u.dernier_canal,
                   COALESCE(u.appareil,'') AS appareil, u.derniere_activite,
                   a.plan_code, p.nom AS plan_nom, a.statut AS abo_statut, a.expire,
                   (SELECT COUNT(*) FROM results r WHERE r.user_id=u.id) AS nb_exercices,
                   (SELECT COUNT(*) FROM results r WHERE r.user_id=u.id AND r.correct=1) AS nb_bonnes,
                   (SELECT COUNT(*) FROM quiz_resultats q WHERE q.user_id=u.id) AS nb_quiz,
                   (SELECT COALESCE(SUM(us.ia_count),0) FROM usages us WHERE us.user_id=u.id) AS nb_ia,
                   (SELECT COALESCE(SUM(us.correct_count),0) FROM usages us WHERE us.user_id=u.id) AS nb_corrections,
                   (SELECT COALESCE(SUM(us.photo_count),0) FROM usages us WHERE us.user_id=u.id) AS nb_photos,
                   (SELECT COALESCE(SUM(us.ex_count),0) FROM usages us WHERE us.user_id=u.id) AS nb_sessions_ex
            FROM users u
            LEFT JOIN abonnements a ON a.id = (SELECT id FROM abonnements WHERE user_id=u.id ORDER BY id DESC LIMIT 1)
            LEFT JOIN plans p ON p.code = a.plan_code
            ORDER BY u.id DESC LIMIT 60""").fetchall()]
    except Exception:
        inscrits = [dict(r) for r in c.execute("""
            SELECT u.id, u.pseudo, u.email, u.niveau, u.role, u.created_at,
                   COALESCE(u.canal,'site') AS canal, u.dernier_canal,
                   a.plan_code, p.nom AS plan_nom, a.statut AS abo_statut, a.expire
            FROM users u
            LEFT JOIN abonnements a ON a.id = (SELECT id FROM abonnements WHERE user_id=u.id ORDER BY id DESC LIMIT 1)
            LEFT JOIN plans p ON p.code = a.plan_code
            ORDER BY u.id DESC LIMIT 60""").fetchall()]
    abonnes = [dict(r) for r in c.execute("""
        SELECT a.id, a.user_id, u.pseudo, u.email, a.plan_code, p.nom AS plan_nom,
               a.statut, a.debut, a.expire, a.montant,
               COALESCE(u.canal,'site') AS canal, u.dernier_canal
        FROM abonnements a LEFT JOIN users u ON u.id=a.user_id
        LEFT JOIN plans p ON p.code=a.plan_code
        ORDER BY a.id DESC LIMIT 15""").fetchall()]
    paiements = [dict(r) for r in c.execute("""
        SELECT pa.id, pa.user_id, u.pseudo, pa.montant, pa.method, pa.statut,
               pa.reference, pa.created_at, pa.confirmed_at
        FROM paiements pa LEFT JOIN users u ON u.id=pa.user_id
        ORDER BY pa.id DESC LIMIT 15""").fetchall()]
    activite = [dict(r) for r in c.execute(
        "SELECT action, detail, date FROM logs_sec ORDER BY id DESC LIMIT 12").fetchall()]
    c.close()
    return jsonify({"ok":True, "stats":stats, "inscrits":inscrits, "abonnes":abonnes,
                    "paiements":paiements, "activite":activite,
                    "serveur_time":datetime.datetime.now().isoformat(timespec="seconds")})

@app.route("/api/admin/user/unblock", methods=["POST"])
def api_admin_user_unblock():
    if not _admin_ok():
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    c = db()
    if not c.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone():
        c.close(); return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    c.execute("UPDATE users SET role='eleve' WHERE id=?", (uid,))
    c.commit(); c.close()
    return jsonify({"ok":True})

@app.route("/api/admin/export/<kind>")
def api_admin_export(kind):
    if not _admin_ok():
        return jsonify({"erreur":"Non autorisé"}), 403
    c = db()
    if kind == "users":
        rows = c.execute("""SELECT u.id,u.pseudo,u.email,u.niveau,u.role,u.created_at,
            a.plan_code,p.nom AS plan, a.statut AS abo_statut,a.expire,a.montant
            FROM users u LEFT JOIN abonnements a ON a.id=(SELECT id FROM abonnements WHERE user_id=u.id ORDER BY id DESC LIMIT 1)
            LEFT JOIN plans p ON p.code=a.plan_code ORDER BY u.id DESC""").fetchall()
    elif kind == "paiements":
        rows = c.execute("""SELECT pa.id,u.pseudo,pa.montant,pa.method,pa.statut,pa.reference,pa.created_at
            FROM paiements pa LEFT JOIN users u ON u.id=pa.user_id ORDER BY pa.id DESC""").fetchall()
    elif kind == "abonnements":
        rows = c.execute("""SELECT a.id,u.pseudo,a.plan_code,p.nom AS plan,a.statut,a.debut,a.expire,a.montant
            FROM abonnements a LEFT JOIN users u ON u.id=a.user_id LEFT JOIN plans p ON p.code=a.plan_code
            ORDER BY a.id DESC""").fetchall()
    else:
        c.close(); return jsonify({"erreur":"Type inconnu"}), 400
    c.close()
    import csv, io
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows: w.writerow({k: ("" if v is None else v) for k, v in dict(r).items()})
    return Response(buf.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=ecolemax-%s.csv" % kind})

@app.route("/api/admin/import_users", methods=["POST"])
def api_admin_import_users():
    """Réinjecte des comptes (secours après redéploiement). Ne supprime rien."""
    if not _admin_ok():
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    users = data.get("users") or []
    abos = data.get("abonnements") or []
    n_u = n_a = 0
    c = db()
    for u in users:
        try:
            cur = c.execute("""INSERT INTO users (id,pseudo,email,mot_de_passe,niveau,role,created_at)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET pseudo=excluded.pseudo, email=excluded.email,
                mot_de_passe=excluded.mot_de_passe, niveau=excluded.niveau, role=excluded.role""",
                (u.get("id"),u.get("pseudo"),u.get("email"),u.get("mot_de_passe"),
                 u.get("niveau"),u.get("role") or "eleve",u.get("created_at")))
            n_u += 1
        except Exception:
            pass
    for a in abos:
        try:
            c.execute("""INSERT INTO abonnements (id,user_id,plan_code,statut,debut,expire,montant)
                VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                (a.get("id"),a.get("user_id"),a.get("plan_code"),a.get("statut"),
                 a.get("debut"),a.get("expire"),a.get("montant")))
            n_a += 1
        except Exception:
            pass
    c.commit(); c.close()
    return jsonify({"ok":True,"users_importes":n_u,"abos_importes":n_a})

@app.route("/api/admin/purge_test", methods=["POST"])
def api_admin_purge_test():
    """Supprime les comptes de test/fantômes (noms commençant par test/final/photo/loadtest)."""
    if not _admin_ok():
        return jsonify({"erreur":"Non autorisé"}), 403
    pats = ('test%','final_%','photo_%','loadtest%','demo%')
    c = db()
    ids = [r[0] for r in c.execute(
        "SELECT id FROM users WHERE " + " OR ".join(["pseudo LIKE ?"]*len(pats)), pats).fetchall()]
    for uid in ids:
        for t in ("sessions","favoris","notifications","usages","abonnements","paiements","results","supports"):
            c.execute("DELETE FROM %s WHERE user_id=?" % t, (uid,))
        c.execute("DELETE FROM users WHERE id=?", (uid,))
    c.commit(); c.close()
    return jsonify({"ok":True,"supprimes":len(ids)})



# ============================================================
#  ACCÈS AU COMPTE À TOUT MOMENT + CONFORMITÉ GOOGLE PLAY
# ============================================================
@app.route("/api/admin/user/reset_password", methods=["POST"])
def api_admin_user_reset_password():
    """L'administrateur génère un nouveau mot de passe temporaire pour un élève."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    c = db()
    u = c.execute("SELECT id,pseudo FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        c.close(); return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    nouveau = data.get("nouveau_mdp") or ("EM" + secrets.token_hex(3).upper())
    if len(nouveau) < 8 or not re.search(r'[A-Za-z]', nouveau) or not re.search(r'\d', nouveau):
        c.close(); return jsonify({"erreur":"Mot de passe : 8+ caractères, lettre + chiffre"}), 400
    code_recup = "-".join([secrets.token_hex(2).upper() for _ in range(2)])
    c.execute("UPDATE users SET mot_de_passe=?, recovery_code=? WHERE id=?",
              (hash_pass(nouveau), hash_pass(code_recup.replace("-","").upper()), uid))
    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    c.commit(); c.close()
    log_sec(1, "admin_action", "Mot de passe réinitialisé pour " + u["pseudo"])
    return jsonify({"ok": True, "pseudo": u["pseudo"],
                    "nouveau_mdp": nouveau, "code_recuperation": code_recup})

@app.route("/api/admin/user/recovery_code", methods=["POST"])
def api_admin_user_recovery_code():
    """Régénère un code de récupération pour un élève existant."""
    if not admin_mdp_ok(request.headers.get("X-Admin-Password", "")):
        return jsonify({"erreur":"Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    c = db()
    u = c.execute("SELECT id,pseudo FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        c.close(); return jsonify({"erreur":"Utilisateur non trouvé"}), 404
    code = "-".join([secrets.token_hex(2).upper() for _ in range(2)])
    c.execute("UPDATE users SET recovery_code=? WHERE id=?", (hash_pass(code.replace("-","").upper()), uid))
    c.commit(); c.close()
    return jsonify({"ok": True, "pseudo": u["pseudo"], "code_recuperation": code})

@app.route("/api/account/delete", methods=["POST"])
def api_account_delete():
    """Suppression du compte par l'élève lui-même (exigence Google Play)."""
    u = get_user_by_token(request)
    if not u: return jsonify({"erreur":"Authentification requise"}), 401
    data = request.get_json(silent=True) or {}
    if (data.get("mot_de_passe") or "") and not verify_pass(data["mot_de_passe"], u["mot_de_passe"]):
        return jsonify({"erreur":"Mot de passe incorrect"}), 403
    uid = u["id"]
    c = db()
    for t in ("sessions","favoris","notifications","usages","abonnements","paiements","results","supports","corrections"):
        c.execute("DELETE FROM %s WHERE user_id=?" % t, (uid,))
    c.execute("DELETE FROM users WHERE id=?", (uid,))
    c.commit(); c.close()
    log_sec(0, "suppression_compte", "Compte supprimé : " + str(u["pseudo"])[:40])
    return jsonify({"ok": True, "message": "Compte supprimé définitivement."})

@app.route("/api/recover/info")
def api_recover_info():
    """Indique si un pseudo existe (pour guider l'élève)."""
    p = (request.args.get("pseudo") or "").strip()
    c = db()
    r = c.execute("SELECT 1 FROM users WHERE pseudo=?", (p,)).fetchone()
    c.close()
    return jsonify({"existe": bool(r)})



@app.route("/confidentialite")
@app.route("/confidentialite.html")
@app.route("/privacy")
def confidentialite():
    return serve_html("confidentialite.html")

@app.route("/supprimer-compte")
@app.route("/supprimer-compte.html")
def page_supprimer_compte():
    """Page exigée par Google Play : demande de suppression de compte."""
    return serve_html("supprimer-compte.html")

_CATALOGUE_CACHE = {}


def _gros_fichier_cache(fp, max_age=300):
    """Sert un gros fichier statique : gzip pré-calculé en mémoire + ETag + 304."""
    try:
        st = os.stat(fp)
    except OSError:
        return Response("404 Not Found", status=404)
    cle = (fp, st.st_mtime_ns, st.st_size)
    with _HTML_LOCK:
        e = _CATALOGUE_CACHE.get(cle)
    if e is None:
        try:
            with open(fp, "rb") as f:
                brut = f.read()
        except OSError:
            return Response("404 Not Found", status=404)
        gz = gzip.compress(brut, compresslevel=6)
        etag = '"%s"' % hashlib.sha1(brut).hexdigest()[:20]
        e = (brut, gz, etag)
        with _HTML_LOCK:
            _CATALOGUE_CACHE.clear()
            _CATALOGUE_CACHE[cle] = e
    brut, gz, etag = e
    inm = (request.headers.get("If-None-Match") or "").strip()
    if inm and inm in (etag, "W/" + etag):
        r = Response(status=304)
        r.headers["ETag"] = etag
        r.headers["Cache-Control"] = "public, max-age=%d" % max_age
        return r
    accepte = "gzip" in (request.headers.get("Accept-Encoding") or "").lower()
    rep = Response(gz if accepte else brut, mimetype="text/html; charset=utf-8")
    if accepte:
        rep.headers["Content-Encoding"] = "gzip"
    rep.headers["ETag"] = etag
    rep.headers["Cache-Control"] = "public, max-age=%d" % max_age
    rep.headers["Vary"] = "Accept-Encoding"
    return rep


@app.route('/catalogue')
@app.route('/catalogue.html')
def catalogue_page():
    return _gros_fichier_cache(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           'catalogue-SYCHEIKHCORP.html'))


@app.route('/catalogue-partenaires')
@app.route('/catalogue-partenaires.html')
def catalogue_partenaires_page():
    """Dossier de présentation aux partenaires (7 pages, imprimable en PDF)."""
    return send_file('catalogue-partenaires.html')

@app.route('/catalogue-SYCHEIKHCORP.html')
def catalogue_page2():
    return _gros_fichier_cache(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           'catalogue-SYCHEIKHCORP.html'))

# ─────────────────────────────────────────────────────────────────────────────
#  TARIFS OFFICIELS · RENOUVELLEMENT · RAPPELS D'ABONNEMENT
#
#  Grille : 250 F / 3 jours · 500 F / 1 semaine · 1000 F / 2 semaines ·
#           2000 F / mois · 3000 F / Pack BAC · 10 000 F / an (payable en
#           10 tranches de 1000 F).  Le site, l'application et le tableau de
#           bord lisent tous /api/plans : une modification faite ici se
#           répercute partout.
# ─────────────────────────────────────────────────────────────────────────────

PLANS_ORDRE = ("gratuit", "3jours", "test_10j", "1semaine", "2semaines", "mensuel",
               "1mois", "trimestriel", "bac", "annuel")


def _plan_json(r):
    d = dict(r)
    nb = max(1, int(d.get("nb_tranches") or 1))
    d["nb_tranches"] = nb
    d["tranche_montant"] = int(round((d.get("prix") or 0) / nb)) if nb > 1 else int(d.get("prix") or 0)
    d["par_tranches"] = nb > 1
    return d


@app.route("/api/admin/plans", methods=["GET", "POST"])
def api_admin_plans():
    """Tarifs : lecture (GET) et modification (POST) depuis le tableau de bord."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    c = db()
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        code = (data.get("code") or "").strip().lower()
        if not code:
            c.close()
            return jsonify({"erreur": "Code du plan manquant"}), 400
        ancien = c.execute("SELECT * FROM plans WHERE code=?", (code,)).fetchone()

        def _num(champ, defaut, mini=0):
            try:
                v = data.get(champ)
                if v is None or v == "":
                    return max(mini, int(defaut))
                return max(mini, int(round(float(v))))
            except Exception:
                return max(mini, int(defaut))

        base = ancien
        nom = data.get("nom") or (base["nom"] if ancien else code) or code
        nom = str(nom).strip()[:80]
        prix = _num("prix", base["prix"] if ancien else 0)
        duree = _num("duree_jours", base["duree_jours"] if ancien else 1, 1)
        limite = _num("limite_ia_jour", base["limite_ia_jour"] if ancien else 20)
        photos = _num("photo_jour", base["photo_jour"] if ancien else 1)
        desc = str(data.get("description") or (base["description"] if ancien else "") or "").strip()[:200]
        tranche = str(data.get("paiement_tranche") or (base["paiement_tranche"] if ancien else "unique") or "unique").strip()[:20]
        nb_tranches = _num("nb_tranches", base["nb_tranches"] if ancien else 1, 1)
        if ancien:
            c.execute("UPDATE plans SET nom=?,prix=?,duree_jours=?,limite_ia_jour=?,photo_jour=?,"
                      "description=?,paiement_tranche=?,nb_tranches=? WHERE code=?",
                      (nom, prix, duree, limite, photos, desc, tranche, nb_tranches, code))
        else:
            c.execute("INSERT INTO plans (code,nom,prix,duree_jours,limite_ia_jour,photo_jour,"
                      "description,paiement_tranche,nb_tranches) VALUES (?,?,?,?,?,?,?,?,?)",
                      (code, nom, prix, duree, limite, photos, desc, tranche, nb_tranches))
        c.commit()
        c.close()
        log_sec(1, "admin_action", "Tarif %s → %d FCFA / %d jour(s) / %d tranche(s)"
                % (code, prix, duree, nb_tranches))
        return jsonify({"ok": True, "message": "Tarif enregistré", "code": code,
                        "prix": prix, "duree_jours": duree, "nb_tranches": nb_tranches})

    plans = [_plan_json(r) for r in c.execute("SELECT * FROM plans").fetchall()]
    for p in plans:
        p["abonnes_actifs"] = c.execute(
            "SELECT COUNT(*) FROM abonnements WHERE plan_code=? AND statut='actif'",
            (p["code"],)).fetchone()[0]
        p["revenus"] = c.execute(
            "SELECT COALESCE(SUM(pa.montant),0) FROM paiements pa "
            "JOIN abonnements a ON a.id = pa.abonnement_id "
            "WHERE pa.statut IN ('success','confirme') AND a.plan_code=?",
            (p["code"],)).fetchone()[0]
    ordre = {code: i for i, code in enumerate(PLANS_ORDRE)}
    plans.sort(key=lambda p: (ordre.get(p["code"], 99), p["prix"] or 0))
    c.close()
    return jsonify({"ok": True, "plans": plans})


def _abo_lignes_echeance(c):
    """Abonnements avec date d'expiration, du plus urgent au moins urgent."""
    return [dict(r) for r in c.execute("""
        SELECT a.id, a.user_id, u.pseudo, u.email, u.niveau,
               a.plan_code, COALESCE(p.nom, a.plan_code) AS plan_nom, p.prix,
               a.statut, a.debut, a.expire, a.montant,
               CAST(julianday(date(a.expire)) - julianday(date('now')) AS INTEGER) AS jours_restants
        FROM abonnements a
        JOIN users u ON u.id = a.user_id
        LEFT JOIN plans p ON p.code = a.plan_code
        WHERE a.expire IS NOT NULL AND a.expire <> ''
        ORDER BY datetime(a.expire) ASC""").fetchall()]


@app.route("/api/admin/abonnements/echeances")
def api_admin_abonnements_echeances():
    """Qui expire bientôt, qui a expiré, qui attend une activation."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    c = db()
    lignes = _abo_lignes_echeance(c)
    actifs = [l for l in lignes if l["statut"] in ("actif", "expire", "suspendu")]
    expires = [l for l in actifs if (l["jours_restants"] is None or l["jours_restants"] < 0)]
    aujourdhui = [l for l in actifs if l["jours_restants"] == 0]
    sous_3j = [l for l in actifs if l["jours_restants"] is not None and 0 < l["jours_restants"] <= 3]
    sous_7j = [l for l in actifs if l["jours_restants"] is not None and 3 < l["jours_restants"] <= 7]
    attente = [dict(r) for r in c.execute("""
        SELECT a.id, a.user_id, u.pseudo, a.plan_code, COALESCE(p.nom,a.plan_code) AS plan_nom,
               a.montant, a.debut, a.statut
        FROM abonnements a JOIN users u ON u.id=a.user_id
        LEFT JOIN plans p ON p.code=a.plan_code
        WHERE a.statut='en_attente' ORDER BY a.id DESC LIMIT 100""").fetchall()]
    rappels = c.execute(
        "SELECT COUNT(*) FROM notifications WHERE lower(titre) LIKE '%rappel%' "
        "AND date(date)=date('now')").fetchone()[0]
    c.close()
    return jsonify({"ok": True, "expires": expires, "aujourdhui": aujourdhui,
                    "sous_3j": sous_3j, "sous_7j": sous_7j, "en_attente": attente,
                    "rappels_du_jour": rappels,
                    "compteurs": {"expires": len(expires), "aujourdhui": len(aujourdhui),
                                  "sous_3j": len(sous_3j), "sous_7j": len(sous_7j),
                                  "en_attente": len(attente)},
                    "serveur_time": datetime.datetime.now().isoformat(timespec="seconds")})


def _prolonger_abonnement(c, uid, code, jours, encaisser=False, note=""):
    """Crée ou prolonge l'abonnement d'un élève. Retourne (ok, infos)."""
    plan = c.execute("SELECT * FROM plans WHERE code=?", (code,)).fetchone()
    if not plan:
        return False, {"erreur": "Plan introuvable : " + str(code)}
    maintenant = datetime.datetime.now()
    base = maintenant
    # On repart de la fin de l'abonnement en cours si elle est encore à venir :
    # l'élève qui renouvelle avant l'échéance ne perd aucun jour.
    for r in c.execute("SELECT expire FROM abonnements WHERE user_id=? AND statut IN ('actif','expire') "
                       "AND expire IS NOT NULL AND expire<>'' ORDER BY datetime(expire) DESC LIMIT 1",
                       (uid,)).fetchall():
        try:
            fin = datetime.datetime.fromisoformat(str(r["expire"]).replace("Z", "")[:19])
            if fin > base:
                base = fin
        except Exception:
            pass
    nouvelle_fin = base + datetime.timedelta(days=int(jours or plan["duree_jours"] or 30))
    a = c.execute("SELECT id FROM abonnements WHERE user_id=? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
    if a:
        c.execute("UPDATE abonnements SET plan_code=?, statut='actif', debut=?, expire=?, montant=? WHERE id=?",
                  (code, maintenant.isoformat(), nouvelle_fin.isoformat(), plan["prix"], a["id"]))
        abo_id = a["id"]
    else:
        cur = c.execute("INSERT INTO abonnements (user_id,plan_code,statut,debut,expire,montant) "
                        "VALUES (?,?,?,?,?,?)",
                        (uid, code, "actif", maintenant.isoformat(), nouvelle_fin.isoformat(), plan["prix"]))
        abo_id = cur.lastrowid
    if encaisser:
        c.execute("UPDATE paiements SET statut='success', confirmed_at=? "
                  "WHERE user_id=? AND statut='en_attente' AND (abonnement_id IS NULL OR abonnement_id=?)",
                  (now(), uid, abo_id))
        c.execute("UPDATE abonnements SET statut='actif' WHERE user_id=? AND statut='en_attente'", (uid,))
    return True, {"abonnement_id": abo_id, "plan_code": code, "plan_nom": plan["nom"],
                  "prix": plan["prix"], "expire": nouvelle_fin.isoformat(),
                  "jours_ajoutes": int(jours or plan["duree_jours"] or 30), "note": note}


@app.route("/api/admin/abonnement/renouveler", methods=["POST"])
def api_admin_abonnement_renouveler():
    """Renouvelle (ou prolonge) l'abonnement d'un élève depuis le tableau de bord."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    c = db()
    if not uid and data.get("abonnement_id"):
        a = c.execute("SELECT user_id FROM abonnements WHERE id=?", (data["abonnement_id"],)).fetchone()
        uid = a["user_id"] if a else None
    if not uid:
        c.close()
        return jsonify({"erreur": "Élève introuvable"}), 404
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        c.close()
        return jsonify({"erreur": "Élève introuvable"}), 404
    code = (data.get("plan") or "").strip()
    if not code:
        dernier = c.execute("SELECT plan_code FROM abonnements WHERE user_id=? ORDER BY id DESC LIMIT 1",
                            (uid,)).fetchone()
        code = (dernier["plan_code"] if dernier else "") or ""
    if not code or code == "gratuit":
        c.close()
        return jsonify({"erreur": "Choisis un plan payant pour le renouvellement"}), 400
    try:
        jours = int(data.get("jours") or 0)
    except Exception:
        jours = 0
    ok, infos = _prolonger_abonnement(c, uid, code, jours or None, bool(data.get("encaisser")))
    if not ok:
        c.close()
        return jsonify({"erreur": infos.get("erreur", "Renouvellement impossible")}), 400
    c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
              (uid, "Abonnement renouvelé",
               "Ton abonnement %s est actif jusqu'au %s. Bon apprentissage !"
               % (infos["plan_nom"], str(infos["expire"])[:10]), "abonnement", 0, now()))
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Renouvellement %s pour %s → %s (jusqu'au %s)"
            % (code, u["pseudo"], int(infos["prix"]), str(infos["expire"])[:10]))
    infos.update({"ok": True, "pseudo": u["pseudo"],
                  "message": "Abonnement de %s prolongé jusqu'au %s" % (u["pseudo"], str(infos["expire"])[:10])})
    return jsonify(infos)


@app.route("/api/admin/abonnement/rappel", methods=["POST"])
def api_admin_abonnement_rappel():
    """Envoie un rappel de renouvellement : un élève, une liste, ou tous les concernés."""
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    data = request.get_json(silent=True) or {}
    try:
        fenetre = max(1, min(int(data.get("jours") or 3), 30))
    except Exception:
        fenetre = 3
    c = db()
    cibles = []
    if data.get("user_id"):
        cibles = [int(data["user_id"])]
    elif data.get("user_ids"):
        cibles = [int(x) for x in (data.get("user_ids") or []) if str(x).isdigit()]
    elif data.get("tous"):
        lignes = _abo_lignes_echeance(c)
        for l in lignes:
            if l["statut"] in ("actif", "expire") and l["jours_restants"] is not None \
                    and l["jours_restants"] <= fenetre:
                cibles.append(l["user_id"])
        cibles = list(dict.fromkeys(cibles))
    if not cibles:
        c.close()
        return jsonify({"ok": True, "envoyes": 0, "deja": 0,
                        "message": "Aucun élève à rappeler dans cette fenêtre"})
    envoyes, deja = 0, 0
    for uid in cibles:
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u:
            continue
        a = c.execute("SELECT a.plan_code, a.expire, COALESCE(p.nom,a.plan_code) AS plan_nom, p.prix "
                      "FROM abonnements a LEFT JOIN plans p ON p.code=a.plan_code "
                      "WHERE a.user_id=? ORDER BY a.id DESC LIMIT 1", (uid,)).fetchone()
        if not a:
            continue
        # Un seul rappel par élève et par jour (anti-doublon)
        doublon = c.execute("SELECT 1 FROM notifications WHERE user_id=? AND lower(titre) LIKE '%rappel%' "
                            "AND date(date)=date('now')", (uid,)).fetchone()
        if doublon:
            deja += 1
            continue
        expire_txt = str(a["expire"] or "")[:10]
        message = (data.get("message") or
                   ("Ton abonnement %s arrive à échéance le %s. Renouvelle-le depuis "
                    "l'onglet Abonnement (à partir de %s FCFA) pour ne pas perdre l'accès "
                    "au Professeur IA." % (a["plan_nom"], expire_txt, int(a["prix"] or 0))))
        c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) VALUES (?,?,?,?,?,?)",
                  (uid, "Rappel : renouvelle ton abonnement", message[:500], "rappel", 0, now()))
        envoyes += 1
    c.commit()
    c.close()
    log_sec(1, "admin_action", "Rappel d'abonnement envoyé à %d élève(s)" % envoyes)
    return jsonify({"ok": True, "envoyes": envoyes, "deja": deja,
                    "message": "%d rappel(s) envoyé(s)%s" %
                               (envoyes, (" · %d déjà rappelé(s) aujourd'hui" % deja) if deja else "")})


def _rappels_auto():
    """Rappels automatiques : J-3, J-1 et le jour de l'expiration + bascule en « expiré »."""
    time.sleep(120)
    while True:
        try:
            c = db()
            maintenant = datetime.datetime.now()
            lignes = _abo_lignes_echeance(c)
            for l in lignes:
                uid = l["user_id"]
                jr = l["jours_restants"]
                if l["statut"] == "actif" and jr is not None and jr < 0:
                    c.execute("UPDATE abonnements SET statut='expire' WHERE id=? AND statut='actif'",
                              (l["id"],))
                    if not c.execute("SELECT 1 FROM notifications WHERE user_id=? AND titre='Abonnement expiré' "
                                     "AND date(date)=date('now')", (uid,)).fetchone():
                        c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) "
                                  "VALUES (?,?,?,?,?,?)",
                                  (uid, "Abonnement expiré",
                                   "Ton abonnement %s a expiré le %s. Renouvelle-le depuis l'onglet "
                                   "Abonnement pour retrouver le Professeur IA sans limite."
                                   % (l["plan_nom"], str(l["expire"])[:10]), "rappel", 0, now()))
                    continue
                if l["statut"] not in ("actif",) or jr is None:
                    continue
                if jr in (3, 1, 0):
                    deja = c.execute(
                        "SELECT 1 FROM notifications WHERE user_id=? AND lower(titre) LIKE '%rappel%' "
                        "AND date(date)=date('now')", (uid,)).fetchone()
                    if deja:
                        continue
                    quand = "aujourd'hui" if jr == 0 else ("dans %d jour(s)" % jr)
                    c.execute("INSERT INTO notifications (user_id,titre,message,type,lu,date) "
                              "VALUES (?,?,?,?,?,?)",
                              (uid, "Rappel : renouvelle ton abonnement",
                               "Ton abonnement %s (%s) se termine %s. Renouvelle-le depuis l'onglet "
                               "Abonnement (%d FCFA) pour garder l'accès complet."
                               % (l["plan_nom"], str(l["expire"])[:10], quand,
                                  int(l["prix"] or l["montant"] or 0)), "rappel", 0, now()))
            c.commit()
            c.close()
        except Exception as e:
            try:
                _journal_erreur("rappels_auto", str(e))
            except Exception:
                pass
        time.sleep(3600)


if os.environ.get("RAPPELS_AUTO", "1") != "0":
    try:
        threading.Thread(target=_rappels_auto, daemon=True, name="rappels-abonnements").start()
    except Exception:
        pass


def ensure_indexes_perf():
    """Index manquants sur les tables chaudes (dashboard, fiches, listes)."""
    try:
        c = db()
        for req in (
            "CREATE INDEX IF NOT EXISTS idx_users_created ON users(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_users_canal ON users(canal)",
            "CREATE INDEX IF NOT EXISTS idx_users_activite ON users(derniere_activite)",
            "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)",
            "CREATE INDEX IF NOT EXISTS idx_res_user ON results(user_id)",
            "CREATE INDEX IF NOT EXISTS idx_res_user_correct ON results(user_id, correct)",
            "CREATE INDEX IF NOT EXISTS idx_res_date ON results(date)",
            "CREATE INDEX IF NOT EXISTS idx_pays_user ON paiements(user_id)",
            "CREATE INDEX IF NOT EXISTS idx_pays_statut ON paiements(statut)",
            "CREATE INDEX IF NOT EXISTS idx_abos_statut ON abonnements(statut)",
            "CREATE INDEX IF NOT EXISTS idx_abos_user_id ON abonnements(user_id, id)",
            "CREATE INDEX IF NOT EXISTS idx_logs_id ON logs_sec(id)",
            "CREATE INDEX IF NOT EXISTS idx_notifs_lu ON notifications(user_id, lu)",
            "CREATE INDEX IF NOT EXISTS idx_corr_date ON corrections(date)",
        ):
            try:
                c.execute(req)
            except Exception:
                pass
        c.commit()
        c.close()
    except Exception as e:
        print("ensure_indexes_perf:", e)


init_ai_cache()
init_reglages()
ensure_user_columns()
ensure_indexes_perf()

# Le mot de passe admin est VERROUILLÉ dans le code (ADMIN_MDP_VERROUILLE) :
# aucune variable d'environnement ni réglage en base ne peut le remplacer.
ADMIN_PASSWORD = "(verrouille)"


@app.route("/api/admin/mot_de_passe", methods=["POST"])
def api_admin_mot_de_passe():
    """Mot de passe du tableau de bord : VERROUILLÉ par décision du propriétaire.

    Il n'est plus modifiable depuis l'interface ni par la base : il vit dans
    la constante ADMIN_MDP_VERROUILLE de app.py. On répond clairement au lieu
    de faire croire à un changement qui n'aurait aucun effet.
    """
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    return jsonify({
        "ok": False,
        "verrouille": True,
        "message": "Le mot de passe du tableau de bord est verrouillé dans le code "
                   "(constante ADMIN_MDP_VERROUILLE de app.py). Il ne peut pas être "
                   "modifié depuis le dashboard, ni par variable d'environnement, "
                   "ni par la base.",
    }), 403


@app.route("/api/admin/bootstrap")
def api_admin_bootstrap():
    """Tout l'écran d'accueil du tableau de bord en UNE requête.

    Remplace six appels séparés (live, journal, tarifs, échéances, réglages,
    stats) : sur une petite instance Render, chaque aller-retour coûte ~0,6 s.
    """
    if not _admin_ok():
        return jsonify({"erreur": "Non autorisé"}), 403
    entetes = {"X-Admin-Password": request.headers.get("X-Admin-Password", "")}
    sortie = {"ok": True, "serveur_time": now()}
    avec = app.test_request_context
    for cle, fonction, qs in (
        ("live", api_admin_live, {}),
        ("logs", api_admin_logs, {"n": "150"}),
        ("plans", api_admin_plans, {}),
        ("echeances", api_admin_abonnements_echeances, {}),
        ("reglages", api_admin_reglages_get, {}),
    ):
        try:
            with avec(headers=entetes, query_string=qs):
                r = fonction()
                sortie[cle] = r.get_json() if hasattr(r, "get_json") else None
        except Exception as e:
            try:
                _journal_erreur("bootstrap:" + cle, str(e))
            except Exception:
                pass
            sortie[cle] = None
    return jsonify(sortie)


if __name__ == "__main__":
    print("🟢 ÉcoleMax Flask → http://0.0.0.0:" + str(PORT))
    app.run(host="0.0.0.0", port=PORT)
