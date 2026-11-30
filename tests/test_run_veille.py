"""evals/run_veille.py : refus tant que le jeu n'est pas validé, puis mesure avec un faux client (sans réseau)."""

import importlib.util
import json
from datetime import date, datetime
from pathlib import Path

import pytest

from agent_ao.modeles import Annonce
from tests.faux_client import FauxClient, reponse

RACINE = Path(__file__).resolve().parents[1]


def module():
    spec = importlib.util.spec_from_file_location("run_veille", RACINE / "evals" / "run_veille.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def annonce(idweb, objet, limite=datetime(2027, 1, 15), parution=date(2026, 11, 20)):
    return Annonce(idweb=idweb, objet=objet, acheteur="Ville de Créteil", departements=["94"],
                   nature="APPEL_OFFRE", date_parution=parution, date_limite=limite,
                   descripteurs=[], lots=[], lien_consultation=None, montant_estime=None, annonces_liees=[])


def ecrire_jeu(tmp_path, valide=True):
    annonces = [annonce("26-1", "Travaux d'électricité de l'école"),
                annonce("26-2", "Nettoyage des locaux"),
                # 5 jours entre parution et remise : trop court
                annonce("26-3", "Rénovation de l'éclairage public", limite=datetime(2026, 11, 25)),
                # 19 jours après sa parution : gardée, même si la remise est passée le jour de la mesure
                annonce("26-4", "Mise en conformité électrique", limite=datetime(2026, 11, 20),
                        parution=date(2026, 11, 1))]
    entrees = [
        {"idweb": "26-1", "pertinente": True, "lot_attendu": None, "piege": None, "valide_par_michael": valide},
        {"idweb": "26-2", "pertinente": False, "lot_attendu": None, "piege": None, "valide_par_michael": True},
        {"idweb": "26-3", "pertinente": False, "lot_attendu": None, "piege": "delai_trop_court",
         "valide_par_michael": True},
        {"idweb": "26-4", "pertinente": True, "lot_attendu": None, "piege": None, "valide_par_michael": True},
    ]
    import yaml
    jeu = tmp_path / "annonces.yaml"
    jeu.write_text(yaml.safe_dump({"collecte": date(2026, 11, 29), "annonces": entrees},
                                  allow_unicode=True), encoding="utf-8")
    contenu = tmp_path / "contenu.json"
    contenu.write_text(json.dumps([a.model_dump(mode="json") for a in annonces]), encoding="utf-8")
    return jeu, contenu


def test_refuse_tant_que_le_jeu_nest_pas_valide(tmp_path, monkeypatch, capsys):
    mod = module()
    jeu, contenu = ecrire_jeu(tmp_path, valide=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fausse")
    client = FauxClient([reponse({"note": 80, "lot_vise": None, "raisons": [], "points_attention": []})])
    code = mod.main(["--jeu", str(jeu), "--contenu", str(contenu), "--sortie", str(tmp_path)], client=client)
    assert code == 1
    assert "26-1" in capsys.readouterr().out
    assert client.appels == []  # aucun appel payant
    assert not list(tmp_path.glob("veille_*.md"))


def test_le_vrai_jeu_est_refuse_avant_validation(capsys):
    """Tant que Michael n'a pas validé evals/annonces.yaml, le script s'arrête sans appeler l'API."""
    mod = module()
    jeu = mod.charger_jeu(RACINE / "evals" / "annonces.yaml")
    if not mod.non_validees(jeu):
        pytest.skip("jeu validé par Michael : le refus est couvert par test_refuse_tant_que_le_jeu_nest_pas_valide")
    client = FauxClient([])
    assert mod.main([], client=client) == 1
    assert client.appels == []
    assert "valid" in capsys.readouterr().out


def test_mesure_avec_un_faux_client(tmp_path, capsys):
    mod = module()
    jeu, contenu = ecrire_jeu(tmp_path)
    client = FauxClient([reponse({"note": 80, "lot_vise": None, "raisons": ["électricité"],
                                  "points_attention": []})])
    code = mod.main(["--jeu", str(jeu), "--contenu", str(contenu), "--sortie", str(tmp_path),
                     "--budget", "0.30", "--base", str(tmp_path / "absente.sqlite")], client=client)
    assert code == 0
    # Délai jugé à la date de parution de chaque annonce : 26-1 et 26-4 passent le filtre,
    # 26-2 est hors métier, 26-3 a 5 jours seulement : deux appels
    assert len(client.appels) == 2
    assert "Nous sommes le 01/11/2026" in client.appels[1]["messages"][0]["content"]
    rapport = next(tmp_path.glob("veille_*.md")).read_text(encoding="utf-8")
    assert "Rappel" in rapport and "100 %" in rapport
    assert "26-1" in rapport


def test_arret_si_estimation_au_dessus_du_budget(tmp_path, capsys):
    mod = module()
    jeu, contenu = ecrire_jeu(tmp_path)
    client = FauxClient([reponse({"note": 80, "lot_vise": None, "raisons": [], "points_attention": []})])
    code = mod.main(["--jeu", str(jeu), "--contenu", str(contenu), "--sortie", str(tmp_path),
                     "--budget", "0"], client=client)
    assert code == 1
    assert client.appels == []
    assert "budget" in capsys.readouterr().out.lower()


def test_budget_depasse_en_cours_ecrit_un_rapport_partiel(tmp_path, capsys):
    mod = module()
    jeu, contenu = ecrire_jeu(tmp_path)
    # Première note à 1 $ : le budget de 0,30 $ est dépassé, la seconde annonce gardée n'est pas notée
    client = FauxClient([reponse({"note": 80, "lot_vise": None, "raisons": [], "points_attention": []},
                                 entrees=10_000_000)])
    code = mod.main(["--jeu", str(jeu), "--contenu", str(contenu), "--sortie", str(tmp_path),
                     "--budget", "0.30", "--base", str(tmp_path / "absente.sqlite"), "--suffixe", "essai1"],
                    client=client)
    assert code == 1
    assert len(client.appels) == 1
    rapport = (tmp_path / f"veille_{date.today().isoformat()}_essai1.md").read_text(encoding="utf-8")
    assert "PARTIEL" in rapport and "1 annonce(s) gardée(s) non notée(s)" in rapport
    assert "partiel" in capsys.readouterr().out.lower()


def test_rapport_dit_la_date_de_reference(tmp_path):
    mod = module()
    jeu, contenu = ecrire_jeu(tmp_path)
    client = FauxClient([reponse({"note": 80, "lot_vise": None, "raisons": [], "points_attention": []})])
    mod.main(["--jeu", str(jeu), "--contenu", str(contenu), "--sortie", str(tmp_path),
              "--base", str(tmp_path / "absente.sqlite")], client=client)
    rapport = next(tmp_path.glob("veille_*.md")).read_text(encoding="utf-8")
    assert "date de référence = la date de parution de chaque annonce" in rapport


def test_rapport_compare_les_seuils_et_garde_les_reponses(tmp_path):
    mod = module()
    jeu, contenu = ecrire_jeu(tmp_path)
    # 26-1 et 26-4 (pertinentes) notées 45 : retenues au seuil 40, pas au seuil 50
    client = FauxClient([reponse({"note": 45, "lot_vise": None, "raisons": [], "points_attention": []})])
    mod.main(["--jeu", str(jeu), "--contenu", str(contenu), "--sortie", str(tmp_path), "--seuil", "40",
              "--base", str(tmp_path / "absente.sqlite"), "--suffixe", "a"], client=client)
    rapport = (tmp_path / f"veille_{date.today().isoformat()}_a.md").read_text(encoding="utf-8")
    assert "| Seuil 40 | 100 % |" in rapport and "| Seuil 50 | 0 % |" in rapport
    donnees = json.loads((tmp_path / f"veille_{date.today().isoformat()}_a.json").read_text(encoding="utf-8"))
    assert donnees["26-1"]["note"] == 45 and donnees["26-2"]["garde"] is False


def test_jeu_controle_par_son_nom(tmp_path, capsys):
    """« --jeu controle » prend evals/annonces_controle.yaml et son contenu ; refus tant qu'il n'est pas validé."""
    mod = module()
    assert mod.chemins_jeu("controle") == (RACINE / "evals" / "annonces_controle.yaml",
                                           RACINE / "evals" / "annonces_controle_contenu.json")
    assert mod.chemins_jeu("reglage") == (mod.JEU, mod.CONTENU)
    jeu = mod.charger_jeu(RACINE / "evals" / "annonces_controle.yaml")
    if not mod.non_validees(jeu):
        pytest.skip("jeu de contrôle validé")
    client = FauxClient([])
    assert mod.main(["--jeu", "controle"], client=client) == 1
    assert client.appels == []
    assert "valid" in capsys.readouterr().out
