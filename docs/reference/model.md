{{signature}}

## See also

| | |
|---|---|
| [`ts.logistic`, `ts.cox`, `ts.mmrm`](model_options.md) and others | Set the options of a model |
| [`Result.compare`](compare.md) | Compare the groups: differences and ratios |
| [`Result.p_values`](p_values.md) | Add p-values |
| [`combine`](combine.md) | Combine several tables into one |
| [`plot.forest`](plot/forest.md) | Forest plot: estimates with their intervals |
| [Regression models](../guide/models.md) | User guide |

## Parameters

`data`
:   Either the data for the model, or a model that is already fitted.

    - A data frame with one row for each subject. For `kind="mmrm"` it has one row for each visit of
      a subject. Rows with a missing outcome or predictor are excluded, and a note counts them.
    - A fitted model from `statsmodels`, `lifelines` or `ts.stat`. The table shows its results. For
      the first two you can also pass `labels`, `per`, `reference`, `confidence` and `kind`; for
      `ts.stat`, `labels` and `means`.

`kind`
:   Type of model.

    | `kind` | Outcome | Requires | Effect |
    |---|---|---|---|
    | `"logistic"` | Yes or no | `event` | Odds ratio |
    | `"cox"` | Time to an event, with censoring | `time`, `event` | Hazard ratio |
    | `"linear"` | A number | `value` | Difference in means |
    | `"mmrm"` | A number at several visits | `value`, `time`, `id` | Difference at each visit |
    | `"ordinal"` | Ordered categories, such as mild, moderate, severe | `value` | Odds ratio of a higher category |
    | `"poisson"` | A count | `value`, often `exposure` | Rate ratio |
    | `"negative binomial"` | A count that varies more than a Poisson model allows, such as relapses | `value`, often `exposure` | Rate ratio |

    For [options](model_options.md), use the function of the model instead of its name, such as
    `kind=ts.logistic(method="firth")`:

    - `method="firth"`, for `ts.logistic`: for rare events, or a group without any event.
    - `ci="profile"`, for `ts.logistic`, `ts.cox` and `ts.ordinal`: profile likelihood intervals,
      more accurate in small samples. Default: `"wald"`.
    - `test="likelihood ratio"`, for `ts.logistic`, `ts.cox`, `ts.ordinal`, `ts.poisson` and
      `ts.negative_binomial`: the test of a whole predictor in `.p_values()`. Default: `"wald"`.
    - `weights="observed"`, for `ts.logistic`, `ts.linear`, `ts.poisson` and `ts.negative_binomial`:
      weights the categories of the other predictors by their frequency in adjusted means. Default:
      `"equal"`.
    - `log=True`, for `ts.linear`: fits the logarithms of `value`, and shows geometric means and their
      ratios.
    - `ties`, for `ts.cox`: how tied events are handled, `"efron"` (default), `"breslow"`,
      `"exact"` or `"discrete"`.
    - `robust=True`, for `ts.cox`: robust standard errors for several rows of a subject. Requires
      `id`. Not available with `ci="profile"` or `test="likelihood ratio"`.
    - `scale="pearson"` or `scale="deviance"`, for `ts.poisson`: wider intervals for overdispersed
      counts.
    - `covariance` and `df`, for `ts.mmrm`: the covariance structure of the visits, and the method
      for the degrees of freedom.

    For a fitted model of another package, `kind` states what its coefficients are, if this cannot
    be detected.

`value`
:   Column with the outcome, for `"linear"`, `"mmrm"`, `"ordinal"`, `"poisson"` and `"negative
    binomial"`.

    - `"linear"` and `"mmrm"`: a number, for example `value="CHG"`.
    - `"poisson"` and `"negative binomial"`: a count for each subject, 0 if there was no event.
    - `"ordinal"`: the categories. Numbers are ordered from low to high. For text, set the order in
      `levels`.

    A dictionary, for example `value={"stage": "stage of the disease"}`, gives the outcome another
    name in the notes.

`event`
:   Condition that defines the event, for `"logistic"` and `"cox"`, for example `event={"died": 1}`.
    All other rows have no event.

    - One value, for example `{"died": 1}`. In ADaM data, the column for censoring, `CNSR`, is 0 for
      an event: `{"CNSR": 0}`.
    - One of several values, for example `{"outcome": ["died", "transplant"]}`.
    - A numeric comparison, for example `{"birth_weight": "<2500"}`.

    If you name several columns, all conditions must be true. For empty cells, see `empty`.

