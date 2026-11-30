"""Profil de l'entreprise inventée, lu dans data/profil.yaml."""

from pathlib import Path

import yaml
from pydantic import BaseModel

from agent_ao.config import PROFIL


class Reference(BaseModel):
    maitre_ouvrage: str
    objet: str
    montant: float
    annee: int
    description: str


class Profil(BaseModel):
    nom: str
    ville: str
    effectif: int
    chiffre_affaires: float
    metiers: list[str]
    mots_cles: list[str]
    descripteurs: list[str]
    departements: list[str]
    qualifications: list[str]
    assurances: list[str]
    montant_min: float
    montant_max: float
    references: list[Reference]


def charger_profil(chemin: Path = PROFIL) -> Profil:
    with open(chemin, encoding="utf-8") as f:
        return Profil(**yaml.safe_load(f))
