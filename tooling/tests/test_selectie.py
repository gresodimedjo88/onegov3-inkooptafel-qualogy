from __future__ import annotations

from pathlib import Path

from inkooptafel import catalog, selectie

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def lib():
    return catalog.load_file("requirements", EXAMPLES / "example-requirements.yaml")


def ids(reqs):
    return {r["id"] for r in reqs}


def test_example_files_are_valid():
    catalog.load_file("scope", EXAMPLES / "scope-example.yaml")
    assert selectie.unknown_sources(lib()) == []


def test_level_filter():
    doc = {"seal": "SEAL-1", "scope": {"leverancier_beheert_dienst": True}}
    selected, _, _ = selectie.select(doc, lib())
    assert ids(selected) == {"VB-EXIT"}


def test_small_scope_gets_fewer_requirements_on_same_level():
    full = {"seal": "SEAL-3", "scope": {"persoonsgegevens": True, "hooggerubriceerd": True,
                                         "leverancier_beheert_dienst": True, "cloud": True, "ai": True}}
    licence_only = {"seal": "SEAL-3", "scope": {"persoonsgegevens": True, "hooggerubriceerd": True,
                                                 "leverancier_beheert_dienst": False, "cloud": False,
                                                 "ai": False}}
    big, _, _ = selectie.select(full, lib())
    small, _, _ = selectie.select(licence_only, lib())
    assert ids(small) < ids(big)


def test_every_left_out_requirement_has_a_reason():
    doc = catalog.load_file("scope", EXAMPLES / "scope-example.yaml")
    selected, open_, left_out = selectie.select(doc, lib())
    assert len(selected) + len(open_) + len(left_out) == len(lib()["requirements"])
    assert all(reason for _, reason in left_out)


def test_unknown_flag_is_open_not_left_out():
    """'Don't know' means find out: the requirement waits for an answer instead of dropping."""
    doc = {"seal": "SEAL-3", "scope": {"leverancier_beheert_dienst": True, "hooggerubriceerd": None}}
    _, open_, _ = selectie.select(doc, lib())
    assert ("VB-SLEUTELS", "hooggerubriceerd") in {(r["id"], flag) for r, flag in open_}


def test_failing_condition_beats_unknown():
    doc = {"seal": "SEAL-3", "scope": {"leverancier_beheert_dienst": False}}
    status, _ = selectie.check(lib()["requirements"][2], "SEAL-3", doc["scope"])  # VB-SLEUTELS
    assert status == "out"


def test_floor_ignores_seal_level():
    req = {"id": "F", "levels": ["SEAL-4"], "floor": True, "type": "eis", "text": "x", "source": "avg",
           "applies_when": {"persoonsgegevens": True}}
    assert selectie.check(req, "SEAL-1", {"persoonsgegevens": True}) == ("in", None)
    assert selectie.check({**req, "floor": False}, "SEAL-1", {"persoonsgegevens": True})[0] == "out"


def test_list_condition_and_why_not():
    req = {"id": "L", "levels": ["SEAL-2"], "type": "eis", "text": "x", "source": "nora",
           "applies_when": {"soort_inkoop": ["saas", "hosting"]},
           "why_not": {"soort_inkoop": "Licences only."}}
    assert selectie.check(req, "SEAL-2", {"soort_inkoop": "hosting"}) == ("in", None)
    assert selectie.check(req, "SEAL-2", {"soort_inkoop": "licenties"}) == ("out", "Licences only.")


def test_objective_override_raises_and_lowers_one_objective():
    req = {"id": "O", "levels": ["SEAL-3", "SEAL-4"], "sov": ["SOV-4"], "type": "eis", "text": "x",
           "source": "ecsf"}
    assert selectie.check(req, "SEAL-2", {})[0] == "out"
    assert selectie.check(req, "SEAL-2", {}, {"SOV-4": "SEAL-3"}) == ("in", None)
    assert selectie.check(req, "SEAL-2", {}, {"SOV-3": "SEAL-4"})[0] == "out"  # other objective
    status, reason = selectie.check(req, "SEAL-3", {}, {"SOV-4": "SEAL-2"})
    assert status == "out" and "operational sovereignty is set to SEAL-2" in reason


def test_requirement_serving_two_objectives_fits_when_either_does():
    req = {"id": "T", "levels": ["SEAL-3"], "sov": ["SOV-3", "SOV-4"], "type": "eis", "text": "x",
           "source": "ecsf"}
    assert selectie.level_ok(req, "SEAL-2", {"SOV-4": "SEAL-3"})
    assert not selectie.level_ok(req, "SEAL-2", {})