`time`
:   Depends on the type of model:

    - `"cox"`: column with the time to the event or to the last contact. Any unit, but not negative.
    - `"mmrm"`: column with the visit, for example `time="AVISIT"`.

`predictors`
:   Columns that explain the outcome. All of them enter the model together, so each effect is
    adjusted for the others.

    - A list of columns, for example `["age", "smokes"]`.
    - A dictionary with your own labels, for example `{"age": "Age (years)"}`.
    - Two predictors and their interaction, with `*` between them, for example `["smokes*race"]`. With
      `:`, for example `"smokes:race"`, it is the interaction without the main effects, which is
      seldom useful.

    A numeric column has one effect, for an increase of 1. A text column has one effect for each
    category, compared with the reference. To treat a numeric column as a category, name it in
    `reference` or `levels`. A column with 0 and 1 is numeric, and its effect compares 1 with 0. A column
    with `True` and `False` has the two rows `Yes` and `No`, and the same effect. An MMRM shows the
    groups at each visit, and a note names the other predictors.

`reference`
:   Reference category of each predictor, for example `reference={"race": "White"}`. Default: the
    first category in the table, and `False` for a column of `True` and `False`. A numeric column that
    you name here becomes a category, for example `{"ecog": 0}`.

`per`
:   Size of the increase to which the effect of a numeric predictor refers. For example,
    `per={"age": 10}` shows the effect of 10 years. Default: 1. The p-value does not change. Write a number
    without quotation marks, not 0. A negative one gives the effect of a decrease. Not for a category. The
    row shows the number, as in `age, per 10`.

`alone`
:   If `True`, shows two sets of columns: `Alone` with one model for each predictor (univariable),
    and `Together` with all predictors in one model (multivariable). Both use the same rows. Adjusted
    means of `means` stand only under `Together`. Not available for `"mmrm"` or with an interaction.

`means`
:   Predictor for which adjusted means (least squares means) are added, for example `means="TRT01P"`.

    - `"linear"`: a mean.
    - `"mmrm"`: a mean at each visit. The treatment alone, for example `means="TRT01P"`, and the
      treatment with the visit, `means="TRT01P*AVISIT"`, show the same table. The second also compares
      the visits, in `.tables["differences"]`.
    - `"logistic"`: a percent.
    - `"poisson"` and `"negative binomial"`: a rate for one unit of `exposure`.
    - `"cox"` and `"ordinal"`: no means, only the comparisons of all pairs.

    The comparisons of all pairs of categories are in `.tables["differences"]`. A numeric column
    that you name here becomes a category.

`strata`
:   Strata of a Cox model: one column, for example `strata="ecog"`, or several, for example
    `strata=["sex", "stage"]`. Subjects are compared only within the same stratum, and the table shows
    no effect for these columns. Use it for the stratification factors of the randomization, or for a
    predictor with non-proportional hazards.

`exposure`
:   Column with the time under observation, for `"poisson"` and `"negative binomial"`. The model
    then compares rates, not counts. Its unit is the unit of the rate: years give events per year.
    It must be greater than 0 in every row. Leave it out only if all subjects were observed for the
    same time.

`id`
:   Column that identifies the subject, for example `id="USUBJID"`. Required for `"mmrm"` and for
    `ts.cox(robust=True)`. Not needed after [`ts.subject_data`](subject_data.md).

