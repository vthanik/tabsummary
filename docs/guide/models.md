# Regression models

`.compare()` estimates the difference between groups. A regression model relates the outcome to **several
variables at the same time**, for example age, sex, smoking and treatment.

| Term | Meaning |
|---|---|
| Outcome | The result to explain, for example a low birth weight |
| Predictor | A variable that may be associated with the outcome, for example smoking |
| Odds ratio | The factor by which the odds of the outcome change with the predictor. 1 means no association |
| Reference | The category that the other categories are compared with |

A call names the data, the type of model, the outcome and the predictors.

## Binary outcome: logistic regression

```python
import pandas as pd
import tabsummary as ts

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

`alone=True` adds the unadjusted results: each predictor in a model of its own, beside the model with
all predictors. This is the usual layout in articles. `per` sets the size of the difference that an odds
ratio refers to. Here `per={"age": 5}` gives the odds ratio for a difference of 5 years, because the
effect of a single year is small.

## Time to event: Cox model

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

## Continuous outcome: linear model

```python
ts.model(
    births,
    kind="linear",
    value="birth_weight",
    predictors={"smokes": "Smokes", "race": "Race"},
    reference={"smokes": "no", "race": "White"},
)
```

## All types of models

| `kind` | Outcome | Result |
|---|---|---|
| `"logistic"` | `event`: binary | Odds ratios |
| `"cox"` | `time` and `event` | Hazard ratios |
| `"linear"` | `value`: continuous | Mean differences. With `means` also adjusted means |
| `"mmrm"` | `value`, with `time` for the visit and `id` | Mean differences at each visit |
| `"ordinal"` | `value`: ordered categories | Odds ratios |
| `"poisson"`, `"negative binomial"` | `value`: a count, with `exposure` for the time | Rate ratios |

| Task | Code |
|---|---|
| Test whether the treatment effect differs between men and women | `predictors=["treatment*sex"]` |
| Change the reference category, for example to `Black` | `reference={"race": "Black"}` |
| Stratify a Cox model by hospital | `strata=["hospital"]` |

## Access all results

A model produces more results than the table shows. `.tables` lists them:

```python
model.tables
```

Select one by its name. The result is a data frame, and its values are not rounded:

```python
odds = model.tables["odds ratios"]
odds[["column", "level", "reference", "estimate", "conf_low", "conf_high"]]
```

To print how well the model fits below the table:

```python
model.show_fit()
```

[All statistics of `.show_fit()`](../reference/model.md#show_fit-how-well-the-model-fits). For more, use these data
frames:

| Statistic | Data frame and column |
|---|---|
| R squared, for a linear or a logistic model | `model.tables["fit"]`, column `r_squared` |
| Area under the ROC curve of a logistic model | `model.tables["fit"]`, column `roc_area` |
| Hosmer-Lemeshow goodness-of-fit test of a logistic model | `model.tables["goodness of fit"]` |
| Analysis of variance of a linear model | `model.tables["overall test"]` |
| Variance inflation factor (VIF) of a linear model | `model.tables["estimates"]`, column `vif` |

```python
model.tables["fit"][["rows_used", "events", "aic", "r_squared", "roc_area"]]
```

To find a data frame by its name in SAS or R, see [SAS and R equivalents](names.md#the-data-frames-in-tables).

## Checks

| Problem | Result |
|---|---|
| The event column contains only one value, for example `yes`, and missing values | An error. If missing means "no event", add `empty="no"` |
| The reference category is not in the data | An error that lists the valid categories |
| A predictor is missing for some subjects | These subjects are excluded, and a footnote gives their number |
| No subject in a category had the event | The row shows `NE` instead of an extremely large odds ratio |

## Parameters

All parameters: [`ts.model`](../reference/model.md).
