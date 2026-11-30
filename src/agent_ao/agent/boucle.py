"""Boucle de l'agent : appels à Claude avec les outils, plafonds (étapes, coût, erreurs d'API) et traces.

Une « étape » est un outil exécuté : `max_etapes` compte les appels d'outils, pas les tours d'API
(une réponse peut demander plusieurs outils). Le coût cumulé est vérifié avant chaque nouvel appel à l'API ;
il n'est pas fait si le coût cumulé plus celui du dernier tour dépasserait `max_cout`. Le coût d'un tour
pouvant dépasser celui du précédent, le total peut encore dépasser un peu le plafond.
"""

import json
import logging
import time
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

import anthropic

from agent_ao.agent.consigne import CONSIGNE
from agent_ao.agent.outils import Carnet, Outils
from agent_ao.config import MAX_COUT_DOSSIER_USD, MAX_ETAPES, MODELE_AGENT
from agent_ao.couts import cout_reponse
from agent_ao.dossier.index import IndexDossier
from agent_ao.dossier.lecture import Page, lire_dossier
from agent_ao.modeles import Annonce
from agent_ao.profil import Profil
from agent_ao.stockage import Stockage

logger = logging.getLogger(__name__)

# « sans_terminer » : l'agent a fini sans appeler terminer, même après un rappel (ou a refusé de répondre).
RaisonArret = Literal["termine", "max_etapes", "max_cout", "erreur_api", "sans_terminer"]

MAX_ERREURS_API = 2  # erreurs d'API de suite avant l'arrêt (le SDK a déjà refait ses propres essais)
MAX_JETONS_REPONSE = 16_000
RESTE_POUR_RAPPEL = 5  # à partir de ce nombre d'outils restants, l'agent est prévenu à chaque tour
PART_BUDGET_RAPPEL = 0.8  # idem quand le coût dépasse cette part du budget
CACHE = {"type": "ephemeral"}
PREFIXE_ERREUR = "ERREUR :"  # préfixe exact des erreurs rendues par Outils.executer
NON_EXECUTE = "NON EXÉCUTÉ"
REPONSE_VIDE = "(réponse vide)"
RAPPEL_TERMINER = ("Tu n'as pas appelé l'outil terminer. Appelle-le maintenant avec ta décision "
                   "(go, no-go ou a_verifier) et tes raisons.")


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat()


def _premier_message(a: Annonce, date_reference: date, max_etapes: int) -> str:
    limite = a.date_limite.strftime("%d/%m/%Y %H:%M") if a.date_limite else "non précisée"
    lots = "; ".join(f"lot {lot.numero or '?'} : {lot.intitule}" for lot in a.lots) or "aucun lot"
    return (f"Date de référence de l'analyse : {date_reference.isoformat()}.\n"
            f"Annonce {a.idweb} : {a.objet}\nAcheteur : {a.acheteur}\nDate limite annoncée : {limite}\n"
            f"Lots : {lots}\n\n"
            f"Analyse le dossier de consultation de cette annonce. Tu as droit à {max_etapes} appels d'outils "
            "au plus.")


def _jetons(usage) -> tuple[int, int, int]:
    """(entrée hors lecture de cache, écriture en cache comprise ; sortie ; lus en cache)."""
    def n(champ):
        return getattr(usage, champ, None) or 0
    return n("input_tokens") + n("cache_creation_input_tokens"), n("output_tokens"), n("cache_read_input_tokens")


def _rappel(reste: int, cout: float, max_cout: float) -> str | None:
    morceaux = []
    if reste <= RESTE_POUR_RAPPEL:
        morceaux.append(f"Il te reste {reste} appel(s) d'outils.")
    if max_cout > 0 and cout >= PART_BUDGET_RAPPEL * max_cout:
        morceaux.append("Le budget de cette analyse est presque épuisé.")
    if not morceaux:
        return None
    return " ".join(morceaux) + " Note l'essentiel puis appelle terminer."


def executer_tour(appels: list, outils: Outils, carnet: Carnet, nb_etapes: int, max_etapes: int,
                  tracer=lambda bloc, sortie, duree: None) -> tuple[list[dict], int]:
    """Exécute les `tool_use` d'un tour, dans l'ordre. Rend un `tool_result` pour chaque bloc (l'API l'exige),
    et le nouveau nombre d'étapes. Après `terminer`, ou une fois `max_etapes` atteint, les blocs suivants
    ne sont pas exécutés : leur résultat le dit, marqué en erreur, et ils ne sont pas tracés."""
    resultats = []
    for bloc in appels:
        if carnet.termine is not None or nb_etapes >= max_etapes:
            motif = "l'analyse est terminée" if carnet.termine is not None else "plafond d'outils atteint"
            resultats.append({"type": "tool_result", "tool_use_id": bloc.id, "is_error": True,
                              "content": f"{NON_EXECUTE} : {motif}."})
            continue
        debut_outil = time.monotonic()
        sortie = outils.executer(bloc.name, bloc.input)
        duree = time.monotonic() - debut_outil
        nb_etapes += 1
        resultat = {"type": "tool_result", "tool_use_id": bloc.id, "content": sortie}
        if sortie.startswith(PREFIXE_ERREUR):
            resultat["is_error"] = True
        resultats.append(resultat)
        tracer(bloc, sortie, duree)
    return resultats, nb_etapes


