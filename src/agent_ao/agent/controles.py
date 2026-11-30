"""Contrôles du code après l'agent : citations, couverture par le profil, décision finale.

C'est le code qui décide. L'agent propose une décision ; elle n'est gardée que si les contrôles ne trouvent
rien à redire, et une décision « go » n'est jamais donnée si l'agent ne l'a pas proposée. Chaque écart est
expliqué dans les alertes de l'analyse.
"""

import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

from agent_ao.agent.boucle import analyser
from agent_ao.agent.outils import Carnet
from agent_ao.config import DELAI_MIN_JOURS, MAX_COUT_DOSSIER_USD, MODELE_AGENT
from agent_ao.dossier.index import IndexDossier
from agent_ao.dossier.lecture import Page, lire_dossier
from agent_ao.modeles import Alerte, Analyse, DateCle, Decision, Exigence
from agent_ao.profil import Profil, charger_profil
from agent_ao.stockage import Stockage

MIN_CITATION = 10  # caractères (lettres et chiffres) au moins : une citation plus courte prouve trop peu
MAX_MORCEAUX = 3  # morceaux d'une citation coupée par des points de suspension
MAX_ECART = 120  # caractères (lettres et chiffres) sautés au plus entre deux morceaux
MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
        "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}
RAISONS_COMPLETES = {"termine"}

# Organismes de qualification ou de certification reconnus par nom (forme normalisée)
QUALIFICATIONS_CONNUES = ("qualifelec", "qualibat", "qualit enr", "qualipv", "qualipac", "qualibois", "qualisol",
                          "rge", "mase", "opqibi", "certibat", "iso 9001", "iso 14001", "iso 45001", "apsad", "cnpp")
CODES_QUALIFELEC = {"cfa", "cfo", "irve", "ecl", "ep", "ssi"}  # domaines écrits en lettres seules
FENETRE_CODES = 3  # mots lus après le nom de la qualification pour y trouver un domaine ou un niveau


# ------------------------------------------------------------------ normalisation

def _sans_accents(texte: str) -> str:
    texte = texte.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("Æ", "ae")
    decompose = unicodedata.normalize("NFKD", texte.casefold())
    return "".join(c for c in decompose if not unicodedata.combining(c))


def _compact(texte: str) -> str:
    """Lettres et chiffres seuls : sans casse, accents, espaces ni ponctuation. Les césures de fin de ligne
    (« électri-\\ncité ») et les tirets conditionnels disparaissent avec le reste."""
    return re.sub(r"[^a-z0-9]+", "", _sans_accents(texte.replace("\u00ad", "")))


def _phrase(texte: str) -> str:
    """Minuscules sans accents, ponctuation remplacée par des espaces, espaces réduits."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", _sans_accents(texte)).split())


# ------------------------------------------------------------------ citations

def _nom_piece(nom: str, pieces: set[str]) -> str | None:
    if nom in pieces:
        return nom
    voulu = _compact(Path(nom.strip()).stem if "." in nom else nom)
    return next((p for p in sorted(pieces) if _compact(p) == voulu), None)


def _morceaux(citation: str) -> list[str]:
    """La citation découpée aux points de suspension (passage sauté) ; chaque morceau en forme compacte."""
    return [m for m in (_compact(x) for x in re.split(r"\.\.\.+|…|\[\s*\.\.\.\s*\]", citation)) if m]


def _trouvee(morceaux: list[str], texte: str) -> bool:
    """Les morceaux sont sur la page, dans l'ordre, chacun à MAX_ECART caractères au plus du précédent."""
    premier, suite = morceaux[0], morceaux[1:]
    debut = texte.find(premier)
    while debut >= 0:
        position, ok = debut + len(premier), True
        for m in suite:
            i = texte.find(m, position)
            if i < 0 or i - position > MAX_ECART:
                ok = False
                break
            position = i + len(m)
        if ok:
            return True
        debut = texte.find(premier, debut + 1)
    return False


def _citation_trouvee(piece: str, page: int, citation: str, index: IndexDossier) -> bool:
    morceaux = _morceaux(citation)
    # chaque morceau doit prouver quelque chose seul : pas de bribes recollées à travers la page
    if not morceaux or len(morceaux) > MAX_MORCEAUX or any(len(m) < MIN_CITATION for m in morceaux):
        return False
    nom = _nom_piece(piece, {p for p, _ in index.pieces()})
    if nom is None:
        return False
    textes = {n: _compact(p.texte) for n in (page - 1, page, page + 1) if (p := index.page(nom, n)) is not None}
    candidats = list(textes.values())
    # une citation à cheval sur deux pages voisines
    candidats += [textes[n] + textes[n + 1] for n in (page - 1, page) if n in textes and n + 1 in textes]
    return any(_trouvee(morceaux, t) for t in candidats)


