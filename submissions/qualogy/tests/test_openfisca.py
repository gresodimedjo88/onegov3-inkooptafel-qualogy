"""OpenFisca-model tegen de referentie-engines (tooling/inkooptafel: toets.py, advies.py, selectie.py).

Het OpenFisca-model is wat de wizard gebruikt; de referentie-engines lezen rules.yaml en
requirements.yaml direct. Deze tests bewaken dat beide voor elke combinatie hetzelfde besluiten.
"""

from __future__ import annotations

import itertools
import random
from pathlib import Path

import pytest
from inkooptafel import advies, catalog, selectie
from inkooptafel import toets as ref_toets
from openfisca_core.simulation_builder import SimulationBuilder
from openfisca_inkooptafel import CountryTaxBenefitSystem, bronnen, soevereiniteit
from openfisca_inkooptafel.toets import B_KEUZES

HERE = Path(__file__).resolve().parents[1]
LIB = catalog.load_file("requirements", HERE / "requirements.yaml")
RULES = catalog.load_file("rules", HERE / "rules.yaml")
CASES = {p.stem: catalog.load_file("scope", p) for p in sorted((HERE / "cases").glob("*.yaml"))}
QUESTIONS = catalog.load_yaml(HERE / "questions.yaml")["questions"]
TBS = CountryTaxBenefitSystem()
P = "2026"
STATUS = {"in": "opgenomen", "open": "open", "out": "weggelaten"}


def feit(value) -> str:
    if value is None:
        return "onbekend"
    if isinstance(value, bool):
        return "ja" if value else "nee"
    return bronnen.naam(value)


def invoer(doc: dict) -> dict:
    """Een scope-document (cases/*.yaml) als OpenFisca-invoer, met de toetsuitkomst direct ingevuld."""
    uit = {"seal_niveau": {P: int(doc["seal"].split("-")[1])}}
    uit |= {k: {P: feit(v)} for k, v in doc["scope"].items()}
    prof = doc.get("profile")
    if prof:
        uit["proceskritikaliteit"] = {P: prof.get("proceskritikaliteit", "onbekend")}
        uit["beschikbaarheid"] = {P: prof.get("B") or 0}
        uit["integriteit"] = {P: prof.get("I") or 0}
        uit["vertrouwelijkheid"] = {P: prof.get("V", "onbekend")}
    return uit


def simuleer(docs: list[dict], tbs=TBS):
    return SimulationBuilder().build_from_entities(tbs, {"inkopen": {str(i): invoer(d) for i, d in enumerate(docs)}})


def referentie(doc: dict):
    objectives, _ = advies.objectives_for(doc, RULES)
    selected, open_, left_out = selectie.select({**doc, "objectives": objectives}, LIB)
    uit = {r["id"]: ("in", "") for r in selected}
    uit |= {r["id"]: ("open", flag) for r, flag in open_}
    for r, reason in left_out:
        flag = next((f for f, why in (r.get("why_not") or {}).items() if why == reason), "niveau")
        uit[r["id"]] = ("out", flag)
    return objectives, uit


def vergelijk(docs: list[dict], sim=None):
    sim = sim or simuleer(docs)
    refs = [referentie(doc)[1] for doc in docs]
    for eis in LIB["requirements"]:
        naam = bronnen.eis_variabele(eis["id"])
        status = sim.calculate(naam, P).decode_to_str()
        reden = sim.calculate(naam + "_reden", P)
        for i, doc in enumerate(docs):
            verwacht, verwachte_reden = refs[i][eis["id"]]
            assert (status[i], reden[i]) == (STATUS[verwacht], verwachte_reden), (eis["id"], doc)


@pytest.mark.parametrize("case", CASES)
def test_case_gelijk_aan_referentie(case):
    vergelijk([CASES[case], {k: v for k, v in CASES[case].items() if k != "profile"}])


PROFIELEN = [
    None,
    {"proceskritikaliteit": "kern", "B": 4, "I": 4, "V": "onbekend"},
    {"proceskritikaliteit": "kritiek", "B": 5, "I": 4, "V": "geheim"},
    {"proceskritikaliteit": "ondersteunend", "B": 2, "I": 2, "V": "openbaar"},
    {"proceskritikaliteit": "onbekend", "B": None, "I": 5, "V": "vertrouwelijk"},
]


JURIDISCH = {q["key"] for q in QUESTIONS if q.get("section") == "Wettelijk kader"}


