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

The data come from a public CDISC study. `adsl` has one row for each subject, and `adlb` one row
for each laboratory value.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
labs = safety.over_time(
    adlb,
    {"AVAL": "Value"},
    time="AVISIT",
    within="PARAM",
    at=["Baseline", "Week 24"],
).stats(["n", "mean (sd)"])
```

### One empty row after each parameter

```python
labs.blank_lines()
```

### One empty row after each visit

```python
labs.blank_lines(2)
```

### With labels in columns

```python
labs.headings("column", names=["Parameter", "Visit", "Statistic"]).blank_lines()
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
labs.blank_lines("AVISIT")
```
