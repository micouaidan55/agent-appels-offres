"""Collecte des avis du BOAMP dans le stockage (utilisée par le script et par la veille)."""

from datetime import date, timedelta

from agent_ao.stockage import Stockage
from agent_ao.veille.boamp import lire_avis, recuperer_avis


def _ordre(idweb) -> tuple[int, ...]:
    """« 26-94420 » avant « 26-102885 » : on compare les nombres, pas les chaînes."""
    return tuple(int(x) for x in str(idweb).split("-") if x.isdigit())


def collecter(stockage: Stockage, aujourd_hui: date) -> dict[str, int]:
    derniere = stockage.derniere_collecte()
    # Recouvrement d'un jour : les avis parus plus tard le jour de la dernière collecte ne sont pas perdus
    depuis = derniere if derniere else aujourd_hui - timedelta(days=30)
    compte = {"nouvelle": 0, "mise_a_jour": 0, "inchangee": 0, "ignoree": 0}
    if depuis > aujourd_hui:
        return compte
    brut = recuperer_avis(depuis, aujourd_hui)
    # Les avis les plus anciens d'abord : un rectificatif arrive après l'annonce qu'il corrige
    brut.sort(key=lambda b: (str(b.get("dateparution")), _ordre(b.get("idweb"))))
    for b in brut:
        try:
            compte[stockage.enregistrer_annonce(lire_avis(b))] += 1
        except ValueError:
            compte["ignoree"] += 1
    stockage.noter_collecte(aujourd_hui)
    return compte
