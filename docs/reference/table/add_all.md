{{signature}}

For one variable with all options, use [`add_count`](add_count.md) or [`add_summary`](add_summary.md).

## See also

| | |
|---|---|
| [`Table.add_count`](add_count.md), [`Table.add_summary`](add_summary.md) | One variable, with all options |
| [`Table.add_missing`](add_missing.md) | A column with the number of missing values |
| [`Table.add_comparison`](add_comparison.md) | P-values and standardized differences |
| [`describe`](../describe.md) | An overview of a data frame for yourself |
| [Table 1](../../guide/table-1.md) | User guide |

## Parameters

`variables`
:   Only these variables, in this order, for example `add_all("age", "sex")`. Default: all variables, in the order of the
    data.

`categorical`
:   The variables to count, for example `categorical=["ecog", "sex"]`. Exactly these are counted, and the numbers among
    the other variables are still summarized. `categorical=[]` counts none, so only numbers are printed.

`continuous`
:   The numbers to summarize, for example `continuous=["age"]`. Exactly these are summarized, and the categories among
    the other variables are still counted. `continuous=[]` summarizes none.

`stats`
:   The statistics of the numbers, written as in [`add_summary`](add_summary.md). Default: `summary_stats` of the
    [table](../table.md), or n; mean (SD); median; min, max. The counts print `count_stats` of the table, or n (%).

    - A text or a list holds for all numbers: `stats="mean (sd)"`.
    - A dictionary has the statistics of some variables: `stats={"age": "median [q1, q3]"}`. The others keep the
      default. It also takes a variable that is counted: `{"sex": "n"}`.

## What is printed

Without `categorical` and `continuous`, the values of a variable decide:

| Variable | Printed |
|---|---|
| Text, category, true or false | Counted |
| Number with two values at most, such as 0 and 1 | Counted |
| Variable with its values in `levels` of the [table](../table.md) | Counted |
| Other number | Summarized |
| Date | Left out |
| Text with more than 20 different values, or with a different one for each subject | Left out |
| Whole number that is different for each of more than 100 subjects, such as a patient number | Left out |
| Variable without values | Left out |

A warning names the variables that are left out. A variable that you name yourself is always printed. If you write
`categorical` yourself, the texts that are not in it are left out without a warning.

These variables are not repeated in the rows, and need no warning: the id, those in `columns`, `pages`, `row_groups` and
`subgroups`, those with rows of an earlier step, and numbers that only hold the order of another variable, such as
`RACEN` for `RACE`.

A code such as a site number looks like a measurement. Name it in `categorical`.

## Examples

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
patients = ts.table(lung, id="patient", columns="sex")
patients.add_all(stats="mean (sd)")
```

### `categorical=`: a number that is a category

The ECOG score is stored as a number from 0 to 3. Name all variables to count, because `categorical` is the whole list:

```python
patients.add_all(categorical=["ecog", "died"], stats="mean (sd)")
```

### `continuous=`: only some of the numbers

Name the numbers to summarize. The other numbers are left out, and `died` is still counted:

```python
patients.add_all(continuous=["age", "weight_loss"], stats="mean (sd)")
```

### `stats=`: another statistic for some variables

A dictionary names the variable and its statistics:

```python
patients.add_all(
    "age", "weight_loss", "ecog",
    categorical="ecog",
    stats={"age": "mean (sd)", "weight_loss": "median [q1, q3]"},
)
```

Variables that are not in the dictionary keep the default with four lines. For one line in them too, write a step for
the special variable first. `add_all` does not repeat a variable that has rows already:

```python
(
    patients
    .add_summary("weight_loss", stats="median [q1, q3]")
    .add_all(categorical=["ecog", "died"], stats="mean (sd)")
)
```

### Errors

A text has no mean:

```{.python .error}
adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.table().add_all(continuous=["AGE", "RACE"])
```

Statistics without the name of a variable:

```{.python .error}
patients.add_all(stats={"Average": "mean"})
```
