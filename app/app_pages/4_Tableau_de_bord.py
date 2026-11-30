"""Page « Tableau de bord » : mesure des dossiers réels (trois configurations, faux go d'abord) ; coût, durée et
étapes de chaque dossier de la démo ; chiffres de la veille (jeu de contrôle, puis jeu de réglage, avec leurs
limites). Tout est lu dans `evals/resultats/`."""

import streamlit as st

from app import commun, mesures
from agent_ao.config import MAX_COUT_DOSSIER_USD, MAX_ETAPES, METHODE_DEFAUT, SEUIL_NOTE
from agent_ao.modeles import Analyse

ORDRE = ("Rappel", "Précision", "Lot correct", "Coût par jour")
EXPLICATIONS = {
    "Rappel": "part des annonces utiles que l'assistant trouve",
    "Précision": "part de ses propositions qui sont vraiment utiles",
    "Lot correct": "il vise le bon lot quand le marché en a plusieurs",
    "Coût par jour": "prix des appels à Claude pour une journée d'annonces",
}
# Limites du jeu de contrôle relevées à la main lors de la mesure (evals/resultats, section « Jeu de contrôle »)
LIMITES_CONTROLE = [
    "Peu d'annonces vraiment nouvelles : la plupart avaient été lues pendant la préparation des jeux "
    "(sans servir au réglage).",
    "Aucune annonce piège « délai trop court » dans ce jeu.",
]


def _dossiers(fiches: dict[str, dict]) -> None:
    st.subheader("Les dossiers de la démo")
    lignes = []
    for f in fiches.values():
        for m, b in commun.blocs(f).items():
            a = Analyse.model_validate(b["analyse"])
            lignes.append({"Dossier": commun.nom_fiche(f), "Méthode": commun.METHODES.get(m, m),
                           "Décision": commun.DECISIONS_COURTES[a.decision],
                           "Attendue": commun.DECISIONS_COURTES.get(f.get("decision_attendue"), "–"),
                           "Étapes": a.nb_etapes, "Coût": commun.dollars(a.cout_usd),
                           "Durée": commun.secondes(a.duree_s), "Modèle": commun.nom_modele(a.modele),
                           "Fin": commun.ARRETS.get((b.get("trace") or {}).get("raison_arret") or "", "–")})
    if lignes:
        st.dataframe(lignes, hide_index=True)
        st.caption(f"Plafonds par dossier : {MAX_ETAPES} étapes pour l'agent, "
                   f"{commun.dollars(MAX_COUT_DOSSIER_USD, 2)} pour les deux méthodes. « Attendue » : la décision "
                   "de la réponse de référence écrite et relue à la main.")
    else:
        st.caption("Aucun dossier analysé pour le moment.")


LIGNES_DOSSIERS = [  # (libellé, clé de l'agrégat, forme, objectif) ; les faux go d'abord
    ("Faux « go » (dire « répondez » à tort)", "faux_go", "nombre", "0"),
    ("Faux « go » proposés par le modèle, rattrapés par le code", "faux_go_agent", "nombre", "–"),
    ("Décision finale juste", "decision_correcte", "sur", "9/10 au moins"),
    ("Décision proposée par le modèle juste", "decision_agent_correcte", "sur", "–"),
    ("Conditions éliminatoires trouvées", "eliminatoires_trouvees", "pourcent", "95 % au moins"),
    ("Dates exactes", "dates_exactes", "pourcent", "100 %"),
    ("Pièces à fournir trouvées", "pieces_trouvees", "pourcent", "95 % au moins"),
    ("Citations retrouvées par le code", "citations_verifiees", "pourcent", "95 % au moins"),
    ("Coût moyen par dossier", "cout_moyen", "dollars", f"{commun.dollars(MAX_COUT_DOSSIER_USD, 2)} au plus"),
    ("Durée moyenne", "duree_moyenne", "secondes", "–"),
]


def _valeur(agrege: dict, cle: str, forme: str) -> str:
    if forme == "pourcent":
        return mesures.pourcent(mesures.paire(agrege, cle))
    if forme == "sur":
        return mesures.sur(mesures.paire(agrege, cle))
    v = agrege.get(cle)
    if v is None:
        return "–"
    if forme == "dollars":
        return commun.dollars(v)
    if forme == "secondes":
        return f"{v:.0f} s"
    return str(v)


