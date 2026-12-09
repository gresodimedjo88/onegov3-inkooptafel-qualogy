"""OpenFisca-model van de Inkooptafel: van classificatietoets en inkoopfeiten naar een eisenset.

Alle beslissingen staan hier als OpenFisca-variabelen en -parameters:

- toets.py          de classificatietoets (volledig en kort): proceskritikaliteit, B, I, V;
- soevereiniteit.py de regels die de toetsuitkomst vertalen naar een SEAL-niveau per doel;
- eisen.py          per eis uit requirements.yaml: opgenomen, open of weggelaten, met reden;
- feiten.py         de feiten over de inkoop (uit questions.yaml) en het SEAL-niveau.

Starten als Web API:  openfisca serve --country-package openfisca_inkooptafel
"""

from .system import CountryTaxBenefitSystem

__all__ = ["CountryTaxBenefitSystem"]
