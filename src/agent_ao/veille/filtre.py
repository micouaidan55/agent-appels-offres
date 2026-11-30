"""Filtre du code : écarte sans appeler de modèle les annonces hors cible."""

from datetime import date

from agent_ao.config import DELAI_MIN_JOURS
from agent_ao.modeles import Annonce
from agent_ao.profil import Profil
from agent_ao.texte import mots


def _normaliser(texte: str) -> str:
    """Mots normalisés (voir agent_ao.texte), bordés d'espaces pour chercher des mots entiers."""
    return " " + " ".join(mots(texte)) + " "


def _contient(texte: str, termes: list[str]) -> bool:
    """Un terme du profil figure dans le texte, en mots entiers (« LED » ne trouve pas « filled »)."""
    t = _normaliser(texte)
    return any(_normaliser(terme) in t for terme in termes if terme.strip())


def filtrer(a: Annonce, profil: Profil, date_reference: date) -> tuple[bool, str]:
    """Rend (garde, raison). Raison vide si l'annonce est gardée."""
    if a.nature != "APPEL_OFFRE":
        return False, "nature"

    if a.departements and not set(a.departements) & set(profil.departements):
        return False, "hors_zone"

    if a.date_limite is not None:
        if (a.date_limite.date() - date_reference).days < DELAI_MIN_JOURS:
            return False, "delai_trop_court"

    termes = profil.mots_cles
    lots_metier = [lot for lot in a.lots if _contient(lot.intitule, termes)]
    metier = (
        any(_contient(d, profil.descripteurs) for d in a.descripteurs)
        or _contient(a.objet, termes)
        or bool(lots_metier)
    )
    if not metier:
        return False, "hors_metier"

    # Montants des lots du métier ; le montant de l'annonce ne sert que s'il n'y a aucun lot
    # (sinon il couvre aussi les autres corps d'état). Aucun montant à juger : on garde.
    montants = [lot.montant_estime for lot in lots_metier] if a.lots else [a.montant_estime]
    if montants and all(
        m is not None and not profil.montant_min <= m <= profil.montant_max for m in montants
    ):
        return False, "montant_hors_fourchette"

    return True, ""
