# Programs for the usual tables

Each program uses these data and subjects. Replace the files and the columns with those of the user.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
```

## Baseline characteristics of a trial

```python
table = safety.summary(
    {"AGE": "Age (years)", "AGEGR1": "Age group", "SEX": "Sex", "RACE": "Race"},
    levels={"SEX": {"Women": "F", "Men": "M"}},
).stats(["n", "mean (sd)", "median", "min, max"])
```

## Table 1 of an article

One data frame, one row for each person, with p-values:

```python
lung = pd.read_csv("data/lung.csv")
table = (
    ts.summary(
        lung,
        {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
        by="sex",
        flags={"ECOG 2 or more": {"ecog": ">=2"}},
    )
    .stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)"})
    .precision(percent=".0%", p=".2f")
    .p_values()
)
```

For standardized differences, add `.compare("Men", "standardized difference")` before `.p_values()`.

## Overview of adverse events

Each row is a condition on the events. `{}` counts every subject with an event:

```python
table = safety.counts(
    adae,
    where={"TRTEMFL": "Y"},
    flags={
        "Any adverse event": {},
        "Severe": {"AESEV": "SEVERE"},
        "Serious": {"AESER": "Y"},
        "Fatal": {"AEOUT": "FATAL"},
    },
)
```

## Adverse events by class and term

```python
table = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="5%",
)
```

## Adverse events by highest severity

Each subject is counted once for each term, at the highest severity. `levels` gives the order, the lowest first:

```python
table = safety.counts(
    adae,
    {"AEDECOD": "Preferred term", "AESEV": "Severity"},
    where={"TRTEMFL": "Y"},
    highest="AESEV",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    at_least="10%",
)
```

`across="levels"` puts the severities in columns. For grades with numbers, the order is known, and `levels` can
combine them: `{"Grade 3 or higher": [3, 4, 5]}`. With the levels in columns, `total={"first column": "N"}` adds a column
with the number of subjects that are 100% in the row, for example those with a value of a laboratory test.

## Disposition

The subjects are the events here, so give them twice:

```python
table = safety.counts(
    adsl,
    {"EOSSTT": "Status", "DCSREAS": "Reason"},
    levels={"EOSSTT": {"Completed": "COMPLETED", "Discontinued": "DISCONTINUED"}},
)
```

## Adverse events compared with placebo

```python
table = (
    safety.counts(
        adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y"}, at_least="10%"
    )
    .compare("Placebo", groups=["High Dose"])
    .p_values("fisher")
)
```

## Laboratory values by visit

```python
table = safety.over_time(
    adlb,
    {"AVAL": "Value", "CHG": "Change from baseline"},
    time="AVISIT",
    within="PARAM",
    levels={"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]},
).stats(["n", "mean (sd)"])
```

One table for each test, each on a new page:

```python
import tabreport as tr

reports = []
for test in adlb["PARAM"].unique():
    part = safety.over_time(
        adlb, {"AVAL": "Value"}, time="AVISIT", where={"PARAM": test}
    )
    reports.append(tr.Report(part).title("Laboratory values by visit", test))
tr.save(reports, "laboratory.pdf")
```

## A value above a limit at any visit

`percent_of="PARAMCD"` counts only the subjects with a value of this test. Without it, a subject who was never
measured counts as a subject below the limit:

```python
adeg = pd.read_csv("data/adeg.csv")
table = (
    safety.counts(
        adeg,
        flags={"QTcF above 450 ms": {"PARAMCD": "QTCF", "AVAL": ">450"}},
        where={"AVISITN": ">1"},
        percent_of="PARAMCD",
    )
    .compare("Placebo")
    .stats("n/N (%)")
)
```

## Shift from baseline

Rows are the baseline, columns the later visit:

```python
table = safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 24"},
    within="PARAM",
    where={"AVISIT": "Week 24"},
    levels={
        "BNRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"},
        "ANRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"},
    },
)
```

## Change from baseline, adjusted (ANCOVA)

```python
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
table = (
    efficacy.over_time(
        adqs,
        {"CHG": "Change from baseline"},
        time="AVISIT",
        levels={"AVISIT": ["Week 24"]},
    )
    .stats(["n", "mean (sd)"])
    .compare("Placebo", adjust=["BASE", "SITEGR1"])
    .p_values()
)
```

## Change from baseline, all visits in one model (MMRM)

Use the visits after baseline only. Without `TRT01P*AVISIT` the model has one difference for all visits together:

```python
table = efficacy.model(
    adqs,
    kind="mmrm",
    value="CHG",
    time="AVISIT",
    where={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    predictors=["TRT01P*AVISIT", "BASE*AVISIT", "SITEGR1"],
    reference={"TRT01P": "Placebo"},
    means="TRT01P",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
)
```

## Time to event

`event` is the value that means the event happened. In ADaM data that is `CNSR` 0:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
trial = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
table = (
    trial.survival(
        adtte,
        time={"AVAL": "Survival (months)"},
        event={"CNSR": 0},
        where={"PARAMCD": "OS"},
        at=[12, 24],
    )
    .compare("Chemotherapy", strata=["STAGE"])
    .p_values()
)
```

## Response rate

```python
table = trial.summary(flags={"Objective response": {"BOR": ["CR", "PR"]}}).stats(
    categories="n (%) (ci)"
)
```

## Regression

`kind` is `"linear"`, `"logistic"`, `"cox"`, `"poisson"`, `"negative binomial"`, `"ordinal"` or `"mmrm"`:

```python
table = ts.model(
    lung,
    kind="cox",
    time="days",
    event={"died": 1},
    predictors={"age": "Age (years)", "sex": "Sex", "ecog": "ECOG score"},
    reference={"sex": "Men"},
    per={"age": 10},
)
```

Odds ratios of each predictor alone (crude) beside those of the whole model (adjusted), with `alone=True`:

```python
births = pd.read_csv("data/births.csv")
table = ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors={"age": "Age (years)", "race": "Race", "smokes": "Smoker"},
    reference={"race": "White", "smokes": "no"},
    alone=True,
)
```

## Several parts in one table

```python
table = ts.combine(
    {
        "Demographics": safety.summary({"AGE": "Age (years)", "SEX": "Sex"}),
        "Exposure": safety.summary({"TRTDURD": "Days on treatment"}),
    }
)
```

## One table for each group of subjects

```python
reports = []
for sex, subjects in safety.split_by("SEX").items():
    part = subjects.summary({"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"})
    reports.append(tr.Report(part).title("Baseline characteristics", f"Sex: {sex}"))
tr.save(reports, "by-sex.pdf")
```
