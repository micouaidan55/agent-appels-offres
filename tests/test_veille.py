import inspect
import logging
from datetime import date, datetime

from agent_ao.modeles import Annonce, Lot, NoteAnnonce
from agent_ao.profil import charger_profil
from agent_ao.stockage import Stockage
from agent_ao.veille import collecte
from agent_ao.veille.boamp import BoampIndisponible
from agent_ao.veille.veille import (charger_instantane, date_instantane, exporter_instantane,
                                    lancer_veille)
from tests.faux_client import FauxClient, reponse

REF = date(2026, 11, 29)
PROFIL = charger_profil()


def annonce(idweb, objet="Travaux d'électricité courants forts", **kw):
    base = dict(idweb=idweb, objet=objet, acheteur="Ville de Test", departements=["94"],
                nature="APPEL_OFFRE", date_parution=date(2026, 11, 20),
                date_limite=datetime(2026, 12, 20, 12, 0), descripteurs=[],
                lots=[Lot(numero="1", intitule="Électricité", montant_estime=None)],
                lien_consultation=None, montant_estime=None, annonces_liees=[])
    base.update(kw)
    return Annonce(**base)


def rep(note):
    return reponse({"note": note, "lot_vise": None, "raisons": ["r"], "points_attention": []})


def stock(tmp_path, *annonces):
    s = Stockage(tmp_path / "b.sqlite")
    for a in annonces:
        s.enregistrer_annonce(a)
    return s


def test_veille_ne_renote_pas_une_annonce_deja_notee(tmp_path):
    s = stock(tmp_path, annonce("26-1"), annonce("26-2"))
    client = FauxClient([rep(70)])
    lancer_veille(s, PROFIL, REF, client, collecter=False)
    assert len(client.appels) == 2
    lancer_veille(s, PROFIL, REF, client, collecter=False)
    assert len(client.appels) == 2


def test_veille_ecarte_les_annonces_filtrees(tmp_path):
    s = stock(tmp_path, annonce("26-1"), annonce("26-2", objet="Fourniture de mobilier", lots=[]))
    client = FauxClient([rep(70)])
    res = lancer_veille(s, PROFIL, REF, client, collecter=False)
    assert [a.idweb for a, _ in res] == ["26-1"] and len(client.appels) == 1


def test_veille_trie_par_note(tmp_path):
    s = stock(tmp_path, annonce("26-1"), annonce("26-2"), annonce("26-3"))
    client = FauxClient([rep(40), rep(90), rep(65)])
    res = lancer_veille(s, PROFIL, REF, client, collecter=False)
    assert [n.note for _, n in res] == [90, 65, 40]
    assert [a.idweb for a, _ in res] == ["26-2", "26-3", "26-1"]


def test_boamp_indisponible_garde_les_annonces_connues(tmp_path, monkeypatch, caplog):
    s = stock(tmp_path, annonce("26-1"))

    def panne(*a, **k):
        raise BoampIndisponible("hors service")

    monkeypatch.setattr(collecte, "recuperer_avis", panne)
    with caplog.at_level(logging.WARNING):
        res = lancer_veille(s, PROFIL, REF, FauxClient([rep(80)]), collecter=True)
    assert [a.idweb for a, _ in res] == ["26-1"]
    assert "indisponible" in caplog.text.lower()


def test_budget_arrete_les_notes(tmp_path):
    s = stock(tmp_path, annonce("26-1"), annonce("26-2"))
    client = FauxClient([rep(70)])
    res = lancer_veille(s, PROFIL, REF, client, collecter=False, budget_usd=1e-9)
    assert len(client.appels) == 1 and len(res) == 1


def test_instantane_aller_retour(tmp_path):
    s = stock(tmp_path, annonce("26-1"), annonce("26-2"))
    s.enregistrer_note(NoteAnnonce(idweb="26-1", note=30, lot_vise=None, raisons=["a"],
                                   points_attention=[], cout_usd=0.001))
    s.enregistrer_note(NoteAnnonce(idweb="26-2", note=80, lot_vise="1", raisons=["b"],
                                   points_attention=["c"], cout_usd=0.002))
    chemin = tmp_path / "x" / "inst.json"
    exporter_instantane(s, chemin, date_reference=REF)
    lu = charger_instantane(chemin)
    assert [a.idweb for a, _ in lu] == ["26-2", "26-1"]
    assert lu[0][0] == s.annonce("26-2") and lu[0][1] == s.note("26-2")
    assert date_instantane(chemin) == REF


def test_instantane_ancien_format_sans_date(tmp_path):
    s = stock(tmp_path, annonce("26-1"))
    s.enregistrer_note(NoteAnnonce(idweb="26-1", note=30, lot_vise=None, raisons=["a"],
                                   points_attention=[], cout_usd=0.001))
    chemin = tmp_path / "i.json"
    exporter_instantane(s, chemin, date_reference=REF)
    import json
    chemin.write_text(json.dumps(json.loads(chemin.read_text())["annonces"]))  # liste seule, comme avant
    assert [a.idweb for a, _ in charger_instantane(chemin)] == ["26-1"]
    assert date_instantane(chemin) is None


def test_instantane_limite_aux_jours(tmp_path):
    s = stock(tmp_path, annonce("26-1", date_parution=date(2026, 9, 1)))
    s.enregistrer_note(NoteAnnonce(idweb="26-1", note=30, lot_vise=None, raisons=[],
                                   points_attention=[], cout_usd=0.0))
    exporter_instantane(s, tmp_path / "i.json", jours=30, date_reference=REF)
    assert charger_instantane(tmp_path / "i.json") == []


def test_date_reference_obligatoire_a_l_export():
    p = inspect.signature(exporter_instantane).parameters["date_reference"]
    assert p.default is inspect.Parameter.empty


def test_note_impossible_non_enregistree_et_retentee(tmp_path, caplog):
    s = stock(tmp_path, annonce("26-1"))
    echec = reponse({"note": 500})
    bilan = {}
    with caplog.at_level(logging.WARNING):
        res = lancer_veille(s, PROFIL, REF, FauxClient([echec]), collecter=False, bilan=bilan)
    assert res == [] and s.note("26-1") is None
    assert bilan["echecs"] == 1 and bilan["notees"] == 0 and bilan["depense"] > 0
    assert "26-1" in caplog.text
    client = FauxClient([rep(70)])
    res = lancer_veille(s, PROFIL, REF, client, collecter=False)
    assert len(client.appels) == 1 and res[0][1].note == 70


def test_chaque_note_est_comptee_dans_la_depense_du_jour(tmp_path):
    from datetime import datetime as dt, timezone

    s = stock(tmp_path, annonce("26-1"))
    bilan = {}
    lancer_veille(s, PROFIL, REF, FauxClient([reponse({"note": 500})]), collecter=False, bilan=bilan)
    assert s.depense_du_jour(dt.now(timezone.utc).date()) == bilan["depense"] > 0
