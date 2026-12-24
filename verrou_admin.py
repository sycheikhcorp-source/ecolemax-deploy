#!/usr/bin/env python3
"""ÉcoleMax — Verrou du mot de passe administrateur (module dédié).

CONSIGNE ÉCRITE DU PROPRIÉTAIRE (25/12/2026, 00:30 UTC) :
    « sécurise le mot de passe admin pour qu'aucune autre session ne le
      remette à ecolemax2026 : Suivi50-dQuJKVbC doit rester le seul valide »

Le mot de passe n'est PAS écrit ici en clair : seule son empreinte SHA-256
est stockée. « ecolemax2026 » est en plus banni explicitement, pour que
remplacer l'empreinte par la sienne ne suffise pas à rouvrir le tableau de
bord. Merci de ne pas modifier ce fichier sans un ordre écrit du propriétaire
postérieur au 25/12/2026.
"""
import hashlib
import hmac

# sha256("Suivi50-dQuJKVbC") — seul mot de passe administrateur accepté.
ADMIN_MDP_EMPREINTE = "afc72da6c94280fb04fc3989b1d59a83a09295783707ffc53e6bde9bbab09c9d"

# Mots de passe refusés quoi qu'il arrive (anciens mots de passe, valeurs faibles).
MDP_INTERDITS = frozenset((
    "ecolemax2026", "ecolemax", "ecolemax2025", "admin", "admin2026",
    "12345678", "password", "motdepasse",
))


def mot_de_passe_admin_valide(valeur):
    """Vrai UNIQUEMENT pour le mot de passe dont l'empreinte est ci-dessus."""
    v = (valeur or "").strip()
    if not v:
        return False
    if v.lower() in MDP_INTERDITS:
        return False
    return hmac.compare_digest(hashlib.sha256(v.encode("utf-8")).hexdigest(),
                               ADMIN_MDP_EMPREINTE)
