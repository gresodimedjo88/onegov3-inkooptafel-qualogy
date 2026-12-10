"""De feiten over de inkoop: het SEAL-niveau en de vragen uit questions.yaml.

Elke vraag wordt een invoervariabele. Ja/nee-vragen krijgen de lijst JaNee; andere vragen
een eigen lijst met hun opties. Wat niet is ingevuld, is "onbekend": de tool vraagt dan door.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import behoefte, bronnen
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
    # Volgt het feit uit een vraag van de behoeftestelling (behoefte.py), dan rekent OpenFisca het uit.
    # Een ingevuld antwoord op het feit zelf gaat voor (de cases en de tests zetten feiten direct).
    formule = behoefte.formule(vraag["key"], lijst)
    return type(vraag["key"], (Variable,), {
        **({"formula": formule} if formule else {}),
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
    label = "Het SEAL-niveau dat de inkoper vastlegt (1-4); 0 = nog niet vastgelegd"


class seal_gebruikt(Variable):
    value_type = int
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "SEAL-niveau waarmee gerekend wordt: vastgelegd, anders het voorstel van de routes, anders de aanname"

    def formula(inkoop, period, parameters):
        niveau = inkoop("seal_niveau", period)
        voorstel = inkoop("seal_voorstel", period)
        return np.select([niveau > 0, voorstel > 0], [niveau, voorstel], parameters(period).aannames.seal_bij_onbekend)


class seal_is_aanname(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Het SEAL-niveau is een aanname: niet vastgelegd en geen route kan iets voorstellen"

    def formula(inkoop, period):
        return (inkoop("seal_niveau", period) == 0) & (inkoop("seal_voorstel", period) == 0)


class leveranciersafhankelijk(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Het proces hangt af van een leverancier die de dienst beheert"

    def formula(inkoop, period):
        return inkoop("leverancier_beheert_dienst", period) == JaNee.ja


def toets_voorwaarden(voorwaarden: dict, inkoop, period):
    """Toets voorwaarden (vraag -> gewenst antwoord of lijst) voor alle inkopen tegelijk.

    Geeft (faalt, onbekend, faal_reden, open_reden): een feit dat niet klopt gaat voor een onbekend
    feit; de reden is het eerste feit in de volgorde van de voorwaarden.
    """
    n = inkoop.count
    faalt = np.zeros(n, dtype=bool)
    onbekend = np.zeros(n, dtype=bool)
    faal_reden = np.full(n, "", dtype=object)
    open_reden = np.full(n, "", dtype=object)
    for feit, gewenst in (voorwaarden or {}).items():
        waarde = inkoop(feit, period)
        leden = [lid(feit, w) for w in (gewenst if isinstance(gewenst, list) else [gewenst])]
        bekend = waarde != KEUZES[feit].onbekend
        klopt = np.any([waarde == x for x in leden], axis=0)
        faal = bekend & ~klopt
        faal_reden = np.where(faal & ~faalt, feit, faal_reden)
        open_reden = np.where(~bekend & ~onbekend, feit, open_reden)
        faalt |= faal
        onbekend |= ~bekend
    return faalt, onbekend, faal_reden, open_reden


VARIABLES = [_vraagvariabele(v) for v in bronnen.vragen()] + [
    seal_niveau, seal_gebruikt, seal_is_aanname, leveranciersafhankelijk]
