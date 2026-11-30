"""Mesures de la veille : rappel, précision, lot correct et coût par jour, sur le jeu evals/annonces.yaml.

Une annonce est « retenue » si elle passe le filtre du code et que sa note est au moins `seuil_note`.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

from agent_ao.texte import mots

# Pièges du jeu (spec §9), plus deux relevés dans les vraies annonces
PIEGES = (
    "multi_lots",               # plusieurs lots, dont un seul en électricité
    "marche_global",            # électricité comprise dans un marché d'entreprise générale
    "eclairage_public",         # entretien ou travaux d'éclairage public (dans le métier)
    "fourniture_materiel",      # achat de matériel électrique, sans travaux
    "hors_zone",                # travaux hors Île-de-France
    "delai_trop_court",         # date limite à moins de 10 jours
    "montant_hors_fourchette",  # au-dessus de 1,5 M€
    "faux_ami",                 # un mot du métier, mais un autre métier (ascenseur, énergie, gardiennage…)
)


@dataclass
class ResultatVeille:
    """Ce que la veille a fait d'une annonce du jeu. `note` vaut None si le filtre l'a écartée."""
    idweb: str
    garde: bool
    note: int | None
    lot_vise: str | None
    cout_usd: float
    date_parution: date | None = None


def numero_lot(texte: str | None) -> int | None:
    """Numéro de lot écrit dans un texte : un nombre seul (« 03 »), sinon le premier nombre après « lot »
    (« Lot n°3 », « Lot 3 (2026-001) »). Les autres nombres du texte ne comptent pas."""
    m = mots(texte or "")
    if len(m) == 1 and m[0].isdigit():
        return int(m[0])
    for i, w in enumerate(m):
        if w == "lot":
            suite = [x for x in m[i + 1:i + 3] if x not in ("n", "no", "numero")]
            if suite and suite[0].isdigit():
                return int(suite[0])
    return None


def _formes(texte: str) -> list[list[str]]:
    """Le texte en mots, avec et sans un « lot » en tête (« lot 2026-36-05 » vaut « 2026-36-05 »)."""
    m = mots(texte)
    return [m, m[1:]] if m[:1] == ["lot"] and len(m) > 1 else [m]


def _designe(texte: str, lots: list) -> set[int]:
    """Positions (0, 1…) des lots de l'annonce que `texte` désigne : par son numéro BOAMP ou son intitulé
    exacts, ou par son numéro de lot. Si aucun lot n'a de numéro, un nombre seul désigne la position."""
    formes = _formes(texte)
    # La consigne écrit « lot ? (3e de la liste) : intitulé » : on accepte aussi la partie après « : »
    apres = mots(texte.rsplit(":", 1)[1]) if ":" in texte else None
    res = {i for i, lot in enumerate(lots)
           if any(f in (mots(lot.numero or ""), mots(lot.intitule)) for f in formes)
           or (apres and apres == mots(lot.intitule))}
    place = re.search(r"(\d+)\s*e de la liste", texte)
    if place and 1 <= int(place.group(1)) <= len(lots):
        res.add(int(place.group(1)) - 1)
    n = numero_lot(texte)
    if n is not None:
        nums = [numero_lot(lot.numero) if numero_lot(lot.numero) is not None else numero_lot(lot.intitule)
                for lot in lots]
        if any(x is not None for x in nums):
            res |= {i for i, x in enumerate(nums) if x == n}
        elif 1 <= n <= len(lots):
            res.add(n - 1)
    return res


def lot_correspond(attendu: str, vise: str | None, lots: list | None = None) -> bool:
    """Le lot visé est-il le lot attendu ? `attendu` peut proposer plusieurs réponses séparées par « | ».
    Avec les `lots` de l'annonce, on compare les lots désignés (« 5 », « Lot 5 » et « 2026-36-05 » peuvent
    désigner le même). Sans eux : même texte (sans accents ni ponctuation) ou même numéro de lot."""
    if not vise or not vise.strip():
        return False
    cible = _designe(vise, lots) if lots else set()
    for alt in (a.strip() for a in attendu.split("|")):
        if any(a == v for a in _formes(alt) for v in _formes(vise)):
            return True
        voulu = _designe(alt, lots) if lots else set()
        if voulu and cible:
            if voulu & cible:
                return True
            continue
        na, nv = numero_lot(alt), numero_lot(vise)
        if not lots and na is not None and na == nv:
            return True
    return False


