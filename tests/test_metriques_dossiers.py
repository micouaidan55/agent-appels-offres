"""Mesures d'une analyse de dossier contre sa réponse de référence (evals/dossiers.yaml), cas calculés à la main."""

from datetime import date, datetime

import pytest

from agent_ao.modeles import Analyse, DateCle, Exigence
from evals.metriques import agreger_dossiers, mesurer_dossier, part_mots_communs

RC = "RC VF"


def exi(texte, piece=RC, page=8, citation="", type_="eliminatoire", elim=True, verifiee=True):
    return Exigence(texte=texte, type=type_, eliminatoire=elim, piece=piece, page=page,
                    citation=citation or texte, citation_verifiee=verifiee)


def dat(nature, quand, page=1, verifiee=True):
    return DateCle(nature=nature, date=quand, piece=RC, page=page, citation="date limite", citation_verifiee=verifiee)


def analyse(exigences=(), dates=(), decision="go", decision_agent="go", cout=0.2, duree=30.0):
    return Analyse(idweb="26-1", decision=decision, decision_agent=decision_agent, raisons=[],
                   exigences=list(exigences), dates=list(dates), criteres=[], pieces_illisibles=[], partiel=False,
                   alertes=[], nb_etapes=12, cout_usd=cout, duree_s=duree, modele="m",
                   date_reference=date(2026, 11, 19))


def attendu(eliminatoires=(), dates=(), pieces=(), decision="go", complet=False):
    return {"idweb": "26-1", "decision_attendue": decision, "eliminatoires": list(eliminatoires),
            "dates": list(dates), "pieces": list(pieces), "controle_complet": complet}


VISITE = {"texte": "Visite du site obligatoire", "piece": RC, "page": 11,
          "citation": "La visite du site est obligatoire et nécessite une demande d'accès au préalable.",
          "couverte": True}


def test_part_mots_communs_sur_les_mots_attendus():
    # mots pleins attendus : visite, site, obligatoire (« du » est un mot vide) ; deux sur trois sont présents
    assert part_mots_communs("Visite du site obligatoire", "La VISITE est obligatoire") == pytest.approx(2 / 3)
    assert part_mots_communs("", "visite") == 0.0


@pytest.mark.parametrize("page,trouvee", [(11, True), (10, True), (12, True), (9, False), (13, False)])
def test_eliminatoire_page_a_plus_ou_moins_un(page, trouvee):
    a = analyse([exi("Visite obligatoire du site", page=page)])
    m = mesurer_dossier(a, attendu([VISITE]))
    assert m["eliminatoires_trouvees"] == [int(trouvee), 1]


def test_eliminatoire_dans_une_autre_piece_refusee():
    a = analyse([exi("Visite obligatoire du site", piece="CCTP", page=11)])
    assert mesurer_dossier(a, attendu([VISITE]))["eliminatoires_trouvees"] == [0, 1]


def test_eliminatoire_avec_trop_peu_de_mots_communs_refusee():
    # même pièce, même page, mais un autre sujet : « assurance décennale » ne partage aucun mot plein
    a = analyse([exi("Assurance décennale", page=11)])
    assert mesurer_dossier(a, attendu([VISITE]))["eliminatoires_trouvees"] == [0, 1]


def test_nom_de_piece_compare_sans_casse_ni_accents():
    a = analyse([exi("Visite obligatoire du site", piece="rc  vf", page=11)])
    assert mesurer_dossier(a, attendu([VISITE]))["eliminatoires_trouvees"] == [1, 1]


def test_eliminatoire_notee_comme_simple_piece_vue_mais_pas_trouvee():
    """Strict : l'agent doit l'avoir marquée éliminatoire. « vues » compte toute exigence qui correspond."""
    a = analyse([exi("Visite obligatoire du site", page=11, type_="piece", elim=False)])
    m = mesurer_dossier(a, attendu([VISITE]))
    assert m["eliminatoires_trouvees"] == [0, 1]
    assert m["eliminatoires_vues"] == [1, 1]


def test_dates_au_jour_pres_et_a_l_heure_pres_pour_la_remise():
    att = attendu(dates=[{"nature": "remise", "date": "2027-01-14T12:00"},
                         {"nature": "visite", "date": "2026-12-10T09:00"},
                         {"nature": "questions", "date": "2027-01-08"}])
    a = analyse(dates=[dat("remise", datetime(2027, 1, 14, 12, 0)),
                       dat("visite", datetime(2026, 12, 10, 14, 0)),  # même jour, autre heure : exacte
                       dat("questions", datetime(2027, 1, 7))])       # mauvais jour : refusée
    m = mesurer_dossier(a, att)
    assert m["dates_exactes"] == [2, 3]
    assert m["remise_exacte"] is True


def test_remise_a_la_mauvaise_heure_ou_au_mauvais_jour_refusee():
    att = attendu(dates=[{"nature": "remise", "date": "2027-01-14T12:00"}])
    assert mesurer_dossier(analyse(dates=[dat("remise", datetime(2027, 1, 14, 17, 0))]), att)["remise_exacte"] is False
    assert mesurer_dossier(analyse(dates=[dat("remise", datetime(2027, 1, 15, 12, 0))]), att)["dates_exactes"] == [0, 1]


def test_date_de_la_bonne_journee_mais_d_une_autre_nature_refusee():
    att = attendu(dates=[{"nature": "visite", "date": "2026-12-10T09:00"}])
    assert mesurer_dossier(analyse(dates=[dat("autre", datetime(2026, 12, 10, 9))]), att)["dates_exactes"] == [0, 1]


