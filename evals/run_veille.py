"""Mesure de la veille sur le jeu evals/annonces.yaml : filtre du code puis note de Haiku.
Payant : affiche le coût estimé et s'arrête au-delà de --budget. Refuse de tourner tant que Michael
n'a pas validé toutes les entrées du jeu (valide_par_michael: true)."""

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "src"))

import yaml  # noqa: E402

from agent_ao import config  # noqa: E402
from agent_ao.modeles import Annonce  # noqa: E402
from agent_ao.profil import Profil, charger_profil  # noqa: E402
from agent_ao.stockage import Stockage  # noqa: E402
from agent_ao.veille.filtre import filtrer  # noqa: E402
from agent_ao.veille.notation import RAISON_IMPOSSIBLE, noter  # noqa: E402
from agent_ao.veille.veille import COUT_NOTE_ESTIME_USD  # noqa: E402
from evals.metriques import ResultatVeille, mesurer_veille  # noqa: E402

JEU = RACINE / "evals" / "annonces.yaml"
CONTENU = RACINE / "evals" / "annonces_contenu.json"
SORTIE = RACINE / "evals" / "resultats"
OBJECTIFS = {"rappel": 0.95, "precision": 0.70, "lot_correct": 0.90}
OBJECTIF_COUT_JOUR = 0.05


JEUX = {"reglage": (JEU, CONTENU),
        "controle": (RACINE / "evals" / "annonces_controle.yaml", RACINE / "evals" / "annonces_controle_contenu.json")}


def chemins_jeu(nom: str) -> tuple[Path, Path]:
    """Jeu et contenu figé d'un jeu nommé : « reglage » (les 62 du réglage) ou « controle » (jeu à part)."""
    return JEUX[nom]


def charger_jeu(chemin: Path) -> dict:
    return yaml.safe_load(Path(chemin).read_text(encoding="utf-8"))


def non_validees(jeu: dict) -> list[str]:
    return [e["idweb"] for e in jeu["annonces"] if e.get("valide_par_michael") is not True]


def charger_contenu(chemin: Path) -> dict[str, Annonce]:
    return {d["idweb"]: Annonce(**d) for d in json.loads(Path(chemin).read_text(encoding="utf-8"))}


def gardees_par_jour(base: Path, profil: Profil, date_reference: date, jours: int = 30) -> float | None:
    """Annonces gardées par le filtre le jour de leur parution, en moyenne par jour de parution,
    sur les `jours` jours avant `date_reference`. None si la base locale est absente."""
    if not Path(base).exists():
        return None
    s = Stockage(base)
    try:
        par_jour: dict[date, int] = defaultdict(int)
        for a in s.annonces_depuis(date_reference - timedelta(days=jours)):
            par_jour[a.date_parution] += int(filtrer(a, profil, a.date_parution)[0])
    finally:
        s.close()
    return sum(par_jour.values()) / len(par_jour) if par_jour else None


def _pct(x: float | None) -> str:
    return "–" if x is None else f"{x * 100:.0f} %"


def rapport(m: dict, jeu: dict, resultats: dict[str, ResultatVeille], annonces: dict[str, Annonce],
            seuil: int, par_jour: float | None, echecs: int, non_notees: int = 0,
            par_seuil: dict[int, dict] | None = None) -> str:
    entrees = {e["idweb"]: e for e in jeu["annonces"]}

    def ligne(i):
        r, e = resultats[i], entrees[i]
        note = "filtre" if not r.garde else ("non notée" if r.note is None else str(r.note))
        return (f"| {i} | {annonces[i].objet[:70]} | {note} | {r.lot_vise or '–'} | "
                f"{e.get('lot_attendu') or '–'} | {e.get('piege') or ''} |")

    entete = "| Annonce | Objet | Note | Lot visé | Lot attendu | Piège |\n|---|---|---|---|---|---|"
    lignes = [f"# Mesure de la veille du {date.today().strftime('%d/%m/%Y')}", ""]
    if non_notees:
        lignes += [f"**PARTIEL** : budget atteint, {non_notees} annonce(s) gardée(s) non notée(s) "
                   "(comptées comme non retenues).", ""]
    lignes += [
         f"Jeu : {len(entrees)} annonces, dont {m['nb_pertinentes']} pertinentes ; date de référence = la date "
         f"de parution de chaque annonce (spec §10) ; collecte du {jeu.get('collecte', '?')} ; "
         f"modèle {config.MODELE_VEILLE} ; seuil de note {seuil}.", "",
         "| Mesure | Résultat | Objectif |", "|---|---|---|",
         f"| Rappel | {_pct(m['rappel'])} | ≥ {_pct(OBJECTIFS['rappel'])} |",
         f"| Précision | {_pct(m['precision'])} | ≥ {_pct(OBJECTIFS['precision'])} |",
         f"| Lot correct | {_pct(m['lot_correct'])} | ≥ {_pct(OBJECTIFS['lot_correct'])} |",
         f"| Coût par jour | {m['cout_par_jour']:.4f} $ | ≤ {OBJECTIF_COUT_JOUR:.2f} $ |", "",
         "Selon le seuil de note (mêmes notes) :", "",
         "| Seuil | Rappel | Précision | Lot correct |", "|---|---|---|---|",
         *[f"| Seuil {s} | {_pct(x['rappel'])} | {_pct(x['precision'])} | {_pct(x['lot_correct'])} |"
           for s, x in sorted((par_seuil or {seuil: m}).items())], "",
         f"Coût de cette mesure : {m['cout_total']:.4f} $ pour {m['nb_notees']} annonces notées "
         f"({echecs} « note impossible »). "
         + (f"Coût par jour = coût moyen d'une note × {par_jour:.1f} annonces gardées par jour dans la base."
            if par_jour is not None else "Coût par jour = coût total / jours de parution (base absente)."),
         "", f"## Pertinentes ratées : {len(m['manquees'])}",
         f"Dont écartées par le filtre du code : {len(m['ecartees_par_filtre'])}.", "", entete]
    lignes += [ligne(i) for i in m["manquees"]]
    lignes += ["", f"## Proposées à tort : {len(m['faux_positifs'])}", "", entete]
    lignes += [ligne(i) for i in m["faux_positifs"]]
    lignes += ["", f"## Mauvais lot : {len(m['lots_faux'])}", "", entete]
    lignes += [ligne(i) for i in m["lots_faux"]]
    lignes += ["", "## Toutes les annonces", "", entete]
    lignes += [ligne(i) for i in entrees]
    return "\n".join(lignes) + "\n"


