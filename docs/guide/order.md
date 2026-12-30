# Order, labels and combined groups

Three parameters change the rows and columns of a table without changes to your data: `levels`, `pool`
and `total`. They are available in `ts.subject_data` and in the functions that create a table.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
```

## Set the order of the values

Pass a list. The table shows these values, in this order:

```python
ts.summary(adsl, ["SEX"], by="TRT01A", levels={
    "TRT01A": ["High Dose", "Low Dose", "Placebo"],
    "SEX": ["M", "F"],
})
```

Without `levels`, the order is the first of these that applies:

1. The order stored in the column, such as a pandas `Categorical`.
2. A numeric column for the same variable. Its name has the suffix N, or NUM: `TRT01A` follows `TRT01AN`,
   and `VISIT` follows `VISITNUM`. A long name is shortened: `AVALCAT1` follows `AVALCA1N`. If a value
   has several numbers, the most frequent one is used.
3. Alphabetical order, with numbers sorted by size: Week 2 comes before Week 10.

## Change the labels of the values

Use a dictionary: the label first, then the value in the data.

```python
ts.summary(adsl, ["SEX"], by="TRT01A", levels={
    "SEX": {"Women": "F", "Men": "M"},
})
```

## Combine two values

A list of values combines them under one label:

```python
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels={
    "RACE": {"White": "White", "Another": ["Black", "American Indian"]},
})
```

## Combine two groups

`pool` adds a column for the combined groups. The separate columns stay:

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)"},
    by="TRT01A",
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total=True,
).stats("mean (sd)")
```

A subject who belongs to both groups, for example in a crossover study, is counted once in the combined
column.

`total=True` adds a column with all subjects. A string sets another heading:
`total="All patients"`.

## Two levels of column headings

Pass two columns to `by`, the upper level first:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by=["TRT01A", "SEX"]).stats("mean (sd)")
```

## Show a category without subjects

Every value in `levels` is shown, with a count of 0 if no subject has it. An expected but empty
category then remains visible. In a table with a section for each laboratory test (`within="PARAM"`), a test
shows only the values that it has, because the tests often have different categories:

```python
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels={
    "RACE": ["White", "Black", "American Indian", "Asian"],
})
```

Values that are not in the list are not dropped silently. A footnote gives the number of subjects with
such a value.

## Put the missing values first or last

The row for missing values stands at the bottom, below all other rows. This is the default in every
table, whatever `sort` says about the other rows.

In `counts()`, `"missing"` as the first rule of `sort` puts it at the top. The second rule sorts the
other rows. Here, the subjects without a reason did not leave the study:

```python
ts.counts(
    adsl,
    {"DCSREAS": "Reason for leaving"},
    id="USUBJID",
    by="TRT01A",
    out_of=adsl,
    sort=["missing", "subjects"],
    missing="Stayed to the end",
)
```

`sort="missing"` alone also puts it at the top, and sorts the other rows alphabetically. As the second
rule, `["subjects", "missing"]`, the row has no fixed place: it is sorted by its number like any other
row.

In all other tables, name the missing values in `levels`. `None` stands for an empty cell, and the
position in the dictionary is the position in the table:

```python
ts.summary(adsl, {"DTHFL": "Status at the end"}, by="TRT01A", levels={
    "DTHFL": {"Alive": None, "Died": "Y"},
})
```

The missing values are then a category like the others, so they have a percent and count in the
denominator. `missing=False` leaves the row out, and a footnote gives the number of missing values.

## Select rows with `where`

The same type of condition is used by `where`, `flags` and `at_risk`.

| Condition | Meaning |
|---|---|
| `{"SEX": "F"}` | Equal to this value |
| `{"RACE": ["White", "Black"]}` | One of these values |
| `{"AGE": ">=65"}` | At least 65 |
| `{"AGE": ">=18, <65"}` | Both comparisons are true |
| `{"SEX": "F", "AGE": ">=65"}` | Both columns meet their condition |
| `{"DTHFL": None}` | The value is missing |
| `{"DTHFL": "!="}` | The value is not missing |
| `{"RACE": "!=White"}` | Any other value, including a missing one |
| `{"RACE": ["!=White", "!=Black"]}` | None of these values |
| `{"TRTSDT": ">=2013-01-01"}` | On or after this date. The dates are text, such as `2013-01-15`, or real dates |
| `{"TRTSDT": "<=2013-06"}` | Up to the end of June 2013 |

A value that is not in the data raises an error if it looks like a typing error:

```{.python .error}
ts.summary(adsl, ["AGE"], where={"RACE": "white"})
```
