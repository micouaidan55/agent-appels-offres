import importlib.util
from datetime import date, datetime
from pathlib import Path

from agent_ao.modeles import Annonce, Lot

RACINE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("proposer_dce", RACINE / "scripts" / "proposer_dce.py")
pd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pd)


def annonce(**kw):
    base = dict(idweb="26-1", objet="Électricité", acheteur="X", departements=["94"], nature="APPEL_OFFRE",
                date_parution=date(2026, 11, 20), date_limite=datetime(2026, 12, 3, 12, 0), descripteurs=[],
                lots=[], lien_consultation=None, montant_estime=None, annonces_liees=[])
    base.update(kw)
    return Annonce(**base)


def test_plateforme_reconnue_par_domaine_et_sous_domaine():
    assert pd.plateforme("https://www.marches-publics.gouv.fr/?page=x")[0] == "PLACE (État)"
    assert pd.plateforme("https://marches.maximilien.fr/entreprise/consultation/1")[0] == "Maximilien"
    assert pd.plateforme("https://ville.e-marchespublics.com/x")[1] == "compte gratuit demandé"


def test_plateforme_inconnue_rend_le_domaine():
    assert pd.plateforme("https://www.versailles.fr/marches") == ("www.versailles.fr", "inconnu")
    assert pd.plateforme(None) == ("", "")


def test_plateforme_ne_confond_pas_un_domaine_qui_finit_pareil():
    assert pd.plateforme("https://fauxmaximilien.fr/x")[1] == "inconnu"


def test_mention_visite():
    assert pd.mention_visite("La visite du site est obligatoire le 4 décembre.") == "obligatoire"
    assert pd.mention_visite("Une visite facultative est proposée.") == "facultative"
    assert pd.mention_visite("Modalités de visite : voir le règlement.") == "mentionnée"
    assert pd.mention_visite("Aucune mention ici.") == ""


def test_visite_obligatoire_l_emporte_sur_une_mention_facultative_ailleurs():
    texte = "Visite facultative." + " " * 300 + "Visite des locaux obligatoire sous peine d'irrecevabilité."
    assert pd.mention_visite(texte) == "obligatoire"


def test_jours_restants():
    assert pd.jours_restants(annonce(), date(2026, 11, 30)) == 3
    assert pd.jours_restants(annonce(date_limite=None), date(2026, 11, 30)) is None


def test_montant_lisible():
    assert pd.montant_lisible(annonce(montant_estime=150000.0)) == "150 000 €"
    lots = [Lot(numero="1", intitule="a", montant_estime=10000.0), Lot(numero="2", intitule="b", montant_estime=5000.0)]
    assert pd.montant_lisible(annonce(lots=lots)) == "15 000 € (somme des lots)"
    assert pd.montant_lisible(annonce()) == "non précisé"