def dates_ecrites(texte: str) -> set[date]:
    """Dates écrites dans le texte : 02/02/2027, 2/2/27, 02.02.2027, 2027-02-02, « 2 février 2027 », « 1er mars 2027 »."""
    t = _sans_accents(texte)
    trouvees: list[tuple[int, int, int]] = []
    for m in re.finditer(r"\b(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4}|\d{2})\b", t):
        an = int(m.group(3))
        trouvees.append((an + 2000 if an < 100 else an, int(m.group(2)), int(m.group(1))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        trouvees.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"\b(\d{1,2})(?:er)?\s+(" + "|".join(MOIS) + r")\s+(\d{4})\b", t):
        trouvees.append((int(m.group(3)), MOIS[m.group(2)], int(m.group(1))))
    dates = set()
    for an, mois, jour in trouvees:
        try:
            dates.add(date(an, mois, jour))
        except ValueError:
            pass
    return dates


def verifier_citations(exigences: list[Exigence], dates: list[DateCle], index: IndexDossier) -> None:
    """Remplit `citation_verifiee` : la citation, normalisée, se trouve à la page dite ou à une page voisine.
    Pour une date, le jour noté doit en plus être écrit dans la citation."""
    for x in exigences:
        x.citation_verifiee = _citation_trouvee(x.piece, x.page, x.citation, index)
    for d in dates:
        d.citation_verifiee = (_citation_trouvee(d.piece, d.page, d.citation, index)
                               and d.date.date() in dates_ecrites(d.citation))


# ------------------------------------------------------------------ couverture par le profil

_NOMBRE = r"(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_UNITE = (r"(m\s*€|m\s*eur\w*|millions?\s+d\W?\s*euros?|millions?\s*(?:€|eur\w*)|"
          r"k\s*€|k\s*eur\w*|milliers?\s+d\W?\s*euros?|€|eur(?:os?)?\b)")
_MONTANT = re.compile(_NOMBRE + r"\s*" + _UNITE, re.IGNORECASE)


def _montant(texte: str) -> float | None:
    """Premier montant en euros du texte (2 M€, 2 000 000 €, 2,5 millions d'euros, 500 k€)."""
    m = _MONTANT.search(texte)
    if m is None:
        return None
    nombre = re.sub(r"[ \u00a0\u202f]", "", m.group(1))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", nombre):  # points de milliers
        nombre = nombre.replace(".", "")
    valeur = float(nombre.replace(",", "."))
    unite = m.group(2).casefold()
    if unite.startswith("m"):
        return valeur * 1_000_000
    if unite.startswith("k") or unite.startswith("millier"):
        return valeur * 1_000
    return valeur


def _regle_ca(texte: str, profil: Profil) -> tuple[bool | None, str] | None:
    # « CA » en capitales seulement (« ça » sans accent s'écrit pareil) ; le montant est cherché après ces mots
    debut = re.search(r"chiffre\s+d\W?\s*affaires?", texte, re.IGNORECASE) or re.search(r"\bC\.?A\b", texte)
    if debut is None:
        return None
    suite = texte[debut.end():]
    m = _MONTANT.search(suite)
    if m is None:
        # « au moins 5 M€ de chiffre d'affaires » : le montant écrit juste avant les mots
        avant = re.search(_NOMBRE + r"\s*" + _UNITE + r"\s+(?:de|d\W?)\s*$", texte[:debut.start()], re.IGNORECASE)
        if avant is None:
            return None, "chiffre d'affaires demandé sans montant lisible"
        suite = avant.group(0)
        m = _MONTANT.search(suite)
    avant = suite[:m.start()]
    if "%" in avant or re.search(r"\bfois\b|montant (?:du|de l|des|estime)", _phrase(avant)):
        return None, "chiffre d'affaires demandé par rapport au montant du marché, à calculer"
    montant = _montant(suite)
    ok = profil.chiffre_affaires >= montant
    return ok, (f"chiffre d'affaires minimum {montant:,.0f} €, profil {profil.chiffre_affaires:,.0f} €"
                .replace(",", " "))


_CATEGORIE = re.compile(r"\b(?:ingenieur|technicien|electricien|monteur|cableur|cadre|ouvrier|compagnon|agent|"
                        r"apprenti|chef|conducteur|habilite|qualifie|encadrement|superviseur)s?\b")
_EFFECTIF = re.compile(r"(\d+)\s*(?:salari|personne|employ|agent|ouvrier|compagnon|collaborat)")
_EFFECTIF_APRES = re.compile(r"effectif\D{0,40}?(\d+)(?!\s*(?:dernier|an|annee|exercice|mois))")


def _regle_effectif(texte: str, profil: Profil) -> tuple[bool | None, str] | None:
    phrase = _phrase(texte)
    if not re.search(r"\beffectif|\bsalarie", phrase):
        return None
    if _CATEGORIE.search(phrase):
        return None, "effectif d'une catégorie de personnel, que le profil ne donne pas"
    m = _EFFECTIF.search(phrase) or _EFFECTIF_APRES.search(phrase)
    if m is None:
        return None, "effectif demandé sans nombre lisible"
    n = int(m.group(1))
    return profil.effectif >= n, f"effectif minimum {n} salariés, profil {profil.effectif}"


def _regle_qualification(texte: str, profil: Profil) -> tuple[bool | None, str] | None:
    # « E 3 », « E.3 » lus comme « E3 »
    phrase = re.sub(r"\b([a-z]) (\d{1,2})\b", r"\1\2", _phrase(texte))
    noms = [q for q in QUALIFICATIONS_CONNUES if re.search(rf"\b{q}\b", phrase)]
    if not noms:
        return None
    du_profil = [_phrase(q) for q in profil.qualifications]
    equivalent = "equivalent" in phrase
    # domaines et niveaux écrits n'importe où (E2, E3, IRVE, P3) ou nombre juste après un nom (Qualibat 5313)
    codes = {m for m in phrase.split() if re.fullmatch(r"[a-z]{1,4}\d{1,4}[a-z]?", m) or m in CODES_QUALIFELEC}
    for nom in noms:
        apres = re.search(rf"\b{nom}\b((?:\s+\S+){{0,{FENETRE_CODES}}})", phrase).group(1).split()
        codes |= {m for m in apres if re.fullmatch(r"\d{3,4}", m) and not re.fullmatch(r"(?:19|20)\d\d", m)}
    resultats = []
    for nom in noms:
        siennes = [q for q in du_profil if re.search(rf"\b{nom}\b", q)]
        if not siennes:
            if equivalent:
                resultats.append((None, f"{nom} absente du profil, mais un équivalent est accepté"))
            else:
                resultats.append((False, f"qualification {nom} absente du profil"))
            continue
        a_elle = [c for c in codes if c not in nom.split() and _code_de(c, nom, phrase)]
        manquants = sorted(c for c in a_elle if not any(c in q.split() for q in siennes))
        if manquants:
            resultats.append((None, f"{nom} au profil, mais pas « {' '.join(manquants)} »"))
        else:
            resultats.append((True, f"{nom} au profil"))
    if len(noms) > 1 and re.search(r"\bou\b", phrase):
        # un choix entre qualifications : non couverte seulement si aucune n'est au profil, sinon à vérifier
        if all(v is False for v, _ in resultats):
            return False, "aucune des qualifications au choix n'est au profil"
        return None, "qualifications au choix : " + " ; ".join(m for _, m in resultats)
    valeur, explication = _combiner(resultats)
    # un niveau, une classe ou une ancienneté que le profil ne confirme pas
    if valeur is True and re.search(r"\b(?:niveau|classe|categorie|echelon|indice)\b|\bdepuis\b|\banciennete|\bans?\b",
                                    phrase):
        return None, f"{explication}, mais le niveau ou l'ancienneté demandés ne sont pas au profil"
    return valeur, explication


def _code_de(code: str, nom: str, phrase: str) -> bool:
    """Le code se rapporte-t-il à ce nom ? Oui s'il n'y a qu'un nom ; sinon au nom écrit juste avant lui
    (au premier nom s'il est écrit avant tous)."""
    places = {q: m.start() for q in QUALIFICATIONS_CONNUES if (m := re.search(rf"\b{q}\b", phrase))}
    if len(places) == 1:
        return True
    i = re.search(rf"\b{re.escape(code)}\b", phrase).start()
    avant = [q for q in places if places[q] < i]
    proche = max(avant, key=places.get) if avant else min(places, key=places.get)
    return proche == nom


def _combiner(resultats: list[tuple[bool | None, str]]) -> tuple[bool | None, str]:
    """Faux si un résultat est faux, sinon None si un résultat est inconnu, sinon vrai."""
    for valeur in (False, None, True):
        motifs = [m for v, m in resultats if v is valeur]
        if motifs:
            return valeur, " ; ".join(motifs)
    raise ValueError("aucun résultat")


# un chiffre écrit, en chiffres ou en lettres (forme normalisée) : s'il est là, il faut l'avoir lu
_CHIFFRE_ECRIT = re.compile(r"\d|\b(?:millions?|milliards?|mille|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|"
                            r"onze|douze|treize|quatorze|quinze|seize|vingts?|trente|quarante|cinquante|soixante|"
                            r"cents?)\b")


def _chiffre_ecrit(texte: str) -> bool:
    return bool(_CHIFFRE_ECRIT.search(_phrase(texte)))


# assurances reconnues : nom affiché, motif de la demande, motif exact de la police (forme normalisée)
ASSURANCES = {"assurance décennale": (r"\bdecennale\b", r"\bdecennale\b"),
              "responsabilité civile professionnelle": (r"responsabilite civile|\brc\b",
                                                        r"responsabilite civile professionnelle|\brc pro\b")}


def _regle_assurance(texte: str, profil: Profil) -> tuple[bool | None, str] | None:
    """Assurance décennale ou responsabilité civile demandée. False : absente du profil. True seulement si la
    citation ne contient aucun chiffre, ou un seul montant en euros, lu, au plus égal à la garantie du profil.
    Sinon None : montant illisible, plusieurs montants, ou autre police (RC exploitation ≠ RC professionnelle)."""
    phrase = _phrase(texte)
    if "assurance" not in phrase and "assure" not in phrase.split():
        return None
    demandees = [(nom, demande, police) for nom, (demande, police) in ASSURANCES.items()
                 if re.search(demande, phrase)]
    if not demandees:
        return None
    montants = [_montant(m.group(0)) for m in _MONTANT.finditer(texte)]
    resultats = []
    for nom, demande, police in demandees:
        siennes = [a for a in profil.assurances if re.search(demande, _phrase(a))]
        if not siennes:
            resultats.append((False, f"{nom} absente du profil"))
            continue
        if not re.search(police, phrase):
            resultats.append((None, f"{nom} au profil, mais la police demandée n'est pas la même"))
            continue
        if not montants and not _chiffre_ecrit(texte):
            resultats.append((True, f"{nom} au profil"))
            continue
        if len(montants) != 1:
            resultats.append((None, f"{nom} au profil, mais le montant demandé n'est pas lu avec certitude"))
            continue
        garanties = [m for a in siennes if re.search(police, _phrase(a)) and (m := _montant(a)) is not None]
        if garanties and max(garanties) >= montants[0]:
            resultats.append((True, f"{nom} au profil, garantie suffisante"))
        else:
            resultats.append((None, f"{nom} au profil, mais la garantie de {montants[0]:,.0f} € n'est pas "
                                    "confirmée".replace(",", " ")))
    return _combiner(resultats)


REGLES = (_regle_ca, _regle_effectif, _regle_qualification, _regle_assurance)


def _est_eliminatoire(e: Exigence) -> bool:
    return e.eliminatoire or e.type == "eliminatoire"


def _plusieurs_demandes(citation: str) -> bool:
    """Vrai si la citation porte plus d'une demande, ou un choix : liste (virgule hors nombre, « ; », « et »,
    « ainsi que »), plusieurs phrases, ou « ou ». Une telle citation n'est jamais jugée couverte par le code."""
    t = citation.strip().rstrip(".…;:! ")
    if ";" in t or re.search(r"(?<!\d),|,(?!\d)", t) or re.search(r"[.!?…]\s+\S", t):
        return True
    return bool(re.search(r"\b(?:et|ou|ainsi que)\b", _phrase(t)))


def _couverture(e: Exigence, profil: Profil) -> tuple[bool | None, str]:
    """(couverte, explication). La citation (vérifiée) est lue d'abord. Le texte de l'agent n'est lu qu'à défaut,
    et il ne peut donner que « non couverte » ou « à vérifier » : jamais « couverte »."""
    resultats = []
    for regle in REGLES:
        r = regle(e.citation, profil)
        if r is None:  # la règle ne porte pas sur la citation : le texte de l'agent peut dire non, jamais oui
            r = regle(e.texte, profil)
            if r is not None and r[0] is True:
                r = (None, f"{r[1]}, mais seul le texte de l'agent le dit, pas la citation")
        if r is not None:
            resultats.append(r)
    if not resultats:
        return None, "aucune règle du code ne s'applique"
    valeur, explication = _combiner(resultats)
    # « couverte » seulement pour une forme simple : une demande seule, au plus un nombre, rien de relatif
    if valeur is True:
        if _plusieurs_demandes(e.citation):
            return None, f"{explication}, mais la citation contient plusieurs demandes ou un choix"
        if _relatif(e.citation):
            return None, f"{explication}, mais la citation contient un montant relatif ou ouvert"
        if _nb_nombres(e.citation) > 1:
            return None, f"{explication}, mais la citation contient plusieurs nombres"
    return valeur, explication


_RELATIF = re.compile(r"\bmontant|\bfois\b|\bdouble|\btriple|\bdont\b|\billimit|\bequivalent|\bpar tranches?\b"
                      # plafonds lus à tort comme des minimums, et bases différentes de celles du profil
                      r"|\binferieur|(?<!au )\bmoins d(?:e|u|es)?\b|\bau plus\b|\bjusqu a\b|\bmaxim|\bplafon"
                      r"|\bpar an\b|\bpar annee\b|\bpour chaque lot\b|\bpar lot\b")
_NOMBRE_EN_LETTRES = re.compile(r"\b(?:millions?|milliards?|mille|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|"
                                r"douze|treize|quatorze|quinze|seize|vingts?|trente|quarante|cinquante|soixante|"
                                r"cents?)\b")


# « des 3 derniers exercices », « des trois dernières années » : la période, pas un nombre à lire
_PERIODE = re.compile(r"\b(?:\d{1,2}|deux|trois|quatre|cinq)\s+derni[eè]re?s?\s+(?:exercices?|ann[ée]es?|ans)\b",
                      re.IGNORECASE)


def _relatif(citation: str) -> bool:
    """Montant relatif ou ouvert : « montant du marché », « fois », « double », « % », « dont », « illimitée »,
    « équivalent », « x 3 », « par tranche »."""
    return bool("%" in citation or re.search(r"(?<![a-z])[x×]\s*\d", citation.casefold())
                or _RELATIF.search(_phrase(citation)))


def _nb_nombres(citation: str) -> int:
    """Nombres écrits : un montant en euros compte pour un ; les autres chiffres et les nombres en lettres aussi."""
    citation = _PERIODE.sub(" ", citation)
    n = len(_MONTANT.findall(citation))
    reste = _MONTANT.sub(" ", citation)
    n += len(re.findall(r"\d+(?:[.,]\d+)?", reste))
    return n + len(_NOMBRE_EN_LETTRES.findall(_phrase(reste)))


# mots d'une capacité ou d'une condition (forme normalisée) ; « CA » est cherché en capitales à part
_MOT_CLE = re.compile(r"chiffre d affaires?|\bca (?:annuel|minimum|minimal|moyen|global)|\bvolume d (?:affaires?|activite)|capacite financiere|fonds propres|"
                      r"\bturnover|\b(?:electricien|ingenieur|technicien|monteur|cableur)s?\b|\bencadrement|"
                      r"\bchefs? de chantier|\bconducteurs? de travaux|\beffectif|\bsalarie|\bqualification|\bcertification|\bcertifie|"
                      r"\blabel|\bassurance|\bassure\b|\bgarantie|\breferences?\b|\bhabilit|\bagrement|"
                      + "|".join(rf"\b{q}\b" for q in QUALIFICATIONS_CONNUES))
# tournures nettement facultatives, lues avec les accents : « souhaité(e) » (participe), jamais « souhaite » (verbe)
_FACULTATIF = re.compile(r"\bsouhaitée?s?\b|\bsouhaitables?\b|\bfacultati(?:f|fs|ve|ves)\b|\bnon obligatoires?\b")
_DUR = re.compile(r"exig|oblig|\bdoi[tv]|imperati|\brequis|\bindispensable|\bnecessaire|\bimpose")


def _a_controler(citation: str) -> bool:
    """Une exigence notée non éliminatoire dont la citation contient un mot clé de capacité (chiffre d'affaires,
    effectif, qualification, assurance, garantie, référence…) est contrôlée comme une éliminatoire : il faut une
    preuve qu'elle est couverte. Un chiffre seul (pénalités, délais, articles) ne suffit pas."""
    return bool(_MOT_CLE.search(_phrase(citation)) or re.search(r"\bC\.?A\b", citation))


def _facultative(citation: str) -> bool:
    """Seule une demande seule, dite nettement facultative et sans mot d'obligation, est adoucie."""
    texte = unicodedata.normalize("NFC", citation.casefold())
    if _plusieurs_demandes(citation) or not _FACULTATIF.search(texte):
        return False
    return not _DUR.search(_phrase(re.sub(r"\bnon obligatoires?\b", " ", texte)))


def couvrir_par_profil(exigences: list[Exigence], profil: Profil) -> None:
    """Remplit `couverte_par_profil` des exigences éliminatoires : True (forme simple, entièrement lue par une
    règle) ou False, None (à vérifier) quand aucune règle ne conclut."""
    for e in exigences:
        if _est_eliminatoire(e):
            e.couverte_par_profil = _couverture(e, profil)[0]


# ------------------------------------------------------------------ décision

def _ou(x) -> str:
    return f"{x.piece} p.{x.page}"


def _jj_mm(d) -> str:
    return d.strftime("%d/%m/%Y")


def _est_visite_obligatoire(e: Exigence) -> bool:
    phrase = _phrase(e.citation)
    return bool(re.search(r"\bvisite", phrase) and re.search(r"\bobligatoire", phrase))


def _couvrir_visites(exigences: list[Exigence], dates: list[DateCle], date_reference: date,
                     profil: Profil) -> tuple[list[DateCle], dict[int, tuple[bool | None, str]]]:
    """Une visite obligatoire est une action à faire, pas une capacité : elle est faite si une date de visite
    vérifiée est à venir (jour de référence compris). Si la citation porte aussi une demande de capacité (mot clé),
    il faut en plus que les règles la disent couverte : False reste False, None reste None.
    Rend les visites à faire (pour une alerte) et, par id d'exigence, (couverte, explication) ;
    `couverte_par_profil` n'est écrit que pour les éliminatoires."""
    a_venir = sorted((d for d in dates if d.nature == "visite" and d.citation_verifiee
                      and d.date.date() >= date_reference), key=lambda d: d.date)
    a_faire: list[DateCle] = []
    resultats: dict[int, tuple[bool | None, str]] = {}
    for e in exigences:
        if not (e.citation_verifiee and _est_visite_obligatoire(e)):
            continue
        visite = None
        if a_venir and not _plusieurs_demandes(e.citation):
            ecrites = dates_ecrites(e.citation)
            # si la citation donne une autre date que les visites notées : une personne vérifie
            visite = next((d for d in a_venir if d.date.date() in ecrites), None) if ecrites else a_venir[0]
        if _a_controler(e.citation):
            capacite, explication = _couverture(e, profil)
            if capacite is False:
                valeur = False
            elif capacite is True and visite is not None:
                valeur = True
            else:
                valeur = None
                if visite is None:
                    explication += " ; visite obligatoire sans date à venir vérifiée"
        else:
            valeur = True if visite is not None else None
            explication = "visite à faire" if visite is not None else "visite obligatoire sans date à venir vérifiée"
        resultats[id(e)] = (valeur, explication)
        if _est_eliminatoire(e):
            e.couverte_par_profil = valeur
        if valeur is True and visite not in a_faire:
            a_faire.append(visite)
    return a_faire, resultats


def pieces_illisibles(pages: list[Page]) -> list[str]:
    """Pages image (ni lisibles ni blanches) : les pages blanches ne comptent jamais."""
    return [f"{p.piece} (page {p.numero})" for p in pages if not p.lisible and not p.vide]


# Pièces qui portent les exigences d'éligibilité : RC (strict) et CCAP/CCTP (seuil de pages scannées)
_ACRO_RC = {"rc", "rpc"}  # « règlement » seul ne suffit pas (sécurité incendie, intérieur…)
_ACRO_CCAP_CCTP = {"ccap", "cctp", "ccp", "cctc"}
_PHRASES_CCAP_CCTP = ("cahier des clauses administratives", "cahier des clauses techniques",
                      "cahier des clauses particulieres", "cahier des clauses communes", "cahier des charges")
_EXCLUS_RC = {"assurance", "assurances", "civile", "civil", "responsabilite", "pro", "controle", "rapport"}  # « RC pro » n'est pas le règlement
# Formulaires que remplit le candidat : ils ne portent pas les exigences, leurs pages image ne bloquent jamais
_FORMULAIRES = {"ae", "bpu", "dpgf", "cdpgf", "dqe", "dc", "dume", "attestation", "attestations", "cadre",
                "memoire", "declaration", "declarations"}
_PHRASES_FORMULAIRES = ("acte d engagement", "acte engagement", "annexe financiere", "annexes financieres")
_GRAPHIQUES = {"plan", "plans", "pln", "coupe", "coupes", "facade", "facades", "elevation", "elevations",
               "synoptique", "synoptiques", "schema", "schemas", "photo", "photos", "doe", "dwg", "folio",
               "pic", "reperage", "reperages", "detail", "details", "maquette", "image", "images"}
_TITRES_NON_RC = {"questions", "reponses", "additif", "avenant", "modificatif", "erratum"}  # pas le RC lui-même
_MOTS_NON_DEBUT = {"le", "la", "les", "du", "au", "aux", "des", "de", "d", "l", "selon", "voir", "par", "dans",
                   "sur", "vu", "et", "ou", "conformement", "article", "art"}


def _lettres(texte: str) -> str:
    """Minuscules sans accents ; sigles pointés recollés (C.C.A.P. -> ccap) ; tout ce qui n'est pas une lettre
    devient une espace (chiffres compris : « RCv2 » -> « rcv », « 2600940CCAP » -> « ccap »)."""
    t = _sans_accents(texte).lower()
    t = re.sub(r"(?<![a-z])((?:[a-z]\.){2,}[a-z]?)(?![a-z])", lambda m: m.group(1).replace(".", ""), t)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z]+", " ", t)).strip()


