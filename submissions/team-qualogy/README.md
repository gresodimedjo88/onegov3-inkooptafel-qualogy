# Eisenlijst team Qualogy

Opgebouwd uit de teamdocumenten "Inkooptafel matrix eisenbronnen", "Generieke behoeftestelling IT-inkoop overheid" en "Bronnen voor de eisenset".

**SEAL bepaalt de zwaarte** (`levels`, `sov`). **De behoeftestelling bepaalt de breedte** (`applies_when`).

| Bestand | Wat |
|---|---|
| `eisen.yaml` | De eisenlijst (81 eisen) plus `controles` (aanbestedingsrecht, stap 3c) en `niet_meegenomen`. Dit is de bron van waarheid. |
| `questions.yaml` | De scopevragen aan de inkoper (24), met `herkomst` in de behoeftestelling en `afgeleid` uit de toets. |
| `cases/*.yaml` | De vier challenge-cases als scope, met de aannames van het team. |
| `export_excel.py` | Maakt `Eisenlijst inkooptafel.xlsx` uit de YAML. Draai het opnieuw na elke wijziging. |
| `Eisenlijst inkooptafel.xlsx` | Gegenereerd overzicht (niet in de repo, staat in .gitignore). |

Wijzigingen buiten deze map:

- `data/schemas/requirements.schema.json`: optionele velden `laag`, `toetsing`, `marktimpact`, `geldig_vanaf`, `gedekt_door` en `herkomst`, plus de lijsten `controles` en `niet_meegenomen`.
- `data/sources.yaml`: tien nieuwe bron-ids (`wdo`, `interoperable-europe-act`, `sectorwet`, `wgbo`, `nen-7510`, `aanbestedingswet`, `gids-proportionaliteit`, `fsr`, `arbit`, `forum-standaardisatie`).

```bash
python -m inkooptafel.selectie submissions/team-qualogy/cases/purmerend-bag.yaml --library submissions/team-qualogy/eisen.yaml
python submissions/team-qualogy/export_excel.py     # vereist openpyxl
```

**Status:** dit is een eerste versie, opgesteld vanuit publieke bronnen.

- Elke eis moet nog tegen de bron gecontroleerd worden.
- De GIBIT/ARBIT-artikelen zijn nog niet ingevuld.
- Er is geen SVB-materiaal opgenomen.
- Dit is geen juridisch advies.
