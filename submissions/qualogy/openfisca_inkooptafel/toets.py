"""De classificatietoets als OpenFisca-variabelen.

Volgt data/toets.yaml en tooling/inkooptafel/toets.py:

- B en I: de eindscore is de HOOGSTE score van de beantwoorde vragen; nooit optellen of middelen.
- V: beslisregels (Geheim > Vertrouwelijk > Openbaar); "weet ik niet" dat de uitkomst kan
  veranderen geeft "onbekend": uitzoeken, niet gokken.
- Proceskritikaliteit: alleen automatisch waar de toets expliciet is; kern of ondersteunend is
  een oordeel van de proceseigenaar.

De korte toets van de wizard (hoog/laag, en V en het oordeel direct) gaat voor als die is
ingevuld; hoog en laag worden scores via de parameters toets.kort.hoog en toets.kort.laag.
Score 0 betekent: onbekend (niets beantwoord).
"""

from __future__ import annotations

import re

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen
from .entities import Inkoop
from .enums import (
    Antwoord,
    FormeelKritiek,
    HoogLaag,
    Kritikaliteit,
    Oordeel,
    Vertrouwelijkheid,
    VertrouwelijkheidKort,
)

T = bronnen.toets()
B_VRAGEN = T["biv"]["beschikbaarheid"]["questions"]
I_VRAGEN = T["biv"]["integriteit"]["questions"]
V_VRAGEN = T["biv"]["vertrouwelijkheid"]["questions"]
V_REGELS = {r["level"]: r for r in T["biv"]["vertrouwelijkheid"]["decision_rules"]}
INPUTS = T["proceskritikaliteit"]["inputs"]

B_KEUZES: dict[str, dict[str, str]] = {}  # vraag -> {antwoord uit toets.yaml: naam in de lijst}
B_SCORES: dict[str, np.ndarray] = {}  # vraag -> score per lid van de lijst (0 = niet beantwoord)


def _var(name, value_type, label, **extra) -> type[Variable]:
    return type(name, (Variable,), {"value_type": value_type, "entity": Inkoop,
                                    "definition_period": DateUnit.YEAR, "label": label,
                                    "__module__": __name__, **extra})


def _b_vraag(q: dict) -> type[Variable]:
    namen = {keuze: bronnen.naam(keuze) for keuze in q["choices"]}
    lijst = Enum(f"Antwoord{q['id']}", [("niet_beantwoord", "Niet beantwoord")] +
                 [(n, f"{k} (score {q['choices'][k]})") for k, n in namen.items()])
    B_KEUZES[q["id"]] = namen
    B_SCORES[q["id"]] = np.array([0] + list(q["choices"].values()))
    return _var(q["id"], Enum, f"{q['id']} · {q['topic']}: {q['text']}",
                possible_values=lijst, default_value=lijst.niet_beantwoord)


def _scores(inkoop, period, vragen, score_van) -> tuple[np.ndarray, list[np.ndarray]]:
    per_vraag = [score_van(inkoop, period, q) for q in vragen]
    return np.max(np.stack(per_vraag), axis=0), per_vraag


def _bepaald_door(kort, top, per_vraag, vragen) -> np.ndarray:
    uit = []
    for i in range(len(top)):
        if kort[i]:
            uit.append("korte toets")
        elif top[i] == 0:
            uit.append("")
        else:
            uit.append(", ".join(q["id"] for q, s in zip(vragen, per_vraag, strict=True) if s[i] == top[i]))
    return np.array(uit, dtype=object)


def _b_score(inkoop, period, q):
    return B_SCORES[q["id"]][np.asarray(inkoop(q["id"], period)).astype(int)]


def _i_score(inkoop, period, q):
    return np.clip(inkoop(q["id"], period), 0, 5)


class beschikbaarheid_kort(Variable):
    value_type = Enum
    possible_values = HoogLaag
    default_value = HoogLaag.niet_ingevuld
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Korte toets: hoe erg is een dag uitval? (laag = op te vangen, hoog = direct merkbaar)"


class integriteit_kort(Variable):
    value_type = Enum
    possible_values = HoogLaag
    default_value = HoogLaag.niet_ingevuld
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Korte toets: hoe erg zijn fouten in de gegevens? (laag = beperkt, hoog = groot)"


class vertrouwelijkheid_kort(Variable):
    value_type = Enum
    possible_values = VertrouwelijkheidKort
    default_value = VertrouwelijkheidKort.niet_ingevuld
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Korte toets: hoe vertrouwelijk zijn de gegevens?"


def _kort_score(inkoop, period, naam, parameters, full):
    kort = inkoop(naam, period)
    p = parameters(period).toets.kort
    return np.select([kort == HoogLaag.hoog, kort == HoogLaag.laag], [p.hoog, p.laag], full)


