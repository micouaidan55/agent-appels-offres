"""Annuaire des entreprises (API publique, sans clé) pour vérifier un acheteur."""

import httpx

URL = "https://recherche-entreprises.api.gouv.fr/search"


def chercher_acheteur(requete: str, client: httpx.Client | None = None) -> dict | None:
    """Premier résultat (siren, nom_complet, nature_juridique, commune), ou None.

    None aussi en cas de panne (réseau, code d'erreur, réponse illisible) : l'appelant dit
    alors « annuaire indisponible » sans jamais planter.
    """
    propre = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        r = client.get(URL, params={"q": requete, "per_page": 1})
        r.raise_for_status()
        resultats = r.json().get("results") or []
        if not resultats:
            return None
        e = resultats[0]
        siege = e.get("siege") or {}
        return {
            "siren": e.get("siren"),
            "nom_complet": e.get("nom_complet"),
            "nature_juridique": e.get("nature_juridique"),
            "commune": siege.get("libelle_commune") or siege.get("commune"),
        }
    except (httpx.HTTPError, ValueError, AttributeError):
        return None
    finally:
        if propre:
            client.close()
