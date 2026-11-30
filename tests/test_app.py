"""Tests de l'interface avec `streamlit.testing.v1.AppTest` : aucun appel réseau, aucune vraie clé."""

from datetime import date, datetime, timedelta
from pathlib import Path

import anthropic
import httpx
import pytest
from streamlit.testing.v1 import AppTest

from agent_ao.modeles import Annonce, Lot, NoteAnnonce
from agent_ao.stockage import Stockage
from agent_ao.veille.boamp import BoampIndisponible
from agent_ao.veille.veille import exporter_instantane

MAIN = str(Path(__file__).resolve().parents[1] / "app" / "main.py")
FIXTURES = Path(__file__).resolve().parent / "fixtures"
DEMO = FIXTURES / "app" / "demo"
RESULTATS = FIXTURES / "app" / "resultats"
DCE_INVENTE = FIXTURES / "dce_invente"
DOSSIER = "app_pages/2_Dossier.py"
DEROULE = "app_pages/3_Deroule_de_l_agent.py"
TABLEAU = "app_pages/4_Tableau_de_bord.py"
REF = date(2026, 11, 30)


def annonce(idweb, objet, parution, limite):
    return Annonce(idweb=idweb, objet=objet, acheteur="Ville de Test", departements=["94"],
                   nature="APPEL_OFFRE", date_parution=parution, date_limite=limite, descripteurs=["Électricité"],
                   lots=[Lot(numero="1", intitule="Électricité", montant_estime=None)],
                   lien_consultation="https://exemple.test/consultation", montant_estime=None, annonces_liees=[])


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("AGENT_AO_MOT_DE_PASSE", raising=False)
    s = Stockage(tmp_path / "base.sqlite")
    s.enregistrer_annonce(annonce("26-1", "Rénovation de l'éclairage du gymnase Pasteur", date(2026, 11, 20),
                                  datetime(2026, 12, 28, 12, 0)))
    s.enregistrer_annonce(annonce("26-2", "Peinture des couloirs de la mairie", date(2026, 11, 21),
                                  datetime(2026, 12, 28, 12, 0)))
    s.enregistrer_note(NoteAnnonce(idweb="26-1", note=78, lot_vise="1", raisons=["Lot électricité du métier"],
                                   points_attention=["Visite à prévoir"], cout_usd=0.0003))
    s.enregistrer_note(NoteAnnonce(idweb="26-2", note=10, lot_vise=None, raisons=["Autre métier"],
                                   points_attention=[], cout_usd=0.0003))
    exporter_instantane(s, tmp_path / "instantane.json", date_reference=REF)
    # annonce du jour, pas encore notée : la veille lancée devra la noter
    aujourd_hui = date.today()
    s.enregistrer_annonce(annonce("26-3", "Travaux d'électricité courants forts de l'école", aujourd_hui,
                                  datetime.combine(aujourd_hui + timedelta(days=40), datetime.min.time())))
    s.close()
    monkeypatch.setenv("AGENT_AO_BASE", str(tmp_path / "base.sqlite"))
    monkeypatch.setenv("AGENT_AO_INSTANTANE", str(tmp_path / "instantane.json"))
    monkeypatch.setenv("AGENT_AO_DEMO", str(DEMO))
    monkeypatch.setenv("AGENT_AO_RESULTATS", str(RESULTATS))
    monkeypatch.setenv("AGENT_AO_DCE", str(tmp_path / "dce"))
    from agent_ao import config

    monkeypatch.setattr(config, "DEMO_PREMIER", "27-000998")  # fiche de test montrée en premier
    return tmp_path


def app(**session) -> AppTest:
    at = AppTest.from_file(MAIN, default_timeout=30)
    at.session_state["visite"] = None  # visite guidée fermée, sauf demande
    for k, v in session.items():
        at.session_state[k] = v
    return at


def textes(at) -> str:
    morceaux = [m.value for m in at.markdown] + [c.value for c in at.caption]
    for genre in ("info", "warning", "error", "success"):
        morceaux += [x.value for x in getattr(at, genre)]
    return "\n".join(morceaux)


