# Inkooptafel: requirements that fit the procurement

A five-minute question flow. From a SEAL level and a few facts about what is being bought, it gives:

- **Selected**: requirements whose SEAL level fits (or that are a legal floor) and whose conditions hold, each with its source.
- **Needs an answer first**: requirements that depend on a fact the buyer marked "Don't know". They are not dropped silently.
- **Left out, and why**: a plain-language reason for each requirement left out, which the buyer can use to defend the choice.

## Run

```bash
cd tooling
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app]"
cd ..
streamlit run submissions/team-inkooptafel/app.py
```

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
| `tooling/inkooptafel/selectie.py` | The selection rules (deterministic, no LLM) | Change how selection works |

Tests check that every condition has a question and a buyer-facing reason, that legal requirements apply at every SEAL level, that unknown facts are asked about rather than dropped, and that each case gives the expected set.

## Assumptions and limitations

- **Starter library.** The 12 requirements are written from the public sources they cite, but nobody has checked them against those sources yet. Not legal advice.
- **SEAL per objective comes from the toets outcome** through `rules.yaml` (via `advies.objectives_for`). Objectives no rule mentions follow the overall level, and a level set by hand (`objectives` in a case file, or in the app) wins over the toets. The thresholds in `rules.yaml` ("high" = 4 or more) are our assumptions.
- **The app takes the toets outcome, not the full toets.** Whoever ran the classificatietoets enters process criticality, B, I and V. The full questionnaire stays in `tooling/inkooptafel/toets.py`.
- **Toets outcomes for the cases are our assumptions.** The reseller case has none, to show the flow works without one.
- **SEAL levels for the cases are our assumptions**, because the DACC matrix (step 02) is not shared.
- **No LLM** is used anywhere.