`where`
:   Selects rows of the data. Default: all rows.

    - The column has one value, for example `{"SEX": "F"}`.
    - The column has one of several values, for example `{"AVISIT": ["Week 16", "Week 24"]}`.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"age": ">=65"}`.

    If you name several columns, all conditions must be true. For data with several visits, a linear
    model usually needs `where`, because each subject should count once.

`levels`
:   Order and names of the categories of a column.

    - A list sets the order, for example `{"race": ["White", "Black", "Other"]}`. The first category
      is the reference, unless `reference` names another.
    - A dictionary also renames, for example `{"smokes": {"Never": "no", "Smoker": "yes"}}`. The new
      name comes first, then the value in the data.
    - A list on the right combines values, for example
      `{"race": {"White": "White", "Black or other": ["Black", "Other"]}}`.

    Rows with a value that you do not list are left out of the model. For `"ordinal"`, this is also
    the order of the outcome, from low to high.

`empty`
:   Meaning of an empty cell in the column of `event`.

    - `"no"`: the event did not occur, for example in `DTHFL`, which is `Y` for subjects who died
      and empty for the others.
    - Left out: unknown. The row is excluded from the model. If the column holds only the event and
      empty cells, an error asks you to decide.

`labels`
:   Labels for your columns, in the table and in the notes, for example
    `labels={"age": "Age (years)"}`. A label in `predictors` takes precedence. Not needed if the data
    frame has its labels in `data.attrs["labels"]`.

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals.
    Default: 0.95. For a model of `ts.stat`, set it there.

`show`
:   Predictors that the table shows, for example `show=["TREATMENT"]`. The others stay in the model,
    and a note names them. Default: all predictors.

`fitted`
:   If `True`, also computes the fitted value of each row, with its interval and the residual, in
    `.tables["fitted"]`. The table itself does not change. Not available for `"cox"` and
    `"ordinal"`. [Example](#fitted-fitted-values).

## Examples

`births` contains 189 births, `lung` patients with lung cancer, and `liver` patients with a
liver disease. `adsl`, `adqs` and `adae` contain the subjects, cognitive scores and adverse
events of a public CDISC study. `players` and `injuries` are simulated data of athletes and
their injuries.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
lung = pd.read_csv("data/lung.csv")
liver = pd.read_csv("data/liver.csv")
adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
adae = pd.read_csv("data/adae.csv")
players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")
```

### `kind="logistic"`: a binary outcome

`event` defines the outcome. An odds ratio above 1 means higher odds of the event than in the
reference category. If the confidence interval does not contain 1, the effect is significant at
the 5% level.

```python
ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors=["age", "smokes"],
)
```

### `kind="cox"`: time to an event

`time` is the time to death or to the last contact. A hazard ratio below 1 means that the event
occurs later than in the reference category.

```python
ts.model(
    lung,
    kind="cox",
    time="days",
    event={"died": 1},
    predictors=["age", "sex"],
)
```

### `kind="linear"`: a numeric outcome

`value` is the column with the outcome. The table shows the difference from the reference
category, here in grams.

```python
ts.model(births, kind="linear", value="birth_weight", predictors=["smokes", "race"])
```

In a clinical trial, this is the analysis of covariance (ANCOVA): the change of a score by
treatment, adjusted for baseline. The treatment is in `adsl`, so start from
[`ts.subject_data`](subject_data.md):

```python
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
efficacy.model(
    adqs,
    kind="linear",
    value="CHG",
    where={"AVISIT": "Week 24"},
    predictors=["TRT01P", "BASE"],
    reference={"TRT01P": "Placebo"},
    means="TRT01P",
)
```

### `kind="mmrm"`: repeated measures

An MMRM is a single model for all visits of a subject. `time` is the visit, and the interaction
`"TRT01P*AVISIT"` allows a different treatment effect at each visit. `id` is already defined in
`efficacy`.

```python
visits = {
    "value": "CHG",
    "time": "AVISIT",
    "where": {"AVISIT": ["Week 16", "Week 24"]},
    "predictors": ["TRT01P*AVISIT", "BASE*AVISIT"],
    "reference": {"TRT01P": "Placebo"},
}
efficacy.model(adqs, kind="mmrm", **visits, means="TRT01P")
```

### `kind="ordinal"`: an ordered outcome

The stage of the liver disease ranges from 1 to 4. An odds ratio above 1 means a higher stage.

```python
ts.model(liver, kind="ordinal", value="stage", predictors=["sex", "albumin"])
```

If the categories are text, set their order in `levels`, from low to high. The column `BOR` holds the
best overall response. Subjects with another value, such as `NE` (not evaluable), are excluded:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
ts.model(
    cancer,
    kind="ordinal",
    value="BOR",
    levels={"BOR": ["PD", "SD", "PR", "CR"]},
    predictors=["TRT01P"],
)
```

### `kind="poisson"`: counts and rates

First count the injuries of each player. A rate ratio of 1.5 means 1.5 times as many injuries.

```python
players["injuries"] = players["player"].map(injuries["player"].value_counts()).fillna(0)

