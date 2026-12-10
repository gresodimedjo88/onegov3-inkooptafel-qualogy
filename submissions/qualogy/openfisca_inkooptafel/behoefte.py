"""Stap 0, de behoeftestelling (behoefte.yaml): de vragen zoals de wizard ze stelt, en hoe ze de feiten zetten.

- Een vraag met `zet` wordt een eigen invoervariabele; OpenFisca leidt de feiten eruit af (formule()).
- Een vervolgvraag met `als` en `anders` (bijvoorbeeld 2.7b na 2.7): het feit krijgt de waarde `anders` zolang
  de hoofdvraag een ander antwoord heeft. Een ingevuld antwoord gaat altijd voor.
- Vraag 6.2: contractwaarde en looptijd. Daaruit volgen langlopend, raming_boven_fsr en boven_europese_drempel,
  met de drempels als parameters.
Per vraag die geen feit is, zegt vraag_<key>_relevant of hij er nog toe doet: als een van zijn feiten ertoe doet.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen
from .entities import Inkoop
from .enums import JaNee

FEITEN = {q["key"] for q in bronnen.vragen()}
VRAGEN = bronnen.behoefte()["vragen"]
LIJSTEN: dict[str, type[Enum]] = {}  # eigen vraag -> antwoordlijst

# Feit -> (vraag, {waarde van het feit: [antwoorden]}) voor de afgeleide feiten.
ZET = {feit: (q["key"], mapping) for q in VRAGEN for feit, mapping in (q.get("zet") or {}).items()}
# Feit -> (hoofdvraag, antwoord, waarde zolang de hoofdvraag iets anders is).
ANDERS = {q["key"]: (*next(iter(q["als"].items())), q["anders"]) for q in VRAGEN if "anders" in q}
# Feiten uit vraag 6.2 (contractwaarde en looptijd).
BEDRAG = ("langlopend", "raming_boven_fsr")


def _antwoorden(inkoop, period, vraag: str):
    return inkoop(vraag, period).decode_to_str()


def formule(feit: str, lijst: type[Enum]):
    """De formule voor een feit dat uit de behoeftestelling volgt, of None als het feit gewoon gevraagd wordt."""
    if feit in ZET:
        vraag, mapping = ZET[feit]

        def uit_vraag(inkoop, period):
            a = _antwoorden(inkoop, period, vraag)
            keuzes = [(np.isin(a, [bronnen.naam(x) for x in antwoorden]), lijst[bronnen.naam(w)])
                      for w, antwoorden in mapping.items()]
            return np.select([k for k, _ in keuzes], [w for _, w in keuzes], lijst.onbekend)
        return uit_vraag
    if feit in ANDERS:
        hoofd, antwoord, anders = ANDERS[feit]

        def vervolg(inkoop, period):
            a = _antwoorden(inkoop, period, hoofd)
            return np.where((a != "onbekend") & (a != bronnen.naam(antwoord)), lijst[bronnen.naam(anders)], lijst.onbekend)
        return vervolg
    if feit == "langlopend":
        def langlopend(inkoop, period, parameters):
            jaren = inkoop("looptijd_jaren", period)
            grens = parameters(period).drempels.langlopend_jaren
            return np.select([jaren < 0, jaren > grens], [lijst.onbekend, lijst.ja], lijst.nee)
        return langlopend
    if feit == "raming_boven_fsr":
        def boven_fsr(inkoop, period, parameters):
            waarde = inkoop("contractwaarde", period)
            return np.select([waarde < 0, waarde >= parameters(period).drempels.fsr], [lijst.onbekend, lijst.ja], lijst.nee)
        return boven_fsr
    return None


def _keuzevraag(q: dict) -> type[Variable]:
    lijst = Enum("".join(p.title() for p in q["key"].split("_")),
                 [("onbekend", "Nog niet gekozen")] + [(bronnen.naam(o["value"]), o["label"]) for o in q["options"]])
    LIJSTEN[q["key"]] = lijst
    return type(q["key"], (Variable,), {
        "value_type": Enum, "possible_values": lijst, "default_value": lijst.onbekend, "entity": Inkoop,
        "definition_period": DateUnit.YEAR, "label": q["nr"] + " " + q["label"],
        "documentation": "Zet: " + ", ".join(q["zet"]), "__module__": __name__})


class contractwaarde(Variable):
    value_type = float
    default_value = -1
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "6.2 Totale contractwaarde in euro, inclusief opties en verlengingen (-1 = onbekend)"


class looptijd_jaren(Variable):
    value_type = float
    default_value = -1
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "6.2 Looptijd in jaren, inclusief opties en verlengingen (-1 = onbekend)"


class boven_europese_drempel(Variable):
    value_type = Enum
    possible_values = JaNee
    default_value = JaNee.onbekend
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "De contractwaarde ligt op of boven de Europese drempel (centraal voor het Rijk, anders decentraal)"
    reference = "parameters/drempels"

    def formula(inkoop, period, parameters):
        waarde = inkoop("contractwaarde", period)
        org = inkoop("organisatie", period).decode_to_str()
        p = parameters(period).drempels
        drempel = np.where(org == "rijk", p.europees_centraal, p.europees_decentraal)
        return np.select([(waarde < 0) | (org == "onbekend"), waarde >= drempel], [JaNee.onbekend, JaNee.ja], JaNee.nee)


def feiten_van(q: dict) -> list[str]:
    """De feiten die een vraag zet."""
    if q.get("type") == "bedrag":
        return list(BEDRAG)
    if q["key"] in FEITEN:
        return [q["key"]]
    return list(q.get("zet") or {})


def _relevant(q: dict) -> type[Variable]:
    feiten = feiten_van(q)

    def formula(inkoop, period):
        return np.any([inkoop(f"vraag_{f}_relevant", period) for f in feiten], axis=0)

    return type(f"vraag_{q['key']}_relevant", (Variable,), {
        "value_type": bool, "entity": Inkoop, "definition_period": DateUnit.YEAR, "__module__": __name__,
        "label": f"Doet vraag {q['nr']} er nog toe? Ja als een van de feiten die hij zet ertoe doet: {', '.join(feiten)}",
        "formula": formula})


def _check():
    for feit in list(ZET) + list(ANDERS) + list(BEDRAG):
        if feit not in FEITEN:
            raise ValueError(f"behoefte.yaml zet '{feit}', maar dat feit staat niet in questions.yaml")


_check()
VARIABLES = ([_keuzevraag(q) for q in VRAGEN if q.get("zet")] + [contractwaarde, looptijd_jaren, boven_europese_drempel]
             + [_relevant(q) for q in VRAGEN if q.get("type") in (None, "bedrag") and q["key"] not in FEITEN])
