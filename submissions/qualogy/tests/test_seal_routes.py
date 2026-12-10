"""Stap 1: twee routes naar een SEAL-voorstel, vastleggen door de inkoper, en een minimum per SOV."""

from __future__ import annotations

from openfisca_core.simulation_builder import SimulationBuilder
from openfisca_inkooptafel import bronnen, seal_routes
from test_openfisca import P, TBS

# De eigen matrix uit de procesflow (0.3, stap 1b): rijen K1-K4, kolommen D1-D4.
MATRIX = {1: [1, 1, 2, 3], 2: [1, 2, 2, 3], 3: [2, 2, 3, 3], 4: [2, 3, 3, 4]}


def sim(**inkopen):
    ents = {naam: {k: {P: v} for k, v in inv.items()} for naam, inv in inkopen.items()}
    return SimulationBuilder().build_from_entities(TBS, {"inkopen": ents})


def uit(s, var):
    r = s.calculate(var, P)
    return r.decode_to_str().tolist() if hasattr(r, "decode_to_str") else r.tolist()


def test_matrix_gelijk_aan_de_procesflow_en_nooit_lager_per_stap():
    p = TBS.parameters(P).seal_routes.matrix
    for k in range(1, 5):
        rij = [int(getattr(getattr(p, f"k{k}"), f"d{d}")) for d in range(1, 5)]
        assert rij == MATRIX[k], k
        assert rij == sorted(rij), k
    for d in range(4):
        kolom = [MATRIX[k][d] for k in range(1, 5)]
        assert kolom == sorted(kolom), d


def test_routes_in_dezelfde_volgorde_als_het_bestand_en_de_toets_is_leidend():
    assert [r["id"] for r in bronnen.seal_routes()["routes"]] == seal_routes.ROUTES
    assert seal_routes.ROUTES[0] == "toets"


def test_dacc_route_volgt_het_vakje_met_de_ondergrens():
    keuzes = {f"k{k}d{d}": {"dacc_kritikaliteit": f"k{k}", "dacc_data": f"d{d}"} for k in range(1, 5) for d in range(1, 5)}
    s = sim(**keuzes)
    ondergrens = int(TBS.parameters(P).seal_routes.ondergrens)
    verwacht = [max(MATRIX[k][d - 1], ondergrens) for k in range(1, 5) for d in range(1, 5)]
    assert uit(s, "seal_route_dacc") == verwacht


def test_voorstel_uit_stap_0_en_de_keuze_van_de_inkoper_gaat_voor():
    s = sim(
        standaard={"persoonsgegevens": "nee"},
        burgers={"hoge_burgerimpact": "ja", "persoonsgegevens": "ja"},
        kritiek={"kritiek_proces": "ja", "hoge_burgerimpact": "ja", "zeer_gevoelig": "ja"},
        open_={},
        gekozen={"kritiek_proces": "ja", "zeer_gevoelig": "ja", "dacc_kritikaliteit": "k1", "dacc_data": "d1"},
    )
    assert uit(s, "dacc_k") == [2, 3, 4, 2, 1]
    assert uit(s, "dacc_d") == [2, 3, 4, 0, 1]
    assert uit(s, "dacc_k_voorstel_reden") == ["", "hoge_burgerimpact", "kritiek_proces", "", "kritiek_proces"]
    assert uit(s, "seal_route_dacc") == [2, 3, 4, 0, 2]


def test_toets_route_op_de_assen():
    s = sim(
        kritiek_geheim={"proceskritikaliteit": "kritiek", "vertrouwelijkheid": "geheim"},
        kern_b_hoog={"proceskritikaliteit": "kern", "beschikbaarheid": 4, "vertrouwelijkheid": "vertrouwelijk"},
        kern_b_laag={"proceskritikaliteit": "kern", "beschikbaarheid": 2, "vertrouwelijkheid": "openbaar"},
        v_onbekend={"proceskritikaliteit": "ondersteunend"},
    )
    assert uit(s, "toets_k") == [4, 3, 2, 1]
    assert uit(s, "toets_d") == [4, 3, 1, 0]
    assert uit(s, "seal_route_toets") == [4, 3, 2, 0]


def test_vastleggen_voorstel_en_aanname():
    """Vastgelegd gaat voor; anders het voorstel van de leidende route; anders de aanname uit de parameters."""
    toets = {"proceskritikaliteit": "kritiek", "vertrouwelijkheid": "geheim"}
    s = sim(
        vast={**toets, "seal_niveau": 3},
        voorstel_toets={**toets},
        voorstel_dacc={"persoonsgegevens": "ja"},
        niets={},
    )
    aanname = int(TBS.parameters(P).aannames.seal_bij_onbekend)
    assert uit(s, "seal_herkomst") == ["vastgelegd", "voorstel", "voorstel", "aanname"]
    assert uit(s, "seal_voorstel_route") == ["toets", "toets", "dacc", ""]
    assert uit(s, "seal_gebruikt") == [3, 4, 2, aanname]
    assert uit(s, "seal_is_aanname") == [False, False, False, True]


def test_verschil_tussen_de_routes_vraagt_om_motivering():
    toets = {"proceskritikaliteit": "kritiek", "vertrouwelijkheid": "geheim"}  # toets: SEAL-4
    s = sim(
        gelijk={**toets, "dacc_kritikaliteit": "k4", "dacc_data": "d4", "seal_niveau": 4},
        toets_hoger={**toets, "dacc_kritikaliteit": "k2", "dacc_data": "d3", "seal_niveau": 4},
        dacc_hoger={"proceskritikaliteit": "ondersteunend", "vertrouwelijkheid": "openbaar",
                    "dacc_kritikaliteit": "k4", "dacc_data": "d4"},
        afwijkend_vastgelegd={**toets, "dacc_kritikaliteit": "k4", "dacc_data": "d4", "seal_niveau": 3},
    )
    assert uit(s, "seal_routes_verschil") == ["gelijk", "toets_hoger", "dacc_hoger", "gelijk"]
    assert uit(s, "seal_motivering_nodig") == [False, True, True, True]


def test_minimum_per_sov_gaat_voor_de_standaard_en_verandert_de_eisen():
    """DATA-EIGEN-SLEUTELS hoort bij SEAL-3 en -4 op SOV-3: een lager minimum op SOV-3 laat hem vallen."""
    basis = {"seal_niveau": 3, "leverancier_beheert_dienst": "ja", "zeer_gevoelig": "ja"}
    s = sim(standaard=basis, lager={**basis, "seal_min_sov_3": 2}, hoger={**basis, "seal_min_sov_7": 4})
    assert uit(s, "seal_sov_3_standaard") == [3, 3, 3]
    assert uit(s, "seal_sov_3") == [3, 2, 3]
    assert uit(s, "seal_sov_7") == [3, 3, 4]
    assert uit(s, "eis_data_eigen_sleutels") == ["opgenomen", "weggelaten", "opgenomen"]


def test_dacc_vragen_doen_ertoe_zolang_er_niets_is_vastgelegd():
    """Kritiek proces telt hier alleen voor het voorstel: de leverancier beheert niets, dus de uitwijkeis speelt niet."""
    geen = {"leverancier_beheert_dienst": "nee"}
    s = sim(niets=geen, vast={**geen, "seal_niveau": 3},
            toets={**geen, "proceskritikaliteit": "kritiek", "vertrouwelijkheid": "geheim"})
    assert uit(s, "vraag_kritiek_proces_relevant") == [True, False, False]
