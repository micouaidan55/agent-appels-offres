# Traces de l'agent

Chaque analyse d'un dossier par l'agent laisse des traces dans la base SQLite du projet
(`data/agent_ao.sqlite`, chemin `config.BASE`), dans deux tables : `analyses` (une ligne par analyse)
et `etapes` (une ligne par outil exécuté). Ce format est celui de ce projet ; le tableau de bord de
surveillance et le serveur MCP le lisent tel quel, en lecture seule.

Unités, partout :

- **coût** en dollars américains (USD), calculé avec les tarifs de `config.PRIX` (entrée, sortie, lecture
  en cache = entrée / 20, écriture en cache = entrée × 1,25) ;
- **durées** en secondes (nombre à virgule) ;
- **horodatages** au format ISO 8601 en temps universel, avec le décalage (`2026-11-29T14:03:12.481516+00:00`) ;
- **jetons** : nombres entiers de jetons tels que rendus par l'API (`usage`).

## Table `analyses`

Une ligne par analyse. Elle est créée au début (seuls `analyse_id`, `idweb`, `modele` et `debut` sont remplis)
puis complétée à la fin. Une ligne dont `fin` est vide est une analyse en cours, ou interrompue par un
plantage du programme.

| Champ | Type SQLite | Contenu |
|---|---|---|
| `analyse_id` | TEXT, clé | Identifiant unique (32 caractères hexadécimaux). |
| `idweb` | TEXT | Identifiant BOAMP de l'annonce analysée. Une annonce peut avoir plusieurs analyses. |
| `modele` | TEXT | Modèle Claude demandé (`claude-sonnet-5-5`, ou `claude-haiku-5-5` pour la comparaison). |
| `debut` | TEXT | Horodatage du début. |
| `fin` | TEXT ou NULL | Horodatage de la fin ; NULL tant que l'analyse n'est pas finie. |
| `nb_etapes` | INTEGER | Nombre d'outils exécutés (c'est ce nombre que plafonne `MAX_ETAPES` = 40). |
| `cout_usd` | REAL | Coût total de l'analyse en dollars ; égal à la somme de `etapes.cout_usd`. |
| `raison_arret` | TEXT ou NULL | Pourquoi l'analyse s'est arrêtée (voir ci-dessous) ; NULL tant qu'elle n'est pas finie. |
| `partiel` | INTEGER ou NULL | 1 si l'analyse est partielle (toute raison autre que `termine`), 0 sinon. |
| `decision` | TEXT ou NULL | Décision de l'agent : `go`, `no-go` ou `a_verifier` ; NULL s'il n'a pas appelé `terminer`. C'est la décision de l'agent, avant les contrôles faits par le code. |
| `resultat_json` | TEXT ou NULL | Analyse finale après les contrôles du code (`modeles.Analyse` en JSON : décision finale, `decision_agent`, alertes, exigences avec `citation_verifiee` et `couverte_par_profil`, dates, pages illisibles). Rempli par `controles.analyser_dossier` ; NULL pour une analyse lancée sans les contrôles. Colonne ajoutée d'office aux bases plus anciennes. |

Valeurs de `raison_arret` :

| Valeur | Sens |
|---|---|
| `termine` | L'agent a appelé l'outil `terminer` : seule fin non partielle. |
| `max_etapes` | Le nombre d'outils exécutés a atteint le plafond (`MAX_ETAPES`). |
| `max_cout` | Le plafond de coût (`MAX_COUT_DOSSIER_USD` = 0,50 $) est atteint, ou le serait au prochain appel. Avant chaque appel à l'API, l'appel n'est pas fait si le coût cumulé plus le coût du dernier tour dépasse le plafond (l'historique renvoyé ne fait que grandir, le prochain tour coûte en général au moins autant). Le total reste donc en principe sous le plafond ; il peut le dépasser un peu si un tour coûte bien plus que le précédent. |
| `erreur_api` | Deux erreurs de l'API de suite (après les nouvelles tentatives automatiques du SDK). |
| `sans_terminer` | L'agent a fini de répondre sans appeler `terminer`, même après un rappel, ou a refusé de répondre. |

## Table `etapes`

