# -*- coding: utf-8 -*-
"""
ÉcoleMax — moteur de réponse locale.
Répond instantanément, sans réseau, aux questions courantes :
calculs, équations, pourcentages, conjugaison, capitales, faits vérifiés.
Utilisé comme dernier recours de la chaîne IA (et comme accélérateur hors ligne).
"""
import ast as _ast
import math as _math
import operator as _op
import re as _re
import unicodedata as _ud

import content_gen as G

# ─────────────────────────────────────────────────────────────
# Sigles courants (réponse déterministe : « Que signifie ADN ? »)
# ─────────────────────────────────────────────────────────────
SIGLES = {
    "ADN": "acide désoxyribonucléique (la molécule qui porte l'information génétique)",
    "ARN": "acide ribonucléique",
    "VIH": "virus de l'immunodéficience humaine",
    "SIDA": "syndrome d'immunodéficience acquise",
    "ONU": "Organisation des Nations unies",
    "OMS": "Organisation mondiale de la santé",
    "UNESCO": "Organisation des Nations unies pour l'éducation, la science et la culture",
    "UNICEF": "Fonds des Nations unies pour l'enfance",
    "PIB": "produit intérieur brut",
    "PNB": "produit national brut",
    "IDH": "indice de développement humain",
    "CEDEAO": "Communauté économique des États de l'Afrique de l'Ouest",
    "UEMOA": "Union économique et monétaire ouest-africaine",
    "BCEAO": "Banque centrale des États de l'Afrique de l'Ouest",
    "FCFA": "franc de la Communauté financière africaine",
    "SVT": "sciences de la vie et de la Terre",
    "IA": "intelligence artificielle",
    "TIC": "technologies de l'information et de la communication",
    "ONG": "organisation non gouvernementale",
    "URSS": "Union des républiques socialistes soviétiques",
    "USA": "États-Unis d'Amérique",
    "RDC": "République démocratique du Congo",
    "PNUD": "Programme des Nations unies pour le développement",
    "FAO": "Organisation des Nations unies pour l'alimentation et l'agriculture",
    "OMC": "Organisation mondiale du commerce",
    "PMA": "pays les moins avancés",
    "QVCT": "qualité de vie au travail",
    "BD": "bande dessinée",
    "EPS": "éducation physique et sportive",
}

_MOTS_DEFINITION = ("signifie", "signifient", "veut dire", "veux dire", "veulent dire",
                    "definition", "définition", "c est quoi", "c'est quoi", "kesako")


def _essai_sigle(q):
    """« Que signifie ADN ? » → développement du sigle, réponse sûre."""
    bas = (q or "").lower()
    if not any(m in bas for m in _MOTS_DEFINITION):
        return None
    for mot in _re.findall(r"[A-Za-zÀ-ÿ]{2,8}", q or ""):
        sig = mot.upper()
        if sig in SIGLES:
            return "**%s : %s**" % (sig, SIGLES[sig])
    return None


# ─────────────────────────────────────────────────────────────
# Index de faits vérifiés
# ─────────────────────────────────────────────────────────────
FAITS = []          # [(question, reponse, explication)]
_INDEX = []         # [(mots, idx)]
_INDEX_Q = []       # mots de la QUESTION du fait uniquement (précision)

_STOP = set("""
le la les un une des du de d au aux a et ou ou est sont etait etaient quel quelle quels quelles
que qui quoi dont ou comment pourquoi combien quand dans sur sous pour par avec sans ce cet cette ces
son sa ses leur leurs mon ma mes ton ta tes notre nos votre vos il elle ils elles on nous vous je tu
the of and is are what which who how why when where a an to in on for with
explique expliquer expliquez parle parler parlez dis dire donne donnez definais definir
moi toi nous vous cest quoi qu est ce que signifie veux voudrais savoir peux pouvez
""".split())


def _norm(t):
    t = _ud.normalize("NFD", (t or "").lower())
    t = "".join(c for c in t if _ud.category(c) != "Mn")
    t = _re.sub(r"[^a-z0-9\u0600-\u06FF ]+", " ", t)
    return [w for w in t.split() if len(w) > 2 and w not in _STOP]


def _ajouter(question, reponse, explication=""):
    """Ajoute un fait de façon atomique (FAITS et _INDEX restent alignés)."""
    try:
        q = str(question)
        r = reponse if isinstance(reponse, str) else ", ".join(map(str, reponse))
        e = explication if isinstance(explication, str) else ", ".join(map(str, explication))
        mots = set(_norm(" ".join([q, r, e])))
        if not mots:
            return
        FAITS.append((q, r, e))
        _INDEX.append(mots)
        _INDEX_Q.append(set(_norm(q)))
    except Exception:
        pass


