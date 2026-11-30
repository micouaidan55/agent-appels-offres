import httpx

from agent_ao.annuaire import chercher_acheteur

REPONSE = {
    "results": [
        {
            "siren": "219400225",
            "nom_complet": "COMMUNE DE VITRY-SUR-SEINE",
            "nature_juridique": "7210",
            "siege": {"commune": "94076", "libelle_commune": "VITRY-SUR-SEINE"},
        }
    ]
}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_annuaire_rend_les_champs():
    vus = []

    def handler(req):
        vus.append(req)
        return httpx.Response(200, json=REPONSE)

    r = chercher_acheteur("Ville de Vitry", client=_client(handler))
    assert r == {
        "siren": "219400225",
        "nom_complet": "COMMUNE DE VITRY-SUR-SEINE",
        "nature_juridique": "7210",
        "commune": "VITRY-SUR-SEINE",
    }
    assert vus[0].url.params["q"] == "Ville de Vitry" and vus[0].url.params["per_page"] == "1"


def test_annuaire_aucun_resultat():
    assert chercher_acheteur("xx", client=_client(lambda r: httpx.Response(200, json={"results": []}))) is None


def test_annuaire_en_panne_rend_none():
    def panne(req):
        raise httpx.ConnectError("réseau coupé")

    assert chercher_acheteur("x", client=_client(panne)) is None
    assert chercher_acheteur("x", client=_client(lambda r: httpx.Response(500))) is None
    assert chercher_acheteur("x", client=_client(lambda r: httpx.Response(200, text="pas du json"))) is None
