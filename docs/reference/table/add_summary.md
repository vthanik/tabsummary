{{signature}}

Each column gets its own rows. Missing values are left out, and the table says nothing about them unless you ask for
the statistic `"missing"`. For the number of subjects with each value of a
column, use [`.add_count()`](add_count.md).

## See also

| | |
|---|---|
| [`Table.add_count`](add_count.md) | Number and percentage of subjects |
| [`Table.precision`](precision.md) | Set the number of decimals |
| [All statistics, with formula and default format](../../guide/precision.md#all-statistics-with-formula-and-default-format) | User guide |
| [Choose the statistics](../../guide/stats.md) | User guide |

## Parameters

`variables`
:   Numeric columns, for example `add_summary("AGE")` or `add_summary("AGE", "WEIGHTBL")`. A column of dates or of
    time spans works too.

    If a subject has several values in one place of the table, such as one for each visit, say which one counts:
    with `sections="AVISIT"` or `per_subject` in the [table](../table.md), or with `where`.

    A text column with the unit, `WEIGHTU` or `WEIGHT_unit` for `WEIGHT`, is checked: two units in one cell of the
    table give a warning.

`stats`
:   What stands in the cells, written as it should read: `"mean (sd)"` prints `75.2 (8.59)`.

    - One text, for example `"mean (sd)"`: one row for each column.
    - A list, for example `["n", "mean (sd)"]`: one row for each entry, below the label of the column.
    - A dictionary with your own labels, for example `{"Average (SD)": "mean (sd)"}`.
    - A function that gets the values of one cell of the table and returns a number or a text, in a list or a
      dictionary, for example `{"Half range": half_range}`.

    The words are `n`, `missing`, `mean`, `sd`, `se`, `median`, `q1`, `q3`, `iqr`, `min`, `max`, `range`, `sum`,
    `cv`, `mode`, `variance`, `mad`, `trimmed mean`, `geometric mean`, `geometric sd`, `geometric se`,
    `geometric cv`, `skewness`, `kurtosis`, and `p` with a number for a percentile, such as `p10` or `p2.5`. The
    user guide has [all formulas](../../guide/precision.md#all-statistics-with-formula-and-default-format).

    Two words in one text need a sign between them, such as a comma, a slash or brackets: `"mean, sd"` or
    `"mean (sd)"`.

    `(ci)` after a mean, median, geometric mean or SD prints its 95% confidence interval. Another level stands in
    the word: `"mean (90% ci)"`.

    With braces you also set the decimals: `"{mean:.2f} ({sd:.3f})"`.

    A column of dates has n, mean, median, q1, q3, min and max, always as a date. The default leaves out its mean (SD).

    For other statistics of another column, write another step. Default: n, mean (SD), median, and min, max.

`where`
:   Uses only these records in these rows, for example `where={"AVISIT": "Week 24"}`. The conditions are written
    as in [`table`](../table.md). N in the heading stays the same, and no note names the condition, so say it in a
    [heading](add_part.md) or a footnote. Default: all records of the table.

## Examples

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "HEIGHTBL": "Height (cm)"},
)
```

### The default

```python
safety.table().add_summary("AGE")
```

### `stats=`: one text gives one row

```python
safety.table().add_summary("AGE", "WEIGHTBL", stats="mean (sd)")
```

### A list, and other statistics for another column

```python
(
    safety.table()
    .add_summary("AGE", stats=["n", "mean (sd)", "min, max"])
    .add_summary("WEIGHTBL", stats=["median (q1, q3)", "p10, p90", "missing (%)"])
)
```

### Your own labels

```python
safety.table().add_summary(
    "AGE", stats={"Average (SD)": "mean (sd)", "Youngest to oldest": "min to max"}
)
```

### Confidence intervals

`ci` belongs to the statistic before it. A note below the table names the method:

```python
safety.table().add_summary(
    "AGE", stats=["mean (ci)", "mean (90% ci)", "median (ci)", "sd (ci)"]
)
```

The interval in one cell with other numbers, and its two limits in rows of their own:

```python
safety.table().add_summary(
    "AGE", stats=["mean (sd) [ci]", "mean ci low", "mean ci high"]
)
```

### Geometric statistics

They are common for drug concentrations and are calculated from the logarithms of the values:

```python
adpp = pd.read_csv("data/adpp.csv")
high = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"TRT01A": "High Dose"})
(
    high.table(adpp, sections="PARAM", where={"PARAMCD": ["CMAX", "AUCLST"]})
    .add_summary("AVAL", stats=["n", "geometric mean (geometric cv)", "geometric mean (ci)"])
)
```

The logarithm of zero and of negative values is not defined. The cell then prints NE, and a note gives the number
of these values.

### Your own function

The function gets the values of one cell, without the missing ones. Its name becomes the label:

```python
def half_range(x):
    return (max(x) - min(x)) / 2


safety.table().add_summary("AGE", stats=["mean (sd)", half_range])
```

### `where=`: only some records

```python
(
    safety.table()
    .add_part("Women", where={"SEX": "F"})
    .add_summary("WEIGHTBL", "HEIGHTBL", stats="mean (sd)")
    .add_part("Subjects of 80 years or more")
    .add_summary("WEIGHTBL", stats="mean (sd)", where={"AGE": ">=80"})
)
```

### Dates

A column of dates can show `n`, `missing`, `min`, `max`, `mean`, `median`, `q1`, `q3` and percentiles. Each is a
date again, and a mean between two days is the earlier one:

```python
dm = pd.read_csv("data/dm.csv", parse_dates=["RFXSTDTC"])
(
    ts.table(dm, id="USUBJID", columns="ACTARM", labels={"RFXSTDTC": "First dose"})
    .add_summary("RFXSTDTC", stats=["n", "median", "min", "max"])
)
```

NE means "not estimable": here nobody who failed screening got a dose. The difference of two dates is a number of
days and has all statistics.

### Errors

A word that is no statistic:

```{.python .error}
safety.table().add_summary("AGE", stats="average (sd)")
```

A column that holds text:

```{.python .error}
safety.table().add_summary("SEX")
```

A percentage belongs to `.add_count()`:

```{.python .error}
safety.table().add_summary("AGE", stats="n (%)")
```

Several values for each subject:

```{.python .error}
advs = pd.read_csv("data/advs.csv")
print(safety.table(advs, sections="PARAM").add_summary("AVAL"))
```