def _construire():
    if FAITS:
        return
    for f in getattr(G, "SVT_FACTS", []):
        _ajouter(f[0], f[1], f[3] if len(f) > 3 else "")
    for f in getattr(G, "ECO_FACTS", []):
        _ajouter(f[0], f[1], f[3] if len(f) > 3 else "")
    for f in getattr(G, "INFO_FACTS", []):
        _ajouter(f[0], f[1], f[3] if len(f) > 3 else "")
    for f in getattr(G, "HIST_EXTRA2", []):
        _ajouter(f[0], f[1], f[3] if len(f) > 3 else "")
    for f in getattr(G, "GEO_EXTRA2", []):
        _ajouter(f[0], f[1], f[3] if len(f) > 3 else "")
    for f in getattr(G, "ARA_FACTS", []):
        _ajouter(f[0], f[1], f[3] if len(f) > 3 else "")
    for f in getattr(G, "ARA_EXTRA", []):
        try:
            arabe, faux, sens = f[0], f[1], f[2]
            _ajouter("Comment dit-on « %s » en arabe ?" % sens, arabe,
                     "« %s » se dit %s en arabe." % (sens, arabe))
        except Exception:
            pass
    # capitales
    for p in getattr(G, "PAYS", []):
        try:
            _ajouter("Quelle est la capitale du %s ?" % p[0], p[1],
                     "Capitale du %s (%s), monnaie : %s." % (p[0], p[2], p[3]))
        except Exception:
            pass
    # monnaies
    for p in getattr(G, "PAYS", []):
        try:
            _ajouter("Quelle est la monnaie du %s ?" % p[0], p[3],
                     "La monnaie du %s est : %s. Capitale : %s." % (p[0], p[3], p[1]))
        except Exception:
            pass
    # fleuves
    for f in getattr(G, "FLEUVES", []):
        try:
            _ajouter("Où se trouve le fleuve %s ?" % f[0], "%s (%s)" % (f[1], f[2]),
                     "Le %s coule en %s, principalement en %s." % (f[0], f[1], f[2]))
        except Exception:
            pass
    # montagnes
    for m in getattr(G, "MONTS", []):
        try:
            _ajouter("Dans quel pays se trouve le %s ?" % m[0], m[1],
                     "Le %s se situe en %s (%s)." % (m[0], m[1], m[2]))
        except Exception:
            pass
    # dates historiques
    for d in getattr(G, "HIST_DATES", []):
        try:
            _ajouter("En quelle année : %s ?" % d[0], str(d[1]),
                     "%s : %s." % (d[0], d[1]))
        except Exception:
            pass
    for hp in getattr(G, "HIST_PERSONNES", []):
        try:
            _ajouter("Qui est-ce ? %s" % hp[0], str(hp[1]), "%s : %s." % (hp[0], hp[1]))
        except Exception:
            pass


SEUIL_SUR = 0.75       # correspondance sûre : réponse hors ligne immédiate
SEUIL_APPROX = 0.45    # correspondance approchée : dernier recours si le réseau échoue


def chercher_fait(question, seuil=SEUIL_APPROX):
    """Retourne (question, reponse, explication, score) du meilleur fait.

    Le score est un F1 entre les mots de la question posée et ceux de la
    QUESTION du fait (et non de sa réponse : sinon un seul mot-clé commun
    suffisait à déclencher une réponse hors sujet, p. ex. « Qu'est-ce que la
    photosynthèse ? » recevait la réponse à « Où se déroule la photosynthèse ? »).
    """
    _construire()
    mots = set(_norm(question))
    if not mots:
        return None
    if len(FAITS) != len(_INDEX):
        return None
    best, best_score = None, 0.0
    for i, idx in enumerate(_INDEX):
        if not idx:
            continue
        if not (mots & idx):
            continue
        qmots = _INDEX_Q[i] if i < len(_INDEX_Q) else set()
        if not qmots:
            continue
        inter = len(mots & qmots)
        if inter == 0:
            continue
        cov_user = inter / float(len(mots))
        cov_fait = inter / float(len(qmots))
        score = 2.0 * cov_user * cov_fait / (cov_user + cov_fait)
        if score > best_score:
            best_score, best = score, i
    if best is None or best_score < seuil:
        return None
    q, r, e = FAITS[best]
    return q, r, e, best_score


