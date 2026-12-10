"""Vaste antwoordlijsten. "onbekend" en "niet_ingevuld" zijn expliciet: de tool gokt niet."""

from openfisca_core.indexed_enums import Enum


class JaNee(Enum):
    onbekend = "Weet ik niet"
    ja = "Ja"
    nee = "Nee"


class Antwoord(Enum):
    """Antwoord op een vertrouwelijkheidsvraag (V1-V8)."""

    niet_beantwoord = "Niet beantwoord"
    ja = "Ja"
    nee = "Nee"
    weet_ik_niet = "Weet ik niet"


class HoogLaag(Enum):
    """Korte toets voor beschikbaarheid en integriteit."""

    niet_ingevuld = "Niet ingevuld"
    laag = "Laag"
    hoog = "Hoog"


class Kritikaliteit(Enum):
    onbekend = "Onbekend"
    kritiek = "Kritiek"
    kern = "Kern"
    ondersteunend = "Ondersteunend"
    beoordeling_nodig = "Oordeel van de proceseigenaar nodig"


class Oordeel(Enum):
    """Oordeel van de proceseigenaar; ook de korte toetsvraag 'Hoe belangrijk is het proces?'."""

    niet_ingevuld = "Niet ingevuld"
    kritiek = "Kritiek"
    kern = "Kern"
    ondersteunend = "Ondersteunend"
    onbekend = "Onbekend"


class Vertrouwelijkheid(Enum):
    onbekend = "Onbekend"
    openbaar = "Openbaar"
    vertrouwelijk = "Vertrouwelijk"
    geheim = "Geheim"


class VertrouwelijkheidKort(Enum):
    niet_ingevuld = "Niet ingevuld"
    openbaar = "Openbaar"
    vertrouwelijk = "Vertrouwelijk"
    geheim = "Geheim"


class FormeelKritiek(Enum):
    niet_beantwoord = "Niet beantwoord"
    ja = "Ja"
    nee = "Nee"


class Toepassing(Enum):
    """Of een wettelijke verplichting geldt voor deze inkoop."""

    niet_van_toepassing = "Niet van toepassing"
    van_toepassing = "Van toepassing"
    onbekend = "Hangt af van een open vraag"


class EisStatus(Enum):
    opgenomen = "In je bestek"
    open = "Te doen: hangt af van een open vraag"
    weggelaten = "Niet nodig"


class ConflictStatus(Enum):
    """Of een conflictregel (conflicten.yaml) geraakt wordt. De engine meldt, een mens besluit."""

    niet = "Geen conflict"
    mogelijk = "Mogelijk: hangt af van een open vraag"
    geraakt = "Conflict"


class DaccKritikaliteit(Enum):
    """De kritikaliteit op de DACC-matrix (eigen versie). onbekend = neem het voorstel uit stap 0."""

    onbekend = "Neem het voorstel"
    k1 = "K1 Laag"
    k2 = "K2 Midden"
    k3 = "K3 Hoog"
    k4 = "K4 Zeer hoog"


class DaccData(Enum):
    """De dataclassificatie op de DACC-matrix (eigen versie). onbekend = neem het voorstel uit stap 0."""

    onbekend = "Neem het voorstel"
    d1 = "D1 Openbaar"
    d2 = "D2 Intern"
    d3 = "D3 Vertrouwelijk"
    d4 = "D4 Zeer gevoelig"
