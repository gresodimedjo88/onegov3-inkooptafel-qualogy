"""Conflicten (stap 2c): per regel uit conflicten.yaml twee variabelen, plus of er iets blokkeert.

conflict_<id>:        geraakt | mogelijk | niet
conflict_<id>_reden:  "" als geraakt; anders de voorwaarde die niet klopt (niet) of nog open is (mogelijk):
                      een vraag-key, "eis:<id>", "seal:<n>" of "een_van:<a>|<b>".
conflict_blokkeert:   een blokkerend conflict is geraakt: de inkoop kan zo niet door.

De engine meldt alleen. Hij lost een conflict niet op en verandert geen eis: een mens past de invoer
aan of legt een besluit vast (in de wizard), en dat besluit komt in het beslisspoor.

Een regel met een eis die niet in de geladen bibliotheek staat, doet niet mee (actief()). Zo gaan
regels voor een extra bibliotheek vanzelf aan zodra die bibliotheek geladen is.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen, eisen
from .entities import Inkoop
from .enums import ConflictStatus, EisStatus


def _eis_ids(voorwaarden: list[dict]) -> set[str]:
    uit = set()
    for v in voorwaarden:
        if "eis" in v:
            uit.add(v["eis"])
        uit |= _eis_ids(v.get("een_van", []))
    return uit


def vragen_in(voorwaarden: list[dict]) -> list[str]:
    """De vragen (questions.yaml) waar de voorwaarden van afhangen, in volgorde."""
    uit = []
    for v in voorwaarden:
        for k in ([v["vraag"]] if "vraag" in v else vragen_in(v.get("een_van", []))):
            if k not in uit:
                uit.append(k)
    return uit


def eisen_in(regel: dict) -> list[str]:
    return sorted(_eis_ids(regel["als"]))


def actief(regel: dict, bibliotheek: list[dict]) -> bool:
    """Doet de regel mee? Alleen als elke eis waar hij naar verwijst in de bibliotheek staat."""
    return _eis_ids(regel["als"]) <= {e["id"] for e in bibliotheek}


def actieve(bibliotheek: list[dict]) -> list[dict]:
    return [r for r in bronnen.conflicten() if actief(r, bibliotheek)]


def label(v: dict) -> str:
    if "vraag" in v:
        return v["vraag"]
    if "eis" in v:
        return f"eis:{v['eis']}"
    if "seal" in v:
        return f"seal:{v['seal']}"
    return "een_van:" + "|".join(label(x) for x in v["een_van"])


def voorwaarde(v: dict, inkoop, period) -> tuple[np.ndarray, np.ndarray]:
    """(bekend, klopt) voor één voorwaarde. Onbekend is een eigen waarde: niet gokken."""
    n = inkoop.count
    if "vraag" in v:
        return eisen.voorwaarde(v["vraag"], v["is"], inkoop, period)
    if "eis" in v:
        status = inkoop(bronnen.eis_variabele(v["eis"]), period)
        return status != EisStatus.open, status == EisStatus.opgenomen
    if "seal" in v:
        return np.ones(n, dtype=bool), inkoop("seal_gebruikt", period) >= int(v["seal"])
    delen = [voorwaarde(x, inkoop, period) for x in v["een_van"]]
    waar = np.any([b & k for b, k in delen], axis=0)
    onwaar = np.all([b & ~k for b, k in delen], axis=0)
    return waar | onwaar, waar


def beoordeel(regel: dict, inkoop, period) -> tuple[np.ndarray, np.ndarray]:
    """Een voorwaarde die niet klopt gaat voor een open voorwaarde, net als bij de eisen."""
    n = inkoop.count
    faalt = np.zeros(n, dtype=bool)
    open_ = np.zeros(n, dtype=bool)
    faal_reden = np.full(n, "", dtype=object)
    open_reden = np.full(n, "", dtype=object)
    for v in regel["als"]:
        bekend, klopt = voorwaarde(v, inkoop, period)
        faal = bekend & ~klopt
        faal_reden = np.where(faal & ~faalt, label(v), faal_reden)
        open_reden = np.where(~bekend & ~open_, label(v), open_reden)
        faalt |= faal
        open_ |= ~bekend
    status = np.select([faalt, open_], [ConflictStatus.niet, ConflictStatus.mogelijk], ConflictStatus.geraakt)
    reden = np.select([faalt, open_], [faal_reden, open_reden], "")
    return status, reden


def _referentie(regel: dict) -> list[str]:
    namen = [bronnen.bronnen().get(b, {"name": b})["name"] for b in regel["bronnen"]]
    return [f"{' / '.join(namen)}: {regel['artikel']}"]


def _formules(regel: dict):
    # OpenFisca kijkt naar het aantal argumenten van een formule: geen extra (standaard)argumenten.
    def status(inkoop, period):
        return beoordeel(regel, inkoop, period)[0]

    def reden(inkoop, period):
        return beoordeel(regel, inkoop, period)[1]

    return status, reden


def variabelen(regels: list[dict]) -> list[type[Variable]]:
    uit = []
    for regel in regels:
        naam = bronnen.conflict_variabele(regel["id"])
        gedeeld = {"entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
                   "reference": _referentie(regel), "documentation": regel["melding"]}
        status, reden = _formules(regel)

        uit.append(type(naam, (Variable,), {
            **gedeeld, "value_type": Enum, "possible_values": ConflictStatus, "default_value": ConflictStatus.niet,
            "label": f"{regel['id']} ({regel['type']}): {regel['titel']}", "formula": status}))
        uit.append(type(naam + "_reden", (Variable,), {
            **gedeeld, "value_type": str,
            "label": f"Reden bij {regel['id']}: de voorwaarde die niet klopt of nog open is", "formula": reden}))
    return uit


def _blokkeert(regels: list[dict]) -> type[Variable]:
    blokkerend = [r for r in regels if r["type"] == "blokkerend"]

    def formula(inkoop, period):
        geraakt = np.zeros(inkoop.count, dtype=bool)
        for r in blokkerend:
            geraakt |= inkoop(bronnen.conflict_variabele(r["id"]), period) == ConflictStatus.geraakt
        return geraakt

    return type("conflict_blokkeert", (Variable,), {
        "value_type": bool, "entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
        "label": "Een blokkerend conflict is geraakt: alleen de behoefte aanpassen of de inkoop stoppen",
        "documentation": "Blokkerende regels: " + ", ".join(r["id"] for r in blokkerend), "formula": formula})


def alle_variabelen(bibliotheek: list[dict]) -> list[type[Variable]]:
    regels = actieve(bibliotheek)
    return variabelen(regels) + [_blokkeert(regels)]


VARIABLES = alle_variabelen(bronnen.eisen())
