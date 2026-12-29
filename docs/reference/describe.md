{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md) | The columns for a report, with a column for each group |
| [`crosstab`](crosstab.md) | Two columns against each other |
| [`Result.stats`](stats.md) | Choose other statistics |
| [`Result.tables`](results.md) | All numbers behind a table |
| [Take a first look at new data](../guide/describe.md#take-a-first-look-at-new-data) | The guide to it |

## Parameters

`data`
:   The table that you want to look at, from pandas or Polars. Every row counts, also if a person has
    several.

`columns`
:   Which columns. If you leave it out, you get a line for each column of your data.

    - One name, `"RACE"`: this column in full. A category shows every value with its count, its
      percent, and both added up. A number shows its percentiles, and the note its 5 lowest and
      highest values.
    - A list, `["AGE", "SEX"]`: a line for each of them. The text in the table is the label of the column, or its name if
      there is no label.
    - A dictionary, `{"AGE": "Age (years)"}`: the name in your data stands first, your text second.

`by`
:   The column that holds the groups, for example the treatment. Below each column of your data
    stands one line for each group. If you look at one column in full, the groups stand beside each
    other. Two columns work too: `by=["TRT01A", "SEX"]`.

`where`
:   Which rows of your data are used: `where={"SEX": "F"}`, `{"AGE": ">=65"}` or
    `{"WEIGHTBL": None}` for an empty cell. If you leave it out, all rows are used.

`sort`
:   The order of the columns.

    - `"missing"`: the column with the most missing values first.
    - `"alphabet"`: from A to Z.
    - Nothing: the order of your data, with numbers, categories, dates, and columns of true and false
      each below their own heading.

`at_least`
:   Shows only the columns with so many missing values in one group or more: `at_least=1` for one
    value, `at_least="5%"` for 5% of the rows. A note below the table says the limit.

`levels`
:   Names and joined values, as in [`ts.summary`](summary.md):
    `{"SEX": {"Women": "F", "Men": "M"}}`. A column of numbers that you name here counts as
    categories. It also gives the order of the groups.

`pool`
:   One more line for groups that you join: `pool={"Any dose": ["Low Dose", "High Dose"]}`. It needs
    `by=`.

`total`
:   One more line with everybody below the groups. `True` calls it "Total", and a text is your own
    name.

`labels`
:   The names of your columns as the reader sees them: `labels={"AGE": "Age (years)"}`. You do not
    need it if your table has labels already. [Where they come from](../guide/names.md).

`confidence`
:   How sure the intervals are, as a number between 0 and 1. It has an effect only if you ask for an
    interval, for example with `.stats("mean (ci)")`.

## What the columns say

| Column | What it is |
|---|---|
| n | The rows with a value |
| Missing (missing %) | The empty cells, and their part of all rows |
| Mean (SD), Min, Median (Q1, Q3), Max | Only for numbers. For dates, min is the first and max the last |
| Distinct | How many distinct values the column has |
| Most frequent | The three values that occur most, each with its count |

"all different" means that no value occurs twice, as in the number of a patient.

## Examples

`adsl` has one row for each patient of a public CDISC study. `lung` has one row for each patient of
a published study in lung cancer.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
lung = pd.read_csv("data/lung.csv")
```

### The whole table

```python
ts.describe(lung)
```

### One column in full

One name instead of a list. Here you see how often each value occurs:

```python
ts.describe(adsl, "RACE")
```

The same for a number. The highest and the lowest values show a typing mistake at once:

```python
ts.describe(adsl, "AGE")
```

In each treatment group:

```python
ts.describe(adsl, "SEX", by="TRT01A").stats(["n", "%"])
```

A column of text with more than 50 distinct values, and a column of dates, keep their one line. All
their values are in `.tables["value counts"]`.

### `columns`: only some

```python
ts.describe(adsl, {"AGE": "Age (years)", "SEX": "Sex", "RACE": "Race"})
```

### `by=`: a line for each group

```python
ts.describe(adsl, ["AGE", "SEX"], by="TRT01A")
```

### `total=` and `pool=`: more lines

```python
ts.describe(
    adsl,
    ["AGE", "SEX"],
    by="TRT01A",
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total=True,
)
```

### `sort=`: where are values missing?

```python
ts.describe(lung, sort="missing").stats(["n", "missing", "missing %"])
```

### `at_least=`: only columns with missing values

```python
ts.describe(lung, at_least="5%").stats(["n", "missing", "missing %"])
```

### `where=`: only some rows

```python
ts.describe(adsl, ["AGE", "DCSREAS"], where={"SEX": "F", "AGE": ">=65"})
```

### `levels=`: a number that is a category

A mean of the ECOG score says little. Name its values, and they are counted:

```python
ts.describe(lung, ["ecog", "sex"], levels={"ecog": [0, 1, 2, 3]})
```

### `labels=`: names for your columns

```python
names = {"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"}
ts.describe(adsl, ["AGE", "WEIGHTBL"], labels=names)
```

### `.stats()`: other statistics

A column that does not have the statistic stays empty there:

```python
ts.describe(lung, ["age", "weight_loss", "sex"]).stats(
    ["n", "missing %", "mean", "range", "p5, p95", "distinct"]
)
```

### `confidence=`: how sure an interval is

```python
ts.describe(lung, ["age", "weight_loss"], confidence=0.90).stats(["n", "mean (ci)"])
```

### `.tables`: the numbers as data frames

`.tables` holds the numbers, not rounded, to compare them with your own or to go on calculating:

| Name | What it holds |
|---|---|
| `"value counts"` | Every value with its count, its percent, and both added up. The empty cells stand last |
| `"numbers"` | n, missing, mean, SD, quartiles, sum, SE, variance, CV, skewness and kurtosis |
| `"percentiles"` | The 1st, 5th, 10th, 25th, 50th, 75th, 90th, 95th and 99th percentile |
| `"extremes"` | The 5 lowest and the 5 highest values |
| `"categories"`, `"dates"` | What the table shows for these columns |
| `"missing"` | How many values are missing, for every column |

```python
ts.describe(adsl, "DCSREAS").tables["value counts"]
```

```python
ts.describe(adsl, ["AGE", "WEIGHTBL"]).tables["extremes"]
```

A number is counted value by value only if you ask for this column alone.

### The people of a study

After `ts.subject_data` the groups and the names are known already:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
safety.describe(["AGE", "RACE"])
```

### When something is wrong

In a list each column has one line, so a line for each category needs one name, or `ts.summary`:

```{.python .error}
ts.describe(adsl, ["RACE"]).stats(categories="n (%)")
```
