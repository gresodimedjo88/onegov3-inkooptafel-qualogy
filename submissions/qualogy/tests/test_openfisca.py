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
from openfisca_inkooptafel import CountryTaxBenefitSystem, afgeleid, bronnen, conflicten, soevereiniteit
from openfisca_inkooptafel.reforms.eigen_beleid import EigenBeleid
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


def referentie(doc: dict, lib=LIB):
    """De referentie-engine; B hoog en I hoog komen, net als in OpenFisca, uit het toetsprofiel."""
    doc = afgeleid.met_toetsfeiten(doc)
    objectives, _ = advies.objectives_for(doc, RULES)
    selected, open_, left_out = selectie.select({**doc, "objectives": objectives}, lib)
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




def test_alle_combinaties_gelijk_aan_referentie():
    """Een grote steekproef van feiten x SEAL-niveau x toetsuitkomst, in een simulatie.

    Met ruim twintig vragen is elke combinatie te veel; een vaste steekproef (seed) plus elke
    vraag afzonderlijk op elke waarde dekt alle voorwaarden in de bibliotheek.
    """
    opties = {q["key"]: [o["value"] for o in q["options"]] + ([None] if q.get("unknown") else []) for q in QUESTIONS}
    rng = random.Random(7)
    scopes = [{k: rng.choice(v) for k, v in opties.items()} for _ in range(250)]
    basis = scopes[0]
    scopes += [{**basis, k: w} for k, v in opties.items() for w in v]
    docs = []
    for scope in scopes:
        for seal, prof in itertools.product(["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"], PROFIELEN):
            docs.append({"seal": seal, "scope": scope, **({"profile": prof} if prof else {})})
    sim = simuleer(docs)
    refs = [referentie(doc) for doc in docs]
    for k in range(1, 9):
        niveau = sim.calculate(f"seal_sov_{k}", P)
        for i, doc in enumerate(docs):
            assert niveau[i] == int(refs[i][0].get(f"SOV-{k}", doc["seal"]).split("-")[1]), (k, doc)
    for eis in LIB["requirements"]:
        naam = bronnen.eis_variabele(eis["id"])
        status = sim.calculate(naam, P).decode_to_str()
        reden = sim.calculate(naam + "_reden", P)
        for i, doc in enumerate(docs):
            verwacht, verwachte_reden = refs[i][1][eis["id"]]
            assert (status[i], reden[i]) == (STATUS[verwacht], verwachte_reden), (eis["id"], doc)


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


def test_eigen_beleid_gelijk_aan_referentie_met_gewijzigde_bibliotheek():
    """De reform rekent hetzelfde als de referentie-engine op de bibliotheek met het eigen beleid erin."""
    wijzigingen = bronnen.reform("eigen_beleid")["wijzigingen"]
    lib = {**LIB, "requirements": bronnen.eisen_met(wijzigingen)}
    rng = random.Random(11)
    opties = {q["key"]: [o["value"] for o in q["options"]] + ([None] if q.get("unknown") else []) for q in QUESTIONS}
    docs = list(CASES.values()) + [
        {"seal": rng.choice(["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"]), "scope": {k: rng.choice(v) for k, v in opties.items()},
         **({"profile": p} if (p := rng.choice(PROFIELEN)) else {})} for _ in range(300)]
    sim = simuleer(docs, EigenBeleid(TBS))
    refs = [referentie(doc, lib)[1] for doc in docs]
    for w in wijzigingen:
        naam = bronnen.eis_variabele(w["id"])
        status, reden = sim.calculate(naam, P).decode_to_str(), sim.calculate(naam + "_reden", P)
        for i, doc in enumerate(docs):
            verwacht, verwachte_reden = refs[i][w["id"]]
            assert (status[i], reden[i]) == (STATUS[verwacht], verwachte_reden), (w["id"], doc)


