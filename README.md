# Agent appels d'offres

> Projet d'une suite d'agents pour PME. Vue d'ensemble de la suite : [agent-pme-suite](https://github.com/micouaidan55/agent-pme-suite). Projets liés : le [tableau de bord de surveillance des agents](https://github.com/micouaidan55/surveillance-agents) et le [serveur MCP de la suite](https://github.com/micouaidan55/serveur-mcp-pme).

**Un assistant IA qui repère chaque jour les marchés publics utiles à une PME, lit le dossier de consultation et dit s'il faut répondre, avec la preuve de chaque condition.**

Beaucoup de PME ne répondent jamais aux marchés publics. Surveiller les annonces, lire un dossier de 100 à 1 000 pages et réunir les pièces prend des heures, et une seule condition éliminatoire ratée fait perdre tout le travail. Cet assistant fait le premier passage pour une entreprise d'électricité :

1. **Veille** : chaque jour, il lit les nouvelles annonces du BOAMP (le journal officiel des marchés publics) et garde celles d'Île-de-France qui parlent du métier.
2. **Note** : Claude note chaque annonce sur 100, avec ses raisons, le lot visé et la date limite.
3. **Lecture du dossier de consultation (DCE)** : il relève les conditions éliminatoires, les dates clés et les critères de notation, chacun cité mot pour mot avec sa page.
4. **Go / no-go / à vérifier, prouvé par le code** : le modèle propose, le code vérifie chaque citation et compare chaque condition au profil de l'entreprise. Le code a le dernier mot.
5. **Checklist des pièces** à fournir, cochable.
6. **Brouillon du mémoire technique**, calé sur les critères du règlement, exportable en Word, avec les manques signalés « [À compléter] ».

**Rien n'est déposé ni envoyé** : l'assistant prépare, une personne relit et décide.

Démo en ligne : https://agent-appels-offres.onrender.com

![Démo : veille du jour, décision sur un dossier, comparaison agent / pipeline fixe, tableau de bord](docs/demo.gif)

