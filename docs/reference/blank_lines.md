{{signature}}

## See also

| | |
|---|---|
| [`Result.headings`](headings.md) | Set where the labels of parameters and visits are placed |
| [Apply a house style](../guide/style.md) | User guide |

## Parameters

`levels`
:   Number of heading levels after which an empty row is added.

    - `1`: after each outer block, for example each laboratory test.
    - `2`: also after each block within it, for example each visit.
    - `"rows"`: between all rows, for a list without blocks.
    - `0`: none. This is how every table starts. Use it to undo an earlier `.blank_lines()`.

    The empty rows appear in the printed table and in files, not in `.frame` and `.numbers`.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `advs` one row
for each measurement.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
vitals = safety.over_time(
    advs,
    {"AVAL": "Value"},
    time="AVISIT",
    within="PARAM",
    where={"PARAMCD": ["SYSBP", "DIABP"], "AVISIT": ["Baseline", "Week 8", "Week 24"]},
).stats(["n", "mean (sd)"])
```

### One empty row after each parameter

```python
vitals.blank_lines()
```

### One empty row after each visit

```python
vitals.blank_lines(2)
```

### With labels in columns

```python
vitals.headings("column", names=["Parameter", "Visit", "Statistic"]).blank_lines()
```

### All tables of a study except one

```python
study = safety.blank_lines()
study.summary(["AGE", "SEX"])
```

```python
study.summary(["AGE", "SEX"]).blank_lines(0)
```

### Errors

```{.python .error}
vitals.blank_lines("AVISIT")
```