# ─────────────────────────────────────────────────────────────
# Calculs
# ─────────────────────────────────────────────────────────────
_OPS = {_ast.Add: _op.add, _ast.Sub: _op.sub, _ast.Mult: _op.mul,
        _ast.Div: _op.truediv, _ast.Pow: _op.pow, _ast.Mod: _op.mod,
        _ast.USub: _op.neg, _ast.UAdd: _op.pos, _ast.FloorDiv: _op.floordiv}


def _calc(expr):
    node = _ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, _ast.Constant):
            return n.value
        if isinstance(n, _ast.BinOp):
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, _ast.UnaryOp):
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("expression non autorisée")

    return ev(node)


def _fmt_num(x):
    if isinstance(x, float):
        if abs(x - round(x)) < 1e-9:
            return str(int(round(x)))
        return ("%.4f" % x).rstrip("0").rstrip(".")
    return str(x)


def _nb(txt):
    """Convertit « -3,5 » en float ; « » ou « + » en 1.0, « - » en -1.0."""
    txt = (txt or "").replace(" ", "").replace(",", ".")
    if txt in ("", "+"):
        return 1.0
    if txt == "-":
        return -1.0
    return float(txt)


def _resoudre_equation(t):
    """Résout ax + b = c et ax² + bx + c = d (racines réelles exactes si possible).

    Renvoie None si l'équation n'est pas reconnue — on ne devine jamais :
    mieux vaut ne pas répondre que donner un résultat faux.
    """
    if "=" not in t:
        return None
    gauche, _, droite = t.partition("=")
    droite = droite.strip().rstrip("?.! ")
    gauche = gauche.strip()
    # on enlève un éventuel préambule (« résous », « calcule »…)
    for mot in ("résous", "resous", "résoudre", "resoudre", "calcule", "trouve", "equation", "équation", ":", "?"):
        gauche = gauche.replace(mot, " ")
        droite = droite.replace(mot, " ")
    gauche = " ".join(gauche.split()).strip(" .?!")
    droite = " ".join(droite.split()).strip(" .?!")
    if not gauche or not droite:
        return None
    if not _re.fullmatch(r"[-+0-9., ]+", droite):
        return None
    try:
        d_val = _nb(droite)
    except Exception:
        return None
    var = "x"
    # ── second degré : présence de x² / x^2 / x2 ──
    if _re.search(r"x\s*(²|\^\s*2|2\b)", gauche):
        m_a = _re.search(r"([+-]?\s*\d*(?:[.,]\d+)?)\s*\*?\s*x\s*(?:²|\^\s*2|2\b)", gauche)
        reste = gauche
        a_val = 1.0
        if m_a:
            try:
                a_val = _nb(m_a.group(1))
            except Exception:
                return None
            reste = gauche[:m_a.start()] + " " + gauche[m_a.end():]
        m_b = _re.search(r"([+-]?\s*\d*(?:[.,]\d+)?)\s*\*?\s*x\b", reste)
        b_val = 0.0
        if m_b:
            try:
                b_val = _nb(m_b.group(1))
            except Exception:
                return None
            reste = reste[:m_b.start()] + " " + reste[m_b.end():]
        c_val = 0.0
        for jeton in _re.findall(r"[+-]?\s*\d+(?:[.,]\d+)?", reste):
            try:
                c_val += _nb(jeton)
            except Exception:
                pass
        c_val -= d_val
        if a_val == 0:
            return None
        delta = b_val * b_val - 4 * a_val * c_val
        eq_txt = ("%s%s² %s %s%s %s = 0"
                  % ("" if a_val == 1 else ("-" if a_val == -1 else _fmt_num(a_val)), var,
                     "+" if b_val >= 0 else "-", "" if abs(b_val) == 1 else _fmt_num(abs(b_val)), var,
                     ("+ " + _fmt_num(c_val)) if c_val >= 0 else ("- " + _fmt_num(-c_val))))
        if delta < 0:
            return ("Équation : %s\n\nΔ = b² - 4ac = %s < 0\n\n**Pas de solution réelle.**"
                    % (eq_txt, _fmt_num(delta)))
        if delta == 0:
            r = -b_val / (2 * a_val)
            return ("Équation : %s\n\nΔ = b² - 4ac = 0 → une racine double : **%s = %s**"
                    % (eq_txt, var, _fmt_num(r)))
        s = _math.sqrt(delta)
        r1 = (-b_val - s) / (2 * a_val)
        r2 = (-b_val + s) / (2 * a_val)
        if abs(r1 - round(r1)) < 1e-9:
            r1 = round(r1)
        if abs(r2 - round(r2)) < 1e-9:
            r2 = round(r2)
        return ("Équation : %s\n\nΔ = b² - 4ac = %s\n\n**%s = %s** ou **%s = %s**"
                % (eq_txt, _fmt_num(delta), var, _fmt_num(r1), var, _fmt_num(r2)))
    # ── premier degré : ax + b = c (la partie gauche doit être ENTIÈREMENT de cette forme)
    m = _re.fullmatch(r"([+-]?\s*\d*(?:[.,]\d+)?)\s*\*?\s*([a-zA-Z])\s*(?:([+-]\s*\d+(?:[.,]\d+)?))?", gauche)
    if not m:
        return None
    try:
        coef = _nb(m.group(1))
    except Exception:
        return None
    var = m.group(2)
    try:
        b_val = _nb(m.group(3)) if m.group(3) else 0.0
    except Exception:
        return None
    if coef == 0:
        return None
    x_val = (d_val - b_val) / coef
    if abs(x_val - round(x_val)) < 1e-9:
        x_val = round(x_val)
    etapes = "%s%s %s = %s" % ("" if coef == 1 else ("-" if coef == -1 else _fmt_num(coef)), var,
                               ("+ " + _fmt_num(b_val)) if b_val >= 0 else ("- " + _fmt_num(-b_val)),
                               _fmt_num(d_val))
    return ("Équation : %s\n\nOn isole %s : %s%s = %s %s\n\n**%s = %s**"
            % (etapes, var, "" if coef == 1 else _fmt_num(coef), var, _fmt_num(d_val),
               ("- " + _fmt_num(b_val)) if b_val >= 0 else ("+ " + _fmt_num(-b_val)),
               var, _fmt_num(x_val)))


