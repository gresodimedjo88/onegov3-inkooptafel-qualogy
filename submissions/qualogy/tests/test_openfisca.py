"""OpenFisca-model tegen de referentie-engines (tooling/inkooptafel: advies.py, selectie.py).

Het OpenFisca-model is wat de wizard gebruikt; de referentie-engines lezen rules.yaml en
requirements.yaml direct. Deze tests bewaken dat beide voor elke combinatie hetzelfde besluiten.
"""

from __future__ import annotations

import itertools
import random
from pathlib import Path

import pytest
from inkooptafel import advies, catalog, selectie
from openfisca_core.simulation_builder import SimulationBuilder
from openfisca_inkooptafel import CountryTaxBenefitSystem, afgeleid, bronnen, conflicten, soevereiniteit
from openfisca_inkooptafel.reforms.eigen_beleid import EigenBeleid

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
    """Een scope-document (cases/*.yaml) als OpenFisca-invoer, met B, I, V en proceskritikaliteit uit het profiel direct ingevuld."""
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


def test_scores_bepalen_b_en_i_hoog():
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
        "avg_verwerker": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "onbekend"},
        "avg_doorgifte": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "onbekend", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "onbekend"},
        "cbw_ketenbeveiliging": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "data_act_overstappen": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "avg_dpia": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "onbekend", "purmerend-bag": "niet_van_toepassing"},
        "data_act_overheidstoegang": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "ai_act_risicoklasse": {"amsterdam-hent": "onbekend", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "onbekend", "purmerend-bag": "niet_van_toepassing"},
        "ai_act_hoog_risico": {"amsterdam-hent": "onbekend", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "ai_act_transparantie": {"amsterdam-hent": "onbekend", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "cra_producten": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "wwke_continuiteit": {"amsterdam-hent": "onbekend", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "archiefwet_bewaren": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "woo_vindbaar": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "wdo_burgerportaal": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "iea_interoperabiliteit": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "sectorwet_termijnen": {"amsterdam-hent": "van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "van_toepassing"},
        "zorg_informatiebeveiliging": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "wgbo_dossier": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
        "fsr_melding": {"amsterdam-hent": "niet_van_toepassing", "ggd-forensisch": "niet_van_toepassing", "ggd-hn-reseller": "niet_van_toepassing", "purmerend-bag": "niet_van_toepassing"},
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
