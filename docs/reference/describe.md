{{signature}}

## See also

| | |
|---|---|
| [Get to know your data](../guide/first-look.md) | User guide |
| [Check study data](../guide/check-data.md) | User guide |
| [`table`](table.md) | A table for a report or an article |
| [`Table.add_count`](table/add_count.md) | Numbers and percentages for a report or an article |
| [`stat`](stat/descriptive-statistics.md) | A single statistic, such as the mean of a list |

## Parameters

`data`
:   Data frame to describe, of pandas or Polars. Every row counts, even if a subject has several.

`by`
:   Variable that defines the groups, for example `by="sex"`. A list of variables also works:
    `by=["sex", "smokes"]`. Rows without a group are the group `(missing)`.

`labels`
:   Texts for your variables, for example `labels={"age": "Age (years)"}`. Each stands below the name of its variable.

## What it returns

A `Description`. It prints itself, as text in a console and as a table in a notebook.

| Attribute | Content |
|---|---|
| `.frame` | Data frame with the statistics: one row for each variable and group |
| `.counts` | Data frame with the count of every value: one row for each value |

`.save("overview.xlsx")` writes it [to a file](#save-a-file-for-others).

Both data frames are not rounded, and belong to the library of your data: pandas or Polars.

To describe only some rows, select them first with pandas or Polars: `ts.describe(data[data["sex"] == "F"])`.

## Examples

`births` has one row for each mother, `lung` one row for each patient of a published study in lung cancer.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
lung = pd.read_csv("data/lung.csv")
```

### `data`: every variable

Without the name of a variable, you see all of them:

```python
ts.describe(lung)
```

What you see depends on the type of the variable:

| Your variable | What you see |
|---|---|
| Numbers | Mean, SD, min, median, max, quartiles and a small histogram |
| Whole numbers with 10 or fewer different values, such as a rating | The statistics, and the count of each value |
| Text, true and false | Up to 10 values with their counts. If there are more, the 5 most frequent |
| Dates, also as text | First and last date, and the days between them |
| Values that never repeat, such as an id | First and last value |

### `*variables`: one variable in full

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

Several variables, one below the other:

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

Two variables that define the groups:

```python
ts.describe(births, "birth_weight", by=["smokes", "race"])
```

Every variable by group:

```python
ts.describe(births[["age", "race", "smokes"]], by="smokes")
```

### `labels=`: texts for your variables

The text stands below the name of the variable:

```python
ts.describe(births[["age", "race"]], labels={"age": "Age of the mother (years)"})
```

### `.frame`: the statistics as a data frame

One row for each variable of the data. Here only some of the statistics:

```python
ts.describe(lung).frame[["column", "n", "missing", "mean", "sd", "median"]]
```

These are all its columns. A statistic that does not apply is empty:

| Columns | Content |
|---|---|
| `column`, `type` | Name of the variable, type such as `number` or `text` |
| `group` | Group of `by`. Only there if you give `by` |
| `rows`, `n`, `missing`, `missing_percent` | Rows, rows with a value, rows without, and their percent of all rows |
| `distinct`, `infinite` | Different values, and infinite values |
| `mean`, `sd`, `min`, `p5`, `q1`, `median`, `q3`, `p95`, `max` | The statistics as they are printed |
| `iqr`, `sum`, `cv`, `skewness`, `kurtosis` | `cv` in percent. `kurtosis` is the excess kurtosis: 0 for a normal distribution |
| `first`, `last`, `days` | Only for dates |
| `incomplete`, `not_valid` | Only for dates that are text |

### `.counts`: the counts as a data frame

One row for each value:

```python
ts.describe(births, "race").counts
```

By group, for example for a chart of your own:

```python
ts.describe(births, "race", by="smokes").counts[["group", "value", "n", "percent"]]
```

`group` is only there if you give `by`. `value` is text, because one column holds the values of all types. `order` sorts
them. Missing values come last and have no percent.

### `.save()`: a file for others

The overview as one table, for Excel, Word, PDF or RTF. The ending of the name chooses the format:

```{.python .skip}
ts.describe(lung).save("overview.xlsx")
```

For a title and footnotes, make a report of it:

```python
import tabreport as tr

names = {"age": "Age (years)", "sex": "Sex"}
tr.Report(ts.describe(lung[["age", "sex"]], labels=names)).title("Overview of the data")
```

**The file has counts of 1 and the smallest and the largest value, so it is not anonymous. Check it before you give it
to others.** It shows what the screen shows, without the bars. Only an id and free text print nothing but how many
different values there are:

| Variable | Printed as |
|---|---|
| Free text: more than 10 different values | How many different values |
| Text with fewer values | As on the screen, but a text of four words or more that stands once is only counted: `other text, each once` |
| An id: text that is different in every row, a name such as `id`, `USUBJID`, `patient_no`, `record_id` or `surname`, or numbers that only count the rows: 1, 2, 3 and so on | How many different values |
| Whole numbers whose name ends in `id` | As text: no value if every one is different, or if there are more than 10 |
| Whole numbers that all have the same number of digits, five or more, and do not all end in 0 | As text, and a note says so. An income can look like this too. Name the variable to see it: `ts.describe(data, "income")` |
| Everything else | As on the screen, also a value that only one row has, such as a mistyped `f` |

`by` stops at an id, free text and a date, because their values would be the labels. A site, such as `SITEID` with a few
sites, works. Leave out what nobody else may see with `lung.drop(columns="age")`.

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
| Numbers far away from the others | A height of `13` cm among adults |

An empty list does not mean that the data are correct. A wrong age of 45 looks like any other age.

### "Look at": is mean (SD) a fair summary?

Before you make a table, the same list says which numbers mean (SD) does not describe well:

```python
ts.describe(pd.read_csv("data/liver.csv")[["age", "albumin", "bilirubin"]])
```

| It says | When | What to do |
|---|---|---|
| Skewed | One side has a long tail, so the mean is far from the median | Show `"median (q1, q3)"` in [`.add_summary()`](table/add_summary.md) |
| More than one peak | The values form two groups or more, such as three species, or measurements and a 0 for "unknown" | Look at the histogram, then at each group with `by` |
| Far outlier | A value is more than 3 times Q3 - Q1 below Q1 or above Q3, the rule of Tukey | Check if the value is right |

Three species of penguins have flippers of different lengths, and one mean for all hides this:

```python
penguins = pd.read_csv("data/penguins.csv")
ts.describe(penguins, "flipper_length")
```

Now each species has its own line:

```python
ts.describe(penguins, "flipper_length", by="species")
```

- Each variable has one line at most. It needs 20 values or more. With 10 or fewer different values, the counts already
  show the shape.
- More than one peak: [`ts.stat.dip`](stat/means.md#dip) gives p < 0.05, and the peaks are large. Each value is first
  spread over its rounding. Otherwise ages in whole years would have a peak at every year.
- Skewed: mean and median are at least 0.2 times Q3 - Q1 apart, also without the far outliers at least 0.1 times, and the
  test for skewness of D'Agostino gives p < 0.05. The p-value alone is not enough: with 1,000 rows it is small for
  variables where mean (SD) is fine.
- With `by`, the three are not checked. The groups can differ, so all rows together say nothing about the mean of each.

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
- A text variable counts as dates if at least half of its rows look like a date and one of them is a complete day.
  Otherwise it is text.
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
- Calculated numbers are printed with three digits, and whole numbers are never rounded. `.frame` has all digits.

### Quartiles

Quartiles follow the default of SAS. pandas interpolates between two values, so its quartiles can differ a little. In
small samples the difference is larger: for 1, 2, 3 and 4, Q1 is 1.5 here and 1.75 in pandas.

## Errors

A name that the data do not have:

```{.python .error}
ts.describe(births, "weight")
```

A variable of `by` that is misspelled:

```{.python .error}
ts.describe(births, "race", by="smoke")
```
