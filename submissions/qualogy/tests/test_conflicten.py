"""De conflictlaag (conflicten.yaml, openfisca_inkooptafel/conflicten.py).

Bewaakt dat de regels kloppen met de vragen, eisen en bronnen; dat de engine drie waarden kent
(geraakt, mogelijk, niet) en alleen meldt; en dat een regel voor een bibliotheek die niet geladen is
niet meedoet.
"""

from __future__ import annotations

from openfisca_inkooptafel import bronnen, conflicten
from test_openfisca import CASES, LIB, P, QUESTIONS, simuleer

PATRONEN = {"verbod", "keuze_tegen_eis", "wet_tegen_wet", "eis_tegen_aanbestedingsrecht", "eis_tegen_markt"}
TYPES = {"blokkerend", "voorwaardelijk", "afweging"}
VELDEN = {"id", "patroon", "titel", "als", "botst", "bronnen", "artikel", "type", "melding", "mag", "oplossen",
          "zekerheid", "herkomst"}
# Alleen op Alkemio gedeeld: mag niet in de repo (CHALLENGE.md).
ALLEEN_ALKEMIO = {"atlas-svb", "svb-maatregelenbibliotheek", "svb-checklists", "handreiking-profielen", "svb-kadernota"}


def _voorwaarden(regel):
    stapel = list(regel["als"])
    while stapel:
        v = stapel.pop()
        stapel += v.get("een_van", [])
        yield v


def test_regels_kloppen_met_vragen_eisen_en_bronnen():
    vragen = {q["key"]: q for q in QUESTIONS}
    eisen = {e["id"] for e in LIB["requirements"]}
    ids = [r["id"] for r in bronnen.conflicten()]
    assert len(ids) == len(set(ids))
    assert not set(ids) & {n["id"] for n in bronnen.conflicten_niet_opgenomen()}
    for r in bronnen.conflicten():
        assert VELDEN <= set(r), r["id"]
        assert r["patroon"] in PATRONEN and r["type"] in TYPES, r["id"]
        assert r["zekerheid"] in {"hoog", "middel", "laag"}, r["id"]
        for b in r["bronnen"]:
            assert b in bronnen.bronnen(), (r["id"], b)
            assert b not in ALLEEN_ALKEMIO, (r["id"], b)
        for v in _voorwaarden(r):
            assert len(set(v) & {"vraag", "eis", "seal", "een_van"}) == 1, (r["id"], v)
            if "vraag" in v:
                opties = [o["value"] for o in vragen[v["vraag"]]["options"]]
                for w in v["is"] if isinstance(v["is"], list) else [v["is"]]:
                    assert w in opties, (r["id"], v)
            if "eis" in v:
                assert v["eis"] in eisen, (r["id"], v)
            if "seal" in v:
                assert v["seal"] in (1, 2, 3, 4), (r["id"], v)


def test_alle_regels_doen_mee_met_onze_bibliotheek():
    assert len(conflicten.actieve(bronnen.eisen())) == len(bronnen.conflicten())


def test_regel_voor_een_bibliotheek_die_niet_geladen_is_doet_niet_mee():
    """Een regel die naar een eis uit een extra bibliotheek verwijst, gaat pas aan als die geladen is."""
    regel = {"id": "X", "als": [{"vraag": "cloud", "is": True}, {"een_van": [{"eis": "EXTRA-1"}]}]}
    assert not conflicten.actief(regel, bronnen.eisen())
    assert conflicten.actief(regel, [*bronnen.eisen(), {"id": "EXTRA-1"}])


def _uit(sim, n):
    return [{s: sorted(r["id"] for r in conflicten.actieve(bronnen.eisen())
                       if sim.calculate(bronnen.conflict_variabele(r["id"]), P).decode_to_str()[i] == s)
             for s in ("geraakt", "mogelijk")} for i in range(n)]


def test_conflicten_per_case():
    sim = simuleer(list(CASES.values()))
    uit = dict(zip(CASES, _uit(sim, len(CASES)), strict=True))
    assert uit["ggd-hn-reseller"] == {
        "geraakt": ["C14", "C24", "C34", "C44"],
        "mogelijk": ["C01", "C02", "C03", "C04", "C05", "C06", "C12", "C25", "C26", "C29", "C33"]}
    assert uit["purmerend-bag"]["geraakt"] == ["C15", "C21", "C31", "C34", "C37", "C40", "C42"]
    assert "C10" in uit["purmerend-bag"]["mogelijk"]  # persoonsgegevens nog onbekend
    assert {"C03", "C12", "C25", "C27", "C47"} <= set(uit["ggd-forensisch"]["geraakt"])
    assert {"C09", "C10", "C11", "C20"} <= set(uit["ggd-forensisch"]["mogelijk"])  # EER nog onbekend
    assert {"C13", "C30", "C46"} <= set(uit["amsterdam-hent"]["geraakt"])
    assert not any(sim.calculate("conflict_blokkeert", P))


def test_verboden_ai_blokkeert_en_onbekend_blokkeert_niet():
    basis = {"seal": "SEAL-2", "scope": {"ai_gebruik": "scoren_of_emotieherkenning"}}
    docs = [{**basis, "scope": {**basis["scope"], "ai": a}} for a in (True, False, None)]
    sim = simuleer(docs)
    assert sim.calculate("conflict_c01", P).decode_to_str().tolist() == ["geraakt", "niet", "mogelijk"]
    assert sim.calculate("conflict_c01_reden", P).tolist() == ["", "ai", "ai"]
    assert sim.calculate("conflict_blokkeert", P).tolist() == [True, False, False]


def test_een_van_is_drie_waardig():
    """C11: (onder Cbw of kritieke entiteit) en cloud en gegevens buiten de EER."""
    scope = {"cloud": True, "doorgifte_buiten_eer": True}
    gevallen = [({"onder_cbw": None, "kritieke_entiteit": True}, "geraakt"),
                ({"onder_cbw": False, "kritieke_entiteit": False}, "niet"),
                ({"onder_cbw": None, "kritieke_entiteit": False}, "mogelijk")]
    sim = simuleer([{"seal": "SEAL-2", "scope": {**scope, **g}} for g, _ in gevallen])
    assert sim.calculate("conflict_c11", P).decode_to_str().tolist() == [v for _, v in gevallen]


def test_conflict_op_een_eis_volgt_de_eis():
    """C13 hangt aan DATA-EIGEN-SLEUTELS: in je bestek = geraakt, te doen = mogelijk, niet nodig = niet."""
    scope = {"leverancier_beheert_dienst": True}
    sim = simuleer([{"seal": "SEAL-3", "scope": {**scope, "zeer_gevoelig": z}} for z in (True, None, False)])
    assert sim.calculate("eis_data_eigen_sleutels", P).decode_to_str().tolist() == ["opgenomen", "open", "weggelaten"]
    assert sim.calculate("conflict_c13", P).decode_to_str().tolist() == ["geraakt", "mogelijk", "niet"]


def test_ai_gebruik_wordt_alleen_gevraagd_als_er_ai_in_kan_zitten():
    sim = simuleer([{"seal": "SEAL-2", "scope": {"ai": a}} for a in (True, None, False)])
    assert sim.calculate("vraag_ai_gebruik_relevant", P).tolist() == [True, True, False]
