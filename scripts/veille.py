"""Veille du jour : collecte, filtre, note de Haiku. Payant : affiche le coût estimé, s'arrête au-delà de --budget."""

import argparse
import logging
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.profil import charger_profil  # noqa: E402
from agent_ao.stockage import Stockage  # noqa: E402
from agent_ao.veille.veille import COUT_NOTE_ESTIME_USD, annonces_a_noter, jours_distincts, lancer_veille  # noqa: E402


def _entier_positif(v: str) -> int:
    n = int(v)
    if n < 1:
        raise argparse.ArgumentTypeError("doit être au moins 1")
    return n


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jours", type=_entier_positif, default=7, help="fenêtre des annonces à noter")
    p.add_argument("--budget", type=float, default=0.20, help="dépense maximale en dollars")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Clé ANTHROPIC_API_KEY absente (voir .env) : veille impossible.")
        return 1
    import anthropic

    aujourd_hui, profil = date.today(), charger_profil()
    stockage = Stockage(config.BASE)
    # Collecte d'abord (gratuite), puis estimation avant tout appel payant
    from agent_ao.veille.boamp import BoampIndisponible
    from agent_ao.veille.collecte import collecter

    try:
        collecter(stockage, aujourd_hui)
    except BoampIndisponible as e:
        print(f"BOAMP indisponible ({e}) : on garde les annonces déjà connues.")
    ids = [x.idweb for x in annonces_a_noter(stockage, profil, aujourd_hui, a.jours)]
    nb = len(ids)
    estime = nb * COUT_NOTE_ESTIME_USD
    print(f"{nb} annonces à noter, coût estimé {estime:.4f} $ (budget {a.budget:.2f} $).")
    if estime > a.budget:
        print("Estimation au-dessus du budget : arrêt.")
        return 1
    bilan: dict = {}
    res = lancer_veille(stockage, profil, aujourd_hui, anthropic.Anthropic(), collecter=False,
                        jours=a.jours, budget_usd=a.budget, bilan=bilan)
    nj = max(jours_distincts(stockage, ids), 1)
    reel = bilan["depense"]  # seulement ce passage, échecs compris
    for ann, n in res:
        print(f"{n.note:3d}  {ann.idweb}  {ann.objet[:80]}")
    print(f"Coût réel de ce passage : {reel:.4f} $ pour {nb} annonces, soit {reel / nj:.4f} $ par jour d'annonces couvert ({nj} jours de parution).")
    print(f"Notées : {bilan['notees']} ; échecs (non enregistrés, à retenter) : {bilan['echecs']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
