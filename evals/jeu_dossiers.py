"""Jeu d'évaluation de l'agent : les réponses de référence des 10 DCE réels (evals/dossiers.yaml).

`charger_jeu_dossiers` refuse de charger le jeu tant qu'une entrée n'a pas été validée par Michael
(valide_par_michael: true) : un corrigé non relu ne doit pas servir à noter l'agent."""

from pathlib import Path

import yaml

JEU_DOSSIERS = Path(__file__).resolve().parent / "dossiers.yaml"
DECISIONS = ("go", "no-go", "a_verifier")
CHAMPS = ("idweb", "date_reference", "decision_attendue", "eliminatoires", "dates", "pieces", "criteres",
          "controle_complet", "valide_par_michael")


class JeuNonValide(ValueError):
    """Le jeu contient au moins une entrée que Michael n'a pas validée."""


def lire_jeu_dossiers(chemin: Path = JEU_DOSSIERS) -> list[dict]:
    """Les entrées du jeu, validées ou non (pour les contrôles de forme)."""
    return yaml.safe_load(Path(chemin).read_text(encoding="utf-8"))["dossiers"]


def non_valides(dossiers: list[dict]) -> list[str]:
    return [d["idweb"] for d in dossiers if d.get("valide_par_michael") is not True]


def charger_jeu_dossiers(chemin: Path = JEU_DOSSIERS) -> list[dict]:
    """Les entrées du jeu ; JeuNonValide si l'une n'est pas validée par Michael."""
    dossiers = lire_jeu_dossiers(chemin)
    manquants = non_valides(dossiers)
    if manquants:
        raise JeuNonValide(f"{len(manquants)} dossier(s) non validé(s) par Michael : {', '.join(manquants)}. "
                           "Faire relire evals/relecture_michael.md d'abord.")
    return dossiers