def _essai_calcul(q):
    t = q.lower()
    t = t.replace("×", "*").replace("x", "*") if _re.search(r"\d\s*[x×]\s*\d", t) else t
    t = (t.replace("÷", "/").replace("²", "^2").replace("³", "^3")
          .replace("plus", "+").replace("moins", "-").replace("fois", "*").replace("multiplié par", "*")
          .replace("divisé par", "/").replace("sur", "/"))

    # pourcentage : "combien font 15 % de 200"
    m = _re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:de|du|des)\s*(\d+(?:[.,]\d+)?)", t)
    if m:
        a = float(m.group(1).replace(",", "."))
        b = float(m.group(2).replace(",", "."))
        return "%s %% de %s = **%s**" % (_fmt_num(a), _fmt_num(b), _fmt_num(a * b / 100.0))

    # ── Équations (linéaires ET du second degré) ──────────────────────────
    eq = _resoudre_equation(t)
    if eq:
        return eq

    # expression pure
    expr = _re.sub(r"[^0-9+\-*/().^ %]", "", t)
    expr = expr.replace("^", "**").strip()
    if not expr or not _re.search(r"\d", expr) or not _re.search(r"[+\-*/]", expr):
        return None
    try:
        val = _calc(expr)
        return "**%s = %s**" % (expr.replace("**", "^"), _fmt_num(val))
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────
# Conjugaison
# ─────────────────────────────────────────────────────────────
_TEMPS = {"présent": "présent", "present": "présent", "imparfait": "imparfait",
          "futur": "futur", "conditionnel": "conditionnel", "subjonctif": "subjonctif"}
_PERS = ["je", "tu", "il / elle", "nous", "vous", "ils / elles"]


def _essai_conjugaison(q):
    t = q.lower()
    if not _re.search(r"conjugu|conjugaison|\bverbe\b", t):
        return None
    temps = None
    for k, v in _TEMPS.items():
        if k in t:
            temps = v
            break
    if not temps:
        temps = "présent"
    m = _re.search(r"(?:verbe\s+|conjugue\s+(?:le\s+verbe\s+)?)([a-zà-ÿéèêëîïôöûüç\-]+)", t)
    if not m:
        return None
    verbe = m.group(1)
    table = getattr(G, "VERBES_FR", {})
    if verbe not in table or temps not in table[verbe]:
        return None
    formes = table[verbe][temps]
    lignes = ["- **%s** %s" % (p, f) for p, f in zip(_PERS, formes)]
    return "Conjugaison de **%s** au **%s** :\n\n%s" % (verbe, temps, "\n".join(lignes))


# ─────────────────────────────────────────────────────────────
# Point d'entrée
# ─────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────
# Recherche dans les leçons (table `cours`)
# ─────────────────────────────────────────────────────────────
_COURS_CACHE = {"t": 0.0, "index": []}


