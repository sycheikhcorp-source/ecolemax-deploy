#!/usr/bin/env python3
"""ÉcoleMax — enrichissement du contenu : exercices et quiz supplémentaires.

Source : les banques de faits vérifiés de content_gen.py (SVT, histoire, géographie,
économie, informatique, arabe, anglais, espagnol, français, pays, fleuves, monts).
Chaque fait devient :
  • une question de QUIZ (catégorie du programme), et
  • un EXERCICE QCM pour chaque niveau scolaire (comme le reste de la banque).

Aucun doublon : on ignore une question déjà présente pour la même catégorie/matière.
Usage : python3 tests/ajouter_contenu.py [chemin_base]
"""
import json
import os
import random
import sqlite3
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import content_gen as G  # noqa: E402

DB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, "ecolemax.db")
NIVEAUX = ["CM1", "CM2", "6ème", "5ème", "4ème", "3ème", "2nde", "1ère", "Terminale",
           "Université L1", "Université L2", "Université L3", "Université S1", "Université S2"]


def banques_mcq():
    """(categorie_quiz, sujet_exercice, difficulte, [(question, bonne, [mauvaises], explication)])"""
    return [
        ("SVT", "svt", "moyen", list(G.SVT_FACTS) + list(G.SVT_EXTRA) + list(G.SVT_ADD2)),
        ("Histoire", "hist", "moyen", list(G.HIST_EXTRA2) + list(G.HIST_ADD2)),
        ("Géographie", "geo", "moyen", list(G.GEO_EXTRA2) + list(G.GEO_ADD2)),
        ("Économie", "eco", "moyen", list(G.ECO_FACTS) + list(G.ECO_EXTRA)),
        ("Informatique", "info", "moyen", list(G.INFO_FACTS) + list(G.INFO_EXTRA)),
        ("Arabe", "ara", "moyen", list(G.ARA_FACTS)),
        ("Français", "fr", "moyen", list(G.ACCORD_FR)),
    ]


def depuis_pays():
    """Capitales et monnaies → QCM de géographie."""
    pays = list(G.PAYS) + list(G.PAYS_UNIK)
    capitales = [p[1] for p in pays]
    monnaies = [p[3] for p in pays]
    out = []
    for p in pays:
        mauvaises = []
        for c in capitales:
            if c != p[1] and c not in mauvaises:
                mauvaises.append(c)
        if len(mauvaises) >= 3:
            out.append(("Quelle est la capitale du %s ?" % p[0], p[1], mauvaises[:3],
                        "Capitale du %s (%s), monnaie : %s." % (p[0], p[2], p[3])))
        mauv = []
        for m in monnaies:
            if m != p[3] and m not in mauv:
                mauv.append(m)
        if len(mauv) >= 3:
            out.append(("Quelle est la monnaie du %s ?" % p[0], p[3], mauv[:3],
                        "%s utilise : %s." % (p[0], p[3])))
    return out


def depuis_geo():
    out = []
    fleuves = list(G.FLEUVES)
    pays = [f[2] for f in fleuves]
    for nom, continent, etat in fleuves:
        autres = [x for x in pays if x != etat]
        random.shuffle(autres)
        if len(autres) >= 3:
            out.append(("Dans quel pays coule principalement le fleuve %s ?" % nom, etat, autres[:3],
                        "Le %s coule en %s (%s)." % (nom, etat, continent)))
    monts = list(G.MONTS)
    pays_m = [m[1] for m in monts]
    for nom, pays_n, continent in monts:
        autres = [x for x in pays_m if x != pays_n]
        random.shuffle(autres)
        if len(autres) >= 3:
            out.append(("Dans quel pays se trouve le mont %s ?" % nom, pays_n, autres[:3],
                        "Le %s se trouve en %s (%s)." % (nom, pays_n, continent)))
    return out


def depuis_vocab():
    out = []
    for mots, categorie, sujet, langue in (
            (list(G.VOCAB_EN) + list(G.VOCAB_EN2), "Anglais", "eng", "anglais"),
            (list(G.VOCAB_ES) + list(G.VOCAB_ES2), "Espagnol", "es", "espagnol")):
        mots_langue = [m[0] for m in mots]
        for mot_langue, mot_fr in mots:
            autres = [x for x in mots_langue if x != mot_langue]
            random.shuffle(autres)
            if len(autres) >= 3:
                out.append((categorie, sujet, "facile",
                            [("Comment dit-on « %s » en %s ?" % (mot_fr, langue),
                              mot_langue, autres[:3], "« %s » se dit « %s » en %s." % (mot_fr, mot_langue, langue))]))
    return out


def depuis_arabe_extra():
    out = []
    for arabe, faux, sens in G.ARA_EXTRA:
        out.append(("Que signifie « %s » en arabe ?" % arabe, sens, list(faux)[:3],
                    "« %s » signifie : %s." % (arabe, sens)))
    return out


def main():
    random.seed(7)
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    nb_quiz = nb_ex = 0

    lots = banques_mcq()
    lots.append(("Géographie", "geo", "facile", depuis_pays()))
    lots.append(("Géographie", "geo", "moyen", depuis_geo()))
    lots.append(("Arabe", "ara", "facile", depuis_arabe_extra()))
    lots += depuis_vocab()

    for categorie, sujet, difficulte, items in lots:
        deja_q = {r[0] for r in c.execute("SELECT question FROM quiz WHERE categorie=?", (categorie,))}
        deja_e = {r[0] for r in c.execute("SELECT question FROM exercises WHERE sujet_code=?", (sujet,))}
        for question, bonne, mauvaises, explication in items:
            if not question or not bonne:
                continue
            options = [str(bonne)] + [str(x) for x in mauvaises][:3]
            # dédoublonne les options
            vues, opts = set(), []
            for o in options:
                if o not in vues:
                    vues.add(o)
                    opts.append(o)
            if len(opts) < 4:
                continue
            random.shuffle(opts)
            idx = opts.index(str(bonne))
            if question not in deja_q:
                c.execute("INSERT INTO quiz (categorie,question,reponse,explication,difficulte,options,bonne_index) "
                          "VALUES (?,?,?,?,?,?,?)",
                          (categorie, question, str(idx), explication or "", difficulte,
                           json.dumps(opts, ensure_ascii=False), idx))
                deja_q.add(question)
                nb_quiz += 1
            if question not in deja_e:
                for niveau in NIVEAUX:
                    c.execute("INSERT INTO exercises (sujet_code,titre,niveau,type,question,reponse,explication,"
                              "difficulte,options,bonne_index) VALUES (?,?,?,?,?,?,?,?,?,?)",
                              (sujet, "%s — %s" % (categorie, niveau), niveau, "qcm", question,
                               str(bonne), explication or "", difficulte,
                               json.dumps(opts, ensure_ascii=False), idx))
                deja_e.add(question)
                nb_ex += len(NIVEAUX)
    c.commit()
    print("Quiz ajoutés   :", nb_quiz)
    print("Exercices ajoutés :", nb_ex)
    print("Total quiz     :", c.execute("SELECT COUNT(*) FROM quiz").fetchone()[0])
    print("Total exercices:", c.execute("SELECT COUNT(*) FROM exercises").fetchone()[0])
    c.close()


if __name__ == "__main__":
    main()
