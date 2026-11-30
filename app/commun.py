"""Ce que partagent les pages : chemins, accès, client Claude, messages d'erreur, fiches de démo, mise en forme.

Pour les tests, des variables d'environnement remplacent les chemins (`AGENT_AO_BASE`, `AGENT_AO_INSTANTANE`,
`AGENT_AO_DEMO`), et la session peut porter un faux client (`client`) ou une fausse collecte (`collecter`).
"""

import json
import logging
import os
import sys
from datetime import date, datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
for chemin in (RACINE, RACINE / "src"):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

import streamlit as st  # noqa: E402

from agent_ao import config  # noqa: E402

journal = logging.getLogger("agent_ao.app")

if not os.environ.get("AGENT_AO_SANS_DOTENV"):  # les tests n'utilisent jamais la vraie clé
    from dotenv import load_dotenv

    load_dotenv(RACINE / ".env")

MESSAGE_SANS_CLE = ("Le service d'analyse n'est pas configuré sur ce serveur (clé d'accès à Claude absente). "
                    "Les résultats déjà calculés restent consultables.")
MESSAGE_PANNE_API = ("Claude ne répond pas pour le moment (service indisponible ou surchargé). Rien n'a été "
                     "perdu : réessayez dans quelques minutes. Les résultats déjà calculés restent consultables.")
MESSAGE_PANNE = ("Un problème inattendu a empêché l'opération. Rien n'a été modifié ; réessayez plus tard. "
                 "Les résultats déjà calculés restent consultables.")
MESSAGE_BOAMP = ("Le BOAMP (site officiel des annonces) ne répond pas pour le moment : la veille utilise les "
                 "annonces déjà connues, sans les nouvelles du jour.")
MESSAGE_RESERVE = ("Réservé à l'auteur de la démo (mot de passe dans la barre de gauche) : cette action appelle "
                   "Claude et coûte quelques centimes.")

DECISIONS = {
    "go": ("✅ GO : on peut répondre", "success"),
    "no-go": ("⛔ NO-GO : ne pas répondre", "error"),
    "a_verifier": ("⚠️ À VÉRIFIER : une personne doit regarder avant de décider", "warning"),
}
DECISIONS_COURTES = {"go": "go", "no-go": "no-go", "a_verifier": "à vérifier", None: "aucune"}

OUTILS = {
    "lister_pieces": "Lister les pièces du dossier",
    "lire_pages": "Lire des pages",
    "chercher": "Chercher dans le dossier",
    "consulter_profil": "Relire le profil de l'entreprise",
    "chercher_references": "Chercher des références de l'entreprise",
    "verifier_acheteur": "Vérifier l'acheteur",
    "calculer_delai": "Calculer un délai",
    "noter_exigence": "Noter une exigence",
    "noter_date": "Noter une date",
    "noter_critere": "Noter un critère de jugement",
    "terminer": "Terminer et proposer une décision",
    "fixe_appel_1": "Lire le règlement (chaîne fixe)",
    "fixe_appel_2": "Lire les pages choisies (chaîne fixe)",
    None: "Réponse sans outil",
}

ARRETS = {
    "termine": "analyse terminée normalement",
    "max_etapes": "plafond d'étapes atteint",
    "max_cout": "plafond de coût atteint",
    "erreur_api": "Claude n'a pas répondu",
    "sans_terminer": "le modèle n'a pas conclu",
}


# ------------------------------------------------------------------------------------------- chemins
def chemin_base() -> Path:
    return Path(os.environ.get("AGENT_AO_BASE") or config.BASE)


def chemin_instantane() -> Path:
    return Path(os.environ.get("AGENT_AO_INSTANTANE") or config.INSTANTANE)


def dossier_demo() -> Path:
    return Path(os.environ.get("AGENT_AO_DEMO") or config.DATA / "demo")


def dossier_dce() -> Path:
    """Dossiers de consultation téléchargés, un sous-dossier par annonce."""
    return Path(os.environ.get("AGENT_AO_DCE") or config.DATA / "dce")


def dossier_resultats() -> Path:
    return Path(os.environ.get("AGENT_AO_RESULTATS") or RACINE / "evals" / "resultats")


# --------------------------------------------------------------------------------------------- accès
def autorise() -> bool:
    return bool(st.session_state.get("autorise"))


def client_claude():
    """Le faux client des tests, sinon un client Anthropic ; None si la clé manque."""
    faux = st.session_state.get("client")
    if faux is not None:
        return faux
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic

    return anthropic.Anthropic()


def est_panne_api(e: Exception) -> bool:
    import anthropic

    return isinstance(e, anthropic.APIError)


