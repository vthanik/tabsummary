{{signature}}

All predictors of one step enter the model together, so each effect is adjusted for the others. To compare the
treatments of a table with means and percentages, [`.add_comparison()`](add_comparison.md) is shorter.

| `kind` | Outcome | Needs | Effect |
|---|---|---|---|
| `"linear"` | A number | `value` | Difference in means |
| `"logistic"` | Yes or no | `event` | Odds ratio |
| `"cox"` | Time to an event, with censoring | `time`, `event` | Hazard ratio |
| `"mmrm"` | A number at several visits | `value`, `time` | Difference at each visit |
| `"ordinal"` | Ordered classes, such as mild, moderate, severe | `value` | Odds ratio of a higher class |
| `"poisson"` | A count | `value`, often the exposure | Rate ratio |
| `"negative binomial"` | A count that varies more than a Poisson model allows, such as relapses | `value`, often the exposure | Rate ratio |

## See also

| | |
|---|---|
| [`Table.add_comparison`](add_comparison.md) | Compare the treatments of a table, also with covariates |
| [`Table.add_numbers`](add_numbers.md) | Estimates of another model |
| [`plot.forest`](../plot/forest.md) | Draw estimates with their intervals |
| [Regression models](../../guide/models.md) | User guide |

## Parameters

`kind`
:   Type of model, one of the names in the table above. Needed.

`value`
:   Column with the outcome, for example `value="CHG"`. For all kinds except `"logistic"` and `"cox"`. A list, such as
    `value=["AUC", "CMAX"]`, prints one model for each outcome.

    - `"poisson"` and `"negative binomial"`: a count for each subject, 0 if there was no event.
    - `"ordinal"`: the classes. Numbers go from low to high. For a text, write the order in `levels` of the
      [table](../table.md), the lowest first.

`time`
:   For `"cox"`, the column with the time to the event or to the last contact. For `"mmrm"`, the column with the
    visit, for example `time="AVISIT"`.

`event`
:   What means that it happened, for `"logistic"` and `"cox"`: `{"died": 1}`, or in ADaM data `{"CNSR": 0}`. A list
    means "one of these values", for example `{"outcome": ["died", "transplant"]}`.

    A subject with an empty cell in this column is left out of the model, and a note gives the number.

`predictors`
:   Columns that explain the outcome, for example `["smokes", "race", "age"]`. Needed.

    - A numeric column has one effect, for an increase of 1. For the effect of 10 years, divide the column by 10
      first and say so in its label.
    - `"smokes*race"` adds both columns and their interaction. The rows of one column then hold for the reference of
      the other, and the last rows show how much the effect differs in the other classes.

`separate`
:   `True` puts each predictor into a model of its own, for results without adjustment. By default one model has all
    predictors together.

`classes`
:   The predictors that are classes, for example `classes=["smokes", "race"]`, as in the `CLASS` statement of SAS.
    All others are numbers. A column of text must stand here.

    A column with few different whole numbers can be both, such as a score from 0 to 3. The step then stops and asks.
    `classes=[]` says that all predictors are numbers.

`reference`
:   The class that the others are compared with, for example `reference={"race": "White"}`. Needed for each class
    whose estimate prints, because the numbers mean nothing without it.

`show`
:   The predictors that print, for example `show="smokes"`. The others stay in the model, and a note names them.
    Default: all.

`log`
:   `True` fits the logarithm of `value`, for example of drug concentrations. A class then prints the ratio of the
    geometric means. All values must be above 0. Only for `"linear"`.

`label`
:   Replaces the name of the predictor above its rows, for example `label="Smoker"`.

`stats`
:   The columns, as one text, a list, or a dictionary with your own headings.

    - `"n"`: subjects in the model. `"events"` and `"events (%)"`: those with the event.
    - `"estimate (ci)"`: the effect with its 95% interval. The heading names it, such as "Odds ratio". Another
      level stands in the word: `"estimate (90% ci)"`.
    - `"estimate (se)"`: with the standard error, only for differences.
    - `"mean (ci)"` or `"mean (se)"`: the adjusted mean of each class (least squares mean): a mean, a percentage
      for `"logistic"`, or a rate for counts. Not for `"cox"` and `"ordinal"`.
    - `"statistic"` and `"p-value"`: the test of each estimate.

    Default: `n`, the events if there are any, the estimate with its interval, and the p-value.

