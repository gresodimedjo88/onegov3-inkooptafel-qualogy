"""Het wettelijk kader: per verplichting uit wetten.yaml een variabele die zegt of hij geldt.

wet_<id>:        van_toepassing | onbekend | niet_van_toepassing
wet_<id>_reden:  "" als van toepassing; "niet_in_werking" als de wet op de rekendatum nog niet geldt;
                 anders het feit (vraag uit questions.yaml) dat niet klopt of nog onbekend is.

Of een wet geldt, hangt af van de datum: parameters/wetten/<wet>/in_werking.yaml. Zo rekent OpenFisca
voor elk jaar met de wetten die dan gelden. De voorwaarden zijn de antwoorden uit de wizard; een feit
dat niet klopt gaat voor een onbekend feit, net als bij de eisen.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum as Enum_
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen, feiten
from .entities import Inkoop
from .enums import Toepassing


def parameter_naam(wet: dict) -> str:
    return bronnen.naam(wet["wet"])


def beoordeel(wet: dict, inkoop, period, parameters) -> tuple[np.ndarray, np.ndarray]:
    n = inkoop.count
    geldt = bool(getattr(parameters(period).wetten, parameter_naam(wet)).in_werking)
    in_werking = np.full(n, geldt)
    faalt, onbekend, faal_reden, open_reden = feiten.toets_voorwaarden(wet["voorwaarden"], inkoop, period)
    keuzes = [~in_werking, faalt, onbekend]
    status = np.select(keuzes, [Toepassing.niet_van_toepassing, Toepassing.niet_van_toepassing, Toepassing.onbekend],
                       Toepassing.van_toepassing)
    reden = np.select(keuzes, ["niet_in_werking", faal_reden, open_reden], "")
    return status, reden


def _referentie(wet: dict) -> list[str]:
    bron = bronnen.bronnen().get(wet["wet"], {"name": wet["wet"]})
    return [f"{bron['name']}, {wet['artikel']}"] + ([bron["url"]] if bron.get("url") else [])


def _formules(wet: dict):
    def status(inkoop, period, parameters):
        return beoordeel(wet, inkoop, period, parameters)[0]

    def reden(inkoop, period, parameters):
        return beoordeel(wet, inkoop, period, parameters)[1]

    return status, reden


def variabelen(wetten: list[dict]) -> list[type[Variable]]:
    uit = []
    for wet in wetten:
        naam = bronnen.wet_variabele(wet["id"])
        status, reden = _formules(wet)
        gedeeld = {"entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
                   "reference": _referentie(wet), "documentation": wet["omschrijving"]}
        uit.append(type(naam, (Variable,), {
            **gedeeld, "value_type": Enum_, "possible_values": Toepassing,
            "default_value": Toepassing.niet_van_toepassing,
            "label": f"{wet['titel']} ({bronnen.bronnen().get(wet['wet'], {'name': wet['wet']})['name']}, {wet['artikel']})",
            "formula": status}))
        uit.append(type(naam + "_reden", (Variable,), {
            **gedeeld, "value_type": str,
            "label": f"Reden bij {wet['titel']}: 'niet_in_werking', of het feit dat niet klopt of onbekend is",
            "formula": reden}))
    return uit


class data_act_overstapkosten_toegestaan(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Data Act art. 29: overstapkosten (hoogstens de kostprijs) zijn op de rekendatum nog toegestaan"
    reference = "https://eur-lex.europa.eu/eli/reg/2023/2854/oj"

    def formula(inkoop, period, parameters):
        return np.full(inkoop.count, bool(parameters(period).wetten.data_act.overstapkosten_toegestaan))


# Welke wet een eis voorschrijft: eis-id -> verplichting uit wetten.yaml.
WET_VAN_EIS = {eis: wet for wet in bronnen.wetten() for eis in wet["eisen"]}

VARIABLES = [*variabelen(bronnen.wetten()), data_act_overstapkosten_toegestaan]
