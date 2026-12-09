# Inkooptafel: eisen die passen bij je inkoop

A five-minute wizard for buyers in Dutch municipalities. From a SEAL level (EU Cloud Sovereignty Framework) and questions about the purchase (about twenty, grouped by theme), it gives the digital-autonomy requirements for the tender, with source and article:

- **In je bestek**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold.
- **Te doen**: requirements that depend on a question answered with "Weet ik niet". They are never dropped silently.
- **Niet nodig**: requirements left out, each with a plain reason the buyer can use to justify the choice.

The export is a PvE fragment as Markdown, or printed or saved as PDF from the browser.

**The rules run in [OpenFisca](https://openfisca.org/en/).** The front end is static HTML and JavaScript. It holds no rules and calls the OpenFisca Web API for every outcome. The country package `openfisca_inkooptafel` models:

- the classificatietoets (B, I, V and process criticality), the full toets and the short version in the wizard;
- the rules from toets outcome to a SEAL level per objective (`rules.yaml` as OpenFisca variables, the thresholds as parameters);
- one variable per requirement (`eis_<id>`: opgenomen / open / weggelaten, plus `eis_<id>_reden`), generated from `requirements.yaml`.

The UI is in Dutch and follows the prototype (rijkshuisstijl colours).

## Run

```bash
python -m venv tooling/.venv && source tooling/.venv/bin/activate
pip install -e "tooling[dev]" -e submissions/qualogy
python submissions/qualogy/serve.py        # http://127.0.0.1:8000
```

`serve.py` is the single start command. It serves:

| Path | What |
|---|---|
| `/` | The wizard (`web/index.html`) and the behind-the-scenes pages |
| `/api` | The OpenFisca Web API for the model (`/api/calculate`, `/api/trace`, `/api/spec`, `/api/variable/<name>`, `/api/parameters`) |
| `/api-eigen-beleid` | The same API with the municipality's own policy applied as a reform |
| `/content.json` | Texts the pages show (questions, requirement texts, sources), built from the YAML files |

Options: `--host` and `--port`.

## Pages

- **Wizard** (`index.html`): rol → Niveau → Wat koop je in? → Jouw eisenset → Export. The information manager can refine the level with four short toets questions (high = score 4, low = score 2) or with the full toets. The summary shows which objectives move above the general level and why. Wat koop je in? asks one theme per screen and only the questions OpenFisca marks as relevant (`vraag_<key>_relevant`); themes with nothing left are skipped, and skipped questions can be shown on request. B high and I high are not asked: they follow from the toets. Each requirement in the set shows why it applies, how to verify it and what the general terms already cover; the export adds the procurement-law checks (`controles`). Answers are kept in the browser (`localStorage`). "Stuur door" opens an email draft.
- **Achter de schermen**:
  - **Vier cases** (`vier-cases.html`): every requirement × the four supplied cases in one OpenFisca call. Click a cell for the reason and the OpenFisca variables behind it. Also shows the SEAL level per objective and how the HenT Amsterdam tender compares with the tool's proposal.
  - **Beleid als code** (`beleid.html`): applies a municipality's own policy (customer-held keys for all personal data, from SEAL-2) as an OpenFisca reform on top of the library. It computes live, per case, what changes (`/api` against `/api-eigen-beleid`), and checks that the other requirements stay the same. Also lists the library by source and the parameters.
  - **Classificatietoets** (`toets.html`): the full toets (process, B, I, V), with the worked example or blank. The outcome is computed live. "Gebruik in de wizard" makes the wizard use it.
  - **Hoe het samenhangt** (`samenhang.html`): the OpenFisca trace (`/api/trace`) of the current wizard state as a diagram: answers → toets outcome and purchase facts → rules → SEAL per objective → requirements. Green counts, red is why a requirement is left out, orange is an open question. "Toon alles" also shows rules that do not fire. The same trace is listed as text below the diagram. Rendered offline with Viz.js (`web/vendor`).

## What lives where

| File | What | Change it to |
|---|---|---|
| `requirements.yaml` | The library: SEAL levels, objective (`sov`), conditions, source and article, `why_not` and `rationale`, how to verify (`toetsing`), market impact, layer, `floor` for legal minimums; plus `controles` (procurement-law checks) and `niet_meegenomen` | Add or fix requirements: a new entry becomes an OpenFisca variable automatically |
| `export_excel.py` | Builds `Eisenlijst inkooptafel.xlsx` (requirements, questions, outcome per case, coverage, sources, checks) from the YAML; the file is git-ignored | Run it after changing the YAML (`pip install openpyxl`) |
| `questions.yaml` | The purchase questions, one per fact | Ask about a new fact |
| `waarschuwingen.yaml` | "Onderbouw" notes when certain requirements are selected together | Add a note |
| `cases/*.yaml`, `case_labels.yaml` | The four supplied cases (scope, SEAL level, toets profile) | Add a worked case |
| `openfisca_inkooptafel/` | The OpenFisca country package: `feiten.py` (purchase facts), `toets.py` (classificatietoets), `soevereiniteit.py` (rules → SEAL per objective), `eisen.py` (requirement variables), `parameters/` (thresholds) | Change how outcomes are computed |
| `openfisca_inkooptafel/reforms/` | Own policy as a reform: `eigen_beleid.yaml` lists changed fields per requirement, `eigen_beleid.py` applies them | Try out a policy change |
| `openfisca_inkooptafel/afgeleid.py` | B high and I high derived from the toets (not asked) | Change via parameter `toets.hoog_vanaf` |
| `openfisca_inkooptafel/relevantie.py` | `vraag_<key>_relevant`: whether an answer can still change the set; the wizard skips the rest | No change needed for new requirements |
| `openfisca_inkooptafel/inhoud.py` | Builds `/content.json` for the pages | Show more text in the UI |
| `web/` | The front end (no rules; every outcome comes from the API) | Change the screens |
| `rules.yaml` | The same rules as the OpenFisca model, read by the reference engine in `tooling/inkooptafel` | Keep in step with `parameters/soevereiniteit` (a test checks this) |

## Tests

```bash
pytest submissions/qualogy
openfisca test --country-package openfisca_inkooptafel submissions/qualogy/tests/openfisca
```

- `tests/test_submission.py`: every condition has a question and a buyer-facing reason, legal floors apply at every level, unknown facts are asked about, and each case gives the expected set (reference engine).
- `tests/test_openfisca.py`: OpenFisca against the reference engine (`tooling/inkooptafel`). It covers a fixed random sample of answers plus every answer to every question on its own, × four SEAL levels × five toets profiles, the worked example plus 400 random full toetsen, and the parameters against `rules.yaml`. It also checks that the short toets wins over individual questions, that B/I high follow from the toets, that a question is marked relevant exactly when another answer changes the outcome, and that the own-policy reform matches the reference engine on the changed library.
- `tests/openfisca/cases.yaml`: OpenFisca YAML tests per case (SEAL per objective and the status of every requirement).

## Assumptions and limitations

- **Library (81 requirements).** Built from the team's source matrix and needs statement (layers: law as the floor, contract terms, standards and frameworks, classification), each with its source, why it applies, why it may be left out, and how to verify it. Nobody has checked them against those sources yet; GIBIT/ARBIT article numbers are still to be added. This is advice to the buyer, not legal advice.
- **No SVB material.** ATLAS and the SVB measure library were shared on Alkemio only and are not used.
- **Unknown SEAL level** counts as Gemiddeld (SEAL-2). This is a parameter (`aannames/seal_bij_onbekend`) and is marked as an assumption in the export.
- **Short toets**: "Direct merkbaar" / "Groot" count as score 4 (high), "Op te vangen" / "Beperkt" as score 2 (low). "High" means a score of 4 or more (`toets/hoog_vanaf`). These thresholds are our assumptions; the toets gives none.
- **Toets outcomes and SEAL levels for the cases are our assumptions**, because the DACC matrix is not shared. The reseller case has no toets outcome, to show the flow works without one.
- **The own-policy reform is a demo** of the mechanism, not an actual municipal policy.
- **Answers stay in the browser** (`localStorage`); nothing is sent anywhere except to the local OpenFisca API.
- **No LLM** is used anywhere.

Viz.js (MIT) and Graphviz (EPL-1.0) are vendored in `web/vendor`; see `web/vendor/README.md`.
