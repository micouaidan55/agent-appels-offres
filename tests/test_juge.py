"""Juge du mémoire (evals/juge.py), avec un faux client : grille en 4 points, note de 1 à 5, inventions."""

from datetime import date
from types import SimpleNamespace

from agent_ao.config import MODELE_JUGE
from agent_ao.memoire import SectionMemoire
from agent_ao.modeles import Analyse
from agent_ao.profil import charger_profil
from evals.juge import GRILLE, juger_memoire
from tests.faux_client import FauxClient

PROFIL = charger_profil()
SECTIONS = [SectionMemoire(critere="Valeur technique : moyens humains", titre="Moyens humains",
                           texte="Nous avons rénové le stade de Tombouctou.", references_citees=[],
                           a_completer=["CV de l'équipe"])]
ANALYSE = Analyse(idweb="26-1", decision="go", decision_agent="go", raisons=[], exigences=[], dates=[],
                  criteres=["Valeur technique : moyens humains"], pieces_illisibles=[], partiel=False, alertes=[],
                  nb_etapes=1, cout_usd=0.0, duree_s=0.0, modele="m", date_reference=date(2026, 11, 19))


def reponse(entree, stop="tool_use"):
    bloc = SimpleNamespace(type="tool_use", name="noter_memoire", id="toolu_1", input=entree)
    return SimpleNamespace(content=[bloc], stop_reason=stop,
                           usage=SimpleNamespace(input_tokens=5000, output_tokens=500))


BONNE = {"criteres_traites": 1, "references_pertinentes": 0, "sans_invention": 0, "manques_signales": 1,
         "informations_inventees": ["stade de Tombouctou"], "commentaire": "Référence inventée."}


def test_juge_rend_note_et_inventions_avec_le_modele_juge():
    """La note est calculée par le code : 1 + un point par critère de la grille rempli (1 à 5)."""
    client = FauxClient([reponse(BONNE)])
    r = juger_memoire(SECTIONS, ANALYSE, PROFIL, client)
    assert r["note"] == 3 and r["informations_inventees"] == ["stade de Tombouctou"]
    assert r["grille"] == {"criteres_traites": 1, "references_pertinentes": 0, "sans_invention": 0,
                           "manques_signales": 1}
    assert r["cout_usd"] > 0
    appel = client.appels[0]
    assert appel["model"] == MODELE_JUGE
    assert "tool_choice" not in appel  # refusé par le modèle juge (erreur 400 vue le 30/11)
    contenu = appel["messages"][0]["content"]
    assert "Tombouctou" in contenu and PROFIL.nom in contenu  # le mémoire et le profil sont donnés au juge
    assert all(g in contenu for g in GRILLE)


def test_point_de_grille_invalide_redemande_puis_none():
    client = FauxClient([reponse({**BONNE, "sans_invention": 2}), reponse({**BONNE, "criteres_traites": "oui"})])
    r = juger_memoire(SECTIONS, ANALYSE, PROFIL, client)
    assert r["note"] is None and len(client.appels) == 2


def test_reponse_sans_outil_redemandee():
    texte = SimpleNamespace(content=[SimpleNamespace(type="text", text="ok")], stop_reason="end_turn",
                            usage=SimpleNamespace(input_tokens=10, output_tokens=5))
    client = FauxClient([texte, reponse({**BONNE, "sans_invention": 1, "informations_inventees": []})])
    r = juger_memoire(SECTIONS, ANALYSE, PROFIL, client)
    assert r["note"] == 4 and r["informations_inventees"] == []
