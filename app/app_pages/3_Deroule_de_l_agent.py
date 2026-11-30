"""Page « Déroulé de l'agent » : chaque outil appelé par l'agent autonome (entrée, résultat, coût, durée),
rejouable pas à pas ; les deux appels du pipeline fixe ; la comparaison des deux méthodes sur le dossier ; puis la
décision finale prise par les contrôles du code, alerte par alerte."""

import streamlit as st

from app import commun
from agent_ao.config import MAX_COUT_DOSSIER_USD, MAX_ETAPES, METHODE_DEFAUT
from agent_ao.modeles import Analyse


def _entree(e: dict) -> str:
    entree = e.get("entree")
    if not entree:
        return "–"
    if not isinstance(entree, dict):
        return str(entree)[:160]
    morceaux = []
    for k, v in entree.items():
        v = ", ".join(map(str, v)) if isinstance(v, list) else str(v)
        morceaux.append(f"{k} : {v if len(v) <= 90 else v[:89] + '…'}")
    return " · ".join(morceaux)


def _carte(e: dict, cumul: float, derniere: bool) -> None:
    with st.container(border=True):
        nom = commun.OUTILS.get(e["outil"], e["outil"])
        marque = " ◀ en cours" if derniere else ""
        st.markdown(f"**{e['n']}. {nom}**{marque}  \n`{e['outil'] or 'texte'}` · coût {commun.dollars(e['cout_usd'], 4)}"
                    f" · {commun.secondes(e['duree_s'])} · total {commun.dollars(cumul, 4)}")
        st.markdown(f"**Entrée :** {_entree(e)}")
        if e.get("sortie"):
            sortie = e["sortie"]
            if sortie.startswith("ERREUR"):
                st.markdown(f"**Résultat :** :red[{sortie}]")
            else:
                st.markdown("**Résultat (début) :**")
                st.text(sortie)


def _tableau(etapes: list[dict]) -> None:
    st.dataframe([{"N°": e["n"], "Outil": commun.OUTILS.get(e["outil"], e["outil"]), "Entrée": _entree(e),
                   "Résultat (début)": (e.get("sortie") or "")[:120],
                   "Coût ($)": round(e["cout_usd"], 4), "Durée (s)": round(e["duree_s"], 1)} for e in etapes],
                 hide_index=True)
    st.caption("Le coût d'un appel à Claude est porté par la première ligne de chaque tour ; les outils "
               "demandés dans le même tour sont à 0 $.")


def _rejeu(etapes: list[dict], cle: str) -> None:
    a, b, c = st.columns(3)
    if a.button("▶ Rejouer pas à pas", key=f"{cle}-debut", type="primary"):
        st.session_state[cle] = 1
    montre = st.session_state.get(cle)
    if montre is not None and montre < len(etapes) and b.button("Étape suivante", key=f"{cle}-suivante"):
        st.session_state[cle] = montre = montre + 1
    if montre is not None and c.button("Tout montrer", key=f"{cle}-tout"):
        st.session_state[cle] = montre = None
    if montre is None:
        _tableau(etapes)
        return
    st.caption(f"Étape {montre} sur {len(etapes)}")
    cumul = 0.0
    for i, e in enumerate(etapes[:montre]):
        cumul += e["cout_usd"]
        _carte(e, cumul, i == montre - 1)


def _decision_finale(analyse: Analyse, raison_arret: str | None) -> None:
    st.subheader("La décision finale : le code a le dernier mot")
    propose = commun.DECISIONS_COURTES[analyse.decision_agent]
    final = commun.DECISIONS_COURTES[analyse.decision]
    arret = commun.ARRETS.get(raison_arret or "", raison_arret or "inconnu")
    st.markdown(f"1. **Le modèle propose :** « {propose} » (fin : {arret}).\n"
                "2. **Le code contrôle**, sans appeler Claude : chaque citation est recherchée dans le dossier, "
                "chaque exigence éliminatoire est comparée au profil de l'entreprise, les délais sont "
                "recalculés, les pages illisibles sont signalées.\n"
                f"3. **Décision finale :** « {final} ».")
    titre, genre = commun.DECISIONS[analyse.decision]
    getattr(st, genre)(f"**{titre}**")
    if analyse.alertes:
        st.markdown("**Chaque alerte, et pourquoi :**")
        for icone, x in commun.alertes_affichees(analyse):
            st.markdown(f"{icone} {x}")
        st.caption("⛔ empêche de répondre · ⚠️ oblige une personne à vérifier · ℹ️ à savoir, sans changer la "
                   "décision.")
    else:
        st.caption("Aucune alerte : les contrôles confirment la proposition du modèle.")


def _trouve(analyse: Analyse) -> dict:
    """Ce que la méthode a relevé : comptes simples sur l'analyse finale."""
    elim = sum(1 for e in analyse.exigences if e.eliminatoire or e.type == "eliminatoire")
    pieces = sum(1 for e in analyse.exigences if e.type == "piece")
    citations = [x.citation_verifiee for x in [*analyse.exigences, *analyse.dates]]
    return {"Conditions éliminatoires": elim, "Pièces à fournir": pieces, "Dates": len(analyse.dates),
            "Citations retrouvées par le code": f"{sum(1 for c in citations if c)} sur {len(citations)}"}


