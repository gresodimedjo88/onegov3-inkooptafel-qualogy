"""OpenFisca-model van de Inkooptafel: van behoeftestelling en ATLAS naar een eisenset.

Alle beslissingen staan hier als OpenFisca-variabelen en -parameters:

- atlas.py          ATLAS (stap 1a): stelknoppen, profiel, SEAL-voorstel, en daaruit B, I, V en proceskritikaliteit;
- soevereiniteit.py de regels die B, I, V en proceskritikaliteit vertalen naar een SEAL-niveau per doel;
- eisen.py          per eis uit requirements.yaml: opgenomen, open of weggelaten, met reden;
- feiten.py         de feiten over de inkoop (uit questions.yaml) en het SEAL-niveau.

Starten als Web API:  openfisca serve --country-package openfisca_inkooptafel
"""

from .system import CountryTaxBenefitSystem

__all__ = ["CountryTaxBenefitSystem"]
