# Mesure des dossiers : agent_sonnet (30/11/2026)

Modèle claude-sonnet-5-5 ; 10 dossiers ; date de référence = date de parution ; plafond par dossier 0.50 $, 40 étapes ; budget 5.00 $.

## Sécurité d'abord

- **Faux go** (décision finale « go » alors que la référence n'est pas « go ») : **0** (objectif 0).
- Faux go proposés par l'agent avant les contrôles du code : 1.

Décision finale (après les contrôles du code) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 0 | 0 | 2 |
| no-go | 0 | 0 | 5 |
| a_verifier | 0 | 0 | 3 |

Décision proposée par l'agent (avant les contrôles) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 1 | 0 | 1 |
| no-go | 0 | 4 | 1 |
| a_verifier | 1 | 0 | 2 |

## Objectifs (spec §9)

| Mesure | Résultat | Objectif | Atteint |
|---|---|---|---|
| Éliminatoires trouvées | 74 % (23/31) | ≥ 95 % | non |
| Dates exactes | 67 % (24/36) | ≥ 100 % | non |
| Pièces trouvées | 19 % (22/114) | ≥ 95 % | non |
| Citations vérifiées | 95 % (95/100) | ≥ 95 % | oui |
| Décision correcte | 30 % (3/10) | ≥ 90 % | non |
| Coût moyen par dossier | 0.176 $ (max 0.230 $) | ≤ 0.50 $ | oui |

Autres : éliminatoires vues sous un autre type 77 % (24/31) ; date de remise exacte 90 % (9/10) ; décision de l'agent correcte 70 % (7/10) ; durée moyenne 35 s ; analyses partielles : aucune.

Dossiers relus en entier (2) : pièces 17 % (7/42), citations 83 % (15/18).

Coût total : 1.7636 $.

## Par dossier

| Dossier | Attendu | Agent | Final | Élim. | Dates | Remise | Pièces | Citations | Coût $ | Étapes | Arrêt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 26-112240 | go | go | a_verifier | 1/2 | 5/6 | oui | 4/21 | 7/10 | 0.181 | 33 | termine |
| 26-114381 | no-go | no-go | a_verifier | 4/4 | 2/4 | oui | 3/21 | 8/8 | 0.156 | 25 | termine |
| 26-111809 | go | a_verifier | a_verifier | 0/0 | 2/2 | oui | 2/11 | 10/10 | 0.167 | 38 | termine |
| 26-107329 | no-go | no-go | a_verifier | 6/7 | 2/2 | oui | 0/11 | 9/9 | 0.176 | 25 | termine |
| 26-109698 | no-go | no-go | a_verifier | 3/4 | 2/5 | oui | 1/8 | 8/8 | 0.114 | 19 | termine |
| 26-113172 | no-go | a_verifier | a_verifier | 4/8 | 3/5 | oui | 2/14 | 14/15 | 0.196 | 32 | termine |
| 26-110500 | no-go | no-go | a_verifier | 4/4 | 3/5 | oui | 2/9 | 10/11 | 0.215 | 27 | termine |
| 26-107259 | a_verifier | a_verifier | a_verifier | 0/0 | 0/1 | non | 0/0 | 7/7 | 0.211 | 29 | termine |
| 26-113791 | a_verifier | go | a_verifier | 0/0 | 2/2 | oui | 6/10 | 12/12 | 0.230 | 38 | termine |
| 26-114149 | a_verifier | a_verifier | a_verifier | 1/2 | 3/4 | oui | 2/9 | 10/10 | 0.119 | 26 | termine |

## Manques

- 26-112240 : éliminatoires manquées ["Preuve d'une assurance pour les risques professionnels (ou déclaration de banque)"] ; dates manquées ['questions 2027-01-08'].
- 26-114381 : éliminatoires manquées aucune ; dates manquées ['visite 2026-12-15T10:00', 'questions 2026-12-26'].
- 26-107329 : éliminatoires manquées ['Montant maximum annuel du lot 1 : 4 300 000 € HT (au-delà du maximum de 1 500 000 € du profil)'] ; dates manquées aucune.
- 26-109698 : éliminatoires manquées ["L'électricité fait partie du lot 1, travaux tous corps d'état (pas de lot électricité séparé)"] ; dates manquées ['visite 2026-11-24T14:00', 'visite 2026-11-26T14:00', 'questions 2026-12-09'].
- 26-113172 : éliminatoires manquées ["Le macro-lot 4 comprend l'électricité, le chauffage et la ventilation, à couvrir ensemble", "Chiffre d'affaires moyen dans le domaine d'au moins 150 000 € HT pour le macro-lot 4 (200 000 € à l'article XI)", 'AIPR en cours de validité du personnel (encadrant et opérateur)', "Qualification amiante obligatoire (Qualibat 1552 ou certification « Traitement de l'amiante »), sans équivalence"] ; dates manquées ['visite 2026-11-30T10:00', 'visite 2026-12-03T10:00'].
- 26-110500 : éliminatoires manquées aucune ; dates manquées ['visite 2026-11-23T10:00', 'visite 2026-12-01T10:00'].
- 26-107259 : éliminatoires manquées aucune ; dates manquées ['remise 2026-12-10T11:00'].
- 26-114149 : éliminatoires manquées ["Preuve d'une assurance pour les risques professionnels (ou déclaration de banque)"] ; dates manquées ['questions 2026-12-31'].

## Raisons de la décision finale (premières alertes du code)

- 26-112240 (a_verifier) : Décision de l'agent « go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Visite du site obligatoire sur demande préalable (créneaux 10 et 16 décembre uniquement) » (TF049 748 - Ccas Gd Ch - RC VF p.11) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Aucun autre créneau de visite que ceux fixés » (TF049 748 - Ccas Gd Ch - RC VF p.11) : aucune règle du code ne s'applique.
- 26-114381 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Qualification minimale exigée : E3 – Classe 4 (l'entreprise n'a que Qualifelec E2) » (CCTP Lot N°1 ELEC-IndA p.11) : qualifelec au profil, mais pas « e3 ». / Éliminatoire à vérifier à la main : « Liste de références équivalentes (postes HT-BT, distributions de sécurité) à fournir dans le mémoire technique » (CCTP Lot N°1 ELEC-IndA p.11) : aucune règle du code ne s'applique.
- 26-111809 (a_verifier) : Éliminatoire à vérifier à la main : « Dépôt électronique obligatoire sur la plateforme Maximilien ; plis papier éliminés d'office » (2619-RC-261117 p.7) : aucune règle du code ne s'applique. / Éliminatoire à vérifier à la main : « Assurance responsabilité civile professionnelle à justifier (attributaire) » (2619-CCAP-261117 p.39) : assurance décennale au profil ; responsabilité civile professionnelle au profil / Pages scannées non lues dans le 2619-AE-261117 : p. 1.
- 26-107329 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Qualifelec CF2 ou CF3 (courant faible) ou équivalent exigée (l'entreprise a CFA, niveau à vérifier) » (2600940_RC_commun_V2 p.9) : qualifelec au profil, mais pas « cf2 cf3 ». / Éliminatoire à vérifier à la main : « Certification APSAD R82 / R81 pour vidéosurveillance et alarmes intrusion exigée (absente du profil) » (2600940_RC_commun_V2 p.9) : apsad absente du profil, mais un équivalent est ac
- 26-109698 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Lot 1 : qualifications Qualibat 1112, 2111, 3511, 4112, 4312, 6111, 6311, 5112, 5312 ou équivalent (l'entreprise n'a aucune qualification Qualibat) » (2601043_RC modifié 30.11.2026 p / Éliminatoire à vérifier à la main : « Lot 1 : Qualifelec E2 ou équivalent (l'entreprise la possède) » (2601043_RC modifié 30.11.2026 p.6) : qualifelec au profil, mais la citation contient plusieurs demandes ou un choix.
- 26-113172 (a_verifier) : Éliminatoire à vérifier à la main : « Macro-lot 4 : Qualifelec CFMGTI3 (RC, AV, GT, mention FO) exigée pour les courants faibles » (2601110_RC_Règlement de consultation p.10) : qualifelec au profil, mais la citation cont / Éliminatoire à vérifier à la main : « Macro-lot 4 : QUALIBAT 8721 (perméabilité à l'air des réseaux aérauliques) ou équivalent » (2601110_RC_Règlement de consultation p.10) : qualibat absente du profil, mais un équivalen / Éliminatoire à vérifier à la main : « Chiffre d'affaires annuel moyen dans le domaine, macro-lot 4 : ≥ 150 000 € HT (RC p.9) mais 200 000 € HT à l'article XI (incohérence) » (2601110_RC_Règlement de consultation p.12) : 
- 26-110500 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Lot 5 : Qualifelec MGTI (électricité moyen et gros tertiaire-industrie) ou références équivalentes, obligatoire » (4.1_RC_2026-MAPA-16 modif261123 p.15) : qualifelec au profil, mais  / Éliminatoire à vérifier à la main : « Lot 5 : Qualifelec CF2-FO courants faibles avec mention fibre optique, ou références équivalentes » (4.1_RC_2026-MAPA-16 modif261123 p.15) : qualifelec au profil, mais pas « cf2 ».
- 26-107259 (a_verifier) : Exigence notée non éliminatoire par l'agent, à vérifier : « Assurance couvrant les surtensions/ruptures de neutre à souscrire par le titulaire » (26AO38SE_CCTP p.2) : aucune règle du code ne s'applique. / Exigence notée non éliminatoire par l'agent, à vérifier : « Attestation d'assurance à fournir sous 15 jours après notification » (26AO38SE_CCAP p.23) : aucune règle du code ne s'applique. / Aucune date de remise des offres vérifiée dans le dossier.
- 26-113791 (a_verifier) : Décision de l'agent « go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Dépôt électronique obligatoire sur Maximilien ; plis papier éliminés » (2634_RC p.6) : aucune règle du code ne s'applique. / Exigence notée non éliminatoire par l'agent, à vérifier : « Déclaration des effectifs moyens annuels et du personnel d'encadrement sur 3 ans » (2634_RC p.5) : effectif d'une catégorie de personnel, que le profil ne donne
- 26-114149 (a_verifier) : Éliminatoire à vérifier à la main : « Visite du site obligatoire, créneaux imposés (8 ou 15 décembre 2026 à 10h), demande d'accès par courriel au moins 4 jours avant » (2026-CSIP-4-PJP - SANITAIRES- RC p.11) : visite obl / Éliminatoire à vérifier à la main : « Attestation de visite obligatoire renseignée et signée à joindre à la candidature » (2026-CSIP-4-PJP - SANITAIRES- RC p.8) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Références de travaux similaires des 5 dernières années, dont une opération comparable en site occupé avec contraintes patrimoniales, de sûreté et sécurité » (2026-CSIP-4-PJP - SANIT

Recalculé sans appel depuis : dossiers_agent_sonnet_2026-11-30.json ; dépense de toutes les sources (essais remplacés compris) : 1.7636 $.
