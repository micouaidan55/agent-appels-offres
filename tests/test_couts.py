from types import SimpleNamespace

import pytest

from agent_ao.couts import cout_reponse


def usage(**kw):
    base = dict(input_tokens=0, output_tokens=0, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    return SimpleNamespace(**{**base, **kw})


def test_cout_sonnet():
    u = usage(input_tokens=1_000_000, output_tokens=100_000)
    assert cout_reponse(u, "claude-sonnet-5-5") == pytest.approx(3.0)


def test_cout_cache_haiku():
    u = usage(cache_read_input_tokens=1_000_000, cache_creation_input_tokens=1_000_000)
    assert cout_reponse(u, "claude-haiku-5-5") == pytest.approx(0.005 + 0.125)


def test_modele_date_prend_le_tarif_du_modele():
    u = usage(input_tokens=1_000_000)
    assert cout_reponse(u, "claude-sonnet-5-5-20261001") == pytest.approx(2.0)


def test_repli_serveur_compte_chaque_essai():
    it1 = SimpleNamespace(type="message", model="claude-opus-5-5", input_tokens=1_000_000, output_tokens=0,
                          cache_read_input_tokens=0, cache_creation_input_tokens=0)
    it2 = SimpleNamespace(type="fallback_message", model="claude-sonnet-5-5", input_tokens=1_000_000,
                          output_tokens=0, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    u = usage(iterations=[it1, it2])
    assert cout_reponse(u, "claude-sonnet-5-5") == pytest.approx(4.0 + 2.0)


def test_modele_inconnu_compte_au_plus_cher():
    u = usage(output_tokens=1_000_000)
    assert cout_reponse(u, "inconnu") == pytest.approx(20.0)
