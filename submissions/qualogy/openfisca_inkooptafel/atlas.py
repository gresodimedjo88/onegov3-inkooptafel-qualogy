"""Stap 1a: ATLAS (SVB v0.7), de leidende route naar een SEAL-voorstel (atlas.yaml). Vervangt de classificatietoets.

- De inkoper zet zes stelknoppen (stand 1-4) en beantwoordt de kroonjuweelvraag. Per knop doet stap 0 een voorstel;
  een stand die de inkoper zet, gaat altijd voor (atlas_sk<k> = de keuze, anders het voorstel).
- Profiel: kroonjuweel = C; anders, als alle knoppen een stand hebben: hoogste stand 4 = C, 3 = B, kritikaliteit
  (sk4) op 2 of hoger = B, anders A. seal_route_atlas = het niveau bij het profiel (parameters), met de ondergrens.
- Voor de regels per SOV en de eisen leidt dit model uit de knoppen af wat eerst uit de toets kwam
  (aanname van het team): B uit sk2, I uit sk1 (stand 1-4 = score 2-5), V uit sk1 en persoonsgegevens,
  proceskritikaliteit uit sk4 en de kroonjuweelvraag. De variabelen houden hun naam, zodat rules.yaml,
  de referentie-engine en de cases (die B, I, V en proceskritikaliteit direct zetten) blijven gelden.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.indexed_enums import Enum
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from . import bronnen
from .entities import Inkoop
from .enums import JaNee, Kritikaliteit, Vertrouwelijkheid

KNOPPEN = [k["id"] for k in bronnen.atlas()["knoppen"]]  # sk1 .. sk6
# Feiten uit stap 0 die een voorstel voor een stelknop geven (doen ertoe zolang er geen niveau is vastgelegd).
ATLAS_VRAGEN = ["persoonsgegevens", "zeer_gevoelig", "kritiek_proces", "kritieke_entiteit", "hoge_burgerimpact",
                "burgerportaal", "wettelijke_taak", "leverancier_beheert_dienst", "cloud", "archiefbescheiden"]


def _var(naam: str, value_type, label: str, formula=None, **extra) -> type[Variable]:
    attrs = {"value_type": value_type, "entity": Inkoop, "definition_period": DateUnit.YEAR, "label": label,
             "__module__": __name__, **extra}
    if formula:
        attrs["formula"] = formula
    return type(naam, (Variable,), attrs)


def _jn(inkoop, period, feit):
    w = inkoop(feit, period)
    return w == JaNee.ja, w == JaNee.nee


def _impact(inkoop, period):
    """Antwoord op 2.4 (weinig, merkbaar, ernstig of onbekend)."""
    return inkoop("burgerimpact", period).decode_to_str()


# --- Het voorstel per stelknop uit stap 0 (atlas.yaml: voorstel) -------------

def _sk1(inkoop, period):
    zeer, _ = _jn(inkoop, period, "zeer_gevoelig")
    pg_ja, pg_nee = _jn(inkoop, period, "persoonsgegevens")
    return np.select([zeer, pg_ja, pg_nee], [3, 2, 1], 0)


def _vitaal(inkoop, period):
    return _jn(inkoop, period, "kritiek_proces")[0] | _jn(inkoop, period, "kritieke_entiteit")[0]


def _sk2(inkoop, period):
    imp = _impact(inkoop, period)
    return np.select([_vitaal(inkoop, period), imp == "ernstig", imp == "merkbaar", imp == "weinig"], [4, 3, 2, 1], 0)


def _sk3(inkoop, period):
    imp = _impact(inkoop, period)
    portaal, geen_portaal = _jn(inkoop, period, "burgerportaal")
    return np.select([portaal & (imp == "ernstig"), imp == "ernstig", portaal | (imp == "merkbaar"),
                      geen_portaal | (imp == "weinig")], [4, 3, 2, 1], 0)


def _sk4(inkoop, period):
    taak, geen_taak = _jn(inkoop, period, "wettelijke_taak")
    ernstig = _impact(inkoop, period) == "ernstig"
    return np.select([_vitaal(inkoop, period), taak & ernstig, taak, geen_taak], [4, 3, 2, 1], 0)


def _sk5(inkoop, period):
    lev, wij = _jn(inkoop, period, "leverancier_beheert_dienst")
    cloud, _ = _jn(inkoop, period, "cloud")
    return np.select([lev & cloud, lev, wij], [3, 2, 1], 0)


def _sk6(inkoop, period):
    cloud, geen_cloud = _jn(inkoop, period, "cloud")
    zwaar = _jn(inkoop, period, "archiefbescheiden")[0] | _jn(inkoop, period, "persoonsgegevens")[0]
    return np.select([cloud & zwaar, cloud, geen_cloud], [3, 2, 1], 0)


VOORSTEL = {"sk1": _sk1, "sk2": _sk2, "sk3": _sk3, "sk4": _sk4, "sk5": _sk5, "sk6": _sk6}


def _gebruikt(knop: str):
    def formula(inkoop, period):
        keuze = inkoop(f"atlas_{knop}_keuze", period)
        return np.where((keuze >= 1) & (keuze <= 4), keuze, inkoop(f"atlas_{knop}_voorstel", period))
    return formula


# --- Profiel en SEAL-voorstel -------------------------------------------------

def _standen(inkoop, period):
    return np.array([inkoop(f"atlas_{k}", period) for k in KNOPPEN])


def _profiel(inkoop, period):
    st = _standen(inkoop, period)
    kj = inkoop("atlas_kroonjuweel", period) == JaNee.ja
    compleet = np.all(st > 0, axis=0)
    hoogste = st.max(axis=0)
    sk4 = inkoop("atlas_sk4", period)
    return np.select([kj, ~compleet, hoogste >= 4, hoogste >= 3, sk4 >= 2], ["C", "", "C", "B", "B"], "A")


def _profiel_reden(inkoop, period):
    st = _standen(inkoop, period)
    kj = inkoop("atlas_kroonjuweel", period) == JaNee.ja
    titels = {k["id"]: k["titel"].lower() for k in bronnen.atlas()["knoppen"]}
    hoogste = st.max(axis=0)
    op_hoogste = np.array([", ".join(titels[k] for k, s in zip(KNOPPEN, kolom) if s == m) for kolom, m in zip(st.T, hoogste)],
                          dtype=object)
    return np.select(
        [kj, np.any(st == 0, axis=0), hoogste >= 3, inkoop("atlas_sk4", period) >= 2],
        ["Kroonjuweel of vertrouwensvoorziening: direct profiel C.", "Nog niet alle stelknoppen gezet.",
         "Stand " + hoogste.astype(str).astype(object) + " op " + op_hoogste + ".",
         "Kritikaliteit op stand 2: profiel A is niet meer vanzelfsprekend."],
        "Alle stelknoppen op 1 of 2 en kritikaliteit laag.")


def _route_atlas(inkoop, period, parameters):
    profiel = inkoop("atlas_profiel", period)
    p = parameters(period)
    n = np.select([profiel == "A", profiel == "B", profiel == "C"],
                  [p.atlas.profiel_seal.a, p.atlas.profiel_seal.b, p.atlas.profiel_seal.c], 0).astype(int)
    return np.where(n > 0, np.maximum(n, int(p.seal_routes.ondergrens)), 0)


# --- Afgeleid voor de regels per SOV en de eisen (eerst uit de toets) ---------

def _score(knop: str):
    def formula(inkoop, period):
        s = inkoop(f"atlas_{knop}", period)
        return np.where(s > 0, s + 1, 0)  # stand 1-4 = score 2-5; hoog (4) bij stand 3 of 4
    return formula


def _vertrouwelijkheid(inkoop, period):
    s = inkoop("atlas_sk1", period)
    _, pg_nee = _jn(inkoop, period, "persoonsgegevens")
    return np.select([s >= 3, s == 2, (s == 1) & pg_nee, s == 1],
                     [Vertrouwelijkheid.geheim, Vertrouwelijkheid.vertrouwelijk, Vertrouwelijkheid.openbaar,
                      Vertrouwelijkheid.vertrouwelijk], Vertrouwelijkheid.onbekend)


def _proceskritikaliteit(inkoop, period):
    s = inkoop("atlas_sk4", period)
    kj = inkoop("atlas_kroonjuweel", period) == JaNee.ja
    return np.select([kj | (s == 4), s == 3, s >= 1], [Kritikaliteit.kritiek, Kritikaliteit.kern, Kritikaliteit.ondersteunend],
                     Kritikaliteit.onbekend)


def _pk_reden(inkoop, period):
    s = inkoop("atlas_sk4", period)
    kj = inkoop("atlas_kroonjuweel", period) == JaNee.ja
    return np.select([kj, s > 0], ["ATLAS: kroonjuweel of vertrouwensvoorziening",
                                   "ATLAS: kritikaliteit op stand " + s.astype(str).astype(object)], "ATLAS: kritikaliteit nog niet gezet")


def _door(knop: str):
    titel = next(k["titel"] for k in bronnen.atlas()["knoppen"] if k["id"] == knop).lower()

    def formula(inkoop, period):
        s = inkoop(f"atlas_{knop}", period)
        return np.where(s > 0, "ATLAS: " + titel + " op stand " + s.astype(str).astype(object), "")
    return formula


VARIABLES = (
    [_var("atlas_kroonjuweel", Enum, "ATLAS: kroonjuweel of vertrouwensvoorziening? (ja = direct profiel C)",
          possible_values=JaNee, default_value=JaNee.onbekend)]
    + [v for k in KNOPPEN for v in (
        _var(f"atlas_{k}_keuze", int, f"ATLAS {k}: de stand die de inkoper zet (1-4; 0 = neem het voorstel)", default_value=0),
        _var(f"atlas_{k}_voorstel", int, f"ATLAS {k}: voorstel uit stap 0 (1-4; 0 = geen voorstel)", VOORSTEL[k]),
        _var(f"atlas_{k}", int, f"ATLAS {k}: de stand waarmee gerekend wordt (keuze, anders voorstel; 0 = niet gezet)",
             _gebruikt(k)))]
    + [_var("atlas_profiel", str, "ATLAS-profiel: A, B of C ('' = nog niet alle stelknoppen gezet)", _profiel),
       _var("atlas_profiel_reden", str, "Waarom ATLAS dit profiel geeft", _profiel_reden),
       _var("seal_route_atlas", int, "SEAL-voorstel van ATLAS (profiel A/B/C), met de ondergrens; 0 = niet te bepalen", _route_atlas),
       _var("beschikbaarheid", int, "Beschikbaarheid (B), score 2-5 uit ATLAS sk2 (continuïteitsimpact); 0 = onbekend", _score("sk2"),
            reference="atlas.yaml"),
       _var("beschikbaarheid_bepaald_door", str, "Waar de B-score vandaan komt", _door("sk2")),
       _var("integriteit", int, "Integriteit (I), score 2-5 uit ATLAS sk1 (gegevensgevoeligheid); 0 = onbekend", _score("sk1"),
            reference="atlas.yaml"),
       _var("integriteit_bepaald_door", str, "Waar de I-score vandaan komt", _door("sk1")),
       _var("vertrouwelijkheid", Enum, "Vertrouwelijkheid (V) uit ATLAS sk1 en de vraag over persoonsgegevens", _vertrouwelijkheid,
            possible_values=Vertrouwelijkheid, default_value=Vertrouwelijkheid.onbekend, reference="atlas.yaml"),
       _var("vertrouwelijkheid_bepaald_door", str, "Waar het V-niveau vandaan komt", _door("sk1")),
       _var("proceskritikaliteit", Enum, "Proceskritikaliteit uit ATLAS sk4 (kritikaliteit) en de kroonjuweelvraag",
            _proceskritikaliteit, possible_values=Kritikaliteit, default_value=Kritikaliteit.onbekend, reference="atlas.yaml"),
       _var("proceskritikaliteit_reden", str, "Waarom de proceskritikaliteit deze waarde heeft", _pk_reden)]
)
