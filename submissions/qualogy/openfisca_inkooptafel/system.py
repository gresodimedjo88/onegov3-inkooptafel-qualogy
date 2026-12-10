from pathlib import Path

from openfisca_core.taxbenefitsystems import TaxBenefitSystem

from . import afgeleid, behoefte, conflicten, eisen, feiten, relevantie, seal_routes, soevereiniteit, sov_eisen, toets, wetten
from .entities import entities

PARAMETERS = Path(__file__).resolve().parent / "parameters"


class CountryTaxBenefitSystem(TaxBenefitSystem):
    """Het hele model: feiten, toets, soevereiniteit per doel, het wettelijk kader, de eisen, de conflicten en welke vragen ertoe doen."""

    def __init__(self):
        super().__init__(entities)
        for module in (feiten, behoefte, toets, seal_routes, soevereiniteit, sov_eisen, afgeleid, wetten, eisen, conflicten, relevantie):
            for variabele in module.VARIABLES:
                self.add_variable(variabele)
        self.load_parameters(PARAMETERS)
