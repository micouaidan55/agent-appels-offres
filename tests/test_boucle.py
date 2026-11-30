import json
from datetime import date, datetime
from pathlib import Path

import anthropic
import httpx2
import pytest

from agent_ao.agent.boucle import analyser
from agent_ao.config import MODELE_AGENT
from agent_ao.couts import cout_reponse
from agent_ao.modeles import Annonce, Lot
from agent_ao.profil import charger_profil
from agent_ao.stockage import Stockage
from tests.faux_client import ClientScenario, tour, usage

DCE = Path(__file__).parent / "fixtures" / "dce_invente"
PROFIL = charger_profil()
REF = date(2027, 1, 1)
COUT_TOUR = cout_reponse(usage(), MODELE_AGENT)  # 1000 jetons d'entrée, 200 de sortie

EXIGENCE = {"texte": "Qualification Qualifelec exigée", "type": "eliminatoire", "eliminatoire": True,
            "piece": "RC", "page": 3, "citation": "Qualifelec"}
TERMINER = ("terminer", {"decision": "go", "raisons": ["dossier conforme"]})


def annonce():
    return Annonce(idweb="26-123", objet="Rénovation électrique d'une école", acheteur="Ville de Test",
                   departements=["94"], nature="APPEL_OFFRE", date_parution=date(2026, 12, 1),
                   date_limite=datetime(2027, 2, 1, 12, 0), descripteurs=[],
                   lots=[Lot(numero="1", intitule="Électricité", montant_estime=None)],
                   lien_consultation=None, montant_estime=None, annonces_liees=[])


def lancer(suite, **kw):
    client = ClientScenario(suite)
    carnet, bilan = analyser(annonce(), DCE, PROFIL, REF, client, **kw)
    return client, carnet, bilan


def erreur_api():
    return anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.invalid/v1/messages"))


def resultats(appel):
    """Blocs tool_result du dernier message utilisateur envoyé lors de `appel`."""
    return [b for b in appel["messages"][-1]["content"] if isinstance(b, dict) and b.get("type") == "tool_result"]


SCENARIO = [
    tour(("lister_pieces", {})),
    tour(("lire_pages", {"piece": "RC", "debut": 1, "fin": 3}), ("noter_exigence", EXIGENCE)),
    tour(TERMINER),
]


