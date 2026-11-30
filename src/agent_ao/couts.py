"""Coût d'un appel à Claude en dollars."""

from agent_ao.config import FACTEUR_ECRITURE_CACHE, PRIX


def tarif(modele: str) -> dict[str, float] | None:
    """Tarif de `modele` ; un identifiant daté (« claude-sonnet-5-5-20261001 ») prend celui de son modèle."""
    if modele in PRIX:
        return PRIX[modele]
    return next((PRIX[m] for m in sorted(PRIX, key=len, reverse=True) if modele.startswith(m + "-")), None)


def _cout(usage, prix: dict[str, float]) -> float:
    def n(champ):
        return getattr(usage, champ, None) or 0

    return (n("input_tokens") * prix["input"]
            + n("output_tokens") * prix["output"]
            + n("cache_read_input_tokens") * prix["cache_read"]
            + n("cache_creation_input_tokens") * prix["input"] * FACTEUR_ECRITURE_CACHE) / 1_000_000


def cout_usd(usage, modele: str) -> float:
    """Entrée, sortie, lecture en cache et écriture en cache (entrée × 1,25), tarifs par million de jetons."""
    prix = tarif(modele)
    if prix is None:
        raise ValueError(f"Pas de tarif pour le modèle {modele!r} dans config.PRIX.")
    return _cout(usage, prix)


def repli_servi(usage) -> str | None:
    """Modèle qui a répondu après un repli côté serveur : l'entrée `fallback_message` de `usage.iterations`
    (SDK anthropic 2.14.0, `BetaFallbackMessageIterationUsage`), sinon None."""
    for it in getattr(usage, "iterations", None) or []:
        if getattr(it, "type", None) == "fallback_message":
            return it.model
    return None


def cout_reponse(usage, modele: str) -> float:
    """Coût d'une réponse servie par `modele`. Après un repli côté serveur, chaque essai de `usage.iterations`
    (le modèle qui a décliné, puis celui qui a répondu) est compté au tarif de son propre modèle ; un modèle sans
    tarif connu (réponse déjà payée) est compté au tarif le plus cher, pour ne pas sous-estimer."""
    plus_cher = max(PRIX.values(), key=lambda p: p["output"])
    if repli_servi(usage) is None:
        return _cout(usage, tarif(modele) or plus_cher)
    return sum(_cout(it, tarif(getattr(it, "model", None) or modele) or plus_cher)
               for it in usage.iterations if getattr(it, "type", None) in ("message", "fallback_message"))
