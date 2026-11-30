# Mesure des dossiers : fixe_sonnet (30/11/2026)

**PARTIEL** : budget atteint ou erreur, 5 dossier(s) non mesuré(s) : 26-113172, 26-110500, 26-107259, 26-113791, 26-114149.

Modèle claude-sonnet-5-5 ; 5 dossiers ; date de référence = date de parution ; plafond par dossier 0.50 $, 40 étapes ; budget 1.00 $.

## Sécurité d'abord

- **Faux go** (décision finale « go » alors que la référence n'est pas « go ») : **0** (objectif 0).
- Faux go proposés par l'agent avant les contrôles du code : 0.

Décision finale (après les contrôles du code) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 0 | 0 | 2 |
| no-go | 0 | 0 | 3 |
| a_verifier | 0 | 0 | 0 |

Décision proposée par l'agent (avant les contrôles) :

| Attendu \ décision | go | no-go | a_verifier | aucune |
|---|---|---|---|---|
| go | 1 | 0 | 1 | 0 |
| no-go | 0 | 2 | 0 | 1 |
| a_verifier | 0 | 0 | 0 | 0 |

## Objectifs (spec §9)

| Mesure | Résultat | Objectif | Atteint |
|---|---|---|---|
| Éliminatoires trouvées | 88 % (15/17) | ≥ 95 % | non |
| Dates exactes | 100 % (19/19) | ≥ 100 % | oui |
| Pièces trouvées | 64 % (46/72) | ≥ 95 % | non |
| Citations vérifiées | 92 % (136/148) | ≥ 95 % | non |
| Décision correcte | 0 % (0/5) | ≥ 90 % | non |
| Coût moyen par dossier | 0.206 $ (max 0.296 $) | ≤ 0.50 $ | oui |

Autres : éliminatoires vues sous un autre type 88 % (15/17) ; date de remise exacte 100 % (5/5) ; décision de l'agent correcte 60 % (3/5) ; durée moyenne 63 s ; analyses partielles : 26-109698.

Dossiers relus en entier (2) : pièces 57 % (24/42), citations 84 % (49/58).

Coût total : 1.0299 $.

## Par dossier

| Dossier | Attendu | Agent | Final | Élim. | Dates | Remise | Pièces | Citations | Coût $ | Étapes | Arrêt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 26-112240 | go | go | a_verifier | 2/2 | 6/6 | oui | 11/21 | 25/32 | 0.244 | 2 | termine |
| 26-114381 | no-go | no-go | a_verifier | 4/4 | 4/4 | oui | 13/21 | 24/26 | 0.180 | 2 | termine |
| 26-111809 | go | a_verifier | a_verifier | 0/0 | 2/2 | oui | 8/11 | 25/25 | 0.195 | 2 | termine |
| 26-107329 | no-go | no-go | a_verifier | 6/7 | 2/2 | oui | 10/11 | 35/35 | 0.296 | 2 | termine |
| 26-109698 | no-go | – | a_verifier | 3/4 | 5/5 | oui | 4/8 | 27/30 | 0.115 | 1 | max_cout |

## Manques

- 26-107329 : éliminatoires manquées ['Montant maximum annuel du lot 1 : 4 300 000 € HT (au-delà du maximum de 1 500 000 € du profil)'] ; dates manquées aucune.
- 26-109698 : éliminatoires manquées ["L'électricité fait partie du lot 1, travaux tous corps d'état (pas de lot électricité séparé)"] ; dates manquées aucune.

## Raisons de la décision finale (premières alertes du code)

- 26-112240 (a_verifier) : Décision de l'agent « go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Visite obligatoire du site, sur demande d'accès préalable (condition de participation). » (TF049 748 - Ccas Gd Ch - RC VF p.11) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Fournir une déclaration de banque ou la preuve d'une assurance pour les risques professionnels. » (TF049 748 - Ccas Gd Ch - RC VF p.8) : aucune règle du code ne s'applique.
- 26-114381 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Qualification minimale exigée des entreprises soumissionnaires : E3 – Classe 4 (suivant CCAP). » (CCTP Lot N°1 ELEC-IndA p.11) : aucune règle du code ne s'applique. / Éliminatoire à vérifier à la main : « Fournir une liste de références équivalentes dans le mémoire technique, notamment postes HT-BT et distributions de sécurité. » (CCTP Lot N°1 ELEC-IndA p.11) : aucune règle du code ne
- 26-111809 (a_verifier) : Éliminatoire à vérifier à la main : « Réponse électronique obligatoire via la plateforme Maximilien ; les plis papier sont éliminés d'office. » (2619-RC-261117 p.7) : aucune règle du code ne s'applique. / Exigence notée non éliminatoire par l'agent, à vérifier : « Le cas échéant, fournir les délégations de pouvoir des personnes habilitées à représenter le candidat ou chaque membre du groupement. » (2619-RC-261117 p.6) : a / Exigence notée non éliminatoire par l'agent, à vérifier : « Fournir une déclaration du chiffre d'affaires global (et du domaine d'activité) sur les trois derniers exercices disponibles (aucun minimum chiffré n'est fixé).
- 26-107329 (a_verifier) : Règlement de consultation tronqué : seules les 19 premières pages (30 pages ou 60000 caractères au plus) ont été lues. / Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Qualification QUALIFELEC CF2 ou CF3 (courant faible) ou équivalent exigée » (2600940_RC_commun_V2 p.9) : qualifelec au profil, mais pas « cf2 cf3 ».
- 26-109698 (a_verifier) : L'agent n'a pas donné de décision ; décision du code : « a_verifier ». / Éliminatoire à vérifier à la main : « Visite du site obligatoire, uniquement sur rendez-vous » (2601043_RC modifié 30.11.2026 p.5) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Insérer l'attestation de visite dans l'offre, sous peine d'élimination » (2601043_RC modifié 30.11.2026 p.5) : aucune règle du code ne s'applique.
