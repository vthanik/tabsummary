{{signature}}

## See also

| | |
|---|---|
| [`Result.compare`](compare.md) | Compare the groups, without other predictors |
| [`Result.p_values`](p_values.md) | Tests |
| [`combine`](combine.md) | Put two models into one table |
| [`plot.forest`](plot/forest.md) | The figure of a model |
| [Models](../guide/models.md) | The guide, with the words explained |

## Parameters

`data`
:   What the model is made from. There are two ways:

    - A table of pandas or Polars, with one row for each person. For `kind="mmrm"` it has one row
      for each visit of a person. A row with an empty value in the outcome or in a predictor is left
      out, and a note counts it.
    - A model that is already fitted with `statsmodels`, `lifelines` or `ts.stat`. The table then
      shows its numbers. With the first two you can add `labels=`, `per=`, `reference=`,
      `confidence=` and `kind=`. With `ts.stat` you can add `labels=` and `means=`.

`kind`
:   The kind of model. It depends on what you want to explain.

    - `"logistic"`: did it happen, yes or no? Needs `event=`. You get odds ratios.
    - `"cox"`: how soon did it happen? Some people are not watched until the event, and the model
      allows for that. Needs `time=` and `event=`. You get hazard ratios.
    - `"linear"`: how large is a number, such as a weight or the change of a score? Needs `value=`.
      You get differences of means.
    - `"mmrm"`: the same, for a number that is measured at several visits. Needs `value=`, `time=`
      and `id=`. You get a difference for each visit. A patient with a missing visit stays in with
      the other visits.
    - `"ordinal"`: which category, if they have an order, such as mild, moderate and severe? Needs
      `value=`. You get one odds ratio for "a higher category".
    - `"poisson"`: how many times did it happen? Needs `value=`, a count, and often `exposure=`. You
      get rate ratios.
    - `"negative binomial"`: the same, if the counts vary a lot from person to person. Adverse
      events and relapses often do. The intervals are then wider and more honest than those of
      `"poisson"`.

    Some kinds have options. Write them as a function, for example
    `kind=ts.logistic(method="firth")`:

    - `method="firth"`, for `ts.logistic`: for rare events, or if nobody in a group had the event.
    - `ci="profile"`, for `ts.logistic`, `ts.cox` and `ts.ordinal`: limits from the likelihood,
      better in small data. The default is `"wald"`.
    - `test="likelihood ratio"`, for `ts.logistic`, `ts.cox`, `ts.ordinal`, `ts.poisson` and
      `ts.negative_binomial`: the test of a whole predictor. You see it after `.p_values()`. The
      default is `"wald"`.
    - `weights="observed"`, for `ts.logistic`, `ts.linear`, `ts.poisson` and `ts.negative_binomial`:
      in an adjusted mean, the other categories count as often as in the data. The default is
      `"equal"`.
    - `ties=`, for `ts.cox`: what to do with events at the same time. `"efron"` is the default, then
      there are `"breslow"` and `"exact"`.
    - `robust=True`, for `ts.cox`: for several rows of one person. Needs `id=`, and does not go
      together with `ci="profile"` or `test="likelihood ratio"`.
    - `scale="pearson"` or `scale="deviance"`, for `ts.poisson`: wider intervals if the counts vary
      too much.
    - `covariance=` and `df=`, for `ts.mmrm`: how the visits of a person go together, and how the
      degrees of freedom are calculated.

    With a fitted model of another package, `kind=` says what its numbers are, if `ts.model` cannot
    see it.

`value`
:   The column with the outcome. For `"linear"`, `"mmrm"`, `"ordinal"`, `"poisson"` and
    `"negative binomial"`.

    - `"linear"` and `"mmrm"`: a number, `value="CHG"`.
    - `"poisson"` and `"negative binomial"`: a count for each person, 0 if there was nothing.
    - `"ordinal"`: the categories. Numbers go from low to high. For texts, say the order in
      `levels=`.

    `value={"stage": "stage of the disease"}` gives the column another name in the notes.

`event`
:   What happened, for `"logistic"` and `"cox"`. The column stands left, and the value that means
    "it happened" stands right.

    - One value: `event={"died": 1}`. In ADaM data `CNSR` is 0 for an event, so write
      `event={"CNSR": 0}`.
    - One of several values: `event={"outcome": ["died", "transplant"]}`.
    - A rule for numbers: `event={"birth_weight": "<2500"}`.

    With two columns, both must be true. A row with another value had no event. If the column has
    only one value and empty cells, see `empty=`.