def depense_du_jour() -> float | None:
    """Dépense du jour (UTC) lue dans la base : analyses, notes de la veille, mémoires. None si la base est
    illisible."""
    from datetime import timezone

    from agent_ao.stockage import Stockage

    try:
        stockage = Stockage(chemin_base())
    except Exception:  # noqa: BLE001
        journal.exception("Base illisible (dépense du jour)")
        return None
    try:
        return stockage.depense_du_jour(datetime.now(timezone.utc).date())
    except Exception:  # noqa: BLE001
        journal.exception("Dépense du jour illisible")
        return None
    finally:
        stockage.close()


def refus_plafond(estime: float) -> str | None:
    """Message de refus si l'action (coût estimé `estime`) ferait dépasser `config.PLAFOND_JOUR_USD` aujourd'hui ;
    None si elle peut partir. Base illisible : refus (la dépense ne peut pas être contrôlée)."""
    depense = depense_du_jour()
    plafond = config.PLAFOND_JOUR_USD
    if depense is None:
        return ("La dépense du jour ne peut pas être lue : par prudence, aucune action payante n'est lancée. "
                "Les résultats déjà calculés restent consultables.")
    if depense + estime > plafond:
        return (f"Plafond de dépense du jour atteint : {dollars(depense, 2)} déjà dépensés aujourd'hui, cette "
                f"action coûterait jusqu'à {dollars(estime, 2)}, pour un plafond de {dollars(plafond, 2)} par jour "
                "sur cette démo. Réessayez demain ; les résultats déjà calculés restent consultables.")
    return None


def noter_depense(nature: str, cout: float) -> None:
    """Dépense hors analyse (mémoire) gardée dans la base pour le plafond du jour."""
    from agent_ao.stockage import Stockage

    try:
        stockage = Stockage(chemin_base())
    except Exception:  # noqa: BLE001
        journal.exception("Dépense non enregistrée")
        return
    try:
        stockage.noter_depense(nature, cout)
    finally:
        stockage.close()


