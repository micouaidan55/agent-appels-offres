from datetime import date, datetime

import pytest
from pydantic import ValidationError

from agent_ao.modeles import Analyse, Annonce, DateCle, Exigence, Lot, NoteAnnonce


def test_note_hors_bornes_refusee():
    with pytest.raises(ValidationError):
        NoteAnnonce(idweb="26-1", note=120, lot_vise=None, raisons=[], points_attention=[], cout_usd=0)
    with pytest.raises(ValidationError):
        NoteAnnonce(idweb="26-1", note=-1, lot_vise=None, raisons=[], points_attention=[], cout_usd=0)


def test_note_valide():
    n = NoteAnnonce(idweb="26-1", note=100, lot_vise=None, raisons=[], points_attention=[], cout_usd=0)
    assert n.note == 100


def test_annonce_et_lot():
    a = Annonce(idweb="26-1", objet="Électricité école", acheteur="Ville", departements=["94"], nature="APPEL_OFFRE",
                date_parution=date(2026, 11, 2), date_limite=datetime(2026, 12, 1, 12, 0), descripteurs=[],
                lots=[Lot(numero="1", intitule="Électricité", montant_estime=None)], lien_consultation=None,
                montant_estime=None, annonces_liees=[])
    assert a.lots[0].intitule == "Électricité"


def test_exigence_defauts_et_type_refuse():
    e = Exigence(texte="t", type="piece", eliminatoire=False, piece="RC.pdf", page=1, citation="c")
    assert e.citation_verifiee is None and e.couverte_par_profil is None
    with pytest.raises(ValidationError):
        Exigence(texte="t", type="autre", eliminatoire=False, piece="RC.pdf", page=1, citation="c")


def test_date_cle_nature_refusee():
    with pytest.raises(ValidationError):
        DateCle(nature="inconnue", date=datetime(2026, 12, 1), piece="p", page=1, citation="c")


def test_analyse_decision_refusee():
    base = dict(idweb="1", raisons=[], exigences=[], dates=[], criteres=[], pieces_illisibles=[], partiel=False,
                alertes=[], nb_etapes=3, cout_usd=0.1, duree_s=2.0, modele="m", date_reference=date(2026, 11, 2))
    assert Analyse(decision="go", decision_agent="a_verifier", **base).decision == "go"
    with pytest.raises(ValidationError):
        Analyse(decision="peut-etre", decision_agent="go", **base)
