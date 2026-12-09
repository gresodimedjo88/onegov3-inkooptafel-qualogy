from openfisca_core.entities import build_entity

Inkoop = build_entity(
    key="inkoop",
    plural="inkopen",
    label="Een inkoop",
    doc="Een aanbesteding of inkoop die wordt beoordeeld: wat er gekocht wordt, hoe kritiek het proces is, "
        "en welke eisen voor digitale autonomie daarbij horen.",
    is_person=True,
)

entities = [Inkoop]
