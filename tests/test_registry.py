import yaml
from factory import cli

REQUIRED = {"id", "desk", "title", "type", "status"}
CLOSED = {"promoted", "killed", "parked"}


def test_registry_is_well_formed():
    reg = yaml.safe_load((cli.ROOT / "registry.yaml").read_text())
    ids = [h["id"] for h in reg["hypotheses"]]
    assert len(ids) == len(set(ids)), "duplicate hypothesis ids"
    for h in reg["hypotheses"]:
        assert REQUIRED <= h.keys(), h["id"]
        assert h["desk"] in reg["desks"], h["id"]
        assert h["status"] in {"proposed", "running"} | CLOSED, h["id"]
        if h["status"] in CLOSED:
            assert h.get("verdict"), f"{h['id']} is closed without a verdict"


def test_at_most_one_running_per_desk():
    reg = yaml.safe_load((cli.ROOT / "registry.yaml").read_text())
    for d in reg["desks"]:
        assert sum(h["desk"] == d and h["status"] == "running" for h in reg["hypotheses"]) <= 1, d


def test_hypotheses_listing():
    out = cli.hypotheses()
    assert "moonshots:" in out and "M001" in out and "H004" not in out
    assert "H004" in cli.hypotheses(show_all=True)
