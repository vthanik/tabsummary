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

## Make categories of a number

A comparison on the right turns a number into categories. `range(65, 75)` means from 65 to below 75, so
74.5 belongs to it:

```python
ts.summary(adsl, {"AGE": "Age group"}, by="TRT01A", levels={
    "AGE": {"Below 65": "<65", "65 to 74": range(65, 75), "75 or older": ">=75"},
})
```

- A subject counts in every category that it meets. Write comparisons that do not overlap, so that the
  percentages add up to 100%.
- A footnote gives the number of subjects with a value that fits no category.
- `None` stands for an empty cell: `{"Unknown": None, "Below 65": "<65"}`.
- The same rules make groups in `by`, blocks in `within`, and the rows and columns of a cross table.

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

- A subject who belongs to both groups, for example in a crossover study, is counted once in the combined
  column.
- Two combined groups may share a group, for example `{"Any dose": ["Low Dose", "High Dose"], "Low or
  none": ["Placebo", "Low Dose"]}`. A combined group cannot contain another combined group.
- With two columns in `by`, `pool` combines groups of the first. The new column is divided by the second.
- If `levels` renames the groups, use the new names.

`total=True` adds a column with all subjects of the groups in the table. If `levels` leaves out a group, its
subjects are not in the total. A string sets another heading: `total="All patients"`. With two columns in
`by`, the total is divided by the second. Without `by`, `total` has no effect.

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

In `counts()`, `missing_first=True` puts it at the top. Here, the subjects without a reason did not leave
the study:

```python
ts.counts(
    adsl,
    {"DCSREAS": "Reason for leaving"},
    id="USUBJID",
    by="TRT01A",
    out_of=adsl,
    missing_first=True,
    missing="Stayed to the end",
)
```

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

The same type of condition is used by `where`, `flags` and `at_risk`, by `event` in `ts.survival`, and by
`marks` and `exclude` in `ts.listing`.

| Condition | Meaning |
|---|---|
| `{"SEX": "F"}` | Equal to this value |
| `{"RACE": ["White", "Black"]}` | One of these values |
| `{"AGE": ">=65"}` | At least 65 |
| `{"AGE": ">=18, <65"}` | Both comparisons are true |
| `{"AGE": range(18, 65)}` | The same: from 18 to below 65 |
| `{"AGE": ["<18", ">=65"]}` | One of the comparisons is true |
| `{"SEX": "F", "AGE": ">=65"}` | Both columns meet their condition |
| `{"DTHFL": None}` | The value is missing |
| `{"DCSREAS": ["Death", None]}` | This value, or missing |
| `{"DTHFL": "!="}` | The value is not missing |
| `{"RACE": "!=White"}` | Any other value, including a missing one |
| `{"RACE": ["!=White", "!=Black"]}` | None of these values |
| `{"TRTSDT": ">=2013-01-01"}` | On or after this date. [More on dates and times](#select-dates-and-times) |
| `{"CLOCK": ">=2024-03-04 08:30"}` | From this date and time |
| `{"TIME": ">=08:30"}` | From this time of the day |
| `{}` | Everybody. Only in `flags` |

- In one text, a comma means "and". In a list, the parts mean "or", except for `!=`: a list of `!=` leaves
  out all of the values. A list cannot mix `!=` with values to select.
- The comparisons are `>`, `>=`, `<` and `<=`. For an equal number, write the number: `{"AGE": 65}`.
- `where` reads the values of the data, not the new names from `levels`. Upper and lower case differ.
- An empty cell does not meet a comparison. A partial date in the data, such as `2013`, does not meet a limit
  with a month or a day, and a warning says so. The same applies to a text that is no date, such as `2013-02-30`.
- If a value does not occur in the data, a warning says so and the count is 0. If nobody is left, N is 0. A
  table with `by` then needs its groups in `levels`, or it raises an error.
- In `event`, an empty cell cannot be the event.

A value that is not in the data raises an error if it looks like a typing error:

```{.python .error}
ts.summary(adsl, ["AGE"], where={"RACE": "white"})
```

### Select dates and times

The column can hold real dates and times, or text such as `2024-03-04`, `2024-03-04 08:30` or `08:30`.
Write the year first, and the time with 24 hours:

| Condition | Rows that are kept |
|---|---|
| `{"TRTSDT": ">=2013-01-01"}` | On this day or later |
| `{"TRTSDT": ">=2013-01-01, <2013-07-01"}` | From January to June 2013 |
| `{"TRTSDT": "<=2013-06"}` | Up to the end of June 2013 |
| `{"CLOCK": ">=2024-03-04 08:30"}` | From 08:30 on this day |
| `{"CLOCK": ">=2024-03-04 08:30, <2024-03-04 12:00"}` | Between two times on this day |
| `{"CLOCK": ">=2024-03-04, <=2024-03-04"}` | The whole day, if the column also holds the time |
| `{"TIME": ">=08:30"}` | From 08:30 on any day. The column holds only the time |
| `{"TIME": ["<08:00", ">=20:00"]}` | At night: before 08:00, or from 20:00 |

This table shows the drug levels from 08:30 until noon on the first day:

```python
levels = pd.read_csv("data/twodoses.csv")
morning = {"CLOCK": ">=2024-03-04 08:30, <2024-03-04 12:00"}
ts.summary(levels, {"LEVEL": "Drug level"}, by="FORM", where=morning)
```

For the same hours on every day, you need a column with only the time. In this file, `CLOCK` is text, and
the time starts at the 12th character:

```python
levels["TIME"] = levels["CLOCK"].str[11:]
ts.summary(levels, {"LEVEL": "Drug level"}, by="FORM", where={"TIME": ">=08:30, <12:00"})
```

If `CLOCK` holds real dates and times, write `levels["CLOCK"].dt.time` instead.

A limit covers all of the unit that you write. `"<=08:30"` keeps 08:30:45 too, and `">08:30"` starts at
08:31. Write the seconds for an exact limit: `">08:30:00"`.
