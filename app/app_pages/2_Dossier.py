"""Page « Dossier » : décision, alertes, exigences citées, dates, pièces à cocher, mémoire modifiable et export Word.

Les dossiers viennent de `data/demo/` (pré-analysés, gratuits). Avec le mot de passe : nouvelle analyse d'un
dossier présent sur le disque (`data/dce/<idweb>/`), et rédaction du mémoire s'il manque.
"""

import tempfile
from datetime import date
from pathlib import Path

import streamlit as st

from app import commun
from agent_ao import config
from agent_ao.memoire import (AVERTISSEMENT, SectionMemoire, controler_memoire, exporter_word,
                              references_du_texte)
from agent_ao.modeles import Analyse
from agent_ao.profil import charger_profil

TYPES = {"eliminatoire": "Éliminatoire", "piece": "Pièce à fournir", "critere": "Critère",
         "technique": "Technique", "administratif": "Administratif"}
NATURES = {"remise": "Remise des offres", "visite": "Visite du site", "questions": "Questions à l'acheteur",
           "autre": "Autre date"}


@st.cache_resource
def _profil():
    return charger_profil()


def _decision(analyse: Analyse) -> None:
    titre, genre = commun.DECISIONS[analyse.decision]
    getattr(st, genre)(f"### {titre}")
    agent = commun.DECISIONS_COURTES[analyse.decision_agent]
    if analyse.decision_agent == analyse.decision:
        st.caption(f"Le modèle proposait « {agent} » ; les contrôles du code confirment.")
    else:
        st.caption(f"Le modèle proposait « {agent} » ; les contrôles du code ont donné « "
                   f"{commun.DECISIONS_COURTES[analyse.decision]} » (le code a le dernier mot).")
    if analyse.alertes:
        st.markdown("**Pourquoi :**")
        for icone, x in commun.alertes_affichees(analyse):
            st.markdown(f"{icone} {x}")
    if analyse.raisons:
        with st.expander("Raisons données par le modèle"):
            st.markdown("\n".join(f"- {r}" for r in analyse.raisons))


def _exigences(analyse: Analyse) -> None:
    st.subheader(f"Exigences relevées ({len(analyse.exigences)})")
    st.caption("Chaque exigence est citée mot pour mot. « Citation vérifiée » : le code a retrouvé ce texte à "
               "la page indiquée ; sinon l'exigence n'est pas prise en compte telle quelle.")
    for e in analyse.exigences:
        with st.container(border=True):
            verif = {True: ":green[✓ citation vérifiée]", False: ":red[✗ citation non retrouvée]",
                     None: "citation non contrôlée"}[e.citation_verifiee]
            couv = ""
            if e.couverte_par_profil is True:
                couv = " · :green[couverte par le profil]"
            elif e.couverte_par_profil is False:
                couv = " · :red[non couverte par le profil]"
            st.markdown(f"**{TYPES.get(e.type, e.type)}** · {e.texte}")
            st.markdown(f"> « {e.citation} »")
            st.markdown(f"{e.piece}, page {e.page} · {verif}{couv}")


def _dates(analyse: Analyse) -> None:
    st.subheader("Dates")
    if not analyse.dates:
        st.caption("Aucune date relevée.")
        return
    st.dataframe([{"Quoi": NATURES.get(d.nature, d.nature), "Date": f"{d.date:%d/%m/%Y à %Hh%M}",
                   "Où": f"{d.piece}, page {d.page}",
                   "Vérifiée": {True: "✓ oui", False: "✗ non", None: "–"}[d.citation_verifiee],
                   "Citation": d.citation} for d in sorted(analyse.dates, key=lambda d: d.date)],
                 hide_index=True)
    if analyse.criteres:
        st.markdown("**Critères de jugement :** " + " ; ".join(analyse.criteres))


