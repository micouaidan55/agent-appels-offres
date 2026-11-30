from app.acces import VARIABLE, est_autorise


def test_sans_mot_de_passe_rien_autorise(monkeypatch):
    monkeypatch.delenv(VARIABLE, raising=False)
    assert not est_autorise("")
    assert not est_autorise("n'importe quoi")


def test_mot_de_passe_vide_dans_l_environnement_n_autorise_rien(monkeypatch):
    monkeypatch.setenv(VARIABLE, "")
    assert not est_autorise("")


def test_bon_et_mauvais_mot_de_passe(monkeypatch):
    monkeypatch.setenv(VARIABLE, "s3cret-é")
    assert est_autorise("s3cret-é")
    assert not est_autorise("s3cret")
    assert not est_autorise("")


def test_cinq_essais_faux_imposent_une_attente(monkeypatch):
    from app.acces import ATTENTE_S, MAX_ESSAIS, essayer

    monkeypatch.setenv(VARIABLE, "secret")
    etat = {}
    for i in range(MAX_ESSAIS - 1):
        assert essayer(etat, "faux", 100.0 + i) == (False, "Mot de passe incorrect.")
    ouvert, message = essayer(etat, "faux", 110.0)
    assert not ouvert and "Trop d'essais" in message
    # même le bon mot de passe est refusé pendant l'attente
    ouvert, message = essayer(etat, "secret", 110.0 + ATTENTE_S - 1)
    assert not ouvert and "attendez" in message
    assert essayer(etat, "secret", 110.0 + ATTENTE_S) == (True, None)