def main(argv=None, client=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--budget", type=float, default=0.30, help="dépense maximale en dollars")
    p.add_argument("--seuil", type=int, default=config.SEUIL_NOTE, help="note minimale pour retenir")
    p.add_argument("--jeu", default="reglage", help="« reglage », « controle » ou le chemin d'un jeu YAML")
    p.add_argument("--contenu", type=Path, default=None, help="contenu figé (par défaut, celui du jeu)")
    p.add_argument("--sortie", type=Path, default=SORTIE)
    p.add_argument("--base", type=Path, default=config.BASE, help="base locale, pour le volume par jour")
    p.add_argument("--suffixe", default="", help="ajouté au nom du rapport (ex. essai1)")
    a = p.parse_args(argv)
    if a.jeu in JEUX:
        a.jeu, contenu_defaut = chemins_jeu(a.jeu)
    else:
        a.jeu, contenu_defaut = Path(a.jeu), CONTENU
    a.contenu = a.contenu or contenu_defaut

    jeu = charger_jeu(a.jeu)
    manque = non_validees(jeu)
    if manque:
        print(f"Jeu non validé par Michael : {len(manque)} entrées sur {len(jeu['annonces'])} "
              f"ont valide_par_michael: false (par exemple {', '.join(manque[:5])}). Arrêt, aucun appel payant.")
        return 1
    if client is None:
        from dotenv import load_dotenv

        load_dotenv(config.RACINE / ".env")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("Clé ANTHROPIC_API_KEY absente (voir .env) : mesure impossible.")
            return 1
        import anthropic
        client = anthropic.Anthropic()

    # « Aujourd'hui » de l'évaluation : la date de parution de chaque annonce (spec §10)
    profil, annonces = charger_profil(), charger_contenu(a.contenu)
    gardes = {e["idweb"]: filtrer(annonces[e["idweb"]], profil, annonces[e["idweb"]].date_parution)[0]
              for e in jeu["annonces"]}
    nb = sum(gardes.values())
    estime = nb * COUT_NOTE_ESTIME_USD
    print(f"{nb} annonces à noter sur {len(gardes)}, coût estimé {estime:.4f} $ (budget {a.budget:.2f} $).")
    if estime > a.budget:
        print("Estimation au-dessus du budget : arrêt.")
        return 1

    resultats, depense, echecs, non_notees = {}, 0.0, 0, 0
    for idweb, garde in gardes.items():
        ann = annonces[idweb]
        if not garde or depense >= a.budget:
            # Budget atteint : les annonces gardées restantes ne sont pas notées (rapport partiel)
            non_notees += garde
            resultats[idweb] = ResultatVeille(idweb, garde, None, None, 0.0, ann.date_parution)
            continue
        n = noter(ann, profil, ann.date_parution, client)
        depense += n.cout_usd
        echecs += n.raisons == [RAISON_IMPOSSIBLE]
        resultats[idweb] = ResultatVeille(idweb, True, n.note, n.lot_vise, n.cout_usd, ann.date_parution)

    collecte = jeu.get("collecte")
    collecte = date.fromisoformat(collecte) if isinstance(collecte, str) else collecte
    par_jour = gardees_par_jour(a.base, profil, collecte or max(x.date_parution for x in annonces.values()))
    lots = {i: x.lots for i, x in annonces.items()}
    par_seuil = {s: mesurer_veille(list(resultats.values()), jeu["annonces"], s, gardees_par_jour=par_jour,
                                   lots=lots) for s in sorted({a.seuil, 40, 50})}
    m = par_seuil[a.seuil]
    a.sortie.mkdir(parents=True, exist_ok=True)
    chemin = a.sortie / f"veille_{date.today().isoformat()}{'_' + a.suffixe if a.suffixe else ''}.md"
    chemin.write_text(rapport(m, jeu, resultats, annonces, a.seuil, par_jour, echecs, non_notees, par_seuil),
                      encoding="utf-8")
    # Réponses brutes, pour recalculer les mesures sans nouvel appel
    chemin.with_suffix(".json").write_text(json.dumps(
        {i: {"garde": r.garde, "note": r.note, "lot_vise": r.lot_vise, "cout_usd": r.cout_usd}
         for i, r in resultats.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    if non_notees:
        print(f"Budget de {a.budget:.2f} $ atteint avant la fin : mesure partielle ({non_notees} non notées). "
              f"Dépensé : {depense:.4f} $. Rapport partiel : {chemin}")
        return 1
    print(f"Rappel {_pct(m['rappel'])}, précision {_pct(m['precision'])}, lot correct {_pct(m['lot_correct'])}, "
          f"{m['cout_par_jour']:.4f} $ par jour. Dépensé : {depense:.4f} $. Rapport : {chemin}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