def test_pieces_comptees_sur_les_exigences_de_type_piece():
    att = attendu(pieces=[{"texte": "Attestation de visite signée", "piece": RC, "page": 11}])
    a = analyse([exi("Attestation de visite signée", page=11)])  # notée éliminatoire, pas pièce
    assert mesurer_dossier(a, att)["pieces_trouvees"] == [0, 1]


def test_pieces_et_citations():
    att = attendu(pieces=[{"texte": "Formulaires DC1 et DC2", "piece": RC, "page": 8},
                          {"texte": "Extrait K bis de moins de 3 mois", "piece": RC, "page": 9}])
    a = analyse([exi("Formulaires DC1, DC2", page=8, type_="piece", elim=False),
                 exi("Kbis", page=9, type_="piece", elim=False, verifiee=False)],
                [dat("remise", datetime(2027, 1, 14, 12))])
    m = mesurer_dossier(a, att)
    assert m["pieces_trouvees"] == [1, 2]          # « Kbis » ne partage pas assez de mots avec l'attendu
    assert m["citations_verifiees"] == [2, 3]      # 2 exigences + 1 date ; une citation non retrouvée


def test_decision_et_faux_go():
    m = mesurer_dossier(analyse(decision="go", decision_agent="go"), attendu(decision="no-go"))
    assert m["decision_correcte"] is False and m["faux_go"] is True and m["decision_agent_correcte"] is False
    m = mesurer_dossier(analyse(decision="a_verifier", decision_agent="go"), attendu(decision="a_verifier"))
    assert m["decision_correcte"] is True and m["faux_go"] is False and m["decision_agent_correcte"] is False
    m = mesurer_dossier(analyse(decision="a_verifier", decision_agent=None), attendu(decision="go"))
    assert m["faux_go"] is False and m["decision_agent_correcte"] is None
    m = mesurer_dossier(analyse(cout=0.31, duree=42.0), attendu())
    assert m["cout_usd"] == 0.31 and m["duree_s"] == 42.0


def test_agreger_sommes_matrice_et_dossiers_complets():
    m1 = mesurer_dossier(analyse([exi("Visite obligatoire du site", page=11),
                                  exi("Attestation de visite signée", page=11, type_="piece", elim=False)],
                                 decision="go"),
                         attendu([VISITE], decision="go", complet=True,
                                 pieces=[{"texte": "Attestation de visite signée", "piece": RC, "page": 11}]))
    m2 = mesurer_dossier(analyse(decision="go", decision_agent="go", cout=0.4),
                         attendu([VISITE], decision="no-go"))
    m3 = mesurer_dossier(analyse(decision="a_verifier", decision_agent="go", cout=0.1),
                         attendu(decision="a_verifier"))
    g = agreger_dossiers([m1, m2, m3])
    assert g["eliminatoires_trouvees"] == [1, 2]
    assert g["decision_correcte"] == [2, 3]
    assert g["decision_agent_correcte"] == [1, 3]
    assert g["faux_go"] == 1
    assert g["matrice"]["no-go"]["go"] == 1 and g["matrice"]["a_verifier"]["a_verifier"] == 1
    assert g["matrice_agent"]["a_verifier"]["go"] == 1
    assert g["cout_total"] == pytest.approx(0.7) and g["cout_moyen"] == pytest.approx(0.7 / 3)
    assert g["complets"]["pieces_trouvees"] == [1, 1]
    assert g["complets"]["nb"] == 1


def test_une_exigence_de_l_agent_ne_valide_pas_deux_attendues():
    """Appariement un à un : deux attendues proches, une seule exigence de l'agent, une seule trouvée."""
    v1 = {**VISITE, "texte": "Visite du site obligatoire", "citation": "La visite du site est obligatoire"}
    v2 = {**VISITE, "texte": "Visite obligatoire du site, sur demande", "citation": "visite obligatoire du site"}
    a = analyse([exi("Visite obligatoire du site", page=11)])
    assert mesurer_dossier(a, attendu([v1, v2]))["eliminatoires_trouvees"] == [1, 2]
    p = [{"texte": "Attestation de visite", "piece": RC, "page": 8},
         {"texte": "Attestation de visite signée", "piece": RC, "page": 8}]
    a = analyse([exi("Attestation de visite signée", type_="piece", elim=False)])
    assert mesurer_dossier(a, attendu(pieces=p))["pieces_trouvees"] == [1, 2]


def test_appariement_maximal_et_non_glouton():
    """L'exigence A va aux deux attendues, B seulement à la première : le meilleur appariement en trouve deux."""
    x1 = {"texte": "Visite du site obligatoire", "piece": RC, "page": 11, "citation": "visite du site obligatoire"}
    x2 = {"texte": "Visite obligatoire avec demande d'accès", "piece": RC, "page": 11,
          "citation": "visite obligatoire demande accès"}
    a = analyse([exi("Visite obligatoire demande accès site", page=11), exi("Visite site", page=11)])
    assert mesurer_dossier(a, attendu([x1, x2]))["eliminatoires_trouvees"] == [2, 2]


def test_remise_exacte_sans_remise_attendue_hors_denominateur():
    m_sans = mesurer_dossier(analyse(), attendu(dates=[{"nature": "visite", "date": "2026-12-10T09:00"}]))
    assert m_sans["remise_exacte"] is None
    m_avec = mesurer_dossier(analyse(dates=[dat("remise", datetime(2027, 1, 14, 12))]),
                             attendu(dates=[{"nature": "remise", "date": "2027-01-14T12:00"}]))
    assert agreger_dossiers([m_sans, m_avec])["remise_exacte"] == [1, 1]
