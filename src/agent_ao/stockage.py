"""Stockage SQLite des annonces, des notes, de la date de dernière collecte et des traces de l'agent."""

import hashlib
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from agent_ao.modeles import Analyse, Annonce, NoteAnnonce

Resultat = Literal["nouvelle", "mise_a_jour", "inchangee"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS annonces (
    idweb TEXT PRIMARY KEY,
    date_parution TEXT NOT NULL,
    contenu TEXT NOT NULL,
    source TEXT
);
CREATE INDEX IF NOT EXISTS annonces_date ON annonces(date_parution);
CREATE TABLE IF NOT EXISTS notes (
    idweb TEXT PRIMARY KEY,
    contenu TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rectificatifs (
    idweb TEXT PRIMARY KEY,
    cible TEXT NOT NULL,
    empreinte TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    cle TEXT PRIMARY KEY,
    valeur TEXT NOT NULL
);
-- Traces de l'agent (format décrit dans docs/traces.md)
CREATE TABLE IF NOT EXISTS analyses (
    analyse_id TEXT PRIMARY KEY,
    idweb TEXT NOT NULL,
    modele TEXT NOT NULL,
    debut TEXT NOT NULL,
    fin TEXT,
    nb_etapes INTEGER NOT NULL DEFAULT 0,
    cout_usd REAL NOT NULL DEFAULT 0,
    raison_arret TEXT,
    partiel INTEGER,
    decision TEXT,
    resultat_json TEXT
);
CREATE INDEX IF NOT EXISTS analyses_idweb ON analyses(idweb);
-- Dépenses hors analyses (notes de la veille, brouillons de mémoire) : pour le plafond du jour de la démo
CREATE TABLE IF NOT EXISTS depenses (
    horodatage TEXT NOT NULL,
    nature TEXT NOT NULL,
    cout_usd REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS etapes (
    analyse_id TEXT NOT NULL REFERENCES analyses(analyse_id),
    n INTEGER NOT NULL,
    horodatage TEXT NOT NULL,
    outil TEXT,
    entree_json TEXT,
    sortie_resume TEXT,
    jetons_entree INTEGER NOT NULL DEFAULT 0,
    jetons_sortie INTEGER NOT NULL DEFAULT 0,
    jetons_cache_lus INTEGER NOT NULL DEFAULT 0,
    cout_usd REAL NOT NULL DEFAULT 0,
    duree_s REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (analyse_id, n)
);
"""

MAX_SORTIE_RESUME = 500


class Stockage:
    def __init__(self, chemin):
        chemin = Path(chemin)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.bd = sqlite3.connect(chemin)
        self.bd.executescript(SCHEMA)
        if "source" not in [c[1] for c in self.bd.execute("PRAGMA table_info(annonces)")]:
            self.bd.execute("ALTER TABLE annonces ADD COLUMN source TEXT")
        if "resultat_json" not in [c[1] for c in self.bd.execute("PRAGMA table_info(analyses)")]:
            self.bd.execute("ALTER TABLE analyses ADD COLUMN resultat_json TEXT")
        self.bd.commit()

    def close(self) -> None:
        self.bd.close()

    # ------------------------------------------------------------ annonces
    def annonce(self, idweb: str) -> Annonce | None:
        ligne = self.bd.execute("SELECT contenu FROM annonces WHERE idweb = ?", (idweb,)).fetchone()
        return Annonce.model_validate_json(ligne[0]) if ligne else None

    def annonces_depuis(self, d: date) -> list[Annonce]:
        lignes = self.bd.execute(
            "SELECT contenu FROM annonces WHERE date_parution >= ? ORDER BY date_parution, idweb",
            (d.isoformat(),)).fetchall()
        return [Annonce.model_validate_json(x[0]) for x in lignes]

    @staticmethod
    def _empreinte(a: Annonce) -> str:
        return hashlib.sha256(a.model_dump_json().encode()).hexdigest()

    def _ecrire(self, a: Annonce, source: str | None = None) -> None:
        """`source` : empreinte de l'annonce telle que publiée (sans rectificatif), gardée si absente."""
        self.bd.execute(
            "INSERT INTO annonces (idweb, date_parution, contenu, source) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(idweb) DO UPDATE SET date_parution = excluded.date_parution, "
            "contenu = excluded.contenu, source = COALESCE(excluded.source, annonces.source)",
            (a.idweb, a.date_parution.isoformat(), a.model_dump_json(), source))

    def _cible(self, a: Annonce) -> str | None:
        """Annonce déjà connue que cet avis corrige (en suivant les rectificatifs en chaîne)."""
        for liee in a.annonces_liees:
            if liee == a.idweb:
                continue
            if self.annonce(liee) is not None:
                return liee
            ligne = self.bd.execute("SELECT cible FROM rectificatifs WHERE idweb = ?", (liee,)).fetchone()
            if ligne and self.annonce(ligne[0]) is not None:
                return ligne[0]
        return None

    def enregistrer_annonce(self, a: Annonce) -> Resultat:
        """Ajoute l'annonce. Un avis lié à une annonce connue (rectificatif) met celle-ci à jour."""
        cible = self._cible(a)
        if cible is not None:
            resultat = self._appliquer_rectificatif(a, cible)
        else:
            resultat = self._enregistrer_simple(a)
        self.bd.commit()
        return resultat

    def _enregistrer_simple(self, a: Annonce) -> Resultat:
        existante = self.annonce(a.idweb)
        empreinte = self._empreinte(a)
        if existante is None:
            self._ecrire(a, empreinte)
            return "nouvelle"
        ligne = self.bd.execute("SELECT source FROM annonces WHERE idweb = ?", (a.idweb,)).fetchone()
        # Même annonce que lors de la collecte précédente : on garde les valeurs rectifiées
        if existante == a or (ligne and ligne[0] == empreinte):
            return "inchangee"
        self._ecrire(a, empreinte)
        self.bd.execute("DELETE FROM notes WHERE idweb = ?", (a.idweb,))
        return "mise_a_jour"

    def _appliquer_rectificatif(self, rectif: Annonce, cible: str) -> Resultat:
        empreinte = hashlib.sha256(rectif.model_dump_json().encode()).hexdigest()
        deja = self.bd.execute("SELECT empreinte FROM rectificatifs WHERE idweb = ?", (rectif.idweb,)).fetchone()
        if deja and deja[0] == empreinte:
            return "inchangee"
        origine = self.annonce(cible)
        miseajour = {}
        if rectif.date_limite is not None:
            miseajour["date_limite"] = rectif.date_limite
        if rectif.lots:
            miseajour["lots"] = rectif.lots
        self._ecrire(origine.model_copy(update=miseajour))
        self.bd.execute("DELETE FROM notes WHERE idweb = ?", (cible,))
        self.bd.execute(
            "INSERT INTO rectificatifs (idweb, cible, empreinte) VALUES (?, ?, ?) "
            "ON CONFLICT(idweb) DO UPDATE SET cible = excluded.cible, empreinte = excluded.empreinte",
            (rectif.idweb, cible, empreinte))
        return "mise_a_jour"

    # --------------------------------------------------------------- notes
    def enregistrer_note(self, n: NoteAnnonce) -> None:
        self.bd.execute(
            "INSERT INTO notes (idweb, contenu) VALUES (?, ?) "
            "ON CONFLICT(idweb) DO UPDATE SET contenu = excluded.contenu",
            (n.idweb, n.model_dump_json()))
        self.bd.commit()

    def note(self, idweb: str) -> NoteAnnonce | None:
        ligne = self.bd.execute("SELECT contenu FROM notes WHERE idweb = ?", (idweb,)).fetchone()
        return NoteAnnonce.model_validate_json(ligne[0]) if ligne else None

    def effacer_note(self, idweb: str) -> None:
        self.bd.execute("DELETE FROM notes WHERE idweb = ?", (idweb,))
        self.bd.commit()

    # ------------------------------------------------------------ collecte
    def derniere_collecte(self) -> date | None:
        ligne = self.bd.execute("SELECT valeur FROM meta WHERE cle = 'derniere_collecte'").fetchone()
        return date.fromisoformat(ligne[0]) if ligne else None

    def noter_collecte(self, d: date) -> None:
        self.bd.execute(
            "INSERT INTO meta (cle, valeur) VALUES ('derniere_collecte', ?) "
            "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur", (d.isoformat(),))
        self.bd.commit()

    # -------------------------------------------------------------- traces
    def debuter_analyse(self, analyse_id: str, idweb: str, modele: str, debut: str) -> None:
        self.bd.execute("INSERT INTO analyses (analyse_id, idweb, modele, debut) VALUES (?, ?, ?, ?)",
                        (analyse_id, idweb, modele, debut))
        self.bd.commit()

    def ajouter_etape(self, analyse_id: str, n: int, horodatage: str, outil: str | None,
                      entree_json: str | None, sortie: str | None, jetons_entree: int, jetons_sortie: int,
                      jetons_cache_lus: int, cout_usd: float, duree_s: float) -> None:
        """`sortie` est coupée à 500 caractères."""
        resume = None if sortie is None else sortie[:MAX_SORTIE_RESUME]
        self.bd.execute(
            "INSERT INTO etapes (analyse_id, n, horodatage, outil, entree_json, sortie_resume, jetons_entree, "
            "jetons_sortie, jetons_cache_lus, cout_usd, duree_s) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (analyse_id, n, horodatage, outil, entree_json, resume, jetons_entree, jetons_sortie,
             jetons_cache_lus, cout_usd, duree_s))
        self.bd.commit()

    def finir_analyse(self, analyse_id: str, fin: str, nb_etapes: int, cout_usd: float, raison_arret: str,
                      partiel: bool, decision: str | None) -> None:
        self.bd.execute(
            "UPDATE analyses SET fin = ?, nb_etapes = ?, cout_usd = ?, raison_arret = ?, partiel = ?, "
            "decision = ? WHERE analyse_id = ?",
            (fin, nb_etapes, cout_usd, raison_arret, int(partiel), decision, analyse_id))
        self.bd.commit()

    def enregistrer_resultat(self, analyse_id: str, analyse: Analyse) -> None:
        """Garde l'analyse finale (après les contrôles du code), en JSON, sur la ligne de ses traces."""
        self.bd.execute("UPDATE analyses SET resultat_json = ? WHERE analyse_id = ?",
                        (analyse.model_dump_json(), analyse_id))
        self.bd.commit()

    def resultat_analyse(self, analyse_id: str) -> Analyse | None:
        ligne = self.bd.execute("SELECT resultat_json FROM analyses WHERE analyse_id = ?", (analyse_id,)).fetchone()
        return Analyse.model_validate_json(ligne[0]) if ligne and ligne[0] else None

    # ------------------------------------------------------------ dépenses
    def noter_depense(self, nature: str, cout_usd: float, horodatage: str | None = None) -> None:
        """Une dépense hors analyse (« note », « memoire »), horodatée en UTC comme les analyses."""
        self.bd.execute("INSERT INTO depenses (horodatage, nature, cout_usd) VALUES (?, ?, ?)",
                        (horodatage or datetime.now(timezone.utc).isoformat(), nature, float(cout_usd)))
        self.bd.commit()

    def depense_du_jour(self, jour: date) -> float:
        """Tout ce qui a été dépensé ce jour-là (UTC) : analyses (traces) et autres dépenses notées."""
        j = jour.isoformat()
        analyses = self.bd.execute("SELECT COALESCE(SUM(cout_usd), 0) FROM analyses WHERE substr(debut, 1, 10) = ?",
                                   (j,)).fetchone()[0]
        autres = self.bd.execute("SELECT COALESCE(SUM(cout_usd), 0) FROM depenses WHERE substr(horodatage, 1, 10) = ?",
                                 (j,)).fetchone()[0]
        return float(analyses) + float(autres)
