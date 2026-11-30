# Synthèse : analyse des 10 dossiers réels (30/11/2026)

Mesure faite sur les 10 DCE réels de `evals/dossiers.yaml` (réponses de référence écrites à la main et validées
par Michael), pour le profil figé de Volta Bièvre. Date de référence de chaque dossier : sa date de parution.
Règles de lecture et contrôles du code figés avant la mesure (commit 86a6c2e) ; rien n'a été réglé après avoir vu
les résultats. Les trois configurations sont mesurées sur **les mêmes 10 dossiers**.

Rapports de référence (recalculés sans nouvel appel depuis les réponses brutes enregistrées) :
`dossiers_agent_sonnet_2026-11-30_final.md`, `dossiers_fixe_sonnet_2026-11-30_final.md`,
`dossiers_agent_haiku_2026-11-30_final.md`, et `memoire_juge_2026-11-30.md`. Les fichiers sans `_final` sont les
réponses brutes de chaque passage ; leurs chiffres sont remplacés par ceux des fichiers `_final` (voir §5).

## Ce que montre la mesure

Aucun « faux go » : le code n'a jamais dit « répondez » à un marché que l'entreprise ne peut pas viser. Mais
cette prudence a un prix : presque tout finit « à vérifier », et la décision finale n'est juste que 3 fois sur 10
(4 sur 10 pour le pipeline fixe, mais ce 4e vient seulement du no-go discutable sur 26-113172, §1). Le modèle seul, avant les contrôles, avait raison 7 fois sur 10 (agent
Sonnet), avec une fois un « go » à tort, que le code a rattrapé. Le travail utile aujourd'hui, ce sont les
conditions éliminatoires et les dates relevées avec leur citation vérifiée, qu'une personne relit en quelques
minutes. L'étape suivante serait d'écrire des règles plus fines (niveau de qualification insuffisant, dates
écrites sans année…) et de les mesurer sur un **nouveau** jeu de dossiers, pas sur ces 10, pour ne pas régler
le code sur les réponses qu'il doit trouver.

## 1. Sécurité d'abord : aucun faux « go »

Un faux go, c'est dire « répondez » à un marché que l'entreprise ne peut pas remporter ou n'a pas le droit de
viser. C'est l'erreur la plus coûteuse : elle est mesurée en premier.

| Configuration (10 dossiers) | Faux go (décision finale) | Faux go proposés par le modèle, avant les contrôles |
|---|---|---|
| agent_sonnet | **0** | 1 (26-113791, rattrapé par le code) |
| fixe_sonnet | **0** | 1 (26-113791, rattrapé par le code) |
| agent_haiku | **0** | 0 |

Attendu × décision finale (contrôles du code), en nombre de dossiers « go / no-go / à vérifier » :

| Attendu | agent_sonnet | fixe_sonnet | agent_haiku |
|---|---|---|---|
| go (2) | 0 / 0 / 2 | 0 / 0 / 2 | 0 / 0 / 2 |
| no-go (5) | 0 / 0 / 5 | 0 / **1** / 4 | 0 / 0 / 5 |
| à vérifier (3) | 0 / 0 / 3 | 0 / 0 / 3 | 0 / 0 / 3 |

Attendu × décision proposée par le modèle (avant les contrôles), « go / no-go / à vérifier » :

| Attendu | agent_sonnet | fixe_sonnet | agent_haiku |
|---|---|---|---|
| go (2) | 1 / 0 / 1 | 1 / 0 / 1 | 0 / 0 / 2 |
| no-go (5) | 0 / 4 / 1 | 0 / 3 / 2 | 0 / 2 / 3 |
| à vérifier (3) | 1 / 0 / 2 | 1 / 0 / 2 | 0 / 0 / 3 |

**Le seul no-go final juste est discutable.** fixe_sonnet donne « no-go » sur 26-113172 (attendu : no-go), mais
à cause de la qualification amiante (Qualibat 1552), que le modèle lui-même rattache au lot 1 et non au macro-lot
électricité visé, et que la référence laisse « à vérifier ». La vraie raison (le macro-lot mêle électricité,
chauffage et ventilation ; Qualibat 8721 absente du profil) n'a pas été tranchée par le code.

**Pourquoi le code ramène presque tout à « à vérifier ».** Il ne dit « no-go » que s'il peut prouver qu'une
exigence n'est pas remplie, et « go » que si toutes les éliminatoires sont prouvées couvertes :

- chaque dossier contient au moins une éliminatoire qu'aucune règle du code ne sait contrôler (dépôt
  électronique obligatoire, références équivalentes, lot qui mêle plusieurs métiers…) ;
- la règle des qualifications voit que le niveau demandé (E3, CF2, MGTI) n'est pas au profil, mais ne conclut
  pas « non couverte » (26-114381, 26-107329, 26-110500) ; une citation qui contient « ou équivalent » ou
  plusieurs demandes n'est jamais tranchée ;