def _mesure_dossiers() -> None:
    st.subheader("Analyse des dossiers : les chiffres mesurés")
    configs = {c.nom: c for c in mesures.dossiers(commun.dossier_resultats())}
    if not configs:
        st.info("**Mesures des 10 dossiers : à venir.**")
        return
    nb = max(c.agrege.get("nb", 0) for c in configs.values())
    st.markdown(f"{nb} vrais dossiers de consultation ont été lus d'abord à la main (réponse de référence : "
                "décision, conditions éliminatoires, dates, pièces), puis analysés par chaque méthode. "
                "**Le plus grave, un faux « go », est compté en premier.**")
    st.dataframe([{"Mesure": libelle, **{c.libelle: _valeur(c.agrege, cle, forme) for c in configs.values()},
                   "Objectif": objectif} for libelle, cle, forme, objectif in LIGNES_DOSSIERS], hide_index=True)
    st.markdown(mesures.ce_que_montre(configs, METHODE_DEFAUT))
    st.caption(f"Limites : {nb} dossiers seulement (un dossier pèse {100 / nb:.0f} points) ; un seul passage par "
               "méthode ; la liste complète des pièces n'a été relue à la main que sur 2 dossiers ; certains "
               "dossiers ne peuvent pas finir en « go » (pièce illisible, règlement absent)." if nb else "")


def _tuiles(jeu: mesures.Jeu) -> None:
    colonnes = st.columns(len(ORDRE))
    for col, nom in zip(colonnes, ORDRE):
        m = jeu.mesures.get(nom)
        if m is None:
            continue
        marque = {True: "✓ objectif tenu", False: "✗ objectif manqué", None: ""}[m.atteint]
        col.metric(nom, m.resultat, help=EXPLICATIONS[nom])
        col.caption(f"objectif {m.objectif} · {marque}")


def _resume(jeu: mesures.Jeu) -> str:
    manques = [n.lower() for n in ORDRE if n in jeu.mesures and jeu.mesures[n].atteint is False]
    texte = (f"Sur {jeu.nb_annonces} annonces réelles jamais utilisées pour régler l'assistant, dont "
             f"{jeu.nb_pertinentes} utiles pour l'entreprise, ")
    rappel = jeu.mesures.get("Rappel")
    if rappel:
        texte += f"il en trouve {rappel.resultat} au seuil de {SEUIL_NOTE}. "
    if manques:
        texte += "Objectif manqué : " + ", ".join(manques) + ". Les autres objectifs sont tenus."
    else:
        texte += "Tous les objectifs sont tenus."
    return texte


def _veille() -> None:
    st.subheader("Veille : les chiffres mesurés")
    dossier = commun.dossier_resultats()
    controle, reglage = mesures.controle(dossier), mesures.reglage(dossier)
    if controle is None and not reglage:
        st.info("Mesures de la veille à venir.")
        return
    st.markdown("Des annonces réelles du BOAMP ont d'abord été classées à la main (utile ou non pour "
                "l'entreprise, et quel lot), puis notées par l'assistant. On compare les deux.")
    if controle:
        with st.container(border=True):
            st.markdown("#### Jeu de contrôle : la mesure honnête")
            _tuiles(controle)
            st.markdown(_resume(controle))
            point = 100 / controle.nb_pertinentes if controle.nb_pertinentes else 0
            limites = [f"Avec {controle.nb_pertinentes} annonces utiles, une seule annonce ratée de plus fait "
                       f"perdre environ {point:.0f} points de rappel."] + LIMITES_CONTROLE
            st.markdown("**Limites :**\n" + "\n".join(f"- {x}" for x in limites))
    else:
        st.caption("Jeu de contrôle : mesure à venir.")
    if reglage:
        with st.expander("Jeu de réglage : des chiffres meilleurs, mais optimistes"):
            st.warning("Ces annonces ont servi à régler l'assistant (profil, consigne, seuil), puis à le "
                       "mesurer : les chiffres sont donc trop flatteurs. Deux mesures avec les mêmes réglages "
                       "montrent aussi l'écart dû au hasard.")
            st.dataframe([{"Mesure": f"Mesure {i}", "Annonces": j.nb_annonces, "Utiles": j.nb_pertinentes,
                           **{n: j.mesures[n].resultat for n in ORDRE if n in j.mesures}}
                          for i, j in enumerate(reglage, 1)], hide_index=True)


st.header("Tableau de bord")
_mesure_dossiers()
st.divider()
_dossiers(commun.fiches_demo())
st.divider()
_veille()