def _mots(texte: str) -> set[str]:
    mots = set(_lettres(texte).split())
    return mots | {m[:-1] for m in mots if len(m) > 2 and m.endswith("v")}  # « rcv » (RCv2) -> « rc »


def _categorie_nom(nom: str) -> str | None:
    t = _lettres(nom)
    mots = _mots(nom)
    brut = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", _sans_accents(nom).lower())).strip()
    acro = r"(?:ccap|cctp|ccp|cctc|rc|rpc)"
    if (re.match(r"^(?:\d+ )?annexes?\b", brut) or re.search(rf"\bannexes? (?:n )?\d+ {acro}\b", brut)
            or re.search(rf"\b{acro} annexes? (?:n )?\d+\b(?! (?:inclus|compris))", brut)):
        # « Annexe 1 CCAP », « CCAP_Annexe 2 » ; mais « CCTP et annexes », « CCAP y compris annexe 1 » restent
        # le CCTP ou le CCAP
        return "annexe"
    formulaire = bool(mots & _FORMULAIRES) or any(f in t for f in _PHRASES_FORMULAIRES)
    if mots & (_ACRO_CCAP_CCTP - {"ccp"}) or any(f in t for f in _PHRASES_CCAP_CCTP):
        return "cctp_ccap"
    if "ccp" in mots and not formulaire:  # « DC1_CCP » est un formulaire, pas le cahier des clauses
        return "cctp_ccap"
    if formulaire:
        return "formulaire"
    est_rc = (bool(mots & _ACRO_RC) or {"reglement", "consultation"} <= mots or t == "reglement")
    if est_rc and not (mots & _EXCLUS_RC) and not (mots & _GRAPHIQUES) and "responsabilit" not in t:
        return "rc"
    if mots & _GRAPHIQUES:
        return "graphique"
    return None


