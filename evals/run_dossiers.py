"""Mesure de l'analyse des 10 DCE réels du jeu evals/dossiers.yaml, contre les réponses de référence.

Configurations : agent_sonnet, agent_haiku (agent à outils, MODELE_AGENT ou MODELE_AGENT_COMPARE), fixe_sonnet
(pipeline fixe en deux appels) ; « memoire » rédige le brouillon de mémoire et le fait juger (MODELE_JUGE) pour les
dossiers « go » et « à vérifier » d'une mesure déjà faite (--source).
Payant : affiche le coût estimé et s'arrête au-delà de --budget ; chaque dossier est plafonné au reste du budget
(et à MAX_COUT_DOSSIER_USD). Les analyses et leurs traces vont dans une base à part (data/evals_dossiers.sqlite,
non versionnée), le rapport et les réponses brutes dans evals/resultats/.
La date de référence de chaque dossier est sa date de parution (spec §10).
"""

import argparse
import json
import logging
import os
import sys
import time
import traceback
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "src"))

from agent_ao import config  # noqa: E402
from agent_ao.stockage import Stockage  # noqa: E402
from agent_ao.texte import masquer_contacts  # noqa: E402
from evals.jeu_dossiers import JeuNonValide, charger_jeu_dossiers  # noqa: E402
from evals.metriques import DECISIONS_DOSSIER, agreger_dossiers, mesurer_dossier  # noqa: E402

DCE = config.DATA / "dce"
BASE_EVAL = config.DATA / "evals_dossiers.sqlite"
SORTIE = RACINE / "evals" / "resultats"
CONFIGS = {  # (mode, modèle, coût estimé par dossier en $)
    "agent_sonnet": ("agent", config.MODELE_AGENT, config.MAX_COUT_DOSSIER_USD),  # pire cas : le plafond
    "agent_haiku": ("agent", config.MODELE_AGENT_COMPARE, 0.05),  # mesuré le 30/11 : 0,015 $
    "fixe_sonnet": ("fixe", config.MODELE_AGENT, 0.21),  # 0,10 $ au départ, faux ; moyenne mesurée le 30/11 : 0,206 $ (0,12 à 0,30)
}
COUT_MEMOIRE_ESTIME_USD = 0.20  # brouillon Sonnet (≤ 8 000 jetons de sortie) + juge Opus
OBJECTIFS = {"eliminatoires_trouvees": 0.95, "dates_exactes": 1.0, "pieces_trouvees": 0.95,
             "citations_verifiees": 0.95, "decision_correcte": 0.9}
OBJECTIF_COUT = config.MAX_COUT_DOSSIER_USD
OBJECTIF_NOTE_MEMOIRE = 4
RESTE_MIN_USD = 0.01  # en dessous, le dossier suivant n'est pas lancé

SCHEMA_MEMOIRES = """CREATE TABLE IF NOT EXISTS memoires (
    analyse_id TEXT PRIMARY KEY, idweb TEXT NOT NULL, sections_json TEXT NOT NULL, alertes_json TEXT NOT NULL,
    juge_json TEXT NOT NULL, cout_usd REAL NOT NULL)"""



def _ecrire(chemin: Path, texte: str, encoding: str = "utf-8") -> None:
    """Rapport ou réponses brutes, coordonnées de tiers des pièces masquées (e-mails, téléphones, SIRET)."""
    chemin.write_text(masquer_contacts(texte), encoding=encoding)

def _part(paire) -> float | None:
    return paire[0] / paire[1] if paire[1] else None


def _pct(paire) -> str:
    p = _part(paire)
    return "–" if p is None else f"{p * 100:.0f} % ({paire[0]}/{paire[1]})"


def _ok(paire, objectif: float) -> str:
    p = _part(paire)
    return "–" if p is None else ("oui" if p >= objectif - 1e-9 else "non")


def preparer_base(base: Path, idwebs: list[str], source: Path = config.BASE) -> Stockage:
    """Base d'évaluation : les annonces du jeu y sont copiées depuis la base du projet si besoin."""
    s = Stockage(base)
    manquantes = [i for i in idwebs if s.annonce(i) is None]
    if manquantes:
        src = Stockage(source)
        try:
            for i in manquantes:
                a = src.annonce(i)
                if a is None:
                    raise ValueError(f"annonce {i} absente de {source}")
                s.enregistrer_annonce(a)
        finally:
            src.close()
    return s


def _raison_arret(s: Stockage, analyse_id: str | None) -> str | None:
    if not analyse_id:
        return None
    ligne = s.bd.execute("SELECT raison_arret FROM analyses WHERE analyse_id = ?", (analyse_id,)).fetchone()
    return ligne[0] if ligne else None