def boutons(at) -> list[str]:
    return [b.label for b in at.button]


def test_page_veille_affiche_instantane(env):
    at = app().run()
    assert not at.exception
    t = textes(at)
    assert "Rénovation de l'éclairage du gymnase Pasteur" in t
    assert "30/11/2026" in t
    assert "Lot électricité du métier" in t
    assert "Visite à prévoir" in t


def test_bouton_veille_cache_sans_mot_de_passe(env):
    at = app().run()
    assert "Lancer la veille du jour" not in boutons(at)
    at = app(autorise=True).run()
    assert "Lancer la veille du jour" in boutons(at)


def test_mot_de_passe_ouvre_l_acces(env, monkeypatch):
    monkeypatch.setenv("AGENT_AO_MOT_DE_PASSE", "secret")
    at = app().run()
    at.text_input[0].input("faux")
    at.button(key="FormSubmitter:acces-Entrer").click().run()
    assert "Lancer la veille du jour" not in boutons(at)
    assert "Mot de passe incorrect." in textes(at)
    at.text_input[0].input("secret")
    at.button(key="FormSubmitter:acces-Entrer").click().run()
    assert "Lancer la veille du jour" in boutons(at)


class ClientEnPanne:
    def __init__(self):
        self.messages = self
        self.appels = 0

    def create(self, **kw):
        self.appels += 1
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))


def _boamp_en_panne(stockage, jour):
    raise BoampIndisponible("503")


def test_panne_api_message_clair(env):
    client = ClientEnPanne()
    at = app(autorise=True, client=client, collecter=_boamp_en_panne).run()
    next(b for b in at.button if b.label == "Lancer la veille du jour").click().run()
    assert not at.exception
    assert client.appels >= 1
    erreurs = [e.value for e in at.error]
    assert any("Claude ne répond pas" in e for e in erreurs)
    assert any("BOAMP" in w.value for w in at.warning)
    assert "Traceback" not in textes(at)


def test_sans_cle_message_clair(env):
    at = app(autorise=True, collecter=_boamp_en_panne).run()
    next(b for b in at.button if b.label == "Lancer la veille du jour").click().run()
    assert not at.exception
    assert any("clé d'accès à Claude absente" in e.value for e in at.error)


def test_page_dossier_affiche_decision(env):
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    assert not at.exception
    assert any("À VÉRIFIER" in w.value for w in at.warning)
    t = textes(at)
    assert "Dossier d'exemple inventé" in t
    assert "Page(s) illisible(s)" in t
    assert "Visite obligatoire à faire le 15/01/2027" in t
    assert "citation vérifiée" in t
    assert len(at.checkbox) >= 1  # pièces à cocher
    assert len(at.text_area) >= 1  # mémoire modifiable
    assert "Analyser un autre dossier" in "\n".join(e.label for e in at.expander)


def test_checklist_gardee_dans_la_session(env):
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    at.checkbox[0].check().run()
    assert at.checkbox[0].value is True
    assert "1 sur" in at.get("progress")[0].proto.text


def test_page_deroule_rejoue_pas_a_pas(env):
    at = app()
    at.run()
    at.switch_page(DEROULE).run()
    assert not at.exception
    t = textes(at)
    assert "le code a le dernier mot" in t.lower() or "La décision finale" in "\n".join(s.value for s in at.subheader)
    next(b for b in at.button if b.label == "▶ Rejouer pas à pas").click().run()
    assert "Étape 1 sur" in textes(at)
    next(b for b in at.button if b.label == "Étape suivante").click().run()
    assert "Étape 2 sur" in textes(at)
    assert "Lister les pièces du dossier" in textes(at)


