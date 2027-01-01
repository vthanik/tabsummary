# Programs for the usual tables

Each program uses these data and subjects. Replace the files and the columns with those of the user. `print(table)` shows
the table, and `table.save("table.pdf", "table.docx", "table.rtf", "table.xlsx")` writes the files.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"SEX": {"Women": "F", "Men": "M"}},
    labels={
        "AGE": "Age (years)",
        "AGEGR1": "Age group",
        "SEX": "Sex",
        "RACE": "Race",
        "AEBODSYS": "System organ class",
        "AEDECOD": "Preferred term",
        "PARAM": "Test",
        "AVISIT": "Visit",
    },
)
```

## Baseline characteristics of a trial

```python
table = (
    safety.table(total="All patients")
    .add_summary("AGE", stats=["n", "mean (sd)", "median", "min, max"])
    .add_count("AGEGR1", "SEX", "RACE")
)
```

A subject without a value gets the row "Missing". `percent_of="non-missing"` takes these subjects out of the 100%.
The table says nothing about missing numbers, such as an age, unless you ask: `stats=["mean (sd)", "missing"]`. A step
can have its own `percent_of` and `where`, and `each="row"` gives a p-value to each value of a column:

```python
table = (
    safety.table(labels={"TRTDURD": "Days on treatment, completed"})
    .add_count("RACE", percent_of="non-missing")
    .add_summary("TRTDURD", stats="median (min, max)", where={"EOSSTT": "COMPLETED"})
    .add_comparison("p-value", each="row", tests={"RACE": "fisher"})
)
```

## Table 1 of an article

One data frame, one row for each person, with p-values:

```python
lung = pd.read_csv("data/lung.csv")
table = (
    ts.table(
        lung,
        id="patient",
        columns="sex",
        labels={"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
    )
    .add_summary("age", stats="mean (sd)")
    .add_summary("weight_loss", stats="median (q1, q3)")
    .add_count(label="ECOG 2 or more", where={"ecog": ">=2"})
    .precision(percent=".0f", p=".2f")
    .add_comparison("p-value", tests={"age": "t test", "ECOG 2 or more": "fisher"})
    .theme("journal")
)
```

For a randomized trial, `.add_comparison("standardized difference", to="Placebo")` is often asked for in place of
p-values.

## Overview of adverse events

Each row is a condition on the events. Without `where`, the row counts every subject with an event:

```python
table = (
    safety.table(adae, where={"TRTEMFL": "Y"})
    .add_count(
        rows={
            "Any adverse event": {},
            "Severe": {"AESEV": "SEVERE"},
            "Serious": {"AESER": "Y"},
            "Fatal": {"AEOUT": "FATAL"},
        }
    )
    .add_footnote("Coded as severe by the investigator.", rows="Severe")
)
```

## Adverse events by class and term

```python
table = (
    safety.table(adae, where={"TRTEMFL": "Y"})
    .add_count(label="Any adverse event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="5%", sort="frequency")
)
```

`at_least` is a rule for the last column, the terms. Subjects and events side by side:

```python
table = safety.table(
    adae, columns=["TRT01A", "statistics"], where={"TRTEMFL": "Y"}
).add_count("AEDECOD", stats=["n (%)", "events"], at_least="10%", sort="High Dose")
```

An event that only some subjects can have needs its own 100%. Write the text of the row, and who can have it:

```python
prostate = ["Benign prostatic hyperplasia", "Prostate cancer"]
table = safety.table(adae, where={"AEDECOD": prostate}).add_count(
    "AEDECOD", at_risk={name: {"SEX": "M"} for name in prostate}
)
```

## Adverse events by highest severity

Each subject is counted once in each row, at the highest severity. For a text, list the values, the lowest first:

```python
table = (
    safety.table(
        adae,
        where={"TRTEMFL": "Y"},
        per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]},
        levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
        labels={"AESEV": "Severity"},
    )
    .add_count("AESEV")
    .add_count("AESEV", inside="AEDECOD", at_least="10%")
)
```

## Grades in the columns, a page for each treatment

`levels` can combine grades and add a total:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
cancer_ae = pd.read_csv("data/cancer_adae.csv")
trial = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"], "SEX": {"Women": "F", "Men": "M"}},
    labels={"TRT01P": "Treatment", "SEX": "Sex", "STAGE": "Stage"},
)
table = (
    trial.table(
        cancer_ae,
        columns="AETOXGR",
        pages="TRT01P",
        per_subject={"AETOXGR": "highest"},
        levels={"AETOXGR": {"Grade 1-2": [1, 2], "Grade 3-5": [3, 4, 5], "Any": [1, 2, 3, 4, 5]}},
        labels={"AETOXGR": "Highest grade", "AEDECOD": "Preferred term"},
    )
    .add_count(label="Any adverse event")
    .add_count("AEDECOD", sort="frequency")
)
```

