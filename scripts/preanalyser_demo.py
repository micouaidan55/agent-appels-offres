"""Prépare les dossiers de la démo : `data/demo/<idweb>.json`, lus par l'interface sans appel payant.

Pour chaque annonce choisie (`--idweb`, plusieurs fois possible), le script prend la dernière analyse finie de la
base (table `analyses`, avec son résultat après contrôles), ses étapes (table `etapes`) et l'annonce, rédige le
brouillon du mémoire technique s'il n'est pas déjà dans le fichier de démo, et écrit le tout. Aucune pièce du
dossier n'est copiée : seuls des extraits courts, coupés à 300 caractères (citations, résumés des outils).

`--evaluation` reprend, sans aucun appel, les analyses de la mesure des 10 dossiers réels : pour chaque dossier,
celle du pipeline fixe et celle de l'agent autonome (identifiants lus dans `evals/resultats/dossiers_*_final.json`,
analyses dans `data/evals_dossiers.sqlite`), avec les brouillons de mémoire déjà rédigés (table `memoires`) et
la décision attendue par la référence (`evals/dossiers.yaml`).

`--exemple` analyse d'abord le dossier d'exemple inventé (`tests/fixtures/dce_invente`) dans une base à part
(`data/demo_exemple.sqlite`), pour ne pas mêler une annonce inventée à la veille réelle.

Payant (analyse de l'exemple, mémoires) : affiche le coût estimé et s'arrête avant de dépasser --budget.
"""

import argparse
import json
import logging
import os
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.demo import bloc, derniere_analyse, fiche  # noqa: E402
from agent_ao.modeles import Analyse, Annonce, Lot  # noqa: E402

DEMO = config.DATA / "demo"
BASE_EXEMPLE = config.DATA / "demo_exemple.sqlite"
DCE_EXEMPLE = config.RACINE / "tests" / "fixtures" / "dce_invente"
IDWEB_EXEMPLE = "27-000404"  # identifiant inventé (le BOAMP n'a pas de numéros en 27-)
COUT_PAGE_ESTIME_USD = 0.006  # analyse par l'agent, au tarif de MODELE_AGENT (mesuré au Task 8, arrondi)
BASE_EVAL = config.DATA / "evals_dossiers.sqlite"
RESULTATS = config.RACINE / "evals" / "resultats"
CONFIGS_EVAL = {"fixe": "fixe_sonnet", "agent": "agent_sonnet"}  # méthode → configuration mesurée
COUT_MEMOIRE_ESTIME_USD = 0.10  # un mémoire (Sonnet, ~5 000 jetons en entrée, ~6 000 en sortie), arrondi


def annonce_exemple() -> Annonce:
    """Annonce inventée qui correspond au dossier d'exemple : même acheteur, même date de remise."""
    return Annonce(
        idweb=IDWEB_EXEMPLE,
        objet="Rénovation de l'installation électrique de l'école élémentaire Jean Moulin",
        acheteur="Commune de Villeneuve-sur-Loing", departements=["77"], nature="APPEL_OFFRE",
        date_parution=date(2026, 11, 25), date_limite=datetime(2027, 2, 2, 12, 0),
        descripteurs=["Électricité", "Rénovation"],
        lots=[Lot(numero=None, intitule="Lot unique : électricité", montant_estime=None)],
        lien_consultation=None, montant_estime=None, annonces_liees=[])


def _memoires_existantes(idweb: str) -> dict[str, dict]:
    """analyse_id → mémoire déjà dans le fichier de démo (ancien format : une analyse ; nouveau : par méthode)."""
    chemin = DEMO / f"{idweb}.json"
    if not chemin.exists():
        return {}
    ancien = json.loads(chemin.read_text(encoding="utf-8"))
    blocs = ancien.get("analyses") or {"": ancien}
    return {b.get("trace", {}).get("analyse_id"): b["memoire"] for b in blocs.values() if b.get("memoire")}


