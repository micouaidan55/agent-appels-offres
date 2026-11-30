from datetime import date, datetime

from agent_ao.config import MODELE_VEILLE
from agent_ao.modeles import Annonce, Lot
from agent_ao.profil import charger_profil
from agent_ao.veille.notation import noter
from tests.faux_client import FauxClient, reponse

REF = date(2026, 11, 29)
PROFIL = charger_profil()
BON = {"note": 82, "lot_vise": "2", "raisons": ["courants forts"], "points_attention": ["visite obligatoire"]}


def annonce():
    return Annonce(idweb="26-1", objet="Travaux d'électricité", acheteur="Ville de Test",
                   departements=["94"], nature="APPEL_OFFRE", date_parution=date(2026, 11, 20),
                   date_limite=datetime(2026, 12, 20, 12, 0), descripteurs=[],
                   lots=[Lot(numero="2", intitule="Électricité", montant_estime=90000.0)],
                   lien_consultation=None, montant_estime=None, annonces_liees=[])


def test_noter_lit_la_sortie_structuree():
    client = FauxClient([reponse(BON)])
    n = noter(annonce(), PROFIL, REF, client)
    assert (n.idweb, n.note, n.lot_vise) == ("26-1", 82, "2")
    assert n.raisons == ["courants forts"] and n.points_attention == ["visite obligatoire"]
    assert n.cout_usd > 0
    kw = client.appels[0]
    assert kw["model"] == MODELE_VEILLE
    assert kw["tool_choice"] == {"type": "tool", "name": "noter_annonce"}
    schema = kw["tools"][0]["input_schema"]
    assert "cout_usd" not in schema["properties"] and "note" in schema["properties"]
    assert "Travaux d'électricité" in kw["messages"][0]["content"]


def test_sortie_invalide_une_fois_puis_bonne():
    client = FauxClient([reponse({"note": 500}), reponse(BON)])
    n = noter(annonce(), PROFIL, REF, client)
    assert n.note == 82 and len(client.appels) == 2


def test_sortie_invalide_deux_fois_donne_zero():
    client = FauxClient([reponse({"note": 500})])
    n = noter(annonce(), PROFIL, REF, client)
    assert n.note == 0 and n.raisons == ["note impossible"]
    assert len(client.appels) == 2 and n.cout_usd > 0


def test_max_tokens_compte_comme_invalide():
    tronque = reponse(BON)
    tronque.stop_reason = "max_tokens"
    client = FauxClient([tronque, reponse(BON)])
    n = noter(annonce(), PROFIL, REF, client)
    assert n.note == 82 and len(client.appels) == 2
    client2 = FauxClient([tronque])
    n2 = noter(annonce(), PROFIL, REF, client2)
    assert n2.note == 0 and n2.raisons == ["note impossible"]


def test_plafond_de_sortie_vient_de_config():
    from agent_ao.config import MAX_TOKENS_VEILLE
    client = FauxClient([reponse(BON)])
    noter(annonce(), PROFIL, REF, client)
    assert client.appels[0]["max_tokens"] == MAX_TOKENS_VEILLE
    props = client.appels[0]["tools"][0]["input_schema"]["properties"]
    assert props["raisons"]["maxItems"] == 3


def test_consigne_donne_delai_departements_et_place_des_lots_sans_numero():
    a = annonce().model_copy(update={"departements": ["76", "75"], "lots": [
        Lot(numero=None, intitule="Gros œuvre", montant_estime=None),
        Lot(numero=None, intitule="Électricité CFO - CFA", montant_estime=None)]})
    client = FauxClient([reponse(BON)])
    noter(a, PROFIL, REF, client)
    texte = client.appels[0]["messages"][0]["content"]
    assert "20/12/2026 (21 jours pour répondre)" in texte
    assert "Départements cités : 76, 75" in texte
    assert "- lot ? (2e de la liste) : Électricité CFO - CFA" in texte
    assert "ne baisse pas la note parce que les autres lots" in texte
