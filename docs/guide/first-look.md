---
hide: [toc]
---

# Look at new data

Before you create a table, check the data: which columns are there, what is missing, and which values
occur? `ts.describe` answers this in one line. You do not need to name any column.

| Term | Meaning |
|---|---|
| Missing value | An empty cell |
| Distinct values | The number of different values in a column |
| Frequency | How often a value occurs |

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
ts.describe(births)
```

Each column of your data is one row of the table. Numeric columns show the mean and the median, text columns
the most frequent values.

## Find missing values

`sort="missing"` starts with the columns that have the most missing values. `at_least=1` shows only
columns with at least one:

```python
lung = pd.read_csv("data/lung.csv")
ts.describe(lung, sort="missing", at_least=1)
```

## Choose the columns

```python
ts.describe(births, ["birth_weight", "race", "smokes"])
```

## Compare groups

`by` adds a column for each group:

```python
ts.describe(births, ["birth_weight", "race"], by="smokes")
```

## Look at one column

Name a single column to see it in detail. A text column shows each value with its frequency and the
cumulative percentage:

```python
ts.describe(births, "race")
```

A numeric column shows its percentiles and its lowest and highest values, where typing errors are easy
to find:

```python
ts.describe(births, "birth_weight")
```

## Count two columns together

```python
ts.crosstab(births, "race", "smokes", percent_of="known", total=True)
```

`percent_of="known"` uses all subjects in the table as the denominator. Other denominators are described in
[Shift tables and cross tables](shift.md#set-the-denominator).

## Use the results in your code

`.tables` contains the results as data frames, not rounded:

```python
ts.describe(births, "race").tables["value counts"]
```

The data frame of a cross table has the count of each cell, and the percentage of the total, of the row
and of the column. The last rows are the totals:

```python
ts.crosstab(
    births, "race", "smokes", percent_of="known", total=True
).tables["cells"]
```

`expected` is the count that is expected if the two columns are independent. A large difference between
`n` and `expected` suggests an association.

## Which function counts what

| Number of | Use |
|---|---|
| Rows with a value | `ts.describe`, statistic `n` |
| Missing values | `ts.describe`, statistic `missing` |
| Distinct values | `ts.describe`, statistic `distinct` |
| Subjects, each counted once | [`ts.counts`](../reference/counts.md), statistic `n` |
| Events, every row | [`ts.counts`](../reference/counts.md), statistic `events` |

## Next step

For a table in a report or an article, continue with [Describe groups of subjects](describe.md).

All parameters: [`ts.describe`](../reference/describe.md).