Une ligne par outil exécuté. Une réponse de l'API qui ne demande aucun outil (texte seul) donne aussi une
ligne, avec `outil` vide, pour que son coût soit compté ; elle n'entre pas dans `analyses.nb_etapes`.
Un appel à l'API en erreur ne donne pas de ligne (il n'est pas facturé).
Quand une réponse demande plusieurs outils, ceux qui suivent `terminer` (ou qui dépassent `MAX_ETAPES`) ne sont pas exécutés et ne donnent pas de ligne ; l'agent reçoit pour eux un résultat « NON EXÉCUTÉ ».

| Champ | Type SQLite | Contenu |
|---|---|---|
| `analyse_id` | TEXT | Analyse à laquelle appartient l'étape (`analyses.analyse_id`). |
| `n` | INTEGER | Numéro de la ligne dans l'analyse, à partir de 1, dans l'ordre d'exécution. Clé avec `analyse_id`. |
| `horodatage` | TEXT | Horodatage de l'écriture de la ligne (fin de l'outil). |
| `outil` | TEXT ou NULL | Nom de l'outil (`lister_pieces`, `lire_pages`, `chercher`, `noter_exigence`, `terminer`…) ; NULL pour une réponse sans outil. |
| `entree_json` | TEXT ou NULL | Entrée de l'outil donnée par l'agent, en JSON (UTF-8, accents gardés). |
| `sortie_resume` | TEXT ou NULL | Début du texte rendu par l'outil, **500 caractères au plus**. Une sortie qui commence par `ERREUR :` est une erreur de l'outil (renvoyée à l'agent, qui continue). Pour une réponse sans outil : le texte de l'agent. |
| `jetons_entree` | INTEGER | Jetons d'entrée non lus en cache (`input_tokens` + `cache_creation_input_tokens`) du tour d'API. |
| `jetons_sortie` | INTEGER | Jetons de sortie (`output_tokens`) du tour d'API. |
| `jetons_cache_lus` | INTEGER | Jetons d'entrée lus en cache (`cache_read_input_tokens`) du tour d'API. |
| `cout_usd` | REAL | Coût du tour d'API en dollars. |
| `duree_s` | REAL | Durée de l'outil en secondes ; sur la première ligne d'un tour, la durée de l'appel à l'API est ajoutée. |

**Un tour, plusieurs outils.** Une réponse de l'API peut demander plusieurs outils. Les jetons, le coût et la
durée de l'appel à l'API de ce tour sont portés par la **première** ligne du tour ; les lignes suivantes du même
tour ont 0 jeton et 0 $. Ainsi, la somme de `cout_usd` sur les lignes d'une analyse est égale à
`analyses.cout_usd`, et la somme des jetons est égale au total facturé.

## Table `depenses`

Dépenses hors analyse, pour le plafond du jour de la démo (`PLAFOND_JOUR_USD`) : une ligne par note de la veille
(échecs compris) et par brouillon de mémoire rédigé depuis l'interface.

| Colonne | Type | Contenu |
|---|---|---|
| `horodatage` | TEXT | Horodatage ISO 8601 en UTC, comme `analyses.debut`. |
| `nature` | TEXT | `note` ou `memoire`. |
| `cout_usd` | REAL | Coût en dollars. |

La dépense d'un jour (UTC) est la somme de `analyses.cout_usd` des analyses commencées ce jour-là et de
`depenses.cout_usd` des lignes de ce jour (`Stockage.depense_du_jour`).

## Exemples de requêtes

```sql
-- Coût moyen et taux d'analyses partielles par modèle
SELECT modele, COUNT(*) AS n, AVG(cout_usd) AS cout_moyen_usd, AVG(partiel) AS part_partielles
FROM analyses WHERE fin IS NOT NULL GROUP BY modele;

-- Outils les plus utilisés et leurs erreurs
SELECT outil, COUNT(*) AS n, SUM(sortie_resume LIKE 'ERREUR%') AS erreurs
FROM etapes WHERE outil IS NOT NULL GROUP BY outil ORDER BY n DESC;

-- Part du cache dans les jetons d'entrée d'une analyse
SELECT SUM(jetons_cache_lus) * 1.0 / SUM(jetons_cache_lus + jetons_entree) FROM etapes WHERE analyse_id = ?;
```