class beschikbaarheid(Variable):
    value_type = int
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Beschikbaarheid (B), score 1-5; 0 = onbekend. Hoogste score van B1-B7, of de korte toets"
    reference = "data/toets.yaml: biv.beschikbaarheid"

    def formula(inkoop, period, parameters):
        top, _ = _scores(inkoop, period, B_VRAGEN, _b_score)
        return _kort_score(inkoop, period, "beschikbaarheid_kort", parameters, top)


class beschikbaarheid_bepaald_door(Variable):
    value_type = str
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "De vraag of vragen die de B-score bepaalden"

    def formula(inkoop, period):
        top, per_vraag = _scores(inkoop, period, B_VRAGEN, _b_score)
        kort = inkoop("beschikbaarheid_kort", period) != HoogLaag.niet_ingevuld
        return _bepaald_door(kort, top, per_vraag, B_VRAGEN)


class integriteit(Variable):
    value_type = int
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Integriteit (I), score 1-5; 0 = onbekend. Hoogste score van I1-I7, of de korte toets"
    reference = "data/toets.yaml: biv.integriteit"

    def formula(inkoop, period, parameters):
        top, _ = _scores(inkoop, period, I_VRAGEN, _i_score)
        return _kort_score(inkoop, period, "integriteit_kort", parameters, top)


class integriteit_bepaald_door(Variable):
    value_type = str
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "De vraag of vragen die de I-score bepaalden"

    def formula(inkoop, period):
        top, per_vraag = _scores(inkoop, period, I_VRAGEN, _i_score)
        kort = inkoop("integriteit_kort", period) != HoogLaag.niet_ingevuld
        return _bepaald_door(kort, top, per_vraag, I_VRAGEN)


def _v_volledig(inkoop, period):
    """De V-beslisregels uit toets.yaml. Geeft (niveau, beslissende vragen) per inkoop."""
    antwoord = {q["id"]: inkoop(q["id"], period) for q in V_VRAGEN}
    n = len(next(iter(antwoord.values())))
    ja = {q: a == Antwoord.ja for q, a in antwoord.items()}
    weet_niet = {q: a == Antwoord.weet_ik_niet for q, a in antwoord.items()}
    niveau = np.full(n, "onbekend", dtype=object)
    door = np.full(n, "niet alle vragen beantwoord of openbaarheid niet gecontroleerd (V8)", dtype=object)
    beslist = np.zeros(n, dtype=bool)

    def zet(mask, waarde, vragen_per_inkoop):
        nonlocal beslist
        nieuw = mask & ~beslist
        for i in np.flatnonzero(nieuw):
            niveau[i] = waarde
            door[i] = ", ".join(vragen_per_inkoop(i))
        beslist = beslist | nieuw

    for level in ("geheim", "vertrouwelijk"):
        vragen = V_REGELS[level]["if_any_yes"]
        zet(np.any([ja[q] for q in vragen], axis=0), level, lambda i, v=vragen: sorted(q for q in v if ja[q][i]))
        zet(np.any([weet_niet[q] for q in vragen], axis=0), "onbekend",
            lambda i, v=vragen: sorted(q for q in v if weet_niet[q][i]))
    regel = V_REGELS["openbaar"]
    alle_nee = np.all([antwoord[q] == Antwoord.nee for q in regel["if_all_no"]], axis=0)
    bevestigd = np.all([ja[q] for q in regel["and_yes"]], axis=0)
    zet(alle_nee & bevestigd, "openbaar", lambda i: list(regel["and_yes"]))
    return niveau, door


class vertrouwelijkheid(Variable):
    value_type = Enum
    possible_values = Vertrouwelijkheid
    default_value = Vertrouwelijkheid.onbekend
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Vertrouwelijkheid (V): openbaar, vertrouwelijk, geheim of onbekend"
    reference = "data/toets.yaml: biv.vertrouwelijkheid.decision_rules"

    def formula(inkoop, period):
        kort = inkoop("vertrouwelijkheid_kort", period)
        niveau, _ = _v_volledig(inkoop, period)
        volledig = np.array([Vertrouwelijkheid[v] for v in niveau], dtype=object)
        return np.select(
            [kort == VertrouwelijkheidKort.openbaar, kort == VertrouwelijkheidKort.vertrouwelijk,
             kort == VertrouwelijkheidKort.geheim],
            [Vertrouwelijkheid.openbaar, Vertrouwelijkheid.vertrouwelijk, Vertrouwelijkheid.geheim],
            volledig)


class vertrouwelijkheid_bepaald_door(Variable):
    value_type = str
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "De vraag of vragen die het V-niveau bepaalden"

    def formula(inkoop, period):
        kort = inkoop("vertrouwelijkheid_kort", period) != VertrouwelijkheidKort.niet_ingevuld
        _, door = _v_volledig(inkoop, period)
        return np.where(kort, "korte toets", door)