def _part(num: int, den: int) -> float | None:
    return num / den if den else None


def mesurer_veille(resultats: list[ResultatVeille], attendus: list[dict], seuil_note: int,
                   *, gardees_par_jour: float | None = None, lots: dict | None = None) -> dict:
    """`attendus` : entrées du jeu (idweb, pertinente, lot_attendu).
    `cout_par_jour` : coût moyen d'une note × `gardees_par_jour` (annonces gardées par le filtre un jour
    ordinaire) ; `lots` : lots de chaque annonce (idweb -> liste de Lot), pour reconnaître un même lot
    écrit de deux façons. Sans `gardees_par_jour` : coût total divisé par le nombre de jours de parution
    des annonces notées."""
    par_id = {r.idweb: r for r in resultats}
    absentes = [a["idweb"] for a in attendus if a["idweb"] not in par_id]
    if absentes:
        raise ValueError(f"Pas de résultat pour : {', '.join(absentes)}")

    def retenue(r: ResultatVeille) -> bool:
        return r.garde and r.note is not None and r.note >= seuil_note

    pertinentes = [a for a in attendus if a["pertinente"]]
    retenues = [a for a in attendus if retenue(par_id[a["idweb"]])]
    vrais = [a for a in pertinentes if retenue(par_id[a["idweb"]])]
    avec_lot = [a for a in vrais if a.get("lot_attendu")]
    lots_faux = [a["idweb"] for a in avec_lot
                 if not lot_correspond(a["lot_attendu"], par_id[a["idweb"]].lot_vise, (lots or {}).get(a["idweb"]))]

    notees = [par_id[a["idweb"]] for a in attendus if par_id[a["idweb"]].note is not None]
    cout = sum(r.cout_usd for r in notees)
    if gardees_par_jour is not None:
        cout_par_jour = (cout / len(notees) * gardees_par_jour) if notees else 0.0
    else:
        jours = len({r.date_parution for r in notees if r.date_parution is not None})
        cout_par_jour = cout / jours if jours else 0.0

    return {
        "rappel": _part(len(vrais), len(pertinentes)),
        "precision": _part(len(vrais), len(retenues)),
        "lot_correct": _part(len(avec_lot) - len(lots_faux), len(avec_lot)),
        "cout_par_jour": cout_par_jour,
        "cout_total": cout,
        "nb_pertinentes": len(pertinentes),
        "nb_retenues": len(retenues),
        "nb_notees": len(notees),
        "manquees": [a["idweb"] for a in pertinentes if not retenue(par_id[a["idweb"]])],
        "ecartees_par_filtre": [a["idweb"] for a in pertinentes if not par_id[a["idweb"]].garde],
        "faux_positifs": [a["idweb"] for a in retenues if not a["pertinente"]],
        "lots_faux": lots_faux,
    }


# ------------------------------------------------------------------ dossiers (agent)
# Mesures d'une analyse de DCE contre sa réponse de référence (evals/dossiers.yaml).
#
# Une éliminatoire (ou une pièce) attendue est trouvée si une exigence de l'agent est dans la même pièce
# (nom comparé sans casse ni accents), à la page dite ± 1, et contient au moins la moitié des mots pleins
# de l'attendu (son texte ou sa citation, le meilleur des deux), cherchés dans le texte et la citation de
# l'agent. Strict : l'exigence doit être marquée éliminatoire (pour les éliminatoires) ou de type « piece »
# (pour les pièces, R4). « vues » compte aussi les éliminatoires notées sous un autre type.
# Une date attendue est exacte si l'agent a noté une date de même nature le même jour ; pour la remise,
# à la même heure aussi.

