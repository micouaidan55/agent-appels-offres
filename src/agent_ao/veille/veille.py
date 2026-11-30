"""Veille du jour : collecte, filtre du code, note de Haiku, instantané JSON."""

import json
import logging
from datetime import date, timedelta
from pathlib import Path

from agent_ao.config import INSTANTANE
from agent_ao.modeles import Annonce, NoteAnnonce
from agent_ao.profil import Profil
from agent_ao.stockage import Stockage
from agent_ao.veille.boamp import BoampIndisponible
from agent_ao.veille.collecte import collecter as collecter_avis
from agent_ao.veille.filtre import filtrer
from agent_ao.veille.notation import RAISON_IMPOSSIBLE, noter

journal = logging.getLogger(__name__)

# Coût d'une note, estimé avant l'appel : moyenne mesurée sur 122 notes (Haiku, 30/11) 0,00039 $, arrondie au-dessus
# (l'estimation de départ, 1 500 jetons en entrée et 300 en sortie, soit 0,0003 $, était trop basse d'environ 30 %)
COUT_NOTE_ESTIME_USD = 0.0004


def annonces_a_noter(stockage: Stockage, profil: Profil, date_reference: date, jours: int = 30) -> list[Annonce]:
    """Annonces des `jours` derniers jours qui passent le filtre et n'ont pas encore de note."""
    return [a for a in stockage.annonces_depuis(date_reference - timedelta(days=jours))
            if filtrer(a, profil, date_reference)[0] and stockage.note(a.idweb) is None]


def lancer_veille(stockage: Stockage, profil: Profil, date_reference: date, client,
                  collecter: bool = True, jours: int = 30,
                  budget_usd: float | None = None,
                  bilan: dict | None = None) -> list[tuple[Annonce, NoteAnnonce]]:
    """Rend les annonces gardées avec leur note, de la meilleure à la moins bonne.
    `budget_usd` : on cesse de noter quand les notes de cet appel l'ont atteint.
    `bilan` (dict) reçoit `depense` (échecs compris), `notees` et `echecs` de ce passage.
    Une « note impossible » n'est pas enregistrée : le prochain passage la retente."""
    if collecter:
        try:
            collecter_avis(stockage, date_reference)
        except BoampIndisponible as e:
            journal.warning("BOAMP indisponible (%s) : la veille garde les annonces déjà connues.", e)
    depense, notees, echecs = 0.0, 0, 0
    for a in annonces_a_noter(stockage, profil, date_reference, jours):
        if budget_usd is not None and depense >= budget_usd:
            journal.warning("Budget de %.2f $ atteint : les annonces restantes ne sont pas notées.", budget_usd)
            break
        n = noter(a, profil, date_reference, client)
        depense += n.cout_usd
        stockage.noter_depense("note", n.cout_usd)  # échecs compris : pour le plafond du jour de la démo
        if n.raisons == [RAISON_IMPOSSIBLE]:
            echecs += 1
            journal.warning("Annonce %s : note impossible, non enregistrée (sera retentée).", a.idweb)
            continue
        notees += 1
        stockage.enregistrer_note(n)
    if bilan is not None:
        bilan.update(depense=depense, notees=notees, echecs=echecs)
    return _gardees_notees(stockage, profil, date_reference, jours)


def jours_distincts(stockage: Stockage, idwebs: list[str]) -> int:
    """Nombre de dates de parution différentes parmi les annonces notées dans ce passage."""
    annonces = (stockage.annonce(i) for i in idwebs if stockage.note(i) is not None)
    return len({a.date_parution for a in annonces if a is not None})


def _gardees_notees(stockage, profil, date_reference, jours):
    res = []
    for a in stockage.annonces_depuis(date_reference - timedelta(days=jours)):
        n = stockage.note(a.idweb)
        if n is not None and filtrer(a, profil, date_reference)[0]:
            res.append((a, n))
    return sorted(res, key=lambda x: -x[1].note)


def exporter_instantane(stockage: Stockage, chemin: Path = INSTANTANE, jours: int = 30,
                        *, date_reference: date) -> int:
    """Écrit en JSON les annonces notées des `jours` derniers jours (meilleure note d'abord)."""
    paires = [(a, stockage.note(a.idweb))
              for a in stockage.annonces_depuis(date_reference - timedelta(days=jours))]
    paires = sorted(((a, n) for a, n in paires if n is not None), key=lambda x: -x[1].note)
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = {"date_reference": date_reference.isoformat(),
               "annonces": [{"annonce": a.model_dump(mode="json"), "note": n.model_dump(mode="json")}
                            for a, n in paires]}
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(paires)


def _lire_instantane(chemin: Path) -> dict:
    """Format actuel {date_reference, annonces} ; l'ancien format (liste seule) n'a pas de date."""
    donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
    return {"date_reference": None, "annonces": donnees} if isinstance(donnees, list) else donnees


def charger_instantane(chemin: Path = INSTANTANE) -> list[tuple[Annonce, NoteAnnonce]]:
    return [(Annonce(**d["annonce"]), NoteAnnonce(**d["note"])) for d in _lire_instantane(chemin)["annonces"]]


def date_instantane(chemin: Path = INSTANTANE) -> date | None:
    """Date de référence de l'instantané (jour de la veille), None pour l'ancien format."""
    d = _lire_instantane(chemin).get("date_reference")
    return date.fromisoformat(d) if d else None
