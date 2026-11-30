"""Collecte des avis du BOAMP (API Opendatasoft) et lecture d'un avis."""

import json
import re
from datetime import date, datetime, timedelta

import httpx

from agent_ao import config
from agent_ao.modeles import Annonce, Lot

URL_BOAMP = "https://boamp-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/boamp/records"

PAGE = 100
# Opendatasoft refuse offset + limit au-delà de 10 000 : au-delà de ce seuil on coupe la période
MAX_PAR_PERIODE = 9_900
CHAMPS = (
    "idweb,objet,nomacheteur,code_departement,nature,dateparution,datelimitereponse,"
    "descripteur_libelle,annonce_lie,donnees"
)


class BoampIndisponible(Exception):
    """L'API du BOAMP ne répond pas ou répond une erreur."""


def _condition(depuis: date, jusqu_a: date) -> str:
    deps = " or ".join(f"code_departement='{d}'" for d in config.DEPARTEMENTS_ZONE)
    natures = " or ".join(f"nature='{n}'" for n in config.NATURES)
    return (f"dateparution>=date'{depuis.isoformat()}' and dateparution<=date'{jusqu_a.isoformat()}' "
            f"and ({deps}) and ({natures})")


def _page(client: httpx.Client, cond: str, offset: int) -> dict:
    params = {"where": cond, "select": CHAMPS, "order_by": "idweb", "limit": PAGE, "offset": offset}
    try:
        rep = client.get(URL_BOAMP, params=params)
        rep.raise_for_status()
        corps = rep.json()
    except (httpx.HTTPError, ValueError) as e:
        raise BoampIndisponible(f"BOAMP indisponible : {e}") from e
    if not isinstance(corps, dict) or not isinstance(corps.get("results"), list):
        raise BoampIndisponible("Réponse du BOAMP inattendue")
    return corps


def _recuperer(client: httpx.Client, depuis: date, jusqu_a: date) -> list[dict]:
    cond = _condition(depuis, jusqu_a)
    premiere = _page(client, cond, 0)
    total = premiere.get("total_count") or 0
    if total > MAX_PAR_PERIODE and depuis < jusqu_a:
        milieu = depuis + (jusqu_a - depuis) // 2
        return _recuperer(client, depuis, milieu) + _recuperer(client, milieu + timedelta(days=1), jusqu_a)
    avis = list(premiere["results"])
    offset = PAGE
    while len(premiere["results"]) == PAGE and offset < min(total, MAX_PAR_PERIODE + PAGE):
        premiere = _page(client, cond, offset)
        avis += premiere["results"]
        offset += PAGE
    return avis


def recuperer_avis(depuis: date, jusqu_a: date, client: httpx.Client | None = None) -> list[dict]:
    """Avis de la zone publiés entre deux dates (incluses), natures de config.NATURES."""
    if client is not None:
        return _recuperer(client, depuis, jusqu_a)
    with httpx.Client(timeout=60) as c:
        return _recuperer(c, depuis, jusqu_a)


# ---------------------------------------------------------------- lecture d'un avis

MOIS = {m: i + 1 for i, m in enumerate(
    ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
     "septembre", "octobre", "novembre", "décembre"])}
RE_DATE_TEXTE = re.compile(
    r"(\d{1,2})\s*(?:er)?\s+(" + "|".join(MOIS) + r")\s+(\d{4})(?:\s*(?:à|a)\s*(\d{1,2})\s*(?:h|heures?)\s*(\d{2})?)?",
    re.IGNORECASE)
CLES_PLATEFORME = {"urlDocConsul", "urlProfilAch", "urlProfilAcheteur", "cbc:EndpointID", "cbc:URI",
                   "cbc:BuyerProfileURI"}
RE_NUMERO_LOT = re.compile(r"^\s*(?:lot\s*(?:n°|no|n)?\s*)?(\d+)\s*[:.\-–]\s*(.+)$", re.IGNORECASE | re.DOTALL)


def _dict(x) -> dict:
    return x if isinstance(x, dict) else {}


def _liste(x) -> list:
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _texte(x) -> str | None:
    """Texte d'un champ XML converti en JSON (chaîne, ou {'#text': ...}, ou liste de ces formes)."""
    if isinstance(x, list):
        x = x[0] if x else None
    if isinstance(x, dict):
        x = x.get("#text")
    if isinstance(x, (str, int, float)) and not isinstance(x, bool):
        t = str(x).strip()
        return t or None
    return None


def _nombre(x) -> float | None:
    t = _texte(x)
    if t is None:
        return None
    try:
        v = float(t.replace(",", ".").replace(" ", ""))
    except ValueError:
        return None
    return v if v > 0 else None


def _date(x) -> date | None:
    try:
        return date.fromisoformat(str(x)[:10])
    except (ValueError, TypeError):
        return None


def _datetime(x) -> datetime | None:
    """Date-heure sans fuseau : l'API marque en UTC des heures qui sont des heures locales."""
    try:
        return datetime.fromisoformat(str(x)).replace(tzinfo=None)
    except (ValueError, TypeError):
        return None


def _charger_donnees(brut: dict) -> dict:
    d = brut.get("donnees")
    if isinstance(d, str):
        try:
            d = json.loads(d)
        except ValueError:
            return {}
    return d if isinstance(d, dict) else {}


