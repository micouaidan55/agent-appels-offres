"""Lecture des mesures de la veille écrites par `evals/run_veille.py` dans `evals/resultats/`.

Chaque fichier `veille_AAAA-MM-JJ_<suffixe>.md` commence par « Jeu : N annonces, dont P pertinentes » puis un
tableau « | Mesure | Résultat | Objectif | ». Seuls ces chiffres sont repris par l'interface, jamais le texte
brut (qui contient des noms de fichiers et de commits).
"""

import re
from dataclasses import dataclass
from pathlib import Path

_JEU = re.compile(r"Jeu\s*:\s*(\d+)\s+annonces,\s*dont\s+(\d+)\s+pertinentes")
_LIGNE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$")
_NOMBRE = re.compile(r"(\d+(?:[.,]\d+)?)")


@dataclass
class Mesure:
    nom: str
    resultat: str
    objectif: str

    @property
    def atteint(self) -> bool | None:
        """Compare le résultat à l'objectif (« ≥ x » ou « ≤ x ») ; None si illisible."""
        r, o = _NOMBRE.search(self.resultat), _NOMBRE.search(self.objectif)
        if not r or not o:
            return None
        r, o = float(r.group(1).replace(",", ".")), float(o.group(1).replace(",", "."))
        if "≥" in self.objectif:
            return r >= o
        if "≤" in self.objectif:
            return r <= o
        return None


@dataclass
class Jeu:
    fichier: str
    nb_annonces: int
    nb_pertinentes: int
    mesures: dict[str, Mesure]


def lire(chemin: Path) -> Jeu | None:
    """Le jeu mesuré dans ce fichier ; None si le fichier manque ou n'a pas le format attendu."""
    try:
        texte = Path(chemin).read_text(encoding="utf-8")
    except OSError:
        return None
    jeu = _JEU.search(texte)
    mesures: dict[str, Mesure] = {}
    dans_tableau = False
    for ligne in texte.splitlines():
        m = _LIGNE.match(ligne.strip())
        if m and m.group(1) == "Mesure":
            dans_tableau = True
            continue
        if dans_tableau:
            if not m:
                break
            if not set(m.group(1)) <= {"-"}:
                mesures[m.group(1)] = Mesure(m.group(1), m.group(2).replace(".", ","), m.group(3).replace(".", ","))
    if not jeu or not mesures:
        return None
    return Jeu(Path(chemin).name, int(jeu.group(1)), int(jeu.group(2)), mesures)


def controle(dossier: Path) -> Jeu | None:
    """Mesure du jeu de contrôle la plus récente."""
    fichiers = sorted(Path(dossier).glob("veille_*_controle.md"))
    return lire(fichiers[-1]) if fichiers else None


def reglage(dossier: Path) -> list[Jeu]:
    """Mesures du jeu de réglage avec la configuration finale (consigne générale), les plus récentes."""
    fichiers = sorted(Path(dossier).glob("veille_*_general*.md"))
    if not fichiers:
        return []
    jour = fichiers[-1].name.split("_")[1]
    return [j for j in (lire(f) for f in fichiers if f.name.split("_")[1] == jour) if j]


# --- Mesure des dossiers (evals/run_dossiers.py : dossiers_<config>_<date>_final.json) ------------------------

CONFIGS_DOSSIERS = {  # ordre d'affichage : la configuration retenue d'abord
    "fixe_sonnet": "Pipeline fixe, Sonnet (par défaut)",
    "agent_sonnet": "Agent autonome, Sonnet",
    "agent_haiku": "Agent autonome, Haiku (moins cher)",
}


@dataclass
class ConfigDossiers:
    nom: str
    libelle: str
    agrege: dict
    mesures: list[dict] | None = None  # une ligne par dossier (décision, décision attendue…)


def dossiers(dossier: Path) -> list[ConfigDossiers]:
    """Mesure finale la plus récente de chaque configuration, dans l'ordre de CONFIGS_DOSSIERS."""
    import json

    res = []
    for nom, libelle in CONFIGS_DOSSIERS.items():
        fichiers = sorted(Path(dossier).glob(f"dossiers_{nom}_*_final.json"))
        if not fichiers:
            continue
        try:
            contenu = json.loads(fichiers[-1].read_text(encoding="utf-8"))
            agrege = contenu["agrege"]
        except (OSError, ValueError, KeyError):
            continue
        res.append(ConfigDossiers(nom, libelle, agrege, contenu.get("mesures")))
    return res


def paire(agrege: dict, cle: str) -> tuple[int, int] | None:
    v = agrege.get(cle)
    return (int(v[0]), int(v[1])) if isinstance(v, (list, tuple)) and len(v) == 2 else None


