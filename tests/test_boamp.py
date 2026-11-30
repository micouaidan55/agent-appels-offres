import json
from datetime import date, datetime
from pathlib import Path

import httpx
import pytest

from agent_ao import config
from agent_ao.veille.boamp import URL_BOAMP, BoampIndisponible, lire_avis, recuperer_avis

FIXTURES = Path(__file__).parent / "fixtures" / "boamp"


def charger(nom):
    return json.loads((FIXTURES / nom).read_text(encoding="utf-8"))


def test_natures_contiennent_le_rectificatif():
    assert "RECTIFICATIF" in config.NATURES and "APPEL_OFFRE" in config.NATURES


def test_lire_avis_simple():
    a = lire_avis(charger("simple.json"))
    assert a.idweb == "26-109186" and a.nature == "APPEL_OFFRE"
    assert "lectricit" in a.objet and a.departements == ["75"]
    assert a.date_parution == date(2026, 11, 10)
    assert a.date_limite == datetime(2026, 12, 1, 12, 0)
    assert a.lots == []
    assert "marches-publics.info" in a.lien_consultation
    assert a.annonces_liees == []


def test_lire_avis_multilots():
    a = lire_avis(charger("multilots.json"))
    assert len(a.lots) >= 2 and any("lectri" in l.intitule.lower() for l in a.lots)
    assert a.lien_consultation and "marches-publics.gouv.fr" in a.lien_consultation


def test_lire_avis_sans_donnees_ne_plante_pas():
    a = lire_avis(charger("sans_donnees.json"))
    assert a.lots == [] and a.lien_consultation is None and a.montant_estime is None


def test_lire_avis_donnees_mal_formees_ne_plante_pas():
    brut = charger("simple.json")
    for abime in ("{pas du json", "[1, 2]", "null", "42", ""):
        brut["donnees"] = abime
        a = lire_avis(brut)
        assert a.lots == [] and a.lien_consultation is None


def test_lire_avis_champs_absents():
    a = lire_avis({"idweb": "26-1", "dateparution": "2026-11-02"})
    assert a.objet == "" and a.departements == [] and a.date_limite is None and a.annonces_liees == []
    with pytest.raises(ValueError):
        lire_avis({"objet": "sans identifiant"})


def test_lire_avis_lien_consultation_prefere():
    a = lire_avis(charger("initial_texte.json"))
    assert "/entreprise/consultation/" in a.lien_consultation
    assert a.montant_estime == 5404000.0


def test_lire_avis_rectificatif_date_structuree():
    a = lire_avis(charger("rectificatif.json"))
    assert a.nature == "RECTIFICATIF" and a.annonces_liees == ["26-94420"]
    assert a.date_limite == datetime(2026, 11, 13, 12, 0)


def test_lire_avis_rectificatif_date_en_texte():
    a = lire_avis(charger("rectificatif_texte.json"))
    assert a.annonces_liees == ["26-108904"]
    assert a.date_limite == datetime(2026, 12, 3, 12, 0)


def test_lire_avis_attribution():
    assert lire_avis(charger("attribution.json")).nature == "ATTRIBUTION"


def reponse(avis, total=None):
    return {"total_count": len(avis) if total is None else total, "results": avis}


def test_api_en_panne():
    transport = httpx.MockTransport(lambda r: httpx.Response(500, text="boum"))
    with pytest.raises(BoampIndisponible):
        recuperer_avis(date(2026, 11, 1), date(2026, 11, 2), client=httpx.Client(transport=transport))


def test_api_injoignable():
    def panne(requete):
        raise httpx.ConnectError("pas de réseau")

    with pytest.raises(BoampIndisponible):
        recuperer_avis(date(2026, 11, 1), date(2026, 11, 2), client=httpx.Client(transport=httpx.MockTransport(panne)))


def test_pagination_et_filtre():
    requetes = []
    avis = [{"idweb": f"26-{i}"} for i in range(250)]

    def repondre(requete):
        requetes.append(requete)
        p = requete.url.params
        debut = int(p["offset"])
        assert int(p["limit"]) == 100
        return httpx.Response(200, json=reponse(avis[debut:debut + 100], total=250))

    client = httpx.Client(transport=httpx.MockTransport(repondre))
    res = recuperer_avis(date(2026, 11, 1), date(2026, 11, 2), client=client)
    assert [r["idweb"] for r in res] == [a["idweb"] for a in avis]
    assert [r.url.params["offset"] for r in requetes] == ["0", "100", "200"]
    cond = requetes[0].url.params["where"]
    assert str(requetes[0].url).startswith(URL_BOAMP)
    for dep in config.DEPARTEMENTS_ZONE:
        assert f"code_departement='{dep}'" in cond
    for nature in config.NATURES:
        assert f"nature='{nature}'" in cond
    assert "2026-11-01" in cond and "2026-11-02" in cond


def test_plage_trop_grosse_decoupee_par_jour():
    fenetres = []

    def repondre(requete):
        cond = requete.url.params["where"]
        fenetres.append(cond)
        if "2026-11-01" in cond and "2026-11-02" in cond:
            return httpx.Response(200, json=reponse([], total=20000))
        jour = "2026-11-01" if "2026-11-01" in cond else "2026-11-02"
        return httpx.Response(200, json=reponse([{"idweb": jour}], total=1))

    client = httpx.Client(transport=httpx.MockTransport(repondre))
    res = recuperer_avis(date(2026, 11, 1), date(2026, 11, 2), client=client)
    assert sorted(r["idweb"] for r in res) == ["2026-11-01", "2026-11-02"]