def test_page_tableau_de_bord_chiffres_honnetes(env):
    at = app()
    at.run()
    at.switch_page(TABLEAU).run()
    assert not at.exception
    t = textes(at)
    # mesure des dossiers : faux go d'abord, nuance du 4/10, l'extraction départage
    tableau = at.dataframe[0].value
    assert tableau.iloc[0]["Mesure"].startswith("Faux « go »")
    assert list(tableau.columns)[1].startswith("Pipeline fixe")
    assert tableau.iloc[4]["Pipeline fixe, Sonnet (par défaut)"] == "90 % (28/31)"
    assert "Ce que montre la mesure" in t and "Aucun faux « go »" in t
    assert "seulement** du dossier 26-113172" in t
    assert "gagne nettement" in t and "90 % des conditions éliminatoires contre 74 %" in t
    assert "Jeu de contrôle" in t
    assert "Sur 20 annonces réelles" in t and "dont 10 utiles" in t
    assert "Objectif manqué : rappel" in t
    assert "environ 10 points de rappel" in t
    assert [m.value for m in at.metric][-4:] == ["90 %", "75 %", "100 %", "0,0021 $"]
    for brut in ("abc1234", "voir plus bas", "Michael", ".md"):
        assert brut not in t


def test_visite_guidee_s_ouvre_et_change_de_page(env):
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    assert "Visite guidée · étape 1 sur" in textes(at)
    for _ in range(2):
        next(b for b in at.button if b.label == "Suivant ▶").click().run()
    assert not at.exception
    assert "étape 3 sur" in textes(at)
    assert any("À VÉRIFIER" in w.value for w in at.warning)  # on est sur la page Dossier


# --- Choix du dossier partagé entre les pages --------------------------------------------------------------

def _choix(at):
    return next(s for s in at.selectbox if s.label == "Dossier")


def test_choix_du_dossier_garde_entre_les_pages(env):
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    assert _choix(at).value == "27-000998"
    _choix(at).select("27-000999").run()
    assert "Bornes de recharge de la mairie" in textes(at)
    at.switch_page(DEROULE).run()
    assert _choix(at).value == "27-000999"
    at.switch_page(DOSSIER).run()
    assert _choix(at).value == "27-000999"
    assert "Bornes de recharge de la mairie" in textes(at)


# --- Nouvelle analyse (payante) ----------------------------------------------------------------------------

from tests.annonce_dce import IDWEB_DCE, annonce_dce  # noqa: E402
from tests.faux_client import ClientScenario, tour  # noqa: E402


def _panne():
    return anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))


@pytest.fixture
def dce(env):
    import shutil

    shutil.copytree(DCE_INVENTE, env / "dce" / IDWEB_DCE)
    s = Stockage(env / "base.sqlite")
    s.enregistrer_annonce(annonce_dce())
    s.close()
    return env


def _lancer_analyse(at):
    next(b for b in at.button if b.label == "Lancer l'analyse").click().run()
    assert not at.exception
    return at


def test_analyse_cachee_sans_mot_de_passe(dce):
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    assert "Lancer l'analyse" not in boutons(at)


def test_analyse_sans_cle_message_clair(dce):
    at = app(autorise=True)
    at.run()
    at.switch_page(DOSSIER).run()
    _lancer_analyse(at)
    assert any("clé d'accès à Claude absente" in e.value for e in at.error)
    assert _choix(at).value == "27-000998"


def _sortie_fixe():
    from tests.test_controles import CITATION_REMISE, chiffre_affaires, qualifelec

    omis = {"citation_verifiee", "couverte_par_profil"}
    remise = {"nature": "remise", "date": "2027-02-02T12:00:00", "piece": "RC", "page": 2, "citation": CITATION_REMISE}
    return {"exigences": [qualifelec().model_dump(exclude=omis), chiffre_affaires().model_dump(exclude=omis)],
            "dates": [remise], "criteres": ["Prix 40 %"], "decision": "go", "raisons": ["Qualifelec et CA couverts"]}


def _fixe():
    return [tour(("remplir_carnet", _sortie_fixe())), tour(("remplir_carnet", _sortie_fixe()))]


def _agent():
    return [tour(("lister_pieces", {})), tour(("terminer", {"decision": "go", "raisons": ["dossier lu"]}))]