`time`
:   Two meanings, by the kind of model:

    - `"cox"`: the time to the event, or to the last day on which the person was seen. Any unit
      works, but no time may be below 0.
    - `"mmrm"`: the column with the visit, `time="AVISIT"`.

`predictors`
:   What may explain the outcome. For every kind of model.

    - A list: `predictors=["age", "smokes"]`.
    - A dictionary also gives the text for the table: `{"age": "Age (years)"}`.
    - `"smokes*race"`: both predictors, and also if the effect of one differs by the other. This is
      an interaction. `"smokes:race"` is the interaction without the two predictors, which you
      seldom want.

    A column of numbers has one effect, for one step more. A column of texts has one effect for each
    category, against the reference. To make categories of numbers, name the column in `reference=`
    or `levels=`. A column of 0 and 1 is a number, and its effect is that of 1 against 0.

    All predictors are in the model together, so each effect holds for people who are alike in the
    others. An MMRM shows the groups at each visit, and a note names the other predictors.

`reference`
:   The category that the others are compared with: `reference={"race": "White"}`. The column stands
    left, one of its values right. For every kind of model.

    If you leave it out, it is the first category that the table lists, and
    `False` for a column of `True` and `False`. A number that you name here becomes a category:
    `{"ecog": 0}`.

`per`
:   For how many steps a number shows its effect: `per={"age": 10}` gives the effect of 10 years.
    For every kind of model, and only for predictors that are numbers. The p-value stays the same.
    If you leave it out, it is one step.

`alone`
:   `True` shows two models side by side. "Alone" has one predictor at a time, "Together" has all of
    them. Both use the same rows. If an effect is much smaller in "Together", another predictor
    explains a part of it.

    For every kind but `"mmrm"`, and not with an interaction.

`means`
:   The predictor that also gets adjusted means: `means="TRT01P"`. An adjusted mean is the mean of a
    group if all groups had the same age, the same baseline and so on.

    - `"linear"`: a mean.
    - `"mmrm"`: a mean at each visit. `means="TRT01P"` and `means="TRT01P*AVISIT"` print the same
      table. The second one also compares the visits with each other, in `.tables["differences"]`.
    - `"logistic"`: a percent.
    - `"poisson"` and `"negative binomial"`: a rate for one unit of `exposure=`.
    - `"cox"` and `"ordinal"`: no means. You still get all pairs, see below.

    Every pair of categories is then in `.tables["differences"]`. A number that you name here
    becomes a category.

`strata`
:   Only for `"cox"`. One column, `strata="ecog"`, or several, `strata=["sex", "stage"]`. People are
    compared only with people of the same stratum, and the table shows no effect for it. Use it for
    what the randomization was stratified by, or for a predictor whose effect changes with time.

`exposure`
:   Only for `"poisson"` and `"negative binomial"`: the column that says how long each person was
    watched. The model then compares rates, not counts. The unit is yours. In years you get events
    for one year, in thousands of hours events for 1,000 hours.

    It must be more than 0 in every row. Leave it out only if everybody was watched for the same
    time.

`id`
:   The column that names the person, `id="USUBJID"`.

    - `"mmrm"` needs it, because the visits of one person belong together.
    - `ts.cox(robust=True)` needs it.
    - After [`ts.subject_data`](subject_data.md) it is known, and you do not write it.

`where`
:   Which rows of your data are used: `where={"AVISIT": "Week 24"}`. Several conditions must all be
    true. What you can write:

    - One value: `{"SEX": "F"}`, or one of several: `{"AVISIT": ["Week 16", "Week 24"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"age": ">=65"}`.

    If you leave it out, all rows are used. For `"linear"` you mostly need it if your data have
    several visits, because each person should count once.

