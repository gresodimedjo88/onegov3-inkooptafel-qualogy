"""De feiten over de inkoop: het SEAL-niveau en de vragen uit questions.yaml.

Elke vraag wordt een invoervariabele. Ja/nee-vragen krijgen de lijst JaNee; andere vragen
een eigen lijst met hun opties. Wat niet is ingevuld, is "onbekend": de tool vraagt dan door.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen
from .entities import Inkoop
from .enums import JaNee

KEUZES: dict[str, type[Enum]] = {}  # vraag -> antwoordlijst


def _keuzelijst(vraag: dict) -> type[Enum]:
    waarden = [o["value"] for o in vraag["options"]]
    if all(isinstance(w, bool) for w in waarden):
        return JaNee
    leden = [("onbekend", "Nog niet gekozen")] + [(bronnen.naam(o["value"]), o["label"]) for o in vraag["options"]]
    return Enum("".join(p.title() for p in vraag["key"].split("_")), leden)


def lid(vraag_key: str, waarde):
    """Het lid van de antwoordlijst voor een waarde uit requirements.yaml (true/false of een optie)."""
    lijst = KEUZES[vraag_key]
    if isinstance(waarde, bool):
        return JaNee.ja if waarde else JaNee.nee
    return lijst[bronnen.naam(waarde)]


def _vraagvariabele(vraag: dict) -> type[Variable]:
    lijst = _keuzelijst(vraag)
    KEUZES[vraag["key"]] = lijst
    return type(vraag["key"], (Variable,), {
        "value_type": Enum,
        "possible_values": lijst,
        "default_value": lijst.onbekend,
        "entity": Inkoop,
        "definition_period": DateUnit.YEAR,
        "label": vraag["label"],
        "documentation": vraag.get("help", ""),
        "__module__": __name__,
    })


class seal_niveau(Variable):
    value_type = int
    default_value = 0
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Indicatief SEAL-niveau van de DACC-matrix (1-4); 0 = weet ik niet"


class seal_gebruikt(Variable):
    value_type = int
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "SEAL-niveau waarmee gerekend wordt (bij 'weet ik niet' de aanname)"

    def formula(inkoop, period, parameters):
        niveau = inkoop("seal_niveau", period)
        return np.where(niveau == 0, parameters(period).aannames.seal_bij_onbekend, niveau)


class seal_is_aanname(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Het SEAL-niveau is een aanname (de inkoper wist het niet)"

    def formula(inkoop, period):
        return inkoop("seal_niveau", period) == 0


class leveranciersafhankelijk(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Het proces hangt af van een leverancier die de dienst beheert"

    def formula(inkoop, period):
        return inkoop("leverancier_beheert_dienst", period) == JaNee.ja


VARIABLES = [_vraagvariabele(v) for v in bronnen.vragen()] + [
    seal_niveau, seal_gebruikt, seal_is_aanname, leveranciersafhankelijk]