DECISIONS_DOSSIER = ("go", "no-go", "a_verifier")
SEUIL_MOTS_COMMUNS = 0.5
MOTS_VIDES = {"le", "la", "les", "un", "une", "de", "du", "des", "d", "l", "et", "ou", "a", "au", "aux",
              "en", "pour", "par", "sur", "dans", "avec", "est", "sont", "ce", "cette", "ces", "qui", "que",
              "ne", "pa", "son", "sa", "se", "leur", "il", "elle", "y", "doit", "devra", "etre"}


def _mots_pleins(texte: str) -> set[str]:
    return {m for m in mots(texte or "") if m not in MOTS_VIDES and not (len(m) == 1 and m.isalpha())}


def part_mots_communs(attendu: str, trouve: str) -> float:
    """Part des mots pleins de `attendu` présents dans `trouve` (0 si `attendu` n'en a pas)."""
    a = _mots_pleins(attendu)
    return len(a & _mots_pleins(trouve)) / len(a) if a else 0.0


def _meme_piece(a: str, b: str) -> bool:
    return mots(a) == mots(b)


def _correspond(voulu: dict, textes: list[str], e) -> bool:
    if not _meme_piece(voulu["piece"], e.piece) or abs(int(voulu["page"]) - e.page) > 1:
        return False
    trouve = f"{e.texte} {e.citation}"
    return max(part_mots_communs(t, trouve) for t in textes) >= SEUIL_MOTS_COMMUNS


def _date_exacte(voulue: dict, d) -> bool:
    if d.nature != voulue["nature"]:
        return False
    texte = str(voulue["date"])
    quand = datetime.fromisoformat(texte)
    if d.date.date() != quand.date():
        return False
    return not (voulue["nature"] == "remise" and "T" in texte and d.date.hour != quand.hour)


def _compte(n: int, sur: int) -> list[int]:
    return [n, sur]


def appariement_maximal(liens: list[list[int]]) -> dict[int, int]:
    """Appariement un à un de taille maximale (chemins augmentants) : liens[i] = candidats possibles de
    l'attendu i. Rend {attendu: candidat}. Une exigence de l'agent ne valide qu'un seul attendu."""
    pris: dict[int, int] = {}  # candidat -> attendu

    def placer(i: int, vus: set[int]) -> bool:
        for j in liens[i]:
            if j in vus:
                continue
            vus.add(j)
            if j not in pris or placer(pris[j], vus):
                pris[j] = i
                return True
        return False

    for i in range(len(liens)):
        placer(i, set())
    return {i: j for j, i in pris.items()}