`levels`
:   The order and the names of the categories. The name of the column stands first, then one of
    these:

    - A list gives the order: `{"race": ["White", "Black", "Other"]}`. The first one is the
      reference, if `reference=` does not say another.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"smokes": {"Never": "no", "Smoker": "yes"}}`.
    - A list as the value joins values: `{"race": {"White": "White", "Black or other": ["Black",
      "Other"]}}`.

    A row with a value that you do not name is left out of the model. For `"ordinal"`, this is also
    the order of the outcome from low to high.

`empty`
:   Only with `event=`. It says what an empty cell in the column of the event means.

    - `empty="no"`: it did not happen. Typical columns are `DTHFL`, with `Y` for the dead, or the
      reason for stopping.
    - Nothing: nobody knows, so the row is left out. If the column holds only the event and empty
      cells, `ts.model` stops and asks.

`labels`
:   The names of your columns as the reader sees them, in the table and in the notes:
    `labels={"age": "Age (years)"}`. A text in `predictors=` wins over it. You do not need it if
    your table has labels already, in `data.attrs["labels"]`.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `confidence=0.9` gives 90% intervals.
    If you leave it out, it is 0.95. A model of `ts.stat` has its own, so write it there.

`fitted`
:   `True` also keeps what the model expects for each row of your data, with an interval and the
    residual, the outcome minus the expected value. The table looks the same. The numbers are in
    `.tables["fitted"]`. Use it to check the model, for example with a figure. A model of kind
    `"cox"` or `"ordinal"` has no expected value, so `ts.model` stops and says so.

## Examples

`births` are 189 births, `lung` and `liver` are patients with a lung cancer and with a liver
disease. `adsl`, `adqs` and `adae` are the patients, the memory scores and the adverse events of a
public CDISC study. `players` and `injuries` are made up: athletes, and how they got hurt.

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
lung = pd.read_csv("data/lung.csv")
liver = pd.read_csv("data/liver.csv")
adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
adae = pd.read_csv("data/adae.csv")
players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")
```

### `kind="logistic"`: yes or no

`event=` says what happened. An odds ratio above 1 means that it happened more often, and a
confidence interval (CI) without the 1 is a clear sign of it.

```python
ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors=["age", "smokes"],
)
```

### `kind="cox"`: time to an event

`time=` is the time to the death or to the end of the study. A hazard ratio below 1 means that the
event comes later.

```python
ts.model(
    lung,
    kind="cox",
    time="days",
    event={"died": 1},
    predictors=["age", "sex"],
)
```

### `kind="linear"`: a number

`value=` is the column with the number. The table shows the difference to the reference, here in
grams.

```python
ts.model(births, kind="linear", value="birth_weight", predictors=["smokes", "race"])
```

In a trial this is the analysis of covariance (ANCOVA): the change of a score, by treatment and by
the value at baseline. The treatment stands in `adsl`, so start from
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

### `kind="mmrm"`: a number at every visit

An MMRM is one model for all visits of a patient. `time=` is the visit, and `"TRT01P*AVISIT"` lets
the effect differ from visit to visit. `id=` is known here from `efficacy`.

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

### `kind="ordinal"`: categories with an order

The stage of the liver disease goes from 1 to 4. An odds ratio above 1 means a higher stage.

```python
ts.model(liver, kind="ordinal", value="stage", predictors=["sex", "albumin"])
```

If the categories are words, `levels=` gives the order from low to high. `BOR` is the best response
to the treatment, and patients with another value (`NE`, not evaluated) are left out:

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

### `kind="poisson"`: how many times

First count the injuries of each player. A rate ratio of 1.5 means 1.5 times as many.

```python
players["injuries"] = players["player"].map(injuries["player"].value_counts()).fillna(0)

ts.model(players, kind="poisson", value="injuries", predictors=["sport"])
```

### `exposure=`: how long each one was watched

A player who trains more has more time to get hurt. `exposure=` allows for that. Here it is 1,000
hours, so the rate is the number of injuries in 1,000 hours.

```python
players["thousand_hours"] = players["hours"] / 1000
rate = {"value": "injuries", "exposure": "thousand_hours", "predictors": ["sport"]}
ts.model(players, kind="poisson", **rate, means="sport")
```

### `kind="negative binomial"`: counts that vary a lot

Some patients have no adverse event and others have more than 15. That is more than a Poisson model
expects, and its intervals are then too narrow. This model has room for it.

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

### `predictors=`: with your own text

A dictionary gives the text for the table:

```python
low = {"kind": "logistic", "event": {"low_weight": "yes"}}
ts.model(births, **low, predictors={"age": "Age (years)", "smokes": "Smokes"})
```

### `predictors=["A*B"]`: does the effect differ?

A star joins two predictors. The last rows show how much the odds ratio of smoking changes in the
other groups. This is an interaction.

