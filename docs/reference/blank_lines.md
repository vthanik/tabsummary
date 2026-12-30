{{signature}}

## See also

| | |
|---|---|
| [`Result.headings`](headings.md) | Set where the labels of parameters and visits are placed |
| [Apply a house style](../guide/style.md) | User guide |

## Parameters

`after`
:   Column of your data, for example `"AVISIT"`: an empty row is added after each of its blocks, and
    after each block around them.

    - `True`, the default: after each outer block, whatever its column. A table without blocks does not
      change, and a warning says so. Use `every` for it.
    - `False`: no empty rows. This is how every table starts. Use it to undo an earlier `.blank_lines()`.

`every`
:   Number of rows: `every=5` adds an empty row after every 5 rows, and `every=1` between all rows. The
    count starts again in each block, and an empty row stands between two blocks. Headings do not count.
    Write a column or `every`, not both.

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
labs.blank_lines(after="PARAM")
```

`labs.blank_lines()` gives the same table, because `PARAM` makes the outer blocks.

### One empty row after each visit

```python
labs.blank_lines(after="AVISIT")
```

### With labels in columns

Every call works in the same way if the labels stand in columns. Write the name of the column in your
data, `"AVISIT"`, not the heading `"Visit"`:

```python
labs.headings("column", names=["Parameter", "Visit", "Statistic"]).blank_lines(
    after="AVISIT"
)
```

### One empty row after a number of rows

`every` is for long lists:

```python
adae = pd.read_csv("data/adae.csv")
events = safety.counts(adae, {"AEDECOD": "Preferred term"}, at_least=8)
events.blank_lines(every=5)
```

In a table with blocks, the count starts again in each block. Here every visit has two rows, so this is
the same as `after="AVISIT"`:

```python
labs.blank_lines(every=2)
```

### All tables of a study except one

`safety.blank_lines()` adds an empty row after each outer block of every table. With a column, tables
that do not have it stay as they are.

```python
study = safety.blank_lines()
study.summary(["AGE", "SEX"])
```

```python
study.summary(["AGE", "SEX"]).blank_lines(False)
```

### Errors

```{.python .error}
labs.blank_lines(after="SEX")
```

```{.python .error}
labs.blank_lines(2)
```