*En 20 secondes : la veille du jour avec la note et les raisons de chaque annonce ; un vrai dossier (l'éclairage de la Grand Chambre de la Cour de cassation) où le modèle propose « go » et où le code répond « à vérifier », alerte par alerte ; la comparaison agent autonome / pipeline fixe sur ce dossier ; les chiffres mesurés sur 10 vrais dossiers.*

| La veille du jour | La décision sur un dossier |
|:---:|:---:|
| <img src="docs/captures/veille.jpg" width="430" alt="Veille du jour : annonces notées sur 100 avec raisons, lot visé et date limite"> | <img src="docs/captures/dossier.jpg" width="430" alt="Dossier réel : décision « à vérifier » et chaque alerte avec sa citation et sa page"> |
| **Agent autonome ou pipeline fixe, sur ce dossier** | **Les chiffres mesurés sur 10 vrais dossiers** |
| <img src="docs/captures/deroule_comparatif.jpg" width="430" alt="Comparaison du pipeline fixe et de l'agent autonome sur un dossier : décisions, conditions, pièces, dates, coût"> | <img src="docs/captures/tableau_de_bord.jpg" width="430" alt="Tableau de bord : faux go, décisions, conditions éliminatoires, dates, pièces, coût par méthode"> |

## Ce que j'ai fait en tant que product manager

Projet personnel (novembre 2026), développé avec Claude Code. Mon rôle : cadrer, fixer des objectifs chiffrés, arbitrer avec des mesures, et dire honnêtement ce qui ne marche pas encore.

- **Une spécification avec des objectifs chiffrés avant la première ligne de code.** Ne rater aucun marché utile (rappel ≥ 95 %), ne rater aucune condition éliminatoire (≥ 95 %), chaque exigence citée avec sa page, coût par dossier plafonné (≤ 0,50 $), go / no-go correct sur au moins 9 dossiers sur 10. Et des anti-objectifs : ne jamais inventer une référence ou une qualification, ne jamais dire « go » sans le signaler quand une condition éliminatoire n'est pas remplie.
- **Deux architectures construites pour être comparées, et c'est la plus simple qui a gagné.** J'avais retenu un vrai agent autonome pour lire les dossiers (il choisit ses outils : lire des pages, chercher un mot, noter une exigence). J'ai fait construire aussi un pipeline fixe en deux appels, où le code choisit les pages lues. Sur les mêmes 10 vrais dossiers, le pipeline fixe relève nettement plus : **conditions éliminatoires 90 % contre 74 %, dates 92 % contre 67 %, pièces 66 % contre 19 %**, pour 0,23 $ par dossier contre 0,18 $. La mesure a tranché : **le pipeline fixe est devenu la méthode par défaut**, l'agent reste pour la comparaison.
- **Le code tranche, avec une preuve.** Le modèle propose une décision ; le code ne dit « go » que s'il peut prouver que chaque condition est couverte par le profil, et « no-go » que s'il peut prouver qu'une condition ne l'est pas. Résultat : **0 faux « go » sur 10 vrais dossiers, dans toutes les configurations**. Le modèle seul en proposait un, que le code a rattrapé. Mais ce zéro ne prouve pas grand-chose seul : **le code n'a conclu « go » sur aucun dossier**, y compris les 2 où la référence attend « go ».
- **Le prix de cette prudence, dit clairement.** Sur les 30 analyses (10 dossiers, 3 configurations), le code a rendu **29 « à vérifier » (97 %) et 1 « no-go »**. La décision finale n'est donc juste que **4 fois sur 10 avec le pipeline fixe et 3 fois sur 10 avec chaque agent (Sonnet et Haiku)**, alors que le modèle seul avait raison 6 fois sur 10 (pipeline fixe), 7 fois (agent Sonnet) et 5 fois (agent Haiku). Aujourd'hui, ce qui sert vraiment, ce sont les conditions et les dates relevées avec leur citation vérifiée, qu'une personne relit en quelques minutes. L'étape suivante : des règles plus fines (niveau de qualification insuffisant, dates écrites sans année), mesurées sur un **nouveau** jeu de dossiers, pas sur ces 10.
- **Une mesure honnête de la veille.** J'ai réglé la veille (profil, consigne, seuil) sur un jeu de 62 annonces, où elle a atteint 97 % de rappel. Ce chiffre est optimiste : on a réglé et mesuré sur les mêmes annonces, et la consigne de cet essai nommait les pièges du jeu. Avec une consigne générale, le rappel retombe à 88-91 % sur ce même jeu. J'ai donc fait préparer un **jeu de contrôle** de 33 annonces jamais utilisées pour régler, mesuré une seule fois, sans rien retoucher avant ni après : **rappel 87 %, sous l'objectif de 95 %**. C'est ce chiffre que je publie, plutôt que de continuer à régler jusqu'à atteindre l'objectif (sur-ajustement). Ce jeu a lui aussi ses limites (voir plus bas) : 15 annonces utiles seulement, dont 10 déjà lues pendant la sélection.
- **Le bon modèle au bon endroit, choisi par la mesure.** Claude Haiku note les annonces de la veille : **0,002 $ par jour (0,2 centime)**, pour un objectif de 0,05 $. Pour lire les dossiers, Haiku en agent coûte 12 fois moins que Sonnet (**0,015 $ par dossier**) mais relève le moins (61 % des conditions éliminatoires, 53 % des dates) : j'ai gardé Sonnet.
- **Un budget tenu.** Toute l'évaluation des dossiers (3 configurations sur 10 dossiers, mémoires et juge) a coûté environ 4,94 $, sur 15 $ prévus pour le projet.

## Ce que fait l'agent

### La veille (pipeline piloté par le code)

1. **Collecte** des avis du BOAMP par son API ouverte, sans doublon, rectificatifs compris.
2. **Filtre du code** : nature de l'avis, Île-de-France, au moins 10 jours avant la date limite, mots et descripteurs du métier, montant hors fourchette quand il est connu.
3. **Note de Claude Haiku** de 0 à 100, avec le lot visé, les raisons et les points d'attention. À partir de 40, l'annonce est proposée.

### La lecture d'un dossier

- **Préparation par le code** : texte de chaque pièce page par page (PDF, DOCX, ZIP), pages illisibles repérées, index de recherche.
- **Pipeline fixe (par défaut)** : un premier appel à Claude Sonnet lit le règlement de consultation, un second lit les pages trouvées par mots clés. Chaque appel rend les exigences, les dates et les critères.
- **Agent autonome (pour comparer)** : boucle écrite à la main avec l'API Messages, sans framework. Outils : lister les pièces, lire des pages, chercher, consulter le profil et les références, vérifier l'acheteur dans l'annuaire des entreprises, calculer un délai, noter une exigence, terminer. Plafonds : 40 étapes et 0,50 $ par dossier ; au-delà, le résultat est marqué partiel.
- **Contrôles du code, dans les deux cas** : chaque citation est recherchée à la page indiquée ; les dates sont revérifiées ; chaque condition est comparée au profil (chiffre d'affaires, effectif, qualifications, assurances, visite obligatoire…). Une condition que le code ne sait pas trancher donne « à vérifier », jamais « go ».
- **Traces** : chaque étape (outil, jetons, coût, durée) est enregistrée dans SQLite. Le format est décrit dans [docs/traces.md](docs/traces.md) ; le [tableau de bord de surveillance](https://github.com/micouaidan55/surveillance-agents) et le [serveur MCP](https://github.com/micouaidan55/serveur-mcp-pme) le lisent tel quel.

### Le mémoire technique

Claude Sonnet rédige un brouillon calé sur les critères et sous-critères du règlement, avec les références de l'entreprise étiquetées ([R1], [R2]…). Le code signale les références et les qualifications qu'il repère et qui sont absentes du profil. Les manques sont écrits « [À compléter] ». Le brouillon se télécharge en Word.

## Résultats mesurés

Les réponses de référence ont été écrites par Claude et validées par moi (voir les limites). Chiffres complets : [evals/resultats/](evals/resultats/).

### Veille

| Jeu | Rappel | Précision | Lot correct | Coût / jour |
|---|---|---|---|---|
| **Jeu de contrôle** (33 annonces, 15 utiles, jamais utilisées pour régler), seuil 40 | **87 % (13/15)** | **81 % (13/16)** | **100 % (10/10)** | **0,0022 $** |
| Jeu de réglage (62 annonces, 32 utiles), consigne générale, 2 mesures | 88 % (28/32) et 91 % (29/32) | 90 % et 88 % | 95 % | 0,0024 $ |
| Jeu de réglage, essai 3 (consigne qui citait les pièges du jeu, remplacée depuis) | 97 % (31/32) | 86 % (31/36) | 95 % (21/22) | 0,0024 $ |
| Objectif | ≥ 95 % | ≥ 70 % | ≥ 90 % | ≤ 0,05 $ |

Sur le jeu de contrôle, les deux annonces utiles ratées l'ont été par la note de Haiku, pas par le filtre ; l'une est une maintenance de sécurité incendie, la faiblesse qui revient sur les deux jeux.

Limites du jeu de contrôle : avec 15 annonces utiles, **chaque annonce vaut près de 7 points de rappel** ; **10 des 15 utiles avaient été lues pendant la sélection du jeu de réglage** (sans servir au réglage) ; **seules 7 annonces sont vraiment nouvelles**, et aucune n'est utile ; **aucun piège « délai trop court »** n'a pu y être mis. Détail : [veille_2026-11-30.md](evals/resultats/veille_2026-11-30.md).

### Dossiers : 10 vrais DCE, trois configurations

Le faux « go » (dire « répondez » à un marché que l'entreprise ne peut pas viser) est l'erreur la plus coûteuse : il est compté en premier.

| Mesure | Objectif | Pipeline fixe, Sonnet (par défaut) | Agent autonome, Sonnet | Agent autonome, Haiku |
|---|---|---|---|---|
| **Faux « go » (décision finale)** | 0 | **0** | **0** | **0** |
| Faux « go » proposés par le modèle, rattrapés par le code | – | 1 | 1 | 0 |
| Décision finale correcte | ≥ 9/10 | 4/10 | 3/10 | 3/10 |
| Décision proposée par le modèle correcte | – | 6/10 | 7/10 | 5/10 |
| Conditions éliminatoires trouvées | ≥ 95 % | 90 % (28/31) | 74 % (23/31) | 61 % (19/31) |
| Dates exactes | 100 % | 92 % (33/36) | 67 % (24/36) | 53 % (19/36) |
| Pièces trouvées | ≥ 95 % | 66 % (75/114) | 19 % (22/114) | 15 % (17/114) |
| Citations vérifiées par le code | ≥ 95 % | 93 % (256/275) | 95 % (95/100) | 91 % (86/94) |
| Coût par dossier | ≤ 0,50 $ | 0,23 $ (max 0,30 $) | 0,18 $ (max 0,23 $) | 0,015 $ (max 0,019 $) |
| Durée moyenne | – | 68 s | 35 s | 57 s |

Le 4/10 du pipeline fixe contre 3/10 pour l'agent ne départage pas les deux : l'écart vient d'un seul no-go juste, mais pour une raison discutable (une qualification amiante qui concerne un autre lot). Le choix du pipeline fixe repose sur la lecture du dossier, pas sur la décision. Quatre dossiers ne peuvent pas finir en « go », quelle que soit l'analyse : règlement absent du DCE téléchargé, ou pièces en partie illisibles (pages scannées). Détail : [synthese_dossiers.md](evals/resultats/synthese_dossiers.md).

### Mémoire technique

Brouillon par Claude Sonnet, noté par Claude Opus (grille : critères traités, références pertinentes, pas d'invention, manques signalés), sur les 5 dossiers attendus « go » ou « à vérifier ».

| Mesure | Objectif | Résultat |
|---|---|---|
| Note moyenne du juge | ≥ 4/5 | **4,0/5** (notes 5, 3, 3, 4, 5) |
| Informations inventées, selon le juge | 0 | **4**, dans 2 brouillons sur 5 |

Les 4 inventions trouvées par le juge : deux numéros de page donnés sans source (« CCTP p. 68 », « CCAP p. 9 »), une expérience de « suivi des installations » absente du profil, et une affirmation générale (« nous maîtrisons les matériels… »). Le contrôle du code avait signalé la dernière, pas les trois autres. Dans ces 5 brouillons, ni le juge ni le code n'ont trouvé de référence, de client, de qualification ou de prix inventé. Mais le contrôle des références a un trou : un chantier décrit sans mot comme « réalisé » et sans étiquette [Rn] peut passer sans alerte. Détail : [memoire_juge_2026-11-30.md](evals/resultats/memoire_juge_2026-11-30.md).

## Limites

- **L'entreprise est inventée** (Volta Bièvre, électricité, 25 salariés, Val-de-Marne) ; **les annonces et les dossiers sont réels**.
- **Les DCE ont été téléchargés à la main** sur les plateformes des acheteurs. Ils ne sont **jamais versionnés** : le dépôt ne garde que leur référence, et la démo ne montre que des citations courtes (300 caractères au plus), coordonnées de tiers masquées.
- **10 dossiers seulement** : un dossier vaut 10 points. Un seul passage par configuration : la variation d'un passage à l'autre n'est pas mesurée. Les conclusions sont des tendances.
- **Relecture humaine partielle** : j'ai validé, pour les 10 dossiers, les conditions éliminatoires, les dates et la décision attendue, mais **la liste complète des pièces et des citations seulement sur 2 dossiers**. Le taux de pièces est donc indicatif.
- **Règles de lecture des pièces ajustées avant la mesure**, après avoir vu la structure des vrais DCE (noms des pièces, pages blanches, pièces scannées), mais pas les sorties de l'agent. Elles n'ont pas été touchées après la mesure.
- **Après la mesure, deux corrections** : la détection du règlement de consultation dans le pipeline fixe, sans effet sur les 10 DCE ; et le nom des pièces quand deux fichiers portent le même nom, qui concerne 4 des 10 DCE et **n'a pas été remesurée** (les analyses mesurées gardent l'ancien nommage).
- **Veille** : une partie des mots du profil et des descripteurs BOAMP (vidéoprotection, alarme, illumination, télésurveillance) a été ajoutée **après avoir vu des annonces ratées** du jeu de réglage. Le seuil de 40 a été choisi sur ce même jeu. C'est pourquoi le chiffre publié est celui du jeu de contrôle. Le lieu des travaux n'est pas toujours lisible dans les données du BOAMP : quelques annonces hors zone passent le filtre.
- **Le code ne contrôle que les conditions éliminatoires que le modèle a relevées** : une condition oubliée par le modèle n'est vue par aucune règle. C'est ce que mesure le taux de conditions éliminatoires trouvées (90 % au mieux).
- **Veille, autres trous connus** : un rectificatif dont l'avis d'origine n'a pas été collecté est écarté ; le montant n'est pas contrôlé quand l'annonce est gardée par son descripteur BOAMP sans qu'aucun lot ne porte un mot du métier.
- **Le mémoire a été jugé sur les analyses de l'agent autonome**, faites avant la fin de la comparaison, pas sur celles du pipeline fixe. Le juge est un modèle : sa note n'a pas été comparée à celle d'une personne.
- **Plafond de dépense** : le plafond du jour (2 $) s'applique aux actions lancées depuis l'interface ; les scripts en ligne de commande sont plafonnés par leur option `--budget`. En ligne, le compteur du jour repart à zéro à chaque redémarrage (pas de disque durable) : le vrai garde-fou est la limite de dépense de la clé Anthropic.

## Architecture

```mermaid
flowchart LR
    B[API BOAMP] --> C[Collecte SQLite] --> F[Filtre du code] --> H[Note Claude Haiku] --> V[Veille du jour]
    V --> D[DCE téléchargé à la main]
    D --> L[Lecture page par page et index]
    L --> P[Pipeline fixe Sonnet, par défaut]
    L --> A[Agent autonome à outils, pour comparer]
    P --> K[Contrôles du code : citations, dates, profil]
    A --> K
    K --> G[go / no-go / à vérifier et checklist des pièces]
    G --> M[Brouillon de mémoire Sonnet] --> W[Relecture humaine, export Word]
```

| Dossier | Rôle |
|---|---|
| `src/agent_ao/veille/` | Collecte BOAMP, filtre du code, note de Haiku |
| `src/agent_ao/dossier/` | Lecture des pièces (PDF, DOCX, ZIP) et index de recherche |
| `src/agent_ao/agent/` | Pipeline fixe, boucle de l'agent et ses outils, contrôles du code |
| `src/agent_ao/memoire.py` | Brouillon du mémoire technique et contrôle des références |
| `src/agent_ao/stockage.py` | SQLite : annonces, notes, analyses, étapes (traces) |
| `app/` | Interface Streamlit : veille, dossier, déroulé de l'agent, tableau de bord, visite guidée |
| `evals/` | Jeux de référence, métriques, juge, résultats |
| `data/demo/` | Dossiers pré-analysés montrés par la démo, sans appel payant |

## Installation

```bash
git clone https://github.com/micouaidan55/agent-appels-offres.git && cd agent-appels-offres
cp .env.example .env    # puis renseigner ANTHROPIC_API_KEY et AGENT_AO_MOT_DE_PASSE
uv sync
uv run streamlit run app/main.py
```

Sans mot de passe, l'interface montre la dernière veille enregistrée et les dossiers déjà analysés : rien n'est payé. Avec `AGENT_AO_MOT_DE_PASSE`, les boutons payants apparaissent (veille du jour, analyse, mémoire), sous un plafond de 2 $ par jour.

### Commandes

```bash
uv run python scripts/veille.py --budget 0.20                        # veille du jour (payant, plafonné)
uv run python scripts/analyser_dossier.py --idweb 26-112240 --dossier data/dce/26-112240 --budget 0.50
uv run python evals/run_veille.py --jeu controle --budget 0.30       # mesure de la veille
uv run python evals/run_dossiers.py --config fixe_sonnet --budget 3  # mesure des 10 dossiers (DCE requis)
```

### Tests

```bash
uv run pytest
```

608 tests réussis et 3 ignorés (ils ne servent qu'avant la validation des jeux d'évaluation). Ils utilisent un faux client et ne consomment aucun crédit d'API. Un test cherche les e-mails, téléphones et SIRET dans les dossiers de démo (`data/demo/*.json`), l'instantané de la veille (`data/instantane_veille.json`), les résultats (`evals/resultats/`) et les fichiers texte de `src/`, `app/` et `tests/` (hors valeurs inventées pour les tests du masquage). Les jeux d'évaluation (`evals/*.yaml`, `evals/*.json`) et la documentation ne sont pas couverts par ce test.

## Licence

MIT : voir [LICENSE](LICENSE).