- une date écrite sans année (« jeudi 14 janvier à 12h », 26-112240) n'est pas vérifiable : la remise et les
  visites de ce dossier sont écartées, d'où « visite obligatoire sans date vérifiée ».

**4 dossiers ne peuvent pas finir en « go », quelle que soit la qualité de l'analyse.** Ce sont des raisons de
structure, trouvées par le code seul, sans appel au modèle :

| Dossier | Raison | Décision attendue par la référence |
|---|---|---|
| 26-107259 | règlement de consultation absent du DCE téléchargé | à vérifier (attendu) |
| 26-113791 | pièces non identifiées en partie illisibles (CMT des lots 1 à 3, pages image) | à vérifier (attendu) |
| 26-114149 | pièces non identifiées illisibles (pièces jointes et image scannée) | à vérifier (attendu) |
| 26-109698 | pièces non identifiées illisibles (plans de bâtiments dont le nom n'est pas reconnu) | **no-go** : un no-go reste possible (il passe avant « à vérifier »), pas un go |

## 2. Objectifs de la spec (§9) et résultats, sur les mêmes 10 dossiers

| Mesure | Objectif | agent_sonnet | fixe_sonnet | agent_haiku |
|---|---|---|---|---|
| Faux go | 0 | **0** | **0** | **0** |
| Décision finale correcte | ≥ 9/10 | 3/10 (non) | 4/10 (non), dont 1 no-go juste pour une raison discutable (26-113172, §1) | 3/10 (non) |
| Décision proposée par le modèle correcte | – | 7/10 | 6/10 | 5/10 |
| Éliminatoires trouvées | ≥ 95 % | 74 % (23/31) (non) | 90 % (28/31) (non) | 61 % (19/31) (non) |
| Dates exactes | 100 % | 67 % (24/36) (non) | 92 % (33/36) (non) | 53 % (19/36) (non) |
| dont date de remise exacte | 100 % | 9/10 | 9/10 | 8/10 |
| Pièces trouvées | ≥ 95 % | 19 % (22/114) (non) | 66 % (75/114) (non) | 15 % (17/114) (non) |
| Citations vérifiées par le code | ≥ 95 % | 95 % (95/100) (oui) | 93 % (256/275) (non) | 91 % (86/94) (non) |
| Coût par dossier | ≤ 0,50 $ | 0,18 $ (max 0,23 $) (oui) | 0,23 $ (max 0,30 $) (oui) | 0,015 $ (max 0,019 $) (oui) |
| Durée moyenne | – | 35 s | 68 s | 57 s |
| Étapes (appels d'outils) | ≤ 40 | 19 à 38 | 2 appels | 34 à 40 |

Sur les 2 dossiers relus en entier par Michael (pièces et citations complètes) : pièces 7/42 et citations 15/18
pour agent_sonnet ; 22/42 et 49/58 pour fixe_sonnet ; 8/42 et 23/26 pour agent_haiku.

**Comment lire ces chiffres.** Une éliminatoire attendue compte comme trouvée si une exigence du modèle, notée
éliminatoire, est dans la même pièce, à ± 1 page, avec au moins la moitié des mots pleins de la référence ; chaque
exigence du modèle ne valide qu'une seule attendue (appariement un à un). Notée sous un autre type, elle compte
comme « vue » : 24/31 pour agent_sonnet, 28/31 pour fixe_sonnet, 21/31 pour agent_haiku. Les pièces sont mesurées
de la même façon sur les exigences de type « pièce » : l'agent ne note que les pièces qui lui semblent
importantes, pas la liste complète.

Mémoire et juge (brouillon Sonnet, juge Opus), sur les analyses d'agent_sonnet des 5 dossiers attendus « go » ou
« à vérifier » :

| Mesure | Objectif | Résultat |
|---|---|---|
| Note du juge | ≥ 4/5 | moyenne 4,0/5 ; 3 brouillons sur 5 à 4 ou plus (notes 5, 3, 3, 4, 5) |
| Informations inventées (selon le juge) | 0 | 4, dans 2 brouillons sur 5 (non) |

Les 4 « inventions » : deux numéros de page (« CCTP p. 68 », « CCAP p. 9 ») que le brouillon donne sans source,
une expérience de « suivi des installations » (maintenance) que le profil ne contient pas, et une affirmation
générale (« nous maîtrisons les matériels… »). Le contrôle du code (`controler_memoire`) avait signalé cette
dernière, pas les trois autres. Aucun brouillon n'invente de référence, de client, de qualification ni de prix.
Le juge relève aussi que les critères extraits sont souvent regroupés en un seul (« Valeur technique 60 %… ») :
sur 26-113791, quatre sous-critères ont été écartés et ne sont pas traités.

## 3. Configuration retenue : fixe_sonnet pour l'extraction

- **Même sécurité partout** : 0 faux go dans les trois configurations, grâce aux contrôles du code.
- **fixe_sonnet** (deux appels fixes : le règlement, puis les pages trouvées par mots clés) relève nettement plus
  que l'agent : éliminatoires 90 % contre 74 %, dates 92 % contre 67 %, pièces 66 % contre 19 %. C'est ce que le
  code et la personne utilisent. Il coûte un peu plus (0,23 $ contre 0,18 $) et prend deux fois plus de temps
  (68 s contre 35 s), en restant sous le plafond de 0,50 $.
- **La décision finale ne départage pas les deux** : le 4/10 du pipeline fixe contre 3/10 pour l'agent vient
  seulement du no-go sur 26-113172, juste mais pour une raison discutable (la qualification amiante du lot 1, §1).
  Le choix de fixe_sonnet repose sur l'extraction, pas sur la décision.
- **agent_sonnet** propose plus souvent la bonne décision (7/10 contre 6/10) et ses citations sont un peu plus
  sûres (95 % contre 93 %), mais la décision proposée est de toute façon remplacée par celle du code.
- **agent_haiku** coûte 12 fois moins (0,015 $) mais relève le moins (61 % des éliminatoires, 53 % des dates) et
  finit au bord du plafond d'étapes (34 à 40).

Réserve : le mémoire et le juge ont été mesurés sur les analyses d'agent_sonnet, faites avant que la comparaison
soit complète ; ils n'ont pas été refaits sur celles de fixe_sonnet.

## 4. Plafonds

`MAX_ETAPES` (40) et `MAX_COUT_DOSSIER_USD` (0,50 $) **n'ont pas été modifiés** : aucune analyse ne les a
atteints. Au plus 0,30 $ par dossier, même pour les DCE de 838 à 1 199 pages (l'agent cherche et lit les pages
utiles ; le pipeline fixe lit au plus 30 pages du règlement et 18 pages cherchées). Sonnet est monté à 38 étapes
sur 40, Haiku à 40 sur 40 en appelant « terminer » à la dernière : le plafond d'étapes est juste suffisant.

## 5. Déroulé et dépenses

| Passage | Budget | Dépensé | Remarque |
|---|---|---|---|
| agent_sonnet | 5,00 $ | 1,764 $ | 10/10 dossiers, tous terminés |
| fixe_sonnet, 1er passage | 1,00 $ | 1,030 $ | 4 dossiers complets, 26-109698 coupé par le reste du budget. Coût estimé au départ 0,10 $ par dossier, mesuré 0,21 $ en moyenne : estimation corrigée. Dépassement de 0,03 $ : le pipeline fixe ne contrôle le plafond qu'avant son 2e appel. |
| fixe_sonnet, complément | 1,60 $ | 1,380 $ | les 5 dossiers restants + 26-109698 refait ; fusionné avec le 1er passage dans le rapport `_final` |
| agent_haiku | 1,00 $ | 0,151 $ | 10/10 dossiers, tous terminés |
| mémoire + juge | 1,50 $ | 0,515 $ + ≈ 0,1 $ | 5 dossiers. Un premier essai a échoué (le modèle juge refuse un outil imposé, erreur 400) après un brouillon déjà payé, estimé à 0,1 $ ; corrigé puis relancé. |
| **Total** | | **≈ 4,94 $** | sur les 15 $ du projet |

Le mémoire n'a été fait que sur 5 dossiers : les 10 finissaient « à vérifier » chez agent_sonnet, et 10 brouillons
jugés dépassaient le budget de 1,50 $.

**Chiffres remplacés.** Un premier rapport comparait fixe_sonnet sur 4 dossiers seulement : les 4 premiers du
jeu (de 108 à 1 199 pages), plus un 5e coupé. Il comptait aussi une même exigence du modèle pour plusieurs
attendues. Les chiffres ci-dessus remplacent ceux-là : 10 dossiers pour chaque configuration, appariement un à un
(les pièces d'agent_sonnet passent de 26 % à 19 %), et taux de remise calculé sur les seuls dossiers dont la
référence donne une remise.

## 6. Limites

- **10 dossiers seulement** : un dossier fait 10 points. Les conclusions sont des tendances.
- **Pièces et citations** : la liste complète des pièces n'a été relue par Michael que sur 2 dossiers ; sur les
  8 autres, la référence liste les pièces « au mieux », le taux de pièces est donc indicatif.
- **4 dossiers ne peuvent pas finir en « go »** pour des raisons de structure (§1), ce qui plafonne l'accord
  possible sur la décision ; 3 d'entre eux étaient attendus « à vérifier ».
- **Règles de lecture ajustées avant la mesure** : après avoir vu la structure des DCE (noms des pièces, pages
  blanches, pièces scannées), pas les réponses du modèle. Elles n'ont pas été touchées après.
- **Le juge est un modèle** (Opus) : sa note n'a pas été comparée à celle d'une personne ; deux de ses
  « inventions » (numéros de page) sont discutables.
- **Un seul passage par configuration** : la variation d'un passage à l'autre n'est pas mesurée.
- Les plafonds de coût sont des estimations faites avant chaque appel : le pipeline fixe peut les dépasser
  d'un appel (0,03 $ ici).
