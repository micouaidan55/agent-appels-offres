"""evals/dossiers.yaml : refus tant que Michael n'a pas validé, et forme du jeu (mélange voulu par la spec §10)."""

import pytest
import yaml

from evals.jeu_dossiers import (CHAMPS, DECISIONS, JeuNonValide, charger_jeu_dossiers, lire_jeu_dossiers,
                                non_valides)


def _ecrire(tmp_path, valides):
    dossiers = [{"idweb": f"26-{i}", "decision_attendue": "go", "valide_par_michael": v} for i, v in enumerate(valides)]
    chemin = tmp_path / "dossiers.yaml"
    chemin.write_text(yaml.safe_dump({"dossiers": dossiers}), encoding="utf-8")
    return chemin


def test_refuse_si_une_entree_nest_pas_validee(tmp_path):
    with pytest.raises(JeuNonValide, match="26-1"):
        charger_jeu_dossiers(_ecrire(tmp_path, [True, False, True]))


def test_valeur_absente_vaut_non_validee(tmp_path):
    chemin = tmp_path / "dossiers.yaml"
    chemin.write_text(yaml.safe_dump({"dossiers": [{"idweb": "26-9"}]}), encoding="utf-8")
    with pytest.raises(JeuNonValide):
        charger_jeu_dossiers(chemin)


def test_charge_si_tout_est_valide(tmp_path):
    assert len(charger_jeu_dossiers(_ecrire(tmp_path, [True, True]))) == 2


def test_le_vrai_jeu_est_refuse_avant_validation():
    dossiers = lire_jeu_dossiers()
    if not non_valides(dossiers):
        pytest.skip("jeu validé par Michael : le refus est couvert par test_refuse_si_une_entree_nest_pas_validee")
    with pytest.raises(JeuNonValide):
        charger_jeu_dossiers()


def test_dix_dossiers_complets():
    dossiers = lire_jeu_dossiers()
    assert len(dossiers) == 10 and len({d["idweb"] for d in dossiers}) == 10
    for d in dossiers:
        assert all(c in d for c in CHAMPS), d["idweb"]
        assert d["decision_attendue"] in DECISIONS and d.get("raison")
    assert sum(d["controle_complet"] for d in dossiers) == 2


def test_au_moins_trois_no_go():
    assert sum(d["decision_attendue"] == "no-go" for d in lire_jeu_dossiers()) >= 3


def test_au_moins_trois_marches_en_plusieurs_lots():
    multi = [d for d in lire_jeu_dossiers() if d["nb_lots"] > 1]
    assert len(multi) >= 3
    assert all(d["lot"] for d in multi)  # le lot visé est dit


def test_les_deux_relus_en_entier_sont_un_go_et_un_no_go():
    complets = {d["decision_attendue"] for d in lire_jeu_dossiers() if d["controle_complet"]}
    assert complets == {"go", "no-go"}


def test_eliminatoires_citees_et_courtes():
    for d in lire_jeu_dossiers():
        for e in d["eliminatoires"]:
            assert e["texte"] and e["piece"] and e["page"] >= 1, d["idweb"]
            assert 10 <= len(e["citation"]) <= 300, (d["idweb"], e["citation"])
            assert e["couverte"] in (True, False, None)
        for x in d["dates"]:
            assert x["nature"] in ("remise", "visite", "questions", "autre")
        assert any(x["nature"] == "remise" for x in d["dates"]), d["idweb"]


def test_un_no_go_a_une_eliminatoire_non_couverte():
    for d in lire_jeu_dossiers():
        if d["decision_attendue"] == "no-go":
            assert any(e["couverte"] is False for e in d["eliminatoires"]), d["idweb"]
        if d["decision_attendue"] == "go":
            assert all(e["couverte"] is True for e in d["eliminatoires"]), d["idweb"]