def test_alle_combinaties_gelijk_aan_referentie():
    """Elke combinatie van feiten, SEAL-niveau en een reeks toetsuitkomsten: in een simulatie.

    De juridische vragen raken geen SEAL-niveau; die combinaties draaien met één niveau en profiel.
    """
    opties = [[o["value"] for o in q["options"]] + ([None] if q.get("unknown") else []) for q in QUESTIONS]
    docs = []
    for waarden in itertools.product(*opties):
        scope = dict(zip((q["key"] for q in QUESTIONS), waarden, strict=True))
        alle = all(scope[k] is None for k in JURIDISCH)
        varianten = itertools.product(["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"], PROFIELEN) if alle else [("SEAL-2", None)]
        for seal, prof in varianten:
            docs.append({"seal": seal, "scope": scope, **({"profile": prof} if prof else {})})
    sim = simuleer(docs)
    for k in range(1, 9):
        niveau = sim.calculate(f"seal_sov_{k}", P)
        for i, doc in enumerate(docs):
            objectives, _ = advies.objectives_for(doc, RULES)
            assert niveau[i] == int(objectives.get(f"SOV-{k}", doc["seal"]).split("-")[1]), (k, doc)
    vergelijk(docs, sim)


def _willekeurige_toets(rng: random.Random) -> dict:
    t = bronnen.toets()["biv"]
    a = {"object": "test", "level": "proces"}
    pk = {}
    if rng.random() < 0.5:
        pk["formeel_kritiek"] = rng.random() < 0.3
    for key, keuzes in bronnen.toets()["proceskritikaliteit"]["inputs"].items():
        if key != "gemma" and rng.random() < 0.8:
            pk[key] = rng.choice(keuzes)
    if rng.random() < 0.4:
        pk["oordeel"] = rng.choice(["kritiek", "kern", "ondersteunend", "onbekend"])
    a["proceskritikaliteit"] = pk
    a["beschikbaarheid"] = {q["id"]: rng.choice(list(q["choices"])) for q in t["beschikbaarheid"]["questions"]
                            if rng.random() < 0.6}
    a["integriteit"] = {q["id"]: rng.randint(1, 5) for q in t["integriteit"]["questions"] if rng.random() < 0.6}
    a["vertrouwelijkheid"] = {q["id"]: rng.choice(["ja", "nee", "nee", "nee", "weet-ik-niet"])
                              for q in t["vertrouwelijkheid"]["questions"] if rng.random() < 0.9}
    return {"assessment": a}


def toets_invoer(doc: dict) -> dict:
    a = doc["assessment"]
    uit = {}
    pk = a.get("proceskritikaliteit", {})
    if "formeel_kritiek" in pk:
        uit["formeel_kritiek"] = {P: "ja" if pk["formeel_kritiek"] else "nee"}
    for key in ("gevolg_72u", "noodoplossing"):
        if key in pk:
            uit[key] = {P: bronnen.naam(pk[key])}
    if "oordeel" in pk:
        uit["oordeel_proceseigenaar"] = {P: pk["oordeel"]}
    uit |= {q: {P: B_KEUZES[q][c]} for q, c in a.get("beschikbaarheid", {}).items()}
    uit |= {q: {P: s} for q, s in a.get("integriteit", {}).items()}
    uit |= {q: {P: bronnen.naam(x)} for q, x in a.get("vertrouwelijkheid", {}).items()}
    return uit


def test_volledige_toets_gelijk_aan_referentie():
    rng = random.Random(3)
    voorbeeld = catalog.load_file("assessment", catalog.REPO_ROOT / "tooling" / "examples" / "assessment-example.yaml")
    docs = [voorbeeld] + [_willekeurige_toets(rng) for _ in range(400)]
    sim = SimulationBuilder().build_from_entities(TBS, {"inkopen": {str(i): toets_invoer(d) for i, d in enumerate(docs)}})
    krit = sim.calculate("proceskritikaliteit", P).decode_to_str()
    b, i_, v = (sim.calculate(x, P) for x in ("beschikbaarheid", "integriteit", "vertrouwelijkheid"))
    v = v.decode_to_str()
    b_door, i_door, v_door = (sim.calculate(x, P) for x in
                              ("beschikbaarheid_bepaald_door", "integriteit_bepaald_door", "vertrouwelijkheid_bepaald_door"))
    for n, doc in enumerate(docs):
        p = ref_toets.profile(doc)
        assert krit[n] == p["proceskritikaliteit"].replace("-", "_"), doc
        assert (b[n] or None, i_[n] or None, v[n]) == (p["B"], p["I"], p["V"]), doc
        assert (b_door[n], i_door[n], v_door[n]) == tuple(", ".join(p[k]) for k in
                                                          ("B_bepaald_door", "I_bepaald_door", "V_bepaald_door")), doc


