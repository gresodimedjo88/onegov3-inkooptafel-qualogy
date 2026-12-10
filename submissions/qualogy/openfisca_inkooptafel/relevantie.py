"""Welke vragen doen er nog toe? Per vraag een variabele vraag_<key>_relevant.

Een vraag is relevant als er een eis of een conflictregel is die van het antwoord afhangt en die
verder nog kan gelden:
- een eis: het SEAL-niveau past, de wet waar hij uit volgt is in werking, en geen andere voorwaarde faalt;
- een conflictregel (conflicten.yaml): geen andere voorwaarde faalt.
Een onbekende andere voorwaarde telt als "kan nog gelden". Is een vraag niet relevant, dan verandert
geen enkel antwoord erop de eisenset of de conflicten; de wizard slaat hem dan over.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen, conflicten, eisen, seal_routes, wetten
from .entities import Inkoop


def _variabele(key: str, bibliotheek: list[dict], regels: list[dict]) -> type[Variable]:
    afhankelijk = [e for e in bibliotheek if key in (e.get("applies_when") or {})]
    regels_ = [r for r in regels if key in conflicten.vragen_in(r["als"])]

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
        for regel in regels_:
            kan = np.ones(inkoop.count, dtype=bool)
            rest_open = np.zeros(inkoop.count, dtype=bool)
            for v in regel["als"]:
                if key not in conflicten.vragen_in([v]):
                    bekend, klopt = conflicten.voorwaarde(v, inkoop, period)
                    kan = kan & ~(bekend & ~klopt)
                    rest_open |= ~bekend
            for v in regel["als"]:
                if "een_van" in v and key in conflicten.vragen_in([v]):
                    # Klopt een ander deel van "een van" al, dan maakt dit antwoord niets uit. Is een ander
                    # deel nog open, dan maakt het alleen uit als de rest van de regel al vaststaat.
                    anders = [conflicten.voorwaarde(x, inkoop, period) for x in v["een_van"]
                              if key not in conflicten.vragen_in([x])]
                    ander_waar = np.any([b & k for b, k in anders], axis=0) if anders else False
                    ander_open = np.any([~b for b, _ in anders], axis=0) if anders else False
                    kan = kan & ~ander_waar & ~(ander_open & rest_open)
            relevant |= kan
        if key in seal_routes.DACC_VRAGEN:
            # Zolang de inkoper geen SEAL-niveau vastlegt en de toets nog niets voorstelt, kan dit antwoord het
            # voorstel van de DACC-matrix veranderen (en daarmee het niveau waarmee gerekend wordt).
            relevant |= (inkoop("seal_niveau", period) == 0) & (inkoop("seal_route_toets", period) == 0)
        return relevant

    documentatie = "Eisen die ervan afhangen: " + (", ".join(e["id"] for e in afhankelijk) or "geen")
    if regels_:
        documentatie += ". Conflictregels: " + ", ".join(r["id"] for r in regels_)
    return type(f"vraag_{key}_relevant", (Variable,), {
        "value_type": bool, "entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
        "label": f"Doet de vraag '{key}' er nog toe voor de eisenset of de conflicten?",
        "documentation": documentatie, "formula": formula})


def variabelen(bibliotheek: list[dict]) -> list[type[Variable]]:
    regels = conflicten.actieve(bibliotheek)
    return [_variabele(v["key"], bibliotheek, regels) for v in bronnen.vragen()]


VARIABLES = variabelen(bronnen.eisen())
