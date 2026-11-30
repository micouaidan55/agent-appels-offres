"""Fiches de démo : une analyse, ses étapes et son mémoire, en JSON court (sans pièce entière du dossier).

Écrites par `scripts/preanalyser_demo.py` dans `data/demo/<idweb>.json`, lues par l'interface. Une analyse
lancée depuis l'interface est mise dans la même forme. Chaque citation et chaque résumé d'outil est coupé à
`MAX_EXTRAIT` caractères, et les coordonnées de tiers (e-mails, téléphones, SIRET) y sont masquées.
"""

import json
import sqlite3

from agent_ao.modeles import Analyse, Annonce
from agent_ao.texte import masquer_contacts, masquer_tout

MAX_EXTRAIT = 300  # caractères


def couper(texte: str | None, n: int = MAX_EXTRAIT) -> str | None:
    """Le texte, coordonnées de tiers masquées (avant la coupe : pas de numéro à demi coupé), puis coupé à `n`."""
    if texte is None:
        return texte
    texte = masquer_contacts(texte)
    if len(texte) <= n:
        return texte
    return texte[: n - 1].rstrip() + "…"


def couper_tout(valeur):
    """Coupe chaque chaîne d'une structure JSON à MAX_EXTRAIT caractères."""
    if isinstance(valeur, str):
        return couper(valeur)
    if isinstance(valeur, list):
        return [couper_tout(v) for v in valeur]
    if isinstance(valeur, dict):
        return {k: couper_tout(v) for k, v in valeur.items()}
    return valeur


def derniere_analyse(bd: sqlite3.Connection, idweb: str, analyse_id: str | None = None) -> dict | None:
    """Dernière analyse finie de l'annonce qui a un résultat après contrôles (ou celle d'`analyse_id`)."""
    curseur = bd.cursor()
    curseur.row_factory = sqlite3.Row
    if analyse_id:
        ligne = curseur.execute("SELECT * FROM analyses WHERE analyse_id = ?", (analyse_id,)).fetchone()
    else:
        ligne = curseur.execute(
            "SELECT * FROM analyses WHERE idweb = ? AND fin IS NOT NULL AND resultat_json IS NOT NULL "
            "ORDER BY fin DESC LIMIT 1", (idweb,)).fetchone()
    return dict(ligne) if ligne and ligne["resultat_json"] else None


def etapes(bd: sqlite3.Connection, analyse_id: str) -> list[dict]:
    curseur = bd.cursor()
    curseur.row_factory = sqlite3.Row
    res = []
    for e in curseur.execute("SELECT * FROM etapes WHERE analyse_id = ? ORDER BY n", (analyse_id,)):
        try:
            entree = json.loads(e["entree_json"]) if e["entree_json"] else None
        except ValueError:
            entree = e["entree_json"]
        res.append({"n": e["n"], "outil": e["outil"], "entree": couper_tout(entree),
                    "sortie": couper(e["sortie_resume"]), "jetons_entree": e["jetons_entree"],
                    "jetons_sortie": e["jetons_sortie"], "jetons_cache_lus": e["jetons_cache_lus"],
                    "cout_usd": e["cout_usd"], "duree_s": e["duree_s"]})
    return res


def analyse_courte(analyse: Analyse) -> dict:
    """L'analyse en JSON, citations coupées à MAX_EXTRAIT caractères."""
    a = analyse.model_copy(deep=True)
    for x in [*a.exigences, *a.dates]:
        x.citation = couper(x.citation)
    return masquer_tout(a.model_dump(mode="json"))


def methode_des_etapes(etapes_: list[dict]) -> str:
    """« fixe » pour le pipeline fixe (outils fixe_appel_*), « agent » pour l'agent autonome."""
    return "fixe" if any((e.get("outil") or "").startswith("fixe_appel") for e in etapes_) else "agent"


def bloc(bd: sqlite3.Connection, idweb: str, memoire: dict | None = None,
         analyse_id: str | None = None) -> dict | None:
    """Une analyse (dernière de `idweb`, ou celle d'`analyse_id`) : méthode, résultat, trace, étapes, mémoire."""
    ligne = derniere_analyse(bd, idweb, analyse_id)
    if ligne is None:
        return None
    analyse = Analyse.model_validate_json(ligne["resultat_json"])
    etapes_ = etapes(bd, ligne["analyse_id"])
    return {
        "methode": methode_des_etapes(etapes_),
        "analyse": analyse_courte(analyse),
        "trace": {k: ligne[k] for k in ("analyse_id", "modele", "debut", "fin", "nb_etapes", "cout_usd",
                                        "raison_arret", "decision")},
        "etapes": etapes_,
        "memoire": masquer_tout(memoire),
    }


def fiche(annonce: Annonce, blocs: list[dict], exemple: bool = False, principale: str | None = None,
          decision_attendue: str | None = None) -> dict:
    """Fiche de démo d'une annonce : une analyse par méthode ; `principale` est celle affichée d'abord
    (par défaut METHODE_DEFAUT si elle est présente)."""
    from agent_ao.config import METHODE_DEFAUT

    analyses = {b["methode"]: b for b in blocs}
    if principale not in analyses:
        principale = METHODE_DEFAUT if METHODE_DEFAUT in analyses else next(iter(analyses))
    return {"idweb": annonce.idweb, "exemple_invente": exemple, "annonce": annonce.model_dump(mode="json"),
            "methode": principale, "decision_attendue": decision_attendue, "analyses": analyses}
