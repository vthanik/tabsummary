{{signature}}

## See also

| | |
|---|---|
| [Get to know your data](../guide/first-look.md) | User guide |
| [Check study data](../guide/check-data.md) | User guide |
| [`summary`](summary.md) | The table of the subjects for a report or an article |
| [`crosstab`](crosstab.md) | Two categories against each other, for a report or an article |
| [`stat`](stat/descriptive-statistics.md) | A single statistic, such as the mean of a list |

## Parameters

`data`
:   Data frame to describe, of pandas or Polars. Every row counts, even if a subject has several.

`*columns`
:   Columns to show in full, for example `"race"` or `"race", "age"`. A list also works:
    `["race", "age"]`. Default: all columns, a few lines each.

`by`
:   Column that defines the groups, for example `by="sex"`. A list of columns also works:
    `by=["sex", "smokes"]`. Rows without a group are the group `(missing)`.

There is no parameter to select rows or columns, because pandas and Polars do that already:
`ts.describe(data[data["sex"] == "F"])`.

## What it returns

A `Description`. It prints itself, as text in a console and as a table in a notebook.

| Attribute | Content |
|---|---|
| `.frame` | Data frame with the statistics: one row for each column and group |
| `.counts` | Data frame with the count of every value: one row for each value |

Both are not rounded, and belong to the library of your data: pandas or Polars.

## Examples

