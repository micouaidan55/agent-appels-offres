"""Annonce de test qui correspond au DCE inventé (tests/fixtures/dce_invente) : même acheteur, même remise."""

from datetime import date, datetime

from agent_ao.modeles import Annonce, Lot

IDWEB_DCE = "27-000404"


def annonce_dce() -> Annonce:
    return Annonce(
        idweb=IDWEB_DCE,
        objet="Rénovation de l'installation électrique de l'école élémentaire Jean Moulin",
        acheteur="Commune de Villeneuve-sur-Loing", departements=["77"], nature="APPEL_OFFRE",
        date_parution=date(2026, 12, 15), date_limite=datetime(2027, 2, 2, 12, 0),
        descripteurs=["Électricité", "Rénovation"],
        lots=[Lot(numero=None, intitule="Lot unique : électricité", montant_estime=None)],
        lien_consultation=None, montant_estime=None, annonces_liees=[])
