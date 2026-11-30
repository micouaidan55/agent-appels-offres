# Mesure des dossiers : fixe_sonnet (30/11/2026)

Modèle claude-sonnet-5-5 ; 6 dossiers ; date de référence = date de parution ; plafond par dossier 0.50 $, 40 étapes ; budget 1.60 $.

## Sécurité d'abord

- **Faux go** (décision finale « go » alors que la référence n'est pas « go ») : **0** (objectif 0).
- Faux go proposés par l'agent avant les contrôles du code : 1.

Décision finale (après les contrôles du code) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 0 | 0 | 0 |
| no-go | 0 | 1 | 2 |
| a_verifier | 0 | 0 | 3 |

Décision proposée par l'agent (avant les contrôles) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 0 | 0 | 0 |
| no-go | 0 | 1 | 2 |
| a_verifier | 1 | 0 | 2 |

## Objectifs (spec §9)

| Mesure | Résultat | Objectif | Atteint |
|---|---|---|---|
| Éliminatoires trouvées | 89 % (16/18) | ≥ 95 % | non |
| Dates exactes | 86 % (19/22) | ≥ 100 % | non |
| Pièces trouvées | 70 % (35/50) | ≥ 95 % | non |
| Citations vérifiées | 94 % (147/157) | ≥ 95 % | non |
| Décision correcte | 67 % (4/6) | ≥ 90 % | non |
| Coût moyen par dossier | 0.230 $ (max 0.286 $) | ≤ 0.50 $ | oui |

Autres : éliminatoires vues sous un autre type 89 % (16/18) ; date de remise exacte 83 % (5/6) ; décision de l'agent correcte 50 % (3/6) ; durée moyenne 68 s ; analyses partielles : aucune.

Dossiers relus en entier (0) : pièces –, citations –.

Coût total : 1.3796 $.

## Par dossier

| Dossier | Attendu | Agent | Final | Élim. | Dates | Remise | Pièces | Citations | Coût $ | Étapes | Arrêt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 26-109698 | no-go | a_verifier | a_verifier | 3/4 | 5/5 | oui | 6/8 | 28/31 | 0.258 | 2 | termine |
| 26-113172 | no-go | no-go | no-go | 7/8 | 3/5 | oui | 8/14 | 28/31 | 0.286 | 2 | termine |
| 26-110500 | no-go | a_verifier | a_verifier | 4/4 | 5/5 | oui | 7/9 | 23/26 | 0.283 | 2 | termine |
| 26-107259 | a_verifier | a_verifier | a_verifier | 0/0 | 0/1 | non | 0/0 | 15/15 | 0.141 | 2 | termine |
| 26-113791 | a_verifier | go | a_verifier | 0/0 | 2/2 | oui | 9/10 | 24/24 | 0.186 | 2 | termine |
| 26-114149 | a_verifier | a_verifier | a_verifier | 2/2 | 4/4 | oui | 5/9 | 29/30 | 0.226 | 2 | termine |

## Manques

- 26-109698 : éliminatoires manquées ["L'électricité fait partie du lot 1, travaux tous corps d'état (pas de lot électricité séparé)"] ; dates manquées aucune.
- 26-113172 : éliminatoires manquées ["Le macro-lot 4 comprend l'électricité, le chauffage et la ventilation, à couvrir ensemble"] ; dates manquées ['visite 2026-12-03T10:00', 'visite 2026-12-04T10:00'].
- 26-107259 : éliminatoires manquées aucune ; dates manquées ['remise 2026-12-10T11:00'].

## Raisons de la décision finale (premières alertes du code)

- 26-109698 (a_verifier) : Éliminatoire à vérifier à la main : « Visite sur site obligatoire, uniquement sur rendez-vous préalable. » (2601043_RC modifié 30.11.2026 p.5) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « L'attestation de visite doit être insérée dans l'offre, sous peine d'élimination. » (2601043_RC modifié 30.11.2026 p.5) : aucune règle du code ne s'applique. / Éliminatoire à vérifier à la main : « Lot 1 : qualifications Qualibat 1112, 2111, 3511, 4112, 4312, 6111, 6311, 5112, 5312 ou équivalent (équivalence à démontrer) : absentes du profil, groupement nécessaire. » (2601043_R
- 26-113172 (no-go) : Éliminatoire non couverte par le profil : « Qualification désamiantage (Qualibat 1552, AFAQ AFNOR ou Global Certification) exigée, sans équivalence. Le tableau des lots et le CCTP lot 1 la rattachent au lot 1 ; le lot 4  / Éliminatoire à vérifier à la main : « Visite sur site obligatoire, du 30 novembre au 4 décembre 2026. » (2601110_RC_Règlement de consultation p.8) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Macro-lot 4 : qualification QUALIFELEC CFMGTI3 (domaines RC, AV et GT, mention FO) pour les courants faibles. L'entreprise détient Qualifelec CFA, qui n'est pas la qualification dema
- 26-110500 (a_verifier) : Règlement de consultation tronqué : seules les 19 premières pages (30 pages ou 60000 caractères au plus) ont été lues. / Éliminatoire à vérifier à la main : « Visite du site obligatoire pour tous les lots ; l'offre d'un candidat n'ayant pas visité est éliminée. » (4.1_RC_2026-MAPA-16 modif261123 p.12) : visite obligatoire sans date à venir / Éliminatoire à vérifier à la main : « S'inscrire à la visite auprès de Mme Leman au plus tard 48 heures avant la visite, en indiquant l'identité des participants. » (4.1_RC_2026-MAPA-16 modif261123 p.12) : aucune règle d
- 26-107259 (a_verifier) : Aucune pièce nommée RC ou règlement de consultation : la première pièce (« 26AO38SE_AE_ ») est lue à sa place. / Exigence notée non éliminatoire par l'agent, à vérifier : « Travaux sur installations électriques réservés à des personnes qualifiées et habilitées (norme NF C18-510). » (26AO38SE_CCTP p.7) : aucune règle du code ne s'ap / Aucune date de remise des offres vérifiée dans le dossier.
- 26-113791 (a_verifier) : Décision de l'agent « go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Les plis papier (postaux ou déposés en mairie) sont éliminés d'office. » (2634_RC p.6) : aucune règle du code ne s'applique. / Exigence notée non éliminatoire par l'agent, à vérifier : « Fournir une déclaration du chiffre d'affaires global et du domaine d'activité (trois derniers exercices au maximum). » (2634_RC p.5) : chiffre d'affaires demand
- 26-114149 (a_verifier) : Éliminatoire à vérifier à la main : « Visite du site obligatoire, avec demande d'accès préalable » (2026-CSIP-4-PJP - SANITAIRES- RC p.11) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Justifier de garanties financières, techniques et professionnelles suffisantes » (2026-CSIP-4-PJP - SANITAIRES- RC p.9) : aucune règle du code ne s'applique. / Éliminatoire à vérifier à la main : « Déclaration de banques ou preuve d'assurance pour les risques professionnels » (2026-CSIP-4-PJP - SANITAIRES- RC p.7) : aucune règle du code ne s'applique.