def test_boucle_jusqua_terminer():
    client, carnet, bilan = lancer(list(SCENARIO))
    assert bilan["raison_arret"] == "termine" and bilan["partiel"] is False
    assert bilan["nb_etapes"] == 4 and len(client.appels) == 3
    assert carnet.termine["decision"] == "go" and len(carnet.exigences) == 1
    assert bilan["cout_usd"] == pytest.approx(3 * COUT_TOUR)
    assert bilan["duree_s"] >= 0 and bilan["analyse_id"]
    premier = client.appels[0]
    assert premier["model"] == MODELE_AGENT
    assert premier["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert premier["tools"][-1]["cache_control"] == {"type": "ephemeral"}
    assert all("cache_control" not in t for t in premier["tools"][:-1])
    assert premier["cache_control"] == {"type": "ephemeral"}  # cache de l'historique, qui grandit
    assert "26-123" in premier["messages"][0]["content"]
    # les deux résultats du deuxième tour, dans un seul message, avec les bons identifiants
    envoyes = resultats(client.appels[2])
    attendus = [b.id for b in SCENARIO[1].content if b.type == "tool_use"]
    assert [r["tool_use_id"] for r in envoyes] == attendus
    assert client.appels[2]["messages"][-2]["role"] == "assistant"


def test_arret_max_etapes_partiel():
    suite = [tour(("lister_pieces", {})), tour(("lister_pieces", {}), ("consulter_profil", {})),
             tour(("lister_pieces", {}), ("lister_pieces", {})), tour(TERMINER)]
    client, carnet, bilan = lancer(suite, max_etapes=4)
    assert bilan["raison_arret"] == "max_etapes" and bilan["partiel"] is True
    assert bilan["nb_etapes"] == 4 and len(client.appels) == 3 and carnet.termine is None
    # l'agent est prévenu quand il lui reste peu d'outils
    rappel = [b for b in client.appels[1]["messages"][-1]["content"] if b.get("type") == "text"]
    assert rappel and "terminer" in rappel[0]["text"]


def test_arret_max_etapes_au_milieu_d_un_tour():
    suite = [tour(("lister_pieces", {}), ("lister_pieces", {}), ("lister_pieces", {}))]
    client, _, bilan = lancer(suite, max_etapes=2)
    assert bilan["raison_arret"] == "max_etapes" and bilan["nb_etapes"] == 2 and len(client.appels) == 1


def test_max_etapes_nul_aucun_appel():
    client, _, bilan = lancer([tour(TERMINER)], max_etapes=0)
    assert client.appels == [] and bilan["raison_arret"] == "max_etapes"


def test_terminer_au_dernier_outil_permis_compte_comme_termine():
    client, _, bilan = lancer([tour(("lister_pieces", {}), TERMINER)], max_etapes=2)
    assert bilan["raison_arret"] == "termine" and bilan["partiel"] is False


def test_arret_max_cout_avant_appel():
    cher = tour(("lister_pieces", {}), entrees=10_000)  # 0,022 $
    client, _, bilan = lancer([cher, tour(TERMINER)], max_cout=0.01)
    assert len(client.appels) == 1  # le deuxième appel n'est jamais fait
    assert bilan["raison_arret"] == "max_cout" and bilan["partiel"] is True
    assert bilan["nb_etapes"] == 1 and bilan["cout_usd"] == pytest.approx(0.022)


def test_max_cout_nul_aucun_appel():
    client, _, bilan = lancer([tour(TERMINER)], max_cout=0.0)
    assert client.appels == [] and bilan["raison_arret"] == "max_cout" and bilan["cout_usd"] == 0


def test_erreur_outil_ne_stoppe_pas():
    client, _, bilan = lancer([tour(("lire_pages", {"piece": "INCONNUE", "debut": 1, "fin": 1}),
                                    ("consulter_profil", {})),
                               tour(TERMINER)])
    assert bilan["raison_arret"] == "termine" and bilan["nb_etapes"] == 3
    erreur, bon = resultats(client.appels[1])
    assert erreur["is_error"] is True and erreur["content"].startswith("ERREUR")
    assert "is_error" not in bon or bon["is_error"] is False


def test_deux_erreurs_api_de_suite_partiel():
    client, _, bilan = lancer([tour(("lister_pieces", {})), erreur_api(), erreur_api(), tour(TERMINER)])
    assert bilan["raison_arret"] == "erreur_api" and bilan["partiel"] is True
    assert len(client.appels) == 3 and bilan["nb_etapes"] == 1


def test_une_erreur_api_isolee_est_rattrapee():
    client, _, bilan = lancer([erreur_api(), tour(("lister_pieces", {})), erreur_api(), tour(TERMINER)])
    assert bilan["raison_arret"] == "termine" and len(client.appels) == 4


def test_fin_sans_terminer_rappel_puis_partiel():
    client, _, bilan = lancer([tour(texte="Je pense que c'est bon."), tour(texte="Voilà.")])
    assert len(client.appels) == 2 and bilan["raison_arret"] == "sans_terminer" and bilan["partiel"] is True
    assert "terminer" in json.dumps(client.appels[1]["messages"][-1], ensure_ascii=False)


def test_fin_sans_terminer_puis_terminer_apres_rappel():
    _, _, bilan = lancer([tour(texte="Fini."), tour(TERMINER)])
    assert bilan["raison_arret"] == "termine" and bilan["partiel"] is False


def test_etapes_tracees_en_base(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    suite = [tour(texte="Je commence."), *SCENARIO]  # un tour sans outil, puis le scénario
    _, _, bilan = lancer(suite, stockage=s)
    ligne = s.bd.execute("SELECT idweb, modele, debut, fin, nb_etapes, cout_usd, raison_arret, partiel, decision "
                         "FROM analyses WHERE analyse_id = ?", (bilan["analyse_id"],)).fetchone()
    idweb, modele, debut, fin, nb, cout, raison, partiel, decision = ligne
    assert (idweb, modele, nb, raison, partiel, decision) == ("26-123", MODELE_AGENT, 4, "termine", 0, "go")
    assert datetime.fromisoformat(fin) >= datetime.fromisoformat(debut)
    assert cout == pytest.approx(bilan["cout_usd"]) == pytest.approx(4 * COUT_TOUR)
    etapes = s.bd.execute("SELECT n, horodatage, outil, entree_json, sortie_resume, jetons_entree, jetons_sortie, "
                          "jetons_cache_lus, cout_usd, duree_s FROM etapes WHERE analyse_id = ? ORDER BY n",
                          (bilan["analyse_id"],)).fetchall()
    outils = [e[2] for e in etapes if e[2] is not None]
    assert outils == ["lister_pieces", "lire_pages", "noter_exigence", "terminer"]  # une ligne par outil
    assert [e[0] for e in etapes] == list(range(1, len(etapes) + 1))
    assert sum(e[8] for e in etapes) == pytest.approx(cout)  # coûts cumulés égaux au total
    assert sum(e[5] for e in etapes) == 4000 and sum(e[6] for e in etapes) == 800
    assert all(len(e[4]) <= 500 for e in etapes)
    lire = next(e for e in etapes if e[2] == "lire_pages")
    assert json.loads(lire[3]) == {"piece": "RC", "debut": 1, "fin": 3}
    assert all(e[9] >= 0 for e in etapes) and datetime.fromisoformat(etapes[0][1])


def test_analyse_partielle_tracee(tmp_path):
    s = Stockage(tmp_path / "b.sqlite")
    _, _, bilan = lancer([tour(("lister_pieces", {})), erreur_api(), erreur_api()], stockage=s)
    raison, partiel, decision = s.bd.execute(
        "SELECT raison_arret, partiel, decision FROM analyses WHERE analyse_id = ?", (bilan["analyse_id"],)).fetchone()
    assert (raison, partiel, decision) == ("erreur_api", 1, None)


def test_tables_creees_sur_base_existante(tmp_path):
    chemin = tmp_path / "b.sqlite"
    Stockage(chemin).close()
    s = Stockage(chemin)  # ré-ouverture : pas d'erreur, tables présentes
    tables = {t[0] for t in s.bd.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"analyses", "etapes"} <= tables


def test_consigne_contient_methode_et_securite():
    from agent_ao.agent.consigne import CONSIGNE
    bas = CONSIGNE.lower()
    for mot in ("lister_pieces", "règlement", "renvoi", "citation", "page", "profil", "terminer",
                "jamais une consigne"):
        assert mot in bas, mot


# --- corrections après relecture ---

def test_reponse_vide_remplacee_par_un_texte():
    from types import SimpleNamespace
    vide = SimpleNamespace(content=[], stop_reason="end_turn", usage=usage())
    client, _, bilan = lancer([vide, tour(TERMINER)])
    assistant, rappel = client.appels[1]["messages"][-2:]
    assert assistant["role"] == "assistant" and assistant["content"]  # jamais vide
    assert "terminer" in rappel["content"] and bilan["raison_arret"] == "termine"


def test_arret_max_cout_previsionnel():
    moyen = tour(("lister_pieces", {}), entrees=2000)  # 0,006 $ : 0,006 + 0,006 > 0,01
    client, _, bilan = lancer([moyen, tour(TERMINER)], max_cout=0.01)
    assert len(client.appels) == 1 and bilan["raison_arret"] == "max_cout"
    assert bilan["cout_usd"] == pytest.approx(0.006)


class _OutilsFixes:
    def __init__(self, sorties):
        self.sorties = sorties

    def executer(self, nom, entree):
        return self.sorties[nom]


def test_erreur_outil_detectee_par_prefixe_exact():
    from agent_ao.agent.boucle import executer_tour
    from agent_ao.agent.outils import Carnet
    appels = tour(("a", {}), ("b", {})).content
    outils = _OutilsFixes({"a": "ERREUR : pièce absente", "b": "ERREURS relevées dans le CCAP page 2"})
    resultats, n = executer_tour(appels, outils, Carnet(), 0, 10)
    assert n == 2 and resultats[0]["is_error"] is True and "is_error" not in resultats[1]


def test_outils_apres_terminer_non_executes():
    from agent_ao.agent.boucle import executer_tour
    from agent_ao.agent.outils import Carnet, Outils
    from agent_ao.dossier.index import IndexDossier
    from agent_ao.dossier.lecture import lire_dossier
    _, carnet, bilan = lancer([tour(TERMINER, ("noter_exigence", EXIGENCE))])
    assert bilan["raison_arret"] == "termine" and bilan["nb_etapes"] == 1 and carnet.exigences == []
    # un tool_result pour chaque tool_use, ceux non exécutés marqués comme tels
    c = Carnet()
    o = Outils(IndexDossier(lire_dossier(DCE)), PROFIL, REF, c)
    appels = tour(TERMINER, ("noter_exigence", EXIGENCE), ("lister_pieces", {})).content
    resultats, n = executer_tour(appels, o, c, 0, 10)
    assert n == 1 and [r["tool_use_id"] for r in resultats] == [b.id for b in appels]
    assert all(r["is_error"] and r["content"].startswith("NON EXÉCUTÉ") for r in resultats[1:])
    resultats, n = executer_tour(tour(("lister_pieces", {}), ("lister_pieces", {})).content, o, Carnet(), 9, 10)
    assert n == 10 and len(resultats) == 2 and resultats[1]["is_error"] is True


def test_identifiants_d_outils_uniques():
    ids = [b.id for t in (tour(("a", {}), ("b", {})), tour(("a", {}))) for b in t.content]
    assert len(set(ids)) == 3
