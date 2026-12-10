"""Van de uitkomst van ATLAS (B, I, V en proceskritikaliteit, atlas.py) naar een SEAL-niveau per soevereiniteitsdoel (EU Cloud Sovereignty Framework).

Elke regel is een variabele (waar of niet waar). Welke doelen een regel raakt, staat hieronder;
het niveau dat hij zet, en de drempel voor "hoog", staan in de parameters
(parameters/soevereiniteit/ en parameters/toets/hoog_vanaf.yaml).

Combineren: per doel wint het hoogste niveau van de regels die gelden. Geldt er geen regel voor
een doel, dan volgt het doel het algemene SEAL-niveau. Dat is de standaard (seal_sov_<k>_standaard);
de inkoper kan per doel een ander minimum vastleggen (seal_min_sov_<k>, met motivering in de wizard),
en dan geldt dat (seal_sov_<k>). SEAL-0 betekent: geen minimum, dus geen knock-out en geen SEAL-eisen voor dat doel. Een V van "onbekend" zet bewust niets:
eerst uitzoeken, niet gokken.

Dit zijn aannames van het team; rules.yaml bevat dezelfde regels voor de referentie-engine en
de tests bewaken dat beide hetzelfde uitkomen.
"""

from __future__ import annotations

import numpy as np
from openfisca_core.periods import DateUnit
from openfisca_core.variables import Variable

from .entities import Inkoop
from .enums import Kritikaliteit, Vertrouwelijkheid

DOELEN = {
    1: "Strategisch", 2: "Juridisch en jurisdictie", 3: "Data en AI", 4: "Operationeel",
    5: "Toeleveringsketen", 6: "Technologie", 7: "Beveiliging en naleving", 8: "Milieu",
}


