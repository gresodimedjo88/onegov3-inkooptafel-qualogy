"""ATLAS (stap 1a): voorstel per stelknop uit stap 0, profiel A/B/C, SEAL-voorstel en de afgeleide B, I, V en proceskritikaliteit."""

from __future__ import annotations

from openfisca_core.simulation_builder import SimulationBuilder
from openfisca_inkooptafel import atlas, bronnen

from test_openfisca import P, TBS


def sim(**inkopen):
    return SimulationBuilder().build_from_entities(TBS, {"inkopen": {k: {n: {P: w} for n, w in v.items()} for k, v in inkopen.items()}})


def uit(s, var):
    r = s.calculate(var, P)
    return r.decode_to_str().tolist() if hasattr(r, "decode_to_str") else r.tolist()


def standen(*sk):
    return {f"atlas_sk{i}_keuze": n for i, n in enumerate(sk, 1)}


def test_zes_stelknoppen_met_vier_standen_uit_de_mockup():
    a = bronnen.atlas()
    assert atlas.KNOPPEN == ["sk1", "sk2", "sk3", "sk4", "sk5", "sk6"]
    assert all(len(k["standen"]) == 4 and k["vraag"] and k["hulp"] for k in a["knoppen"])
    assert set(a["voorstel"]) == set(atlas.KNOPPEN) and len(a["standen"]) == 4


def test_profiel_zoals_de_procesflow():
    s = sim(kj={"atlas_kroonjuweel": "ja"},
            vier=standen(1, 1, 1, 1, 1, 4), drie=standen(3, 1, 1, 1, 1, 1),
            krit=standen(1, 1, 1, 2, 1, 1), laag=standen(2, 2, 2, 1, 2, 2), half=standen(1, 1, 1, 0, 0, 0))
    assert uit(s, "atlas_profiel") == ["C", "C", "B", "B", "A", ""]
    assert uit(s, "seal_route_atlas") == [4, 4, 3, 3, 2, 0]
    reden = uit(s, "atlas_profiel_reden")
    assert reden[2].startswith("Stand 3 op gegevensgevoeligheid") and reden[3].startswith("Kritikaliteit op stand 2")


def test_voorstel_uit_stap_0_en_de_keuze_gaat_voor():
    ggd = {"soort_persoonsgegevens": "bijzondere", "burgerimpact": "ernstig", "wettelijke_taak": "ja", "beheer": "leverancier",
           "waar_draait": "saas", "archiefbescheiden": "ja", "burgerportaal": "nee"}
    s = sim(ggd=ggd, keuze={**ggd, "atlas_sk1_keuze": 1}, leeg={})
    assert [uit(s, f"atlas_sk{i}_voorstel")[0] for i in range(1, 7)] == [3, 3, 3, 3, 3, 3]
    assert uit(s, "atlas_sk1") == [3, 1, 0]
    assert uit(s, "seal_voorstel_route") == ["atlas", "atlas", ""]


def test_b_en_i_hoog_bij_stand_3_of_4():
    s = sim(hoog=standen(3, 4, 1, 1, 1, 1), laag=standen(2, 2, 1, 1, 1, 1), leeg={})
    assert uit(s, "integriteit") == [4, 3, 0] and uit(s, "beschikbaarheid") == [5, 3, 0]
    assert uit(s, "integriteit_hoog") == ["ja", "nee", "onbekend"]
    assert uit(s, "beschikbaarheid_hoog") == ["ja", "nee", "onbekend"]


def test_vertrouwelijkheid_en_proceskritikaliteit_afgeleid():
    s = sim(geheim=standen(3, 1, 1, 4, 1, 1), vertr=standen(2, 1, 1, 3, 1, 1),
            open={**standen(1, 1, 1, 1, 1, 1), "soort_persoonsgegevens": "geen"},
            kj={**standen(1, 1, 1, 1, 1, 1), "atlas_kroonjuweel": "ja"}, leeg={})
    assert uit(s, "vertrouwelijkheid") == ["geheim", "vertrouwelijk", "openbaar", "vertrouwelijk", "onbekend"]
    assert uit(s, "proceskritikaliteit") == ["kritiek", "kern", "ondersteunend", "kritiek", "onbekend"]