def test_analyse_par_defaut_pipeline_fixe(dce):
    client = ClientScenario(_fixe())
    at = app(autorise=True, client=client)
    at.run()
    at.switch_page(DOSSIER).run()
    assert "Comparer avec l'agent autonome" in [c.label for c in at.checkbox]
    _lancer_analyse(at)
    assert len(client.appels) == 2
    assert all([t["name"] for t in a["tools"]] == ["remplir_carnet"] for a in client.appels)  # pipeline fixe
    assert _choix(at).value == IDWEB_DCE
    assert "analysé à l'instant" in _choix(at).format_func(IDWEB_DCE)
    assert any("Analyse faite (pipeline fixe" in x.value for x in at.success)
    assert "Analyse faite par : pipeline fixe" in textes(at)
    assert not [r for r in at.radio if r.label == "Analyse affichée"]  # une seule méthode
    at.switch_page(DEROULE).run()
    assert _choix(at).value == IDWEB_DCE
    assert "Pipeline fixe : deux appels" in [s.value for s in at.subheader]


def test_comparer_lance_aussi_l_agent(dce):
    client = ClientScenario(_fixe() + _agent())
    at = app(autorise=True, client=client)
    at.run()
    at.switch_page(DOSSIER).run()
    next(c for c in at.checkbox if c.label == "Comparer avec l'agent autonome").check().run()
    _lancer_analyse(at)
    assert len(client.appels) == 4
    assert any("pipeline fixe" in x.value and "agent autonome" in x.value for x in at.success)
    radio = next(r for r in at.radio if r.label == "Analyse affichée")
    assert radio.value == "fixe" and radio.options == ["Pipeline fixe (par défaut)", "Agent autonome"]
    # le go de l'agent, sans date de remise vérifiée, devient « à vérifier » ; le fixe a la remise
    radio.set_value("agent").run()
    assert any("À VÉRIFIER" in w.value for w in at.warning)


def test_analyse_partielle_si_claude_ne_repond_plus(dce):
    client = ClientScenario([_panne(), _panne()])
    at = app(autorise=True, client=client)
    at.run()
    at.switch_page(DOSSIER).run()
    _lancer_analyse(at)
    assert any("Claude a cessé de répondre" in w.value for w in at.warning)
    assert _choix(at).value == IDWEB_DCE
    assert "Traceback" not in textes(at)


# --- Rédaction du mémoire (payante) ------------------------------------------------------------------------

