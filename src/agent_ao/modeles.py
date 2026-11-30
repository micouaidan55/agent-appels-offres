"""Modèles de données partagés."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, computed_field


class Lot(BaseModel):
    numero: str | None
    intitule: str
    montant_estime: float | None


class Annonce(BaseModel):
    idweb: str
    objet: str
    acheteur: str
    departements: list[str]
    nature: str
    date_parution: date
    date_limite: datetime | None
    descripteurs: list[str]
    lots: list[Lot]
    lien_consultation: str | None
    montant_estime: float | None
    annonces_liees: list[str]


class NoteAnnonce(BaseModel):
    idweb: str
    note: int = Field(ge=0, le=100)
    lot_vise: str | None
    raisons: list[str]
    points_attention: list[str]
    cout_usd: float


ExigenceType = Literal["eliminatoire", "piece", "critere", "technique", "administratif"]


class Exigence(BaseModel):
    texte: str
    type: ExigenceType
    eliminatoire: bool
    piece: str
    page: int
    citation: str
    citation_verifiee: bool | None = None
    couverte_par_profil: bool | None = None


class DateCle(BaseModel):
    nature: Literal["remise", "visite", "questions", "autre"]
    date: datetime
    piece: str
    page: int
    citation: str
    citation_verifiee: bool | None = None  # rempli par les contrôles du code


Decision = Literal["go", "no-go", "a_verifier"]
NiveauAlerte = Literal["no-go", "a_verifier", "info"]


class Alerte(BaseModel):
    """Une alerte et son effet sur la décision, donné par `decider` : « no-go » l'impose, « a_verifier » oblige une
    personne à vérifier, « info » est à savoir sans changer la décision."""
    texte: str
    niveau: NiveauAlerte

    @computed_field
    @property
    def bloquante(self) -> bool:
        return self.niveau != "info"


class Analyse(BaseModel):
    idweb: str
    decision: Decision  # décision finale, celle des contrôles du code
    decision_agent: Decision | None  # ce que l'agent avait proposé ; None s'il n'a pas appelé terminer
    raisons: list[str]
    exigences: list[Exigence]
    dates: list[DateCle]
    criteres: list[str]
    pieces_illisibles: list[str]
    partiel: bool
    alertes: list[str]
    alertes_niveau: list[Alerte] = []  # les mêmes alertes, avec leur niveau (absent des analyses anciennes)
    nb_etapes: int
    cout_usd: float
    duree_s: float
    modele: str
    date_reference: date
    analyse_id: str | None = None  # ligne de la table analyses (traces)

    def niveau_alerte(self, texte: str) -> NiveauAlerte:
        """Niveau de l'alerte `texte` donné par `decider` ; « info » si l'analyse ne le porte pas."""
        return next((a.niveau for a in self.alertes_niveau if a.texte == texte), "info")

    def ajouter_alertes(self, textes: list[str], niveau: NiveauAlerte = "info", en_tete: bool = True) -> None:
        """Ajoute des alertes aux deux listes (textes et niveaux), en tête par défaut."""
        nouvelles = [Alerte(texte=t, niveau=niveau) for t in textes]
        if en_tete:
            self.alertes = list(textes) + self.alertes
            self.alertes_niveau = nouvelles + self.alertes_niveau
        else:
            self.alertes += list(textes)
            self.alertes_niveau += nouvelles
