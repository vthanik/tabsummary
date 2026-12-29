# Models

`.compare()` asks if the groups differ. A model asks **what else explains the result**: age, sex,
smoking, and the treatment, all at the same time.

| Word | What it means |
|---|---|
| Outcome | What you want to explain, for example a low birth weight |
| Predictor | What may explain it, for example smoking |
| Odds ratio | How the odds change with the predictor. 1 means that it changes nothing |
| Reference | The category that the others are compared with |

Read the call from left to right: which data, which kind of model, what happened, what may
explain it.

## Yes or no

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
model = ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors={"age": "Age (years)", "smokes": "Smokes", "race": "Race"},
    reference={"smokes": "no", "race": "White"},
    per={"age": 5},
    alone=True,
)
model
```

`alone=True` shows each predictor in a model of its own, beside the model with all together. That
is the usual table of an article. `per={"age": 5}` gives the effect of 5 years, because the
effect of one year is hard to read.

## Time to event

```python
lung = pd.read_csv("data/lung.csv")
ts.model(
    lung,
    kind="cox",
    time="days",
    event={"died": 1},
    predictors={"age": "Age (years)", "sex": "Sex", "ecog": "ECOG score"},
    reference={"sex": "Men"},
    per={"age": 10},
)
```

## A number

```python
ts.model(
    births,
    kind="linear",
    value="birth_weight",
    predictors={"smokes": "Smokes", "race": "Race"},
    reference={"smokes": "no", "race": "White"},
)
```

## All kinds

| `kind=` | The outcome | You get |
|---|---|---|
| `"logistic"` | `event=`: yes or no | Odds ratios |
| `"cox"` | `time=` and `event=` | Hazard ratios |
| `"linear"` | `value=`: a number | Differences. With `means=` also adjusted means |
| `"mmrm"` | `value=`, `time=` the visit, `id=` | The same for each visit |
| `"ordinal"` | `value=`: ordered categories | Odds ratios |
| `"poisson"`, `"negative binomial"` | `value=`: a count, and `exposure=` for the time | Rate ratios |

| You want | You write |
|---|---|
| Does the effect differ between men and women? | `predictors=["treatment*sex"]` |
| Another reference | `reference={"race": "Black"}` |
| Each hospital with its own base (Cox) | `strata=["hospital"]` |

## Look inside

A model has more numbers than one table shows. `.tables` lists them:

```python
model.tables
```

Take one by its name. It is a data frame, and nothing in it is rounded:

```python
odds = model.tables["odds ratios"]
odds[["column", "level", "reference", "estimate", "conf_low", "conf_high"]]
```

The SAS and R names are there to help you find a piece. Similar does not mean identical: the
note under the table names the method.

## What it stops

| Mistake | What happens |
|---|---|
| The event column holds only `yes` or nothing | It stops. If empty means "no event", add `empty="no"` |
| The reference is not in the data | It stops and lists the right names |
| A predictor is missing for some people | They are left out, and the note counts them |
| Nobody in a category had the event | That line says `NE`, never an odds ratio of a billion |

## Parameters

All words are on [the reference page](../reference/model.md).