def analyser(annonce: Annonce, dossier: Path, profil: Profil, date_reference: date, client,
             modele: str = MODELE_AGENT, max_etapes: int = MAX_ETAPES, max_cout: float = MAX_COUT_DOSSIER_USD,
             stockage: Stockage | None = None, pages: list[Page] | None = None) -> tuple[Carnet, dict]:
    """Fait analyser le dossier par l'agent. Rend le carnet et un bilan : `nb_etapes`, `cout_usd`, `duree_s`,
    `partiel`, `raison_arret`, `analyse_id`. Une analyse est partielle dès qu'elle ne finit pas par terminer.
    `pages` : le dossier déjà lu, pour ne pas le relire."""
    carnet = Carnet()
    outils = Outils(IndexDossier(lire_dossier(dossier) if pages is None else pages), profil, date_reference, carnet)
    schemas = outils.schemas()
    schemas[-1] = {**schemas[-1], "cache_control": CACHE}
    systeme = [{"type": "text", "text": CONSIGNE, "cache_control": CACHE}]
    messages: list[dict] = [{"role": "user", "content": _premier_message(annonce, date_reference, max_etapes)}]

    analyse_id = uuid.uuid4().hex
    depart = time.monotonic()
    if stockage is not None:
        stockage.debuter_analyse(analyse_id, annonce.idweb, modele, _maintenant())

    lignes = 0

    def tracer(outil, entree, sortie, jetons, cout_ligne, duree):
        nonlocal lignes
        lignes += 1
        if stockage is not None:
            stockage.ajouter_etape(analyse_id, lignes, _maintenant(), outil, entree, sortie, *jetons,
                                   cout_ligne, duree)

    nb_etapes, cout, cout_dernier_tour, erreurs, rappel_fait = 0, 0.0, 0.0, 0, False
    raison: str | None = None
    while raison is None:
        if nb_etapes >= max_etapes:  # max_etapes <= 0 : aucun appel
            raison = "max_etapes"
            break
        # plafond de coût, vérifié avant l'appel : déjà atteint, ou dépassé si le prochain tour coûte
        # autant que le dernier (estimation prudente : l'historique ne fait que grandir)
        if cout >= max_cout or cout + cout_dernier_tour > max_cout:
            raison = "max_cout"
            break
        debut_appel = time.monotonic()
        try:
            r = client.messages.create(model=modele, max_tokens=MAX_JETONS_REPONSE, system=systeme, tools=schemas,
                                       messages=messages, cache_control=CACHE)
        except anthropic.APIError as e:
            erreurs += 1
            logger.warning("Erreur d'API (%d de suite) : %s", erreurs, e)
            if erreurs >= MAX_ERREURS_API:
                raison = "erreur_api"
            continue
        erreurs = 0
        duree_appel = time.monotonic() - debut_appel
        cout_tour = cout_reponse(r.usage, modele)
        cout += cout_tour
        cout_dernier_tour = cout_tour
        jetons = _jetons(r.usage)
        # l'API refuse un message assistant vide : un texte le remplace, pour que le rappel arrive
        messages.append({"role": "assistant", "content": r.content or [{"type": "text", "text": REPONSE_VIDE}]})
        appels = [b for b in r.content if getattr(b, "type", None) == "tool_use"]

        if not appels:  # réponse sans outil : une ligne de trace sans outil, pour garder son coût
            texte = " ".join(getattr(b, "text", "") for b in r.content if getattr(b, "type", None) == "text")
            tracer(None, None, texte, jetons, cout_tour, duree_appel)
            if rappel_fait or r.stop_reason == "refusal":
                raison = "sans_terminer"
            else:
                rappel_fait = True
                messages.append({"role": "user", "content": RAPPEL_TERMINER})
            continue

        premier = True

        def tracer_outil(bloc, sortie, duree):
            # le coût et les jetons du tour vont sur la première ligne du tour, les suivantes sont à 0
            nonlocal premier
            tracer(bloc.name, json.dumps(bloc.input, ensure_ascii=False, default=str), sortie,
                   jetons if premier else (0, 0, 0), cout_tour if premier else 0.0,
                   duree + (duree_appel if premier else 0.0))
            premier = False

        resultats, nb_etapes = executer_tour(appels, outils, carnet, nb_etapes, max_etapes, tracer_outil)

        if carnet.termine is not None:
            raison = "termine"
        elif nb_etapes >= max_etapes:
            raison = "max_etapes"
        rappel = None if raison else _rappel(max_etapes - nb_etapes, cout, max_cout)
        # les résultats sont ajoutés même à l'arrêt : la conversation reste valide si on la reprend
        messages.append({"role": "user", "content": resultats + ([{"type": "text", "text": rappel}] if rappel else [])})

    partiel = raison != "termine"
    decision = carnet.termine["decision"] if carnet.termine else None
    if stockage is not None:
        stockage.finir_analyse(analyse_id, _maintenant(), nb_etapes, cout, raison, partiel, decision)
    bilan = {"nb_etapes": nb_etapes, "cout_usd": cout, "duree_s": time.monotonic() - depart, "partiel": partiel,
             "raison_arret": raison, "analyse_id": analyse_id}
    logger.info("Analyse %s de %s : %s, %d étapes, %.4f $", analyse_id, annonce.idweb, raison, nb_etapes, cout)
    return carnet, bilan
