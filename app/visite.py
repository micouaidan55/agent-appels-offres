"""Visite guidée : six étapes, chacune sur sa page. Elle s'ouvre à la première visite et se relance depuis la
barre de gauche. Toute nouvelle fonction de l'interface doit y être ajoutée."""

from dataclasses import dataclass

import streamlit as st

from agent_ao.config import JOURS_VEILLE, SEUIL_NOTE


@dataclass(frozen=True)
class Etape:
    titre: str
    texte: str
    page: str  # chemin de la page, relatif à app/main.py


VEILLE = "app_pages/1_Veille.py"
DOSSIER = "app_pages/2_Dossier.py"
DEROULE = "app_pages/3_Deroule_de_l_agent.py"
TABLEAU = "app_pages/4_Tableau_de_bord.py"

ETAPES = [
    Etape("Bienvenue",
          "Cette démo montre un assistant pour **Volta Bièvre**, une PME d'électricité inventée (25 salariés, "
          "Val-de-Marne). Il fait deux choses : chaque jour, il repère les appels d'offres publics qui la "
          "concernent ; puis, pour un dossier choisi, il lit les pièces et dit s'il faut répondre. "
          "Rien n'est jamais déposé ni envoyé : il prépare, une personne décide.", VEILLE),
    Etape("1. La veille du jour",
          "Les annonces du BOAMP (le journal officiel des marchés publics) des "
          f"{JOURS_VEILLE} derniers jours, en "
          "Île-de-France, sont triées par le code puis notées sur 100 par Claude. À partir de "
          f"{SEUIL_NOTE}, l'annonce "
          "est proposée, avec ses raisons, le lot visé et la date limite.", VEILLE),
    Etape("2. La décision sur un dossier",
          "Pour un dossier, la décision est affichée en grand : **go**, **no-go** ou **à vérifier**. "
          "Chaque alerte dit pourquoi. Chaque exigence est citée mot pour mot avec sa page, et le code "
          "vérifie que la citation existe vraiment dans le dossier. Par défaut, le dossier est lu par un "
          "**pipeline fixe** en deux appels (le code choisit les pages) : à la mesure, c'est lui qui relève le "
          "plus. Pour les dossiers réels, on peut afficher aussi l'analyse de l'**agent autonome**.", DOSSIER),
    Etape("3. Les pièces et le mémoire",
          "Plus bas : la liste des pièces à fournir, à cocher au fur et à mesure, et un brouillon de mémoire "
          "technique, modifiable et téléchargeable en Word. Le code signale ce qui n'est pas dans le profil de "
          "l'entreprise et écrit « À compléter » ce qui manque ; ce contrôle ne voit pas tout (à la mesure, "
          "4 inventions relevées par le juge dans 5 brouillons) : le brouillon se relit toujours. Avec le mot de passe, « Lancer l'analyse » utilise le pipeline fixe, et la "
          "case « Comparer avec l'agent autonome » lance aussi l'autre méthode.", DOSSIER),
    Etape("4. Le déroulé : agent ou pipeline fixe",
          "Ici, on voit comment le dossier a été lu : les étapes de l'agent autonome (outils appelés, coût, "
          "durée, bouton « Rejouer »), les deux appels du pipeline fixe, et un tableau qui compare les deux "
          "méthodes sur ce dossier. À la fin, le code contrôle tout et peut remplacer la décision proposée.",
          DEROULE),
    Etape("5. Les mesures honnêtes",
          "Le tableau de bord donne les chiffres mesurés sur 10 vrais dossiers, pour les trois configurations, "
          "en commençant par les faux « go » (aucun). Puis ceux de la veille : le jeu de contrôle, jamais utilisé "
          "pour régler, avec ses limites.", TABLEAU),
]


def lancer() -> None:
    st.session_state["visite"] = 0


def _aller(i: int) -> None:
    st.session_state["visite"] = i
    st.switch_page(ETAPES[i].page)


def afficher() -> None:
    """À appeler avant la page : ouvre la visite la première fois, puis montre l'étape en cours."""
    if "visite" not in st.session_state:
        st.session_state["visite"] = 0  # première visite de la session
    i = st.session_state["visite"]
    if i is None:
        return
    etape = ETAPES[i]
    with st.container(border=True):
        st.markdown(f"**Visite guidée · étape {i + 1} sur {len(ETAPES)} : {etape.titre}**")
        st.markdown(etape.texte)
        a, b, c = st.columns([1, 1, 4])
        if i > 0 and a.button("◀ Précédent", key="visite_prec"):
            _aller(i - 1)
        if i < len(ETAPES) - 1:
            if b.button("Suivant ▶", key="visite_suiv", type="primary"):
                _aller(i + 1)
        elif b.button("Terminer", key="visite_fin", type="primary"):
            st.session_state["visite"] = None
            st.rerun()
        if i < len(ETAPES) - 1 and c.button("Passer la visite", key="visite_passer"):
            st.session_state["visite"] = None
            st.rerun()
