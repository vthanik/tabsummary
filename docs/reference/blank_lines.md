{{signature}}

## See also

| | |
|---|---|
| [`Result.headings`](headings.md) | The names in columns of their own |
| [The look of a table](../guide/style.md) | Fonts, lines and colors |

## Parameters

`levels`
:   How many levels of headings get an empty line.

    - `1`: between the outer groups, for example between two laboratory tests.
    - `2`: also between the groups inside them, for example between two visits of one test.
    - `0`: none. Every table starts like this. Write it to take back an earlier
      `.blank_lines()`.

    The empty lines are only in what you see and in the files. `.frame` and `.numbers` do not
    have them.

## Examples

The data are from a public CDISC study: one row for each patient in `adsl`, one row for each
measurement in `advs`.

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

### After each test

```python
vitals.blank_lines()
```

### After each visit too

```python
vitals.blank_lines(2)
```

### With the names in columns

```python
vitals.headings("column", names=["Parameter", "Visit", "Statistic"]).blank_lines()
```

### All tables of a study, but not this one

```python
study = safety.blank_lines()
study.summary(["AGE", "SEX"])
```

```python
study.summary(["AGE", "SEX"]).blank_lines(0)
```

### When something is wrong

```{.python .error}
vitals.blank_lines("AVISIT")
```
