"""Normalisation commune du texte français : minuscules, sans accents, pluriels tolérés."""

import re
import unicodedata


def mots(texte: str) -> list[str]:
    """Mots du texte en minuscules, sans accents ni ponctuation, sans « s » ou « x » final."""
    sans_accents = unicodedata.normalize("NFKD", texte.casefold())
    sans_accents = "".join(c for c in sans_accents if not unicodedata.combining(c))
    return [m.rstrip("sx") or m for m in re.sub(r"[^a-z0-9]+", " ", sans_accents).split()]


# Coordonnées de tiers (architectes, bureaux d'études, agents de l'acheteur) trouvées dans les pièces : masquées
# dans tout ce qui est publié (fiches de démo, résultats de mesure). Les numéros de téléphone français ont un seul
# séparateur répété (« 01 23 45 67 89 », « 01.23.45.67.89 ») : un horodatage « 01-14 11.09.51 » n'en est pas un.
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_TELEPHONE = re.compile(r"(?<![\w.,+])(?:\+33\s?(?:\(0\)\s?)?|0)[1-9](?P<s>[ .\-]?)\d{2}(?:(?P=s)\d{2}){3}(?!\d)")
# numéro annoncé par « Tél », « Fax »… et coupé en fin d'extrait (« Fax : 09 8… »)
_TELEPHONE_NOMME = re.compile(r"(?i)\b(t[ée]l(?:[ée]phone)?|fax|portable|mobile)(\s*[:.]?\s*)\+?\d[\d .\-]*\d(?=…|$)")
_SIRET = re.compile(r"(?i)\b(sire[tn])(\s*(?:n°|no)?\s*[:.]?\s*)\d(?:[  ]?\d){8,13}\b")

MASQUE_EMAIL = "[e-mail masqué]"
MASQUE_TELEPHONE = "[téléphone masqué]"
MASQUE_SIRET = "[SIRET masqué]"
MASQUE_SIREN = "[SIREN masqué]"


def masquer_contacts(texte: str) -> str:
    """Remplace les e-mails, numéros de téléphone ou de fax, SIRET et SIREN par un repère neutre."""
    texte = _EMAIL.sub(MASQUE_EMAIL, texte)
    texte = _SIRET.sub(lambda m: m.group(1) + m.group(2)
                       + (MASQUE_SIRET if m.group(1).lower() == "siret" else MASQUE_SIREN), texte)
    texte = _TELEPHONE.sub(MASQUE_TELEPHONE, texte)
    return _TELEPHONE_NOMME.sub(lambda m: m.group(1) + m.group(2) + MASQUE_TELEPHONE, texte)


def masquer_tout(valeur):
    """`masquer_contacts` sur chaque chaîne d'une structure JSON."""
    if isinstance(valeur, str):
        return masquer_contacts(valeur)
    if isinstance(valeur, list):
        return [masquer_tout(v) for v in valeur]
    if isinstance(valeur, dict):
        return {k: masquer_tout(v) for k, v in valeur.items()}
    return valeur
