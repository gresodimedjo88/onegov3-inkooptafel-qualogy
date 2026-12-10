# Inkooptafel: eisen die passen bij je inkoop

A five-minute wizard for buyers in Dutch municipalities. From a SEAL level (EU Cloud Sovereignty Framework) and questions about the purchase and its legal context (grouped by theme), it gives the digital-autonomy requirements for the tender, with source and article:

- **In je bestek**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold.
- **Te doen**: requirements that depend on a question answered with "Weet ik niet". They are never dropped silently.
- **Niet nodig**: requirements left out, each with a plain reason the buyer can use to justify the choice.

The export is a PvE fragment as Markdown, or printed or saved as PDF from the browser.

**The rules run in [OpenFisca](https://openfisca.org/en/).** The front end is static HTML and JavaScript. It holds no rules and calls the OpenFisca Web API for every outcome. The country package `openfisca_inkooptafel` models:

- **ATLAS (SVB v0.7)** (`atlas.py`, `atlas.yaml`): the crown-jewel question and six stelknoppen (stand 1-4), with the texts from the process-flow mockup. The step-0 answers propose a stand per knob; a stand the buyer sets always wins. The profile follows the mockup (crown jewel or a stand 4 = C, a stand 3 or criticality on 2 = B, otherwise A), and profile A/B/C gives SEAL-2/3/4 (parameters in `parameters/atlas/profiel_seal/`). The classificatietoets is gone: B, I, V and process criticality are now derived from the knobs (see Assumptions), so the per-objective rules and B/I high keep working;
- **two routes to a SEAL proposal** (step 1 of the process flow, `seal_routes.py`): ATLAS (leading) and the team's own DACC matrix, K1-K4 × D1-D4 (check). The buyer picks K and D or takes the proposal from the questions; `seal_voorstel` is the first route that can propose. The buyer fixes the level (`seal_niveau`); a difference between the routes, or a fixed level that differs from the proposal, asks for a motivation (`seal_motivering_nodig`). Routes are a list, so another route is one variable plus one line in `seal_routes.yaml`;
- the rules from B, I, V and process criticality to a SEAL level per objective (`rules.yaml` as OpenFisca variables, the thresholds as parameters). That is the standard per objective (`seal_sov_<k>_standaard`); the buyer can fix another minimum per objective with a motivation (`seal_min_sov_<k>`; SEAL-0 means no minimum), and the requirements follow the minimum (`seal_sov_<k>`);
- **SEAL requirements per objective** (step 3, `sov_eisen.py`): a knock-out per objective on its minimum (`sov_<k>_knockout`; none at SEAL-0) and the weighted sovereignty score as award criterion, with the ECSF weights as parameters (`parameters/sov_score/weging/`). A trial calculation takes the SEAL level a bidder states per objective (`inschrijving_sov_<k>`) and gives whether the bid fails a knock-out (`inschrijving_afgewezen`) and its score (`inschrijving_score`: sum of weight × level / 4, in percent). Judging real bids stays with people;
- **the legal framework**: one variable per legal obligation (`wet_<id>`: van toepassing / onbekend / niet van toepassing, plus `wet_<id>_reden`), generated from `wetten.yaml`. Whether a law is in force is a dated parameter, so OpenFisca computes each year with the laws that apply then. Encoded now: 19 obligations from 13 laws, so every legal requirement in the library follows from a law: AVG (processor, transfers outside the EEA, DPIA), Data Act (switching, access by non-EU governments), AI Act (risk class, high risk, transparency), CRA, Cbw, Wwke, Archiefwet, Woo, Wdo, Interoperable Europe Act, the sector law of the supported task, NEN 7510, WGBO and FSR;
- one variable per requirement (`eis_<id>`: opgenomen / open / weggelaten, plus `eis_<id>_reden`), generated from `requirements.yaml`. A requirement that follows from a law takes the law's outcome, at every SEAL level;
- **conflicts** (step 2c of the team's process flow): one variable per conflict rule (`conflict_<id>`: geraakt / mogelijk / niet, plus `conflict_<id>_reden`), generated from `conflicten.yaml`, and `conflict_blokkeert`. A rule tests answers, requirements (in the bestek or not) and the SEAL level. The engine reports a conflict with its type, source, question number and who resolves it; it never resolves one and never lets the law give way to the need. A person changes the input or records a decision.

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

- **Wizard** (`index.html`): the start screen and the panel offer the four supplied cases as examples, plus an empty option ("Leeg: begin zelf": no answers and no fixed level) at the top of the list. After choosing a role or a case, a navigation panel on the left shows where you are in the process, with the outcome so far under each step:
  - The wizard follows the four steps of the process flow. The navigation panel on the left shows the steps; its items jump to a block on the screen of that step. Every step opens with Input, Wat gebeurt er, Output and Waarom.
  - **Stap 0 · Behoeftestelling**: one page in the layout of the process flow: seven groups (probleem en doel, gebruik en functies, wat en hoe we inkopen, gegevens en wetgeving, exit, geld, organisatie), each question as a row with its number, the answer, who knows the answer best and the flag it sets. The questions follow the process flow (`behoefte.yaml`); five extra questions that drive a requirement are kept and marked. Several answers set more than one fact: OpenFisca derives them (`behoefte.py`), for example 4.1 bijzondere → `persoonsgegevens` and `zeer_gevoelig`, 7.2 → `onder_cbw` and `kritieke_entiteit`. 6.2 asks the contract value and term; OpenFisca derives `boven_europese_drempel` (Rijk or decentraal), `raming_boven_fsr` and `langlopend`, with the thresholds as parameters (`parameters/drempels`). Follow-up questions (2.6b, 2.7b, 4.2) appear only after the matching answer; open questions that earlier answers made irrelevant are hidden. The free-text questions (1.2, 1.3, 2.2, 5.2) go to the top of the package as F-01 to F-04 and drive nothing. Below: the flags the engine sees now, as computed by OpenFisca, and the running count.
  - **Stap 1 · SEAL bepalen**: one screen, laid out like the mockup. 1a ATLAS (leading) and 1b the DACC matrix (own version, check) side by side. 1a: the crown-jewel question, six knobs with four stands each (the level text as tooltip and below the knob, the proposal from step 0 marked with a dashed border), "Alle voorstellen overnemen", and the outcome: profile, SEAL level, reason, and the derived B, I, V and B/I high. 1b: the two DACC questions, kritikaliteit (K1-K4) and dataclassificatie (D1-D4), each with the proposal from step 0 marked and its reason (click your choice again to go back to the proposal), and below them the clickable matrix (the cell of the proposal or of the buyer's choice is filled) and "Terug naar het voorstel". 1c: ATLAS and DACC next to each other, what a difference means, the buyer fixes the level ("Afwijking van ATLAS" when it differs; motivation required when the level differs from ATLAS or the matrix). 1d: the minimum per objective (standard from the level and ATLAS, ECSF weighting, what is assessed; SEAL-0 is no minimum; a different minimum needs a motivation). At the bottom right, as in the mockup, the SEAL level the tool goes on with: fixed, proposal or assumption, with a link to fix it.
  - **Stap 2 · Kaders**: only the frame, no requirements (those are in stap 3). 2a the SEAL level the tool computes with (fixed, proposal or assumption) and the minimum per objective where it differs, with a link back to stap 1. 2b only the laws that apply (van toepassing), with the article and why; laws that do not apply, or depend on an open question, are not shown here (their requirements show up in stap 3 as dropped or still open).
  - **Stap 3 · Eisenpakket**: the only place with requirements. A count per layer (in the bestek, still open, dropped), then one list: functional requirements, SEAL requirements per objective (the knock-out on the minimum, the weight, the requirements that serve it and the trial calculation for a bid: rejected, or the score), legal requirements (floor), other knock-out requirements, award criteria (the weighted sovereignty score first), the conflicts with the buyer's decision (blokkerend (no way forward until the need changes), voorwaardelijk (accept with name and motivation, or reduce the need), afweging (record the decision of whoever resolves it, "nog te bepalen" until then), plus the conflicts that may still arise from an open question), still to decide, dropped with the reason. Filters on type, source, objective and conflict type. The export has two options. The full export gives the package as Markdown (also printable) and the decision trail as JSON: answers with their relevance, classificatie, both SEAL routes, the fixed level and motivation, the minimum per objective, laws, conflicts with decisions, and per requirement the status, reason, source and OpenFisca variable. "Alleen de eisen (voor de inkoop)" gives only what goes into the bestek: functional requirements, knock-outs (per objective, legal, other) and award criteria, with source and how each is checked. Answers are kept in the browser (`localStorage`). "Stuur door" opens an email draft.
- **Achter de schermen**:
  - **Vier cases** (`vier-cases.html`): every requirement and the legal framework × the four supplied cases in one OpenFisca call. Click a cell for the reason and the OpenFisca variables behind it. Also shows the SEAL level per objective the conflicts per case, and how the HenT Amsterdam tender compares with the tool's proposal.
  - **Beleid als code** (`beleid.html`): laws in time. It computes the four cases for 2025 and 2026 and shows what the Data Act (in force from 12 September 2025) changes, and checks that nothing else changes. Below that, a municipality's own policy (customer-held keys for all personal data, from SEAL-2) as an OpenFisca reform: `/api` against `/api-eigen-beleid`, per case. Also lists the laws, the library by source and the parameters.
  - **Hoe het samenhangt** (`samenhang.html`): the OpenFisca trace (`/api/trace`) of the current wizard state as a diagram: answers → purchase facts and ATLAS knobs → B, I, V and process criticality → rules → SEAL per objective and laws → requirements. Green counts, red is why a requirement is left out, orange is an open question. "Toon alles" also shows rules that do not fire. The same trace is listed as text below the diagram. Rendered offline with Viz.js (`web/vendor`).

## What lives where

| File | What | Change it to |
|---|---|---|
| `requirements.yaml` | The library: SEAL levels, objective (`sov`), conditions, source and article, `why_not` and `rationale`, how to verify (`toetsing`), market impact, layer, `floor` for legal minimums; plus `controles` (procurement-law checks) and `niet_meegenomen` | Add or fix requirements: a new entry becomes an OpenFisca variable automatically |
| `wetten.yaml` | The legal obligations: law, article, conditions (answers to questions), and which requirements follow from them | Add or change a legal obligation: it becomes an OpenFisca variable automatically |
| `seal_routes.yaml` | Step 1: the routes to a SEAL proposal in order of rank, the descriptions of K1-K4 and D1-D4, what a difference between the routes means, what is assessed per objective, and the texts of the knock-out and the score criterion (`sov_eisen`). The ECSF weights are parameters in `parameters/sov_score/weging/`. The cells of the matrix and the floor are parameters in `parameters/seal_routes/` | Add a route, or change the descriptions |
| `conflicten.yaml` | The conflict rules (team's list, Excel version 12, sheet Conflicten): pattern, conditions (answers, requirements, SEAL level), type, what the buyer may do, who resolves it; plus `niet_opgenomen` with the reason per rule left out | Add or change a conflict rule: it becomes an OpenFisca variable automatically |
| `export_excel.py` | Builds `Eisenlijst inkooptafel.xlsx` (requirements, questions, outcome per case, coverage, sources, checks) from the YAML; the file is git-ignored | Run it after changing the YAML (`pip install openpyxl`) |
| `questions.yaml` | The facts the rules use (one per fact) | Add a new fact |
| `behoefte.yaml` | Stap 0 as the wizard asks it: groups, numbers, who answers, and which facts each answer sets | Change or add a question |
| `case_behoefte.yaml` | The four cases as answers to stap 0 (for the wizard); `tests/test_behoefte.py` checks they give the same facts as `cases/*.yaml`, apart from the listed differences | Add a case |
| `waarschuwingen.yaml` | "Onderbouw" notes when certain requirements are selected together | Add a note |
| `cases/*.yaml`, `case_labels.yaml` | The four supplied cases (scope, SEAL level, profile: B, I, V and process criticality) | Add a worked case |
| `openfisca_inkooptafel/` | The OpenFisca country package: `feiten.py` (purchase facts), `atlas.py` (ATLAS: knobs, profile, SEAL proposal, derived B/I/V/process), `seal_routes.py` (routes to a SEAL proposal, fixing the level), `sov_eisen.py` (knock-out per objective, score, trial calculation), `soevereiniteit.py` (rules → SEAL per objective), `wetten.py` (legal obligations), `eisen.py` (requirement variables), `conflicten.py` (conflict variables), `parameters/` (thresholds, and in `parameters/wetten/` the dates laws apply from and the Data Act terms) | Change how outcomes are computed |
| `openfisca_inkooptafel/reforms/` | Own policy as a reform: `eigen_beleid.yaml` lists changed fields per requirement, `eigen_beleid.py` applies them | Try out a policy change |
| `openfisca_inkooptafel/afgeleid.py` | B high and I high derived from ATLAS via the B and I scores (not asked) | Change via parameter `toets.hoog_vanaf` |
| `openfisca_inkooptafel/relevantie.py` | `vraag_<key>_relevant`: whether an answer can still change the set or a conflict; the wizard skips the rest | No change needed for new requirements |
| `openfisca_inkooptafel/inhoud.py` | Builds `/content.json` for the pages | Show more text in the UI |
| `web/` | The front end (no rules; every outcome comes from the API) | Change the screens |
| `rules.yaml` | The same rules as the OpenFisca model, read by the reference engine in `tooling/inkooptafel` | Keep in step with `parameters/soevereiniteit` (a test checks this) |

## Tests

```bash
pytest submissions/qualogy
openfisca test --country-package openfisca_inkooptafel submissions/qualogy/tests/openfisca
```

- `tests/test_submission.py`: every condition has a question and a buyer-facing reason, legal floors apply at every level, unknown facts are asked about, and each case gives the expected set (reference engine).
- `tests/test_openfisca.py`: OpenFisca against the reference engine (`tooling/inkooptafel`). It covers a fixed random sample of answers plus every answer to every question on its own, × four SEAL levels × five profiles, and the parameters against `rules.yaml`. It also checks that B/I high follow from the B and I scores, that a question is marked relevant exactly when another answer changes the outcome, that the own-policy reform matches the reference engine on the changed library, that every requirement following from a law has exactly the law's conditions, the legal framework per case, and that the Data Act applies in 2026 but not in 2025.
- `tests/test_seal_routes.py`: the matrix equals the process flow and never drops when a step gets heavier, the routes match `seal_routes.yaml` with ATLAS leading, every cell with the floor, the proposal from the questions and the buyer's choice, fixed level before proposal before assumption, when a motivation is needed, the minimum per objective (and that it changes the requirements), and when the DACC questions matter.
- `tests/test_atlas.py`: six knobs with four stands from the mockup, the profile and SEAL proposal as in the process flow, the proposal per knob from step 0 and that the buyer's stand wins, B/I high at stand 3 or 4, and the derived V and process criticality.
- `tests/test_sov_eisen.py`: the weights follow the ECSF and add up to 100, the texts are in the file, a knock-out per objective with none at SEAL-0, that SEAL-0 drops the SEAL requirements of that objective but not the legal floor, rejecting a bid below the minimum, and the weighted score.
- `tests/test_conflicten.py`: every conflict rule matches the questions, requirements and sources (and uses no Alkemio-only source), three-valued logic (also for "een van" and for conditions on a requirement), the conflicts per case, that a forbidden AI use blocks while an unknown answer does not, and that a rule for a library that is not loaded stays off.
- `tests/openfisca/cases.yaml`: OpenFisca YAML tests per case (SEAL per objective, the legal framework and the status of every requirement).

## Assumptions and limitations

- **Library (81 requirements).** Built from the team's source matrix and needs statement (layers: law as the floor, contract terms, standards and frameworks, classification), each with its source, why it applies, why it may be left out, and how to verify it. Nobody has checked them against those sources yet; GIBIT/ARBIT article numbers are still to be added. This is advice to the buyer, not legal advice.
- **No SVB material.** ATLAS and the SVB measure library were shared on Alkemio only and are not used.
- **The DACC matrix is the team's own version** (process flow 0.3, step 1b), not the DACC demo on Alkemio, and not yet checked. A matrix cell below SEAL-2 counts as SEAL-2 (the floor from the process flow; a parameter). The translation of the questions to K and D is our assumption, in `seal_routes.yaml`.
- **The score formula** (sum of weight × achieved level / 4, in percent) is our reading of the ECSF; the trial calculation is a demonstration, not a way to judge bids. The knock-outs apply to every purchase: all purchase types deliver a service, cloud or product.
- **The cases fix their SEAL level**; the proposal of the routes is shown next to it. Where ATLAS (from the step-0 proposals) or the matrix says otherwise, the screen asks for a motivation.
- **Unknown SEAL level**: the tool computes with the proposal of the routes; only without any proposal it counts as Gemiddeld (SEAL-2). This is a parameter (`aannames/seal_bij_onbekend`) and is marked as an assumption in the export.
- **From ATLAS to B, I, V and process criticality** (team assumption, in `atlas.yaml` and `atlas.py`): B from knob 2 (continuity impact) and I from knob 1 (data sensitivity), stand 1-4 = score 2-5, so "high" (score 4 or more, `toets/hoog_vanaf`) means stand 3 or 4. V from knob 1: stand 3-4 geheim, 2 vertrouwelijk, 1 openbaar only without personal data. Process criticality from knob 4 and the crown-jewel question: crown jewel or 4 kritiek, 3 kern, 1-2 ondersteunend. The proposal per knob from step 0 follows the mockup (`voorstelKnoppen`), mapped to our questions.
- **Profiles and SEAL levels for the cases are our assumptions**, because the DACC matrix is not shared. The reseller case has no profile, to show the flow works without one.
- **The own-policy reform is a demo** of the mechanism, not an actual municipal policy.
- **Laws are encoded from the article texts**: the conditions in `wetten.yaml` are our reading of each law. All 27 legal requirements follow from one of the 19 obligations and take over its outcome. In-force dates (`parameters/wetten/<wet>/in_werking.yaml`):
  - The Cbw and the Wwke apply from 18 October 2024 in the model (the NIS2 and CER dates); change the parameters when the Dutch dates are known.
  - The AI Act counts from 2 February 2025 and the CRA from 10 December 2024 (entry into force), although most of their duties apply later (2026 and 2027). A contract signed now runs past those dates, so the tool includes the requirements already.
  - The sector law and NEN 7510 have no date in the model ("niet vastgelegd"): the tool assumes they already apply.
- **Legal answers for the cases are our assumptions**: every organisation falls under the Cbw; data stays in the EEA for HenT (own data centre) and the reseller, and is unknown for the other two.
- **Conflict rules are the team's concept**, not yet checked by a lawyer. 45 of the 48 rules are in; 15 rules that pointed at SVB measures or checklists are rewritten against our own requirements (ECSF, BIO2) or public sources. C39, C41 and C43 are left out, with the reason in `conflicten.yaml`. A rule that refers to a requirement that is not loaded does not run, so rules for another library (for example an organisation's own measure library) switch on once that library is loaded, without code changes.
- **Flags mapped to our questions**: the conflict list uses the team's flag names; we map them to our questions (`jurisdictie_buiten_eu` → `doorgifte_buiten_eer`, `vitaal_proces` → `onder_cbw` or `kritieke_entiteit`, `product` → licences or installed software, `migratie` → `vervanging`, `woo` → municipality or central government). Two questions were added for the rules: what the AI is used for (2.6b) and whether archival records are kept (4.5). Decisions on conflicts stay in the browser.
- **Answers stay in the browser** (`localStorage`); nothing is sent anywhere except to the local OpenFisca API.
- **No LLM** is used anywhere.

Viz.js (MIT) and Graphviz (EPL-1.0) are vendored in `web/vendor`; see `web/vendor/README.md`.