def _ecrire(contenu: dict) -> None:
    chemin = DEMO / f"{contenu['idweb']}.json"
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{contenu['idweb']} : écrit dans {chemin.relative_to(config.RACINE)} "
          f"(méthodes : {', '.join(contenu['analyses'])}).")


def _memoire_eval(bd, analyse_id: str) -> dict | None:
    ligne = bd.execute("SELECT sections_json, alertes_json, juge_json, cout_usd FROM memoires WHERE analyse_id = ?",
                       (analyse_id,)).fetchone()
    if not ligne:
        return None
    juge = json.loads(ligne[2])
    return {"sections": json.loads(ligne[0]), "alertes": json.loads(ligne[1]), "cout_usd": ligne[3],
            "juge": {"note": juge.get("note"), "informations_inventees": juge.get("informations_inventees", []),
                     "commentaire": juge.get("commentaire")}}


def importer_evaluation(base: Path = BASE_EVAL, resultats: Path = RESULTATS) -> int:
    """Une fiche par dossier mesuré, avec l'analyse de chaque méthode. Aucun appel payant."""
    import sqlite3

    import yaml

    from agent_ao.stockage import Stockage

    ids_par_methode: dict[str, dict[str, str]] = {}
    for methode, nom in CONFIGS_EVAL.items():
        fichiers = sorted(resultats.glob(f"dossiers_{nom}_*_final.json"))
        if not fichiers:
            print(f"Pas de mesure « {nom} » dans {resultats} : méthode ignorée.")
            continue
        details = json.loads(fichiers[-1].read_text(encoding="utf-8"))["details"]
        ids_par_methode[methode] = {i: d["analyse_id"] for i, d in details.items()}
    attendues = {d["idweb"]: d.get("decision_attendue")
                 for d in yaml.safe_load((config.RACINE / "evals" / "dossiers.yaml").read_text(encoding="utf-8"))
                 ["dossiers"]}
    idwebs = sorted({i for ids in ids_par_methode.values() for i in ids})
    stockage = Stockage(base)
    n = 0
    try:
        bd = stockage.bd
        if not bd.execute("SELECT 1 FROM sqlite_master WHERE name = 'memoires'").fetchone():
            bd.execute("CREATE TEMP TABLE memoires (analyse_id TEXT, sections_json TEXT, alertes_json TEXT, "
                       "juge_json TEXT, cout_usd REAL)")
        for idweb in idwebs:
            annonce = stockage.annonce(idweb)
            if annonce is None:
                print(f"{idweb} : annonce absente de {base}, ignoré.")
                continue
            blocs = []
            for methode, ids in ids_par_methode.items():
                if idweb not in ids:
                    continue
                b = bloc(bd, idweb, _memoire_eval(bd, ids[idweb]), analyse_id=ids[idweb])
                if b is None:
                    print(f"{idweb} : analyse {ids[idweb][:8]} ({methode}) absente de la base, ignorée.")
                    continue
                if b["methode"] != methode:
                    print(f"{idweb} : l'analyse {ids[idweb][:8]} n'est pas de la méthode {methode}, ignorée.")
                    continue
                blocs.append(b)
            if blocs:
                _ecrire(fiche(annonce, blocs, decision_attendue=attendues.get(idweb)))
                n += 1
    except sqlite3.Error as e:
        print(f"Base d'évaluation illisible ({e}).")
        return 1
    finally:
        stockage.close()
    print(f"{n} dossiers réels importés, sans appel payant.")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--idweb", action="append", default=[], help="annonce à copier (plusieurs fois possible)")
    p.add_argument("--exemple", action="store_true", help="analyser et copier le dossier d'exemple inventé")
    p.add_argument("--evaluation", action="store_true",
                   help="importer les analyses des 10 dossiers réels mesurés (gratuit)")
    p.add_argument("--base", type=Path, default=config.BASE, help="base SQLite des analyses réelles")
    p.add_argument("--budget", type=float, default=0.20, help="dépense maximale en dollars")
    p.add_argument("--sans-memoire", action="store_true", help="ne pas rédiger les mémoires")
    p.add_argument("--date-reference", type=date.fromisoformat, default=None,
                   help="date de l'analyse de l'exemple, AAAA-MM-JJ (par défaut aujourd'hui)")
    a = p.parse_args(argv)
    if not a.idweb and not a.exemple and not a.evaluation:
        p.error("donner au moins un --idweb, ou --exemple, ou --evaluation")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    DEMO.mkdir(parents=True, exist_ok=True)
    if a.evaluation:
        code = importer_evaluation()
        if code or not (a.idweb or a.exemple):
            return code

    from dotenv import load_dotenv

    load_dotenv(config.RACINE / ".env")
    from agent_ao.profil import charger_profil
    from agent_ao.stockage import Stockage

    # Payant seulement si une analyse de l'exemple ou un mémoire manque : le client est créé à la demande
    client = None

    def _client():
        nonlocal client
        if client is None:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise SystemExit("Clé ANTHROPIC_API_KEY absente (voir .env) : arrêt.")
            import anthropic

            client = anthropic.Anthropic()
        return client

    profil = charger_profil()
    depense = 0.0
    taches: list[tuple[Path, str, bool]] = [(a.base, i, False) for i in a.idweb]
    if a.exemple:
        from agent_ao.agent.controles import analyser_dossier
        from agent_ao.dossier.lecture import lire_dossier

        stockage = Stockage(BASE_EXEMPLE)
        try:
            stockage.enregistrer_annonce(annonce_exemple())
            if derniere_analyse(stockage.bd, IDWEB_EXEMPLE) is None:
                pages = lire_dossier(DCE_EXEMPLE)
                estime = len(pages) * COUT_PAGE_ESTIME_USD
                plafond = min(a.budget, config.MAX_COUT_DOSSIER_USD)
                print(f"Exemple inventé : {len(pages)} pages, coût estimé {estime:.4f} $ (budget {a.budget:.2f} $).")
                if estime > a.budget:
                    print("Estimation au-dessus du budget : arrêt.")
                    return 1
                analyse = analyser_dossier(IDWEB_EXEMPLE, DCE_EXEMPLE, a.date_reference or date.today(), _client(),
                                           stockage, max_cout=plafond, pages=pages)
                depense += analyse.cout_usd
                print(f"Analyse de l'exemple : {analyse.decision}, {analyse.nb_etapes} étapes, "
                      f"{analyse.cout_usd:.4f} $.")
            else:
                print("Exemple inventé : analyse déjà faite, reprise telle quelle.")
        finally:
            stockage.close()
        taches.append((BASE_EXEMPLE, IDWEB_EXEMPLE, True))

    from agent_ao.memoire import controler_memoire, rediger_memoire

    for base, idweb, exemple in taches:
        stockage = Stockage(base)
        try:
            annonce = stockage.annonce(idweb)
            ligne = derniere_analyse(stockage.bd, idweb)
            if annonce is None or ligne is None:
                print(f"{idweb} : pas d'annonce ou pas d'analyse finie dans {base}, ignoré.")
                continue
            memoire = _memoires_existantes(idweb).get(ligne["analyse_id"])
            if memoire is None and not a.sans_memoire:
                if depense + COUT_MEMOIRE_ESTIME_USD > a.budget:
                    print(f"{idweb} : mémoire non rédigé, le budget de {a.budget:.2f} $ serait dépassé "
                          f"(déjà {depense:.4f} $).")
                else:
                    analyse = Analyse.model_validate_json(ligne["resultat_json"])
                    sections, cout = rediger_memoire(analyse, profil, _client())
                    depense += cout
                    memoire = {"sections": [s.model_dump() for s in sections], "cout_usd": cout,
                               "alertes": controler_memoire(sections, profil)}
                    print(f"{idweb} : mémoire rédigé ({len(sections)} sections, {cout:.4f} $).")
            contenu = fiche(annonce, [bloc(stockage.bd, idweb, memoire, analyse_id=ligne["analyse_id"])],
                            exemple=exemple)
        finally:
            stockage.close()
        _ecrire(contenu)
    print(f"Dépense de ce passage : {depense:.4f} $.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