## Adverse events compared with placebo

```python
table = (
    safety.table(adae, where={"TRTEMFL": "Y"})
    .add_count("AEDECOD", at_least="10%")
    .add_comparison("difference (ci)", "p-value", to="Placebo", groups="High Dose", tests="fisher")
)
```

## Rates per 100 patient-years

`count="subjects"` counts the first event of each subject, and `until` ends the time at risk on that day.
`count="events"` counts all events:

```python
at_risk = {
    "count": "subjects",
    "time": "TRTDURD",
    "time_unit": "days",
    "until": "ASTDY",
    "per": "100 years",
}
table = (
    safety.table(adae, columns=["TRT01A", "statistics"], where={"TRTEMFL": "Y"})
    .add_rate(label="Severe", where={"AESEV": "SEVERE"}, stats=["n", "rate (ci)"], **at_risk)
    .add_rate(
        "AEDECOD", stats=["n", "rate (ci)"], at_least="12%", sort="frequency", **at_risk
    )
)
```

## Disposition

```python
stopped = {"EOSSTT": "DISCONTINUED"}
table = (
    safety.table()
    .add_count(label="Completed", where={"EOSSTT": "COMPLETED"})
    .add_count(label="Discontinued", where=stopped)
    .add_part("Reason for discontinuation")
    .add_count("DCSREAS", label="", where=stopped, sort="frequency")
)
```

## Laboratory values by visit

```python
table = safety.table(
    adlb,
    sections=["PARAM", "AVISIT"],
    levels={"AVISIT": "AVISITN"},  # this column has the order of the visits
    labels={"AVAL": "Value", "CHG": "Change from baseline"},
).add_summary("AVAL", "CHG", stats=["n", "mean (sd)"])
```

Value and change side by side, one test on each page:

```python
table = (
    safety.table(
        adlb,
        columns=["TRT01A", "variables"],
        pages="PARAM",
        sections="AVISIT",
        levels={"AVISIT": "AVISITN"},
        labels={"AVAL": "Value", "CHG": "Change"},
    )
    .add_summary("AVAL", "CHG", stats=["n", "mean (sd)"])
    .title("Table 14.3.4.1", "{PARAM}")
    .section_headings("column")
    .row_labels("Statistic")
    .page_breaks(
        column_groups=[["Placebo", "Low Dose"], ["High Dose"]],
        repeat_columns=["Visit", "Statistic"],
        keep_together="AVISIT",
    )
)
```

`{PARAM}` in the title prints the test of the page. `column_groups` names the columns of each page, for a table that is
too wide, and `repeat_columns` those that stand on all of them. Without `repeat_columns`, these are the row labels.

## A value above a limit at any visit

With `percent_of="with a record"`, only subjects with a value of this test count. Without it, a subject who was never
measured counts as a subject below the limit:

```python
adeg = pd.read_csv("data/adeg.csv")
table = (
    safety.table(
        adeg,
        where={"PARAMCD": "QTCF", "AVISITN": ">1"},
        percent_of="with a record",
    )
    .add_count(label="QTcF above 450 ms", where={"AVAL": ">450"}, stats="n/N (%)")
    .add_comparison("difference (ci)", to="Placebo")
)
```

Classes of a number come from `levels`:

