{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [`crosstab`](crosstab.md) | Table of two categories, such as a laboratory shift |
| [`Result.stats`](stats.md) | Choose the statistics |
| [`Result.tables`](results.md) | All parts of a table as data frames |
| [Look at new data](../guide/first-look.md) | User guide |

## Parameters

`data`
:   Data frame to describe. Every row counts, even if a subject has several.

`columns`
:   Columns to describe. Default: all columns, with one row each.

    - A single column in detail, for example `"RACE"`. For a category, the table shows each value with
      its count, its percent and the cumulative numbers. For a numeric column, it shows the
      percentiles, and a note lists the 5 lowest and highest values.
    - A list of columns, for example `["AGE", "SEX"]`, with one row for each. The row label is the
      label of the column, or its name.
    - A dictionary with your own labels, for example `{"AGE": "Age (years)"}`.

`by`
:   Column that defines the groups, for example the treatment. The table then has one row for each
    group below each column of the data. For a single column in detail, the groups are side by side.
    Two columns also work, for example `by=["TRT01A", "SEX"]`.

`where`
:   Selects rows of the data, for example `where={"SEX": "F"}` for one value, `{"AGE": ">=65"}` for a
    numeric comparison, or `{"WEIGHTBL": None}` for empty cells. Default: all rows. [All
    conditions](../guide/order.md#select-rows-with-where).

`sort`
:   Order of the columns. For a single column in detail, set the order of its values with `levels`, or use
    `sort` of [`ts.summary`](summary.md). `sort`, `ascending` and `at_least` raise an error there.

    - `"missing"`: most missing values first.
    - `"alphabet"`: alphabetical.
    - Left out: the order of the data, grouped into numbers, categories, dates, and columns of true
      and false.

`ascending`
:   Direction of `sort`, as in pandas. `True`: fewest missing values first, or A to Z. `False`: most
    missing values first, or Z to A. By default, `"missing"` starts with the most and `"alphabet"`
    with A. Requires `sort`.

`at_least`
:   Shows only columns with this many missing values in at least one group: `at_least=1` for one
    value, `at_least="5%"` for 5% of the rows. A fraction such as `0.05` is not possible. A note states the
    limit.

`levels`
:   Order, names and combined values, written as in [`ts.summary`](summary.md), for example `{"SEX":
    {"Women": "F", "Men": "M"}}`. A numeric column that you name here is treated as a category. `levels` also
    sets the order of the groups.

    - For several columns, `levels` renames and combines values, but values that you do not list are still
      counted.
    - For a single column in detail, they are left out, and a note counts them.

`pool`
:   Adds a row that combines groups: `pool={"Any dose": ["Low Dose", "High Dose"]}`. For a single column in
    detail, it adds a column. Requires `by`.

`total`
:   Adds a row with all subjects below the groups. For a single column in detail, it adds a column at the
    right. `True` labels it `Total`; a string is your own label.

`labels`
:   Labels for your columns: `labels={"AGE": "Age (years)"}`. Not needed if the data frame has
    labels already. [Use the labels of a SAS file](../guide/subjects.md#use-the-labels-of-a-sas-file).

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It
    has an effect only if you ask for an interval, for example with `.stats("mean (ci)")`.

## Columns of the table

| Column | Content |
|---|---|
| n | Number of rows with a value |
| Missing (missing %) | Number of empty cells, and their percent of all rows |
| Mean (SD), Min, Median (Q1, Q3), Max | Only for numbers. For dates, min is the first and max the last date |
| Distinct | Number of distinct values |
| Most frequent | The three most frequent values, each with its count |

`all different` means that no value occurs twice, as in a subject ID.

## Examples

`adsl` contains the subjects of a public CDISC study. `lung` contains the patients of a
published study in lung cancer. Both have one row for each subject.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
lung = pd.read_csv("data/lung.csv")
```

### The whole table

```python
ts.describe(lung)
```

### `columns`: one column in detail

A string instead of a list shows how often each value occurs:

```python
ts.describe(adsl, "RACE")
```

For a numeric column, the lowest and highest values help to find data entry errors:

```python
ts.describe(adsl, "AGE")
```

With groups:

```python
ts.describe(adsl, "SEX", by="TRT01A").stats(["n", "%"])
```

`levels` sets the order of the values, and the cumulative numbers follow it. `total` adds a column here:

```python
ts.describe(
    lung,
    "ecog",
    by="sex",
    levels={"ecog": {"2 or 3": [2, 3], "1": 1, "0": 0}},
    total=True,
).stats(["n", "cumulative %"])
```

A text column with more than 50 distinct values and a column of dates are always shown in one row.
All their values are in `.tables["value counts"]`.

### `columns`: select columns

```python
ts.describe(adsl, {"AGE": "Age (years)", "SEX": "Sex", "RACE": "Race"})
```

### `by=`: one row for each group

```python
ts.describe(adsl, ["AGE", "SEX"], by="TRT01A")
```

### `total=` and `pool=`: add rows

```python
ts.describe(
    adsl,
    ["AGE", "SEX"],
    by="TRT01A",
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total=True,
)
```

### `sort=`: sort by missing values

```python
ts.describe(lung, sort="missing").stats(["n", "missing", "missing %"])
```

### `ascending=`: the other direction

The columns from Z to A:

```python
ts.describe(lung, sort="alphabet", ascending=False).stats(["n", "missing"])
```

### `at_least=`: only columns with missing values

```python
ts.describe(lung, at_least="5%").stats(["n", "missing", "missing %"])
```

### `where=`: select rows

```python
ts.describe(adsl, ["AGE", "DCSREAS"], where={"SEX": "F", "AGE": ">=65"})
```

### `levels=`: numeric codes as categories

The mean of an ordinal score such as ECOG is not useful. If you name its values in `levels`,
they are counted:

```python
ts.describe(lung, ["ecog", "sex"], levels={"ecog": [0, 1, 2, 3]})
```

### `labels=`: label the columns

```python
names = {"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"}
ts.describe(adsl, ["AGE", "WEIGHTBL"], labels=names)
```

### `.stats()`: other statistics

If a statistic does not apply to a column, the cell is empty:

```python
ts.describe(lung, ["age", "weight_loss", "sex"]).stats(
    ["n", "missing %", "mean", "range", "p5, p95", "distinct"]
)
```

### `confidence=`: the confidence level

```python
ts.describe(lung, ["age", "weight_loss"], confidence=0.90).stats(["n", "mean (ci)"])
```

### `.tables`: the numbers as data frames

`.tables` contains the numbers, not rounded:

| Name | Content |
|---|---|
| `"value counts"` | Each value with its count, its percent and the cumulative numbers. Missing values come last |
| `"numbers"` | n, missing, mean, SD, quartiles, sum, SE, variance, CV, skewness and kurtosis |
| `"percentiles"` | The 1st, 5th, 10th, 25th, 50th, 75th, 90th, 95th and 99th percentile |
| `"extremes"` | The 5 lowest and the 5 highest values |
| `"categories"`, `"dates"` | The numbers of the table for these columns |
| `"missing"` | Number of missing values of every column |

```python
ts.describe(adsl, "DCSREAS").tables["value counts"]
```

```python
ts.describe(adsl, ["AGE", "WEIGHTBL"]).tables["extremes"]
```

The value counts of a numeric column are included only if you describe this column alone.

### Describe the subjects of a study

After `ts.subject_data`, the groups and labels are already defined:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
safety.describe(["AGE", "RACE"])
```

### Errors

With a list, the table has one row for each column. For one row for each category, pass a single name
or use `ts.summary`:

```{.python .error}
ts.describe(adsl, ["RACE"]).stats(categories="n (%)")
```