def _categorie_titre(texte: str) -> str | None:
    """Catégorie d'après le début de la page : le titre doit venir en tête (préfixe de 40 caractères et trois
    mots au plus, sans « selon », « voir »… juste avant), pas être une simple mention dans un autre document."""
    t = _lettres(texte)[:200]
    for categorie, motif in (
            ("rc", r"reglement (?:particulier )?de (?:la )?consultation"),
            ("cctp_ccap", r"cahier des (?:clauses (?:administratives|techniques|particulieres|communes)|charges)")):
        m = re.search(motif, t)
        if m and m.start() <= 40:
            prefixe = t[:m.start()].split()
            if (len(prefixe) <= 3 and not (prefixe and prefixe[-1] in _MOTS_NON_DEBUT)
                    and not (categorie == "rc" and set(prefixe) & _TITRES_NON_RC)):
                return categorie
    return None


def _categorie(nom: str, texte: str | None = None) -> str | None:
    """« rc », « cctp_ccap », « formulaire », « annexe », « graphique » ou None (inconnue). Se décide sur le
    nom ; une pièce inconnue est classée d'après le titre de sa première page lisible (`texte`) si on le donne."""
    return _categorie_nom(nom) or (_categorie_titre(texte) if texte else None)


def piece_determinante(nom: str) -> bool | None:
    """True : pièce qui porte les exigences (RC, CCAP, CCTP) ; False : formulaire, annexe, plan ou autre pièce
    graphique ; None : type non identifiable par le nom. Une pièce écrite l'emporte (« CCTP_plans » = CCTP)."""
    categorie = _categorie(nom)
    return None if categorie is None else categorie in ("rc", "cctp_ccap")


