"""Stap 1: het SEAL-niveau bepalen met twee routes (seal_routes.yaml), en wat de inkoper vastlegt.

Route toets (leidend):  de classificatietoets op de assen van de matrix.
    kritikaliteit: kritiek = K4; kern = K3 als B hoog is, anders K2; ondersteunend = K1; anders onbekend
    data:          openbaar = D1; vertrouwelijk = D3; geheim = D4; anders onbekend
Route dacc (controle):  de inkoper kiest K en D; antwoorden uit stap 0 geven een voorstel.
    kritikaliteit: kritiek proces of kritieke entiteit = K4; grote gevolgen voor burgers = K3; anders K2
    data:          zeer gevoelig = D4; persoonsgegevens = D3; geen persoonsgegevens = D2; onbekend = geen voorstel

Elke route geeft seal_route_<id>: het vakje uit de matrix (parameters/seal_routes/matrix.yaml), nooit lager
dan de ondergrens; 0 als een as nog onbekend is. seal_voorstel is de eerste route (in de volgorde van
ROUTES) die een voorstel kan doen. Een extra route, zoals ATLAS, is een variabele seal_route_<id> hier en
een regel in ROUTES en seal_routes.yaml.

Vastleggen gebeurt met seal_niveau (feiten.py). Zolang de inkoper niets vastlegt, rekent het model met het
voorstel (seal_herkomst = "voorstel"); is er ook geen voorstel, dan met de aanname uit de parameters.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from .entities import Inkoop
from .enums import DaccData, DaccKritikaliteit, JaNee, Kritikaliteit, Vertrouwelijkheid

# Vragen uit stap 0 die een voorstel voor de DACC-assen geven (relevant zolang niets is vastgelegd).
DACC_VRAGEN = ["kritiek_proces", "kritieke_entiteit", "hoge_burgerimpact", "zeer_gevoelig", "persoonsgegevens"]


def _var(naam: str, value_type, label: str, formula=None, **extra) -> type[Variable]:
    attrs = {"value_type": value_type, "entity": Inkoop, "definition_period": DateUnit.YEAR, "label": label,
             "__module__": __name__, **extra}
    if formula:
        attrs["formula"] = formula
    return type(naam, (Variable,), attrs)


def matrix(k: np.ndarray, d: np.ndarray, parameters, period) -> np.ndarray:
    """Het vakje uit de matrix voor K en D (1-4), met de ondergrens; 0 als K of D onbekend (0) is."""
    p = parameters(period).seal_routes
    tabel = np.zeros((5, 5), dtype=int)
    for i in range(1, 5):
        for j in range(1, 5):
            tabel[i, j] = int(getattr(getattr(p.matrix, f"k{i}"), f"d{j}"))
    uit = tabel[k, d]
    return np.where(uit > 0, np.maximum(uit, int(p.ondergrens)), 0)


# --- Route dacc: de inkoper kiest, stap 0 stelt voor ------------------------

def _ja(inkoop, period, vraag):
    return inkoop(vraag, period) == JaNee.ja


def _k_voorstel(inkoop, period):
    k4 = _ja(inkoop, period, "kritiek_proces") | _ja(inkoop, period, "kritieke_entiteit")
    return np.select([k4, _ja(inkoop, period, "hoge_burgerimpact")], [4, 3], 2)


def _k_voorstel_reden(inkoop, period):
    return np.select([_ja(inkoop, period, "kritiek_proces"), _ja(inkoop, period, "kritieke_entiteit"),
                      _ja(inkoop, period, "hoge_burgerimpact")],
                     ["kritiek_proces", "kritieke_entiteit", "hoge_burgerimpact"], "")


def _d_voorstel(inkoop, period):
    pg = inkoop("persoonsgegevens", period)
    return np.select([_ja(inkoop, period, "zeer_gevoelig"), pg == JaNee.ja, pg == JaNee.nee], [4, 3, 2], 0)


def _d_voorstel_reden(inkoop, period):
    pg = inkoop("persoonsgegevens", period)
    return np.select([_ja(inkoop, period, "zeer_gevoelig"), pg != JaNee.onbekend], ["zeer_gevoelig", "persoonsgegevens"],
                     "persoonsgegevens")


def _gekozen(lijst: type[Enum], invoer: str, voorstel: str, letter: str):
    def formula(inkoop, period):
        keuze = inkoop(invoer, period)
        n = np.select([keuze == lijst[f"{letter}{i}"] for i in range(1, 5)], [1, 2, 3, 4], 0)
        return np.where(n > 0, n, inkoop(voorstel, period))
    return formula


def _route_dacc(inkoop, period, parameters):
    return matrix(inkoop("dacc_k", period), inkoop("dacc_d", period), parameters, period)


# --- Route toets: de classificatietoets op dezelfde assen -------------------

def _toets_k(inkoop, period, parameters):
    pk = inkoop("proceskritikaliteit", period)
    b_hoog = inkoop("beschikbaarheid", period) >= parameters(period).toets.hoog_vanaf
    return np.select([pk == Kritikaliteit.kritiek, (pk == Kritikaliteit.kern) & b_hoog, pk == Kritikaliteit.kern,
                      pk == Kritikaliteit.ondersteunend], [4, 3, 2, 1], 0)


def _toets_d(inkoop, period):
    v = inkoop("vertrouwelijkheid", period)
    return np.select([v == Vertrouwelijkheid.openbaar, v == Vertrouwelijkheid.vertrouwelijk, v == Vertrouwelijkheid.geheim],
                     [1, 3, 4], 0)


def _route_toets(inkoop, period, parameters):
    return matrix(inkoop("toets_k", period), inkoop("toets_d", period), parameters, period)


# De routes in rangorde: de eerste die een voorstel kan doen, is leidend. Gelijk aan seal_routes.yaml.
ROUTES = ["toets", "dacc"]


def _voorstel(inkoop, period):
    uit = np.zeros(inkoop.count, dtype=int)
    for r in reversed(ROUTES):
        n = inkoop(f"seal_route_{r}", period)
        uit = np.where(n > 0, n, uit)
    return uit


def _voorstel_route(inkoop, period):
    uit = np.full(inkoop.count, "", dtype=object)
    for r in reversed(ROUTES):
        uit = np.where(inkoop(f"seal_route_{r}", period) > 0, r, uit)
    return uit


def _verschil(inkoop, period):
    t, d = inkoop("seal_route_toets", period), inkoop("seal_route_dacc", period)
    return np.select([(t == 0) | (d == 0), t == d, t > d], ["onvolledig", "gelijk", "toets_hoger"], "dacc_hoger")


def _motivering_nodig(inkoop, period):
    vast, voorstel = inkoop("seal_niveau", period), inkoop("seal_voorstel", period)
    return ((vast > 0) & (voorstel > 0) & (vast != voorstel)) | np.isin(inkoop("seal_routes_verschil", period),
                                                                         ["toets_hoger", "dacc_hoger"])


def _herkomst(inkoop, period):
    vast, voorstel = inkoop("seal_niveau", period), inkoop("seal_voorstel", period)
    return np.select([vast > 0, voorstel > 0], ["vastgelegd", "voorstel"], "aanname")


VARIABLES = [
    _var("dacc_kritikaliteit", Enum, "DACC-matrix: de kritikaliteit die de inkoper kiest (onbekend = het voorstel)",
         possible_values=DaccKritikaliteit, default_value=DaccKritikaliteit.onbekend),
    _var("dacc_data", Enum, "DACC-matrix: de dataclassificatie die de inkoper kiest (onbekend = het voorstel)",
         possible_values=DaccData, default_value=DaccData.onbekend),
    _var("dacc_k_voorstel", int, "Voorstel uit stap 0 voor de kritikaliteit (1-4)", _k_voorstel),
    _var("dacc_k_voorstel_reden", str, "Het antwoord dat het voorstel voor de kritikaliteit geeft ('' = standaard K2)",
         _k_voorstel_reden),
    _var("dacc_d_voorstel", int, "Voorstel uit stap 0 voor de dataclassificatie (1-4; 0 = geen voorstel)", _d_voorstel),
    _var("dacc_d_voorstel_reden", str, "Het antwoord dat het voorstel voor de data geeft (of nog open is)", _d_voorstel_reden),
    _var("dacc_k", int, "Kritikaliteit op de DACC-matrix: de keuze van de inkoper, anders het voorstel",
         _gekozen(DaccKritikaliteit, "dacc_kritikaliteit", "dacc_k_voorstel", "k")),
    _var("dacc_d", int, "Dataclassificatie op de DACC-matrix: de keuze van de inkoper, anders het voorstel (0 = onbekend)",
         _gekozen(DaccData, "dacc_data", "dacc_d_voorstel", "d")),
    _var("seal_route_dacc", int, "SEAL-voorstel van de DACC-matrix (eigen versie); 0 = niet te bepalen", _route_dacc),
    _var("toets_k", int, "Kritikaliteit volgens de classificatietoets (1-4; 0 = onbekend)", _toets_k),
    _var("toets_d", int, "Dataclassificatie volgens de classificatietoets (1, 3 of 4; 0 = onbekend)", _toets_d),
    _var("seal_route_toets", int, "SEAL-voorstel van de classificatietoets op de matrix; 0 = niet te bepalen", _route_toets),
    _var("seal_voorstel", int, "SEAL-voorstel van de leidende route die iets kan voorstellen; 0 = geen voorstel", _voorstel),
    _var("seal_voorstel_route", str, "De route waar het voorstel vandaan komt ('' = geen)", _voorstel_route),
    _var("seal_routes_verschil", str, "gelijk | toets_hoger | dacc_hoger | onvolledig", _verschil),
    _var("seal_motivering_nodig", bool, "De routes verschillen, of het vastgelegde niveau wijkt af van het voorstel",
         _motivering_nodig),
    _var("seal_herkomst", str, "vastgelegd (door de inkoper) | voorstel (van een route) | aanname (parameter)", _herkomst),
]
