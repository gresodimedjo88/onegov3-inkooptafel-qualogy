"""Stap 0: de vragen van de behoeftestelling (behoefte.yaml) zetten dezelfde feiten als de regels gebruiken."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from openfisca_core.simulation_builder import SimulationBuilder
from openfisca_inkooptafel import behoefte, bronnen
from test_openfisca import CASES, P, TBS

HERE = Path(__file__).resolve().parents[1]
CASE_BEHOEFTE = yaml.safe_load((HERE / "case_behoefte.yaml").read_text("utf-8"))


def sim(**inkopen):
    ents = {naam: {k: {P: v} for k, v in inv.items()} for naam, inv in inkopen.items()}
    return SimulationBuilder().build_from_entities(TBS, {"inkopen": ents})


def uit(s, var):
    r = s.calculate(var, P)
    return r.decode_to_str().tolist() if hasattr(r, "decode_to_str") else r.tolist()


def zichtbaar(antwoorden: dict) -> dict:
    """Zoals de wizard: het antwoord op een vervolgvraag telt alleen als de hoofdvraag het juiste antwoord heeft."""
    als = {q["key"]: q["als"] for q in behoefte.VRAGEN if "als" in q}
    return {k: v for k, v in antwoorden.items()
            if all(antwoorden.get(h) == w for h, w in als.get(k, {}).items())}


def feit(v):
    return "onbekend" if v is None else ("ja" if v is True else "nee" if v is False else v)


def test_elke_vraag_heeft_een_nummer_een_groep_en_wie_het_weet():
    groepen = bronnen.behoefte()["groepen"]
    nrs = [q["nr"] for q in behoefte.VRAGEN]
    assert len(set(nrs)) == len(nrs)
    for q in behoefte.VRAGEN:
        assert int(q["nr"].split(".")[0]) in groepen, q["nr"]
        assert q.get("wie"), q["nr"]


def test_elk_feit_wordt_gevraagd_of_afgeleid():
    gezet = {f for q in behoefte.VRAGEN for f in behoefte.feiten_van(q)}
    assert gezet == behoefte.FEITEN


@pytest.mark.parametrize("key", list(CASE_BEHOEFTE))
def test_case_als_antwoorden_geeft_dezelfde_feiten(key):
    case = CASE_BEHOEFTE[key]
    s = sim(x=zichtbaar(case["antwoorden"]))
    verschillen = case.get("verschillen") or {}
    afwijkend = {f: (uit(s, f)[0], feit(v)) for f, v in CASES[key]["scope"].items()
                 if f not in verschillen and uit(s, f)[0] != feit(v)}
    assert afwijkend == {}
    for f in verschillen:
        assert uit(s, f)[0] != feit(CASES[key]["scope"][f]), f"{key}: {f} is geen verschil meer"


def test_drempels_uit_contractwaarde_looptijd_en_organisatie():
    p = TBS.parameters(P).drempels
    s = sim(
        rijk_net_boven={"contractwaarde": p.europees_centraal, "organisatietype": "rijk", "looptijd_jaren": 4},
        gemeente_eronder={"contractwaarde": p.europees_centraal, "organisatietype": "gemeente", "looptijd_jaren": 4.5},
        fsr={"contractwaarde": p.fsr, "organisatietype": "waterschap"},
        onbekend={},
    )
    assert uit(s, "boven_europese_drempel") == ["ja", "nee", "ja", "onbekend"]
    assert uit(s, "raming_boven_fsr") == ["nee", "nee", "ja", "onbekend"]
    assert uit(s, "langlopend") == ["nee", "ja", "onbekend", "onbekend"]
    assert uit(s, "organisatie") == ["rijk", "gemeente", "overig", "onbekend"]


def test_vervolgvraag_is_nee_als_de_hoofdvraag_nee_is():
    s = sim(nee={"koppelingen": "nee", "soort_persoonsgegevens": "gewone"},
            ja={"koppelingen": "ja", "soort_persoonsgegevens": "bijzondere"},
            open_={})
    assert uit(s, "grensoverschrijdend") == ["nee", "onbekend", "onbekend"]
    assert uit(s, "zorg") == ["nee", "onbekend", "onbekend"]


def test_een_vraag_doet_ertoe_als_een_van_zijn_feiten_ertoe_doet():
    s = sim(x={})
    for q in behoefte.VRAGEN:
        if q.get("type") in (None, "bedrag") and q["key"] not in behoefte.FEITEN:
            verwacht = any(uit(s, f"vraag_{f}_relevant")[0] for f in behoefte.feiten_van(q))
            assert uit(s, f"vraag_{q['key']}_relevant")[0] == verwacht, q["key"]