def _parcourir(o):
    """Toutes les paires (clé, valeur) du JSON, dans l'ordre du document."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield k, v
            yield from _parcourir(v)
    elif isinstance(o, list):
        for v in o:
            yield from _parcourir(v)


def _lien(donnees: dict) -> str | None:
    urls = [(k, v) for k, v in _parcourir(donnees)
            if isinstance(v, str) and v.startswith(("http://", "https://"))]
    for _, u in urls:
        if "/consultation/" in u:
            return u
    for k, u in urls:
        if k in CLES_PLATEFORME:
            return u
    return None


def _racine(donnees: dict) -> dict:
    """Contenu sous la première clé (FNSimple, MAPA, EFORMS...)."""
    for v in donnees.values():
        return _dict(v)
    return {}


def _montant_global(donnees: dict) -> float | None:
    racine = _racine(donnees)
    if "ContractNotice" in racine:
        return _montant_eforms(_dict(_dict(racine["ContractNotice"]).get("cac:ProcurementProject")))
    nature = _dict(_dict(racine.get("initial")).get("natureMarche"))
    return _montant_fnsimple(nature.get("valeurEstimee"))


def _montant_eforms(projet: dict) -> float | None:
    total = _dict(projet.get("cac:RequestedTenderTotal"))
    v = _nombre(total.get("cbc:EstimatedOverallContractAmount"))
    if v:
        return v
    for ext in _liste(_dict(total.get("ext:UBLExtensions")).get("ext:UBLExtension")):
        contenu = _dict(_dict(_dict(ext).get("ext:ExtensionContent")).get("efext:EformsExtension"))
        v = _nombre(contenu.get("efbc:FrameworkMaximumAmount"))
        if v:
            return v
    return None


def _montant_fnsimple(val) -> float | None:
    val = _dict(val)
    v = _nombre(val.get("valeur"))
    if v:
        return v
    return _nombre(_dict(val.get("fourchette")).get("valeurHaute"))


def _lots(donnees: dict) -> list[Lot]:
    racine = _racine(donnees)
    lots: list[Lot] = []
    if "ContractNotice" in racine:
        for lot in _liste(_dict(racine["ContractNotice"]).get("cac:ProcurementProjectLot")):
            projet = _dict(_dict(lot).get("cac:ProcurementProject"))
            intitule = _texte(projet.get("cbc:Name")) or _texte(projet.get("cbc:Description"))
            if not intitule:
                continue
            numero = _texte(projet.get("cbc:ID")) or _texte(_dict(lot).get("cbc:ID"))
            lots.append(Lot(numero=numero, intitule=intitule, montant_estime=_montant_eforms(projet)))
        return lots
    for lot in _liste(_dict(_dict(racine.get("initial")).get("lots")).get("lot")):
        lot = _dict(lot)
        desc = _texte(lot.get("description")) or _texte(lot.get("intitule"))
        if not desc:
            continue
        m = RE_NUMERO_LOT.match(desc)
        numero, intitule = (m.group(1), m.group(2).strip()) if m else (None, desc)
        lots.append(Lot(numero=numero, intitule=intitule, montant_estime=_montant_fnsimple(lot.get("estimationValeur"))))
    return lots


def _date_texte(texte: str) -> datetime | None:
    """Dernière date écrite en français dans un texte (ex. « reportée du 24 au 1er décembre 2026 à 10 heures »)."""
    trouvees = list(RE_DATE_TEXTE.finditer(texte))
    if not trouvees:
        return None
    j, mois, an, h, mn = trouvees[-1].groups()
    try:
        return datetime(int(an), MOIS[mois.lower()], int(j), int(h or 0), int(mn or 0))
    except ValueError:
        return None


def _rectificatif(donnees: dict) -> tuple[datetime | None, list[str]]:
    """Nouvelle date limite et avis d'origine annoncés par un rectificatif."""
    rectif = _dict(_racine(donnees).get("rectificatif"))
    initial = _texte(_dict(rectif.get("avisInitial")).get("idWeb"))
    infos = rectif.get("infosRectif")
    date_limite = None
    if isinstance(infos, dict):
        if infos.get("rubDelais") == "ReceptionOffres":
            date_limite = _datetime(infos.get("lireDate"))
    elif isinstance(infos, str) and re.search(r"date limite|remise|r[ée]ception", infos, re.IGNORECASE):
        date_limite = _date_texte(infos)
    return date_limite, [initial] if initial else []


def lire_avis(brut: dict) -> Annonce:
    """Convertit un enregistrement de l'API en Annonce. Un champ absent ou abîmé donne None ou une liste vide.

    Seuls l'identifiant et la date de parution sont indispensables : sans eux, ValueError.
    """
    idweb = _texte(brut.get("idweb"))
    parution = _date(brut.get("dateparution"))
    if not idweb or parution is None:
        raise ValueError("avis sans idweb ou sans date de parution")
    donnees = _charger_donnees(brut)
    try:
        lots = _lots(donnees)
    except (TypeError, ValueError, AttributeError):
        lots = []
    try:
        montant = _montant_global(donnees)
    except (TypeError, ValueError, AttributeError):
        montant = None
    date_limite = _datetime(brut.get("datelimitereponse"))
    liees = [str(x) for x in _liste(brut.get("annonce_lie")) if x]
    try:
        date_rectifiee, liees_donnees = _rectificatif(donnees)
    except (TypeError, ValueError, AttributeError):
        date_rectifiee, liees_donnees = None, []
    if date_limite is None:
        date_limite = date_rectifiee
    for i in liees_donnees:
        if i not in liees:
            liees.append(i)
    return Annonce(
        idweb=idweb,
        objet=_texte(brut.get("objet")) or "",
        acheteur=_texte(brut.get("nomacheteur")) or "",
        departements=[str(x) for x in _liste(brut.get("code_departement")) if x],
        nature=_texte(brut.get("nature")) or "",
        date_parution=parution,
        date_limite=date_limite,
        descripteurs=[str(x) for x in _liste(brut.get("descripteur_libelle")) if x],
        lots=lots,
        lien_consultation=_lien(donnees),
        montant_estime=montant,
        annonces_liees=liees,
    )
