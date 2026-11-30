from pathlib import Path

from agent_ao.dossier.index import IndexDossier
from agent_ao.dossier.lecture import Page, lire_dossier

DCE = Path(__file__).parent / "fixtures" / "dce_invente"


def _index():
    return IndexDossier(lire_dossier(DCE))


def test_chercher_qualifelec_trouve_la_bonne_page():
    resultats = _index().chercher("qualification QUALIFELEC exigée")
    page, score = resultats[0]
    assert (page.piece, page.numero) == ("RC", 3)
    assert score > 0


def test_chercher_ignore_accents_et_casse():
    page, _ = _index().chercher("CHIFFRE D'AFFAIRES minimum")[0]
    assert (page.piece, page.numero) == ("RC", 3)


def test_chercher_limite_n_et_sans_resultat():
    idx = _index()
    assert len(idx.chercher("article", n=2)) == 2
    assert idx.chercher("zzzinconnu") == []
    assert idx.chercher("") == []


def test_page_et_pieces():
    idx = _index()
    assert idx.page("CCAP", 2).numero == 2
    assert idx.page("CCAP", 99) is None
    assert idx.page("INCONNU", 1) is None
    assert ("RC", 3) in idx.pieces() and ("CCTP", 4) in idx.pieces()
    assert idx.pieces() == sorted(idx.pieces())


def test_index_vide():
    assert IndexDossier([]).chercher("x") == []


def _p(n, texte):
    return Page(piece="P", numero=n, texte=texte + " " * 30, lisible=True)


def test_un_mot_present_est_toujours_trouve_quel_que_soit_le_corpus():
    # 1 page : IDF négatif ; 2 pages dont 1 avec le mot : IDF nul ; mot dans toutes les pages
    un = IndexDossier([_p(1, "visite obligatoire")])
    assert [p.numero for p, _ in un.chercher("visite")] == [1]
    deux = IndexDossier([_p(1, "visite obligatoire"), _p(2, "remise des offres")])
    assert [p.numero for p, _ in deux.chercher("visite")] == [1]
    quatre = IndexDossier([_p(1, "visite"), _p(2, "visite visite"), _p(3, "autre"), _p(4, "rien")])
    res = [p.numero for p, _ in quatre.chercher("visite")]
    assert sorted(res) == [1, 2] and res[0] == 2
    toutes = IndexDossier([_p(1, "visite a"), _p(2, "visite b"), _p(3, "visite c")])
    assert len(toutes.chercher("visite")) == 3