`births` has one row for each mother, `lung` one row for each patient of a published study in lung cancer.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
lung = pd.read_csv("data/lung.csv")
```

### `data`: every column

```python
ts.describe(lung)
```

What you see depends on the type of the column:

| Your column | What you see |
|---|---|
| Numbers | Mean, SD, min, median, max, quartiles and a small histogram |
| Whole numbers with 10 or fewer different values, such as a rating | The statistics, and the count of each value |
| Text, true and false | Up to 10 values with their counts. If there are more, the 5 most frequent |
| Dates, also as text | First and last date, and the days between them |
| Values that never repeat, such as an id | First and last value |

### `*columns`: one column in full

For text, every value with its count, percent and cumulative percent:

```python
ts.describe(births, "race")
```

For numbers, all statistics, and the lowest and highest values, where typing errors are easy to see:

```python
ts.describe(births, "birth_weight")
```

For dates, the counts by month or by year:

```python
screening = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
ts.describe(screening, "RANDDT")
```

Several columns, one below the other:

```python
ts.describe(births, "race", "smokes")
```

### `by=`: compare groups

For numbers, one line for each group. All histograms have the same scale:

```python
ts.describe(births, "birth_weight", by="smokes")
```

For text, the groups are side by side, and each group is 100%:

```python
ts.describe(births, "race", by="smokes")
```

Two columns that define the groups:

```python
ts.describe(births, "birth_weight", by=["smokes", "race"])
```

Every column by group:

```python
ts.describe(births[["age", "race", "smokes"]], by="smokes")
```

### `.frame`: the statistics as a data frame

```python
ts.describe(lung).frame[["column", "n", "missing", "mean", "sd", "median"]]
```

These are all its columns. A statistic that does not apply is empty:

| Columns | Content |
|---|---|
| `column`, `group`, `type` | Name of the column, group of `by`, type such as `number` or `text` |
| `rows`, `n`, `missing`, `missing_percent` | Rows, rows with a value, rows without, and their percent of all rows |
| `distinct`, `infinite` | Different values, and infinite values |
| `mean`, `sd`, `min`, `p5`, `q1`, `median`, `q3`, `p95`, `max` | The statistics as they are printed |
| `iqr`, `sum`, `cv`, `skewness`, `kurtosis` | `cv` in percent. `kurtosis` is the excess kurtosis: 0 for a normal distribution |
| `first`, `last`, `days` | Only for dates |
| `incomplete`, `not_valid` | Only for dates that are text |

### `.counts`: the counts as a data frame

```python
ts.describe(births, "race").counts
```

By group, for example for a chart of your own:

```python
ts.describe(births, "race", by="smokes").counts[["group", "value", "n", "percent"]]
```

`value` is text, because one column holds the values of all types. `order` sorts them. Missing values come last and have
no percent.

### "Look at": values that may be wrong

If something looks wrong, the table starts with it:

```python
survey = pd.DataFrame(
    {
        "country": ["Spain", "spain", "Italy", "Italy", "N/A", "Spain", "Italy", "Spain"],
        "visit": ["2024-03-01", "2024-03-04", "2024-02-30", "2024-03-07"] * 2,
    }
)
ts.describe(survey)
```

It names facts, and never changes your data:

| What it names | Example |
|---|---|
| One word written in several ways | `Spain`, `spain`, `Spain ` with a space |
| Text among numbers | `12.5`, `<5`, `13.1` |
| A date that does not exist | `2024-02-30` |
| A repeated 99, 999 or -9 far away from all other values | `1`, `3`, `4`, `99`, `99` |
| Words for a missing value | `NA`, `N/A`, `null`, `.` |

An empty list does not mean that the data are correct. A wrong age of 45 looks like any other age.

### Dates as text: incomplete and wrong dates

In many files a date is text, and an unknown part is left out: `2023-06` if nobody knows the day. SDTM, the CDISC
standard for collected data, writes all dates like that:

```python
events = pd.DataFrame(
    {
        "AESTDTC": [
            "2023-05-04", "2023-06-11T08:30", "2023-07-02", "2023-06", "2023",
            "2023---15", "2023-02-30", "12DEC2023", "2032-01-15", None,
        ]
    }
)
ts.describe(events, "AESTDTC")
```

These forms are recognized. All but the last three rows follow ISO 8601, as in section 4.1.4 of the SDTM Implementation
Guide:

| Text | Shown as |
|---|---|
| `2003-12-15`, `2003-12-15T13:14:17`, `2003-12-15T13:14`, `2003-12-15T13` | A complete date |
| `2003-12` | Day missing |
| `2003` | Month and day missing |
| `2003---15` | Month missing |
| `--12-15` | Year missing |
| `2003-12-15T-:15`, `2003-12-15T13:-:17` | Part of the time missing |
| `-----T07:15` | Time without a date |
| `2003-12-01/2003-12-10`, `2003-12-01/P3D` | Interval |
| `2003-02-30`, `2003-13-01`, `2003-12-15T24:00` | Not a valid date: no such day or time |
| `15DEC2003`, `12/15/2003`, `20031215`, `2003-1-5` | Not a valid date: written in another way |
| `UNK`, `2003-UN-15`, `2003-12-15T` | Not a valid date |

- No date is ever filled in or repaired. First, last and the counts use complete dates only.
- A text column counts as dates if at least half of its rows look like a date and one of them is a complete day. Otherwise
  it is text.
- `01/02/2024` alone is text. Nobody can say if it is January or February.

### Time between two dates

Subtract two dates. The result is a number of days:

```python
visits = pd.DataFrame(
    {
        "admitted": pd.to_datetime(["2024-03-01 08:30", "2024-03-02 09:15", None]),
        "discharged": pd.to_datetime(["2024-03-04 12:00", "2024-03-09 10:45", None]),
    }
)
visits["stay"] = visits["discharged"] - visits["admitted"]
ts.describe(visits, "stay")
```

### Numbers that are codes

A zip code or a site number has no mean. Turn it into text first:

```python
adsl = pd.read_csv("data/adsl.csv")
ts.describe(adsl.astype({"SITEID": str}), "SITEID")
```

## How values are counted

- An empty text is a missing value. Spaces at the start and at the end do not count: `Male ` is `Male`.
- The percent of a value is of the rows that have a value. The percent of missing values is of all rows.
- Quartiles follow the default of SAS. pandas interpolates between two values, so its quartiles can differ a little.
- In small samples the difference is larger: for 1, 2, 3 and 4, Q1 is 1.5 here and 1.75 in pandas.
- Calculated numbers are printed with three digits, and whole numbers are never rounded. `.frame` has all digits.

## Errors

A name that the data do not have:

```{.python .error}
ts.describe(births, "weight")
```

A column of `by` that is misspelled:

```{.python .error}
ts.describe(births, "race", by="smoke")
```
