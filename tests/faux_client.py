"""Faux client Anthropic : rend des blocs `tool_use` fixés, sans réseau."""

from itertools import count
from types import SimpleNamespace

_IDS = count(1)


def reponse(entree: dict, entrees=1000, sorties=200):
    bloc = SimpleNamespace(type="tool_use", name="noter_annonce", input=entree)
    return SimpleNamespace(content=[bloc],
                           usage=SimpleNamespace(input_tokens=entrees, output_tokens=sorties))


class FauxClient:
    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.appels = []
        self.messages = self

    def create(self, **kw):
        self.appels.append(kw)
        return self.reponses.pop(0) if len(self.reponses) > 1 else self.reponses[0]


# --- Scénario pour la boucle de l'agent (Task 8) ---

def usage(entrees=1000, sorties=200, lus=0, ecrits=0):
    return SimpleNamespace(input_tokens=entrees, output_tokens=sorties,
                           cache_read_input_tokens=lus, cache_creation_input_tokens=ecrits)


def tour(*appels, stop="tool_use", texte=None, **jetons):
    """Réponse avec un bloc `tool_use` par (nom, entrée) ; sans appel, une réponse texte (end_turn)."""
    blocs = [SimpleNamespace(type="text", text=texte)] if texte else []
    for nom, entree in appels:
        blocs.append(SimpleNamespace(type="tool_use", id=f"toolu_{next(_IDS)}", name=nom, input=entree))
    return SimpleNamespace(content=blocs, stop_reason=stop if appels else "end_turn", usage=usage(**jetons))


class ClientScenario:
    """Rejoue une suite de réponses ; une exception de la suite est levée à son tour. Garde chaque appel."""

    def __init__(self, suite):
        self.suite = list(suite)
        self.appels = []
        self.messages = self

    def create(self, **kw):
        self.appels.append({**kw, "messages": list(kw.get("messages", []))})
        if not self.suite:
            raise AssertionError("appel non prévu par le scénario")
        r = self.suite.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
