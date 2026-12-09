"""Tests for linking.py: the trace from toets questions to requirements."""

from __future__ import annotations

import sys
from pathlib import Path

from inkooptafel import catalog, toets

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import linking  # noqa: E402

LIB = catalog.load_file("requirements", HERE / "requirements.yaml")
RULES = catalog.load_file("rules", HERE / "rules.yaml")
QUESTIONS = catalog.load_yaml(HERE / "questions.yaml")["questions"]
T = catalog.load("toets")
PURMEREND = catalog.load_file("scope", HERE / "cases" / "purmerend-bag.yaml")
EXAMPLE = catalog.load_file("assessment",
                            catalog.REPO_ROOT / "tooling" / "examples" / "assessment-example.yaml")


def edges(t):
    return {(e.src, e.dst): e.state for e in t.edges}


def test_case_outcome_flows_through_rules_to_objectives_and_requirements():
    t = linking.build(linking.inputs_from_case(PURMEREND), LIB, RULES, QUESTIONS, T)
    e = edges(t)
    assert e[("src_case", "p_B")] == "ok"
    assert e[("p_B", "r_B-HOOG-LEVERANCIER")] == "ok"
    assert e[("f_leverancier_beheert_dienst", "r_B-HOOG-LEVERANCIER")] == "ok"
    assert e[("r_B-HOOG-LEVERANCIER", "o_SOV-4")] == "ok"
    assert t.objectives["SOV-4"] == "SEAL-3"
    # every requirement shows up, coloured by its outcome
    states = {n.id: n.state for n in t.nodes.values() if n.cluster == "requirements"}
    assert len(states) == len(LIB["requirements"])
    assert {r["id"] for r in t.selected} == {k[4:] for k, s in states.items() if s == "in"}


def test_default_view_hides_rules_that_did_not_fire_and_show_all_greys_them_in():
    inputs = linking.inputs_from_case(PURMEREND)
    quiet = linking.build(inputs, LIB, RULES, QUESTIONS, T)
    full = linking.build(inputs, LIB, RULES, QUESTIONS, T, show_all=True)
    assert "r_V-GEHEIM" not in quiet.nodes
    assert full.nodes["r_V-GEHEIM"].state == "inactive"


def test_left_out_requirement_shows_only_the_failing_link():
    scope = {**PURMEREND["scope"], "leverancier_beheert_dienst": False}
    inputs = {**linking.inputs_from_case(PURMEREND), "scope": scope}
    t = linking.build(inputs, LIB, RULES, QUESTIONS, T)
    into = {e.src: e.state for e in t.into("req_EXIT-DATA")}
    assert t.nodes["req_EXIT-DATA"].state == "out"
    assert into == {"f_leverancier_beheert_dienst": "fail"}


def test_unknown_fact_is_an_orange_link_to_an_open_requirement():
    t = linking.build(linking.inputs_from_case(PURMEREND), LIB, RULES, QUESTIONS, T)
    assert t.nodes["req_AVG-PROCESSOR"].state == "open"
    assert edges(t)[("f_persoonsgegevens", "req_AVG-PROCESSOR")] == "unknown"


def test_own_toets_links_deciding_questions_and_marks_hand_overrides():
    full = toets.profile(EXAMPLE, T)
    mine = linking.normalize(full)
    inputs = {"case": "x", "seal": "SEAL-2", "scope": dict(PURMEREND["scope"]), "manual": {},
              "profile": {**mine, "B": 2}, "source": "mine", "source_profile": mine}
    t = linking.build(inputs, LIB, RULES, QUESTIONS, T, toets_doc=EXAMPLE, toets_full=full)
    e = edges(t)
    assert e[("q_B2", "p_B")] == "hand"  # B2 decided the toets score, but B was set by hand
    assert e[("q_V5", "p_V")] == "ok"
    assert e[("q_oordeel", "p_proceskritikaliteit")] == "ok"
    assert t.nodes["p_B"].state == "hand"
    assert t.overrides == {"B": 4}
    assert "r_B-HOOG-LEVERANCIER" not in t.nodes  # B 2 no longer fires the rule
    assert "q_B1" not in t.nodes  # did not decide the score


def test_manual_objective_is_marked_and_dot_renders():
    inputs = {**linking.inputs_from_case(PURMEREND), "manual": {"SOV-4": "SEAL-1"}}
    t = linking.build(inputs, LIB, RULES, QUESTIONS, T)
    assert t.nodes["o_SOV-4"].state == "hand"
    assert edges(t)[("r_B-HOOG-LEVERANCIER", "o_SOV-4")] == "hand"
    dot = linking.to_dot(t)
    assert dot.startswith("digraph") and "cluster_rules" in dot and dot.count("{") == dot.count("}")


def test_no_toets_outcome():
    reseller = catalog.load_file("scope", HERE / "cases" / "ggd-hn-reseller.yaml")
    t = linking.build(linking.inputs_from_case(reseller), LIB, RULES, QUESTIONS, T)
    assert "p_none" in t.nodes and not t.matched