def _keuze_enum(naam: str, keuzes: list[str]) -> type[Enum]:
    return Enum(naam, [("niet_beantwoord", "Niet beantwoord")] +
                [(bronnen.naam(k), k) for k in keuzes if k != "onbekend"] + [("onbekend", "Onbekend")])


Gevolg72u = _keuze_enum("Gevolg72u", INPUTS["gevolg_72u"])
Noodoplossing = _keuze_enum("Noodoplossing", INPUTS["noodoplossing"])


class formeel_kritiek(Variable):
    value_type = Enum
    possible_values = FormeelKritiek
    default_value = FormeelKritiek.niet_beantwoord
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Is het proces formeel als kritiek aangewezen?"


class gevolg_72u(Variable):
    value_type = Enum
    possible_values = Gevolg72u
    default_value = Gevolg72u.niet_beantwoord
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Gevolg bij 72 uur uitval"


class noodoplossing(Variable):
    value_type = Enum
    possible_values = Noodoplossing
    default_value = Noodoplossing.niet_beantwoord
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Is er een betrouwbare noodoplossing?"


class oordeel_proceseigenaar(Variable):
    value_type = Enum
    possible_values = Oordeel
    default_value = Oordeel.niet_ingevuld
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Oordeel van de proceseigenaar (ook de korte toetsvraag: hoe belangrijk is het proces?)"


def _kritikaliteit(inkoop, period):
    oordeel = inkoop("oordeel_proceseigenaar", period)
    formeel = inkoop("formeel_kritiek", period) == FormeelKritiek.ja
    gevolg = inkoop("gevolg_72u", period)
    nood = inkoop("noodoplossing", period)
    ernstig = (gevolg == Gevolg72u.ernstig) | (gevolg == Gevolg72u.zeer_ernstig)
    gevolg_onbekend = (gevolg == Gevolg72u.onbekend) | (gevolg == Gevolg72u.niet_beantwoord)
    nood_onbekend = (nood == Noodoplossing.onbekend) | (nood == Noodoplossing.niet_beantwoord)
    heeft_oordeel = oordeel != Oordeel.niet_ingevuld
    voorwaarden = [heeft_oordeel, formeel, ernstig & (nood == Noodoplossing.nee), gevolg_onbekend | nood_onbekend]
    van_oordeel = np.array([Kritikaliteit.__members__.get(o.name, Kritikaliteit.onbekend)
                            for o in oordeel.decode()], dtype=object)
    niveau = np.select(voorwaarden, [van_oordeel, Kritikaliteit.kritiek, Kritikaliteit.kritiek,
                                     Kritikaliteit.onbekend], Kritikaliteit.beoordeling_nodig)
    reden = np.select(voorwaarden, ["oordeel proceseigenaar", "formeel als kritiek aangewezen",
                                    "ernstig gevolg bij 72 uur uitval en geen noodoplossing",
                                    "gevolg of noodoplossing onbekend: laten uitzoeken"],
                      "kern of ondersteunend: oordeel van de proceseigenaar nodig")
    return niveau, reden


class proceskritikaliteit(Variable):
    value_type = Enum
    possible_values = Kritikaliteit
    default_value = Kritikaliteit.onbekend
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Proceskritikaliteit: kritiek, kern, ondersteunend, onbekend, of oordeel nodig"
    reference = "data/toets.yaml: proceskritikaliteit"

    def formula(inkoop, period):
        return _kritikaliteit(inkoop, period)[0]


class proceskritikaliteit_reden(Variable):
    value_type = str
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Waarom de proceskritikaliteit deze waarde heeft"

    def formula(inkoop, period):
        return _kritikaliteit(inkoop, period)[1]


VARIABLES = (
    [_b_vraag(q) for q in B_VRAGEN]
    + [_var(q["id"], int, f"{q['id']} · {q['topic']}: {q['text']} (score 1-5; 0 = niet beantwoord)",
            default_value=0) for q in I_VRAGEN]
    + [_var(q["id"], Enum, f"{q['id']} · {q['topic']}: {q['text']}", possible_values=Antwoord,
            default_value=Antwoord.niet_beantwoord) for q in V_VRAGEN]
    + [beschikbaarheid_kort, integriteit_kort, vertrouwelijkheid_kort, beschikbaarheid,
       beschikbaarheid_bepaald_door, integriteit, integriteit_bepaald_door, vertrouwelijkheid,
       vertrouwelijkheid_bepaald_door, formeel_kritiek, gevolg_72u, noodoplossing, oordeel_proceseigenaar,
       proceskritikaliteit, proceskritikaliteit_reden]
)
assert all(re.fullmatch(r"[BIV]\d+", q["id"]) for q in B_VRAGEN + I_VRAGEN + V_VRAGEN)