```python
table = safety.table(
    adeg,
    sections="AVISIT",
    where={"PARAMCD": "QTCF"},
    percent_of="non-missing",
    levels={
        "AVISIT": "AVISITN",
        "AVAL": {"450 ms or less": "<=450", "451 to 480 ms": ">450, <=480", "Above 480 ms": ">480"},
    },
    labels={"AVAL": "QTcF"},
).add_count("AVAL")
```

## Shift from baseline

Rows are the baseline, columns the highest later value:

```python
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
table = safety.table(
    adlb,
    columns=["TRT01A", "ANRIND"],
    sections="PARAM",
    where={"AVISITN": ">1"},
    per_subject={"ANRIND": ["LOW", "NORMAL", "HIGH"]},
    levels={"BNRIND": order, "ANRIND": order},
    labels={"BNRIND": "Baseline", "ANRIND": "Highest value after baseline"},
).add_count("BNRIND")
```

`percent_of="BNRIND"` gives the percentages of the subjects with the same baseline.

## Change from baseline, adjusted (ANCOVA)

```python
adqs = pd.read_csv("data/adqs.csv")
visits = ["Week 8", "Week 16", "Week 24"]
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"], "AVISIT": visits},
    labels={"CHG": "Change from baseline", "BASE": "baseline score", "AVISIT": "Visit"},
)
table = (
    efficacy.table(adqs, sections="AVISIT")
    .add_summary("CHG", stats=["n", "mean (sd)"])
    .add_comparison(
        "adjusted mean (se)", "difference (ci)", "p-value",
        to="Placebo", covariates=["BASE", "SITEGR1"], correct_for="holm",
    )
)
```

## Change from baseline, all visits in one model (MMRM)

Use the visits after baseline only. Without `TRT01P*AVISIT` the model has one difference for all visits together:

```python
table = efficacy.table(adqs, where={"AVISIT": visits}).add_model(
    "mmrm",
    value="CHG",
    time="AVISIT",
    predictors=["TRT01P*AVISIT", "BASE*AVISIT", "SITEGR1"],
    classes=["TRT01P", "AVISIT", "SITEGR1"],
    reference={"TRT01P": "Placebo"},
    show=["TRT01P"],
    stats=["n", "mean (se)", "estimate (ci)", "p-value"],
)
```

The covariance is unstructured, with Kenward-Roger degrees of freedom. If the analysis plan names others, write them:
`options={"covariance": "ar(1)", "df": "satterthwaite"}`.

## Time to event

