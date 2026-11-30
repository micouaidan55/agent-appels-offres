"""Accès aux actions payantes de la démo (veille du jour, nouvelle analyse, mémoire) : un mot de passe.

Le mot de passe est dans la variable d'environnement `AGENT_AO_MOT_DE_PASSE`. Sans elle, rien n'est autorisé :
la démo publique ne montre que les résultats déjà calculés. Après MAX_ESSAIS mots de passe faux de suite, la
session attend ATTENTE_S secondes avant un nouvel essai (frein aux essais en rafale, pas un verrou de compte).
"""

import hmac
import os

VARIABLE = "AGENT_AO_MOT_DE_PASSE"
MAX_ESSAIS = 5
ATTENTE_S = 60


def est_autorise(saisie: str) -> bool:
    attendu = os.environ.get(VARIABLE, "")
    if not attendu or not saisie:
        return False
    return hmac.compare_digest(saisie.encode("utf-8"), attendu.encode("utf-8"))


def essayer(etat, saisie: str, maintenant: float) -> tuple[bool, str | None]:
    """Un essai de mot de passe, compté dans `etat` (le session_state) : (accès ouvert, message d'erreur)."""
    bloque = etat.get("acces_bloque_jusqua", 0.0)
    if maintenant < bloque:
        return False, f"Trop d'essais : attendez {int(bloque - maintenant) + 1} s avant de réessayer."
    if est_autorise(saisie):
        etat["acces_essais"] = 0
        return True, None
    etat["acces_essais"] = etat.get("acces_essais", 0) + 1
    if etat["acces_essais"] >= MAX_ESSAIS:
        etat["acces_essais"] = 0
        etat["acces_bloque_jusqua"] = maintenant + ATTENTE_S
        return False, f"Mot de passe incorrect. Trop d'essais : attendez {ATTENTE_S} s avant de réessayer."
    return False, "Mot de passe incorrect."
