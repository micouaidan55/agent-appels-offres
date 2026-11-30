"""evals/run_dossiers.py sans appel payant : refus au-delà du budget, rapport lisible."""

from datetime import date

from agent_ao.modeles import Analyse
from evals.metriques import agreger_dossiers, mesurer_dossier
from evals.run_dossiers import main, rapport
from tests.faux_client import ClientScenario


def test_estimation_au_dessus_du_budget_arret_sans_appel(tmp_path, capsys):
    client = ClientScenario([])
    assert main(["--config", "agent_sonnet", "--budget", "1", "--base", str(tmp_path / "b.sqlite"),
                 "--sortie", str(tmp_path)], client=client) == 1
    assert client.appels == [] and "au-dessus du budget" in capsys.readouterr().out
    assert not (tmp_path / "b.sqlite").exists()


def test_memoire_sans_source_refusee(tmp_path):
    assert main(["--config", "memoire", "--budget", "1"], client=ClientScenario([])) == 1


def test_rapport_met_les_faux_go_en_tete():
    a = Analyse(idweb="26-1", decision="go", decision_agent="go", raisons=[], exigences=[], dates=[], criteres=[],
                pieces_illisibles=[], partiel=False, alertes=["x"], nb_etapes=3, cout_usd=0.1, duree_s=2.0,
                modele="m", date_reference=date(2026, 11, 19))
    m = mesurer_dossier(a, {"idweb": "26-1", "decision_attendue": "no-go", "eliminatoires": [], "dates": [],
                            "pieces": [], "controle_complet": False})
    texte = rapport("agent_sonnet", "m", [m], agreger_dossiers([m]), {"26-1": {"raison_arret": "termine",
                                                                               "alertes": ["x"]}}, 5.0, [], 0.5)
    assert texte.index("Faux go") < texte.index("Objectifs")
    assert "**1**" in texte and "| no-go | 1 | 0 | 0 |" in texte  # attendu no-go, décidé go


def test_recalculer_fusionne_les_sources_sans_appel(tmp_path):
    import json

    def brut(idweb, decision, cout):
        a = Analyse(idweb=idweb, decision=decision, decision_agent=decision, raisons=[], exigences=[], dates=[],
                    criteres=[], pieces_illisibles=[], partiel=False, alertes=[], nb_etapes=2, cout_usd=cout,
                    duree_s=1.0, modele="m", date_reference=date(2026, 11, 19))
        return {"analyse": a.model_dump(mode="json"), "raison_arret": "termine", "alertes": []}

    s1 = tmp_path / "a.json"
    s1.write_text(json.dumps({"config": "fixe_sonnet", "max_cout_dossier": 0.5, "budget": 1, "depense": 0.3,
                              "details": {"26-112240": brut("26-112240", "a_verifier", 0.1),
                                          "26-114381": brut("26-114381", "a_verifier", 0.2)}}))
    s2 = tmp_path / "b.json"
    s2.write_text(json.dumps({"config": "fixe_sonnet", "max_cout_dossier": 0.5, "budget": 1, "depense": 0.4,
                              "details": {"26-114381": brut("26-114381", "go", 0.4)}}))
    client = ClientScenario([])
    code = main(["--config", "fixe_sonnet", "--budget", "0", "--sortie", str(tmp_path), "--dossiers",
                 "26-112240", "26-114381", "--recalculer", str(s1), str(s2)], client=client)
    assert code == 0 and client.appels == []
    sortie = json.loads(next(tmp_path.glob("dossiers_fixe_sonnet_*_final.json")).read_text())
    assert [m["decision"] for m in sortie["mesures"]] == ["a_verifier", "go"]  # la dernière source l'emporte
    assert sortie["agrege"]["faux_go"] == 1 and sortie["depense"] == 0.7
