"""Interface Streamlit de l'agent appels d'offres : `uv run streamlit run app/main.py`.

Quatre pages : la veille du jour, un dossier analysé, le déroulé de l'agent, le tableau de bord. La démo publique
ne montre que des résultats déjà calculés (gratuits) ; avec le mot de passe (`AGENT_AO_MOT_DE_PASSE`), l'auteur
peut lancer la veille, une analyse ou un mémoire, qui appellent Claude.
"""

import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import streamlit as st  # noqa: E402

from app import commun, visite  # noqa: E402
from app.acces import essayer  # noqa: E402

st.set_page_config(page_title="Agent appels d'offres", page_icon="⚡", layout="wide")

page = st.navigation([
    st.Page(visite.VEILLE, title="Veille du jour", icon=":material/travel_explore:", default=True),
    st.Page(visite.DOSSIER, title="Dossier", icon=":material/description:"),
    st.Page(visite.DEROULE, title="Déroulé de l'agent", icon=":material/account_tree:"),
    st.Page(visite.TABLEAU, title="Tableau de bord", icon=":material/monitoring:"),
])

with st.sidebar:
    st.markdown("**Volta Bièvre** · PME d'électricité inventée, Arcueil (94)")
    st.caption("Un assistant qui repère les appels d'offres publics et lit les dossiers. Il prépare ; une "
               "personne décide. Rien n'est déposé ni envoyé.")
    if st.button("Revoir la visite guidée", icon=":material/tour:"):
        visite.lancer()
        st.switch_page(visite.VEILLE)
    st.divider()
    if commun.autorise():
        st.success("Accès auteur ouvert : les boutons payants sont visibles.")
        if st.button("Fermer l'accès"):
            st.session_state["autorise"] = False
            st.rerun()
    else:
        with st.form("acces", border=False):
            saisie = st.text_input("Mot de passe de l'auteur", type="password",
                                   help="Seulement pour lancer la veille ou une analyse (payant). "
                                        "Tout le reste est libre.")
            if st.form_submit_button("Entrer"):
                ouvert, erreur = essayer(st.session_state, saisie, time.monotonic())
                if ouvert:
                    st.session_state["autorise"] = True
                    st.rerun()
                else:
                    st.error(erreur)

st.title("Agent appels d'offres")
visite.afficher()
page.run()
