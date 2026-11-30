"""Page « Veille du jour » : l'instantané (gratuit) et, avec le mot de passe, la veille lancée à la demande."""

from datetime import date

import streamlit as st

from app import commun
from agent_ao.config import BUDGET_VEILLE_USD, DELAI_MIN_JOURS, JOURS_VEILLE, SEUIL_NOTE
from agent_ao.veille.veille import charger_instantane, date_instantane


def _lancer_veille() -> None:
    """Collecte, notes, résultat dans la session. Toute panne donne un message, jamais une trace d'erreur."""
    st.session_state.pop("veille_messages", None)
    messages: list[tuple[str, str]] = []
    client = commun.client_claude()
    if client is None:
        st.session_state["veille_messages"] = [("error", commun.MESSAGE_SANS_CLE)]
        return
    refus = commun.refus_plafond(BUDGET_VEILLE_USD)
    if refus:
        st.session_state["veille_messages"] = [("error", refus)]
        return
    from agent_ao.profil import charger_profil
    from agent_ao.stockage import Stockage
    from agent_ao.veille.boamp import BoampIndisponible
    from agent_ao.veille.veille import lancer_veille

    aujourd_hui = date.today()
    try:
        stockage = Stockage(commun.chemin_base())
    except Exception:  # noqa: BLE001 - base illisible : message simple
        commun.journal.exception("Base illisible")
        st.session_state["veille_messages"] = [("error", commun.MESSAGE_PANNE)]
        return
    try:
        collecter = st.session_state.get("collecter")
        if collecter is None:
            from agent_ao.veille.collecte import collecter
        try:
            collecter(stockage, aujourd_hui)
        except BoampIndisponible:
            messages.append(("warning", commun.MESSAGE_BOAMP))
        bilan: dict = {}
        res = lancer_veille(stockage, charger_profil(), aujourd_hui, client, collecter=False, jours=JOURS_VEILLE,
                            budget_usd=BUDGET_VEILLE_USD, bilan=bilan)
        st.session_state["veille_du_jour"] = {"date": aujourd_hui,
                                              "paires": [(a.model_dump(), n.model_dump()) for a, n in res]}
        texte = (f"Veille du {aujourd_hui:%d/%m/%Y} faite : {bilan.get('notees', 0)} nouvelle(s) annonce(s) "
                 f"notée(s), pour {commun.dollars(bilan.get('depense', 0.0), 4)}.")
        if bilan.get("echecs"):
            texte += f" {bilan['echecs']} n'ont pas pu être notées ; elles le seront au prochain passage."
        messages.append(("success", texte))
    except Exception as e:  # noqa: BLE001 - jamais de trace d'erreur à l'écran
        if commun.est_panne_api(e):
            messages.append(("error", commun.MESSAGE_PANNE_API))
        else:
            commun.journal.exception("Veille impossible")
            messages.append(("error", commun.MESSAGE_PANNE))
    finally:
        stockage.close()
    st.session_state["veille_messages"] = messages


def _annonce(a, n, reference: date | None) -> None:
    with st.container(border=True):
        gauche, droite = st.columns([1, 6])
        gauche.metric("Note", f"{n.note}/100", label_visibility="collapsed")
        gauche.caption("note sur 100")
        droite.markdown(f"**{a.objet}**")
        lieux = ", ".join(a.departements) or "–"
        droite.caption(f"{a.acheteur} · départements {lieux} · paru le {a.date_parution:%d/%m/%Y} · {a.idweb}")
        infos = []
        if n.lot_vise:
            infos.append(f"**Lot visé :** {n.lot_vise}")
        if a.date_limite:
            limite = f"**Date limite :** {a.date_limite:%d/%m/%Y à %Hh%M}"
            if reference:
                limite += f" (dans {(a.date_limite.date() - reference).days} jours)"
            infos.append(limite)
        if infos:
            droite.markdown(" · ".join(infos))
        if n.raisons:
            droite.markdown("**Pourquoi :**\n" + "\n".join(f"- {r}" for r in n.raisons))
        if n.points_attention:
            droite.markdown("**Points d'attention :**\n" + "\n".join(f"- {r}" for r in n.points_attention))
        if a.lien_consultation:
            droite.markdown(f"[Voir la consultation chez l'acheteur]({a.lien_consultation})")


def _liste(paires, reference: date | None) -> None:
    proposees = [(a, n) for a, n in paires if n.note >= SEUIL_NOTE]
    ecartees = [(a, n) for a, n in paires if n.note < SEUIL_NOTE]
    c1, c2, c3 = st.columns(3)
    c1.metric("Annonces proposées", len(proposees), help=f"Note d'au moins {SEUIL_NOTE} sur 100")
    c2.metric("Annonces notées", len(paires), help="Annonces gardées par le filtre du code puis notées")
    if reference:
        c3.metric("Date de la veille", f"{reference:%d/%m/%Y}")
    if not proposees:
        st.info("Aucune annonce n'atteint la note de proposition.")
    for a, n in proposees:
        _annonce(a, n, reference)
    if ecartees:
        with st.expander(f"Annonces notées sous {SEUIL_NOTE}, non proposées ({len(ecartees)})"):
            for a, n in ecartees:
                _annonce(a, n, reference)


st.header("Veille du jour")
st.markdown(
    "Chaque jour, l'assistant lit les nouvelles annonces du BOAMP (le journal officiel des marchés publics). "
    "Le code garde celles d'Île-de-France qui parlent du métier et laissent assez de temps pour répondre "
    f"(au moins {DELAI_MIN_JOURS} jours) ; Claude les note sur 100. **À partir de {SEUIL_NOTE}, l'annonce est proposée.**")

if commun.autorise():
    if st.button("Lancer la veille du jour", type="primary",
                 help=f"Appelle Claude pour les annonces pas encore notées ; au plus {BUDGET_VEILLE_USD:.2f} $"):
        with st.spinner("Lecture du BOAMP puis notation des nouvelles annonces…"):
            _lancer_veille()
    for genre, texte in st.session_state.get("veille_messages", []):
        getattr(st, genre)(texte)
else:
    st.caption("Le bouton « Lancer la veille du jour » est " + commun.MESSAGE_RESERVE[0].lower()
               + commun.MESSAGE_RESERVE[1:] + " Ci-dessous : la dernière veille enregistrée.")

du_jour = st.session_state.get("veille_du_jour")
if du_jour:
    from agent_ao.modeles import Annonce, NoteAnnonce

    st.subheader(f"Résultat de la veille du {du_jour['date']:%d/%m/%Y}")
    _liste([(Annonce(**a), NoteAnnonce(**n)) for a, n in du_jour["paires"]], du_jour["date"])
else:
    chemin = commun.chemin_instantane()
    try:
        paires, reference = charger_instantane(chemin), date_instantane(chemin)
    except (OSError, ValueError, KeyError, TypeError):
        commun.journal.exception("Instantané illisible")
        st.info("Aucune veille enregistrée pour le moment.")
    else:
        if reference:
            st.caption(f"Instantané de la veille du **{reference:%d/%m/%Y}** : annonces publiées dans les "
                       f"{JOURS_VEILLE} jours précédents. Les notes ont été données par Claude Haiku ce jour-là.")
        _liste(paires, reference)
