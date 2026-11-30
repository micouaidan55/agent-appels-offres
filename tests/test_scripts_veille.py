import importlib.util
from datetime import date, datetime
from pathlib import Path

import pytest

from agent_ao.modeles import Annonce, NoteAnnonce
from agent_ao.stockage import Stockage
from agent_ao.veille.veille import charger_instantane, jours_distincts

RACINE = Path(__file__).resolve().parents[1]


def script(nom):
    spec = importlib.util.spec_from_file_location(nom, RACINE / "scripts" / f"{nom}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def annonce(idweb, parution):
    return Annonce(idweb=idweb, objet="Travaux d'électricité", acheteur="X", departements=["94"],
                   nature="APPEL_OFFRE", date_parution=parution, date_limite=datetime(2027, 1, 1),
                   descripteurs=[], lots=[], lien_consultation=None, montant_estime=None, annonces_liees=[])


def note(idweb):
    return NoteAnnonce(idweb=idweb, note=60, lot_vise=None, raisons=[], points_attention=[], cout_usd=0.001)


def test_script_export_fonctionne(tmp_path, monkeypatch):
    mod = script("exporter_instantane")
    s = Stockage(tmp_path / "b.sqlite")
    s.enregistrer_annonce(annonce("26-1", date.today()))
    s.enregistrer_note(note("26-1"))
    s.close()
    monkeypatch.setattr(mod.config, "BASE", tmp_path / "b.sqlite")
    monkeypatch.setattr(mod.config, "INSTANTANE", tmp_path / "i.json")
    assert mod.main(["--jours", "30"]) == 0
    assert [a.idweb for a, _ in charger_instantane(tmp_path / "i.json")] == ["26-1"]


def test_jours_distincts(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    for i, d in [("26-1", date(2026, 11, 20)), ("26-2", date(2026, 11, 20)),
                 ("26-3", date(2026, 11, 21)), ("26-4", date(2026, 11, 22))]:
        s.enregistrer_annonce(annonce(i, d))
    for i in ("26-1", "26-2", "26-3"):
        s.enregistrer_note(note(i))
    assert jours_distincts(s, ["26-1", "26-2", "26-3", "26-4"]) == 2


def test_veille_refuse_zero_jour(capsys):
    with pytest.raises(SystemExit):
        script("veille").main(["--jours", "0"])