def _pieces(idweb: str, analyse: Analyse) -> None:
    st.subheader("Pièces à fournir")
    pieces = [e for e in analyse.exigences if e.type == "piece"]
    if not pieces:
        st.caption("Aucune pièce à fournir relevée par l'agent : voir le règlement de consultation.")
        return
    cochees = 0
    for i, e in enumerate(pieces):
        if st.checkbox(f"{e.texte} ({e.piece}, page {e.page})", key=f"piece-{idweb}-{i}"):
            cochees += 1
    st.progress(cochees / len(pieces), text=f"{cochees} sur {len(pieces)} prête(s)")


def _rediger(idweb: str, methode: str, analyse: Analyse) -> None:
    client = commun.client_claude()
    if client is None:
        st.session_state["memoire_message"] = commun.MESSAGE_SANS_CLE
        return
    refus = commun.refus_plafond(config.COUT_MEMOIRE_ESTIME_USD)
    if refus:
        st.session_state["memoire_message"] = refus
        return
    from agent_ao.memoire import rediger_memoire

    try:
        sections, cout = rediger_memoire(analyse, _profil(), client)
    except Exception as e:  # noqa: BLE001
        if not commun.est_panne_api(e):
            commun.journal.exception("Mémoire impossible")
        st.session_state["memoire_message"] = (commun.MESSAGE_PANNE_API if commun.est_panne_api(e)
                                               else commun.MESSAGE_PANNE)
        return
    commun.noter_depense("memoire", cout)
    memoires = st.session_state.setdefault("memoires_session", {})
    memoires[f"{idweb}/{methode}"] = {"sections": [s.model_dump() for s in sections], "cout_usd": cout}


def _memoire_a_montrer(idweb: str, methode: str, analyses: dict[str, dict]) -> tuple[dict | None, str]:
    """Le brouillon de la méthode affichée, sinon celui fait sur l'analyse de l'autre méthode."""
    session = st.session_state.get("memoires_session", {})
    for m in [methode, *[x for x in analyses if x != methode]]:
        memoire = session.get(f"{idweb}/{m}") or analyses[m].get("memoire")
        if memoire:
            return memoire, m
    return None, methode