class regel_v_geheim(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Geheime gegevens blijven onder afdwingbaar EU-recht, met hooguit marginale invloed van buiten de EU."
    reference = "rules.yaml: V-GEHEIM"

    def formula(inkoop, period):
        return inkoop("vertrouwelijkheid", period) == Vertrouwelijkheid.geheim


class regel_v_vertrouwelijk(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Vertrouwelijke gegevens, ook persoonsgegevens, vragen om EU-recht dat geldt en afdwingbaar is."
    reference = "rules.yaml: V-VERTROUWELIJK"

    def formula(inkoop, period):
        return inkoop("vertrouwelijkheid", period) == Vertrouwelijkheid.vertrouwelijk


class regel_v_openbaar(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "De gegevens zijn openbaar, dus datasoevereiniteit kan op het laagste niveau."
    reference = "rules.yaml: V-OPENBAAR"

    def formula(inkoop, period):
        return inkoop("vertrouwelijkheid", period) == Vertrouwelijkheid.openbaar


class regel_kern_leverancier(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Een kern- of kritiek proces dat van een leverancier afhangt, vraagt om een werkbare exit en overdracht."
    reference = "rules.yaml: KERN-LEVERANCIER"

    def formula(inkoop, period):
        krit = inkoop("proceskritikaliteit", period)
        kern = (krit == Kritikaliteit.kern) | (krit == Kritikaliteit.kritiek)
        return kern & inkoop("leveranciersafhankelijk", period)


class regel_b_hoog_leverancier(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Uitval is binnen een dag merkbaar en een leverancier beheert de dienst: beheer onder EU-controle."
    reference = "rules.yaml: B-HOOG-LEVERANCIER"

    def formula(inkoop, period, parameters):
        hoog = inkoop("beschikbaarheid", period) >= parameters(period).toets.hoog_vanaf
        return hoog & inkoop("leveranciersafhankelijk", period)


class regel_i_hoog(Variable):
    value_type = bool
    entity = Inkoop
    definition_period = DateUnit.YEAR
    label = "Fouten in de gegevens hebben grote gevolgen: beveiliging en naleving controleerbaar onder EU-regels."
    reference = "rules.yaml: I-HOOG"

    def formula(inkoop, period, parameters):
        return inkoop("integriteit", period) >= parameters(period).toets.hoog_vanaf


# Welke doelen elke regel raakt. Het niveau per doel staat in parameters/soevereiniteit/<regel>.yaml.
REGEL_DOELEN = {
    "regel_v_geheim": [2, 3],
    "regel_v_vertrouwelijk": [2, 3],
    "regel_v_openbaar": [3],
    "regel_kern_leverancier": [4],
    "regel_b_hoog_leverancier": [4],
    "regel_i_hoog": [7],
}
# Tekst voor de interface: wanneer een regel geldt, en de korte reden ("omdat ...").
REGEL_UITLEG = {
    "regel_v_geheim": ("V is geheim", "geheime gegevens"),
    "regel_v_vertrouwelijk": ("V is vertrouwelijk", "vertrouwelijke gegevens"),
    "regel_v_openbaar": ("V is openbaar", "openbare gegevens"),
    "regel_kern_leverancier": ("kern of kritiek proces én leverancier beheert", "een kernproces van een leverancier afhangt"),
    "regel_b_hoog_leverancier": ("B hoog én leverancier beheert", "uitval binnen een dag merkbaar is en een leverancier het beheert"),
    "regel_i_hoog": ("I hoog", "fouten in de gegevens grote gevolgen hebben"),
}
# Wat elke regel leest (voor het diagram; gelijk aan de formules hierboven).
REGEL_INVOER = {
    "regel_v_geheim": ["vertrouwelijkheid"],
    "regel_v_vertrouwelijk": ["vertrouwelijkheid"],
    "regel_v_openbaar": ["vertrouwelijkheid"],
    "regel_kern_leverancier": ["proceskritikaliteit", "leveranciersafhankelijk"],
    "regel_b_hoog_leverancier": ["beschikbaarheid", "leveranciersafhankelijk"],
    "regel_i_hoog": ["integriteit"],
}
REGELS = [regel_v_geheim, regel_v_vertrouwelijk, regel_v_openbaar, regel_kern_leverancier,
          regel_b_hoog_leverancier, regel_i_hoog]


def _doel_standaard(k: int) -> type[Variable]:
    regels = [r for r, doelen in REGEL_DOELEN.items() if k in doelen]

    def formula(inkoop, period, parameters):
        algemeen = inkoop("seal_gebruikt", period)
        if not regels:
            return algemeen
        p = parameters(period).soevereiniteit
        geldt = [inkoop(r, period) for r in regels]
        niveaus = [np.where(g, getattr(getattr(p, r), f"sov_{k}"), 0) for r, g in zip(regels, geldt, strict=True)]
        return np.where(np.any(geldt, axis=0), np.max(niveaus, axis=0), algemeen)

    return type(f"seal_sov_{k}_standaard", (Variable,), {
        "value_type": int, "entity": Inkoop, "definition_period": DateUnit.YEAR,
        "label": f"Standaard voor SOV-{k} {DOELEN[k]}: hoogste niveau van de regels die gelden, anders het algemene",
        "formula": formula, "__module__": __name__,
    })


def _minimum(k: int) -> type[Variable]:
    return type(f"seal_min_sov_{k}", (Variable,), {
        "value_type": int, "entity": Inkoop, "definition_period": DateUnit.YEAR, "default_value": -1,
        "label": f"Minimum dat de inkoper vastlegt voor SOV-{k} {DOELEN[k]} (0-4; 0 = geen minimum); -1 = de standaard",
        "__module__": __name__,
    })


def _doel(k: int) -> type[Variable]:
    def formula(inkoop, period):
        minimum = inkoop(f"seal_min_sov_{k}", period)
        return np.where(minimum >= 0, minimum, inkoop(f"seal_sov_{k}_standaard", period))

    return type(f"seal_sov_{k}", (Variable,), {
        "value_type": int, "entity": Inkoop, "definition_period": DateUnit.YEAR,
        "label": f"Minimum-SEAL voor SOV-{k} {DOELEN[k]}: wat de inkoper vastlegt, anders de standaard (0 = geen minimum)",
        "formula": formula, "__module__": __name__,
    })


VARIABLES = [*REGELS, *(_doel_standaard(k) for k in DOELEN), *(_minimum(k) for k in DOELEN), *(_doel(k) for k in DOELEN)]
