"""Liste des annonces candidates pour le jeu des 10 DCE (Task 12).

Garde les annonces de la base qui sont du métier (filtre du code à leur date de parution ; un montant
hors fourchette est gardé à part, le jeu en demande un), qui ont un lien de consultation et dont la date
limite laisse au moins --marge jours pour télécharger le DCE. Note par Haiku celles qui n'ont pas encore de
note (payant : coût estimé affiché, arrêt au-delà de --budget). Relit le texte de l'avis au BOAMP
(gratuit) pour repérer une visite. Affiche un tableau des --nombre meilleures.
"""

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.modeles import Annonce  # noqa: E402

# Plateformes connues : nom et accès au DCE (ce que l'on sait en général, à confirmer au téléchargement)
PLATEFORMES = {
    "marches-publics.gouv.fr": ("PLACE (État)", "sans compte : identification facultative"),
    "maximilien.fr": ("Maximilien", "sans compte : identification facultative"),
    "achatpublic.com": ("achatpublic", "compte gratuit conseillé, accès anonyme parfois proposé"),
    "marches-publics.info": ("AWS (marches-publics.info)", "sans compte : identification facultative"),
    "e-marchespublics.com": ("e-marchespublics", "compte gratuit demandé"),
    "marches-securises.fr": ("marches-securises", "compte gratuit demandé"),
}

RE_VISITE = re.compile(r"visite", re.IGNORECASE)
RE_OBLIGATOIRE = re.compile(r"obligatoire|imp[ée]rative|exig[ée]e|sous peine", re.IGNORECASE)
RE_FACULTATIVE = re.compile(r"facultative|conseill[ée]e|recommand[ée]e|non obligatoire|libre", re.IGNORECASE)
FENETRE_VISITE = 120  # caractères autour du mot « visite »


def plateforme(url: str | None) -> tuple[str, str]:
    """(nom de la plateforme, accès au DCE) d'après le domaine du lien ; domaine brut si inconnue."""
    if not url:
        return "", ""
    domaine = (urlparse(url).hostname or "").lower()
    for cle, valeurs in PLATEFORMES.items():
        if domaine == cle or domaine.endswith("." + cle):
            return valeurs
    return domaine, "inconnu"


def mention_visite(texte: str) -> str:
    """« obligatoire », « facultative », « mentionnée » ou « » selon ce que l'avis dit d'une visite."""
    statut = ""
    for m in RE_VISITE.finditer(texte):
        autour = texte[max(0, m.start() - FENETRE_VISITE): m.end() + FENETRE_VISITE]
        if RE_FACULTATIVE.search(autour):
            statut = statut or "facultative"
        elif RE_OBLIGATOIRE.search(autour):
            return "obligatoire"
        else:
            statut = statut or "mentionnée"
    return statut


def jours_restants(a: Annonce, date_jour: date) -> int | None:
    return None if a.date_limite is None else (a.date_limite.date() - date_jour).days


def montant_lisible(a: Annonce) -> str:
    montants = [lot.montant_estime for lot in a.lots if lot.montant_estime]
    if a.montant_estime:
        return f"{a.montant_estime:,.0f} €".replace(",", " ")
    if montants:
        return f"{sum(montants):,.0f} € (somme des lots)".replace(",", " ")
    return "non précisé"


def textes_avis(idwebs: list[str]) -> dict[str, str]:
    """Texte brut (JSON) de chaque avis, relu au BOAMP. Gratuit ; vide si le BOAMP ne répond pas."""
    import httpx

    from agent_ao.veille.boamp import URL_BOAMP

    textes: dict[str, str] = {}
    with httpx.Client(timeout=60) as c:
        for i in range(0, len(idwebs), 50):
            paquet = idwebs[i:i + 50]
            cond = " or ".join(f"idweb='{x}'" for x in paquet)
            try:
                rep = c.get(URL_BOAMP, params={"where": cond, "select": "idweb,donnees", "limit": 100})
                rep.raise_for_status()
                for r in rep.json().get("results", []):
                    d = r.get("donnees")
                    textes[r["idweb"]] = d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)
            except (httpx.HTTPError, ValueError, KeyError) as e:
                print(f"BOAMP indisponible pour la relecture des avis ({e}) : visites non repérées.")
                return textes
    return textes


