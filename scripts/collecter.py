"""Collecte les avis du BOAMP depuis la dernière collecte (ou 30 jours la première fois)."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.stockage import Stockage  # noqa: E402
from agent_ao.veille.boamp import BoampIndisponible  # noqa: E402
from agent_ao.veille.collecte import _ordre, collecter  # noqa: E402,F401


def main() -> int:
    stockage = Stockage(config.BASE)
    try:
        compte = collecter(stockage, date.today())
    except BoampIndisponible as e:
        print(f"Collecte impossible : {e}")
        return 1
    print(f"Avis nouveaux : {compte['nouvelle']}")
    print(f"Avis mis à jour : {compte['mise_a_jour']}")
    print(f"Avis inchangés : {compte['inchangee']}")
    if compte["ignoree"]:
        print(f"Avis illisibles ignorés : {compte['ignoree']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
