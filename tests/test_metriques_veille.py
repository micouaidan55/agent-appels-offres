"""Mesures de la veille sur un petit jeu calculé à la main, et forme du vrai jeu evals/annonces.yaml."""

import json
from datetime import date
from pathlib import Path

import pytest
import yaml

from agent_ao.config import DELAI_MIN_JOURS
from agent_ao.modeles import Lot
from evals.metriques import PIEGES, ResultatVeille, lot_correspond, mesurer_veille

RACINE = Path(__file__).resolve().parents[1]
D1, D2, D3 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)


def attendu(idweb, pertinente, lot=None):
    return {"idweb": idweb, "pertinente": pertinente, "lot_attendu": lot}


def res(idweb, garde, note=None, lot=None, cout=0.0, parution=None):
    return ResultatVeille(idweb=idweb, garde=garde, note=note, lot_vise=lot, cout_usd=cout,
                          date_parution=parution)


@pytest.fixture
def petit_jeu():
    """3 pertinentes (A, B, C) ; 4 retenues (A, B, D, E) ; F est sous le seuil ; C est écartée par le filtre."""
    attendus = [attendu("A", True, "3"), attendu("B", True, "2"), attendu("C", True, "1"),
                attendu("D", False), attendu("E", False), attendu("F", False)]
    resultats = [res("A", True, 80, "Lot 3", 0.001, D1), res("B", True, 50, "1", 0.002, D1),
                 res("C", False),
                 res("D", True, 70, None, 0.001, D2), res("E", True, 55, None, 0.001, D2),
                 res("F", True, 49, None, 0.001, D3)]
    return resultats, attendus


def test_rappel_precision_lot(petit_jeu):
    m = mesurer_veille(*petit_jeu, seuil_note=50)
    assert m["rappel"] == pytest.approx(2 / 3)
    assert m["precision"] == pytest.approx(2 / 4)
    assert m["lot_correct"] == pytest.approx(1 / 2)  # A bon lot, B mauvais lot


def test_details_pour_le_rapport(petit_jeu):
    m = mesurer_veille(*petit_jeu, seuil_note=50)
    assert m["manquees"] == ["C"]
    assert m["ecartees_par_filtre"] == ["C"]
    assert m["faux_positifs"] == ["D", "E"]
    assert m["lots_faux"] == ["B"]
    assert (m["nb_pertinentes"], m["nb_retenues"], m["nb_notees"]) == (3, 4, 5)


def test_note_egale_au_seuil_retenue_et_seuil_plus_haut(petit_jeu):
    m = mesurer_veille(*petit_jeu, seuil_note=60)  # B (50) et E (55) ne sont plus retenues
    assert m["rappel"] == pytest.approx(1 / 3)
    assert m["precision"] == pytest.approx(1 / 2)
    assert m["lot_correct"] == pytest.approx(1.0)


def test_cout_par_jour_sur_les_jours_de_parution(petit_jeu):
    # 0,006 $ pour les 5 annonces notées, parues sur 3 jours différents
    assert mesurer_veille(*petit_jeu, seuil_note=50)["cout_par_jour"] == pytest.approx(0.002)


def test_cout_par_jour_avec_le_volume_reel(petit_jeu):
    # 0,006 $ / 5 notées = 0,0012 $ par note, × 4 annonces gardées par jour en moyenne
    m = mesurer_veille(*petit_jeu, seuil_note=50, gardees_par_jour=4)
    assert m["cout_par_jour"] == pytest.approx(0.0048)


def test_lot_sans_reponse_attendue_non_compte():
    m = mesurer_veille([res("A", True, 90, "7", 0.001, D1)], [attendu("A", True, None)], seuil_note=50)
    assert m["lot_correct"] is None
    assert m["rappel"] == 1.0


def test_divisions_par_zero_rendent_none():
    m = mesurer_veille([res("A", False)], [attendu("A", False)], seuil_note=50)
    assert m["rappel"] is None and m["precision"] is None and m["lot_correct"] is None
    assert m["cout_par_jour"] == 0.0


def test_annonce_sans_resultat_refusee():
    with pytest.raises(ValueError, match="B"):
        mesurer_veille([res("A", False)], [attendu("A", False), attendu("B", True)], seuil_note=50)


@pytest.mark.parametrize("attendu_, vise, ok", [
    ("3", "3", True), ("3", "Lot 3", True), ("03", "3", True), ("3", "lot n°3", True),
    ("2026-36-05", "2026-36-05", True), ("2026-36-05", "lot 2026-36-05", True),
    ("Lot n°1 - Electricité", "1", True), ("3", "4", False), ("3", None, False), ("3", "", False),
    ("APHPSU26-037 Lot 8|APHPSU26-037 Lot 9", "APHPSU26-037 Lot 9", True),
    ("APHPSU26-037 Lot 8|APHPSU26-037 Lot 9", "APHPSU26-037", False),
    ("1|2", "2", True),
    ("5|Électricité CFO - CFA", "Electricité CFO-CFA", True),
    ("5|Électricité CFO - CFA", "Lot 5", True),
    ("5|Électricité CFO - CFA", "Plomberie", False),
    # Le numéro du lot est le premier nombre après « lot », pas le dernier nombre du texte
    ("3", "Lot 2 : 3 bâtiments", False), ("2", "Lot 2 : 3 bâtiments", True),
    ("3", "Lot 3 (2026-001)", True),
])
def test_lot_correspond(attendu_, vise, ok):
    assert lot_correspond(attendu_, vise) is ok


def L(numero, intitule):
    return Lot(numero=numero, intitule=intitule, montant_estime=None)