```python
ts.model(births, **low, predictors=["smokes*race"], reference={"race": "White"})
```

### `reference=`: what the others are compared with

Without it the first category is the reference, here `Black`.

```python
ts.model(births, **low, predictors=["race"], reference={"race": "White"})
```

A number that is named here becomes a category:

```python
death = {"kind": "cox", "time": "days", "event": {"died": 1}}
ts.model(
    lung, **death, predictors=["ecog"], reference={"ecog": 0}, where={"ecog": "<=2"}
)
```

### `per=`: the effect of more than one step

One year of age changes little. This is the effect of 10 years:

```python
ts.model(lung, **death, predictors=["age", "sex"], per={"age": 10})
```

### `alone=`: each predictor alone, and all together

The usual table of an article. "Alone" is a model with one predictor.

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

The mean of each category, as if all other predictors were the same. The differences between them
are in `.tables["differences"]`.

```python
weight = {
    "kind": "linear",
    "value": "birth_weight",
    "predictors": ["smokes", "race"],
    "reference": {"race": "White"},
}
ts.model(births, **weight, means="smokes")
```

A logistic model gives a percent, and a model of counts gives a rate:

```python
ts.model(births, **low, predictors=["smokes", "race"], means="smokes")
```

### `strata=`: groups that are not compared

Each ECOG score gets a hazard of its own, and the table does not show it. Only for `kind="cox"`.

```python
ts.model(lung, **death, predictors=["age", "sex"], strata="ecog")
```

Two columns make a stratum of each pair:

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

### `where=`: only some rows

Here only patients of 65 years or more:

```python
ts.model(lung, **death, predictors=["sex"], where={"age": ">=65"})
```

### `levels=`: order, names and joined values

The new name stands first, the value of your data second. A list joins values:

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

### `labels=`: names for your columns

They stand in the table and in the notes:

```python
ts.model(
    lung,
    **death,
    predictors=["age", "sex"],
    labels={"age": "Age (years)", "sex": "Sex", "died": "death"},
)
```

### `empty="no"`: an empty cell means that it did not happen

`DCSREAS` has a text only for patients who stopped. The others finished the study, so for them the
answer is no.

```python
safety.model(
    kind="logistic",
    event={"DCSREAS": "Adverse event"},
    empty="no",
    predictors=["TRT01A"],
    reference={"TRT01A": "Placebo"},
)
```

### `confidence=`: other intervals

`0.95` is the default. This gives intervals of 90%:

```python
ts.model(lung, **death, predictors=["age", "sex"], confidence=0.9)
```

### `id`: several rows of one patient

`adtte` has two rows for each patient, one for the tumour and one for the death. They go together,
and `ts.cox(robust=True)` allows for that. It needs to know who the patient is.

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

`method="firth"` is for rare events. Nobody on placebo fainted, so the usual method has no odds
ratio. This one has, with a wide interval.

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

`ci="profile"` takes the limits from the likelihood, which is better in small data.
`test="likelihood ratio"` does the same for the overall p of `.p_values()`:

```python
profile = ts.logistic(ci="profile", test="likelihood ratio")
small = {"event": {"low_weight": "yes"}, "predictors": ["smokes", "race"]}
ts.model(births, kind=profile, **small).p_values()
```

`weights="observed"`: for the adjusted percent, the other categories count as often as they are in
the data. With `"equal"`, the default, each one counts the same.

```python
as_in_data = ts.logistic(weights="observed")
ts.model(births, kind=as_in_data, **small, means="smokes")
```

### `kind=ts.cox()`: options of a Cox model

`ties=` says what to do if two people have the event at the same time. `"efron"` is the default,
`"breslow"` is what SAS takes if you say nothing, and `"exact"` tries every group that could have
had the event. Here the time is in whole months, so there are many ties.

```python
lung["months"] = (lung["days"] / 30.4).round()
months = {"time": "months", "event": {"died": 1}, "predictors": ["sex"]}
ts.combine(
    {
        ties: ts.model(lung, kind=ts.cox(ties=ties), **months).stats(
            "hazard ratio (ci)"
        )
        for ties in ["efron", "breslow", "exact"]
    },
    beside=True,
)
```

Limits and overall p from the likelihood:

```python
profile = ts.cox(ci="profile", test="likelihood ratio")
ts.model(lung, kind=profile, **months).p_values()
```