ts.model(players, kind="poisson", value="injuries", predictors=["sport"])
```

### `exposure=`: the follow-up time

Players who train more have more time to get injured. `exposure` accounts for this. It is given
in units of 1,000 hours here, so the rate is the number of injuries per 1,000 hours.

```python
players["thousand_hours"] = players["hours"] / 1000
rate = {"value": "injuries", "exposure": "thousand_hours", "predictors": ["sport"]}
ts.model(players, kind="poisson", **rate, means="sport")
```

### `kind="negative binomial"`: overdispersed counts

Some subjects have no adverse event, others more than 15. This is more variation than a Poisson
model allows, so its intervals would be too narrow. A negative binomial model has an additional
parameter for it.

```python
events = adae[adae["TRTEMFL"] == "Y"]
adsl["events"] = adsl["USUBJID"].map(events["USUBJID"].value_counts()).fillna(0)
adsl["years"] = adsl["TRTDURD"] / 365.25

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
counted = {
    "value": "events",
    "exposure": "years",
    "predictors": ["TRT01A"],
    "reference": {"TRT01A": "Placebo"},
}
safety.model(kind="negative binomial", **counted, means="TRT01A")
```

### `predictors=`: choose the labels

A dictionary sets the labels:

```python
low = {"kind": "logistic", "event": {"low_weight": "yes"}}
ts.model(births, **low, predictors={"age": "Age (years)", "smokes": "Smokes"})
```

### `predictors=["A*B"]`: add an interaction

`*` adds two predictors and their interaction. The rows of a single predictor then apply only to the
reference category of the other one, here to nonsmokers or to the group `White`. The last rows show the
factor by which the odds ratio of smoking differs in the other groups.

```python
ts.model(births, **low, predictors=["smokes*race"], reference={"race": "White"})
```

With a number, the row of the other predictor applies to the value 0 of the number, here to mothers of
age 0. Subtract a typical value first, so that 0 stands for it, here for 25 years:

```python
births["age_25"] = births["age"] - 25
ts.model(
    births,
    **low,
    predictors={
        "age_25": "Years above 25",
        "smokes": "Smokes",
        "age_25*smokes": "Age and smoking",
    },
)
```

### `reference=`: choose the reference level

By default, the first category is the reference, here `Black`. Choose another one:

```python
ts.model(births, **low, predictors=["race"], reference={"race": "White"})
```

A numeric column that you name here is used as a category:

```python
death = {"kind": "cox", "time": "days", "event": {"died": 1}}
ts.model(
    lung, **death, predictors=["ecog"], reference={"ecog": 0}, where={"ecog": "<=2"}
)
```

### `per=`: the effect of several units

The effect of a single year of age is small. This table shows the effect of 10 years:

```python
ts.model(lung, **death, predictors=["age", "sex"], per={"age": 10})
```

### `alone=`: unadjusted and adjusted effects

A common table in articles: `Alone` contains one model for each predictor, `Together` one model
with all of them.

```python
ts.model(
    births,
    **low,
    predictors=["age", "smokes", "race"],
    reference={"race": "White"},
    alone=True,
)
```

### `means=`: adjusted means

Adjusted means are the means of each category, with all other predictors held equal.
`.tables["differences"]` contains their differences.

```python
weight = {
    "kind": "linear",
    "value": "birth_weight",
    "predictors": ["smokes", "race"],
    "reference": {"race": "White"},
}
ts.model(births, **weight, means="smokes")
```

A logistic model gives adjusted percentages, and a model for counts gives adjusted rates:

```python
ts.model(births, **low, predictors=["smokes", "race"], means="smokes")
```

### `show=`: hide the other predictors

The model is adjusted for age and race, but the table shows only smoking. A note names the others:

```python
ts.model(births, **weight | {"predictors": ["smokes", "age", "race"]}, show="smokes")
```

### `strata=`: a stratified model

Each ECOG score has its own baseline hazard, and its effect is not estimated. For `kind="cox"`
only:

```python
ts.model(lung, **death, predictors=["age", "sex"], strata="ecog")
```

With two columns, each combination is a stratum:

```python
liver["late"] = liver["stage"] >= 3
ts.model(
    liver,
    kind="cox",
    time="days",
    event={"outcome": "died"},
    predictors=["treatment"],
    reference={"treatment": "Placebo"},
    strata=["sex", "late"],
)
```

### `where=`: select rows

Only subjects aged 65 or older:

```python
ts.model(lung, **death, predictors=["sex"], where={"age": ">=65"})
```

### `levels=`: order, names and combined values

The new name comes first, then the value in the data. A list on the right combines values:

```python
ts.model(
    births,
    **low,
    predictors=["smokes", "race"],
    levels={
        "smokes": {"Never": "no", "Smoker": "yes"},
        "race": {"White": "White", "Black or other": ["Black", "Other"]},
    },
)
```

### `labels=`: label the columns

The labels are used in the table and in the notes:

```python
ts.model(
    lung,
    **death,
    predictors=["age", "sex"],
    labels={"age": "Age (years)", "sex": "Sex", "died": "death"},
)
```

### `empty="no"`: count empty cells as no event

The column `DCSREAS`, the reason for discontinuation, is empty for subjects who completed the study.
For them, the event did not occur.

```python
safety.model(
    kind="logistic",
    event={"DCSREAS": "Adverse event"},
    empty="no",
    predictors=["TRT01A"],
    reference={"TRT01A": "Placebo"},
)
```

### `confidence=`: the confidence level

The default is `0.95`. For 90% intervals:

```python
ts.model(lung, **death, predictors=["age", "sex"], confidence=0.9)
```

### `id`: several rows for each subject

`adtte` has two rows for each subject, one for the tumor and one for death. They are not
independent, and `ts.cox(robust=True)` accounts for this. It requires the subject column in
`id`.

```python
adtte = pd.read_csv("data/cancer_adtte.csv").merge(cancer)
ts.model(
    adtte,
    kind=ts.cox(robust=True),
    time="AVAL",
    event={"CNSR": 0},
    predictors=["TRT01P"],
    strata="PARAMCD",
    id="USUBJID",
)
```

### `kind=ts.logistic()`: options of a logistic model

`method="firth"` is suitable for rare events. No subject on placebo had a syncope, so the usual
method cannot estimate the odds ratio. Firth's method can, with a wide interval.

```python
fainted = adae.loc[adae["AEDECOD"] == "Syncope", "USUBJID"]
safety.model(
    adsl.assign(fainted=adsl["USUBJID"].isin(fainted)),
    kind=ts.logistic(method="firth"),
    event={"fainted": True},
    predictors=["TRT01A"],
    reference={"TRT01A": "Placebo"},
)
```

`ci="profile"` gives profile likelihood intervals, which are more accurate in small samples.
`test="likelihood ratio"` sets the test for `.p_values()`:

```python
profile = ts.logistic(ci="profile", test="likelihood ratio")
small = {"event": {"low_weight": "yes"}, "predictors": ["smokes", "race"]}
ts.model(births, kind=profile, **small).p_values()
```

`weights="observed"` weights the categories of the other predictors by their frequency in the
data when adjusted percentages are calculated. The default, `"equal"`, gives each category the
same weight.

```python
as_in_data = ts.logistic(weights="observed")
ts.model(births, kind=as_in_data, **small, means="smokes")
```

### `kind=ts.cox()`: options of a Cox model

`ties` sets how tied event times are handled:

| `ties` | Tied events | The same in SAS | The same in R |
|---|---|---|---|
| `"efron"` (default) | Good approximation of `"exact"` | `TIES=EFRON` | `"efron"`, the default |
| `"breslow"` | Simple approximation, weak with many ties | `TIES=BRESLOW`, the default | `"breslow"` |
| `"exact"` | The true times differ, but their order is not known | `TIES=EXACT` | |
| `"discrete"` | The events happened at the same time | `TIES=DISCRETE` | `"exact"` |

The times here are whole months, so there are many ties.

```python
lung["months"] = (lung["days"] / 30.4).round()
months = {"time": "months", "event": {"died": 1}, "predictors": ["sex"]}
ts.combine(
    {
        ties: ts.model(lung, kind=ts.cox(ties=ties), **months).stats(
            "hazard ratio (ci)"
        )
        for ties in ["efron", "breslow", "exact", "discrete"]
    },
    beside=True,
)
```

Profile likelihood intervals and the likelihood ratio test:

```python
profile = ts.cox(ci="profile", test="likelihood ratio")
ts.model(lung, kind=profile, **months).p_values()
```

### `kind=ts.linear()`: options of a linear model

`weights="observed"` gives each race its share in the data, `"equal"` gives each of the three races one
third. This changes the adjusted means. Their differences change only if the model has an interaction:

```python
weight["kind"] = ts.linear(weights="observed")
ts.model(births, **weight, means="smokes")
```

`log=True` fits the logarithms of `value`. The table then shows adjusted geometric means and their
ratios, usual for drug concentrations. In this crossover study, each subject received both drugs, so the
subject and the period are also in the model. All values must be above 0.

```python
exposure = pd.DataFrame(
    {
        "Subject": ["1", "1", "2", "2", "3", "3", "4", "4", "5", "5", "6", "6"],
        "Period": ["1", "2"] * 6,
        "Drug": ["Reference", "Test", "Test", "Reference"] * 3,
        "AUC": [63.1, 70.1, 49.8, 47.4, 92.9, 91.8, 77.0, 69.8, 132, 128, 98.7, 91.7],
    }
)
both = ts.model(
    exposure,
    kind=ts.linear(log=True),
    value="AUC",
    predictors=["Subject", "Period", "Drug"],
    reference={"Drug": "Reference"},
    means="Drug",
    confidence=0.9,
)
both
```

The ratio of the two drugs alone, as numbers:

```python
both.tables["differences"]
```

### `kind=ts.mmrm()`: options of an MMRM

`covariance` is the covariance structure of the visits. The default, `"unstructured"`, makes no
assumption. A smaller AIC indicates a better fit. The difference is `High Dose` minus `Placebo` at
week 24.

```python
three = visits | {"where": {"AVISIT": ["Week 8", "Week 16", "Week 24"]}}
rows = []
for covariance in [
    "unstructured",
    "heterogeneous toeplitz",
    "toeplitz",
    "heterogeneous ar(1)",
    "ar(1)",
    "heterogeneous compound symmetry",
    "compound symmetry",
]:
    table = efficacy.model(adqs, kind=ts.mmrm(covariance=covariance), **three)
    aic = table.tables["fit"]["aic"][0]
    rows.append((covariance, aic, table.cell("Week 24 > High Dose", "Difference")))