# --------------------------------------------------------------------------------------- fiches démo
def fiches_demo() -> dict[str, dict]:
    """Fiches de `data/demo/` puis analyses lancées dans cette session, par identifiant."""
    fiches: dict[str, dict] = {}
    dossier = dossier_demo()
    if dossier.is_dir():
        for f in sorted(dossier.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                fiches[d["idweb"]] = d
            except (OSError, ValueError, KeyError):
                journal.warning("Fiche de démo illisible : %s", f)
    fiches = dict(sorted(fiches.items(), key=lambda x: ordre_demo(x[1])))
    fiches.update(st.session_state.get("analyses_session", {}))
    return fiches


ORDRE_DECISIONS = {"go": 0, "a_verifier": 1, "no-go": 2}


def ordre_demo(f: dict) -> tuple:
    """`config.DEMO_PREMIER` d'abord, puis les dossiers réels par décision attendue (go, à vérifier, no-go),
    puis l'exemple inventé."""
    return (f["idweb"] != config.DEMO_PREMIER, bool(f.get("exemple_invente")),
            ORDRE_DECISIONS.get(f.get("decision_attendue"), 3), f["idweb"])


METHODES = {"fixe": "Pipeline fixe", "agent": "Agent autonome"}
METHODES_LONGUES = {
    "fixe": "pipeline fixe en deux appels (méthode par défaut : le code choisit les pages lues)",
    "agent": "agent autonome (il choisit lui-même ses outils et les pages à lire)",
}


def blocs(f: dict) -> dict[str, dict]:
    """Méthode → analyse (résultat, trace, étapes, mémoire), la méthode principale d'abord.
    Accepte aussi l'ancien format des fiches (une seule analyse au premier niveau)."""
    from agent_ao.demo import methode_des_etapes

    if "analyses" in f:
        analyses = dict(f["analyses"])
    else:
        analyses = {methode_des_etapes(f.get("etapes", [])): {k: f.get(k) for k in ("analyse", "trace", "etapes",
                                                                                      "memoire")}}
    analyses = {m: {**b, "methode": m} for m, b in analyses.items()}
    principale = f.get("methode") if f.get("methode") in analyses else next(iter(analyses))
    return {principale: analyses.pop(principale), **analyses}


def nom_fiche(f: dict) -> str:
    objet = f["annonce"]["objet"]
    objet = objet if len(objet) <= 70 else objet[:69] + "…"
    suite = " · dossier d'exemple inventé" if f.get("exemple_invente") else " · dossier réel"
    if f.get("session"):
        suite = " · analysé à l'instant"
    return f"{objet} ({f['idweb']}){suite}"


def choisir_methode(f: dict, cle: str) -> str:
    """Méthode affichée pour ce dossier (radio s'il y en a plusieurs), partagée entre les pages comme le dossier."""
    methodes = list(blocs(f))
    choix = st.session_state.setdefault("methodes", {})
    actuelle = choix.get(f["idweb"])
    if actuelle not in methodes:
        actuelle = methodes[0]
    choix[f["idweb"]] = actuelle
    if len(methodes) == 1:
        st.caption(f"Analyse faite par : {METHODES_LONGUES.get(actuelle, actuelle)}.")
        return actuelle
    cle = f"{cle}-{f['idweb']}"
    st.session_state[cle] = actuelle

    def _retenir():
        st.session_state["methodes"][f["idweb"]] = st.session_state[cle]

    valeur = st.radio("Analyse affichée", methodes, key=cle, horizontal=True, on_change=_retenir,
                      format_func=lambda m: METHODES.get(m, m) + (" (par défaut)" if m == methodes[0] else ""),
                      help="Le même dossier a été analysé par les deux méthodes : on peut les comparer.")
    st.caption(f"Analyse faite par : {METHODES_LONGUES.get(valeur, valeur)}.")
    return valeur


CHOIX = "fiche_choisie"  # dossier choisi, partagé par les pages (et fixé par une nouvelle analyse)


def _retenir_choix(cle: str) -> None:
    st.session_state[CHOIX] = st.session_state[cle]


def choisir_fiche(fiches: dict[str, dict], cle: str) -> dict:
    """Sélecteur des pages Dossier et Déroulé. Le choix vit dans `CHOIX` : il est recopié dans la clé du widget
    avant sa création (Streamlit ignore `index` dès que la clé a un état, et oublie l'état d'un widget absent de
    la page affichée), et le widget le met à jour quand on change de dossier."""
    ids = list(fiches)
    actuel = st.session_state.get(CHOIX)
    if actuel not in ids:
        actuel = ids[0]
    st.session_state[CHOIX] = actuel
    st.session_state[cle] = actuel
    choix = st.selectbox("Dossier", ids, format_func=lambda i: nom_fiche(fiches[i]), key=cle,
                         on_change=_retenir_choix, args=(cle,))
    return fiches[choix]


def bandeau_exemple(f: dict) -> None:
    if f.get("exemple_invente"):
        st.info("**Dossier d'exemple inventé.** L'acheteur, le marché et les pièces sont fictifs : ce dossier a "
                "été fabriqué pour tester l'agent (il contient même une page scannée illisible et une consigne "
                "cachée).")
    elif not f.get("session"):
        attendue = f.get("decision_attendue")
        debut = next(iter(blocs(f).values()), {}).get("trace", {}).get("debut")
        quand = f" du {jour(debut)}" if debut else ""
        texte = (f"**Dossier réel** du BOAMP, analysé lors de la mesure{quand}. Les pièces ne sont pas publiées "
                 "ici : seules de courtes citations (300 caractères au plus).")
        if attendue:
            texte += (f" Décision attendue par la réponse de référence, écrite et relue à la main : "
                      f"**{DECISIONS_COURTES.get(attendue, attendue)}**.")
        st.info(texte)


# ------------------------------------------------------------------------------------- mise en forme
def dollars(x: float, chiffres: int = 3) -> str:
    return f"{x:.{chiffres}f} $".replace(".", ",")


def secondes(x: float) -> str:
    return f"{x:.1f} s".replace(".", ",")


def jour(d) -> str:
    if isinstance(d, str):
        d = datetime.fromisoformat(d)
    return f"{d:%d/%m/%Y}" if isinstance(d, (date, datetime)) else "–"


ICONES_ALERTES = {"no-go": "⛔", "a_verifier": "⚠️", "info": "ℹ️"}


def icone_alerte(niveau: str) -> str:
    """⛔ ce qui donne un no-go, ⚠️ ce qui oblige à vérifier, ℹ️ le reste : le niveau donné par `decider`."""
    return ICONES_ALERTES.get(niveau, "ℹ️")


def alertes_affichees(analyse) -> list[tuple[str, str]]:
    """(icône, texte) de chaque alerte de l'analyse, dans l'ordre, d'après son niveau."""
    return [(icone_alerte(analyse.niveau_alerte(x)), x) for x in analyse.alertes]


def nom_modele(modele: str | None) -> str:
    """« claude-sonnet-5-5 » → « Sonnet 5.5 »."""
    if not modele:
        return "–"
    morceaux = modele.removeprefix("claude-").split("-")
    nom, version = morceaux[0].capitalize(), ".".join(m for m in morceaux[1:] if m.isdigit())
    return f"{nom} {version}".strip()