`options`
:   What the analysis plan fixes, as a dictionary, for example `options={"ties": "exact"}`. [All options with their
    values](#options-what-the-analysis-plan-fixes).

## Examples

`births` has one row for each of 189 births, and `lung` one for each of 228 patients with lung cancer:

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
lung = pd.read_csv("data/lung.csv")
labels = {"age": "Age (years)", "smokes": "Smokes", "race": "Race", "sex": "Sex"}
mothers = ts.table(births, id="mother", labels=labels)
patients = ts.table(lung, id="row", labels=labels)
```

### `"logistic"`: yes or no

`event` says what is counted. An odds ratio above 1 means higher odds of the event than in the reference:

```python
mothers.add_model(
    "logistic",
    event={"low_weight": "yes"},
    predictors=["age", "smokes", "race"],
    classes=["smokes", "race"],
    reference={"smokes": "no", "race": "White"},
)
```

### `"cox"`: time to an event

A hazard ratio below 1 means that the event comes later than in the reference:

```python
patients.add_model(
    "cox",
    time="days",
    event={"died": 1},
    predictors=["age", "sex"],
    classes=["sex"],
    reference={"sex": "Men"},
)
```

### `"linear"`: a number, with adjusted means

```python
weight = {
    "value": "birth_weight",
    "predictors": ["smokes", "race", "age"],
    "classes": ["smokes", "race"],
    "reference": {"smokes": "no", "race": "White"},
}
mothers.add_model(
    "linear", stats=["n", "mean (ci)", "estimate (ci)", "p-value"], **weight
)
```

An adjusted mean is the mean of a class with all other predictors held equal.

### `show=` and `label=`: print one predictor

```python
mothers.add_model("linear", show="smokes", label="Mother smokes", **weight)
```

### `log=True`: ratios of geometric means

```python
trial = pd.read_csv("data/crossover.csv")
(
    ts.table(trial, id="SUBJECT", labels={"TREATMENT": "Treatment"}).add_model(
        "linear",
        value="AUC",
        log=True,
        predictors=["TREATMENT", "PERIOD", "SUBJECT"],
        classes=["TREATMENT", "PERIOD", "SUBJECT"],
        reference={"TREATMENT": "Reference"},
        show="TREATMENT",
        stats=["mean", "estimate (90% ci)"],
    )
)
```

### `"mmrm"`: all visits of a subject

An MMRM is one model for all visits. The interaction with the visit allows another treatment effect at each visit. A
visit at which all values are equal, such as a baseline visit with a change of 0 for everybody, has no variance: the
model leaves it out, and a note names it.

```python
adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
scores = efficacy.table(
    adqs, where={"AVISIT": ["Week 16", "Week 24"]}, labels={"BASE": "Baseline score"}
)
visits = {
    "value": "CHG",
    "time": "AVISIT",
    "predictors": ["TRT01P*AVISIT", "BASE*AVISIT"],
    "classes": ["TRT01P", "AVISIT"],
    "reference": {"TRT01P": "Placebo"},
}
scores.add_model("mmrm", stats=["n", "mean (se)", "estimate (ci)", "p-value"], **visits)
```

### `"ordinal"`: ordered classes

The order of the classes stands in `levels`, from the worst response to the best. Other values, such as "not
evaluable", are excluded:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
(
    ts.table(
        cancer,
        id="USUBJID",
        levels={"BOR": ["PD", "SD", "PR", "CR"]},
        labels={"BOR": "best response", "TRT01P": "Treatment"},
    ).add_model(
        "ordinal",
        value="BOR",
        predictors=["TRT01P"],
        classes=["TRT01P"],
        reference={"TRT01P": "Chemotherapy"},
    )
)
```

### `"poisson"` and `"negative binomial"`: counts

`players` are athletes, and `injuries` has one row for each injury. The option `exposure` is the time at risk, here in
1,000 hours of training, so the adjusted rate is the number of injuries in 1,000 hours:

```python
players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")
players["injuries"] = players["player"].map(injuries["player"].value_counts()).fillna(0)
players["thousand_hours"] = players["hours"] / 1000
(
    ts.table(players, id="player", labels={"sport": "Sport"}).add_model(
        "negative binomial",
        value="injuries",
        predictors=["sport"],
        classes=["sport"],
        reference={"sport": "Football"},
        stats=["n", "mean (ci)", "estimate (ci)", "p-value"],
        options={"exposure": "thousand_hours"},
    )
)
```

### Each predictor alone, then together

`separate=True` puts each predictor into a model of its own, and `add_part` gives the results their headings:

```python
low = {
    "event": {"low_weight": "yes"},
    "predictors": ["age", "smokes"],
    "classes": ["smokes"],
    "reference": {"smokes": "no"},
    "stats": ["estimate (ci)", "p-value"],
}
(
    mothers.add_part("Alone")
    .add_model("logistic", separate=True, **low)
    .add_part("Together")
    .add_model("logistic", **low)
)
```

### Several outcomes

A list in `value` prints one model for each outcome. The headings come from `labels`:

```python
trial = pd.read_csv("data/crossover.csv")
(
    ts.table(
        trial,
        id="SUBJECT",
        labels={"AUC": "AUC (h*ng/mL)", "CMAX": "Cmax (ng/mL)"},
    ).add_model(
        "linear",
        value=["AUC", "CMAX"],
        log=True,
        predictors=["TREATMENT", "PERIOD", "SUBJECT"],
        classes=["TREATMENT", "PERIOD", "SUBJECT"],
        reference={"TREATMENT": "Reference"},
        show="TREATMENT",
        stats=["mean", "estimate (90% ci)"],
    )
)
```

### An interaction

```python
mothers.add_model(
    "logistic",
    event={"low_weight": "yes"},
    predictors=["smokes*race"],
    classes=["smokes", "race"],
    reference={"smokes": "no", "race": "White"},
)
```

With a number in the interaction, the rows of the class hold for the value 0 of the number. Subtract a typical value
first, for example 25 from the age.

### `options=`: what the analysis plan fixes

| Option | For | Values, the default first |
|---|---|---|
| `method` | logistic | `"maximum likelihood"`; `"firth"`, a penalized likelihood for rare events or a class without any event |
| `ci` | logistic, ordinal, cox | `"wald"`; `"profile"`, the profile likelihood, more accurate in small samples |
| `test` | logistic, ordinal, poisson, negative binomial, cox | `"wald"`; `"likelihood ratio"` |
| `weights` | linear, logistic, poisson, negative binomial, mmrm | For adjusted means: `"equal"` gives each class of the other predictors the same weight; `"observed"` weights them as in the data |
| `exposure` | poisson, negative binomial | Column with the time at risk, above 0 in every row. Leave it out only if everybody was observed for the same time |
| `scale` | poisson | No correction; `"pearson"` or `"deviance"` make the intervals wider if the counts vary more than the model allows |
| `strata` | cox | Column or list of columns. Subjects are compared only within the same stratum, and no effect prints for it |
| `ties` | cox | `"efron"`, `"breslow"`, `"exact"`, `"discrete"`, see below |
| `robust` | cox | `False`; `True` for robust standard errors if a subject has several records |
| `covariance` | mmrm | `"unstructured"` and six others, see below |
| `df` | mmrm | `"kenward-roger"`, `"satterthwaite"`, `"between-within"` |

No subject on placebo had a syncope, so the usual method cannot estimate the odds ratio. The method of Firth can, with
a wide interval:

```python
adae = pd.read_csv("data/adae.csv")
fainted = adae.loc[adae["AEDECOD"] == "Syncope", "USUBJID"]
adsl["fainted"] = adsl["USUBJID"].isin(fainted)
(
    ts.table(adsl, id="USUBJID", labels={"TRT01A": "Treatment"}).add_model(
        "logistic",
        event={"fainted": True},
        predictors=["TRT01A"],
        classes=["TRT01A"],
        reference={"TRT01A": "Placebo"},
        options={"method": "firth", "ci": "profile"},
    )
)
```

A Cox model with strata, where each ECOG score has its own baseline hazard:

```python
patients.add_model(
    "cox",
    time="days",
    event={"died": 1},
    predictors=["sex"],
    classes=["sex"],
    reference={"sex": "Men"},
    options={"strata": ["ecog"], "ties": "exact"},
)
```

### Tied times in a Cox model

| `ties` | Tied events | The same in SAS | The same in R |
|---|---|---|---|
| `"efron"` (default) | Good approximation of `"exact"` | `TIES=EFRON` | `"efron"`, the default |
| `"breslow"` | Simple approximation, weak with many ties | `TIES=BRESLOW`, the default | `"breslow"` |
| `"exact"` | The true times differ, but their order is not known | `TIES=EXACT` | |
| `"discrete"` | The events happened at the same time | `TIES=DISCRETE` | `"exact"` |

### Covariance and degrees of freedom of an MMRM

`k` is the number of visits. A structure with fewer parameters needs fewer subjects:

| `covariance` | Variance | Correlation of two visits | Parameters |
|---|---|---|---|
| `"unstructured"` | One for each visit | One for each pair | k(k + 1)/2 |
| `"heterogeneous toeplitz"` | One for each visit | One for each distance | 2k - 1 |
| `"toeplitz"` | The same for all | One for each distance | k |
| `"heterogeneous ar(1)"` | One for each visit | Decreases by the same factor with each visit | k + 1 |
| `"ar(1)"` | The same for all | Decreases by the same factor with each visit | 2 |
| `"heterogeneous compound symmetry"` | One for each visit | The same for all pairs | k + 1 |
| `"compound symmetry"` | The same for all | The same for all pairs | 2 |

The distance is the number of visits between two visits. Use the structure that your analysis plan names. It is never
replaced by another one: if the model does not converge, the step stops, and you write the next one of the plan.

- `"kenward-roger"` also corrects the standard errors for a small number of subjects.
- `"satterthwaite"` calculates only the degrees of freedom.
- `"between-within"` counts the subjects and the visits, without an estimate.

```python
scores.add_model(
    "mmrm",
    stats=["estimate (ci)", "p-value"],
    options={"covariance": "heterogeneous toeplitz", "df": "satterthwaite"},
    **visits,
)
```

### Errors

A column of text that is not named in `classes`:

```{.python .error}
mothers.add_model("linear", value="birth_weight", predictors=["smokes"])
```

A class without a reference:

```{.python .error}
mothers.add_model(
    "linear", value="birth_weight", predictors=["smokes"], classes=["smokes"]
)
```

A score from 0 to 3 can be a number or a class:

```{.python .error}
patients.add_model("cox", time="days", event={"died": 1}, predictors=["ecog"])
```

Rows that count subjects belong into a table of their own:

```{.python .error}
mothers.add_count("race").add_model(
    "linear", value="birth_weight", predictors=["age"]
)
```