pd.DataFrame(rows, columns=["covariance", "AIC", "Difference"])
```

`df` is the method for the degrees of freedom: `"kenward-roger"` (default), `"satterthwaite"` or
`"between-within"`.

```python
simple = ts.mmrm(covariance="toeplitz", df="satterthwaite")
efficacy.model(adqs, kind=simple, **visits)
```

```python
between = ts.mmrm(df="between-within")
efficacy.model(adqs, kind=between, **visits)
```

### `kind=ts.ordinal()`: options of an ordinal model

`ci` and `test` work as in `ts.logistic()`:

```python
profile = ts.ordinal(ci="profile", test="likelihood ratio")
ts.model(liver, kind=profile, value="stage", predictors=["sex", "albumin"]).p_values()
```

### `kind=ts.poisson()`: options of a Poisson model

`scale` widens the intervals if the counts vary more than a Poisson model allows. The variation
is estimated with the `"pearson"` or the `"deviance"` statistic.

```python
ts.combine(
    {
        name: safety.model(kind=kind, **counted).stats("rate ratio (ci)")
        for name, kind in {
            "No scale": "poisson",
            "Pearson": ts.poisson(scale="pearson"),
            "Deviance": ts.poisson(scale="deviance"),
        }.items()
    },
    beside=True,
)
```

`test` and `weights` work as in `ts.logistic()`:

```python
kind = ts.poisson(test="likelihood ratio", weights="observed")
rate["predictors"] = ["sport", "sex"]
ts.model(players, kind=kind, **rate, means="sport").p_values()
```

### `kind=ts.negative_binomial()`: options of a negative binomial model

`test` and `weights` work as for the Poisson model:

```python
kind = ts.negative_binomial(test="likelihood ratio", weights="observed")
counted["predictors"] = ["TRT01A", "SEX"]
safety.model(kind=kind, **counted, means="TRT01A").p_values()
```

### `.stats()` and `.precision()`: columns and decimals

A list with one string for each column. A cell cannot mix counts and effects:

| Column | Meaning | Available for |
|---|---|---|
| `n` | Rows in the model, for a category its own rows | All |
| `events`, `events (%)`, `events/n (%)` | Events, and their percentage of `n` | Logistic, Cox |
| `odds ratio`, `hazard ratio`, `rate ratio`, `difference`, also with `(ci)` | The effect | The model with this effect |
| `estimate`, `estimate (ci)` | The effect under the heading `Estimate` | All |
| `difference (se)` | The difference with its standard error. For a ratio, it is in `.tables["estimates"]` | Linear, MMRM |
| `mean (ci)` | Adjusted mean, percentage or rate | With `means` |
| `p`, `statistic` | Test of the row, z or t | All |

The default is `n`, `events`, `mean (ci)`, the effect with `(ci)`, and `p`, as far as the model has
them. In `.precision()`, use the name of the effect, for example `odds_ratio=".3f"`. One format for all
estimates, such as `.precision(".2f")`, is only for a linear model and an MMRM.

```python
model = ts.model(
    births,
    **low,
    predictors=["age", "smokes", "race"],
    reference={"race": "White"},
    means="smokes",
    fitted=True,
)
model.stats(["events/n (%)", "odds ratio (ci)", "p"]).precision(p=".4f")
```

`{stars}` puts stars for a small p-value behind the effect, and a footnote explains them:

```python
model.stats("odds ratio (ci){stars}")
```

### `.p_values()`: test each predictor

`Overall p` is the test of all categories of a predictor together. `"likelihood ratio"` replaces
the default, `"wald"`. A linear model has F tests only, so leave the name out. An MMRM raises an error, because
its rows are visits: the F tests of its terms are in `.tables["tests"]`.

```python
model.stats(["odds ratio (ci)", "p"]).p_values("likelihood ratio")
```

`stars=True` puts stars behind all p-values. A list sets your own limits, also for `{stars}`:

```python
model.stats(["odds ratio (ci)", "p"]).p_values(stars=[0.1, 0.05, 0.01])
```

### `.show_fit()`: how well the model fits

`.show_fit()` adds a line below the table:

```python
model.show_fit()
```

What it prints depends on the model:

| Model | The line |
|---|---|
| Linear | N, R², adjusted R² |
| Logistic | N, events, area under the ROC curve |
| Cox | N, events |
| MMRM | Subjects, records |
| Others | N |

A list chooses the statistics:

```python
model.show_fit(["n", "aic", "bic"])
```

| Name | Meaning |
|---|---|
| `"n"` | Rows in the model |
| `"events"` | Rows with the event |
| `"r_squared"` | R². For a logistic model the line says "Cox-Snell R²", because it is not the R² of a linear model |
| `"adjusted_r_squared"` | R², adjusted for the number of predictors |
| `"residual_sd"` | Standard deviation of the residuals |
| `"roc_area"` | Area under the ROC curve: 0.5 is chance, 1 is perfect |
| `"aic"`, `"bic"`, `"log_likelihood"` | To compare models of the same data. A smaller AIC or BIC is better |
| `"subjects"`, `"rows_used"` | Subjects and records of an MMRM |

A name that the model does not have raises an error that lists those it has. `.show_fit(False)` removes the line. The
numbers, not rounded, are in `model.tables["fit"]`.

### `.plot()`: the figure

A [forest plot](plot/forest.md) of the same estimates. `favors` explains the two sides of the line:

```python
model.plot(favors=("Lower risk", "Higher risk"))
```

### `.tables`: all parts of the table

The list of all data frames of the model:

```python
model.tables
```

Select one by its name. Its numbers are not rounded:

```python
model.tables["differences"][["level", "reference", "estimate", "conf_low", "conf_high"]]
```

These data frames describe the fit of the model. They have the same columns for all types of model. A
statistic that does not exist for a type is missing:

| Data frame | Column | Meaning |
|---|---|---|
| `"fit"` | `r_squared` | Linear: the proportion of the variance explained by the model. Logistic: the Cox-Snell R squared, "R-Square" in SAS. Its maximum is below 1. The max-rescaled R squared of SAS is not included |
| `"fit"` | `adjusted_r_squared` | Linear only: R squared adjusted for the number of predictors |
| `"fit"` | `residual_sd` | Linear only: residual standard deviation, "Root MSE" in SAS |
| `"fit"` | `roc_area` | Logistic only: area under the ROC curve, "c" in SAS. 0.5 is no better than chance, 1 is perfect discrimination |
| `"tests"` | `sum_of_squares`, `mean_square` | Linear only: type 3 sums of squares, one row for each predictor |
| `"overall test"` | `sum_of_squares`, `mean_square` | Linear only: the rows `all predictors`, `residual` and `total` |
| `"estimates"` | `vif` | Linear only: variance inflation factor. 1 means that a predictor is not correlated with the others. A categorical predictor has one value for all its levels, the generalized factor of Fox and Monette |

```python
linear = ts.model(
    births,
    kind="linear",
    value="birth_weight",
    predictors=["age", "race", "smokes"],
    reference={"race": "White", "smokes": "no"},
)
linear.tables["overall test"]
```

The type 3 sums of squares of the predictors usually do not add up to the model sum of squares, because
each one is adjusted for all other predictors. The rows `residual` and `total` are therefore in
`"overall test"`, as in the analysis of variance table of PROC GLM.

A logistic model also has the Hosmer-Lemeshow test. A small p-value indicates a poor fit:

```python
logistic = ts.model(births, **low, predictors=["age", "race", "smokes"])
logistic.tables["goodness of fit"]
```

The test sorts the rows by the predicted probability and divides them into ten groups, or fewer if many
rows have the same probability. The groups are those of PROC LOGISTIC. `hoslem.test()` in R forms the
groups differently, so its p-value can differ:

```python
logistic.tables["goodness of fit groups"]
```

### `fitted=`: fitted values

`fitted=True` in the call above adds this data frame. `expected` is the fitted value of the row,
here the probability of a low birth weight. `row` counts the rows from 0, after `where`. Rows with a
missing value have no fitted value.

```python
model.tables["fitted"].head(3)
```

To add them to your data, select the rows before the call, and not with `where`:

```python
white = births[births["race"] == "White"].reset_index(drop=True)
fit = ts.model(white, **low, predictors=["age", "smokes"], fitted=True)
white = white.join(fit.tables["fitted"].set_index("row"))
white[["mother", "age", "smokes", "expected", "residual"]].head(3)
```

### A model from `statsmodels`

Pass the fitted model instead of the data. `labels`, `per` and `confidence` still apply.

```python
import statsmodels.formula.api as smf

