{{signature}}

## See also

| | |
|---|---|
| [`Result.blank_lines`](blank_lines.md) | An empty line between the groups |
| [`Result.texts`](texts.md) | Other words for a heading or a row |
| [Vital signs as a listing](../examples/vital-listing.md) | A whole example, with the files |

## Parameters

`display`
:   Where the names of the tests, the visits and the classes stand.

    - `"row"`: above their rows, and the rows are indented. Every table starts like this.
    - `"column"`: in columns of their own on the left. Each name is printed once, at its first row.
    - `"repeat"`: the same columns, with the name in every row. Use it for a check, for a filter
      or for an export.

`names`
:   The titles of these columns, from the left: `["Parameter", "Visit", "Statistic"]`. If you
    write nothing, they are the names of your columns or their labels. `"row"` has no such
    columns, so it takes no `names`.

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

### `"row"`: above the rows

You get this without the step:

```python
vitals
```

### `"column"`: beside the rows

Each name stands once. This is the usual look of a listing:

```python
vitals.headings("column", names=["Parameter", "Visit", "Statistic"])
```

### `"repeat"`: in every row

```python
vitals.headings("repeat", names=["Parameter", "Visit", "Statistic"])
```

`.frame` gives the same rows as a data frame, so that you can filter them:

```python
rows = vitals.headings("repeat").frame
print(rows[rows["label_2"] == "Week 8"].to_string(index=False))
```

### All tables of a study

Written after `ts.subject_data`, it holds for every table:

```python
listings = safety.headings("column")
listings.summary(["AGE", "SEX"])
```

### When something is wrong

```{.python .error}
vitals.headings("row", names=["Parameter", "Visit"])
```
