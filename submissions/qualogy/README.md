# Inkooptafel: eisen die passen bij je inkoop

A five-minute wizard for buyers in Dutch municipalities. From a SEAL level (EU Cloud Sovereignty Framework), six questions about the purchase and two legal questions, it gives the digital-autonomy requirements for the tender, with source and article:

- **In je bestek**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold.
- **Te doen**: requirements that depend on a question answered with "Weet ik niet". They are never dropped silently.
- **Niet nodig**: requirements left out, each with a plain reason the buyer can use to justify the choice.

The export is a PvE fragment as Markdown, or printed or saved as PDF from the browser.

**The rules run in [OpenFisca](https://openfisca.org/en/).** The front end is static HTML and JavaScript. It holds no rules and calls the OpenFisca Web API for every outcome. The country package `openfisca_inkooptafel` models:

- the classificatietoets (B, I, V and process criticality), the full toets and the short version in the wizard;
- the rules from toets outcome to a SEAL level per objective (`rules.yaml` as OpenFisca variables, the thresholds as parameters);
- **the legal framework**: one variable per legal obligation (`wet_<id>`: van toepassing / onbekend / niet van toepassing, plus `wet_<id>_reden`), generated from `wetten.yaml`. Whether a law is in force is a dated parameter, so OpenFisca computes each year with the laws that apply then. Encoded now: AVG art. 28 (processor) and ch. V (transfers outside the EEA), the Cbw supply-chain duty, and Data Act ch. VI (switching);
- one variable per requirement (`eis_<id>`: opgenomen / open / weggelaten, plus `eis_<id>_reden`), generated from `requirements.yaml`. A requirement that follows from a law takes the law's outcome, at every SEAL level.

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
| `/content.json` | Texts the pages show (questions, requirement texts, sources), built from the YAML files |

Options: `--host` and `--port`.

## Pages

- **Wizard** (`index.html`): after choosing a role, a navigation panel on the left shows where you are in the process, with the outcome so far under each step:
  - **Stap 0 · Behoeftestelling**: Wat koop je in? (the purchase questions, per section) and Wettelijk kader (the two legal questions, and per law whether it applies and why).
  - **Stap 1 · Classificatie**: four short toets questions (high = score 4, low = score 2) or the full toets.
  - **Stap 2 · SEAL-niveau bepalen**: the general level, and which objectives the classificatie moves above or below it and why.
  - **Stap 3 · Eisen**: waarom wel (in je bestek), waarom niet (niet nodig), te doen, and the export. Answers are kept in the browser (`localStorage`). "Stuur door" opens an email draft.
- **Achter de schermen**:
  - **Vier cases** (`vier-cases.html`): the fourteen requirements and the legal framework × the four supplied cases in one OpenFisca call. Click a cell for the reason and the OpenFisca variables behind it. Also shows the SEAL level per objective and how the HenT Amsterdam tender compares with the tool's proposal.
  - **Beleid als code** (`beleid.html`): laws in time. It computes the four cases for 2025 and 2026 and shows what the Data Act (in force from 12 September 2025) changes, and checks that nothing else changes. Also lists the laws, the library by source and the parameters.
  - **Classificatietoets** (`toets.html`): the full toets (process, B, I, V), with the worked example or blank. The outcome is computed live. "Gebruik in de wizard" makes the wizard use it.
  - **Hoe het samenhangt** (`samenhang.html`): the OpenFisca trace (`/api/trace`) of the current wizard state as a diagram: answers → toets outcome and purchase facts → rules → SEAL per objective and laws → requirements. Green counts, red is why a requirement is left out, orange is an open question. "Toon alles" also shows rules that do not fire. The same trace is listed as text below the diagram. Rendered offline with Viz.js (`web/vendor`).

## What lives where

| File | What | Change it to |
|---|---|---|
| `requirements.yaml` | The library: SEAL levels, objective (`sov`), conditions, source and article, `why_not` reasons, `floor` for legal minimums | Add or fix requirements: a new entry becomes an OpenFisca variable automatically |
| `wetten.yaml` | The legal obligations: law, article, conditions (answers to questions), and which requirements follow from them | Add or change a legal obligation: it becomes an OpenFisca variable automatically |
| `questions.yaml` | The purchase and legal questions, one per fact | Ask about a new fact |
| `waarschuwingen.yaml` | "Onderbouw" notes when certain requirements are selected together | Add a note |
| `cases/*.yaml`, `case_labels.yaml` | The four supplied cases (scope, SEAL level, toets profile) | Add a worked case |
| `openfisca_inkooptafel/` | The OpenFisca country package: `feiten.py` (purchase facts), `toets.py` (classificatietoets), `soevereiniteit.py` (rules → SEAL per objective), `wetten.py` (legal obligations), `eisen.py` (requirement variables), `parameters/` (thresholds, and in `parameters/wetten/` the dates laws apply from and the Data Act terms) | Change how outcomes are computed |
| `openfisca_inkooptafel/inhoud.py` | Builds `/content.json` for the pages | Show more text in the UI |
| `web/` | The front end (no rules; every outcome comes from the API) | Change the screens |
| `rules.yaml` | The same rules as the OpenFisca model, read by the reference engine in `tooling/inkooptafel` | Keep in step with `parameters/soevereiniteit` (a test checks this) |

## Tests

```bash
pytest submissions/qualogy
openfisca test --country-package openfisca_inkooptafel submissions/qualogy/tests/openfisca
```

- `tests/test_submission.py`: every condition has a question and a buyer-facing reason, legal floors apply at every level, unknown facts are asked about, and each case gives the expected set (reference engine).
- `tests/test_openfisca.py`: OpenFisca against the reference engine (`tooling/inkooptafel`). It covers every combination of answers × four SEAL levels × five toets profiles, the worked example plus 400 random full toetsen, and the parameters against `rules.yaml`. It also checks that the short toets wins over individual questions, that every requirement following from a law has exactly the law's conditions, the legal framework per case, and that the Data Act applies in 2026 but not in 2025.
- `tests/openfisca/cases.yaml`: OpenFisca YAML tests per case (SEAL per objective, the legal framework and the status of every requirement).

## Assumptions and limitations

- **Starter library.** The fourteen requirements are written from the public sources they cite, but nobody has checked them against those sources yet. This is advice to the buyer, not legal advice.
- **Unknown SEAL level** counts as Gemiddeld (SEAL-2). This is a parameter (`aannames/seal_bij_onbekend`) and is marked as an assumption in the export.
- **Short toets**: "Direct merkbaar" / "Groot" count as score 4 (high), "Op te vangen" / "Beperkt" as score 2 (low). "High" means a score of 4 or more (`toets/hoog_vanaf`). These thresholds are our assumptions; the toets gives none.
- **Toets outcomes and SEAL levels for the cases are our assumptions**, because the DACC matrix is not shared. The reseller case has no toets outcome, to show the flow works without one.
- **Laws are encoded from the article texts**: the conditions in `wetten.yaml` are our reading of AVG art. 28 and ch. V, the Cbw supply-chain duty (NIS2 art. 21 and 23) and Data Act ch. VI. The Cbw applies from 18 October 2024 in the model (the NIS2 date); change the parameter when the Dutch date is known.
- **Legal answers for the cases are our assumptions**: every organisation falls under the Cbw; data stays in the EEA for HenT (own data centre) and the reseller, and is unknown for the other two.
- **Answers stay in the browser** (`localStorage`); nothing is sent anywhere except to the local OpenFisca API.
- **No LLM** is used anywhere.

Viz.js (MIT) and Graphviz (EPL-1.0) are vendored in `web/vendor`; see `web/vendor/README.md`.
