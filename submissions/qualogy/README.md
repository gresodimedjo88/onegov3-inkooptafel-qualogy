# Inkooptafel: requirements that fit the procurement

A five-minute question flow. From a SEAL level and a few facts about what is being bought, it gives:

- **Selected**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold, each with its source.
- **Needs an answer first**: requirements that depend on a fact the buyer marked "Don't know". They are not dropped silently.
- **Left out, and why**: a plain-language reason for each requirement left out, which the buyer can use to defend the choice.

A second page, **Classificatietoets**, walks through every question of the toets (`data/toets.yaml`). It starts from the worked example, or blank for your own assessment, and shows the example's answers and outcome next to yours. As you answer, it shows the profile (process criticality, B, I, V), what still needs finding out, the BIO2 advice and the SEAL level per objective from `rules.yaml`. You can download your assessment as YAML and load it again later.

The pages are linked. Once you change an answer on the Classificatietoets page (or start blank, or load a file), your outcome feeds the requirements page for every demo case; the demo case then only fills in the purchase. You can still set B, I, V or process criticality by hand there, or switch back to the case's own outcome.

A third page, **How it links**, draws the whole chain as one diagram: the toets questions that decided each score → the toets outcome → the rules in `rules.yaml` that fired → the SEAL level per objective → each requirement, with the purchase (overall SEAL level and scope facts) as a second input. Green lines hold, red lines are why a requirement is left out, orange dashed lines are unknowns to find out, and dashed yellow marks a value set by hand. By default it shows only what is active; *Show everything* greys in the rest. Below the diagram, the same trace is listed as text per requirement.

## Run

```bash
cd tooling
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app]"
cd ..
streamlit run submissions/team-inkooptafel/app.py
```

Open http://localhost:8501. The sidebar switches between the requirements page (`app`), **Classificatietoets** and **How it links**.

Tests: `pytest tooling/tests submissions/team-inkooptafel`. CLI without the UI:
`python -m inkooptafel.selectie submissions/team-inkooptafel/cases/purmerend-bag.yaml --library submissions/team-inkooptafel/requirements.yaml --rules submissions/team-inkooptafel/rules.yaml`

## What lives where

| File | What | Change it to |
|---|---|---|
| `requirements.yaml` | The library: SEAL levels, conditions, source and article, `why_not` reasons, `floor` for legal minimums | Add or fix requirements |
| `rules.yaml` | From a toets outcome (process criticality, B, I, V) to a SEAL level per objective; the highest level per objective wins | Change how classification drives levels |
| `questions.yaml` | The questions, one per scope fact | Ask about a new fact |
| `cases/*.yaml` | Scopes for the four supplied cases | Add a worked case |
| `app.py` | UI only: asks questions and shows the result | Change the layout |
| `pages/1_Classificatietoets.py` | UI for the full classificatietoets: every question, the example next to your own answers, profile and SEAL per objective live, download as YAML | Change the toets screen |
| `pages/2_How_it_links.py` | UI only: the diagram from toets questions to requirements | Change the diagram page |
| `linking.py` | Builds the trace (nodes and links) with the same engines, and renders it as Graphviz. No Streamlit, tested in `tests/test_linking.py` | Change what the diagram shows |
| `state.py` | Keeps answers when you switch pages; lists the session keys the pages share | Share a new value between pages |
| `tooling/inkooptafel/selectie.py` | The selection rules (deterministic, no LLM) | Change how selection works |

Tests check that every condition has a question and a buyer-facing reason, that legal requirements apply at every SEAL level, that unknown facts are asked about rather than dropped, and that each case gives the expected set.

## Assumptions and limitations

- **Starter library.** The 12 requirements are written from the public sources they cite, but nobody has checked them against those sources yet. Not legal advice.
- **SEAL per objective comes from the toets outcome** through `rules.yaml` (via `advies.objectives_for`). Objectives no rule mentions follow the overall level, and a level set by hand (`objectives` in a case file, or in the app) wins over the toets. The thresholds in `rules.yaml` ("high" = 4 or more) are our assumptions.
- **Your toets wins over the demo case** once you changed an answer on the toets page. A value set by hand on the requirements page is kept until the toets outcome itself changes; then the toets outcome is applied again.
- **Supplier dependency** on the requirements page and in the diagram comes from the purchase question "Will the supplier run the service", not from the toets toggle; the toets page's own SEAL panel uses the toets toggle.
- **Answers live in the browser session.** Reloading the page starts over; download your assessment to keep it.
- **Follow-up topics on the toets page** use our own threshold: "high" means a score of 4 or more, and V = Geheim. The toets gives no threshold.
- **Toets outcomes for the cases are our assumptions.** The reseller case has none, to show the flow works without one.
- **SEAL levels for the cases are our assumptions**, because the DACC matrix (step 02) is not shared.
- **No LLM** is used anywhere.
