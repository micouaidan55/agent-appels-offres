import json
from pathlib import Path

from agent_ao.demo import MAX_EXTRAIT, couper, couper_tout

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"


def test_couper():
    assert couper("abc") == "abc"
    assert couper(None) is None
    long = couper("x" * 400)
    assert len(long) == MAX_EXTRAIT and long.endswith("…")
    assert couper_tout({"a": ["y" * 400, 3]})["a"][1] == 3


def _chaines(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from _chaines(x)
    elif isinstance(v, dict):
        for x in v.values():
            yield from _chaines(x)


def test_fiches_de_demo_sans_piece_entiere():
    fiches = list(DEMO.glob("*.json"))
    assert fiches
    for f in fiches:
        d = json.loads(f.read_text(encoding="utf-8"))
        assert d["methode"] in d["analyses"]
        for b in d["analyses"].values():
            for x in b["analyse"]["exigences"] + b["analyse"]["dates"]:
                assert len(x["citation"]) <= MAX_EXTRAIT
            for e in b["etapes"]:
                assert all(len(s) <= MAX_EXTRAIT for s in _chaines([e["entree"], e["sortie"]]))


def test_dossiers_reels_avec_les_deux_methodes_fixe_par_defaut():
    reels = [json.loads(f.read_text(encoding="utf-8")) for f in DEMO.glob("26-*.json")]
    for d in reels:
        assert not d["exemple_invente"]
        assert set(d["analyses"]) == {"fixe", "agent"} and d["methode"] == "fixe"
        assert d["decision_attendue"] in ("go", "no-go", "a_verifier")
        assert [e["outil"] for e in d["analyses"]["fixe"]["etapes"]][0] == "fixe_appel_1"
    exemple = json.loads((DEMO / "27-000404.json").read_text(encoding="utf-8"))
    assert exemple["exemple_invente"] and exemple["analyses"]["agent"]["memoire"]


def test_ordre_de_la_demo_reelle():
    from app.commun import ORDRE_DECISIONS, ordre_demo
    from agent_ao import config

    fiches = sorted((json.loads(f.read_text(encoding="utf-8")) for f in DEMO.glob("*.json")), key=ordre_demo)
    assert fiches[0]["idweb"] == config.DEMO_PREMIER == "26-112240"
    assert fiches[0]["decision_attendue"] == "go"
    assert fiches[-1]["exemple_invente"]
    rangs = [ORDRE_DECISIONS[f["decision_attendue"]] for f in fiches[1:-1]]
    assert rangs == sorted(rangs)