def test_eigen_beleid_verandert_alleen_purmerend():
    docs = list(CASES.values())
    voor = simuleer(docs).calculate("eis_data_eigen_sleutels", P).decode_to_str()
    na = simuleer(docs, EigenBeleid(TBS)).calculate("eis_data_eigen_sleutels", P).decode_to_str()
    assert dict(zip(CASES, zip(voor, na, strict=True), strict=True)) == {
        "amsterdam-hent": ("opgenomen", "opgenomen"), "ggd-forensisch": ("opgenomen", "opgenomen"),
        "ggd-hn-reseller": ("weggelaten", "weggelaten"), "purmerend-bag": ("weggelaten", "open")}
    # De landelijke bibliotheek blijft ongewijzigd.
    assert TBS.variables["eis_data_eigen_sleutels"].reference == EigenBeleid(TBS).variables["eis_data_eigen_sleutels"].reference


def test_toets_bepaalt_b_en_i_hoog():
    sim = SimulationBuilder().build_from_entities(TBS, {"inkopen": {
        "hoog": {"beschikbaarheid": {P: 4}, "integriteit": {P: 5}},
        "laag": {"beschikbaarheid": {P: 3}, "integriteit": {P: 1}},
        "leeg": {}}})
    assert sim.calculate("beschikbaarheid_hoog", P).decode_to_str().tolist() == ["ja", "nee", "onbekend"]
    assert sim.calculate("integriteit_hoog", P).decode_to_str().tolist() == ["ja", "nee", "onbekend"]


def test_relevante_vraag_is_een_vraag_die_de_uitkomst_kan_veranderen():
    """vraag_<key>_relevant is waar precies als een ander antwoord op die vraag de eisenset of de conflicten verandert."""
    opties = {q["key"]: [o["value"] for o in q["options"]] + ([None] if q.get("unknown") else []) for q in QUESTIONS}
    rng = random.Random(3)
    docs = [{"seal": rng.choice(["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"]),
             "scope": {k: rng.choice(v) for k, v in opties.items()},
             **({"profile": p} if (p := rng.choice(PROFIELEN)) else {})} for _ in range(60)]
    docs += [{"seal": "SEAL-2", "scope": {"leverancier_beheert_dienst": False}}, {"seal": "SEAL-3", "scope": {}}]
    sim = simuleer(docs)
    # Elke variant (doc, vraag, antwoord) in één simulatie voor de conflicten.
    varianten = [(i, key, w) for i in range(len(docs)) for key, waarden in opties.items() for w in waarden]
    vsim = simuleer([{**docs[i], "scope": {**docs[i]["scope"], key: w}} for i, key, w in varianten])
    regels = conflicten.actieve(bronnen.eisen())
    conflict_uit = list(zip(*[vsim.calculate(bronnen.conflict_variabele(r["id"]), P).decode_to_str() for r in regels], strict=True))
    per_variant = dict(zip(varianten, conflict_uit, strict=True))
    for key, waarden in opties.items():
        relevant = sim.calculate(f"vraag_{key}_relevant", P)
        for i, doc in enumerate(docs):
            uitkomsten = {(tuple(sorted((e, s) for e, (s, _) in referentie({**doc, "scope": {**doc["scope"], key: w}})[1].items())),
                           per_variant[(i, key, w)])
                          for w in waarden}
            assert bool(relevant[i]) == (len(uitkomsten) > 1), (key, doc)


def test_vragen_vallen_weg_als_de_leverancier_niets_beheert():
    sim = simuleer([{"seal": "SEAL-2", "scope": {"leverancier_beheert_dienst": False, "soort_inkoop": "licenties", "cloud": False}}])
    niet = {q["key"] for q in QUESTIONS if not sim.calculate(f"vraag_{q['key']}_relevant", P)[0]}
    assert {"gedeeld_gebruik", "kritiek_proces", "kritieke_entiteit"} <= niet
    assert "leverancier_beheert_dienst" not in niet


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
        "data_act_overstappen": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing",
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
               sim.calculate("eis_da_overstappen", jaar).decode_to_str()[0])
        assert uit == verwacht, jaar
    assert TBS.parameters("2027-01-11").wetten.data_act.overstapkosten_toegestaan
    assert not TBS.parameters("2027-01-12").wetten.data_act.overstapkosten_toegestaan
