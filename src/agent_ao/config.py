"""Toutes les constantes du projet."""

from pathlib import Path

# Modèles Claude : seul endroit où ils sont écrits
MODELE_VEILLE = "claude-haiku-5-5"
MODELE_AGENT = "claude-sonnet-5-5"
MODELE_AGENT_COMPARE = "claude-haiku-5-5"
MODELE_MEMOIRE = "claude-sonnet-5-5"
MODELE_JUGE = "claude-opus-5-5"

# Prix en $ par million de jetons
PRIX = {
    "claude-opus-5-5": {"input": 4.0, "output": 20.0, "cache_read": 0.20},
    "claude-sonnet-5-5": {"input": 2.0, "output": 10.0, "cache_read": 0.10},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.005},
}
# Écriture en cache : tarif d'entrée × 1,25
FACTEUR_ECRITURE_CACHE = 1.25

# Veille : zone et natures d'annonces retenues
DEPARTEMENTS_ZONE = ("75", "77", "78", "91", "92", "93", "94", "95")
# Codes BOAMP relevés dans l'API (champ nature). Un RECTIFICATIF est rattaché à l'annonce d'origine.
NATURES = ("APPEL_OFFRE", "RECTIFICATIF")
DELAI_MIN_JOURS = 10  # date limite à au moins ce nombre de jours de la date de référence
SEUIL_NOTE = 40  # note minimale (0 à 100) pour qu'une annonce soit proposée (choisie sur evals/annonces.yaml)

MAX_TOKENS_VEILLE = 2000  # sortie de la note d'une annonce (raisons brèves)

# Plafonds d'une analyse (agent ou pipeline fixe), gardés après la mesure des 10 dossiers réels (30/11) : aucun
# dossier n'a atteint 40 étapes ; le pipeline fixe coûte 0,12 à 0,30 $, l'agent Sonnet a buté sur 0,50 $ (partiel)
MAX_ETAPES = 40
MAX_COUT_DOSSIER_USD = 0.50

# Démo publique : plafond des actions payantes lancées depuis l'interface
BUDGET_VEILLE_USD = 0.10  # une veille lancée depuis l'interface
JOURS_VEILLE = 30  # annonces des 30 derniers jours notées et montrées
PLAFOND_JOUR_USD = 2.0  # toutes actions payantes du jour (analyses, notes, mémoires), lues dans la base
COUT_MEMOIRE_ESTIME_USD = 0.20  # un brouillon de mémoire (Sonnet), haut de la fourchette constatée

# Méthode d'analyse d'un dossier par défaut : « fixe » (pipeline en deux appels, plus complet à la mesure des
# 10 dossiers réels, evals/resultats/synthese_dossiers.md) ; « agent » (agent autonome) reste pour comparer.
METHODE_DEFAUT = "fixe"

# Démo : dossier montré en premier (éclairage de la Cour de cassation : « go » attendu, relu en entier) ;
# les autres suivent par décision attendue (go, à vérifier, no-go), l'exemple inventé en dernier.
DEMO_PREMIER = "26-112240"

# Chemins
RACINE = Path(__file__).resolve().parents[2]
DATA = RACINE / "data"
PROFIL = DATA / "profil.yaml"
BASE = DATA / "agent_ao.sqlite"
INSTANTANE = DATA / "instantane_veille.json"

# Profil figé après le choix des 10 DCE du jeu d'évaluation (T12) : empreinte SHA-256 de data/profil.yaml.
# Le changer fausse les réponses de référence (evals/dossiers.yaml) : il faut alors les relire.
EMPREINTE_PROFIL = "93324deb3fb13187912d674b997956818de839ce109872ae23c5a83d4343aae0"
