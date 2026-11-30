"""Analyse d'un dossier de consultation (pipeline fixe par défaut, ou agent autonome), puis contrôles du code et
décision finale. `--methode` choisit la méthode (par défaut config.METHODE_DEFAUT).

Payant : affiche le coût estimé et s'arrête s'il dépasse --budget ; l'analyse elle-même est plafonnée à --budget
(et à MAX_COUT_DOSSIER_USD). L'annonce doit déjà être dans la base (collecte de la veille).
"""

import argparse
import logging
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.agent.controles import analyser_dossier  # noqa: E402
from agent_ao.agent.fixe import analyser_dossier_fixe  # noqa: E402
from agent_ao.couts import tarif  # noqa: E402
from agent_ao.dossier.lecture import lire_dossier  # noqa: E402
from agent_ao.stockage import Stockage  # noqa: E402

# Mesuré (Task 8) : 0,056 $ avec Sonnet pour les 12 pages du DCE inventé, arrondi au-dessus
COUT_PAGE_ESTIME_USD = 0.006  # agent, au tarif de config.MODELE_AGENT
# Pipeline fixe : deux appels de taille bornée, quel que soit le dossier ; mesuré le 30/11 sur 10 DCE réels :
# 0,12 à 0,30 $ par dossier avec Sonnet (evals/resultats/synthese_dossiers.md), on prend le haut
COUT_FIXE_ESTIME_USD = 0.30


def estimer_cout(nb_pages: int, modele: str, methode: str = "agent") -> float:
    """Coût estimé d'une analyse, au prorata du tarif d'entrée du modèle : agent, proportionnel au nombre de
    pages ; pipeline fixe, un forfait par dossier."""
    rapport = tarif(modele)["input"] / tarif(config.MODELE_AGENT)["input"]
    if methode == "fixe":
        return COUT_FIXE_ESTIME_USD * rapport
    return max(nb_pages, 1) * COUT_PAGE_ESTIME_USD * rapport


def _client():
    import anthropic

    return anthropic.Anthropic()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--idweb", required=True, help="identifiant BOAMP de l'annonce")
    p.add_argument("--dossier", required=True, type=Path, help="dossier des pièces du DCE")
    p.add_argument("--methode", choices=("fixe", "agent"), default=config.METHODE_DEFAUT,
                   help=f"pipeline fixe ou agent autonome (par défaut {config.METHODE_DEFAUT})")
    p.add_argument("--modele", default=config.MODELE_AGENT, help="modèle Claude de l'analyse")
    p.add_argument("--budget", type=float, default=config.MAX_COUT_DOSSIER_USD, help="dépense maximale en dollars")
    p.add_argument("--base", type=Path, default=config.BASE, help="base SQLite (par défaut celle du projet)")
    p.add_argument("--date-reference", type=date.fromisoformat, default=None,
                   help="date de l'analyse, AAAA-MM-JJ (par défaut aujourd'hui)")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    from dotenv import load_dotenv

    load_dotenv(config.RACINE / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Clé ANTHROPIC_API_KEY absente (voir .env) : analyse impossible.")
        return 1
    if tarif(a.modele) is None:
        print(f"Modèle {a.modele} sans tarif dans config.PRIX : arrêt.")
        return 1
    if not a.dossier.is_dir():
        print(f"Dossier {a.dossier} introuvable.")
        return 1
    stockage = Stockage(a.base)
    try:
        if stockage.annonce(a.idweb) is None:
            print(f"Annonce {a.idweb} inconnue dans la base {a.base} : la collecter d'abord.")
            return 1
        pages = lire_dossier(a.dossier)
        nb_pages = len(pages)
        estime = estimer_cout(nb_pages, a.modele, a.methode)
        plafond = min(a.budget, config.MAX_COUT_DOSSIER_USD)
        print(f"{nb_pages} pages, méthode {a.methode}, coût estimé {estime:.4f} $ (budget {a.budget:.2f} $, plafond de l'analyse "
              f"{plafond:.2f} $).")
        if estime > a.budget:
            print("Estimation au-dessus du budget : arrêt.")
            return 1
        reference = a.date_reference or date.today()
        analyser = analyser_dossier_fixe if a.methode == "fixe" else analyser_dossier
        analyse = analyser(a.idweb, a.dossier, reference, _client(), stockage, modele=a.modele,
                           max_cout=plafond, pages=pages)
    finally:
        stockage.close()

    print(f"\nDécision : {analyse.decision} (modèle : {analyse.decision_agent or 'aucune'})")
    print(f"Analyse {analyse.analyse_id} : {analyse.nb_etapes} étapes, coût réel {analyse.cout_usd:.4f} $, "
          f"{analyse.duree_s:.1f} s{', partielle' if analyse.partiel else ''}.")
    for x in analyse.alertes:
        print(f"  ! {x}")
    if analyse.pieces_illisibles:
        print("Pages illisibles : " + ", ".join(analyse.pieces_illisibles))
    for e in analyse.exigences:
        verif = {True: "citation vérifiée", False: "citation NON retrouvée", None: "?"}[e.citation_verifiee]
        couv = {True: "couverte", False: "NON couverte", None: "à vérifier"}[e.couverte_par_profil]
        elim = f", éliminatoire {couv}" if e.eliminatoire or e.type == "eliminatoire" else ""
        print(f"  - [{e.type}] {e.texte} ({e.piece} p.{e.page}, {verif}{elim})")
    for r in analyse.raisons:
        print(f"  Raison du modèle : {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
