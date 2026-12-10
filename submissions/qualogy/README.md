# Inkooptafel: eisen die passen bij je inkoop

A wizard for buyers in Dutch government organisations. The buyer answers questions about the purchase (stap 0) and determines a SEAL level (EU Cloud Sovereignty Framework) with ATLAS and a DACC matrix (stap 1). The tool then shows which laws apply (stap 2) and gives the digital-autonomy requirements for the tender, with source and article (stap 3):

- **In je bestek**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold.
- **Te doen**: requirements that depend on a question answered with "Weet ik niet". They are never dropped silently.
- **Niet nodig**: requirements left out, each with a plain reason the buyer can use to justify the choice.

The export is the package as Markdown (also printable or saved as PDF from the browser) and a decision trail as JSON.

**The rules run in [OpenFisca](https://openfisca.org/en/).** The front end is static HTML and JavaScript. It holds no rules and calls the OpenFisca Web API for every outcome. No LLM is used anywhere. The UI is in Dutch and uses the Rijksoverheid style.

## How OpenFisca is used

OpenFisca is a rules-as-code engine, made for laws and regulations: rules are variables with formulas, policy choices are parameters, and every outcome can be traced back to its inputs. This submission is an OpenFisca *country package*, `openfisca_inkooptafel`, in which one entity is modelled: a purchase (`Inkoop`).

**The chain.** The wizard sends the answers as input; OpenFisca computes everything else, step by step:

1. **Answers to facts** (stap 0): each answer sets one or more facts (`persoonsgegevens`, `cloud`, `boven_europese_drempel`, ...). A fact can be `ja`, `nee` or `onbekend`.
2. **SEAL level** (stap 1): a proposal per ATLAS knob from those facts, the ATLAS profile and SEAL proposal (`seal_route_atlas`), the DACC matrix as check (`seal_route_dacc`), and the level the tool goes on with (`seal_gebruikt`: fixed by the buyer, else the proposal, else an assumption). From the knobs also B, I, V and process criticality, and from those the minimum SEAL level per objective (`seal_sov_1` to `seal_sov_8`).
3. **Laws** (stap 2): one variable per legal obligation, `wet_<id>`: `van_toepassing`, `niet_van_toepassing` or `onbekend`.
4. **Requirements and conflicts** (stap 3): one variable per requirement, `eis_<id>`: `opgenomen`, `weggelaten` or `open`; one per conflict rule, `conflict_<id>`: `geraakt`, `niet` or `mogelijk`. A requirement that follows from a law takes over the law's outcome.

**Every outcome comes with its reason.** Next to each status there is a `_reden` variable (for example `eis_<id>_reden`): the fact or level that decided it. An unknown fact gives `open` or `onbekend`, never a silent drop. `vraag_<key>_relevant` says whether a question can still change anything; the wizard hides the questions that cannot.

**Generated from YAML.** The variables for requirements, laws and conflicts are generated from `requirements.yaml`, `wetten.yaml` and `conflicten.yaml`. A new entry there is a new OpenFisca variable without writing Python.

**Policy as parameters, laws in time.** Choices that are policy, not logic, are OpenFisca parameters in `openfisca_inkooptafel/parameters/`: thresholds, the ATLAS profile to SEAL, the cells of the DACC matrix, the per-objective rules, the score weights. Every law has a dated in-force parameter, so the same input computed for 2025 or 2026 gives the laws (and requirements) that apply in that year; "Beleid als code" shows this for the Data Act.

**Own policy as a reform.** A municipality that wants stricter rules does not edit the library: an OpenFisca reform (`openfisca_inkooptafel/reforms/`) changes requirements on top of it. `serve.py` serves it next to the national version (`/api-eigen-beleid`).

**Traceable.** `/api/trace` returns how each outcome was computed; "Hoe het samenhangt" draws it as a diagram, and the JSON decision trail names the OpenFisca variable behind every line.

**Try it.** With the server running, ask OpenFisca for any variable (`null` = compute it). This asks for the SEAL level, one law and one requirement, for a SaaS service run by the supplier with special categories of personal data:

```bash
curl -s -X POST http://127.0.0.1:8000/api/calculate -H "Content-Type: application/json" -d '{
  "inkopen": {"mijn_inkoop": {
    "soort_persoonsgegevens": {"2026": "bijzondere"},
    "beheer": {"2026": "leverancier"},
    "waar_draait": {"2026": "saas"},
    "seal_gebruikt": {"2026": null},
    "seal_herkomst": {"2026": null},
    "wet_avg_verwerker": {"2026": null},
    "eis_data_eigen_sleutels": {"2026": null}
  }}}'
```

The answer has `seal_gebruikt` 3 (`seal_herkomst` "voorstel"), `wet_avg_verwerker` "van_toepassing" and `eis_data_eigen_sleutels` "opgenomen". All variables and parameters, with their descriptions, are listed at `/api/spec`, `/api/variables` and `/api/parameters`.

## Run locally

You need Python 3.11 or newer. Run the commands from the root of the repository.

Windows (PowerShell):

```powershell
python -m venv tooling\.venv
.\tooling\.venv\Scripts\Activate.ps1
pip install -e "tooling[dev]" -e submissions/qualogy
python submissions\qualogy\serve.py
```

If PowerShell blocks `Activate.ps1`, skip it and call the venv's Python directly: `.\tooling\.venv\Scripts\python.exe submissions\qualogy\serve.py` (and the same for `pip` and `pytest` with `python.exe -m`).

macOS or Linux:

```bash
python -m venv tooling/.venv && source tooling/.venv/bin/activate
pip install -e "tooling[dev]" -e submissions/qualogy
python submissions/qualogy/serve.py
```

Then open http://127.0.0.1:8000. There is no build step. `serve.py` is the single start command (options `--host` and `--port`; stop it with Ctrl-C) and serves:

| Path | What |
|---|---|
| `/` | The wizard (`web/index.html`) and the behind-the-scenes pages |
| `/api` | The OpenFisca Web API for the model (`/api/calculate`, `/api/trace`, `/api/spec`, `/api/variable/<name>`, `/api/parameters`) |
| `/api-eigen-beleid` | The same API with a municipality's own policy applied as a reform |
| `/content.json` | Texts the pages show (questions, requirement texts, sources), built from the YAML files |

After changing Python or YAML files, restart `serve.py`. Changes in `web/` only need a browser refresh. Answers are kept in the browser (`localStorage`); the case picker at the top of the panel loads one of the four example cases or starts empty.

## Tests

```bash
pytest submissions/qualogy
python -m openfisca_core.scripts.openfisca_command test submissions/qualogy/tests/openfisca --country-package openfisca_inkooptafel
```

The second line is the same as `openfisca test ...`; the `python -m` form also works where the `openfisca` wrapper cannot run.

## Where to find what

### Content: YAML files in this folder

Most changes are a change in YAML. A new requirement, law or conflict rule becomes an OpenFisca variable automatically.

| File | What |
|---|---|
| `behoefte.yaml` | Stap 0 as the wizard asks it: groups, question numbers, who answers, and which facts each answer sets |
| `questions.yaml` | The facts the rules use, one per fact (set by the answers in `behoefte.yaml`) |
| `atlas.yaml` | Stap 1a: ATLAS (SVB v0.7), the crown-jewel question and the six stelknoppen, with their texts |
| `seal_routes.yaml` | Stap 1: the routes to a SEAL proposal (ATLAS leading, DACC matrix as check), the descriptions of K1-K4 and D1-D4, what a difference means, what is assessed per objective, and the texts of the knock-out and the score criterion |
| `wetten.yaml` | The legal obligations: law, article, conditions, and which requirements follow from them |
| `requirements.yaml` | The library of 81 requirements: SEAL levels, objective (`sov`), conditions, source and article, why (not), how to verify, layer, `floor` for legal minimums; plus `controles` (procurement-law checks) and `niet_meegenomen` |
| `conflicten.yaml` | The conflict rules: conditions (answers, requirements, SEAL level), type, what the buyer may do, who resolves it; plus `niet_opgenomen` with the reason per rule left out |
| `waarschuwingen.yaml` | "Onderbouw" notes when certain requirements are selected together |
| `rules.yaml` | The rules from B, I, V and process criticality to a minimum SEAL level per objective, in the shared schema; read by the reference engine in `tooling/`, and kept equal to `parameters/soevereiniteit/` by a test |
| `cases/*.yaml`, `case_labels.yaml`, `case_behoefte.yaml` | The four example cases: scope, SEAL level and profile (`cases/`), their names (`case_labels.yaml`) and their answers to stap 0 (`case_behoefte.yaml`) |

Source names and URLs come from `data/sources.yaml` in the root of the repository.

### The model: `openfisca_inkooptafel/`

The OpenFisca country package. Each module turns part of the process into variables:

| Module | What |
|---|---|
| `feiten.py`, `behoefte.py` | Stap 0: the facts, and the facts derived from the answers (for example the European threshold from the contract value) |
| `atlas.py` | Stap 1a: ATLAS proposal per knob from stap 0, profile A/B/C, SEAL proposal, and from the knobs B, I, V and process criticality |
| `seal_routes.py` | Stap 1b-1c: the DACC matrix (own version), the SEAL proposal of the leading route, fixing the level, when a motivation is needed |
| `soevereiniteit.py`, `afgeleid.py` | The minimum SEAL level per objective (SOV-1 to SOV-8), and B high and I high (not asked, derived) |
| `wetten.py` | Stap 2: one variable per legal obligation (`wet_<id>`: van toepassing, onbekend or niet van toepassing, with the reason) |
| `eisen.py`, `sov_eisen.py` | Stap 3: one variable per requirement (`eis_<id>`: opgenomen, open or weggelaten, with the reason), the knock-out per objective, the weighted score and a trial calculation for a bid |
| `conflicten.py` | One variable per conflict rule (`conflict_<id>`: geraakt, mogelijk or niet), and `conflict_blokkeert` |
| `relevantie.py` | `vraag_<key>_relevant`: whether an answer can still change the outcome; the wizard hides the rest |
| `inhoud.py`, `bronnen.py` | Build `/content.json` for the pages, and read the YAML files |
| `system.py`, `entities.py`, `enums.py` | The OpenFisca system, the entity (one purchase) and the answer lists |
| `parameters/` | Policy as parameters: thresholds (`drempels/`), ATLAS profile to SEAL (`atlas/`), DACC matrix cells and the floor (`seal_routes/`), per-objective rules (`soevereiniteit/`), score weights (`sov_score/`), the "high" threshold for B and I (`toets/`), the level when unknown (`aannames/`), and the in-force dates of the laws (`wetten/`) |
| `reforms/` | A municipality's own policy as an OpenFisca reform (`eigen_beleid.yaml` lists the changes, `eigen_beleid.py` applies them) |

### The front end: `web/`

| File | What |
|---|---|
| `index.html`, `js/wizard.js` | The wizard: start screen, navigation panel and the four steps, plus the export |
| `js/common.js` | Shared code: the API calls, the input for OpenFisca from the wizard state, the package and the export texts |
| `vier-cases.html`, `js/vier-cases.js` | Every requirement, law and conflict for the four example cases in one OpenFisca call |
| `beleid.html`, `js/beleid.js` | Laws in time (2025 against 2026), the own-policy reform, the library by source and the parameters |
| `samenhang.html`, `js/samenhang.js` | The OpenFisca trace of the current wizard state as a diagram |
| `css/style.css` | The styling |
| `vendor/` | Viz.js and Graphviz, for the diagram (offline) |

### Other

| Path | What |
|---|---|
| `tests/` | `pytest` tests per part (`test_atlas.py`, `test_seal_routes.py`, `test_behoefte.py`, `test_conflicten.py`, `test_sov_eisen.py`, `test_openfisca.py`, `test_submission.py`) and OpenFisca YAML tests per case (`tests/openfisca/`) |
| `serve.py` | The start command (see Run locally) |
| `export_excel.py` | Builds `Eisenlijst inkooptafel.xlsx` (requirements, questions, outcome per case, sources) from the YAML; needs `pip install openpyxl`; the file is git-ignored |
| `case/case.yml` | The team's generic needs-statement template, as reference; the code does not read it |
| `rules/`, `src/` | Empty placeholders from the suggested submission layout; the rules are in `rules.yaml` and `openfisca_inkooptafel/` |
| `tooling/` (repository root) | The shared reference engine; the tests compare the OpenFisca model with it |

## The four steps

- **Stap 0 · Behoeftestelling**: seven groups of questions, as in the process flow. Each answer sets one or more flags (for example 4.1 bijzondere sets `persoonsgegevens` and `zeer_gevoelig`). Follow-up questions appear only after the matching answer; questions that earlier answers made irrelevant are hidden. The free-text questions (1.2, 1.3, 2.2, 5.2) go to the top of the package as functional requirements F-01 to F-04. Below the questions: the flags as OpenFisca computes them.
- **Stap 1 · SEAL bepalen**: 1a ATLAS (leading) and 1b the DACC matrix (own version, check) side by side. ATLAS: the crown-jewel question and six knobs with four stands; stap 0 proposes a stand per knob, and "Alle voorstellen overnemen" takes them over. DACC: the two questions (kritikaliteit K1-K4, dataclassificatie D1-D4) with a proposal from stap 0, and the clickable matrix. 1c the buyer fixes the level; a motivation is required when it differs from ATLAS or the matrix. 1d the minimum per objective (SOV-1 to SOV-8). At the bottom right: the SEAL level the tool goes on with.
- **Stap 2 · Kaders**: the SEAL level and the minimum per objective, and only the laws that apply, with article and reason.
- **Stap 3 · Eisenpakket**: the only place with requirements: functional requirements, SEAL requirements per objective (knock-out, weight, trial calculation for a bid), legal requirements, other knock-out requirements, award criteria, the conflicts with the buyer's decision, still to decide, and dropped with the reason. Filters on type, source, objective and conflict type. Then the export: the full package with the decision trail, or only the requirements for the tender.

Behind the scenes ("Achter de schermen" in the header): **Vier cases**, **Beleid als code** and **Hoe het samenhangt** (see the table under `web/`).

## Assumptions and limitations

- **Library (81 requirements).** Built from the team's source matrix and needs statement, each with its source, why it applies, why it may be left out, and how to verify it. Nobody has checked them against those sources yet; GIBIT/ARBIT article numbers are still to be added. This is advice to the buyer, not legal advice.
- **ATLAS and SVB.** The ATLAS texts (SVB v0.7: crown-jewel question, six knobs, profile A/B/C) are taken from the team's process-flow mockup. The SVB measure library and the DACC requirement library are not in the repository.
- **The DACC matrix is the team's own version** (process flow 0.3, step 1b), not the DACC tool on Alkemio, and not yet checked. A matrix cell below SEAL-2 counts as SEAL-2 (a parameter). The translation of the questions to K and D is our assumption, in `seal_routes.yaml`.
- **From ATLAS to B, I, V and process criticality** (team assumption, in `atlas.yaml` and `atlas.py`): B from knob 2 (continuity impact) and I from knob 1 (data sensitivity), stand 1-4 = score 2-5, so "high" (score 4 or more, `parameters/toets/hoog_vanaf`) means stand 3 or 4. V from knob 1: stand 3-4 geheim, 2 vertrouwelijk, 1 openbaar only without personal data. Process criticality from knob 4 and the crown-jewel question: crown jewel or 4 kritiek, 3 kern, 1-2 ondersteunend. The proposal per knob from stap 0 follows the mockup, mapped to our questions.
- **Unknown SEAL level**: the tool computes with the proposal of the routes; only without any proposal it counts as Gemiddeld (SEAL-2). This is a parameter (`aannames/seal_bij_onbekend`) and is marked as an assumption in the export.
- **The cases fix their SEAL level**; where ATLAS or the matrix says otherwise, the screen asks for a motivation. Profiles, SEAL levels and legal answers for the cases are our assumptions. The reseller case has no profile, to show the flow works without one.
- **The score formula** (sum of weight × achieved level / 4, in percent) is our reading of the ECSF; the trial calculation is a demonstration, not a way to judge bids.
- **Laws are encoded from the article texts**: 19 obligations from 14 laws (AVG, Data Act, AI Act, CRA, Cbw, Wwke, Archiefwet, Woo, Wdo, Interoperable Europe Act, the sector law of the supported task, NEN 7510, WGBO and FSR). All 27 legal requirements follow from one of these obligations. In-force dates are parameters (`parameters/wetten/<wet>/in_werking.yaml`):
  - The Cbw and the Wwke apply from 18 October 2024 in the model (the NIS2 and CER dates); change the parameters when the Dutch dates are known.
  - The AI Act counts from 2 February 2025 and the CRA from 10 December 2024 (entry into force), although most of their duties apply later. A contract signed now runs past those dates, so the tool includes the requirements already.
  - The sector law and NEN 7510 have no date in the model ("niet vastgelegd"): the tool assumes they already apply.
- **Conflict rules are the team's concept**, not yet checked by a lawyer. 45 of the 48 rules are in; rules that pointed at SVB measures or checklists are rewritten against our own requirements or public sources. C39, C41 and C43 are left out, with the reason in `conflicten.yaml`. The tool reports a conflict; a person decides.
- **The own-policy reform is a demo** of the mechanism, not an actual municipal policy.
- **Answers stay in the browser** (`localStorage`); nothing is sent anywhere except to the local OpenFisca API.
- **No LLM** is used anywhere.

Viz.js (MIT) and Graphviz (EPL-1.0) are vendored in `web/vendor`; see `web/vendor/README.md`.
