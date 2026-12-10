"""Welke vragen doen er nog toe? Per vraag een variabele vraag_<key>_relevant.

Een vraag is relevant als er een eis is die van het antwoord afhangt en die verder nog kan
gelden: het SEAL-niveau past, de wet waar hij uit volgt is in werking, en geen andere voorwaarde
faalt (een onbekende andere voorwaarde telt als "kan nog gelden"). Is een vraag niet relevant, dan verandert geen enkel antwoord erop
de eisenset; de wizard slaat hem dan over.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen, eisen, wetten
from .entities import Inkoop


def _variabele(key: str, bibliotheek: list[dict]) -> type[Variable]:
    afhankelijk = [e for e in bibliotheek if key in (e.get("applies_when") or {})]

    def formula(inkoop, period, parameters):
        relevant = np.zeros(inkoop.count, dtype=bool)
        for eis in afhankelijk:
            kan = eisen.niveau_past(eis, inkoop, period)
            wet = wetten.WET_VAN_EIS.get(eis["id"])
            if wet and not getattr(parameters(period).wetten, wetten.parameter_naam(wet)).in_werking:
                continue  # de wet geldt nog niet, dus de eis ook niet
            for feit, gewenst in eis["applies_when"].items():
                if feit != key:
                    bekend, klopt = eisen.voorwaarde(feit, gewenst, inkoop, period)
                    kan = kan & ~(bekend & ~klopt)
            relevant |= kan
        return relevant

    return type(f"vraag_{key}_relevant", (Variable,), {
        "value_type": bool, "entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
        "label": f"Doet de vraag '{key}' er nog toe voor de eisenset?",
        "documentation": "Eisen die ervan afhangen: " + ", ".join(e["id"] for e in afhankelijk),
        "formula": formula})


def variabelen(bibliotheek: list[dict]) -> list[type[Variable]]:
    return [_variabele(v["key"], bibliotheek) for v in bronnen.vragen()]


VARIABLES = variabelen(bronnen.eisen())
