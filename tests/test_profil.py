from agent_ao import config
from agent_ao.profil import Profil, charger_profil


def test_profil_charge_et_complet():
    p = charger_profil()
    assert isinstance(p, Profil)
    assert len(p.references) == 12 and set(p.departements) == {"75", "77", "78", "91", "92", "93", "94", "95"}
    assert p.montant_min < p.montant_max


def test_profil_valeurs_du_plan():
    p = charger_profil()
    assert p.montant_min == 40000 and p.montant_max == 1500000
    assert p.effectif == 25 and p.assurances and p.qualifications
    montants = [r.montant for r in p.references]
    assert min(montants) == 30000 and max(montants) <= 900000
    assert {r.annee for r in p.references}


def test_constantes():
    assert config.SEUIL_NOTE == 40 and config.DELAI_MIN_JOURS == 10  # seuil choisi par la mesure (T5)
    assert config.MAX_ETAPES == 40 and config.MAX_COUT_DOSSIER_USD == 0.50
    assert config.MODELE_JUGE == "claude-opus-5-5" and config.MODELE_VEILLE == "claude-haiku-5-5"
    assert config.MODELE_AGENT == "claude-sonnet-5-5" and config.MODELE_MEMOIRE == "claude-sonnet-5-5"
    assert config.MODELE_AGENT_COMPARE == "claude-haiku-5-5"
    assert config.PRIX["claude-opus-5-5"]["cache_read"] == 0.20
    assert config.BASE.name == "agent_ao.sqlite"


def test_profil_fige():
    """Le profil ne bouge plus après T12 : les réponses de référence des 10 DCE en dépendent."""
    import hashlib
    assert hashlib.sha256(config.PROFIL.read_bytes()).hexdigest() == config.EMPREINTE_PROFIL
