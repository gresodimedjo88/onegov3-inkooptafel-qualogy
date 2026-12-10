"""Stap 2b: knock-out per SOV op het minimum, de gewogen soevereiniteitsscore en de proefberekening."""

from __future__ import annotations

import pytest
from openfisca_inkooptafel import bronnen
from openfisca_inkooptafel.soevereiniteit import DOELEN
from test_openfisca import P, TBS
from test_seal_routes import sim, uit

# Weging per doelstelling volgens het EU Cloud Sovereignty Framework v1.2.1 (procesflow 0.3, stap 1c).
ECSF = {1: 15, 2: 10, 3: 10, 4: 15, 5: 20, 6: 15, 7: 10, 8: 5}


def bod(niveaus):
    return {f"inschrijving_sov_{k}": n for k, n in niveaus.items()}


def test_wegingen_volgen_het_framework_en_tellen_op_tot_100():
    p = TBS.parameters(P).sov_score.weging
    assert {k: int(getattr(p, f"sov_{k}")) for k in DOELEN} == ECSF
    assert sum(ECSF.values()) == 100


def test_teksten_voor_knockout_en_gunning_staan_in_het_bestand():
    teksten = bronnen.seal_routes()["sov_eisen"]
    for veld in ("{k}", "{naam}", "{n}", "{factoren}"):
        assert veld in teksten["knockout"]["tekst"] + teksten["knockout"]["titel"]
    assert teksten["gunning"]["titel"] and teksten["geen_minimum"]
    assert set(bronnen.seal_routes()["sov"]) == set(DOELEN)


def test_knockout_per_doel_op_het_minimum_en_geen_bij_seal_0():
    s = sim(standaard={"seal_niveau": 3}, geen_8={"seal_niveau": 3, "seal_min_sov_8": 0},
            lager_3={"seal_niveau": 3, "seal_min_sov_3": 1})
    assert uit(s, "sov_8_knockout") == [True, False, True]
    assert uit(s, "sov_knockouts") == [8, 7, 8]
    assert uit(s, "seal_sov_3") == [3, 3, 1]


def test_seal_0_laat_de_seal_eisen_van_dat_doel_vallen_maar_niet_de_wet():
    """SOV-3: DATA-EIGEN-SLEUTELS is een SEAL-eis, AVG-VERWERKERSOVEREENKOMST (SOV-2) een wettelijke bodem."""
    basis = {"seal_niveau": 3, "leverancier_beheert_dienst": "ja", "zeer_gevoelig": "ja", "persoonsgegevens": "ja"}
    s = sim(standaard=basis, geen={**basis, "seal_min_sov_3": 0, "seal_min_sov_2": 0})
    assert uit(s, "eis_data_eigen_sleutels") == ["opgenomen", "weggelaten"]
    assert uit(s, "eis_avg_verwerkersovereenkomst") == ["opgenomen", "opgenomen"]


def test_proefberekening_afwijzen_onder_het_minimum():
    alles_3 = bod({k: 3 for k in DOELEN})
    s = sim(
        gelijk={"seal_niveau": 3, **alles_3},
        een_te_laag={"seal_niveau": 3, **alles_3, "inschrijving_sov_5": 2},
        te_laag_zonder_minimum={"seal_niveau": 3, **alles_3, "inschrijving_sov_5": 0, "seal_min_sov_5": 0},
        half_ingevuld={"seal_niveau": 3, **bod({1: 3, 2: 1})},
    )
    assert uit(s, "inschrijving_afgewezen") == [False, True, False, True]
    assert uit(s, "inschrijving_sov_5_onder_minimum") == [False, True, False, False]
    assert uit(s, "inschrijving_compleet") == [True, True, True, False]


def test_score_is_gewogen_behaald_niveau():
    s = sim(
        alles_4={"seal_niveau": 3, **bod({k: 4 for k in DOELEN})},
        alles_2={"seal_niveau": 3, **bod({k: 2 for k in DOELEN})},
        alleen_5={"seal_niveau": 3, **bod({5: 4})},
        niets={"seal_niveau": 3},
    )
    assert uit(s, "inschrijving_score") == pytest.approx([100.0, 50.0, 20.0, 0.0])
    assert uit(s, "sov_score_max") == pytest.approx([100.0] * 4)