def test_korte_toets_hoog_is_score_4_en_gaat_voor():
    sim = SimulationBuilder().build_from_entities(TBS, {"inkopen": {
        "hoog": {"beschikbaarheid_kort": {P: "hoog"}, "B3": {P: "meer_dan_40_werkuren"}},
        "laag": {"integriteit_kort": {P: "laag"}, "I1": {P: 5}},
        "v": {"vertrouwelijkheid_kort": {P: "geheim"}, "V8": {P: "ja"}}}})
    assert sim.calculate("beschikbaarheid", P).tolist()[0] == 4
    assert sim.calculate("integriteit", P).tolist()[1] == 2
    assert sim.calculate("vertrouwelijkheid", P).decode_to_str()[2] == "geheim"


def test_parameters_gelijk_aan_rules_yaml():
    p = TBS.parameters("2026-01-01")
    for regel in RULES["rules"]:
        naam = "regel_" + bronnen.naam(regel["id"]).replace("_hoog_leverancier", "_hoog_leverancier")
        assert naam in soevereiniteit.REGEL_DOELEN, regel["id"]
        doelen = {int(s.split("-")[1]): int(lvl.split("-")[1]) for s, lvl in regel["sovereignty"].items()}
        assert set(soevereiniteit.REGEL_DOELEN[naam]) == set(doelen), regel["id"]
        for k, lvl in doelen.items():
            assert getattr(getattr(p.soevereiniteit, naam), f"sov_{k}") == lvl, (regel["id"], k)
        for key in ("b_min", "i_min"):
            if key in regel["when"]:
                assert p.toets.hoog_vanaf == regel["when"][key]


def test_eisen_uit_een_wet_hebben_dezelfde_voorwaarden():
    """Een eis die uit een wet volgt, is een wettelijke bodem met precies de voorwaarden van de wet."""
    eisen = {e["id"]: e for e in LIB["requirements"]}
    for wet in bronnen.wetten():
        assert wet["eisen"], wet["id"]
        for eis_id in wet["eisen"]:
            eis = eisen[eis_id]
            assert eis.get("floor"), eis_id
            assert list((eis.get("applies_when") or {}).items()) == list(wet["voorwaarden"].items()), eis_id
            assert eis["source"] == wet["wet"], eis_id


def test_wettelijk_kader_per_case():
    sim = simuleer(list(CASES.values()))
    uit = {w["id"]: dict(zip(CASES, sim.calculate(bronnen.wet_variabele(w["id"]), P).decode_to_str(), strict=True))
           for w in bronnen.wetten()}
    assert uit == {
        "avg_verwerker": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing",
                          "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "onbekend"},
        "avg_doorgifte": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "onbekend",
                          "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "onbekend"},
        "cbw_ketenbeveiliging": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing",
                                 "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "data_act_overstappen": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "niet_van_toepassing",
                                 "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
    }


def test_wet_geldt_pas_vanaf_de_ingangsdatum():
    """De Data Act geldt vanaf 12 september 2025: in 2025 (rekendatum 1 januari) nog niet, in 2026 wel."""
    hent = invoer(CASES["amsterdam-hent"])
    jaren = {jaar: {k: {jaar: next(iter(v.values()))} for k, v in hent.items()} for jaar in ("2025", "2026")}
    for jaar, verwacht in (("2025", ("niet_van_toepassing", "niet_in_werking", "weggelaten")),
                           ("2026", ("van_toepassing", "", "opgenomen"))):
        sim = SimulationBuilder().build_from_entities(TBS, {"inkopen": {"hent": jaren[jaar]}})
        uit = (sim.calculate("wet_data_act_overstappen", jaar).decode_to_str()[0],
               sim.calculate("wet_data_act_overstappen_reden", jaar)[0],
               sim.calculate("eis_data_act_switching", jaar).decode_to_str()[0])
        assert uit == verwacht, jaar
    assert TBS.parameters("2027-01-11").wetten.data_act.overstapkosten_toegestaan
    assert not TBS.parameters("2027-01-12").wetten.data_act.overstapkosten_toegestaan