### `kind=ts.linear()`: options of a linear model

`weights="observed"` changes the adjusted means, not the differences:

```python
weight["kind"] = ts.linear(weights="observed")
ts.model(births, **weight, means="smokes")
```

### `kind=ts.mmrm()`: options of an MMRM

`covariance=` says how the visits of a patient go together. `"unstructured"` is the default and lets
every pair of visits differ. A smaller AIC means a better fit. The difference is High Dose minus
placebo at week 24.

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

`df=` says how the degrees of freedom are calculated: `"kenward-roger"`, the default,
`"satterthwaite"` or `"between-within"`.

```python
simple = ts.mmrm(covariance="toeplitz", df="satterthwaite")
efficacy.model(adqs, kind=simple, **visits)
```

```python
between = ts.mmrm(df="between-within")
efficacy.model(adqs, kind=between, **visits)
```

### `kind=ts.ordinal()`: options of an ordinal model

`ci=` and `test=` work as in `ts.logistic()`:

```python
profile = ts.ordinal(ci="profile", test="likelihood ratio")
ts.model(liver, kind=profile, value="stage", predictors=["sex", "albumin"]).p_values()
```

### `kind=ts.poisson()`: options of a Poisson model

`scale=` makes the intervals wider if the counts vary more than a Poisson model expects. It takes
`"pearson"` or `"deviance"`, two ways to measure how much more.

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

`test=` and `weights=` work as in `ts.logistic()`:

```python
kind = ts.poisson(test="likelihood ratio", weights="observed")
rate["predictors"] = ["sport", "sex"]
ts.model(players, kind=kind, **rate, means="sport").p_values()
```

### `kind=ts.negative_binomial()`: options of this model

`test=` and `weights=`, as for the Poisson model:

```python
kind = ts.negative_binomial(test="likelihood ratio", weights="observed")
counted["predictors"] = ["TRT01A", "SEX"]
safety.model(kind=kind, **counted, means="TRT01A").p_values()
```

### `.stats()` and `.precision()`: the columns, and how exact they are

One text for each column:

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

### `.p_values()`: one test for each predictor

"Overall p" tests all categories of a predictor together. `"likelihood ratio"` takes another test
than the usual one, `"wald"`.

```python
model.stats(["odds ratio (ci)", "p"]).p_values("likelihood ratio")
```

### `.plot()`: the figure

A forest plot of the same numbers:

```python
model.plot()
```

### `.tables`: everything inside

A model has more numbers than a table shows. This is the list:

```python
model.tables
```

Take one by its name. Nothing in it is rounded:

```python
model.tables["differences"][["level", "reference", "estimate", "conf_low", "conf_high"]]
```

### `fitted=`: the expected value of every row

`fitted=True` in the call above adds this table to the list. `expected` is what the model says for
the row, here the chance of a low birth weight.

```python
model.tables["fitted"].head(3)
```

### A model from `statsmodels`

Give the fitted model instead of the data. `labels=`, `per=` and `confidence=` still work.

```python
import statsmodels.formula.api as smf

births["low"] = (births["low_weight"] == "yes").astype(int)
fit = smf.logit("low ~ age + smokes", births).fit(disp=False)
ts.model(fit, labels={"age": "Age (years)", "smokes": "Smokes"}, per={"age": 5})
```

### A model from `lifelines`

It works in the same way. Here with 90% intervals:

```python
from lifelines import CoxPHFitter

lung["women"] = (lung["sex"] == "Women").astype(int)
fit = CoxPHFitter().fit(lung[["days", "died", "age", "women"]], "days", "died")
ts.model(fit, labels={"age": "Age (years)", "women": "Women"}, confidence=0.9)
```

With `formula=` a column of texts works too, and the table shows the reference. The model does not
keep your data, so nobody can count the men and the women again, and these cells stay blank:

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

### When something is wrong

Each kind needs its own words. The message says which one is missing:

```{.python .error}
ts.model(lung, kind="cox", event={"died": 1}, predictors=["age"])
```

A reference that is not in your data stops too:

```{.python .error}
ts.model(births, **low, predictors=["race"], reference={"race": "Asian"})
```

If the event column is empty for most rows, `ts.model` does not guess what that means:

```{.python .error}
ts.model(adsl, kind="logistic", event={"DTHFL": "Y"}, predictors=["AGE"])
```
