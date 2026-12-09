"""Feiten die uit de classificatietoets volgen, in plaats van ze aan de inkoper te vragen.

beschikbaarheid_hoog  ja als B >= toets.hoog_vanaf, nee als B lager is, onbekend als B onbekend is
integriteit_hoog      hetzelfde voor I

De eisen gebruiken ze als gewone voorwaarde (applies_when), net als een vraag uit questions.yaml.
Is de score onbekend, dan staat de eis open: eerst de toets invullen, niet gokken.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import feiten
from .entities import Inkoop
from .enums import JaNee

# feit -> (toetsvariabele, korte naam, uitleg)
AFGELEID = {
    "beschikbaarheid_hoog": ("beschikbaarheid", "B hoog", "De beschikbaarheid is hoog geclassificeerd in de toets"),
    "integriteit_hoog": ("integriteit", "I hoog", "De integriteit is hoog geclassificeerd in de toets"),
}


def _variabele(feit: str, score: str, label: str) -> type[Variable]:
    def formula(inkoop, period, parameters):
        s = inkoop(score, period)
        return np.select([s == 0, s >= parameters(period).toets.hoog_vanaf], [JaNee.onbekend, JaNee.ja], JaNee.nee)

    feiten.KEUZES[feit] = JaNee
    return type(feit, (Variable,), {
        "value_type": Enum, "possible_values": JaNee, "default_value": JaNee.onbekend,
        "entity": Inkoop, "definition_period": DateUnit.YEAR, "label": label + " (afgeleid uit de toets)",
        "reference": "data/toets.yaml: biv", "formula": formula, "__module__": __name__})


def met_toetsfeiten(doc: dict, hoog_vanaf: int = 4) -> dict:
    """Een scope-document (cases/*.yaml) met de afgeleide feiten in de scope, uit het toetsprofiel.

    Voor de referentie-engine (tooling/inkooptafel) en de Excel-export, die de scope direct lezen.
    """
    prof = doc.get("profile") or {}
    scope = dict(doc.get("scope") or {})
    for feit, (score, _, _) in AFGELEID.items():
        waarde = prof.get({"beschikbaarheid": "B", "integriteit": "I"}[score])
        scope[feit] = None if not waarde else waarde >= hoog_vanaf
    return {**doc, "scope": scope}


VARIABLES = [_variabele(f, s, label) for f, (s, _, label) in AFGELEID.items()]