def _charge_cours(conn):
    """Indexe les leçons en mémoire (rechargé toutes les 10 minutes)."""
    import time as _t
    if _COURS_CACHE["index"] and (_t.time() - _COURS_CACHE["t"]) < 600:
        return _COURS_CACHE["index"]
    index = []
    try:
        for r in conn.execute("SELECT titre, contenu FROM cours"):
            titre, contenu = (r[0] or ""), (r[1] or "")
            index.append((titre, contenu, set(_norm(titre + " " + contenu[:600]))))
    except Exception:
        pass
    _COURS_CACHE["index"] = index
    _COURS_CACHE["t"] = _t.time()
    return index


def chercher_cours(question, conn, seuil=0.45):
    """Retourne (titre, extrait) de la leçon la plus proche."""
    mots = set(_norm(question))
    if not mots:
        return None
    best, score_best = None, 0.0
    for titre, contenu, idx in _charge_cours(conn):
        if not idx:
            continue
        inter = len(mots & idx)
        if inter == 0:
            continue
        score = (inter / float(len(mots))) * (0.6 + 0.4 * min(1.0, inter / 2.0))
        if score > score_best:
            score_best, best = score, (titre, contenu)
    if best is None or score_best < seuil:
        return None
    titre, contenu = best
    extrait = contenu.strip()
    if len(extrait) > 1100:
        extrait = extrait[:1100].rsplit("\n", 1)[0] + "\n…"
    return titre, extrait


_AUCUNE = ("Je n'ai pas trouvé de réponse précise hors ligne. Reformule ta question "
           "en une phrase courte (ex. « Quelle est la capitale du Mali ? », "
           "« Combien font 25 % de 80 ? »). Le professeur IA en ligne répondra "
           "en détail dès que la connexion le permet.")


def reponse_avec_score(question, conn=None, seuil=SEUIL_APPROX):
    """Réponse hors ligne + indice de confiance (0.0 → 1.0).

    Permet à l'appelant de choisir sa stratégie :
      • score >= SEUIL_SUR   → on répond tout de suite, sans réseau ;
      • SEUIL_APPROX <= score < SEUIL_SUR → réponse approchée, à n'utiliser
        que si le professeur IA en ligne n'a pas pu répondre ;
      • score 0 → aucune correspondance (texte vide).
    """
    q = (question or "").strip()
    if not q:
        return "", 0.0

    # 1) calculs, conjugaisons et sigles : déterministes, donc toujours sûrs
    for essai in (_essai_sigle, _essai_calcul, _essai_conjugaison):
        try:
            r = essai(q)
        except Exception:
            r = None
        if r:
            return r, 1.0

    # 2) fait vérifié de la bibliothèque
    try:
        hit = chercher_fait(q, seuil)
    except Exception:
        hit = None
    if hit:
        hq, hr, he, score = hit
        txt = "**Réponse : %s**" % hr
        if he:
            txt += "\n\n%s" % he
        if hq and _norm(hq) != _norm(q):
            txt += "\n\n_Question liée : %s_" % hq
        return txt, float(score)

    # 3) cours enregistrés en base
    if conn is not None:
        try:
            cr = chercher_cours(q, conn)
            if cr:
                return "**%s**\n\n%s" % (cr[0], cr[1]), 0.8
        except Exception:
            pass

    return "", 0.0


def repondre_localement(question, conn=None, seuil=SEUIL_APPROX, strict=False):
    """Réponse hors ligne en texte (compatibilité).

    strict=True n'accepte que les correspondances sûres (score >= SEUIL_SUR).
    """
    txt, score = reponse_avec_score(question, conn, seuil)
    if not txt or (strict and score < SEUIL_SUR):
        return _AUCUNE
    return txt


def confiance(question, conn=None):
    """Score de confiance seul (0.0 si aucune correspondance)."""
    try:
        _txt, sc = reponse_avec_score(question, conn)
        return sc
    except Exception:
        return 0.0


if __name__ == "__main__":
    tests = [
        "Combien font 21 × 3 ?",
        "25 % de 80",
        "Résous 3x + 5 = 20",
        "Quelle est la capitale du Sénégal ?",
        "Quelle est la capitale du Mali ?",
        "Qui était Mansa Moussa ?",
        "Que signifie HTML ?",
        "Quelle est la monnaie du Sénégal ?",
        "Conjugue le verbe être au présent",
        "Conjugue aller au futur",
        "Quel organe pompe le sang ?",
        "En quelle année l'indépendance du Sénégal ?",
    ]
    for t in tests:
        print("Q:", t)
        print("  →", repondre_localement(t).replace("\n", " / ")[:170])
        print()
