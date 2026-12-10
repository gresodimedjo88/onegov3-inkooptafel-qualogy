"""Per eis uit requirements.yaml twee variabelen: de status en de reden.

eis_<id>:        opgenomen | open | weggelaten
eis_<id>_reden:  "" als opgenomen; "niveau" als het SEAL-niveau niet past; anders het feit
                 (vraag uit questions.yaml) dat niet klopt of nog onbekend is.

De regels (gelijk aan tooling/inkooptafel/selectie.py):
- Past het SEAL-niveau niet bij de eis (en is het geen wettelijke bodem), dan valt hij weg.
  Een eis met soevereiniteitsdoelen kijkt naar het niveau van die doelen (seal_sov_<k>).
- Klopt een voorwaarde niet, dan valt de eis weg; dat gaat voor een onbekend feit.
- Is een feit onbekend, dan staat de eis open: eerst vragen, niet weglaten.
- Volgt een eis uit een wet (wetten.yaml), dan neemt hij de uitkomst van die wet over (wet_<id>):
  van toepassing = opgenomen, onbekend = open, niet van toepassing = weggelaten, op elk SEAL-niveau.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen, feiten, wetten
from .entities import Inkoop
from .enums import EisStatus, Toepassing


def niveau_past(eis: dict, inkoop, period) -> np.ndarray:
    """Past het SEAL-niveau bij de eis? Een wettelijke bodem past altijd."""
    if eis.get("floor"):
        return np.ones(inkoop.count, dtype=bool)
    niveaus = [int(level.split("-")[1]) for level in eis["levels"]]
    doelen = [f"seal_sov_{s.split('-')[1]}" for s in eis.get("sov") or []] or ["seal_gebruikt"]
    return np.any([np.isin(inkoop(d, period), niveaus) for d in doelen], axis=0)


def voorwaarde(feit: str, gewenst, inkoop, period) -> tuple[np.ndarray, np.ndarray]:
    """(bekend, klopt) voor een voorwaarde uit applies_when."""
    waarde = inkoop(feit, period)
    leden = [feiten.lid(feit, w) for w in (gewenst if isinstance(gewenst, list) else [gewenst])]
    bekend = waarde != feiten.KEUZES[feit].onbekend
    klopt = np.any([waarde == lid for lid in leden], axis=0)
    return bekend, klopt


def beoordeel(eis: dict, inkoop, period) -> tuple[np.ndarray, np.ndarray]:
    past = niveau_past(eis, inkoop, period)
    faalt, onbekend, faal_reden, open_reden = feiten.toets_voorwaarden(eis.get("applies_when"), inkoop, period)
    status = np.select([~past, faalt, onbekend],
                       [EisStatus.weggelaten, EisStatus.weggelaten, EisStatus.open], EisStatus.opgenomen)
    reden = np.select([~past, faalt, onbekend], ["niveau", faal_reden, open_reden], "")
    return status, reden


def _referentie(eis: dict) -> list[str]:
    bron = bronnen.bronnen().get(eis["source"], {"name": eis["source"]})
    tekst = bron["name"] + (f", {eis['article']}" if eis.get("article") else "")
    return [tekst] + ([bron["url"]] if bron.get("url") else [])


def _formules(eis: dict):
    wet = wetten.WET_VAN_EIS.get(eis["id"])
    if wet:
        naam = bronnen.wet_variabele(wet["id"])

        def status_uit_wet(inkoop, period):
            w = inkoop(naam, period)
            return np.select([w == Toepassing.van_toepassing, w == Toepassing.onbekend],
                             [EisStatus.opgenomen, EisStatus.open], EisStatus.weggelaten)

        def reden_uit_wet(inkoop, period):
            return inkoop(naam + "_reden", period)

        return status_uit_wet, reden_uit_wet

    def status(inkoop, period):
        return beoordeel(eis, inkoop, period)[0]

    def reden(inkoop, period):
        return beoordeel(eis, inkoop, period)[1]

    return status, reden


def variabelen(eisen: list[dict]) -> list[type[Variable]]:
    uit = []
    for eis in eisen:
        naam = bronnen.eis_variabele(eis["id"])
        status, reden = _formules(eis)

        gedeeld = {"entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
                   "reference": _referentie(eis), "documentation": eis["text"]}
        uit.append(type(naam, (Variable,), {
            **gedeeld, "value_type": Enum, "possible_values": EisStatus, "default_value": EisStatus.weggelaten,
            "label": f"{eis['id']}: {eis.get('title', eis['text'])}", "formula": status}))
        uit.append(type(naam + "_reden", (Variable,), {
            **gedeeld, "value_type": str,
            "label": f"Reden bij {eis['id']}: 'niveau', of het feit dat niet klopt of onbekend is",
            "formula": reden}))
    return uit


def _waarschuwing(w: dict) -> type[Variable]:
    def formula(inkoop, period):
        geldt = np.all([inkoop(bronnen.eis_variabele(e), period) == EisStatus.opgenomen
                        for e in w["als_opgenomen"]], axis=0)
        for andere in w.get("behalve", []):
            geldt = geldt & ~inkoop(f"waarschuwing_{andere}", period)
        return geldt

    return type(f"waarschuwing_{w['id']}", (Variable,), {
        "value_type": bool, "entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
        "label": "Onderbouw: " + " / ".join(w["tekst"].values()), "formula": formula})


VARIABLES = variabelen(bronnen.eisen()) + [_waarschuwing(w) for w in bronnen.waarschuwingen()]