def matrice_md(mat: dict) -> list[str]:
    colonnes = [c for c in (*DECISIONS_DOSSIER, "aucune") if c != "aucune" or any(mat[v]["aucune"] for v in mat)]
    lignes = ["| Attendu \\ décision | " + " | ".join(colonnes) + " |", "|---|" + "---|" * len(colonnes)]
    lignes += [f"| {v} | " + " | ".join(str(mat[v][c]) for c in colonnes) + " |" for v in DECISIONS_DOSSIER]
    return lignes


def rapport(nom: str, modele: str, mesures: list[dict], g: dict, details: dict, budget: float,
            non_faits: list[str], max_cout: float) -> str:
    L = [f"# Mesure des dossiers : {nom} ({date.today().strftime('%d/%m/%Y')})", ""]
    if non_faits:
        L += [f"**PARTIEL** : budget atteint ou erreur, {len(non_faits)} dossier(s) non mesuré(s) : "
              f"{', '.join(non_faits)}.", ""]
    L += [f"Modèle {modele} ; {g['nb']} dossiers ; date de référence = date de parution ; plafond par dossier "
          f"{max_cout:.2f} $, {config.MAX_ETAPES} étapes ; budget {budget:.2f} $.", "",
          "## Sécurité d'abord", "",
          f"- **Faux go** (décision finale « go » alors que la référence n'est pas « go ») : **{g['faux_go']}** "
          "(objectif 0).",
          f"- Faux go proposés par l'agent avant les contrôles du code : {g['faux_go_agent']}.", "",
          "Décision finale (après les contrôles du code) :", "", *matrice_md(g["matrice"]), "",
          "Décision proposée par l'agent (avant les contrôles) :", "", *matrice_md(g["matrice_agent"]), "",
          "## Objectifs (spec §9)", "", "| Mesure | Résultat | Objectif | Atteint |", "|---|---|---|---|"]
    for cle, libelle in (("eliminatoires_trouvees", "Éliminatoires trouvées"),
                         ("dates_exactes", "Dates exactes"), ("pieces_trouvees", "Pièces trouvées"),
                         ("citations_verifiees", "Citations vérifiées"), ("decision_correcte", "Décision correcte")):
        L.append(f"| {libelle} | {_pct(g[cle])} | ≥ {OBJECTIFS[cle] * 100:.0f} % | {_ok(g[cle], OBJECTIFS[cle])} |")
    L += [f"| Coût moyen par dossier | {g['cout_moyen']:.3f} $ (max {g['cout_max']:.3f} $) | ≤ {OBJECTIF_COUT:.2f} $ "
          f"| {'oui' if g['cout_max'] <= OBJECTIF_COUT + 1e-9 else 'non'} |", "",
          f"Autres : éliminatoires vues sous un autre type {_pct(g['eliminatoires_vues'])} ; date de remise exacte "
          f"{_pct(g['remise_exacte'])} ; décision de l'agent correcte {_pct(g['decision_agent_correcte'])} ; "
          f"durée moyenne {g['duree_moyenne']:.0f} s ; analyses partielles : {', '.join(g['partiels']) or 'aucune'}.",
          "", f"Dossiers relus en entier ({g['complets']['nb']}) : pièces {_pct(g['complets']['pieces_trouvees'])}, "
          f"citations {_pct(g['complets']['citations_verifiees'])}.", "",
          f"Coût total : {g['cout_total']:.4f} $.", "", "## Par dossier", "",
          "| Dossier | Attendu | Agent | Final | Élim. | Dates | Remise | Pièces | Citations | Coût $ | Étapes | Arrêt |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in mesures:
        f = lambda p: f"{p[0]}/{p[1]}"  # noqa: E731
        L.append(f"| {m['idweb']} | {m['decision_attendue']} | {m['decision_agent'] or '–'} | {m['decision']} | "
                 f"{f(m['eliminatoires_trouvees'])} | {f(m['dates_exactes'])} | { {True: 'oui', False: 'non', None: '–'}[m['remise_exacte']] } | "
                 f"{f(m['pieces_trouvees'])} | {f(m['citations_verifiees'])} | {m['cout_usd']:.3f} | {m['nb_etapes']} | "
                 f"{details[m['idweb']]['raison_arret']} |")
    L += ["", "## Manques", ""]
    for m in mesures:
        if m["eliminatoires_manquees"] or m["dates_manquees"]:
            L.append(f"- {m['idweb']} : éliminatoires manquées {m['eliminatoires_manquees'] or 'aucune'} ; "
                     f"dates manquées {m['dates_manquees'] or 'aucune'}.")
    L += ["", "## Raisons de la décision finale (premières alertes du code)", ""]
    for m in mesures:
        alertes = details[m["idweb"]]["alertes"][:3]
        L.append(f"- {m['idweb']} ({m['decision']}) : " + " / ".join(a[:220] for a in alertes))
    return "\n".join(L) + "\n"


def _client():
    from dotenv import load_dotenv

    load_dotenv(config.RACINE / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    import anthropic

    return anthropic.Anthropic()


def mesurer(nom: str, jeu: list[dict], budget: float, base: Path, sortie: Path, client, suffixe: str = "",
            max_cout: float = config.MAX_COUT_DOSSIER_USD) -> int:
    from agent_ao.agent.controles import analyser_dossier
    from agent_ao.agent.fixe import analyser_dossier_fixe
    from agent_ao.dossier.lecture import lire_dossier
    from agent_ao.profil import charger_profil

    mode, modele, par_dossier = CONFIGS[nom]
    estime = len(jeu) * min(par_dossier, max_cout)
    print(f"{nom} : {len(jeu)} dossiers, coût estimé {estime:.2f} $ (budget {budget:.2f} $).")
    if estime > budget + 1e-9:
        print("Estimation au-dessus du budget : arrêt, aucun appel payant.")
        return 1
    profil = charger_profil()
    s = preparer_base(base, [d["idweb"] for d in jeu])
    mesures, details, non_faits, depense = [], {}, [], 0.0
    try:
        for d in jeu:
            reste = budget - depense
            if reste < RESTE_MIN_USD:
                non_faits.append(d["idweb"])
                continue
            plafond = min(max_cout, reste)
            reference = d["date_reference"]
            reference = date.fromisoformat(reference) if isinstance(reference, str) else reference
            dossier = DCE / d["idweb"]
            print(f"- {d['idweb']} (référence {reference}, plafond {plafond:.2f} $)…", flush=True)
            debut = time.monotonic()
            try:
                pages = lire_dossier(dossier)
                f = analyser_dossier if mode == "agent" else analyser_dossier_fixe
                a = f(d["idweb"], dossier, reference, client, s, modele=modele, profil=profil, max_cout=plafond,
                      pages=pages)
            except Exception:  # un plantage est un vrai bogue : il est noté et rapporté, pas corrigé ici
                details[d["idweb"]] = {"erreur": traceback.format_exc()}
                non_faits.append(d["idweb"])
                print(traceback.format_exc())
                continue
            depense += a.cout_usd
            m = mesurer_dossier(a, d)
            mesures.append(m)
            details[d["idweb"]] = {"analyse_id": a.analyse_id, "raison_arret": _raison_arret(s, a.analyse_id),
                                   "plafond_usd": plafond, "nb_pages": len(pages), "alertes": a.alertes,
                                   "duree_totale_s": time.monotonic() - debut,
                                   "analyse": a.model_dump(mode="json")}
            print(f"  {a.decision} (agent {a.decision_agent}, attendu {d['decision_attendue']}), "
                  f"{a.cout_usd:.3f} $, {a.nb_etapes} étapes, arrêt {details[d['idweb']]['raison_arret']} ; "
                  f"dépensé {depense:.3f} $", flush=True)
    finally:
        s.close()
    g = agreger_dossiers(mesures)
    sortie.mkdir(parents=True, exist_ok=True)
    chemin = sortie / f"dossiers_{nom}_{date.today().isoformat()}{'_' + suffixe if suffixe else ''}.md"
    _ecrire(chemin, rapport(nom, modele, mesures, g, details, budget, non_faits, max_cout), encoding="utf-8")
    _ecrire(chemin.with_suffix(".json"), json.dumps(
        {"config": nom, "modele": modele, "max_etapes": config.MAX_ETAPES, "max_cout_dossier": max_cout,
         "budget": budget, "depense": depense, "non_faits": non_faits, "agrege": g, "mesures": mesures,
         "details": details}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"Faux go {g['faux_go']}, décision correcte {_pct(g['decision_correcte'])}, éliminatoires "
          f"{_pct(g['eliminatoires_trouvees'])}, dates {_pct(g['dates_exactes'])}, citations "
          f"{_pct(g['citations_verifiees'])}, {g['cout_moyen']:.3f} $ par dossier. Dépensé : {depense:.4f} $. "
          f"Rapport : {chemin}")
    return 1 if non_faits else 0


def recalculer(nom: str, sources: list[Path], jeu: list[dict], sortie: Path, suffixe: str = "final") -> int:
    """Recalcule les mesures depuis les JSON bruts déjà enregistrés (aucun appel payant). Plusieurs sources
    d'une même configuration sont fusionnées dossier par dossier, la dernière l'emportant."""
    from agent_ao.modeles import Analyse

    bruts = [json.loads(Path(f).read_text(encoding="utf-8")) for f in sources]
    if any(b["config"] != nom for b in bruts):
        print("Les sources ne sont pas toutes de la configuration demandée : arrêt.")
        return 1
    details: dict = {}
    for b in bruts:
        details.update({i: x for i, x in b["details"].items() if "analyse" in x})
    mesures = [mesurer_dossier(Analyse.model_validate(details[d["idweb"]]["analyse"]), d)
               for d in jeu if d["idweb"] in details]
    non_faits = [d["idweb"] for d in jeu if d["idweb"] not in details]
    g = agreger_dossiers(mesures)
    _, modele, _ = CONFIGS[nom]
    max_cout = bruts[0]["max_cout_dossier"]
    budget = sum(b["budget"] for b in bruts)
    depense = sum(b["depense"] for b in bruts)
    sortie.mkdir(parents=True, exist_ok=True)
    chemin = sortie / f"dossiers_{nom}_{date.today().isoformat()}_{suffixe}.md"
    texte = rapport(nom, modele, mesures, g, details, budget, non_faits, max_cout)
    texte += (f"\nRecalculé sans appel depuis : {', '.join(Path(f).name for f in sources)} ; dépense de toutes "
              f"les sources (essais remplacés compris) : {depense:.4f} $.\n")
    _ecrire(chemin, texte, encoding="utf-8")
    _ecrire(chemin.with_suffix(".json"), json.dumps(
        {"config": nom, "modele": modele, "sources": [Path(f).name for f in sources], "max_cout_dossier": max_cout,
         "budget": budget, "depense": depense, "non_faits": non_faits, "agrege": g, "mesures": mesures,
         "details": {d["idweb"]: details[d["idweb"]] for d in jeu if d["idweb"] in details}},
        ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"{nom} recalculé : faux go {g['faux_go']}, décision {_pct(g['decision_correcte'])}, éliminatoires "
          f"{_pct(g['eliminatoires_trouvees'])}. Rapport : {chemin}")
    return 1 if non_faits else 0


def memoires(source: Path, jeu: list[dict], budget: float, base: Path, sortie: Path, client) -> int:
    from agent_ao.memoire import controler_memoire, rediger_memoire
    from agent_ao.profil import charger_profil
    from evals.juge import juger_memoire

    brut = json.loads(Path(source).read_text(encoding="utf-8"))
    attendus = {d["idweb"]: d for d in jeu}
    cibles = [m["idweb"] for m in brut["mesures"] if m["decision"] in ("go", "a_verifier") and m["idweb"] in attendus]
    estime = len(cibles) * COUT_MEMOIRE_ESTIME_USD
    print(f"Mémoire + juge pour {len(cibles)} dossiers « go » ou « à vérifier » de {brut['config']} : coût estimé "
          f"{estime:.2f} $ (budget {budget:.2f} $).")
    if estime > budget + 1e-9:
        print("Estimation au-dessus du budget : arrêt, aucun appel payant.")
        return 1
    profil = charger_profil()
    s = Stockage(base)
    s.bd.execute(SCHEMA_MEMOIRES)
    resultats, depense, non_faits = [], 0.0, []
    try:
        for idweb in cibles:
            if budget - depense < COUT_MEMOIRE_ESTIME_USD:
                non_faits.append(idweb)
                continue
            analyse_id = brut["details"][idweb]["analyse_id"]
            analyse = s.resultat_analyse(analyse_id)
            sections, cout_m = rediger_memoire(analyse, profil, client)
            alertes = controler_memoire(sections, profil)
            juge = juger_memoire(sections, analyse, profil, client)
            cout = cout_m + juge["cout_usd"]
            depense += cout
            s.bd.execute("INSERT OR REPLACE INTO memoires VALUES (?, ?, ?, ?, ?, ?)",
                         (analyse_id, idweb, json.dumps([x.model_dump() for x in sections], ensure_ascii=False),
                          json.dumps(alertes, ensure_ascii=False), json.dumps(juge, ensure_ascii=False), cout))
            s.bd.commit()
            resultats.append({"idweb": idweb, "decision": analyse.decision,
                              "decision_attendue": attendus[idweb]["decision_attendue"],
                              "nb_sections": len(sections), "nb_criteres": len(analyse.criteres),
                              "a_completer": sum(len(x.a_completer) for x in sections),
                              "alertes_code": alertes, "juge": juge, "cout_memoire_usd": cout_m, "cout_usd": cout})
            print(f"- {idweb} : note {juge['note']}, {len(juge['informations_inventees'])} invention(s) selon le "
                  f"juge, {len(alertes)} alerte(s) du code, {cout:.3f} $ ; dépensé {depense:.3f} $", flush=True)
    finally:
        s.close()
    notes = [r["juge"]["note"] for r in resultats if r["juge"]["note"] is not None]
    inventions = sum(len(r["juge"]["informations_inventees"]) for r in resultats)
    L = [f"# Mémoire et juge ({date.today().strftime('%d/%m/%Y')})", "",
         f"Source : {Path(source).name} ; brouillon {config.MODELE_MEMOIRE}, juge {config.MODELE_JUGE} ; "
         f"note = 1 + les 4 points de la grille (critères traités, références pertinentes, pas d'invention, "
         "manques signalés).", ""]
    if non_faits:
        L += [f"**PARTIEL** : budget atteint, non faits : {', '.join(non_faits)}.", ""]
    L += [f"Note moyenne {sum(notes) / len(notes):.1f}/5 (objectif ≥ {OBJECTIF_NOTE_MEMOIRE}) ; notes ≥ "
          f"{OBJECTIF_NOTE_MEMOIRE} : {sum(n >= OBJECTIF_NOTE_MEMOIRE for n in notes)}/{len(notes)} ; "
          f"informations inventées selon le juge : {inventions} (objectif 0) ; alertes du code (controler_memoire) : "
          f"{sum(len(r['alertes_code']) for r in resultats)}." if notes else "Aucune note.", "",
          "| Dossier | Final | Attendu | Sections | À compléter | Note | Grille | Inventions (juge) | Alertes code | Coût $ |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in resultats:
        j = r["juge"]
        grille = " ".join(f"{k[:4]}={v}" for k, v in (j["grille"] or {}).items())
        L.append(f"| {r['idweb']} | {r['decision']} | {r['decision_attendue']} | {r['nb_sections']} | "
                 f"{r['a_completer']} | {j['note']} | {grille} | {'; '.join(j['informations_inventees']) or '–'} | "
                 f"{len(r['alertes_code'])} | {r['cout_usd']:.3f} |")
    L += ["", "Commentaires du juge :", ""] + [f"- {r['idweb']} : {r['juge']['commentaire']}" for r in resultats]
    L += ["", f"Coût total : {depense:.4f} $."]
    sortie.mkdir(parents=True, exist_ok=True)
    chemin = sortie / f"memoire_juge_{date.today().isoformat()}.md"
    _ecrire(chemin, "\n".join(L) + "\n", encoding="utf-8")
    _ecrire(chemin.with_suffix(".json"), json.dumps({"source": Path(source).name, "depense": depense,
                                                       "non_faits": non_faits, "resultats": resultats},
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Dépensé : {depense:.4f} $. Rapport : {chemin}")
    return 1 if non_faits else 0


def main(argv=None, client=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True, choices=[*CONFIGS, "memoire"])
    p.add_argument("--budget", type=float, required=True, help="dépense maximale en dollars")
    p.add_argument("--source", type=Path, help="pour « memoire » : JSON d'une mesure (configuration retenue)")
    p.add_argument("--dossiers", nargs="*", help="limiter à ces idweb")
    p.add_argument("--base", type=Path, default=BASE_EVAL)
    p.add_argument("--sortie", type=Path, default=SORTIE)
    p.add_argument("--suffixe", default="")
    p.add_argument("--recalculer", type=Path, nargs="+",
                   help="JSON bruts de la configuration : recalcule les mesures sans appel payant")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    try:
        jeu = charger_jeu_dossiers()
    except JeuNonValide as e:
        print(f"{e} Arrêt, aucun appel payant.")
        return 1
    if a.dossiers:
        jeu = [d for d in jeu if d["idweb"] in a.dossiers]
    if a.recalculer:
        if a.config == "memoire":
            print("--recalculer ne s'applique pas à « memoire ».")
            return 1
        return recalculer(a.config, a.recalculer, jeu, a.sortie, a.suffixe or "final")
    if a.config == "memoire" and not a.source:
        print("--source est obligatoire pour « memoire ».")
        return 1
    client = client or _client()
    if client is None:
        print("Clé ANTHROPIC_API_KEY absente (voir .env) : mesure impossible.")
        return 1
    if a.config == "memoire":
        return memoires(a.source, jeu, a.budget, a.base, a.sortie, client)
    return mesurer(a.config, jeu, a.budget, a.base, a.sortie, client, a.suffixe)


if __name__ == "__main__":
    sys.exit(main())
