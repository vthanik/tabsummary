{{signature}}

## See also

| | |
|---|---|
| [`summary`](../summary.md) | Descriptive statistics of the subjects |
| [`plot.upset`](upset.md) | Overlap of many sets |
| [Patient flow, overlap and missing data](../../guide/figures/flow.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject or, with `time`, one row for each subject and visit.
    After [`ts.subject_data`](../subject_data.md), a subject without any row counts as missing.

`value`
:   Columns to check. Only empty cells are missing, not codes such as 999 or `Unknown`.

    - Left out: all columns with missing values. A note counts the others.
    - One column, together with `time`, for example `value="AVAL"`.
    - A list of columns, for example `value=["cholesterol", "triglycerides"]`. They are shown even if
      no value is missing.

`time`
:   Column with the visit, for example `time="AVISIT"`. The figure then shows at which visits the value
    is missing; a visit without a row counts as missing. Requires a single column in `value`. Select
    the visits with `levels`. A note counts the subjects without any value from some visit on, who
    usually left the study. Subjects without a value at any visit are part of this number.

`most`
:   Number of patterns with a row of their own, the most common first: `most=3`. The others share
    the last row, which gives their number. Default: 15.

## Examples

`liver` has one row for each of 312 subjects with a liver disease. The other data come
from a public CDISC study, except the ECG data, which are simulated. They have one row for each subject, test
and visit: `advs` the vital signs, `adlb` the laboratory tests, `adeg` the QTcF interval of the ECG, and
`adqs` a cognitive score.

```python
import pandas as pd
import tabsummary as ts

liver = pd.read_csv("data/liver.csv")
adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
adlb = pd.read_csv("data/adlb.csv")
adeg = pd.read_csv("data/adeg.csv")
adqs = pd.read_csv("data/adqs.csv")
```

### All columns of a table

Each row is a pattern. A dark cell means that the value is missing. The number of subjects with
the pattern is on the right, and the percent of missing values of each column is below. Columns
without missing values are left out.

```python
ts.plot.missing(liver, id="patient")
```

### `value=`: select columns

`value` selects the columns. The values of these two are often missing together:

```python
ts.plot.missing(liver, value=["cholesterol", "triglycerides"], id="patient")
```

### `time=`: one value at each visit

Set one column in `value`, and the column with the visits in `time`. A subject without a row at
a visit counts as missing:

```python
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
everybody.plot.missing(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    labels={"AVISIT": "Visit", "AVAL": "Systolic blood pressure"},
)
```

### `by=`: count within each group

Each group has its own column at the right, with the percent of its subjects. The rows `Missing (%)`
below show how the missing values increase from visit to visit. At week 24, 31.4% are missing with
placebo and 71.9% with the low dose:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
safety.plot.missing(
    adeg, "AVAL", time="AVISIT", labels={"AVISIT": "Visit", "AVAL": "QTcF interval"}
)
```

In the next figure, a row with only dark cells stands for subjects who never had the test. The note
counts them as missing from one visit onward. `total=True` and `pool` add columns for combined groups:

```python
safety.plot.missing(
    adqs,
    "AVAL",
    time="AVISIT",
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total=True,
    labels={"AVISIT": "Visit", "AVAL": "ADAS-Cog (11)"},
)
```

### `levels=`: choose the visits

The key is the new name, and the value the one in the data:

```python
safety.plot.missing(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "BILI"},
    labels={"AVISIT": "Visit", "AVAL": "Bilirubin"},
    levels={"AVISIT": {"Start": "Baseline", "Week 8": "Week 8", "End": "Week 24"}},
)
```

### `most=`: frequent patterns only

By default, 15 patterns have their own row. The rarer ones are combined in the last row:

```python
ts.plot.missing(liver, id="patient", most=3)
```

### `labels=`: label the columns

`by` accepts a column of the same data frame:

```python
ts.plot.missing(
    liver,
    ["cholesterol", "copper", "triglycerides", "platelets"],
    id="patient",
    by="treatment",
    labels={
        "cholesterol": "Cholesterol",
        "copper": "Copper in urine",
        "triglycerides": "Triglycerides",
        "platelets": "Platelets",
    },
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Get the numbers

In the result, the column `missing` lists the columns without a value:

```python
figure = ts.plot.missing(liver, id="patient")
figure.numbers.head(5)
```

### Errors

A subject with several rows requires `time`:

```{.python .error}
ts.plot.missing(advs, "AVAL", id="USUBJID", where={"PARAMCD": "SYSBP"})
```

Data without missing values:

```{.python .error}
ts.plot.missing(liver[["patient", "age", "sex"]], id="patient")
```
