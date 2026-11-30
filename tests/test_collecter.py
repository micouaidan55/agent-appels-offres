import importlib.util
import json
from datetime import date
from pathlib import Path

from agent_ao.stockage import Stockage
from agent_ao.veille import collecte

RACINE = Path(__file__).resolve().parents[1]
FIXTURES = RACINE / "tests" / "fixtures" / "boamp"


def charger_script():
    spec = importlib.util.spec_from_file_location("collecter", RACINE / "scripts" / "collecter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def brut(nom):
    return json.loads((FIXTURES / nom).read_text(encoding="utf-8"))


def test_collecte_premiere_fois_puis_lendemain(tmp_path, monkeypatch):
    mod = charger_script()
    appels = []

    def faux(depuis, jusqu_a, client=None):
        appels.append((depuis, jusqu_a))
        return [brut("rectificatif.json"), brut("initial.json"), {"objet": "illisible"}]

    monkeypatch.setattr(collecte, "recuperer_avis", faux)
    s = Stockage(tmp_path / "b.sqlite")
    compte = mod.collecter(s, date(2026, 11, 29))
    assert appels == [(date(2026, 10, 30), date(2026, 11, 29))]
    assert compte == {"nouvelle": 1, "mise_a_jour": 1, "inchangee": 0, "ignoree": 1}
    assert s.derniere_collecte() == date(2026, 11, 29)
    mod.collecter(s, date(2026, 11, 30))
    assert appels[1] == (date(2026, 11, 29), date(2026, 11, 30))


def test_ordre_numerique_des_identifiants():
    assert charger_script()._ordre("26-94420") < charger_script()._ordre("26-102885")