def pourcent(p: tuple[int, int] | None) -> str:
    return "–" if not p or not p[1] else f"{100 * p[0] / p[1]:.0f} % ({p[0]}/{p[1]})"


def sur(p: tuple[int, int] | None) -> str:
    return "–" if not p else f"{p[0]}/{p[1]}"


# ------------------------------------------------------------------ texte « Ce que montre la mesure »
DOSSIER_NO_GO_DISCUTABLE = "26-113172"  # no-go de référence pour une raison discutable (synthese_dossiers.md)
SEUIL_PRUDENT = 0.6  # part des décisions « à vérifier » à partir de laquelle on dit « presque tout »


def _part_a_verifier(configs: dict[str, ConfigDossiers]) -> float | None:
    total = a_verifier = 0
    for c in configs.values():
        for ligne in (c.agrege.get("matrice") or {}).values():
            total += sum(ligne.values())
            a_verifier += ligne.get("a_verifier", 0)
    return a_verifier / total if total else None


def _taux(c: ConfigDossiers, cle: str) -> float | None:
    p = paire(c.agrege, cle)
    return p[0] / p[1] if p and p[1] else None


def ce_que_montre(configs: dict[str, ConfigDossiers], methode_defaut: str) -> str:
    """Le texte sous le tableau des dossiers. Chaque phrase n'est écrite que si les chiffres la soutiennent : elle
    ne peut pas contredire le tableau si la mesure change."""
    fixe, agent = configs.get("fixe_sonnet"), configs.get("agent_sonnet")
    faux_go = sum(c.agrege.get("faux_go", 0) for c in configs.values())
    texte = "**Ce que montre la mesure.** " + (
        "Aucun faux « go », quelle que soit la méthode : le code n'a jamais dit « répondez » à un marché que "
        "l'entreprise ne peut pas viser." if faux_go == 0 else
        f"{faux_go} faux « go » au total : à corriger avant tout usage.")
    part = _part_a_verifier(configs)
    if part is not None and part >= SEUIL_PRUDENT:
        texte += (f" Mais le code est très prudent : {100 * part:.0f} % des décisions finales sont « à vérifier ».")
    if not (fixe and agent):
        return texte

    def p(c, k):
        return pourcent(paire(c.agrege, k)).split(" (")[0]

    df, da = sur(paire(fixe.agrege, "decision_correcte")), sur(paire(agent.agrege, "decision_correcte"))
    texte += f" La décision finale est juste {df} avec le pipeline fixe et {da} avec l'agent"
    justes = {nom: {m["idweb"]: m.get("decision_correcte") for m in (c.mesures or [])}
              for nom, c in (("fixe", fixe), ("agent", agent))}
    ecarts = sorted(i for i in justes["fixe"] if i in justes["agent"] and justes["fixe"][i] != justes["agent"][i])
    if ecarts == [DOSSIER_NO_GO_DISCUTABLE]:
        texte += (f" : cet écart vient **seulement** du dossier {DOSSIER_NO_GO_DISCUTABLE}, où le pipeline fixe "
                  "dit « no-go » comme la référence, mais pour une raison discutable (une qualification amiante qui "
                  "concerne un autre lot). Il ne faut donc pas en tirer de conclusion.")
    elif ecarts:
        texte += f" (dossiers où elles diffèrent : {', '.join(ecarts)})."
    else:
        texte += "."
    cles = ("eliminatoires_trouvees", "dates_exactes", "pieces_trouvees")
    lecture = (f"{p(fixe, cles[0])} des conditions éliminatoires contre {p(agent, cles[0])}, {p(fixe, cles[1])} "
               f"des dates contre {p(agent, cles[1])}, {p(fixe, cles[2])} des pièces contre {p(agent, cles[2])}")
    taux = [(_taux(fixe, k), _taux(agent, k)) for k in cles]
    if all(f is not None and a is not None and f > a for f, a in taux):
        texte += f" **C'est sur la lecture du dossier que le pipeline fixe gagne nettement** : {lecture}."
        if methode_defaut == "fixe":
            cf, ca = fixe.agrege.get("cout_moyen"), agent.agrege.get("cout_moyen")
            cout = (", pour un coût un peu plus élevé" if cf is not None and ca is not None and cf > ca else "")
            texte += f" C'est pourquoi il est la méthode par défaut{cout}."
    else:
        texte += f" Lecture du dossier, pipeline fixe contre agent : {lecture}."
    texte += (" Ce qui sert vraiment aujourd'hui : la liste des conditions et des dates, chacune avec sa citation "
              "vérifiée, qu'une personne relit en quelques minutes.")
    return texte
