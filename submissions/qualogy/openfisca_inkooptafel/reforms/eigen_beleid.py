"""Reform: eigen beleid van de gemeente bovenop de bibliotheek (zie eigen_beleid.yaml).

openfisca serve --country-package openfisca_inkooptafel --reforms openfisca_inkooptafel.reforms.eigen_beleid.EigenBeleid
"""

from openfisca_core.reforms import Reform

from .. import bronnen, eisen, relevantie


class EigenBeleid(Reform):
    name = bronnen.reform("eigen_beleid")["naam"]

    def apply(self):
        wijzigingen = bronnen.reform("eigen_beleid")["wijzigingen"]
        bibliotheek = bronnen.eisen_met(wijzigingen)
        gewijzigd = {w["id"] for w in wijzigingen}
        for variabele in eisen.variabelen([e for e in bibliotheek if e["id"] in gewijzigd]):
            self.update_variable(variabele)
        # Welke vragen ertoe doen, hangt ook van de eisen af.
        for variabele in relevantie.variabelen(bibliotheek):
            self.update_variable(variabele)
