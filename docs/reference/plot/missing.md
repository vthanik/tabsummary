{{signature}}

## See also

| | |
|---|---|
| [`summary`](../summary.md) | A table that also counts the missing values of each column |
| [`plot.upset`](upset.md) | The same idea for sets, such as adverse events |
| [Flow, sets and gaps](../../guide/figures/flow.md) | The guide to it |

## Parameters

`data`
:   The table to look at, from pandas or Polars. Without `time=` it has one row for each patient,
    and with `time=` one row for each patient and visit. `id=` names the patient.

    With [`ts.subject_data`](../subject_data.md), a patient without any row counts as missing.

`value`
:   Which values you want to look at.

    - Nothing: all columns of the table that have a gap. The others are left out, and a note counts
      them.
    - A list of columns: `value=["cholesterol", "triglycerides"]`. These are shown even without a
      gap.
    - One column, `value="AVAL"`, together with `time=`.

    Only empty cells are missing. A code such as 999 or a text "Unknown" is a value for the figure.
    Make such cells empty first.

`time`
:   The column with the visit, `time="AVISIT"`. The visits stand side by side, and each one is dark
    if the patient has no value there. A visit without a row counts as missing too.

    `value=` must then name one column. Choose the visits with `levels=`. The notes also say how
    many patients have no value from some visit on, which usually means that they left the study.

`most`
:   How many patterns get their own row. The most common pattern stands first. All rarer ones share
    the last row, which says how many they are: `most=3`.

## Examples

`liver` has one row for each of 312 patients with a liver disease. `advs` has the blood pressure of
a public CDISC study, with one row for each patient and visit.

```python
import pandas as pd
import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")
adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
```

### All columns of a table

Each row is a pattern: a dark cell says that these patients have no value. At the right stands how
many patients share the pattern, and below stands how many percent have no value in the column.
Columns without a gap are left out.

```python
ts.plot.missing(liver, id="patient")
```

### `value=`: only some columns

The same two values are often missing together:

```python
ts.plot.missing(liver, value=["cholesterol", "triglycerides"], id="patient")
```

### `time=`: one value at each visit

Name one column in `value=`, and the column with the visits in `time=`. A patient without a row at a
visit counts as missing:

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

### `by=`: count the groups separately

A question for every trial: do more patients leave in one group than in the other?

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
safety.plot.missing(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    labels={"AVISIT": "Visit", "AVAL": "Systolic blood pressure"},
)
```

`total=True` and `pool=` add a column for joined groups:

```python
safety.plot.missing(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total=True,
)
```

### `levels=`: choose the visits

Your name stands first, and the value of the data second:

```python
safety.plot.missing(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    levels={"AVISIT": {"Start": "Baseline", "Week 8": "Week 8", "End": "Week 24"}},
)
```

### `most=`: only the common patterns

Without it, 15 patterns get a row. The rarer ones share the last row:

```python
ts.plot.missing(liver, id="patient", most=3)
```

### `labels=`: names of the columns

`by=` works here too, with a column of the same table:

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

[All words that figures share](index.md#words-of-all-figures)

### The numbers

`missing` names the columns without a value:

```python
figure = ts.plot.missing(liver, id="patient")
figure.numbers.head(5)
```

### When something is wrong

A patient with several rows needs `time=`:

```{.python .error}
ts.plot.missing(advs, "AVAL", id="USUBJID", where={"PARAMCD": "SYSBP"})
```

If nothing is missing, there is nothing to draw:

```{.python .error}
ts.plot.missing(liver[["patient", "age", "sex"]], id="patient")
```