def mesurer_dossier(analyse, attendu: dict) -> dict:
    """Mesures d'une `Analyse` (finale, après les contrôles du code) contre une entrée de evals/dossiers.yaml.
    Les comptes sont des paires [trouvés, attendus] pour pouvoir les sommer sur le jeu."""
    elims = [e for e in analyse.exigences if e.eliminatoire or e.type == "eliminatoire"]
    pieces = [e for e in analyse.exigences if e.type == "piece"]

    def trouves(voulus, candidats, cles):
        """Attendus sans exigence appariée, l'appariement étant un à un et maximal."""
        liens = [[j for j, e in enumerate(candidats) if _correspond(v, [v[c] for c in cles if v.get(c)], e)]
                 for v in voulus]
        return [voulus[i] for i in sorted(set(range(len(voulus))) - set(appariement_maximal(liens)))]

    elim_manquees = trouves(attendu["eliminatoires"], elims, ("texte", "citation"))
    elim_non_vues = trouves(attendu["eliminatoires"], analyse.exigences, ("texte", "citation"))
    pieces_manquees = trouves(attendu["pieces"], pieces, ("texte",))
    dates_manquees = [v for v in attendu["dates"] if not any(_date_exacte(v, d) for d in analyse.dates)]
    remises = [v for v in attendu["dates"] if v["nature"] == "remise"]
    citations = [x.citation_verifiee for x in [*analyse.exigences, *analyse.dates]]
    voulu = attendu["decision_attendue"]
    n_elim, n_pieces = len(attendu["eliminatoires"]), len(attendu["pieces"])
    return {
        "idweb": attendu["idweb"],
        "controle_complet": bool(attendu.get("controle_complet")),
        "eliminatoires_trouvees": _compte(n_elim - len(elim_manquees), n_elim),
        "eliminatoires_vues": _compte(n_elim - len(elim_non_vues), n_elim),
        "dates_exactes": _compte(len(attendu["dates"]) - len(dates_manquees), len(attendu["dates"])),
        # None si la référence n'a pas de date de remise : hors du dénominateur
        "remise_exacte": all(v not in dates_manquees for v in remises) if remises else None,
        "pieces_trouvees": _compte(n_pieces - len(pieces_manquees), n_pieces),
        "citations_verifiees": _compte(sum(c is True for c in citations), len(citations)),
        "decision": analyse.decision,
        "decision_agent": analyse.decision_agent,
        "decision_attendue": voulu,
        "decision_correcte": analyse.decision == voulu,
        "decision_agent_correcte": None if analyse.decision_agent is None else analyse.decision_agent == voulu,
        "faux_go": analyse.decision == "go" and voulu != "go",
        "cout_usd": analyse.cout_usd,
        "duree_s": analyse.duree_s,
        "nb_etapes": analyse.nb_etapes,
        "partiel": analyse.partiel,
        "eliminatoires_manquees": [v["texte"] for v in elim_manquees],
        "dates_manquees": [f"{v['nature']} {v['date']}" for v in dates_manquees],
    }


def _somme(mesures: list[dict], cle: str) -> list[int]:
    return [sum(m[cle][0] for m in mesures), sum(m[cle][1] for m in mesures)]


def _matrice(mesures: list[dict], cle: str) -> dict:
    colonnes = (*DECISIONS_DOSSIER, "aucune")
    mat = {v: {c: 0 for c in colonnes} for v in DECISIONS_DOSSIER}
    for m in mesures:
        mat[m["decision_attendue"]][m[cle] or "aucune"] += 1
    return mat


def agreger_dossiers(mesures: list[dict]) -> dict:
    """Totaux sur le jeu : paires [trouvés, attendus], faux go, matrices attendu × décision (finale et de
    l'agent), coûts ; « complets » : pièces et citations des seuls dossiers relus en entier."""
    complets = [m for m in mesures if m["controle_complet"]]
    cout = sum(m["cout_usd"] for m in mesures)
    return {
        "nb": len(mesures),
        **{c: _somme(mesures, c) for c in ("eliminatoires_trouvees", "eliminatoires_vues", "dates_exactes",
                                           "pieces_trouvees", "citations_verifiees")},
        "remise_exacte": [sum(m["remise_exacte"] is True for m in mesures),
                          sum(m["remise_exacte"] is not None for m in mesures)],
        "decision_correcte": [sum(m["decision_correcte"] for m in mesures), len(mesures)],
        "decision_agent_correcte": [sum(m["decision_agent_correcte"] is True for m in mesures), len(mesures)],
        "faux_go": sum(m["faux_go"] for m in mesures),
        "faux_go_agent": sum(m["decision_agent"] == "go" and m["decision_attendue"] != "go" for m in mesures),
        "matrice": _matrice(mesures, "decision"),
        "matrice_agent": _matrice(mesures, "decision_agent"),
        "cout_total": cout,
        "cout_moyen": cout / len(mesures) if mesures else 0.0,
        "cout_max": max((m["cout_usd"] for m in mesures), default=0.0),
        "duree_moyenne": sum(m["duree_s"] for m in mesures) / len(mesures) if mesures else 0.0,
        "partiels": [m["idweb"] for m in mesures if m["partiel"]],
        "complets": {"nb": len(complets), "pieces_trouvees": _somme(complets, "pieces_trouvees"),
                     "citations_verifiees": _somme(complets, "citations_verifiees")},
    }
