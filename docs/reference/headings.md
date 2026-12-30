{{signature}}

## See also

| | |
|---|---|
| [`Result.blank_lines`](blank_lines.md) | Add empty rows between blocks |
| [`Result.texts`](texts.md) | Replace labels, headings and notes |
| [Vital signs as a listing](../examples/vital-listing.md) | Complete example with its files |

## Parameters

`display`
:   Position of the labels of tests, visits and classes.

    - `"row"`: in rows of their own above the results, which are indented. This is how every table
      starts.
    - `"column"`: in separate columns at the left. Each label is printed once, in its first row.
      A block of subjects, for example a treatment, shows its N behind the name: `Placebo (N = 86)`.
    - `"repeat"`: in separate columns, with the label in every row, for filtering or export.

`names`
:   Headings of these columns, from left to right, for example `["Parameter", "Visit", "Statistic"]`.
    Default: the labels of your columns, also for those that a shorter list does not name. `None` for a
    column leaves it out. Use this only for a column with a single value, because its labels are not
    printed anywhere else. [Example](#names-leave-out-a-column). With `"row"` there is only one column
    of labels, for example `.headings("row", names=["Characteristic"])`.

`groups`
:   Position of the groups of `by`.

    - `"columns"`: beside each other. This is how every table starts.
    - `"rows"`: below each other. The statistics, the comparison and the p-value of a group stand in one
      row. Needs `across="stats"` in the call.

`levels`
:   Number of outer levels with a column of their own. The levels below them share one column and keep
    their indentation. Default: every level has its own column. Not with `"row"`.
    [Example](#levels-only-the-outer-labels-in-a-column).

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `advs` one row
for each measurement.

```python
import pandas as pd
import tabsummary as ts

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
    at=["Baseline", "Week 24"],
).stats(["n", "mean (sd)"])
```

### `"row"`: headings above the rows

This is the default:

```python
vitals
```

### `"column"`: labels in columns

Each label is shown once. This is the usual layout of a listing:

```python
vitals.headings("column", names=["Parameter", "Visit", "Statistic"])
```

### `names=`: leave out a column

This table has only one visit, so its column is left out, and the first heading names the visit:

```python
safety.over_time(
    advs, {"AVAL": "Value"}, time="AVISIT", within="PARAM", at=["Week 24"]
).stats(["n", "mean (sd)"]).headings(
    "column", names=["Vital sign at week 24", None, "Statistic"]
)
```

### `levels=`: only the outer labels in a column

The parameter has its own column. The visits and the statistics stay below each other:

```python
vitals.headings("column", levels=1)
```

### `groups="rows"`: one row for each group

Each row contains the statistics of one group and its comparison with the reference:

```python
safety.over_time(
    advs,
    {"CHG": "Change from baseline"},
    time="AVISIT",
    within="PARAM",
    at=["Week 8", "Week 24"],
    across="stats",
).stats(["n", "mean", "sd"]).compare("Placebo").p_values().headings(
    "column", groups="rows", names=["Parameter", "Visit", "Treatment"]
)
```

### `"repeat"`: labels repeated in every row

```python
vitals.headings("repeat", names=["Parameter", "Visit", "Statistic"])
```

`.frame` contains the same rows as a data frame, for example to filter them:

```python
rows = vitals.headings("repeat").frame
print(rows[rows["label_2"] == "Week 24"].to_string(index=False))
```

The columns are called `label_1`, `label_2` and so on, from left to right. Use the same names to mark
one of them with a footnote: `tr.Report(table).footnote("...", columns="label_2")`.

### Apply it to all tables of a study

After `ts.subject_data`, the method applies to every table created from it:

```python
listings = safety.headings("column")
listings.summary(["AGE", "SEX"])
```

### Errors

```{.python .error}
vitals.headings("row", names=["Parameter", "Visit"])
```
