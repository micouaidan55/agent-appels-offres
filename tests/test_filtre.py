from datetime import date, datetime

from agent_ao.modeles import Annonce, Lot
from agent_ao.profil import charger_profil
from agent_ao.veille.filtre import filtrer

REF = date(2026, 11, 29)
PROFIL = charger_profil()


def annonce(**kw):
    base = dict(
        idweb="26-1",
        objet="Travaux d'électricité courants forts",
        acheteur="Ville de Test",
        departements=["94"],
        nature="APPEL_OFFRE",
        date_parution=date(2026, 11, 20),
        date_limite=datetime(2026, 12, 20, 12, 0),
        descripteurs=[],
        lots=[],
        lien_consultation=None,
        montant_estime=None,
        annonces_liees=[],
    )
    base.update(kw)
    return Annonce(**base)


def test_annonce_conforme_gardee():
    assert filtrer(annonce(), PROFIL, REF) == (True, "")


def test_nature_autre_ecartee():
    assert filtrer(annonce(nature="ATTRIBUTION"), PROFIL, REF) == (False, "nature")


def test_rectificatif_orphelin_ecarte():
    a = annonce(nature="RECTIFICATIF", annonces_liees=["26-0"])
    assert filtrer(a, PROFIL, REF) == (False, "nature")


def test_hors_zone():
    assert filtrer(annonce(departements=["13"]), PROFIL, REF) == (False, "hors_zone")


def test_un_departement_dans_la_zone_suffit():
    assert filtrer(annonce(departements=["13", "92"]), PROFIL, REF)[0]


def test_delai_trop_court():
    a = annonce(date_limite=datetime(2026, 12, 5, 12, 0))
    assert filtrer(a, PROFIL, REF) == (False, "delai_trop_court")


def test_delai_exactement_minimum_garde():
    a = annonce(date_limite=datetime(2026, 12, 9, 12, 0))
    assert filtrer(a, PROFIL, REF)[0]


def test_sans_date_limite_garde():
    assert filtrer(annonce(date_limite=None), PROFIL, REF)[0]


def test_hors_metier():
    a = annonce(objet="Fourniture de denrées alimentaires", descripteurs=["Alimentation"])
    assert filtrer(a, PROFIL, REF) == (False, "hors_metier")


LOTS_MULTICORPS = [
    Lot(numero="1", intitule="Gros oeuvre", montant_estime=None),
    Lot(numero="5", intitule="Électricité courants forts et faibles", montant_estime=None),
]


def test_lot_electricite_dans_marche_multicorps_garde():
    a = annonce(objet="Réhabilitation du groupe scolaire", lots=LOTS_MULTICORPS)
    assert filtrer(a, PROFIL, REF)[0]


def test_lot_electricite_seul_signal_garde():
    # objet sans mot-clé : seul l'intitulé du lot permet de garder l'annonce
    a = annonce(objet="Construction du groupe scolaire", lots=LOTS_MULTICORPS)
    assert filtrer(a, PROFIL, REF)[0]
    assert not filtrer(a.model_copy(update={"lots": LOTS_MULTICORPS[:1]}), PROFIL, REF)[0]


def test_fourniture_materiel_electrique_ecartee_si_descripteur_fournitures_seul():
    a = annonce(objet="Achat de matériel", descripteurs=["Fournitures"])
    assert filtrer(a, PROFIL, REF) == (False, "hors_metier")


def test_descripteur_du_profil_suffit():
    a = annonce(objet="Travaux divers", descripteurs=["Éclairage"])
    assert filtrer(a, PROFIL, REF)[0]


def test_accents_ignores():
    assert filtrer(annonce(objet="MARCHE D'ELECTRICITE"), PROFIL, REF)[0]
    assert filtrer(annonce(objet="Travaux", descripteurs=["ECLAIRAGE"]), PROFIL, REF)[0]


def test_montant_trop_bas_ecarte():
    a = annonce(lots=[Lot(numero="1", intitule="Électricité", montant_estime=10000)])
    assert filtrer(a, PROFIL, REF) == (False, "montant_hors_fourchette")


def test_montant_trop_haut_ecarte():
    a = annonce(montant_estime=5_000_000)
    assert filtrer(a, PROFIL, REF) == (False, "montant_hors_fourchette")


def test_montant_inconnu_garde():
    a = annonce(lots=[Lot(numero="1", intitule="Électricité", montant_estime=None)])
    assert filtrer(a, PROFIL, REF)[0]


def test_un_lot_metier_dans_la_fourchette_garde():
    a = annonce(lots=[Lot(numero="1", intitule="Électricité", montant_estime=10000),
                      Lot(numero="2", intitule="Courants faibles", montant_estime=100000)])
    assert filtrer(a, PROFIL, REF)[0]


def test_lot_hors_metier_ne_compte_pas_pour_le_montant():
    a = annonce(lots=[Lot(numero="1", intitule="Électricité", montant_estime=100000),
                      Lot(numero="2", intitule="Peinture", montant_estime=9_000_000)])
    assert filtrer(a, PROFIL, REF)[0]


def test_descripteur_boamp_avec_precision_correspond():
    a = annonce(objet="Travaux divers", descripteurs=["Electricité (travaux)"])
    assert filtrer(a, PROFIL, REF)[0]


def test_pluriel_tolere():
    a = annonce(objet="FOURNITURE, INSTALLATION DE BORNES DE RECHARGE POUR VEHICULES")
    assert filtrer(a, PROFIL, REF)[0]
    a = annonce(objet="MAINTENANCE DES INFRASTRUCTURES ELECTRIQUES")
    assert filtrer(a, PROFIL, REF)[0]


def test_mot_entier_led_pas_dans_filled():
    assert filtrer(annonce(objet="Filled forms"), PROFIL, REF) == (False, "hors_metier")


def test_departements_vides_gardee():
    assert filtrer(annonce(departements=[]), PROFIL, REF)[0]


def test_montant_exactement_aux_bornes_garde():
    for m in (PROFIL.montant_min, PROFIL.montant_max):
        assert filtrer(annonce(montant_estime=m), PROFIL, REF)[0]


def test_multicorps_total_hors_fourchette_garde_si_aucun_lot_metier_chiffre():
    a = annonce(
        montant_estime=9_000_000,
        lots=[Lot(numero="1", intitule="Gros oeuvre", montant_estime=None),
              Lot(numero="5", intitule="Électricité", montant_estime=None)],
    )
    assert filtrer(a, PROFIL, REF)[0]
    b = annonce(objet="Travaux d'électricité", montant_estime=9_000_000,
                lots=[Lot(numero="1", intitule="Gros oeuvre", montant_estime=None)])
    assert filtrer(b, PROFIL, REF)[0]