def _comparaison(analyses: dict[str, dict]) -> None:
    st.subheader("Agent autonome ou pipeline fixe, sur ce dossier")
    colonnes = {}
    for m, b in analyses.items():
        a = Analyse.model_validate(b["analyse"])
        trace = b.get("trace") or {}
        colonnes[commun.METHODES[m] + (" (par défaut)" if m == METHODE_DEFAUT else "")] = {
            "Décision proposée par le modèle": commun.DECISIONS_COURTES[a.decision_agent],
            "Décision finale (code)": commun.DECISIONS_COURTES[a.decision],
            "Appels (outils, pour l'agent)": str(trace.get("nb_etapes", a.nb_etapes)),
            **{k: str(v) for k, v in _trouve(a).items()},
            "Coût": commun.dollars(a.cout_usd), "Durée": commun.secondes(a.duree_s),
        }
    lignes = list(dict.fromkeys(k for c in colonnes.values() for k in c))
    st.dataframe([{"": k, **{nom: c.get(k, "–") for nom, c in colonnes.items()}} for k in lignes],
                 hide_index=True)
    st.caption("Mêmes contrôles du code pour les deux méthodes. Sur les 10 dossiers réels mesurés, le pipeline "
               "fixe relève nettement plus de conditions, de dates et de pièces : c'est la méthode par défaut.")


def _resume(b: dict) -> None:
    a = Analyse.model_validate(b["analyse"])
    trace = b.get("trace") or {}
    c1, c2, c3, c4 = st.columns(4)
    if b["methode"] == "agent":
        c1.metric("Étapes", trace.get("nb_etapes", a.nb_etapes), help=f"Outils exécutés (plafond : {MAX_ETAPES})")
    else:
        c1.metric("Appels", len(b.get("etapes") or []), help="Le code décide de ce que le modèle lit")
    c2.metric("Coût total", commun.dollars(a.cout_usd),
              help=f"Plafond : {commun.dollars(MAX_COUT_DOSSIER_USD, 2)} par dossier")
    c3.metric("Durée", commun.secondes(a.duree_s))
    c4.metric("Modèle", commun.nom_modele(trace.get("modele") or a.modele))


APPELS_FIXES = {
    "fixe_appel_1": "Lire le règlement de consultation",
    "fixe_appel_2": "Lire les pages trouvées par mots clés (visite, date limite, qualification, chiffre "
                    "d'affaires, pièces, critères)",
}


def _appels_fixes(b: dict) -> None:
    st.subheader("Pipeline fixe : deux appels")
    st.markdown("Ici, c'est **le code** qui choisit ce que le modèle lit : d'abord le règlement de consultation, "
                "puis les pages qui contiennent des mots clés. Chaque appel rend la liste des exigences, dates et "
                "critères trouvés ; le second complète le premier.")
    _resume(b)
    lignes = []
    for e in b.get("etapes") or []:
        pages = (e.get("entree") or {}).get("pages") if isinstance(e.get("entree"), dict) else None
        lignes.append({"Appel": e["n"], "Ce que le code lui fait lire": APPELS_FIXES.get(e["outil"], e["outil"]),
                       "Pages lues": pages if pages is not None else "–",
                       "Coût ($)": round(e["cout_usd"], 4), "Durée (s)": round(e["duree_s"], 1),
                       "Début de la réponse": (e.get("sortie") or "")[:160]})
    if lignes:
        st.dataframe(lignes, hide_index=True)
    else:
        st.caption("Les appels de cette analyse n'ont pas été gardés.")
    st.caption("Ce que les deux appels ont relevé au total est dans le tableau de comparaison et sur la page "
               "Dossier.")


def _etapes_agent(b: dict) -> None:
    st.subheader("Agent autonome : ses étapes")
    st.markdown("L'agent choisit lui-même quels outils appeler (lire des pages, chercher un mot, noter une "
                "exigence…), jusqu'à pouvoir conclure. Chaque appel est enregistré.")
    _resume(b)
    trace = b.get("trace") or {}
    if b.get("etapes"):
        _rejeu(b["etapes"], f"rejeu-{trace.get('analyse_id') or 'x'}")
    else:
        st.caption("Les étapes de cette analyse n'ont pas été gardées.")


st.header("Déroulé de l'agent")
st.markdown("Comment le dossier a été lu, appel par appel. Deux méthodes existent : le **pipeline fixe** (par "
            "défaut, deux appels décidés par le code) et l'**agent autonome** (il choisit ses outils). Les deux "
            "finissent par les mêmes contrôles du code.")
fiches = commun.fiches_demo()
if not fiches:
    st.info("Aucune analyse enregistrée pour le moment.")
    st.stop()
f = commun.choisir_fiche(fiches, "choix_deroule")
commun.bandeau_exemple(f)
analyses = commun.blocs(f)
if len(analyses) > 1:
    _comparaison(analyses)
    st.divider()
if "agent" in analyses:
    _etapes_agent(analyses["agent"])
    st.divider()
if "fixe" in analyses:
    _appels_fixes(analyses["fixe"])
    st.divider()
methode = commun.choisir_methode(f, "methode_deroule")
b = analyses[methode]
_decision_finale(Analyse.model_validate(b["analyse"]), (b.get("trace") or {}).get("raison_arret"))