`event` is the value that means the event happened. In ADaM data that is `CNSR` 0. `at` adds the percentage without the
event at these times:

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
table = (
    trial.table(adtte, where={"PARAMCD": "OS"}, labels={"AVAL": "Overall survival"})
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, at=[12, 24])
    .add_comparison("hazard ratio (ci)", "p-value", to="Chemotherapy", strata=["STAGE"])
)
```

Data in days, printed in months:

```python
table = ts.table(lung, id="patient", columns="sex", labels={"days": "Survival"}).add_survival(
    time="days",
    time_unit="days",
    show_in="months",
    event={"died": 1},
    at="every 6",
    stats=["events (%)", "median (ci)", "event-free (ci)", "at risk"],
)
```

## Treatment effect in subgroups

```python
table = (
    trial.table(
        adtte,
        where={"PARAMCD": "OS"},
        subgroups=["SEX", "STAGE"],
        labels={"AVAL": "Overall survival"},
    )
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, stats="events/n")
    .add_comparison("hazard ratio (ci)", "interaction p-value", to="Chemotherapy")
)
```

The same words work with `.add_count()` and `"difference (ci)"`. For the forest plot see `figures.md`.

## Response rate

```python
table = (
    trial.table()
    .add_count(label="Objective response", where={"BOR": ["CR", "PR"]}, stats="n (%) (ci)")
    .add_comparison("odds ratio (ci)", "p-value", to="Chemotherapy", strata=["STAGE"])
)
```

## Regression

The kind is `"linear"`, `"logistic"`, `"ordinal"`, `"poisson"`, `"negative binomial"`, `"cox"` or `"mmrm"`. Name each
predictor with categories in `classes`, and its category to compare with in `reference`. The estimate of a number
belongs to an increase of 1, so divide the column first to get that of 10 years. A table with a model holds models only:

```python
lung["age_10"] = lung["age"] / 10
table = ts.table(
    lung, id="patient", labels={"age_10": "Age, per 10 years", "sex": "Sex", "ecog": "ECOG score"}
).add_model(
    "cox",
    time="days",
    event={"died": 1},
    predictors=["age_10", "sex", "ecog"],
    classes=["sex"],
    reference={"sex": "Men"},
)
```

Each predictor alone (unadjusted), then all of them in one model (adjusted):

```python
births = pd.read_csv("data/births.csv")
model = {
    "event": {"low_weight": "yes"},
    "predictors": ["age", "smokes"],
    "classes": ["smokes"],
    "reference": {"smokes": "no"},
}
table = (
    ts.table(births, id="mother", labels={"age": "Age (years)", "smokes": "Smoker"})
    .add_part("Unadjusted")
    .add_model("logistic", separate=True, **model)
    .add_part("Adjusted")
    .add_model("logistic", **model)
)
```

Several outcomes in one call: `value=["AUC", "CMAX"]`. The headings come from `labels` of the table.

## Crossover trial

The data have one row for each subject and treatment. The comparison needs a paired test:

```python
crossover = pd.read_csv("data/crossover.csv")
volunteers = ts.subject_data(crossover, id="SUBJECT", by="TREATMENT", crossover=True)
table = (
    volunteers.table(labels={"AUC": "AUC (h*ng/mL)"})
    .add_summary("AUC", stats="mean (sd)")
    .add_comparison("difference (ci)", "p-value", to="Reference", tests="paired t test")
)
```

The ratio of geometric means from a model with subject, period and treatment:

```python
table = ts.table(crossover, id="SUBJECT").add_model(
    "linear",
    value="AUC",
    predictors=["SUBJECT", "PERIOD", "TREATMENT"],
    classes=["SUBJECT", "PERIOD", "TREATMENT"],
    reference={"TREATMENT": "Reference"},
    show=["TREATMENT"],
    log=True,
    label="Treatment",
    stats=["mean (90% ci)", "estimate (90% ci)"],
)
```

## Several parts in one table

`data` gives a part its own records. It starts without the filter of the table:

```python
table = (
    safety.table(
        levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
        labels={"AESEV": "severity", "AVAL": "Value"},
    )
    .add_part("Demographics")
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .add_part("Safety", data=adae, where={"TRTEMFL": "Y"})
    .add_count(label="Any adverse event")
    .add_part(
        "Highest severity",
        data=adae,
        where={"TRTEMFL": "Y"},
        per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]},
    )
    .add_count("AESEV", label="")
    .add_part("Liver tests at week 24", data=adlb, where={"AVISIT": "Week 24"}, sections="PARAM")
    .add_summary("AVAL", stats="mean (sd)")
)
```

## Numbers that another program calculated

One row of the frame for each cell. `stats` has the names of its columns in braces:

```python
results = pd.DataFrame(
    {
        "quartile": ["Median", "Q3"] * 2,
        "arm": ["Drug", "Drug", "Placebo", "Placebo"],
        "estimate": [9.8, 17.2, 6.4, 11.8],
        "low": [8.1, 14.0, 5.1, 9.9],
        "high": [11.6, 21.5, 7.9, 14.4],
    }
)
table = ts.table().add_numbers(
    results,
    rows="quartile",
    columns="arm",
    stats="{estimate:.1f} ({low:.1f}, {high:.1f})",
)
```

## A listing

A listing shows the data and calculates nothing. `tabreport` lays it out:

```python
import tabreport as tr

severe = adae[adae["AESEV"] == "SEVERE"].sort_values(["USUBJID", "ASTDY"])
table = (
    tr.Report(severe, sections="USUBJID")
    .section_headings("column")
    .column_headings({"USUBJID": "Patient", "AEDECOD": "Adverse event", "ASTDY": "First day"})
    .page_breaks(keep_together="USUBJID")
    .title("Listing 16.2.7", "Severe adverse events")
)
```
