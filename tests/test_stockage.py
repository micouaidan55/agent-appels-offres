import json
from datetime import date, datetime
from pathlib import Path

from agent_ao.modeles import NoteAnnonce
from agent_ao.stockage import Stockage
from agent_ao.veille.boamp import lire_avis

FIXTURES = Path(__file__).parent / "fixtures" / "boamp"
ID_INITIAL = "26-94420"
DATE_RECTIFIEE = datetime(2026, 11, 13, 12, 0)
NOTE_DE_TEST = NoteAnnonce(idweb=ID_INITIAL, note=70, lot_vise=None, raisons=["ok"], points_attention=[], cout_usd=0.01)


def avis(nom):
    return lire_avis(json.loads((FIXTURES / nom).read_text(encoding="utf-8")))


def test_nouvelle_puis_inchangee(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    a = avis("simple.json")
    assert s.enregistrer_annonce(a) == "nouvelle"
    assert s.enregistrer_annonce(a) == "inchangee"
    assert s.annonce(a.idweb) == a
    assert s.annonce("inconnu") is None


def test_annonce_modifiee_est_mise_a_jour(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    a = avis("simple.json")
    s.enregistrer_annonce(a)
    b = a.model_copy(update={"date_limite": datetime(2026, 12, 15, 12, 0)})
    assert s.enregistrer_annonce(b) == "mise_a_jour"
    assert s.annonce(a.idweb).date_limite == datetime(2026, 12, 15, 12, 0)


def test_annonces_depuis(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    a = avis("simple.json")
    s.enregistrer_annonce(a)
    s.enregistrer_annonce(avis("multilots.json"))
    assert len(s.annonces_depuis(date(2026, 1, 1))) == 2
    assert [x.idweb for x in s.annonces_depuis(a.date_parution)] != []
    assert s.annonces_depuis(date(2099, 1, 1)) == []


def test_note_enregistrer_lire_effacer(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    assert s.note("26-1") is None
    s.enregistrer_note(NOTE_DE_TEST)
    assert s.note(ID_INITIAL) == NOTE_DE_TEST
    s.effacer_note(ID_INITIAL)
    assert s.note(ID_INITIAL) is None
    s.effacer_note(ID_INITIAL)  # sans effet


def test_derniere_collecte(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    assert s.derniere_collecte() is None
    s.noter_collecte(date(2026, 11, 28))
    s.noter_collecte(date(2026, 11, 29))
    assert s.derniere_collecte() == date(2026, 11, 29)


def test_donnees_persistent(tmp_path):
    Stockage(tmp_path / "b.sqlite").enregistrer_annonce(avis("simple.json"))
    assert Stockage(tmp_path / "b.sqlite").annonce("26-109186") is not None


def test_rectificatif_met_a_jour_sans_doublon(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    s.enregistrer_annonce(avis("initial.json"))
    s.enregistrer_note(NOTE_DE_TEST)
    assert s.enregistrer_annonce(avis("rectificatif.json")) == "mise_a_jour"
    assert len(s.annonces_depuis(date(2026, 1, 1))) == 1
    assert s.annonce(ID_INITIAL).date_limite == DATE_RECTIFIEE and s.note(ID_INITIAL) is None
    assert s.annonce("26-102885") is None


def test_meme_rectificatif_deux_fois_ne_refait_pas_la_note(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    s.enregistrer_annonce(avis("initial.json"))
    s.enregistrer_annonce(avis("rectificatif.json"))
    s.enregistrer_note(NOTE_DE_TEST)  # note refaite après le rectificatif
    assert s.enregistrer_annonce(avis("rectificatif.json")) == "inchangee"
    assert s.note(ID_INITIAL) == NOTE_DE_TEST


def test_rectificatif_garde_les_lots_quand_il_n_en_a_pas(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    initial = avis("initial.json").model_copy(update={"lots": avis("multilots.json").lots})
    s.enregistrer_annonce(initial)
    s.enregistrer_annonce(avis("rectificatif.json"))
    assert s.annonce(ID_INITIAL).lots == initial.lots


def test_rectificatif_sans_nouvelle_date_garde_la_date(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    initial = avis("initial.json")
    s.enregistrer_annonce(initial)
    sans_date = avis("rectificatif.json").model_copy(update={"date_limite": None})
    assert s.enregistrer_annonce(sans_date) == "mise_a_jour"
    assert s.annonce(ID_INITIAL).date_limite == initial.date_limite


def test_rectificatif_dune_annonce_inconnue_est_stocke(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    assert s.enregistrer_annonce(avis("rectificatif.json")) == "nouvelle"
    assert s.annonce("26-102885") is not None


def test_original_recollecte_apres_rectificatif_garde_les_valeurs_rectifiees(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    original = avis("initial.json")
    s.enregistrer_annonce(original)
    s.enregistrer_annonce(avis("rectificatif.json"))
    s.enregistrer_note(NOTE_DE_TEST)
    assert s.enregistrer_annonce(original) == "inchangee"
    assert s.annonce(ID_INITIAL).date_limite == DATE_RECTIFIEE
    assert s.note(ID_INITIAL) == NOTE_DE_TEST


def test_depense_du_jour_analyses_et_autres_depenses(tmp_path):
    from datetime import date as d

    s = Stockage(tmp_path / "b.sqlite")
    s.debuter_analyse("a1", "26-1", "m", "2026-11-30T10:00:00+00:00")
    s.finir_analyse("a1", "2026-11-30T10:01:00+00:00", 2, 0.25, "termine", False, "go")
    s.debuter_analyse("a2", "26-1", "m", "2026-11-29T23:00:00+00:00")
    s.finir_analyse("a2", "2026-11-29T23:01:00+00:00", 2, 9.0, "termine", False, "go")
    s.noter_depense("note", 0.01, "2026-11-30T08:00:00+00:00")
    s.noter_depense("memoire", 0.10, "2026-11-30T09:00:00+00:00")
    s.noter_depense("memoire", 5.0, "2026-12-01T09:00:00+00:00")
    assert abs(s.depense_du_jour(d(2026, 11, 30)) - 0.36) < 1e-9
    assert s.depense_du_jour(d(2026, 11, 28)) == 0.0