SEUIL_PAGES_SCANNEES = 0.10  # part de pages image au-delà de laquelle un CCAP/CCTP bloque


def categories_pieces(pages: list[Page]) -> dict[str, str | None]:
    """Catégorie de chaque pièce : par le nom, sinon par le titre de sa première page lisible."""
    premiere: dict[str, Page] = {}
    for p in pages:
        if p.lisible and (p.piece not in premiere or p.numero < premiere[p.piece].numero):
            premiere[p.piece] = p
    return {piece: _categorie(piece, premiere[piece].texte if piece in premiere else None)
            for piece in dict.fromkeys(p.piece for p in pages)}


def _rc_present(pages: list[Page]) -> bool:
    return "rc" in categories_pieces(pages).values()


def _pages_bloquantes(pages: list[Page]) -> tuple[list[str], list[str]]:
    """(bloquantes, alertes non bloquantes). Une page image est une page ni lisible ni blanche (les blanches sont
    ignorées, même dans les proportions). RC : bloque dès la première ; CCAP/CCTP : si aucune page lisible ou plus
    de 10 % de pages image ; pièce inconnue : si aucune page lisible ; formulaires, annexes, plans : jamais."""
    categories = categories_pieces(pages)
    avec_texte = {p.piece for p in pages if p.lisible}
    total: dict[str, int] = {}
    image: dict[str, list[int]] = {}
    for p in pages:
        if not p.vide:
            total[p.piece] = total.get(p.piece, 0) + 1
        if not p.lisible and not p.vide:
            image.setdefault(p.piece, []).append(p.numero)
    bloquantes: list[str] = []
    alertes: list[str] = []
    graphiques: list[str] = []
    inconnues: list[str] = []
    for piece, numeros in image.items():
        categorie = categories[piece]
        etiquettes = [f"{piece} (page {n})" for n in numeros]
        scannees = f"Pages scannées non lues dans le {piece} : p. " + ", ".join(map(str, numeros)) + "."
        if re.fullmatch(r"print\d*", piece.strip().lower()) and piece not in avec_texte:
            alertes.append(f"Fichier d'impression sans texte ignoré : {piece}.")
        elif categorie == "rc":
            bloquantes += etiquettes
        elif categorie == "cctp_ccap":
            if piece not in avec_texte or len(numeros) / total[piece] > SEUIL_PAGES_SCANNEES:
                bloquantes += etiquettes
            else:
                alertes.append(scannees)
        elif categorie in ("formulaire", "annexe"):
            alertes.append(scannees)
        elif categorie == "graphique":
            graphiques += etiquettes
        elif piece not in avec_texte:  # pièce inconnue sans aucun texte : peut-être un document écrit scanné
            bloquantes += etiquettes
        else:
            inconnues += etiquettes
    if graphiques:
        alertes.append("Pages non lues (plans/annexes graphiques) : " + ", ".join(graphiques) + ".")
    if inconnues:
        alertes.append("Pages non lues (pièces non identifiées, en partie lisibles) : " + ", ".join(inconnues) + ".")
    return bloquantes, alertes


