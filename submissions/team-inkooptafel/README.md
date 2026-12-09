# Inkooptafel: requirements that fit the procurement

A five-minute question flow. From a SEAL level and a few facts about what is being bought, it gives:

- **Selected**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold, each with its source.
- **Needs an answer first**: requirements that depend on a fact the buyer marked "Don't know". They are not dropped silently.
- **Left out, and why**: a plain-language reason for each requirement left out, which the buyer can use to defend the choice.

A second page, **Classificatietoets**, walks through every question of the toets (`data/toets.yaml`). It starts from the worked example, or blank for your own assessment, and shows the example's answers and outcome next to yours. As you answer, it shows the profile (process criticality, B, I, V), what still needs finding out, the BIO2 advice and the SEAL level per objective from `rules.yaml`. You can download your assessment as YAML and load it again later.

## Run

```bash
cd tooling
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app]"
cd ..
streamlit run submissions/team-inkooptafel/app.py
```

Open http://localhost:8501. The sidebar switches between the requirements page (`app`) and **Classificatietoets**.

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
| `tooling/inkooptafel/selectie.py` | The selection rules (deterministic, no LLM) | Change how selection works |

Tests check that every condition has a question and a buyer-facing reason, that legal requirements apply at every SEAL level, that unknown facts are asked about rather than dropped, and that each case gives the expected set.

## Assumptions and limitations

- **Starter library.** The 12 requirements are written from the public sources they cite, but nobody has checked them against those sources yet. Not legal advice.
- **SEAL per objective comes from the toets outcome** through `rules.yaml` (via `advies.objectives_for`). Objectives no rule mentions follow the overall level, and a level set by hand (`objectives` in a case file, or in the app) wins over the toets. The thresholds in `rules.yaml` ("high" = 4 or more) are our assumptions.
- **The toets and the requirements page are not linked yet.** The Classificatietoets page runs the full questionnaire (scored by `tooling/inkooptafel/toets.py`); its outcome is entered by hand on the requirements page under "Use the toets outcome".
- **Follow-up topics on the toets page** use our own threshold: "high" means a score of 4 or more, and V = Geheim. The toets gives no threshold.
- **Toets outcomes for the cases are our assumptions.** The reseller case has none, to show the flow works without one.
- **SEAL levels for the cases are our assumptions**, because the DACC matrix (step 02) is not shared.
- **No LLM** is used anywhere.