births["low"] = (births["low_weight"] == "yes").astype(int)
fit = smf.logit("low ~ age + smokes", births).fit(disp=False)
ts.model(fit, labels={"age": "Age (years)", "smokes": "Smokes"}, per={"age": 5})
```

### A model from `lifelines`

This works in the same way, here with 90% intervals:

```python
from lifelines import CoxPHFitter

lung["women"] = (lung["sex"] == "Women").astype(int)
fit = CoxPHFitter().fit(lung[["days", "died", "age", "women"]], "days", "died")
ts.model(fit, labels={"age": "Age (years)", "women": "Women"}, confidence=0.9)
```

With `formula`, text columns work too, and the table shows the reference category. The model
does not contain the data, so the numbers of men and women are unknown and these cells stay
empty:

```python
fit = CoxPHFitter().fit(lung, "days", "died", formula="age + sex")
ts.model(fit)
```

### A model from `ts.stat`

`ts.stat` has the same models as functions:

```python
fit = ts.stat.linear(
    births["birth_weight"], {"smokes": births["smokes"]}, reference={"smokes": "no"}
)
ts.model(fit, means="smokes")
```

### Errors

Each type of model requires its own parameters. The message names the missing one:

```{.python .error}
ts.model(lung, kind="cox", event={"died": 1}, predictors=["age"])
```

A Cox model has no R squared. The message lists what it has:

```{.python .error}
ts.model(
    lung, kind="cox", time="months", event={"died": 1}, predictors=["age"]
).show_fit("r_squared")
```

If most cells of the event column are empty, you must state what they mean:

```{.python .error}
ts.model(adsl, kind="logistic", event={"DTHFL": "Y"}, predictors=["AGE"])
```
