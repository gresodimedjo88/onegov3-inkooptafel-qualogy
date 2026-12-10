"""Stap 2b: de SEAL-eisen per SOV (procesflow 0.3) en een proefberekening voor een inschrijving.

Knock-out:  per doel k een eis op het minimum (seal_sov_<k>). SEAL-0 betekent: geen minimum en geen knock-out.
Gunning:    de gewogen soevereiniteitsscore = som over de doelen van weging × behaald niveau / 4, in procenten.
            De wegingen staan als parameters in parameters/sov_score/weging/ (EU Cloud Sovereignty Framework).

De proefberekening laat zien wat de regels met een inschrijving doen: de inkoper vult per doel het niveau in
dat een inschrijver opgeeft (inschrijving_sov_<k>, -1 = niet ingevuld). OpenFisca zegt of de inschrijving
afvalt op een knock-out en welke score ze haalt. Het beoordelen van echte inschrijvingen blijft mensenwerk.

De teksten van de eisen staan in seal_routes.yaml (sov_eisen).
"""

from __future__ import annotations

import numpy as np
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from .entities import Inkoop
from .soevereiniteit import DOELEN


def _var(naam: str, value_type, label: str, formula=None, **extra) -> type[Variable]:
    attrs = {"value_type": value_type, "entity": Inkoop, "definition_period": DateUnit.YEAR, "label": label,
             "__module__": __name__, **extra}
    if formula:
        attrs["formula"] = formula
    return type(naam, (Variable,), attrs)


def _per_doel(k: int) -> list[type[Variable]]:
    def knockout(inkoop, period):
        return inkoop(f"seal_sov_{k}", period) > 0

    def weging(inkoop, period, parameters):
        return np.full(inkoop.count, float(getattr(parameters(period).sov_score.weging, f"sov_{k}")))

    def onder_minimum(inkoop, period):
        behaald = inkoop(f"inschrijving_sov_{k}", period)
        return inkoop(f"sov_{k}_knockout", period) & (behaald >= 0) & (behaald < inkoop(f"seal_sov_{k}", period))

    def punten(inkoop, period):
        behaald = np.clip(inkoop(f"inschrijving_sov_{k}", period), 0, 4)
        return inkoop(f"sov_{k}_weging", period) * behaald / 4

    naam = f"SOV-{k} {DOELEN[k]}"
    return [
        _var(f"sov_{k}_knockout", bool, f"Knock-out op het minimum voor {naam} (minimum hoger dan SEAL-0)", knockout),
        _var(f"sov_{k}_weging", float, f"Weging van {naam} in de soevereiniteitsscore (procent)", weging),
        _var(f"inschrijving_sov_{k}", int, f"Proefberekening: het SEAL-niveau dat een inschrijver opgeeft voor {naam}; -1 = niet ingevuld",
             default_value=-1),
        _var(f"inschrijving_sov_{k}_onder_minimum", bool, f"De inschrijving blijft op {naam} onder het minimum", onder_minimum),
        _var(f"inschrijving_sov_{k}_punten", float, f"Bijdrage van {naam} aan de score: weging × behaald niveau / 4", punten),
    ]


def _knockouts(inkoop, period):
    return sum(inkoop(f"sov_{k}_knockout", period).astype(int) for k in DOELEN)


def _compleet(inkoop, period):
    return np.all([inkoop(f"inschrijving_sov_{k}", period) >= 0 for k in DOELEN], axis=0)


def _afgewezen(inkoop, period):
    return np.any([inkoop(f"inschrijving_sov_{k}_onder_minimum", period) for k in DOELEN], axis=0)


def _score(inkoop, period):
    return sum(inkoop(f"inschrijving_sov_{k}_punten", period) for k in DOELEN)


def _max_score(inkoop, period):
    return sum(inkoop(f"sov_{k}_weging", period) for k in DOELEN)


VARIABLES = [
    *(v for k in DOELEN for v in _per_doel(k)),
    _var("sov_knockouts", int, "Aantal knock-outs per SOV (doelen met een minimum)", _knockouts),
    _var("sov_score_max", float, "Hoogst haalbare soevereiniteitsscore (som van de wegingen)", _max_score),
    _var("inschrijving_compleet", bool, "Proefberekening: voor elk doel is een niveau ingevuld", _compleet),
    _var("inschrijving_afgewezen", bool, "Proefberekening: de inschrijving blijft op minstens één doel onder het minimum", _afgewezen),
    _var("inschrijving_score", float, "Proefberekening: gewogen soevereiniteitsscore in procenten", _score),
]
