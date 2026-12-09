"""Tests for our library, questions and case scopes. Run: pytest submissions/team-inkooptafel"""

from __future__ import annotations

from pathlib import Path

import pytest

from inkooptafel import advies, catalog, selectie

HERE = Path(__file__).resolve().parents[1]
LIB = catalog.load_file("requirements", HERE / "requirements.yaml")
QUESTIONS = catalog.load_yaml(HERE / "questions.yaml")["questions"]
CASES = {p.stem: catalog.load_file("scope", p) for p in sorted((HERE / "cases").glob("*.yaml"))}
RULES = catalog.load_file("rules", HERE / "rules.yaml")
SEALS = ["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"]
ORDER = {s: i for i, s in enumerate(SEALS)}


def ids(reqs):
    return {r["id"] if isinstance(r, dict) else r[0]["id"] for r in reqs}


def run(doc):
    """Like the app: levels per objective from the toets profile, then select."""
    objectives, _ = advies.objectives_for(doc, RULES)
    return selectie.select({**doc, "objectives": objectives}, LIB)


def test_every_source_exists():
    assert selectie.unknown_sources(LIB) == []


def test_every_condition_has_a_question_and_a_buyer_reason():
    keys = {q["key"]: {o["value"] for o in q["options"]} for q in QUESTIONS}
    for r in LIB["requirements"]:
        for flag, wanted in (r.get("applies_when") or {}).items():
            assert flag in keys, f"{r['id']}: no question for '{flag}'"
            for w in wanted if isinstance(wanted, list) else [wanted]:
                assert w in keys[flag], f"{r['id']}: '{w}' is not an answer to '{flag}'"
            assert flag in (r.get("why_not") or {}), f"{r['id']}: no why_not for '{flag}'"


@pytest.mark.parametrize("case", CASES)
def test_every_requirement_lands_in_exactly_one_group(case):
    selected, open_, left_out = run(CASES[case])
    assert len(selected) + len(open_) + len(left_out) == len(LIB["requirements"])
    assert all(reason for _, reason in left_out)


def test_legal_floor_applies_at_every_seal_level():
    scope = {**CASES["ggd-forensisch"]["scope"]}
    for seal in SEALS:
        selected, _, _ = run({"seal": seal, "scope": scope})
        assert {"AVG-PROCESSOR", "CBW-SUPPLY-CHAIN"} <= ids(selected), seal


def test_unknown_personal_data_is_asked_not_dropped():
    _, open_, _ = run(CASES["purmerend-bag"])
    assert {"AVG-PROCESSOR", "EEA-PROCESSING"} <= ids(open_)


def test_reseller_gets_almost_nothing():
    selected, open_, _ = run(CASES["ggd-hn-reseller"])
    assert ids(selected) == {"OPEN-FILE-FORMATS"}
    assert open_ == []


def test_same_seal_different_scope_gives_different_sets():
    ggd, _, _ = run(CASES["ggd-forensisch"])
    hent, _, _ = run(CASES["amsterdam-hent"])
    assert CASES["ggd-forensisch"]["seal"] == CASES["amsterdam-hent"]["seal"]
    assert "EXIT-JOINT" in ids(ggd) - ids(hent)
    assert "REPATRIATION" in ids(hent) - ids(ggd)


def test_higher_seal_never_selects_fewer():
    for case in CASES.values():
        sizes = [len(run({**case, "seal": s})[0]) for s in SEALS]
        assert sizes == sorted(sizes), case["name"]


def test_same_input_same_output():
    doc = CASES["amsterdam-hent"]
    assert selectie.render(doc, *run(doc)) == selectie.render(doc, *run(doc))


def test_toets_raises_only_operational_for_purmerend():
    """SEAL-2 overall; high B for a statutory register raises operational sovereignty only."""
    case = CASES["purmerend-bag"]
    objectives, matched = advies.objectives_for(case, RULES)
    assert objectives["SOV-4"] == "SEAL-3" and "SOV-3" not in objectives  # V unknown: no guess
    with_toets, _, _ = run(case)
    without, _, _ = run({k: v for k, v in case.items() if k != "profile"})
    assert ids(with_toets) - ids(without) == {"EU-OPERATIONS"}


def test_rules_file_is_valid_and_uses_known_objectives():
    for r in RULES["rules"]:
        assert set(r.get("sovereignty", {})) <= set(selectie.SOV_NAMES), r["id"]
        assert set(r.get("sovereignty", {}).values()) <= set(SEALS), r["id"]


def test_explicit_objective_beats_toets():
    case = {**CASES["purmerend-bag"], "objectives": {"SOV-4": "SEAL-2"}}
    objectives, _ = advies.objectives_for(case, RULES)
    assert objectives["SOV-4"] == "SEAL-2"


def _level(profile, sov, supplier=True):
    doc = {"seal": "SEAL-1", "profile": profile, "scope": {"leverancier_beheert_dienst": supplier}}
    return ORDER[advies.objectives_for(doc, RULES)[0].get(sov, "SEAL-1")]


def test_higher_confidentiality_never_lowers_data_sovereignty():
    base = {"proceskritikaliteit": "kern", "B": 3, "I": 3}
    levels = [_level({**base, "V": v}, "SOV-3") for v in ("openbaar", "vertrouwelijk", "geheim")]
    assert levels == sorted(levels)


def test_higher_availability_never_lowers_operational_sovereignty():
    for krit in ("ondersteunend", "kern", "kritiek"):
        levels = [_level({"proceskritikaliteit": krit, "B": b, "I": 1, "V": "openbaar"}, "SOV-4")
                  for b in range(1, 6)]
        assert levels == sorted(levels), krit