def _memoire(idweb: str, methode: str, analyses: dict[str, dict], analyse: Analyse) -> None:
    st.subheader("Brouillon du mémoire technique")
    memoire, source = _memoire_a_montrer(idweb, methode, analyses)
    if not memoire:
        st.caption("Pas encore de brouillon pour ce dossier.")
        if commun.autorise():
            aide = (f"Appelle Claude Sonnet ; jusqu'à environ {commun.dollars(config.COUT_MEMOIRE_ESTIME_USD, 2)} "
                    "(0,08 à 0,12 $ mesurés sur 5 dossiers)")
            if st.button("Rédiger le brouillon du mémoire", help=aide):
                with st.spinner("Rédaction du brouillon…"):
                    _rediger(idweb, methode, analyse)
                st.rerun()
            message = st.session_state.pop("memoire_message", None)
            if message:
                st.error(message)
        else:
            st.caption("La rédaction est " + commun.MESSAGE_RESERVE[0].lower() + commun.MESSAGE_RESERVE[1:])
        return
    if source != methode:
        st.caption(f"Ce brouillon a été rédigé à partir de l'analyse « {commun.METHODES[source].lower()} » "
                   "(fait lors de la mesure, avant le choix de la méthode par défaut).")
        analyse = Analyse.model_validate(analyses[source]["analyse"])
    st.warning(f"**{AVERTISSEMENT}.** Rédigé par Claude à partir du seul profil de l'entreprise ; "
               "ce qui manque est écrit « [À compléter : …] ». Modifiez le texte ici, puis téléchargez-le.")
    juge = memoire.get("juge")
    if juge and juge.get("note") is not None:
        inventees = juge.get("informations_inventees") or []
        st.caption(f"Note d'un second modèle chargé de relire (Claude Opus) : {juge['note']}/5 ; "
                   f"informations inventées relevées : {len(inventees)}.")
    profil = _profil()
    sections = []
    for i, s in enumerate(memoire["sections"]):
        s = SectionMemoire(**s)
        texte = st.text_area(f"{s.titre} (critère : {s.critere})", value=s.texte, height=220,
                             key=f"memoire-{idweb}-{source}-{i}")
        # les références citées suivent le texte modifié (étiquettes [Rn]), pas le brouillon d'origine
        sections.append(s.model_copy(update={"texte": texte,
                                             "references_citees": references_du_texte(texte, profil)}))
    alertes = controler_memoire(sections, profil)
    if alertes:
        st.markdown("**Contrôles du code sur le texte actuel :**")
        for x in alertes:
            st.markdown(f"⚠️ {x}")
    else:
        st.caption("Contrôles du code : rien à signaler sur le texte actuel.")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            chemin = exporter_word(sections, analyse, profil, Path(tmp) / "memoire.docx")
            contenu = chemin.read_bytes()
    except Exception:  # noqa: BLE001
        commun.journal.exception("Export Word impossible")
        st.error("L'export Word n'a pas pu être fait. Le texte reste modifiable ci-dessus.")
        return
    st.download_button("Télécharger le mémoire (Word)", contenu, file_name=f"memoire_{idweb}.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       icon=":material/download:")


def _dossiers_sur_disque() -> list[Path]:
    racine = commun.dossier_dce()
    if not racine.is_dir():
        return []
    return [d for d in sorted(racine.iterdir()) if d.is_dir() and any(f.is_file() for f in d.rglob("*"))]


def _methodes_a_lancer(comparer: bool) -> list[str]:
    """La méthode par défaut, puis l'autre si l'on demande la comparaison."""
    autre = "agent" if config.METHODE_DEFAUT == "fixe" else "fixe"
    return [config.METHODE_DEFAUT, autre] if comparer else [config.METHODE_DEFAUT]


def _analyser(dossier: Path, comparer: bool = False) -> None:
    """Nouvelle analyse (payante) par la méthode par défaut, et par l'autre si `comparer` ; le résultat va dans la
    session, sous la forme des fiches de démo."""
    st.session_state.pop("analyse_message", None)
    client = commun.client_claude()
    if client is None:
        st.session_state["analyse_message"] = ("error", commun.MESSAGE_SANS_CLE)
        return
    refus = commun.refus_plafond(config.MAX_COUT_DOSSIER_USD * len(_methodes_a_lancer(comparer)))
    if refus:
        st.session_state["analyse_message"] = ("error", refus)
        return
    from agent_ao.agent.controles import analyser_dossier
    from agent_ao.agent.fixe import analyser_dossier_fixe
    from agent_ao.demo import bloc, fiche
    from agent_ao.dossier.lecture import lire_dossier
    from agent_ao.stockage import Stockage

    lanceurs = {"fixe": analyser_dossier_fixe, "agent": analyser_dossier}
    idweb = dossier.name
    stockage = None
    blocs_ = []
    try:
        stockage = Stockage(commun.chemin_base())
        annonce = stockage.annonce(idweb)
        if annonce is None:
            st.session_state["analyse_message"] = (
                "error", f"L'annonce {idweb} n'est pas dans la base : lancer d'abord la veille.")
            return
        pages = lire_dossier(dossier)
        for methode in _methodes_a_lancer(comparer):
            analyse = lanceurs[methode](idweb, dossier, date.today(), client, stockage,
                                        max_cout=config.MAX_COUT_DOSSIER_USD, pages=pages)
            b = bloc(stockage.bd, idweb, analyse_id=analyse.analyse_id)
            if b is not None:
                b["methode"] = methode
                blocs_.append(b)
    except Exception as e:  # noqa: BLE001
        if not commun.est_panne_api(e):
            commun.journal.exception("Analyse impossible")
        st.session_state["analyse_message"] = ("error", commun.MESSAGE_PANNE_API if commun.est_panne_api(e)
                                               else commun.MESSAGE_PANNE)
        if not blocs_:
            return
    finally:
        if stockage is not None:
            stockage.close()
    if not blocs_:
        st.session_state["analyse_message"] = ("error", commun.MESSAGE_PANNE)
        return
    nouvelle = fiche(annonce, blocs_, principale=config.METHODE_DEFAUT)
    nouvelle["session"] = True
    st.session_state.setdefault("analyses_session", {})[idweb] = nouvelle
    st.session_state[commun.CHOIX] = idweb
    st.session_state.setdefault("methodes", {})[idweb] = nouvelle["methode"]
    if "analyse_message" in st.session_state:  # la 2e méthode a échoué : la 1re reste affichée
        return
    if any(b["trace"].get("raison_arret") == "erreur_api" for b in blocs_):
        st.session_state["analyse_message"] = ("warning", "Claude a cessé de répondre pendant l'analyse : elle est "
                                               "partielle, la décision est donc « à vérifier ».")
    else:
        detail = " ; ".join(f"{commun.METHODES[b['methode']].lower()} : {commun.dollars(b['trace']['cout_usd'])}"
                            for b in blocs_)
        st.session_state["analyse_message"] = ("success", f"Analyse faite ({detail}).")


def _nouvelle_analyse() -> None:
    with st.expander("Analyser un autre dossier présent sur le serveur"):
        if not commun.autorise():
            st.caption("L'analyse d'un nouveau dossier est " + commun.MESSAGE_RESERVE[0].lower()
                       + commun.MESSAGE_RESERVE[1:])
            return
        dossiers = _dossiers_sur_disque()
        if not dossiers:
            st.caption("Aucun dossier téléchargé dans `data/dce/` sur ce serveur.")
            return
        choix = st.selectbox("Dossier (numéro de l'annonce)", dossiers, format_func=lambda d: d.name)
        st.caption(f"Méthode : {commun.METHODES_LONGUES[config.METHODE_DEFAUT]}. C'est elle qui a relevé le plus "
                   "de conditions, de dates et de pièces lors de la mesure sur 10 dossiers réels.")
        autre = _methodes_a_lancer(True)[1]
        comparer = st.checkbox(f"Comparer avec l'{commun.METHODES[autre].lower()}" if autre == "agent"
                               else f"Comparer avec le {commun.METHODES[autre].lower()}",
                               help="Deuxième analyse du même dossier par l'autre méthode, pour comparer "
                                    "(coût environ doublé).")
        plafond = config.MAX_COUT_DOSSIER_USD * (2 if comparer else 1)
        if st.button("Lancer l'analyse", type="primary",
                     help=f"Appelle Claude ; au plus {plafond:.2f} $".replace(".", ",")):
            with st.spinner("Lecture du dossier (une à deux minutes par méthode)…"):
                _analyser(choix, comparer)
            st.rerun()
    message = st.session_state.get("analyse_message")
    if message:
        getattr(st, message[0])(message[1])


st.header("Dossier")
fiches = commun.fiches_demo()
if not fiches:
    st.info("Aucun dossier analysé pour le moment.")
    _nouvelle_analyse()
    st.stop()

fiche_choisie = commun.choisir_fiche(fiches, "choix_dossier")
annonce = fiche_choisie["annonce"]
analyses = commun.blocs(fiche_choisie)
commun.bandeau_exemple(fiche_choisie)
methode = commun.choisir_methode(fiche_choisie, "methode_dossier")
analyse = Analyse.model_validate(analyses[methode]["analyse"])
st.markdown(f"**{annonce['objet']}**  \n{annonce['acheteur']} · date limite "
            f"{commun.jour(annonce['date_limite']) if annonce.get('date_limite') else '–'} · analysé le "
            f"{analyse.date_reference:%d/%m/%Y}")

_decision(analyse)
st.divider()
_exigences(analyse)
_dates(analyse)
_pieces(f"{fiche_choisie['idweb']}-{methode}", analyse)
st.divider()
_memoire(fiche_choisie["idweb"], methode, analyses, analyse)
st.divider()
_nouvelle_analyse()