def decider(carnet: Carnet, meta_boucle: dict, profil: Profil, pages: list[Page], date_reference: date,
            idweb: str, modele: str, date_limite_annonce: datetime | None = None) -> Analyse:
    """Décision finale. Les citations et la couverture par le profil sont (re)calculées ici.

    no-go : une éliminatoire vérifiée n'est pas couverte, ou la remise est à moins de DELAI_MIN_JOURS jours ;
    sinon a_verifier : analyse partielle, page illisible d'une pièce déterminante, éliminatoire non vérifiée ou sans règle, pas de date
    de remise vérifiée, visite obligatoire déjà passée ;
    sinon la décision de l'agent (jamais go s'il ne l'a pas dite ; a_verifier s'il n'a rien dit).
    Chaque alerte porte son niveau (`alertes_niveau`) : « no-go », « a_verifier » ou « info » (sans effet).
    Si l'annonce donne une date limite différente de la remise du dossier, la plus proche est retenue.
    """
    verifier_citations(carnet.exigences, carnet.dates, IndexDossier(pages))
    couvrir_par_profil(carnet.exigences, profil)
    visites_a_faire, visites = _couvrir_visites(carnet.exigences, carnet.dates, date_reference, profil)

    decision_agent: Decision | None = carnet.termine["decision"] if carnet.termine else None
    raison_arret = meta_boucle.get("raison_arret")
    partiel = bool(meta_boucle.get("partiel")) or raison_arret not in RAISONS_COMPLETES or carnet.termine is None
    illisibles = pieces_illisibles(pages)

    no_go: list[str] = []
    a_verifier: list[str] = []
    autres: list[str] = []  # alertes qui ne changent pas la décision

    # « go exige une preuve » : une éliminatoire, ou toute exigence dont la citation vérifiée contient un mot clé
    # de capacité, doit être couverte ; sinon no-go (non couverte) ou a_verifier. Seule une demande seule,
    # nettement facultative, notée non éliminatoire, ne donne qu'une alerte.
    for e in carnet.exigences:
        eliminatoire = _est_eliminatoire(e)
        if not eliminatoire and not (e.citation_verifiee
                                     and (_a_controler(e.citation) or _est_visite_obligatoire(e))):
            continue
        if not e.citation_verifiee:
            a_verifier.append(f"Éliminatoire « {e.texte} » : citation non retrouvée en {_ou(e)}.")
            continue
        if id(e) in visites:
            valeur, explication = visites[id(e)]
        elif eliminatoire:
            valeur, explication = e.couverte_par_profil, _couverture(e, profil)[1]
        else:
            valeur, explication = _couverture(e, profil)
        if valeur is True:
            continue
        souple = not eliminatoire and _facultative(e.citation)
        if valeur is False:
            e.couverte_par_profil = False
            if souple:
                autres.append(f"Exigence souhaitée non couverte par le profil : « {e.texte} » ({_ou(e)}) : "
                              f"{explication}.")
            elif eliminatoire:
                no_go.append(f"Éliminatoire non couverte par le profil : « {e.texte} » ({_ou(e)}) : {explication}.")
            else:
                no_go.append(f"Exigence notée non éliminatoire par l'agent mais non couverte par le profil, "
                             f"traitée comme éliminatoire : « {e.texte} » ({_ou(e)}) : {explication}.")
        elif souple:
            autres.append(f"Exigence souhaitée à vérifier : « {e.texte} » ({_ou(e)}) : {explication}.")
        elif eliminatoire:
            a_verifier.append(f"Éliminatoire à vérifier à la main : « {e.texte} » ({_ou(e)}) : {explication}.")
        else:
            a_verifier.append(f"Exigence notée non éliminatoire par l'agent, à vérifier : « {e.texte} » ({_ou(e)}) : "
                              f"{explication}.")

    non_verifiees = [e for e in carnet.exigences if not _est_eliminatoire(e) and not e.citation_verifiee]
    if non_verifiees:
        autres.append(f"{len(non_verifiees)} exigence(s) non éliminatoire(s) dont la citation n'a pas été retrouvée.")

    for d in carnet.dates:
        if not d.citation_verifiee:
            autres.append(f"La date « {d.nature} » du {_jj_mm(d.date)} ({_ou(d)}) n'a pas été retrouvée dans le "
                          "dossier : elle n'est pas prise en compte.")
    autres += [f"Visite obligatoire à faire le {_jj_mm(d.date)} ({_ou(d)})." for d in visites_a_faire]
    dates_sures = [d for d in carnet.dates if d.citation_verifiee]
    remises = sorted((d for d in dates_sures if d.nature == "remise"), key=lambda d: d.date)
    if not remises:
        a_verifier.append("Aucune date de remise des offres vérifiée dans le dossier.")
    echeances = [remises[0].date.date()] if remises else []  # la plus proche : la plus prudente
    if date_limite_annonce is not None:
        if remises and date_limite_annonce.date() != echeances[0]:
            autres.append(f"Date limite de l'annonce ({_jj_mm(date_limite_annonce)}) différente de la remise du "
                          f"dossier ({_jj_mm(echeances[0])}) : la plus proche est retenue.")
        echeances.append(date_limite_annonce.date())
    if echeances:
        echeance = min(echeances)
        jours = (echeance - date_reference).days
        if jours < DELAI_MIN_JOURS:
            no_go.append(f"Remise des offres le {_jj_mm(echeance)} : {jours} jours après le "
                         f"{_jj_mm(date_reference)}, moins que les {DELAI_MIN_JOURS} jours voulus.")
    for d in dates_sures:
        if d.nature == "visite" and d.date.date() < date_reference:
            a_verifier.append(f"La visite du {_jj_mm(d.date)} est déjà passée ({_ou(d)}) : vérifier si elle était "
                              "obligatoire.")

    if partiel:
        a_verifier.append(f"Analyse partielle (arrêt : {raison_arret or 'inconnu'}) : le dossier n'a pas été "
                          "lu jusqu'au bout.")
    bloquantes, alertes_pages = _pages_bloquantes(pages)
    if bloquantes:
        a_verifier.append("Page(s) illisible(s), à lire par une personne : " + ", ".join(bloquantes) + ".")
    if not _rc_present(pages):
        a_verifier.append("Règlement de consultation introuvable dans le dossier : les conditions de remise et "
                          "de candidature n'ont pas pu être contrôlées.")
    autres += alertes_pages

    if no_go:
        decision: Decision = "no-go"
    elif a_verifier:
        decision = "a_verifier"
    else:
        decision = decision_agent or "a_verifier"

    # chaque alerte garde le niveau de la liste qui l'a produite : l'interface l'affiche tel quel
    niveaux = [Alerte(texte=t, niveau=n) for liste, n in ((no_go, "no-go"), (a_verifier, "a_verifier"),
                                                          (autres, "info")) for t in liste]
    if decision_agent is None:
        niveaux.insert(0, Alerte(texte=f"L'agent n'a pas donné de décision ; décision du code : « {decision} ».",
                                 niveau="info"))
    elif decision != decision_agent:
        niveaux.insert(0, Alerte(texte=f"Décision de l'agent « {decision_agent} » remplacée par « {decision} » par "
                                       "les contrôles du code.", niveau="info"))

    return Analyse(
        idweb=idweb, decision=decision, decision_agent=decision_agent,
        raisons=list(carnet.termine["raisons"]) if carnet.termine else [],
        exigences=carnet.exigences, dates=carnet.dates, criteres=carnet.criteres, pieces_illisibles=illisibles,
        partiel=partiel, alertes=[a.texte for a in niveaux], alertes_niveau=niveaux, nb_etapes=meta_boucle.get("nb_etapes", 0),
        cout_usd=meta_boucle.get("cout_usd", 0.0), duree_s=meta_boucle.get("duree_s", 0.0), modele=modele,
        date_reference=date_reference, analyse_id=meta_boucle.get("analyse_id"))


# ------------------------------------------------------------------ chaîne complète

def analyser_dossier(idweb: str, dossier: Path, date_reference: date, client, stockage: Stockage,
                     modele: str = MODELE_AGENT, profil: Profil | None = None,
                     max_cout: float = MAX_COUT_DOSSIER_USD, pages: list[Page] | None = None) -> Analyse:
    """Lecture, index, agent, contrôles et décision ; l'analyse finale est enregistrée (JSON) dans `analyses`.
    L'annonce doit être dans la base. `pages` : le dossier déjà lu (sinon il est lu ici, une fois)."""
    annonce = stockage.annonce(idweb)
    if annonce is None:
        raise ValueError(f"annonce {idweb} inconnue dans la base : la collecter d'abord")
    profil = profil or charger_profil()
    pages = lire_dossier(Path(dossier)) if pages is None else pages
    carnet, bilan = analyser(annonce, Path(dossier), profil, date_reference, client, modele=modele,
                             max_cout=max_cout, stockage=stockage, pages=pages)
    analyse = decider(carnet, bilan, profil, pages, date_reference, idweb, modele,
                      date_limite_annonce=annonce.date_limite)
    stockage.enregistrer_resultat(bilan["analyse_id"], analyse)
    return analyse