AULNAY = [L("2026-36-04", "Lot 4 : Plomberie"), L("2026-36-05", "Lot 5 : Courant fort Courant faible")]
APHP = [L("APHPSU26-037", "Désamiantage"), L("APHPSU26-037 Lot 8", "Electricité CFO CFA SSI")]
SANS_NUMERO = [L(None, "Charpente bois"), L(None, "CVC - Plomberie"), L(None, "Électricité CFO - CFA")]


@pytest.mark.parametrize("attendu_, vise, lots, ok", [
    # Avec les lots de l'annonce, le numéro BOAMP et le « Lot N » de l'intitulé désignent le même lot
    ("2026-36-05", "5", AULNAY, True), ("2026-36-05", "Lot 5", AULNAY, True),
    ("2026-36-05", "Courant fort Courant faible", AULNAY, False),  # intitulé sans « Lot 5 : »
    ("2026-36-05", "Lot 5 : Courant fort Courant faible", AULNAY, True),
    ("2026-36-05", "4", AULNAY, False), ("2026-36-05", "2026-36-04", AULNAY, False),
    ("2026-36-05", "lot 2026-36-05", AULNAY, True), ("2026-36-05", "Lot 2026-36-04", AULNAY, False),
    ("APHPSU26-037 Lot 8", "8", APHP, True), ("APHPSU26-037 Lot 8", "APHPSU26-037", APHP, False),
    # Lots sans numéro ni « Lot N » : le nombre seul désigne la position
    ("3|Électricité CFO - CFA", "3", SANS_NUMERO, True), ("3|Électricité CFO - CFA", "2", SANS_NUMERO, False),
    # Le lot recopié tel que la consigne l'écrit (« lot ? (3e de la liste) : intitulé »)
    ("3|Électricité CFO - CFA", "lot ? : Électricité CFO - CFA", SANS_NUMERO, True),
    ("3|Électricité CFO - CFA", "lot ? (3e de la liste) : Électricité CFO - CFA", SANS_NUMERO, True),
    ("3|Électricité CFO - CFA", "3e de la liste", SANS_NUMERO, True),
    ("3|Électricité CFO - CFA", "? (2e de la liste)", SANS_NUMERO, False),
])
def test_lot_correspond_avec_les_lots(attendu_, vise, lots, ok):
    assert lot_correspond(attendu_, vise, lots) is ok


def test_mesure_utilise_les_lots_de_lannonce():
    m = mesurer_veille([res("A", True, 80, "5", 0.001, D1)], [attendu("A", True, "2026-36-05")],
                       seuil_note=50, lots={"A": AULNAY})
    assert m["lot_correct"] == 1.0


# ------------------------------------------------------------ le vrai jeu

def test_jeu_bien_forme():
    jeu = yaml.safe_load((RACINE / "evals" / "annonces.yaml").read_text(encoding="utf-8"))
    contenu = json.loads((RACINE / "evals" / "annonces_contenu.json").read_text(encoding="utf-8"))
    assert "date_reference" not in jeu  # « aujourd'hui » = date de parution de chaque annonce (spec §10)
    entrees = jeu["annonces"]
    ids = [e["idweb"] for e in entrees]
    assert len(ids) == len(set(ids)) and 55 <= len(ids) <= 70
    contenu_par_id = {a["idweb"]: a for a in contenu}
    assert set(ids) == set(contenu_par_id)
    for e in entrees:
        assert {"idweb", "pertinente", "lot_attendu", "piege", "valide_par_michael"} <= set(e)
        assert isinstance(e["pertinente"], bool) and isinstance(e["valide_par_michael"], bool)
        assert e["piege"] is None or e["piege"] in PIEGES
        if not e["pertinente"]:
            assert e["lot_attendu"] is None
    pertinentes = sum(e["pertinente"] for e in entrees)
    assert 0.4 <= pertinentes / len(entrees) <= 0.6
    # Les pièges « délai trop court » le sont vraiment, comptés depuis la parution
    delais = [contenu_par_id[e["idweb"]] for e in entrees if e["piege"] == "delai_trop_court"]
    assert len(delais) >= 5
    for a in delais:
        jours = (date.fromisoformat(a["date_limite"][:10]) - date.fromisoformat(a["date_parution"])).days
        assert jours < DELAI_MIN_JOURS, a["idweb"]
    # Chaque piège de la spec §9 est présent
    assert {"multi_lots", "marche_global", "eclairage_public", "fourniture_materiel", "hors_zone",
            "delai_trop_court"} <= {e["piege"] for e in entrees}


def test_jeu_de_controle_separe_du_jeu_de_reglage():
    reglage = yaml.safe_load((RACINE / "evals" / "annonces.yaml").read_text(encoding="utf-8"))
    controle = yaml.safe_load((RACINE / "evals" / "annonces_controle.yaml").read_text(encoding="utf-8"))
    contenu = json.loads((RACINE / "evals" / "annonces_controle_contenu.json").read_text(encoding="utf-8"))
    ids = [e["idweb"] for e in controle["annonces"]]
    assert len(ids) == len(set(ids)) and 25 <= len(ids) <= 40
    assert set(ids) == {a["idweb"] for a in contenu}
    assert not set(ids) & {e["idweb"] for e in reglage["annonces"]}
    for e in controle["annonces"]:
        assert {"idweb", "pertinente", "lot_attendu", "piege", "valide_par_michael", "origine"} <= set(e)
        assert e["piege"] is None or e["piege"] in PIEGES
        assert e["origine"] in ("nouvelle", "jamais vue", "vue sélection")
        if not e["pertinente"]:
            assert e["lot_attendu"] is None
    assert 0.4 <= sum(e["pertinente"] for e in controle["annonces"]) / len(ids) <= 0.6
