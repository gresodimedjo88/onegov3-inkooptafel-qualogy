"""Reform: de minimumeis uit de Data Act erbij (zie data_act.yaml).

openfisca serve --country-package openfisca_inkooptafel --reforms openfisca_inkooptafel.reforms.data_act.DataAct
"""

from openfisca_core.reforms import Reform

from .. import bronnen, eisen


class DataAct(Reform):
    name = "Data Act: overstappen tussen clouddiensten (voorbeeld)"

    def apply(self):
        for variabele in eisen.variabelen(bronnen.reform_eisen("data_act")):
            self.add_variable(variabele)