@pytest.fixture
def sans_memoire(env, monkeypatch):
    import json

    dossier = env / "demo"
    dossier.mkdir()
    d = json.loads((DEMO / "27-000998.json").read_text(encoding="utf-8"))
    d["memoire"] = None
    (dossier / "27-000998.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("AGENT_AO_DEMO", str(dossier))
    return env


def _rediger(at):
    next(b for b in at.button if b.label == "Rédiger le brouillon du mémoire").click().run()
    assert not at.exception
    return at


def test_memoire_bouton_cache_sans_mot_de_passe(sans_memoire):
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    assert "Rédiger le brouillon du mémoire" not in boutons(at)
    assert not at.text_area


def test_memoire_sans_cle_message_clair(sans_memoire):
    at = app(autorise=True)
    at.run()
    at.switch_page(DOSSIER).run()
    _rediger(at)
    assert any("clé d'accès à Claude absente" in e.value for e in at.error)


def test_memoire_panne_api_message_clair(sans_memoire):
    at = app(autorise=True, client=ClientScenario([_panne()]))
    at.run()
    at.switch_page(DOSSIER).run()
    _rediger(at)
    assert any("Claude ne répond pas" in e.value for e in at.error)
    assert not at.text_area


def test_memoire_redige_puis_modifiable(sans_memoire):
    critere = "Prix 40 %, valeur technique 50 %, délais 10 %"
    section = {"critere": critere, "titre": "Notre offre", "texte": "Volta Bièvre intervient en Île-de-France.",
               "references_citees": [], "a_completer": []}
    at = app(autorise=True, client=ClientScenario([tour(("rediger_sections", {"sections": [section]}))]))
    at.run()
    at.switch_page(DOSSIER).run()
    _rediger(at)
    assert [t.value for t in at.text_area] == ["Volta Bièvre intervient en Île-de-France."]
    assert "Télécharger le mémoire (Word)" in [b.label for b in at.get("download_button")]


# --- Deux méthodes sur un même dossier ---------------------------------------------------------------------

def test_dossier_a_deux_methodes_fixe_par_defaut_et_comparaison(env):
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    _choix(at).select("27-001000").run()
    radio = next(r for r in at.radio if r.label == "Analyse affichée")
    assert radio.value == "fixe"
    assert any("NO-GO" in e.value for e in at.error)
    assert "Analyse faite par : pipeline fixe" in textes(at)
    assert "Décision attendue par la réponse de référence" in textes(at)
    assert "analysé lors de la mesure du 30/11/2026" in textes(at)  # date lue dans la trace de l'analyse
    # le mémoire vient de l'analyse de l'agent : dit clairement
    assert "rédigé à partir de l'analyse « agent autonome »" in textes(at)
    radio.set_value("agent").run()
    assert any("À VÉRIFIER" in w.value for w in at.warning)
    at.switch_page(DEROULE).run()
    assert _choix(at).value == "27-001000"
    assert next(r for r in at.radio if r.label == "Analyse affichée").value == "agent"  # choix partagé
    sous_titres = [s.value for s in at.subheader]
    assert "Agent autonome ou pipeline fixe, sur ce dossier" in sous_titres
    assert "Agent autonome : ses étapes" in sous_titres and "Pipeline fixe : deux appels" in sous_titres
    comparaison = at.dataframe[0].value
    assert list(comparaison.columns) == ["", "Pipeline fixe (par défaut)", "Agent autonome"]
    ligne = comparaison[comparaison[""] == "Décision finale (code)"].iloc[0]
    assert ligne["Pipeline fixe (par défaut)"] == "no-go" and ligne["Agent autonome"] == "à vérifier"


def test_ordre_des_dossiers_de_demo(env, monkeypatch):
    from agent_ao import config

    monkeypatch.setattr(config, "DEMO_PREMIER", "")
    at = app()
    at.run()
    at.switch_page(DOSSIER).run()
    # le dossier réel d'abord (par décision attendue), les exemples inventés ensuite
    assert _choix(at).options[0].startswith("Câblage du collège")
    assert _choix(at).value == "27-001000"


def test_icone_alerte_suit_le_niveau_et_non_le_texte():
    from app import commun
    from agent_ao.modeles import Alerte, Analyse

    a = Analyse(idweb="x", decision="a_verifier", decision_agent="go", raisons=[], exigences=[], dates=[],
                criteres=[], pieces_illisibles=[], partiel=False, nb_etapes=0, cout_usd=0, duree_s=0, modele="m",
                date_reference="2026-11-30",
                alertes=["Règlement de consultation introuvable dans le dossier.", "Exigence souhaitée à vérifier : x.",
                         "Remise des offres le 01/12 : 1 jours."],
                alertes_niveau=[Alerte(texte="Règlement de consultation introuvable dans le dossier.", niveau="a_verifier"),
                                Alerte(texte="Exigence souhaitée à vérifier : x.", niveau="info"),
                                Alerte(texte="Remise des offres le 01/12 : 1 jours.", niveau="no-go")])
    assert [i for i, _ in commun.alertes_affichees(a)] == ["⚠️", "ℹ️", "⛔"]


def test_mot_de_passe_freine_apres_cinq_essais(env, monkeypatch):
    monkeypatch.setenv("AGENT_AO_MOT_DE_PASSE", "secret")
    at = app().run()
    for _ in range(5):
        at.text_input[0].input("faux")
        at.button(key="FormSubmitter:acces-Entrer").click().run()
    assert "Trop d'essais" in textes(at)
    at.text_input[0].input("secret")
    at.button(key="FormSubmitter:acces-Entrer").click().run()
    assert "Lancer la veille du jour" not in boutons(at) and "attendez" in textes(at)


def test_plafond_du_jour_refuse_la_veille(env, monkeypatch):
    from datetime import timezone

    from agent_ao import config

    s = Stockage(env / "base.sqlite")
    s.noter_depense("note", 1.95, datetime.now(timezone.utc).isoformat())
    s.close()
    monkeypatch.setattr(config, "PLAFOND_JOUR_USD", 2.0)
    client = ClientEnPanne()
    at = app(autorise=True, client=client, collecter=_boamp_en_panne).run()
    next(b for b in at.button if b.label == "Lancer la veille du jour").click().run()
    assert not at.exception
    assert any("Plafond de dépense du jour atteint" in e.value for e in at.error) and client.appels == 0


def _depense_du_jour(env, cout):
    from datetime import timezone

    s = Stockage(env / "base.sqlite")
    s.noter_depense("memoire", cout, datetime.now(timezone.utc).isoformat())
    s.close()


def test_plafond_du_jour_refuse_l_analyse(dce):
    _depense_du_jour(dce, 1.80)  # + 0,50 $ de plafond d'une analyse > 2 $
    client = ClientScenario(_fixe())
    at = app(autorise=True, client=client)
    at.run()
    at.switch_page(DOSSIER).run()
    _lancer_analyse(at)
    assert client.appels == [] and any("Plafond de dépense du jour atteint" in e.value for e in at.error)


def test_memoire_comptee_puis_plafond_refuse(sans_memoire):
    section = {"critere": "Prix", "titre": "Notre offre", "texte": "Texte.", "references_citees": [],
               "a_completer": []}
    at = app(autorise=True, client=ClientScenario([tour(("rediger_sections", {"sections": [section]}))]))
    at.run()
    at.switch_page(DOSSIER).run()
    _rediger(at)
    s = Stockage(sans_memoire / "base.sqlite")
    from datetime import timezone

    assert s.depense_du_jour(datetime.now(timezone.utc).date()) > 0
    s.close()
    _depense_du_jour(sans_memoire, 1.95)
    client = ClientScenario([])
    at = app(autorise=True, client=client)
    at.run()
    at.switch_page(DOSSIER).run()
    _rediger(at)
    assert client.appels == [] and any("Plafond de dépense du jour atteint" in e.value for e in at.error)


def _config(nom, decisions, elim, cout, matrice=None):
    from app.mesures import ConfigDossiers

    lignes = [{"idweb": i, "decision_correcte": ok} for i, ok in decisions.items()]
    agrege = {"faux_go": 0, "decision_correcte": [sum(decisions.values()), len(decisions)],
              "eliminatoires_trouvees": elim, "dates_exactes": elim, "pieces_trouvees": elim, "cout_moyen": cout,
              "matrice": matrice or {"go": {"a_verifier": 1}, "no-go": {"no-go": 1}}}
    return ConfigDossiers(nom, nom, agrege, lignes)


def test_ce_que_montre_suit_les_chiffres():
    from app.mesures import ce_que_montre

    fixe = _config("fixe_sonnet", {"26-113172": True, "26-1": False}, [9, 10], 0.2)
    agent = _config("agent_sonnet", {"26-113172": False, "26-1": False}, [7, 10], 0.1)
    t = ce_que_montre({"fixe_sonnet": fixe, "agent_sonnet": agent}, "fixe")
    assert "seulement** du dossier 26-113172" in t and "gagne nettement" in t and "un peu plus élevé" in t
    assert "très prudent" not in t  # 50 % « à vérifier » seulement
    # chiffres inversés : aucune phrase qui contredirait le tableau
    fixe = _config("fixe_sonnet", {"26-113172": False, "26-1": True}, [6, 10], 0.05,
                   {"go": {"a_verifier": 5}, "no-go": {"a_verifier": 4, "no-go": 1}})
    t = ce_que_montre({"fixe_sonnet": fixe, "agent_sonnet": agent}, "fixe")
    assert "seulement" not in t and "gagne nettement" not in t and "méthode par défaut" not in t
    assert "dossiers où elles diffèrent : 26-1)" in t and "très prudent : 83 %" in t
