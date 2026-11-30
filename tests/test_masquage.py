"""Coordonnées de tiers masquées dans ce qui est publié (fiches de démo, résultats de mesure)."""

import re
from pathlib import Path

from agent_ao.demo import couper
from agent_ao.texte import masquer_contacts, masquer_tout

RACINE = Path(__file__).resolve().parents[1]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
TELEPHONE = re.compile(r"(?<![\w.,+])(?:\+33\s?|0)[1-9](?P<s>[ .\-]?)\d{2}(?:(?P=s)\d{2}){3}(?!\d)")
SIRET = re.compile(r"(?i)\bsire[tn]\s*(?:n°)?\s*[:.]?\s*\d")


def test_masquer_email_telephone_siret():
    t = ("ATELIER EXEMPLE 75 011 PARIS T 01 23 45 67 89 agence@example.fr – Siret : 12345678900007 "
         "– Tél 09.87.65.43.21 – Fax : 09 8…")
    m = masquer_contacts(t)
    assert "agence@" not in m and "[e-mail masqué]" in m
    assert "01 23 45 67 89" not in m and "09.87.65.43.21" not in m and "[téléphone masqué]" in m
    assert "12345678900007" not in m and "Siret : [SIRET masqué]" in m
    assert m.endswith("Fax : [téléphone masqué]…")
    assert masquer_contacts("acheteur vérifié (SIREN 123456782)") == "acheteur vérifié (SIREN [SIREN masqué])"
    assert masquer_contacts("+33 1 23 45 67 89") == "[téléphone masqué]"


def test_masquage_sans_faux_positif():
    for t in ("horodaté 2025-01-14 11.09.51", "durée 40.43803100002697 s", "le 02/02/2027 à 12h00",
              "code postal 75011, 3 200 000 €", "CPV 45310000-3", "page 0123"):
        assert masquer_contacts(t) == t


def test_couper_masque_avant_de_couper():
    texte = "x" * 290 + " Tél 01 23 45 67 89 fin"
    assert "01 23" not in couper(texte) and "01 2" not in couper(texte)
    assert masquer_tout({"a": ["contact@example.fr", 3]}) == {"a": ["[e-mail masqué]", 3]}


# Valeurs inventées pour les tests du masquage : les seules coordonnées admises dans le code et les tests.
INVENTEES = ("+33 1 23 45 67 89", "01 23 45 67 89", "01.23.45.67.89", "09.87.65.43.21",
             "Siret : 12345678900007", "SIREN 123456782", "agence@example.fr", "contact@example.fr")
EXTENSIONS_TEXTE = {".py", ".json", ".md", ".txt", ".csv", ".xml", ".html", ".toml", ".yaml"}


def _fichiers_publies():
    yield from (RACINE / "data" / "demo").glob("*.json")
    yield RACINE / "data" / "instantane_veille.json"
    yield from (RACINE / "evals" / "resultats").iterdir()


def _fichiers_de_code():
    for dossier in ("src", "tests", "app"):
        yield from (f for f in (RACINE / dossier).rglob("*") if f.is_file() and f.suffix in EXTENSIONS_TEXTE)


def _coordonnees(fichiers, admises=()):
    trouves = []
    for f in fichiers:
        texte = f.read_text(encoding="utf-8")
        for valeur in admises:
            texte = texte.replace(valeur, "")
        for motif in (EMAIL, TELEPHONE, SIRET):
            trouves += [f"{f.relative_to(RACINE)} : {m.group(0)}" for m in motif.finditer(texte)]
    return trouves


def test_aucune_coordonnee_de_tiers_publiee():
    trouves = _coordonnees(_fichiers_publies())
    assert not trouves, trouves


def test_aucune_coordonnee_reelle_dans_le_code_ni_les_tests():
    trouves = _coordonnees(_fichiers_de_code(), admises=INVENTEES)
    assert not trouves, trouves
