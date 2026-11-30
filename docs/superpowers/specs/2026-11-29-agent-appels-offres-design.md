# Agent appels d'offres — conception

Date : 29/11/2026. Statut : à valider par Michael.

## 1. Intention

Projet de portfolio (CV, LinkedIn, Malt) qui vise à la fois des **missions en indépendant auprès de PME** et des **postes en entreprise**. Il doit donc être crédible pour un dirigeant de PME (démo concrète sur de vraies annonces, gain de temps visible) et lisible pour un recruteur (architecture d'agent, mesures chiffrées).

Il comble ce qui manque au portfolio existant (trois pipelines PME, un RAG droit du travail, MAYDO, Voyagile) : **un vrai agent autonome à outils**, qui travaille sur une tâche longue et sur **des données publiques réelles**.

Le problème : beaucoup de PME ne répondent jamais aux marchés publics. Surveiller les annonces, lire un dossier de consultation (DCE) de 80 pages et réunir les pièces prend des heures, et une condition éliminatoire ratée fait perdre tout le travail.

## 2. L'entreprise de démonstration (choix de Claude, validé dans le principe par Michael)

Une PME **inventée**, comme le « Cabinet dentaire des Tilleuls » de l'assistant RH : une entreprise d'**électricité générale** de 25 salariés installée dans le Val-de-Marne (nom à choisir par le constructeur, par exemple « Volta Bièvre »). Ses clients sont des écoles, des mairies et des bailleurs sociaux d'Île-de-France.

Son profil est un fichier de données versionné : métiers (courants forts, courants faibles, éclairage public, bornes de recharge), zone (départements d'Île-de-France), chiffre d'affaires, effectif, qualifications (Qualifelec, RGE…), assurances, montant de marché visé (minimum et maximum) et **une douzaine d'anciens chantiers de référence** (maître d'ouvrage, montant, année, description). Les annonces et les dossiers sont **réels** ; seule l'entreprise est fictive.

## 3. Ce que fait l'agent

1. **Veille quotidienne** : il récupère les nouvelles annonces du BOAMP et retient celles qui collent au profil.
2. **Qualification** : il note chaque annonce retenue et donne un go / no-go expliqué (chances, délai, montant, conditions bloquantes).
3. **Analyse du dossier** : pour une annonce retenue dont on a le DCE, il en sort la liste des exigences avec la page où chacune est écrite, les dates clés (visite, questions, remise), les critères de notation et la checklist des pièces à fournir.
4. **Brouillon du mémoire technique** : il suit les critères du règlement de consultation et s'appuie sur les références de l'entreprise.
5. **Décision humaine** : rien n'est déposé ni envoyé. Le dirigeant relit, corrige et décide.

## 4. Objectifs, non-objectifs, anti-objectifs

**Objectifs** : ne rater aucun marché pertinent ; ne rater aucune condition éliminatoire d'un dossier ; chaque exigence est citée avec sa page ; coût par dossier connu et plafonné ; mesures chiffrées comparables à celles des autres projets.

**Non-objectifs** : dépôt automatique d'une offre ; chiffrage du bordereau de prix (DPGF) ; récupération automatique des DCE sur les plateformes des acheteurs ; gestion de plusieurs entreprises ; marchés hors Île-de-France.

**Anti-objectifs** (échec même si tout fonctionne) :
- inventer une référence, une certification, un chiffre ou un prix de l'entreprise ;
- dire « go » à un marché dont une condition éliminatoire n'est pas remplie, sans le signaler ;
- citer une page qui ne contient pas l'exigence ;
- laisser croire que le mémoire peut être déposé sans relecture.

## 5. Contraintes et sources (vérifiées le 29/11/2026)

- **BOAMP** : API ouverte Opendatasoft, `https://boamp-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/boamp/records`, sans clé. Filtres utiles : `nature` (`APPEL_OFFRE`, `ATTRIBUTION`…), `code_departement`, `descripteur_libelle` (par exemple « Electricité (travaux) »), `dateparution`, `datelimitereponse`, recherche plein texte. Le champ `donnees` contient l'avis complet (eForms en JSON), dont les **lots** et souvent le **lien direct vers la consultation** (par exemple `marches-publics.gouv.fr/entreprise/consultation/…`). Ordre de grandeur relevé : **97 appels d'offres mentionnant l'électricité en Île-de-France sur le mois écoulé**. Beaucoup d'annonces sont allotées (plusieurs corps d'état) : l'agent doit repérer le lot électricité.
- **Avis d'attribution** : même API (`nature = ATTRIBUTION`), avec titulaires et montants. Ils servent de bonus : qui gagne, à quel prix, chez quel acheteur.
- **Annuaire des entreprises** : `https://recherche-entreprises.api.gouv.fr/search`, sans clé, pour vérifier un acheteur (SIREN, nature).
- **DCE** : ils sont sur les plateformes des acheteurs (PLACE, Maximilien…), pas dans le BOAMP. **Pas de récupération automatique** (fragile, conditions d'utilisation). **Michael télécharge une fois une dizaine de vrais DCE** d'électricité en Île-de-France, à partir des liens trouvés par la veille. Ces fichiers restent **hors du dépôt git** ; le dépôt ne contient que leur référence (identifiant BOAMP, acheteur, lien) et les réponses de référence de l'évaluation.
- **Socle commun avec les autres projets** : Python 3.12, `uv`, SDK `anthropic`, pydantic, SQLite, interface **Streamlit** (comme agent-factures, agent-emails et agent-relances), tests pytest, démo sur **Render protégée** comme l'assistant RH, clé Anthropic dédiée avec limite de dépense créée par Michael.
- Budget de développement : à surveiller comme pour l'assistant RH (environ 8 $ d'évaluation) ; objectif inférieur à 15 $ en tout.

## 6. Approches envisagées

- **A. Pipeline pour la veille, vrai agent pour les dossiers — retenue par Michael.** La veille est un travail simple et répétitif : du code piloté, peu cher et mesurable. La lecture d'un DCE ne suit pas un ordre fixe (le règlement renvoie au CCAP, qui renvoie à une annexe) : c'est là que l'autonomie sert. Le récit : « de l'autonomie là où elle sert, du code piloté partout ailleurs ».
- **B. Tout en pipeline piloté.** Le plus fiable et le moins cher, mais rigide face aux renvois entre pièces, et le portfolio n'aurait toujours pas d'agent autonome. Écartée. Elle sert de **point de comparaison** dans l'évaluation (section 9).
- **C. Un seul agent autonome pour tout, veille comprise.** Spectaculaire, mais cher pour 100 annonces par jour, plus dur à mesurer et contraire aux arbitrages mis en avant dans les autres projets. Écartée.

## 7. Architecture (approche A)

### 7.1 Veille (pipeline)
1. **Collecte** : chaque jour (lancement manuel ou tâche planifiée), le code interroge l'API BOAMP sur les avis parus depuis la dernière collecte en Île-de-France, puis les enregistre dans SQLite (sans doublon, en tenant compte des rectificatifs).
2. **Filtre du code** : il écarte ce qui est objectivement hors cible : nature autre qu'un appel d'offres ou un rectificatif, date limite trop proche (seuil dans le profil, par exemple moins de 10 jours), aucun descripteur ni mot-clé du métier, montant estimé hors fourchette quand il est connu.
3. **Notation par Haiku** : pour chaque annonce restante, une note de 0 à 100, le lot visé, les raisons et les points d'attention, en sortie structurée.
4. **Liste du jour** : les annonces classées, avec le lien vers la consultation.

### 7.2 Analyse d'un dossier (agent Sonnet à outils)
- **Boucle d'agent écrite à la main** avec l'API Messages et l'usage d'outils (pas de framework), pour montrer qu'on maîtrise la mécanique : appels d'outils, plafond d'étapes, plafond de coût, reprise sur erreur.
- **Préparation par le code** : extraction du texte page par page de chaque pièce du DCE (PDF, et DOCX si besoin), puis indexation.
- **Outils proposés** (liste à affiner par le constructeur) :
  - `lister_pieces` : les pièces du DCE avec leur nombre de pages ;
  - `lire_pages(piece, debut, fin)` ;
  - `chercher(texte)` dans tout le dossier, avec la pièce et la page de chaque résultat ;
  - `consulter_profil` et `chercher_references(sujet)` pour l'entreprise ;
  - `verifier_acheteur(nom ou SIREN)` dans l'annuaire des entreprises ;
  - `calculer_delai(date)` à partir d'aujourd'hui ;
  - `noter_exigence(texte, type, eliminatoire, piece, page, citation)` ;
  - `terminer(...)` avec la synthèse.
- **Plafonds** : un nombre maximum d'étapes et un coût maximum par dossier (valeurs à fixer par la mesure ; ordre de grandeur visé : 0,50 $ au plus). Au-delà, l'agent rend un résultat partiel marqué comme tel.
- **Contrôles du code après l'agent** (comme pour la fraude dans agent-emails : le code tranche) :
  - chaque citation doit se retrouver à la page indiquée, sinon l'exigence est signalée « citation non vérifiée » ;
  - les dates clés sont recalculées par le code ;
  - le go / no-go est **forcé à « no-go » ou « à vérifier »** si une exigence éliminatoire n'est pas couverte par le profil ;
  - aucune référence ni certification du mémoire ne doit être absente du profil.
- **Traces** : chaque étape (outil, entrée, sortie résumée, jetons, coût, durée) est enregistrée dans SQLite. Le tableau de bord de surveillance développé en parallèle pourra les lire.

### 7.3 Mémoire technique (Sonnet)
Un plan calé sur les critères et sous-critères du règlement de consultation, rempli avec les références et les moyens de l'entreprise. Les manques sont signalés entre crochets (« [À compléter : planning détaillé] »). Aucun prix ni chiffre absent du profil.

### 7.4 Interface Streamlit
- **Veille** : la liste du jour avec notes, raisons, lot, date limite et lien.
- **Dossier** : le go / no-go en tête ; les exigences avec leur citation et un lien vers la page ; les dates clés ; la checklist des pièces (DC1, DC2 ou DUME, attestations fiscales et sociales, Kbis, qualifications, assurances…) cochable ; le mémoire, modifiable et exportable en Word.
- **Déroulé de l'agent** : les étapes de l'agent, rejouables, pour la démo et les entretiens.
- **Tableau de bord** : coût, durée, mesures de l'évaluation.
- **Visite guidée** courte, comme dans les autres projets.

### 7.5 Démo en ligne
Render, protégée comme l'assistant RH. La veille tourne en vrai. Les dix dossiers sont **pré-analysés** (résultats enregistrés) pour éviter le coût et l'attente ; une nouvelle analyse n'est possible qu'avec le mot de passe. Les DCE n'étant pas dans le dépôt, la démo en ligne affiche les résultats enregistrés et les citations, pas les PDF entiers (à revoir si les conditions d'utilisation des DCE le permettent).

## 8. Liens avec les autres projets
- Projet à part, dans un nouveau dépôt `agent-appels-offres`. Il pourra ensuite être ajouté à la page `agent-pme-suite`.
- Le serveur MCP développé en parallèle pourra l'exposer comme outil ; le tableau de bord de surveillance pourra lire ses traces. Aucune dépendance dans l'autre sens : ce projet doit fonctionner seul.

## 9. Évaluation

Comme pour les autres projets, Claude rédige les réponses de référence et **Michael les valide**.

**Veille** : un jeu d'environ **60 annonces réelles** d'Île-de-France, à moitié pertinentes, pièges compris : multi-lots dont un lot électricité, électricité incluse dans un marché global d'entreprise générale, maintenance d'éclairage public, fourniture de matériel électrique (hors métier), annonce hors zone, date limite trop proche.
- Rappel des annonces pertinentes ≥ 95 % (ne rien rater).
- Précision ≥ 70 % (le dirigeant tolère un peu de bruit).
- Lot correct ≥ 90 %.
- Coût de la veille ≤ 0,05 $ par jour.

**Dossiers** : les **10 vrais DCE**, avec pour chacun les exigences éliminatoires, les dates clés, les pièces demandées, les critères de notation et le go / no-go attendu.

**Relecture par Michael (son choix du 29/11)** : il relit en entier, pour les 10 dossiers, les **exigences éliminatoires, les dates clés et le go / no-go**, et **2 dossiers complets** (environ 1 h 30). Les autres mesures (pièces, citations, critères) sont donc calculées sur une base rédigée par Claude et validée seulement sur 2 dossiers. Le README le dit clairement. Le constructeur prévoit un fichier de relecture simple, comme `evals/relecture_michael.md` dans l'assistant RH.
- Exigences éliminatoires retrouvées ≥ 95 %.
- Dates clés exactes : 100 %.
- Pièces demandées retrouvées ≥ 95 %.
- Citations vérifiées à la bonne page ≥ 95 %.
- Go / no-go correct ≥ 9 dossiers sur 10.
- Mémoire : note moyenne du juge ≥ 4 / 5 (grille à écrire), **0 information inventée**.
- Coût moyen ≤ 0,50 $ par dossier ; durée mesurée.

**Expériences publiées dans le README** (le récit de product manager) :
1. **Agent contre pipeline fixe** (approche B) sur les mêmes dossiers : qualité, coût, durée. C'est la preuve chiffrée du choix d'architecture.
2. **Sonnet contre Haiku** pour l'agent, et éventuellement deux plafonds d'étapes.

## 10. Points tranchés après relecture (choix de Claude, à vérifier par Michael)

- **Veille en ligne sans base qui survit** (Render gratuit perd ses fichiers au redémarrage) : la veille est collectée et notée **sur le Mac**, puis un **instantané** (30 derniers jours, notes comprises) est versionné et affiché par la démo. Avec le mot de passe, un bouton « Lancer la veille du jour » interroge l'API et note les nouvelles annonces en direct (quelques centimes). Ce résultat est perdu au redémarrage, ce qui est acceptable. Aucun coût d'hébergement en plus.
- **Ordre des étapes** : la veille est construite en premier. Michael choisit ensuite les 10 DCE dans sa liste et les télécharge. Mélange voulu : au moins 3 no-go attendus, 3 marchés en plusieurs lots, 1 montant hors fourchette, 1 marché avec visite obligatoire.
- **Profil figé** avant la lecture des DCE, pour ne pas l'ajuster aux réponses attendues.
- **Date de référence** : pour l'évaluation et les dossiers pré-analysés, « aujourd'hui » est la **date de parution** de l'annonce. `calculer_delai` la reçoit en paramètre.
- **Format des traces** : ce projet fixe et documente le sien (tables, champs, coût en dollars). Le tableau de bord et le serveur MCP s'y adapteront.
- **Dépôt public** sous licence MIT, comme les autres projets. Il ne contient que des citations courtes des DCE (quelques lignes par exigence), jamais les pièces entières. Les tests automatiques tournent sur un **petit DCE inventé**, versionné, pour ne pas dépendre des vrais.

## 11. Laissé au constructeur
Le nom de l'entreprise fictive et le détail de son profil ; la bibliothèque de lecture des PDF ; la méthode de recherche dans le dossier ; les invites ; les schémas pydantic ; les valeurs exactes des plafonds (à fixer par la mesure) ; la grille du juge ; l'organisation du code ; le découpage en tâches.