def main(argv=None) -> int:
    from agent_ao.profil import charger_profil
    from agent_ao.stockage import Stockage
    from agent_ao.veille.filtre import filtrer
    from agent_ao.veille.notation import RAISON_IMPOSSIBLE, noter
    from agent_ao.veille.veille import COUT_NOTE_ESTIME_USD

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--budget", type=float, default=0.05, help="dépense maximale en dollars")
    p.add_argument("--nombre", type=int, default=25, help="nombre de candidats affichés")
    p.add_argument("--marge", type=int, default=3, help="jours minimum avant la date limite")
    a = p.parse_args(argv)

    aujourd_hui, profil = date.today(), charger_profil()
    stockage = Stockage(config.BASE)
    candidats: list[tuple[Annonce, str]] = []
    for ann in stockage.annonces_depuis(date(2000, 1, 1)):
        garde, raison = filtrer(ann, profil, ann.date_parution)
        if not garde and raison != "montant_hors_fourchette":
            continue
        reste = jours_restants(ann, aujourd_hui)
        if not ann.lien_consultation or reste is None or reste < a.marge:
            continue
        candidats.append((ann, raison))

    a_noter = [ann for ann, _ in candidats if stockage.note(ann.idweb) is None]
    estime = len(a_noter) * COUT_NOTE_ESTIME_USD
    print(f"{len(candidats)} annonces candidates, {len(a_noter)} à noter, coût estimé {estime:.4f} $ "
          f"(budget {a.budget:.2f} $).")
    if a_noter and estime > a.budget:
        print("Estimation au-dessus du budget : arrêt.")
        return 1
    depense = 0.0
    if a_noter:
        from dotenv import load_dotenv

        load_dotenv(config.RACINE / ".env")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("Clé ANTHROPIC_API_KEY absente (voir .env) : notation impossible.")
            return 1
        import anthropic

        client = anthropic.Anthropic()
        for ann in a_noter:
            if depense >= a.budget:
                print("Budget atteint : les annonces restantes ne sont pas notées.")
                break
            n = noter(ann, profil, ann.date_parution, client)
            depense += n.cout_usd
            if n.raisons != [RAISON_IMPOSSIBLE]:
                stockage.enregistrer_note(n)
    print(f"Coût réel de la notation : {depense:.4f} $.")

    notees = [(ann, r, stockage.note(ann.idweb)) for ann, r in candidats]
    notees = sorted((x for x in notees if x[2] is not None), key=lambda x: -x[2].note)[:a.nombre]
    textes = textes_avis([ann.idweb for ann, _, _ in notees])

    print("\n| note | idweb | objet | acheteur | dép. | lots | montant | visite | date limite | plateforme | accès |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for ann, raison, n in notees:
        nom, acces = plateforme(ann.lien_consultation)
        lots = f"{len(ann.lots)} lots" if len(ann.lots) > 1 else "lot unique"
        montant = montant_lisible(ann) + (" (hors fourchette)" if raison else "")
        visite = mention_visite(textes.get(ann.idweb, "")) or "-"
        objet = " ".join(ann.objet.split())[:90]
        print(f"| {n.note} | {ann.idweb} | {objet} | {ann.acheteur[:40]} | {','.join(ann.departements)} | "
              f"{lots} | {montant} | {visite} | {ann.date_limite:%d/%m/%Y} | {nom} | {acces} |")
    print("\nLiens :")
    for ann, _, n in notees:
        print(f"- {ann.idweb} : {ann.lien_consultation}  (lot visé : {n.lot_vise or '-'} ; "
              f"{' / '.join(n.raisons)[:160]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
