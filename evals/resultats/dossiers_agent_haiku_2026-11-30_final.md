# Mesure des dossiers : agent_haiku (30/11/2026)

Modèle claude-haiku-5-5 ; 10 dossiers ; date de référence = date de parution ; plafond par dossier 0.50 $, 40 étapes ; budget 1.00 $.

## Sécurité d'abord

- **Faux go** (décision finale « go » alors que la référence n'est pas « go ») : **0** (objectif 0).
- Faux go proposés par l'agent avant les contrôles du code : 0.

Décision finale (après les contrôles du code) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 0 | 0 | 2 |
| no-go | 0 | 0 | 5 |
| a_verifier | 0 | 0 | 3 |

Décision proposée par l'agent (avant les contrôles) :

| Attendu \ décision | go | no-go | a_verifier |
|---|---|---|---|
| go | 0 | 0 | 2 |
| no-go | 0 | 2 | 3 |
| a_verifier | 0 | 0 | 3 |

## Objectifs (spec §9)

| Mesure | Résultat | Objectif | Atteint |
|---|---|---|---|
| Éliminatoires trouvées | 61 % (19/31) | ≥ 95 % | non |
| Dates exactes | 53 % (19/36) | ≥ 100 % | non |
| Pièces trouvées | 15 % (17/114) | ≥ 95 % | non |
| Citations vérifiées | 91 % (86/94) | ≥ 95 % | non |
| Décision correcte | 30 % (3/10) | ≥ 90 % | non |
| Coût moyen par dossier | 0.015 $ (max 0.019 $) | ≤ 0.50 $ | oui |

Autres : éliminatoires vues sous un autre type 68 % (21/31) ; date de remise exacte 80 % (8/10) ; décision de l'agent correcte 50 % (5/10) ; durée moyenne 57 s ; analyses partielles : aucune.

Dossiers relus en entier (2) : pièces 19 % (8/42), citations 88 % (23/26).

Coût total : 0.1512 $.

## Par dossier

| Dossier | Attendu | Agent | Final | Élim. | Dates | Remise | Pièces | Citations | Coût $ | Étapes | Arrêt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 26-112240 | go | a_verifier | a_verifier | 2/2 | 3/6 | oui | 5/21 | 15/17 | 0.014 | 40 | termine |
| 26-114381 | no-go | a_verifier | a_verifier | 2/4 | 3/4 | oui | 3/21 | 8/9 | 0.013 | 37 | termine |
| 26-111809 | go | a_verifier | a_verifier | 0/0 | 2/2 | oui | 4/11 | 10/10 | 0.011 | 39 | termine |
| 26-107329 | no-go | no-go | a_verifier | 4/7 | 2/2 | oui | 1/11 | 10/12 | 0.016 | 35 | termine |
| 26-109698 | no-go | a_verifier | a_verifier | 2/4 | 0/5 | non | 0/8 | 3/3 | 0.018 | 40 | termine |
| 26-113172 | no-go | no-go | a_verifier | 4/8 | 3/5 | oui | 1/14 | 12/14 | 0.013 | 35 | termine |
| 26-110500 | no-go | a_verifier | a_verifier | 4/4 | 3/5 | oui | 2/9 | 12/13 | 0.019 | 38 | termine |
| 26-107259 | a_verifier | a_verifier | a_verifier | 0/0 | 0/1 | non | 0/0 | 10/10 | 0.017 | 34 | termine |
| 26-113791 | a_verifier | a_verifier | a_verifier | 0/0 | 2/2 | oui | 1/10 | 4/4 | 0.014 | 39 | termine |
| 26-114149 | a_verifier | a_verifier | a_verifier | 1/2 | 1/4 | oui | 0/9 | 2/2 | 0.015 | 40 | termine |

## Manques

- 26-112240 : éliminatoires manquées aucune ; dates manquées ['visite 2026-12-16T10:00', 'visite 2026-12-16T15:00', 'questions 2027-01-08'].
- 26-114381 : éliminatoires manquées ["Attestations d'assurance responsabilité civile et d'assurance professionnelle", "Attestation d'assurance décennale (à produire par l'attributaire)"] ; dates manquées ['visite 2026-12-15T10:00'].
- 26-107329 : éliminatoires manquées ['Montant maximum annuel du lot 1 : 4 300 000 € HT (au-delà du maximum de 1 500 000 € du profil)', "Toutes les certifications demandées doivent être obtenues à l'attribution, sinon le candidat est écarté", 'Assurance contre les risques professionnels'] ; dates manquées aucune.
- 26-109698 : éliminatoires manquées ["L'électricité fait partie du lot 1, travaux tous corps d'état (pas de lot électricité séparé)", 'Lot 1 : Qualifelec E2 ou équivalent'] ; dates manquées ['remise 2026-12-18T17:00', 'visite 2026-11-24T14:00', 'visite 2026-11-26T14:00', 'visite 2026-12-07', 'questions 2026-12-09'].
- 26-113172 : éliminatoires manquées ["Le macro-lot 4 comprend l'électricité, le chauffage et la ventilation, à couvrir ensemble", "Chiffre d'affaires moyen dans le domaine d'au moins 150 000 € HT pour le macro-lot 4 (200 000 € à l'article XI)", 'AIPR en cours de validité du personnel (encadrant et opérateur)', "Qualification amiante obligatoire (Qualibat 1552 ou certification « Traitement de l'amiante »), sans équivalence"] ; dates manquées ['visite 2026-12-03T10:00', 'visite 2026-12-04T10:00'].
- 26-110500 : éliminatoires manquées aucune ; dates manquées ['visite 2026-12-01T10:00', 'visite 2026-12-03T15:00'].
- 26-107259 : éliminatoires manquées aucune ; dates manquées ['remise 2026-12-10T11:00'].
- 26-114149 : éliminatoires manquées ["Preuve d'une assurance pour les risques professionnels (ou déclaration de banque)"] ; dates manquées ['visite 2026-12-08T10:00', 'visite 2026-12-15T10:00', 'questions 2026-12-31'].

## Raisons de la décision finale (premières alertes du code)

- 26-112240 (a_verifier) : Éliminatoire à vérifier à la main : « Visite obligatoire du site avant remise de l'offre (candidature et attestation de visite à fournir) » (TF049 748 - Ccas Gd Ch - RC VF p.11) : visite obligatoire sans date à venir vér / Éliminatoire à vérifier à la main : « Attestation de visite obligatoire renseignée et signée, à joindre à la candidature » (TF049 748 - Ccas Gd Ch - RC VF p.8) : visite obligatoire sans date à venir vérifiée. / Éliminatoire à vérifier à la main : « Preuve d'assurance pour les risques professionnels à fournir avec la candidature » (TF049 748 - Ccas Gd Ch - RC VF p.8) : aucune règle du code ne s'applique.
- 26-114381 (a_verifier) : Éliminatoire à vérifier à la main : « Visite sur site obligatoire au PC Sécurité, le 08/12/2026 ou le 15/12/2026 à 10h, avec l'attestation de visite » (26NOVO25 - RC p.7) : aucune règle du code ne s'applique. / Exigence notée non éliminatoire par l'agent, à vérifier : « Pièces de candidature à fournir : DC1 et DC2 (ou DUME), attestations d'assurance RC et professionnelle, références, compte de résultats et CA, effectifs » (26NO / Éliminatoire à vérifier à la main : « Qualification minimale des entreprises soumissionnaires : E3 – Classe 4 (renvoi « suivant CCAP », qualification absente du CCAP lu) » (CCTP Lot N°1 ELEC-IndA p.11) : aucune règle du 
- 26-111809 (a_verifier) : Éliminatoire à vérifier à la main : « Assurance responsabilité civile professionnelle exigée (à produire sur demande, dans les 15 jours) » (2619-CCAP-261117 p.39) : assurance décennale au profil ; responsabilité civile p / Pages scannées non lues dans le 2619-AE-261117 : p. 1. / Pages scannées non lues dans le 2619-BPU-261117 : p. 1.
- 26-107329 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Qualification QUALIFELEC CF2 ou CF3 (courant faible) ou équivalent exigée pour les lots 1 et 2 » (2600940_RC_commun_V2 p.9) : qualifelec au profil, mais pas « cf2 cf3 ». / Éliminatoire à vérifier à la main : « Certification APSAD R82 / R81 pour la vidéosurveillance et les alarmes intrusion (ou équivalent) exigée pour les lots 1 et 2 » (2600940_RC_commun_V2 p.9) : apsad absente du profil, m
- 26-109698 (a_verifier) : Éliminatoire à vérifier à la main : « Lot 1 : qualification Qualibat (liste de codes) ou équivalent, plus Qualifelec E2 ou équivalent, à démontrer » (2601043_RC modifié 30.11.2026 p.6) : qualibat absente du profil, mais  / Éliminatoire à vérifier à la main : « Lot 2 : qualification Qualibat 9123 ou équivalent, à démontrer » (2601043_RC modifié 30.11.2026 p.6) : qualibat absente du profil, mais un équivalent est accepté. / Éliminatoire à vérifier à la main : « Visite sur site obligatoire, attestation à joindre à l'offre (sessions 24/11 et 26/11/2026 à 14h, 07/12/2026 possible) » (2601043_RC modifié 30.11.2026 p.5) : visite obligatoire sans
- 26-113172 (a_verifier) : Décision de l'agent « no-go » remplacée par « a_verifier » par les contrôles du code. / Éliminatoire à vérifier à la main : « Lot 4 : qualification QUALIFELEC CFMGTI3 (RC, AV, GT, mention FO) exigée pour les courants faibles » (2601110_RC_Règlement de consultation p.10) : qualifelec au profil, mais la citat / Éliminatoire à vérifier à la main : « Lot 4 : qualification QUALIBAT 8721 (mesures de perméabilité à l'air des réseaux aérauliques) exigée, ou qualification équivalente » (2601110_RC_Règlement de consultation p.10) : qua
- 26-110500 (a_verifier) : Éliminatoire à vérifier à la main : « Lot 5 : qualification Qualifélec MGTI (installations électriques Moyen et Gros Tertiaire-Industrie) exigée, ou références équivalentes ; obligatoire pour répondre au lot 5. » (4.1_RC / Éliminatoire à vérifier à la main : « Lot 5 : qualification Qualifélec CF2-FO (courants faibles, mention fibre optique) exigée, ou références équivalentes ; obligatoire pour répondre au lot 5. » (4.1_RC_2026-MAPA-16 modi / Éliminatoire à vérifier à la main : « Lot 5 : qualification Qualifélec Niveau E3 (installations électriques) exigée, ou références équivalentes ; obligatoire pour répondre au lot 5. » (4.1_RC_2026-MAPA-16 modif261123 p.1
- 26-107259 (a_verifier) : Éliminatoire à vérifier à la main : « Assurance couvrant les risques de surtensions d'origine électrique naturelle, accidentelle ou ruptures de neutre (exigée, à justifier) » (26AO38SE_CCTP p.2) : aucune règle du code ne / Éliminatoire à vérifier à la main : « Moyens humains minimums : chargé d'affaires, contrôleur terrain, équipe de maintenance (chef d'équipe, nacelle, monteur), et pour les travaux équipe travaux (chef d'équipe, 2 électri / Exigence notée non éliminatoire par l'agent, à vérifier : « Habilitation électrique B1T ou B2T (formation en organisme agréé CTST) pour tout travail sous tension, sur ordre écrit » (26AO38SE_CCTP p.7) : aucune règle du c
- 26-113791 (a_verifier) : Éliminatoire à vérifier à la main : « Attestation d'assurance responsabilité décennale en cours de validité à fournir (CCAP 5.1, sous 15 jours sur demande) » (2634_CCAP p.36) : assurance décennale au profil, mais le mont / Page(s) illisible(s), à lire par une personne : 2634-CMT_ lot 1 (page 1), 2634-CMT_ lot 2 (page 1), 2634-CMT_ lot 3 (page 1), 2634-CMT_ lot 4 (page 1), Relevé géomètre_23-01-24_Modifié (page 1), 914 - Bezons - Square Alb / Pages scannées non lues dans le 2634-AE - lot 1 : p. 1.
- 26-114149 (a_verifier) : Éliminatoire à vérifier à la main : « Visite obligatoire du site avant remise de l'offre (dates imposées 8 ou 15 décembre 2026, demande d'accès au préalable) » (2026-CSIP-4-PJP - SANITAIRES- RC p.11) : visite obligatoire / Page(s) illisible(s), à lire par une personne : PdJ Sanitaires St Chapelle-DCE-2026-11-18-r (page 1), PdJ Sanitaires St Chapelle-DCE-2026-11-18-r (page 1), 2026-01-14 11.09.51-saint chapelle nb (page 1), inauguratuion (p / Fichier d'impression sans texte ignoré : Print2023.

Recalculé sans appel depuis : dossiers_agent_haiku_2026-11-30.json ; dépense de toutes les sources (essais remplacés compris) : 0.1512 $.
