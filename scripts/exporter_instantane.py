"""Écrit data/instantane_veille.json : les annonces notées des 30 derniers jours."""

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.stockage import Stockage  # noqa: E402
from agent_ao.veille.veille import exporter_instantane  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jours", type=int, default=30)
    a = p.parse_args(argv)
    n = exporter_instantane(Stockage(config.BASE), config.INSTANTANE, a.jours, date_reference=date.today())
    print(f"{n} annonces notées écrites dans {config.INSTANTANE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
